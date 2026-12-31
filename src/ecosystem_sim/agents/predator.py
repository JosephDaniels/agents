import math
import random
from ..config import SIM_TIME_SCALE
from ..fx import AttackAnim
from ..world import Corpse
from .base import Agent, dist, roll_attack_and_damage


class Predator(Agent):

  def __init__(self, x: float, y: float, species: str = "wolf"):
    self.species = species
    cfg = {
        "wolf": (1.68, 200.0, 72.0, 8, 1.15, 0.08),
        "lion": (1.58, 225.0, 105.0, 10, 1.25, 0.15),
        "bear": (1.42, 185.0, 210.0, 12, 1.38, 0.52),
    }[species]
    speed, sense, hp, radius, stride, arrow_res = cfg
    super().__init__(x, y, speed=speed, sense_radius=sense, stride_scale=stride)
    self.hp = hp
    self.max_hp = hp
    self.arrow_resistance = arrow_res
    self.radius = radius
    self.attack_cooldown = 0
    self.pounce_cooldown = 0
    self.is_alpha: bool = False
    self._hunt_target = None

  def update(
      self,
      predators,
      prey,
      livestock,
      humans,
      waters,
      corpses: list[Corpse],
      anims: list[AttackAnim],
      is_night: bool,
  ) -> None:
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1
    if self.pounce_cooldown > 0:
      self.pounce_cooldown -= 1
    if self.player_controlled:
      self.player_controlled = False
      return

    night_mult = 1.25 if is_night else 1.0
    self.decay_needs(
        energy_rate=0.015 * night_mult,
        hunger_rate=0.024 * night_mult,
        thirst_rate=0.022,
    )
    if not self.alive:
      return

    # Feed on nearby carcasses and commit until full or depleted
    if self.hunger < 96 and corpses:
      edible = [c for c in corpses if c.alive and c.meat > 0 and dist(self, c) < self.sense_radius]
      if edible:
        carcass = min(edible, key=lambda c: dist(self, c))
        if dist(self, carcass) > carcass.radius + self.radius + 6:
          self.state = "scavenge"
          self.activity = f"heading to feed on {carcass.kind} carcass"
          self.steer_toward(carcass.x, carcass.y, 1.3)
          self.move(0.95, gait="walk")
        else:
          self.state = "feed"
          bite = min(0.28, carcass.meat)
          carcass.meat -= bite
          self.hunger = min(100.0, self.hunger + bite * 1.1)
          self.activity = f"feeding on {carcass.kind} ({carcass.meat:.0f} meat left)"
        return

    if self.thirst < 58 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      self.state = "drink"
      self.activity = "gathering at water pool to drink"
      if dist(self, w) > w.radius + 10:
        self.steer_toward(w.x, w.y, 1.35)
        self.move(0.95, gait="walk")
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
      return

    # Wolf pack swarming: packmates trail behind the alpha and share its target
    pack_target = None
    alpha = None
    if self.species == "wolf":
      pack = [p for p in predators if p.alive and p.species == "wolf" and p is not self]
      alpha = next((p for p in pack if getattr(p, "is_alpha", False)), None)
      if not self.is_alpha and alpha is not None and dist(self, alpha) < 380:
        if getattr(alpha, "_hunt_target", None) and getattr(alpha._hunt_target, "alive", False):
          pack_target = alpha._hunt_target
        hmag = math.hypot(alpha.vx, alpha.vy) or 1.0
        hx, hy = alpha.vx / hmag, alpha.vy / hmag
        slot_x = alpha.x - hx * 30.0
        slot_y = alpha.y - hy * 30.0
        self.steer_toward(slot_x, slot_y, 0.95)
        for mate in pack:
          if dist(self, mate) < 16.0:
            self.steer_away(mate.x, mate.y, 0.65)
      else:
        for mate in pack:
          if dist(self, mate) < 260:
            self.steer_toward(mate.x, mate.y, 0.25)
            if getattr(mate, "_hunt_target", None) and getattr(mate._hunt_target, "alive", False):
              pack_target = mate._hunt_target
              break

    candidates = (
        [h for h in humans if h.alive]
        + [l for l in livestock if l.alive]
        + [a for a in prey if a.alive]
    )
    target = pack_target
    if target is None and candidates:
      nearest = min(candidates, key=lambda t: dist(self, t))
      if dist(self, nearest) < self.sense_radius * (1.25 if self.species == "wolf" else 1.0):
        target = nearest
    self._hunt_target = target

    if target is not None:
      d = dist(self, target)
      ang = math.atan2(target.y - self.y, target.x - self.x)

      # Lions pounce from mid-range when they have energy
      if self.species == "lion" and self.energy > 30 and 45 < d < 135 and self.pounce_cooldown == 0:
        self.state = "pounce"
        self.activity = f"currently pouncing on {getattr(target, 'species', 'human')}"
        self.x += math.cos(ang) * 34 * SIM_TIME_SCALE * 2.2
        self.y += math.sin(ang) * 34 * SIM_TIME_SCALE * 2.2
        self.energy = max(0.0, self.energy - 8.0)
        self.pounce_cooldown = 110
        anims.append(AttackAnim(target.x, target.y, ang, "claw", ttl=14, max_ttl=14, radius=24))
        self.move(1.35, gait="sprint")
        return

      self.state = "hunt"
      role = "alpha leading hunt on" if self.is_alpha else "stalking"
      self.activity = f"{role} {getattr(target, 'species', 'human')}"
      self.steer_toward(target.x, target.y, 1.45 if self.is_alpha else 1.05)
      if d < self.radius + getattr(target, "radius", 7) + 8 and self.attack_cooldown == 0:
        base_dmg = {"wolf": 9.5, "lion": 16.0, "bear": 21.0}[self.species]
        if self.is_alpha:
          base_dmg *= 1.25
        hit, dmg, injury_type = roll_attack_and_damage(self, target, base_dmg)
        if hit:
          if hasattr(target, "hp"):
            target.hp -= dmg
            if target.hp <= 0:
              target.alive = False
          elif hasattr(target, "apply_injury"):
            target.apply_injury(dmg, source=f"{self.species} {injury_type}")
          else:
            target.alive = False
          self.hunger = min(100.0, self.hunger + 10.0)
          self.gain_xp(18.0)
          anims.append(AttackAnim(target.x, target.y, ang, "bite", ttl=12, max_ttl=12, radius=18))
        self.attack_cooldown = 55
      hunt_speed = 1.15 if self.is_alpha else (1.06 if self.species == "wolf" else 1.0)
      self.move(hunt_speed, gait="run")
      return

    self.state = "prowl"
    if self.species == "wolf" and self.is_alpha:
      self.activity = "leading pack (alpha)"
    elif self.species == "wolf" and alpha is not None and dist(self, alpha) < 380:
      self.activity = "following alpha wolf"
    else:
      self.activity = "currently prowling"
    self.wander(0.35 if (self.is_alpha or alpha is None) else 0.12)
    self.move(0.72 if self.is_alpha else 0.65, gait="slow_walk")