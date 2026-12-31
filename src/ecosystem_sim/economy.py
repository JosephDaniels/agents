from dataclasses import dataclass, field
from .buildings import Building
from .config import BUILDING_COSTS


@dataclass
class VillageEconomy:
  wood: float = 45.0
  ore: float = 30.0
  food_stock: float = 30.0
  build_queue: list[Building] = field(default_factory=list)

  def can_afford_building(self, kind: str) -> bool:
    cost = BUILDING_COSTS.get(kind)
    if not cost:
      return False
    return self.wood >= cost["wood"] and self.ore >= cost["ore"]

  def queue_building(self, kind: str, x: float, y: float) -> bool:
    if not self.can_afford_building(kind):
      return False
    cost = BUILDING_COSTS[kind]
    self.wood -= cost["wood"]
    self.ore -= cost["ore"]
    self.build_queue.append(Building(kind=kind, x=x, y=y, progress=0.0))
    return True

  def can_craft_arrows(self) -> bool:
    return self.wood >= 2.0 and self.ore >= 1.0

  def craft_arrows(self, count: int = 10) -> int:
    if not self.can_craft_arrows():
      return 0
    self.wood -= 2.0
    self.ore -= 1.0
    return count

  def can_craft_weapon(self) -> bool:
    return self.wood >= 5.0 and self.ore >= 5.0

  def craft_weapon(self) -> bool:
    if not self.can_craft_weapon():
      return False
    self.wood -= 5.0
    self.ore -= 5.0
    return True