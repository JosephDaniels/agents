import math
import random
from ..config import HEIGHT, SIM_TIME_SCALE, WIDTH


def dist(a, b) -> float:
  return math.hypot(a.x - b.x, a.y - b.y)


def clamp(val: float, lo: float, hi: float) -> float:
  return max(lo, min(hi, val))


class Agent:

  def __init__(self, x: float, y: float, speed: float, sense_radius: float):
    self.x = x
    self.y = y
    self.speed = speed
    self.sense_radius = sense_radius
    self.vx = random.uniform(-1, 1)
    self.vy = random.uniform(-1, 1)

    self.energy = random.uniform(70, 100)
    self.hunger = random.uniform(70, 100)
    self.thirst = random.uniform(70, 100)
    self.safety = 100.0
    self.alive = True
    self.state = "idle"
    self.activity = "currently walking"

    self.level = 1
    self.xp = 0.0
    self.xp_to_next = 100.0

  def gain_xp(self, amount: float) -> bool:
    self.xp += amount
    leveled = False
    while self.xp >= self.xp_to_next:
      self.xp -= self.xp_to_next
      self.level += 1
      self.xp_to_next *= 1.35
      leveled = True
    return leveled

  def steer_toward(self, tx: float, ty: float, weight: float = 1.0) -> None:
    dx, dy = tx - self.x, ty - self.y
    d = math.hypot(dx, dy)
    if d > 0:
      self.vx += (dx / d) * weight
      self.vy += (dy / d) * weight

  def steer_away(self, tx: float, ty: float, weight: float = 1.0) -> None:
    dx, dy = self.x - tx, self.y - ty
    d = math.hypot(dx, dy)
    if d > 0:
      self.vx += (dx / d) * weight
      self.vy += (dy / d) * weight

  def wander(self, strength: float = 0.25) -> None:
    angle = math.atan2(self.vy, self.vx) + random.uniform(-strength, strength)
    self.vx += math.cos(angle) * 0.35
    self.vy += math.sin(angle) * 0.35

  def move(self, mult: float = 1.0) -> None:
    mag = math.hypot(self.vx, self.vy)
    if mag > 0:
      self.vx /= mag
      self.vy /= mag
    step_speed = self.speed * mult * SIM_TIME_SCALE
    self.x += self.vx * step_speed
    self.y += self.vy * step_speed

    if self.x < 14 or self.x > WIDTH - 14:
      self.vx *= -1
      self.x = clamp(self.x, 14, WIDTH - 14)
    if self.y < 14 or self.y > HEIGHT - 14:
      self.vy *= -1
      self.y = clamp(self.y, 14, HEIGHT - 14)

  def decay_needs(
      self,
      energy_rate: float = 0.02,
      hunger_rate: float = 0.025,
      thirst_rate: float = 0.03,
  ) -> None:
    s = SIM_TIME_SCALE
    self.energy = max(0.0, self.energy - energy_rate * s)
    self.hunger = max(0.0, self.hunger - hunger_rate * s)
    self.thirst = max(0.0, self.thirst - thirst_rate * s)
    if self.hunger <= 0 or self.thirst <= 0 or self.energy <= 0:
      self.alive = False