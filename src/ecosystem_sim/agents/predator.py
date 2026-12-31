import math
from ..fx import AttackAnim
from ..world import Corpse
from .base import Agent, dist


class Predator(Agent):

  def __init__(self, x: float, y: float, species: str = "wolf"):
    self.species = species  # "wolf", "lion", "bear"
    presets = {
        "wolf": (1.9, 145.0, 6, 105.0),
        "lion": (2.05, 155.0, 7, 145.0),
        "bear": (1.45, 130.0, 9, 220.0),
    }
    speed, sense, radius, hp = presets.get(species, presets["wolf"])
    super().__init__(x, y, speed=speed, sense_radius=sense)
    self.radius = radius
    self.hp = hp
    self.max_hp = hp
    self.attack_cooldown = 0

  def update(
      self,
      pack,
      prey_list,
      livestock,
      humans,
      waters,
      corpses: list[Corpse],
      anims: list[AttackAnim],
      is_night: bool,
  ) -> None:
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1
    self.decay_needs(energy_rate=0.015, hunger_rate=0.022, thirst_rate=0.024)
    if self.hp <= 0:
      self.alive = False
    if not self.alive:
      return

    armed_near = [h for h in humans if h.alive and h.has_tool and dist(self, h) < 110]
    hp_ratio = self.hp / max(1.0, self.max_hp)
    threat_score = (len(armed_near) * 0.45) + (1.0 - hp_ratio) * 1.15
    hunger_drive = (100.0 - self.hunger) / 100.0 * (1.25 if is_night else 1.0)

    if threat_score > hunger_drive + 0.35:
      self.activity = "fleeing armed humans"
      for h in armed_near:
        self.steer_away(h.x, h.y, 2.1)
      self.wander(0.2)
      self.move(1.15)
      return

    if self.thirst < 35 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.3)
      else:
        self.thirst = min(100.0, self.thirst + 1.3)
      self.activity = "drinking water"
      self.move(0.95)
      return

    scavenge = [c for c in corpses if c.alive and dist(self, c) < self.sense_radius * 1.2]
    if scavenge and self.hunger < 82:
      corpse = min(scavenge, key=lambda c: dist(self, c))
      self.activity = f"eating {corpse.kind} corpse"
      if dist(self, corpse) > corpse.radius + 8:
        self.steer_toward(corpse.x, corpse.y, 1.45)
        self.move(1.0)
      else:
        bite = min(corpse.meat, 16.0)
        corpse.meat -= bite
        self.hunger = min(100.0, self.hunger + bite * 1.2)
        self.energy = min(100.0, self.energy + 8.0)
      return

    if self.species in ("wolf", "lion"):
      packmates = [p for p in pack if p is not self and p.alive and dist(self, p) < 140]
      if packmates:
        px = sum(p.x for p in packmates) / len(packmates)
        py = sum(p.y for p in packmates) / len(packmates)
        self.steer_toward(px, py, 0.25)

    hunt_threshold = 90.0 if is_night else 72.0
    if self.hunger < hunt_threshold:
      targets = (
          [a for a in prey_list if a.alive]
          + [l for l in livestock if l.alive and l.species != "horse"]
          + [h for h in humans if h.alive and not h.has_tool]
      )
      if targets:
        target = min(targets, key=lambda t: dist(self, t))
        d = dist(self, target)
        if d < self.sense_radius * (1.2 if is_night else 1.0):
          target_name = getattr(target, "species", None) or getattr(target, "name", "prey")
          self.activity = f"hunting {target_name}"
          self.steer_toward(target.x, target.y, 1.5)
          if d < self.radius + target.radius + 6 and self.attack_cooldown == 0:
            ang = math.atan2(target.y - self.y, target.x - self.x)
            anim_kind = "claw" if self.species == "bear" else "bite"
            anims.append(AttackAnim(target.x, target.y, ang, anim_kind, ttl=12, max_ttl=12, radius=18))
            target.alive = False
            self.hunger = min(100.0, self.hunger + 45.0)
            self.energy = min(100.0, self.energy + 12.0)
            self.attack_cooldown = 44
            if self.gain_xp(35.0):
              self.max_hp += 30.0
              self.hp = self.max_hp
          self.move(1.05)
          return

    self.activity = "prowling"
    self.wander(0.22)
    self.move(0.7)