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
class ResourceNode:
  kind: str  # "wood" or "ore"
  x: float
  y: float
  amount: float = 25.0
  radius: int = 6

  @classmethod
  def random_node(cls, kind: str) -> "ResourceNode":
    return cls(
        kind=kind,
        x=random.uniform(40, WIDTH - 40),
        y=random.uniform(40, HEIGHT - 40),
    )


@dataclass(frozen=True)
class WaterSource:
  x: float
  y: float
  radius: float


@dataclass
class Arrow:
  x: float
  y: float
  vx: float
  vy: float
  owner_id: int
  damage: float
  speed: float = 4.6
  ttl: int = 130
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