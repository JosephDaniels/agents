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

    # Discrete step-push cadence so movement reads as deliberate steps
    self._step_cooldown: int = random.randint(0, 8)
    self._step_vx: float = 0.0
    self._step_vy: float = 0.0
    self._step_frames_left: int = 0

    self.goal_key: str | None = None
    self.goal_ticks: int = 0
    self.goal_target = None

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

  def move(self, mult: float = 1.0, terrain=None) -> None:
    mag = math.hypot(self.vx, self.vy)
    if mag > 0:
      self.vx /= mag
      self.vy /= mag

    terrain_mult = terrain.speed_multiplier(self.x, self.y) if terrain else 1.0
    energy_mult = 0.55 + 0.45 * (self.energy / 100.0)

    if self._step_frames_left <= 0:
      if self._step_cooldown > 0:
        self._step_cooldown -= 1
        return
      # Push a discrete step forward, then pause briefly
      stride_speed = self.speed * mult * SIM_TIME_SCALE * terrain_mult * energy_mult * 1.45
      self._step_vx = self.vx * stride_speed
      self._step_vy = self.vy * stride_speed
      self._step_frames_left = 4
      self._step_cooldown = 7 if self.energy < 35 else 4

    self._step_frames_left -= 1
    self.x += self._step_vx
    self.y += self._step_vy

    if self.x < 16 or self.x > WIDTH - 16:
      self.vx *= -1
      self._step_vx *= -1
      self.x = clamp(self.x, 16, WIDTH - 16)
    if self.y < 16 or self.y > HEIGHT - 16:
      self.vy *= -1
      self._step_vy *= -1
      self.y = clamp(self.y, 16, HEIGHT - 16)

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