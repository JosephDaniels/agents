import math
from ..fx import AttackAnim
from .base import Agent, dist


class Predator(Agent):

  def __init__(self, x: float, y: float, species: str = "wolf"):
    self.species = species
    if species == "bear":
      speed, sense, radius, hp = 1.45, 130.0, 9, 220.0
    else:
      speed, sense, radius, hp = 1.9, 145.0, 6, 100.0
    super().__init__(x, y, speed=speed, sense_radius=sense)
    self.radius = radius
    self.hp = hp
    self.max_hp = hp
    self.attack_cooldown = 0

  def update(self, pack, prey_list, humans, waters, anims: list[AttackAnim], is_night: bool) -> None:
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1
    self.decay_needs(energy_rate=0.015, hunger_rate=0.02, thirst_rate=0.024)
    if self.hp <= 0:
      self.alive = False
    if not self.alive:
      return

    armed = [
        h for h in humans if h.alive and h.has_tool and dist(self, h) < 90
    ]
    if self.species == "wolf" and len(armed) >= 2:
      self.state = "retreat"
      for h in armed:
        self.steer_away(h.x, h.y, 1.9)
      self.move(1.05)
      return

    if self.thirst < 35 and waters:
      self.state = "drink"
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.3)
      else:
        self.thirst = min(100.0, self.thirst + 1.3)
      self.move(0.95)
      return

    if self.species == "wolf":
      packmates = [p for p in pack if p is not self and p.alive and dist(self, p) < 140]
      if packmates:
        px = sum(p.x for p in packmates) / len(packmates)
        py = sum(p.y for p in packmates) / len(packmates)
        self.steer_toward(px, py, 0.25)

    hunt_threshold = 90.0 if is_night else 72.0
    if self.hunger < hunt_threshold:
      targets = [a for a in prey_list if a.alive] + [
          h for h in humans if h.alive and not h.has_tool
      ]
      if targets:
        target = min(targets, key=lambda t: dist(self, t))
        d = dist(self, target)
        if d < self.sense_radius * (1.2 if is_night else 1.0):
          self.state = "hunt"
          self.steer_toward(target.x, target.y, 1.5)
          if d < self.radius + target.radius + 6 and self.attack_cooldown == 0:
            ang = math.atan2(target.y - self.y, target.x - self.x)
            anim_kind = "claw" if self.species == "bear" else "bite"
            anims.append(AttackAnim(target.x, target.y, ang, anim_kind, ttl=12, max_ttl=12, radius=18))
            target.alive = False
            self.hunger = min(100.0, self.hunger + 55.0)
            self.energy = min(100.0, self.energy + 15.0)
            self.attack_cooldown = 40
            if self.gain_xp(35.0):
              self.max_hp += 30.0
              self.hp = self.max_hp
          self.move(1.05)
          return

    self.state = "prowl"
    self.wander(0.22)
    self.move(0.7)