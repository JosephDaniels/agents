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
        x=random.uniform(40, WIDTH - 40),
        y=random.uniform(40, HEIGHT - 40),
    )


@dataclass
class Fruit:
  x: float
  y: float
  nutrition: float = 24.0
  radius: int = 4

  @classmethod
  def random_pos(cls) -> "Fruit":
    return cls(
        x=random.uniform(50, WIDTH - 50),
        y=random.uniform(50, HEIGHT - 50),
    )


@dataclass
class FiberPatch:
  x: float
  y: float
  fiber: float = 25.0
  radius: int = 5

  @classmethod
  def random_pos(cls) -> "FiberPatch":
    return cls(
        x=random.uniform(50, WIDTH - 50),
        y=random.uniform(50, HEIGHT - 50),
    )


@dataclass
class Tree:
  x: float
  y: float
  wood: float = 45.0
  radius: int = 9

  @classmethod
  def random_pos(cls) -> "Tree":
    return cls(
        x=random.uniform(60, WIDTH - 60),
        y=random.uniform(60, HEIGHT - 60),
    )


@dataclass
class BigRock:
  x: float
  y: float
  ore: float = 85.0
  radius: int = 16

  @classmethod
  def random_pos(cls) -> "BigRock":
    return cls(
        x=random.uniform(70, WIDTH - 70),
        y=random.uniform(70, HEIGHT - 70),
    )


@dataclass
class SmallRock:
  x: float
  y: float
  ore: float = 18.0
  radius: int = 6
  hauled: bool = False


@dataclass
class WheatCrop:
  x: float
  y: float
  growth: float = 1.0
  radius: int = 5

  @property
  def harvestable(self) -> bool:
    return self.growth >= 1.0


@dataclass
class ResourceNode:
  kind: str  # "wood" or "ore"
  x: float
  y: float
  amount: float = 35.0
  radius: int = 6

  @classmethod
  def random_node(cls, kind: str) -> "ResourceNode":
    return cls(
        kind=kind,
        x=random.uniform(50, WIDTH - 50),
        y=random.uniform(50, HEIGHT - 50),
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
    self.x += self.vx * 0.45
    self.y += self.vy * 0.45
    dx, dy = self.x - pond_x, self.y - pond_y
    d = math.hypot(dx, dy)
    if d > pond_radius - 8 and d > 0:
      nx, ny = -dx / d, -dy / d
      self.vx = self.vx * 0.4 + nx * 0.6
      self.vy = self.vy * 0.4 + ny * 0.6
      mag = math.hypot(self.vx, self.vy) or 1.0
      self.vx /= mag
      self.vy /= mag


@dataclass
class FishingLine:
  angler_id: int
  start_x: float
  start_y: float
  bob_x: float
  bob_y: float
  ttl: int = 45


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
  cause: str = "unknown"

  @property
  def alive(self) -> bool:
    return self.decay > 0.0


@dataclass
class Arrow:
  x: float
  y: float
  vx: float
  vy: float
  owner_id: int
  damage: float
  target_x: float
  target_y: float
  speed: float = 4.4
  max_range: float = 240.0
  traveled: float = 0.0
  ttl: int = 60
  alive: bool = True

  def update(self) -> None:
    self.x += self.vx * self.speed
    self.y += self.vy * self.speed
    self.traveled += self.speed
    self.ttl -= 1
    dist_to_aim = math.hypot(self.target_x - self.x, self.target_y - self.y)
    if (
        dist_to_aim <= self.speed * 1.35
        or self.traveled >= self.max_range
        or self.ttl <= 0
    ):
      if dist_to_aim <= self.speed * 1.35:
        self.x, self.y = self.target_x, self.target_y
      self.alive = False
    if self.x < 0 or self.x > WIDTH or self.y < 0 or self.y > HEIGHT:
      self.alive = False

  @property
  def angle(self) -> float:
    return math.atan2(self.vy, self.vx)


@dataclass
class GroundArrow:
  x: float
  y: float
  angle: float
  damage: float = 16.0
  ttl: int = 2400


@dataclass
class GroundItem:
  kind: str  # "sword", "bow", "pickaxe", "hide", "wood", "ore", "fiber", "wool"
  x: float
  y: float
  value: float = 1.0
  ttl: int = 2400