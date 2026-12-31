from dataclasses import dataclass
import math
import random
from .config import HEIGHT, WIDTH


@dataclass
class Food:
  x: float
  y: float
  amount: float = 40.0
  radius: int = 4

  @classmethod
  def random_pos(cls) -> "Food":
    return cls(
        x=random.uniform(30, WIDTH - 30),
        y=random.uniform(30, HEIGHT - 30),
    )


@dataclass
class WheatCrop:
  x: float
  y: float
  growth: float = 1.0  # 0.0 -> 1.0
  radius: int = 5

  @property
  def harvestable(self) -> bool:
    return self.growth >= 1.0


@dataclass
class ResourceNode:
  kind: str  # "wood" or "ore"
  x: float
  y: float
  amount: float = 30.0
  radius: int = 6

  @classmethod
  def random_node(cls, kind: str) -> "ResourceNode":
    return cls(
        kind=kind,
        x=random.uniform(40, WIDTH - 40),
        y=random.uniform(40, HEIGHT - 40),
    )


@dataclass
class Fish:
  pond_index: int
  x: float
  y: float
  vx: float
  vy: float
  nutrition: float = 28.0

  def step(self, pond_x: float, pond_y: float, pond_radius: float) -> None:
    if random.random() < 0.08:
      ang = math.atan2(self.vy, self.vx) + random.uniform(-0.6, 0.6)
      self.vx, self.vy = math.cos(ang), math.sin(ang)
    self.x += self.vx * 0.65
    self.y += self.vy * 0.65
    dx, dy = self.x - pond_x, self.y - pond_y
    d = math.hypot(dx, dy)
    if d > pond_radius - 8 and d > 0:
      nx, ny = -dx / d, -dy / d
      self.vx = self.vx * 0.4 + nx * 0.6
      self.vy = self.vy * 0.4 + ny * 0.6
      mag = math.hypot(self.vx, self.vy) or 1.0
      self.vx /= mag
      self.vy /= mag


@dataclass(frozen=True)
class WaterSource:
  x: float
  y: float
  radius: float


@dataclass
class Corpse:
  kind: str
  x: float
  y: float
  meat: float
  hides: float
  decay: float = 100.0
  radius: int = 7

  @property
  def alive(self) -> bool:
    return self.meat > 0.0 and self.decay > 0.0


@dataclass
class Arrow:
  x: float
  y: float
  vx: float
  vy: float
  owner_id: int
  damage: float
  speed: float = 5.4
  ttl: int = 120
  alive: bool = True

  def update(self) -> None:
    self.x += self.vx * self.speed
    self.y += self.vy * self.speed
    self.ttl -= 1
    if (
        self.ttl <= 0
        or self.x < 0
        or self.x > WIDTH
        or self.y < 0
        or self.y > HEIGHT
    ):
      self.alive = False

  @property
  def angle(self) -> float:
    return math.atan2(self.vy, self.vx)