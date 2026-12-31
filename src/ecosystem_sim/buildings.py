from dataclasses import dataclass


@dataclass
class Building:
  kind: str  # campfire, blacksmith, guard_tower, town_hall, house, church, tavern
  x: float
  y: float
  radius: float = 22.0
  progress: float = 100.0
  cooldown: int = 0

  @property
  def completed(self) -> bool:
    return self.progress >= 100.0