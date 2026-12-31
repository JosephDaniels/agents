import random
from ..audio import SoundFX
from ..buildings import Building
from ..economy import VillageEconomy
from ..terrain import TerrainMap
from ..world import FishingLine
from .base import dist


class HumanGoalMixin:

  def _nearest_building(self, buildings: list[Building], kind: str, completed_only: bool = True):
    matches = [b for b in buildings if b.kind == kind and (not completed_only or b.completed)]
    if not matches:
      return None
    return min(matches, key=lambda b: dist(self, b))

  def _set_goal(self, key: str, duration: int, target=None) -> None:
    self.goal_key = key
    self.goal_ticks = duration
    self.goal_target = target

  def _clear_goal(self) -> None:
    self.goal_key = None
    self.goal_ticks = 0
    self.goal_target = None

  def _run_active_goal(
      self,
      buildings: list[Building],
      economy: VillageEconomy,
      terrain: TerrainMap,
      sfx: SoundFX,
  ) -> bool:
    if self.goal_ticks <= 0 or not self.goal_key:
      return False

    smith = self._nearest_building(buildings, "blacksmith")
    silo = self._nearest_building(buildings, "silo")
    warehouse = self._nearest_building(buildings, "warehouse")
    mill = self._nearest_building(buildings, "mill")
    tannery = self._nearest_building(buildings, "tanning_shop")

    if self.goal_key == "fetch_arrows":
      if not smith or not economy.can_craft_arrows():
        self._clear_goal()
        return False
      self.state = "fetch_arrows"
      self.activity = "currently running to get arrows"
      if dist(self, smith) > smith.radius + 14:
        self.steer_toward(smith.x, smith.y, 1.55)
        self._move_human(1.15, terrain)
      else:
        self.arrows_left += economy.craft_arrows(10)
        smith.active_task = f"supplied arrows to {self.name.split()[0]}"
        sfx.play("craft")
        self._clear_goal()
      return True

    if self.goal_key == "haul_tannery":
      if not tannery or self.hide_inventory <= 0:
        self._clear_goal()
        return False
      self.state = "haul_tannery"
      self.activity = "currently hauling hides to tanning shop"
      if dist(self, tannery) > tannery.radius + 12:
        self.steer_toward(tannery.x, tannery.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        tannery.hides_stored += self.hide_inventory
        tannery.leather_stored += self.hide_inventory * 0.85
        economy.leather += self.hide_inventory * 0.85
        tannery.active_task = f"tanning {self.name.split()[0]}'s hides"
        self.hide_inventory = 0.0
        sfx.play("craft")
        self._clear_goal()
      return True

    if self.goal_key == "haul_wheat":
      dest = mill if (mill and economy.wheat >= 15) else silo
      if not dest or self.carried_wheat < 10:
        self._clear_goal()
        return False
      self.state = "haul_mill" if dest is mill else "haul_silo"
      self.activity = "currently hauling wheat to the mill" if dest is mill else "currently hauling wheat to silo"
      if dist(self, dest) > dest.radius + 12:
        self.steer_toward(dest.x, dest.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        if dest is mill:
          dest.flour_stored += self.carried_wheat * 0.8
          economy.flour += self.carried_wheat * 0.8
          economy.food_stock += self.carried_wheat * 1.1
          dest.active_task = f"milling {self.name.split()[0]}'s wheat"
        else:
          dest.wheat_stored += self.carried_wheat
          economy.wheat += self.carried_wheat
          dest.active_task = f"storing wheat from {self.name.split()[0]}"
        self.carried_wheat = 0.0
        self._clear_goal()
      return True

    if self.goal_key == "haul_warehouse":
      if not warehouse or (self.carried_wood <= 0 and self.carried_ore <= 0):
        self._clear_goal()
        return False
      self.state = "haul_warehouse"
      self.activity = "currently stockpiling in warehouse"
      if dist(self, warehouse) > warehouse.radius + 12:
        self.steer_toward(warehouse.x, warehouse.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        warehouse.wood_stored += self.carried_wood
        warehouse.ore_stored += self.carried_ore
        economy.wood += self.carried_wood
        economy.ore += self.carried_ore
        warehouse.active_task = f"stocked by {self.name.split()[0]}"
        self.carried_wood = self.carried_ore = 0.0
        self._clear_goal()
      return True

    if self.goal_key == "build":
      if not economy.build_queue:
        self._clear_goal()
        return False
      site = economy.build_queue[0]
      label = site.kind.replace("_", " ")
      self.state = f"build_{site.kind}"
      self.activity = f"currently building {label}"
      if dist(self, site) > site.radius + 12:
        self.steer_toward(site.x, site.y, 1.15)
        self._move_human(0.95, terrain)
      else:
        work = 0.55 + self.stats.intelligence * 0.02 + self.stats.strength * 0.015
        site.progress = min(100.0, site.progress + work)
        site.active_task = f"built by {self.name.split()[0]}"
        sfx.play("build")
        if site.completed:
          site.active_task = "operational"
          buildings.append(site)
          economy.build_queue.pop(0)
          self.gain_xp(25.0)
          self._clear_goal()
      return True

    if self.goal_key == "social":
      friend = self.goal_target
      if friend is None or not getattr(friend, "alive", False):
        self._clear_goal()
        return False
      rel = self.relations.get(friend.id, 0.0)
      hostile = rel < -20.0
      self.state = "rivalry" if hostile else "social"
      self.activity = (
          f"currently arguing with {friend.name.split()[0]}"
          if hostile
          else f"currently talking to {friend.name.split()[0]}"
      )
      if dist(self, friend) > 22:
        self.steer_toward(friend.x, friend.y, 0.85)
        self._move_human(0.75, terrain)
      else:
        delta = -1.6 if ("Stoic" in self.traits and random.random() < 0.25) else 0.8
        self.adjust_relation(friend, delta)
        self.social = min(100.0, self.social + 0.5)
        if self.relations.get(friend.id, 0.0) >= 25.0 and friend.id not in self.memory.allies:
          self.memory.allies.append(friend.id)
        if self.social >= 88:
          self._clear_goal()
      return True

    return False

  def _run_job_routine(
      self,
      livestock,
      wheat_crops,
      trees,
      big_rocks,
      resources,
      fish_list,
      fishing_lines: list[FishingLine],
      economy: VillageEconomy,
      terrain: TerrainMap,
      sfx: SoundFX,
  ) -> bool:
    if self.job == "farmer":
      if livestock and random.random() < 0.45:
        animal = min(livestock, key=lambda a: dist(self, a))
        self.state = "tend_pen"
        self.activity = f"currently tending {animal.species}s in pen"
        if dist(self, animal) > 18:
          self.steer_toward(animal.x, animal.y, 1.1)
          self._move_human(0.85, terrain)
        else:
          animal.hunger = min(100.0, animal.hunger + 0.6)
        return True
      if wheat_crops:
        crop = min(wheat_crops, key=lambda c: dist(self, c))
        if crop.harvestable:
          self.state = "harvest_wheat"
          self.activity = "currently harvesting wheat"
          if dist(self, crop) > 14:
            self.steer_toward(crop.x, crop.y, 1.1)
            self._move_human(0.9, terrain)
          else:
            crop.growth = 0.0
            self.carried_wheat += 12.0
          return True
        self.state = "grow_wheat"
        self.activity = "currently growing wheat"
        if dist(self, crop) > 14:
          self.steer_toward(crop.x, crop.y, 1.0)
          self._move_human(0.85, terrain)
        else:
          crop.growth = min(1.0, crop.growth + 0.025)
        return True

    if self.job == "fisherman" and fish_list:
      target_fish = min(fish_list, key=lambda f: dist(self, f))
      self.state = "fishing"
      self.activity = "currently fishing in pond"
      if dist(self, target_fish) > 30:
        self.steer_toward(target_fish.x, target_fish.y, 1.0)
        self._move_human(0.85, terrain)
      else:
        fishing_lines.append(FishingLine(self.id, self.x, self.y, target_fish.x, target_fish.y))
        sfx.play("splash")
        economy.food_stock += target_fish.nutrition
        fish_list.remove(target_fish)
        self.gain_xp(6.0)
      return True

    # Mine big rocks faster with a pickaxe
    if big_rocks and (self.has_pickaxe or random.random() < 0.35):
      rock = min(big_rocks, key=lambda r: dist(self, r))
      if dist(self, rock) < self.sense_radius * 1.4:
        self.state = "mine_rock"
        self.activity = "currently mining a big rock" if self.has_pickaxe else "currently chipping a big rock"
        if dist(self, rock) > rock.radius + 10:
          self.steer_toward(rock.x, rock.y, 1.0)
          self._move_human(0.85, terrain)
        else:
          yield_amt = 14.0 if self.has_pickaxe else 5.0
          taken = min(rock.ore, yield_amt)
          rock.ore -= taken
          self.carried_ore += taken
          self.energy = max(0.0, self.energy - (0.4 if self.has_pickaxe else 0.9))
          sfx.play("craft")
        return True

    if trees:
      tree = min(trees, key=lambda t: dist(self, t))
      if dist(self, tree) < self.sense_radius * 1.3:
        self.state = "chop_tree"
        self.activity = "currently chopping a tree"
        if dist(self, tree) > tree.radius + 10:
          self.steer_toward(tree.x, tree.y, 1.0)
          self._move_human(0.85, terrain)
        else:
          taken = min(tree.wood, 12.0)
          tree.wood -= taken
          self.carried_wood += taken
          sfx.play("build")
        return True

    if resources:
      node = min(resources, key=lambda item: dist(self, item))
      if dist(self, node) < self.sense_radius * 1.25:
        self.state = f"gather_{node.kind}"
        self.activity = f"currently gathering {node.kind}"
        if dist(self, node) > 14:
          self.steer_toward(node.x, node.y, 1.0)
          self._move_human(0.85, terrain)
        else:
          take = min(node.amount, 10.0)
          node.amount -= take
          if node.kind == "wood":
            self.carried_wood += take
          else:
            self.carried_ore += take
        return True

    return False