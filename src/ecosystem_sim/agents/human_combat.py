import math
import random
from ..audio import SoundFX
from ..buildings import Building
from ..fx import AttackAnim
from ..terrain import TerrainMap
from ..world import Arrow
from .base import dist


class HumanCombatMixin:

  def _move_human(self, mult: float, terrain: TerrainMap) -> None:
    ride_mult = 1.32 if (self.mounted_horse and self.mounted_horse.alive) else 1.0
    injury_mult = 0.65 if self.injury > 45 else (0.85 if self.injury > 10 else 1.0)
    night_mult = (
        (0.86 if self._near_fire else 0.60)
        if self._is_night
        else 1.0
    )
    self.move(mult * ride_mult * injury_mult * night_mult, terrain=terrain)
    if self.mounted_horse and self.mounted_horse.alive:
      self.mounted_horse.x = self.x - self.vx * 6
      self.mounted_horse.y = self.y - self.vy * 6
    else:
      self.mounted_horse = None
    last = self._last_footprint_pos
    if last is None or math.hypot(self.x - last[0], self.y - last[1]) >= 10.0:
      angle = math.atan2(self.vy, self.vx)
      terrain.record_footstep(self.x, self.y, angle=angle)
      self._last_footprint_pos = (self.x, self.y)

  def _try_mount_horse(self, humans, livestock, terrain: TerrainMap) -> bool:
    if self.mounted_horse is not None or not livestock or self.energy < 25:
      return False
    if self.goal_key not in (None, "walk", "patrol"):
      return False
    if random.random() > 0.035:
      return False
    mounted_ids = {id(h.mounted_horse) for h in humans if h.mounted_horse is not None}
    horses = [l for l in livestock if l.alive and l.species == "horse" and id(l) not in mounted_ids]
    if not horses:
      return False
    horse = min(horses, key=lambda l: dist(self, l))
    if dist(self, horse) > 160:
      return False
    self._set_goal("mount_horse", duration=240, target=horse, short_goal="mount a horse")
    return True

  def _fire_aimed_arrow(
      self,
      target,
      arrows: list[Arrow],
      anims: list[AttackAnim],
      sfx: SoundFX,
  ) -> None:
    dx, dy = target.x - self.x, target.y - self.y
    if math.hypot(dx, dy) == 0:
      return
    base_angle = math.atan2(dy, dx)
    accuracy = min(0.95, (self.stats.dexterity * 0.035) + (self.shooting_skill * 0.025))
    if "Sharp-Eyed" in self.traits:
      accuracy = min(0.98, accuracy + 0.12)
    spread = (1.0 - accuracy) * 0.45
    shot_angle = base_angle + random.uniform(-spread, spread)

    aim_dist = min(320.0, max(60.0, math.hypot(dx, dy) + random.uniform(-18, 28)))
    tx = self.x + math.cos(shot_angle) * aim_dist
    ty = self.y + math.sin(shot_angle) * aim_dist

    dmg = (18.0 + self.shooting_skill * 1.3 + self.level * 3.0) * (0.75 + accuracy * 0.45)
    arrows.append(
        Arrow(self.x, self.y, math.cos(shot_angle), math.sin(shot_angle), self.id, dmg, tx, ty)
    )
    anims.append(AttackAnim(self.x, self.y, shot_angle, "bow", ttl=12, max_ttl=12, radius=15))
    sfx.play("bow")
    self.arrows_left -= 1
    self.shooting_skill = min(30.0, self.shooting_skill + 0.15)
    self.attack_cooldown = max(85, 160 - self.stats.dexterity * 2 - int(self.shooting_skill))

  def _handle_combat(
      self,
      predators,
      buildings: list[Building],
      arrows: list[Arrow],
      anims: list[AttackAnim],
      terrain: TerrainMap,
      sfx: SoundFX,
  ) -> bool:
    nearby_preds = [p for p in predators if p.alive and dist(self, p) < self.sense_radius * 1.25]
    if not nearby_preds:
      return False

    self._clear_goal()
    self.safety = max(0.0, self.safety - 1.4)
    target = min(nearby_preds, key=lambda p: dist(self, p))
    d = dist(self, target)
    ang = math.atan2(target.y - self.y, target.x - self.x)

    # Smart tower-hugging archers hold near guard towers and shoot outward
    tower = self._nearest_building(buildings, "guard_tower")
    if self.combat_style == "bow" and self.has_bow and self.arrows_left > 0:
      self.state = "shoot_bow"
      if tower and dist(self, tower) > 48 and d < 340:
        self.activity = "currently holding near guard tower to shoot"
        self.steer_toward(tower.x, tower.y, 1.4)
        self._move_human(0.95, terrain)
        return True
      self.activity = f"currently shooting outward at {target.species}"
      if self.attack_cooldown == 0:
        self._fire_aimed_arrow(target, arrows, anims, sfx)
      if d < 105 and not tower:
        self.steer_away(target.x, target.y, 1.0)
      self._move_human(0.85, terrain)
      return True

    brave = self.job == "guard" or "Brave" in self.traits or self.combat_style == "sword"
    if (self.weapon_tier > 0 or brave) and d < 110 and self.energy > 15:
      self.state = "sword_fight"
      self.activity = f"currently fighting a {target.species}"
      self.steer_toward(target.x, target.y, 1.45)
      if d < 20 and self.attack_cooldown == 0:
        dmg = 9.0 + self.melee_skill * 1.1 + self.weapon_tier * 8.5 + self.level * 2.5
        target.hp -= dmg
        self.energy = max(0.0, self.energy - 3.0)
        self.melee_skill = min(30.0, self.melee_skill + 0.15)
        anims.append(AttackAnim(target.x, target.y, ang, "slash", ttl=14, max_ttl=14, radius=22))
        sfx.play("slash")
        self.attack_cooldown = 48
        if target.hp <= 0:
          target.alive = False
          self.memory.kills += 1
          self.gain_xp(45.0)
      self._move_human(1.05, terrain)
      return True

    self.state = "flee"
    self.activity = f"currently fleeing from a {target.species}"
    self.steer_away(target.x, target.y, 1.9)
    self.steer_toward(self.home.x, self.home.y, 1.1)
    self._move_human(1.12, terrain)
    return True