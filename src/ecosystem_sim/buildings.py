from dataclasses import dataclass


@dataclass
class Building:
  kind: str  # house, town_hall, campfire, blacksmith, guard_tower, silo, warehouse, mill, bakery, tanning_shop, pen, church, tavern
  x: float
  y: float
  radius: float = 22.0
  progress: float = 100.0
  cooldown: int = 0
  occupants: int = 0
  wheat_stored: float = 0.0
  flour_stored: float = 0.0
  dough_stored: float = 0.0
  bread_stored: float = 0.0
  wood_stored: float = 0.0
  ore_stored: float = 0.0
  hides_stored: float = 0.0
  leather_stored: float = 0.0
  active_task: str = "idle"

  @property
  def completed(self) -> bool:
    return self.progress >= 100.0