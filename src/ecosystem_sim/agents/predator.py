import math
import random
from ..config import SIM_TIME_SCALE
from ..fx import AttackAnim
from ..world import Corpse
from .base import Agent, dist


class Predator(Agent):

  def __init__(self, x: float, y: float, species: str = "wolf"):
    self.species = species
    cfg = {
        "wolf": (1.55, 195.0, 72.0, 8),
        "lion": (1.45, 220.0, 105.0, 10),
        "bear": (1.15, 175.0, 145.0, 12),
    }[species]
    speed, sense, hp, radius = cfg
    super().__init__(x, y, speed=speed, sense_radius=sense)
    self.hp = hp
    self.max_hp = hp
    self.radius = radius
    self.attack_cooldown = 0
    self.pounce_cooldown = 0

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

    night_mult = 1.25 if is_night else 1.0
    self.decay_needs(
        energy_rate=0.015 * night_mult,
        hunger_rate=0.024 * night_mult,
        thirst_rate=0.022,
    )
    if not self.alive:
      return

    if self.thirst < 38 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      self.state = "drink"
      self.activity = "currently drinking water"
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.3)
        self.move(0.9)
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
      return

    # Wolf pack swarming: coordinate toward nearby packmates' targets
    pack_target = None
    if self.species == "wolf":
      pack = [p for p in predators if p.alive and p.species == "wolf" and p is not self and dist(self, p) < 260]
      for mate in pack:
        self.steer_toward(mate.x, mate.y, 0.35)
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
        self.move(1.35)
        return

      self.state = "hunt"
      self.activity = f"currently stalking {getattr(target, 'species', 'human')}"
      self.steer_toward(target.x, target.y, 1.45)
      if d < self.radius + getattr(target, "radius", 7) + 8 and self.attack_cooldown == 0:
        dmg = {"wolf": 9.5, "lion": 16.0, "bear": 21.0}[self.species]
        if hasattr(target, "hp"):
          target.hp -= dmg
          if target.hp <= 0:
            target.alive = False
        elif hasattr(target, "apply_injury"):
          target.apply_injury(dmg, source=self.species)
        else:
          target.alive = False
        self.hunger = min(100.0, self.hunger + 16.0)
        self.gain_xp(18.0)
        anims.append(AttackAnim(target.x, target.y, ang, "bite", ttl=12, max_ttl=12, radius=18))
        self.attack_cooldown = 55
      self.move(1.12 if self.species == "wolf" else 1.0)
      return

    self.state = "prowl"
    self.activity = "currently prowling"
    self.wander(0.35)
    self.move(0.65)