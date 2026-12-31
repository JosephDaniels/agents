from dataclasses import dataclass


@dataclass
class Building:
  kind: str  # town_hall, campfire, blacksmith, guard_tower, house, silo, warehouse, mill, pen, church, tavern
  x: float
  y: float
  radius: float = 22.0
  progress: float = 100.0
  cooldown: int = 0
  wheat_stored: float = 0.0
  flour_stored: float = 0.0
  wood_stored: float = 0.0
  ore_stored: float = 0.0
  hides_stored: float = 0.0
  active_task: str = "idle"

  @property
  def completed(self) -> bool:
    return self.progress >= 100.0