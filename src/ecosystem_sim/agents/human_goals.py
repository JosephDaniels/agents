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

  def _set_goal(
      self,
      key: str,
      duration: int,
      target=None,
      short_goal: str | None = None,
  ) -> None:
    self.goal_key = key
    self.goal_ticks = duration
    self.goal_target = target
    if short_goal is not None:
      self.short_term_goal = short_goal

  def _clear_goal(self) -> None:
    self.goal_key = None
    self.goal_ticks = 0
    self.goal_target = None

  def _run_active_goal(
      self,
      humans,
      livestock,
      foods,
      fruits,
      fiber_patches,
      trees,
      big_rocks,
      wheat_crops,
      resources,
      waters,
      corpses,
      ground_arrows,
      ground_items,
      buildings: list[Building],
      economy: VillageEconomy,
      terrain: TerrainMap,
      sfx: SoundFX,
  ) -> bool:
    if not self.goal_key:
      return False
    if self.goal_ticks <= 0:
      self._clear_goal()
      return False

    smith = self._nearest_building(buildings, "blacksmith")
    silo = self._nearest_building(buildings, "silo")
    warehouse = self._nearest_building(buildings, "warehouse")
    mill = self._nearest_building(buildings, "mill")
    bakery = self._nearest_building(buildings, "bakery")
    tannery = self._nearest_building(buildings, "tanning_shop")

    if self.goal_key == "heal_injury":
      shelter = self.goal_target or self.personal_shelter or self.home
      if shelter is None or self.injury <= 5.0:
        self._clear_goal()
        return False
      self.state = "heal_injury"
      if dist(self, shelter) > shelter.radius + 10:
        self.activity = "heading to shelter to patch up injuries"
        self.steer_toward(shelter.x, shelter.y, 1.35)
        self._move_human(0.9, terrain)
      else:
        self.activity = "patching up injuries"
        self.injury = max(0.0, self.injury - 0.35)
        if self.injury <= 5.0:
          self._clear_goal()
      return True

    if self.goal_key == "drink":
      w = self.goal_target
      if w is None or self.thirst >= 92.0:
        self._clear_goal()
        return False
      self.state = "drink"
      self.activity = "currently drinking water"
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.4)
        self._move_human(0.95, terrain)
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
        if self.thirst >= 92.0:
          self._clear_goal()
      return True

    if self.goal_key == "eat_stock":
      hall = self.goal_target or self._nearest_building(buildings, "town_hall") or self.home
      if hall is None or self.hunger >= 85.0 or economy.food_stock < 10:
        self._clear_goal()
        return False
      self.state = "eat_stock"
      self.activity = "eating at town hall"
      if dist(self, hall) > hall.radius + 8:
        self.steer_toward(hall.x, hall.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        economy.food_stock -= 10
        self.hunger = min(100.0, self.hunger + 45)
        self.comfort = min(100.0, self.comfort + 8.0)
        if self.hunger >= 85.0 or economy.food_stock < 10:
          self._clear_goal()
      return True

    if self.goal_key == "forage_fruit":
      fr = self.goal_target
      if fr is None or fr not in fruits:
        self._clear_goal()
        return False
      self.state = "forage_fruit"
      self.activity = "picking wild fruit"
      if dist(self, fr) > 12:
        self.steer_toward(fr.x, fr.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        self.hunger = min(100.0, self.hunger + fr.nutrition)
        fruits.remove(fr)
        self._clear_goal()
      return True

    if self.goal_key == "forage":
      f = self.goal_target
      if f is None or f not in foods:
        self._clear_goal()
        return False
      self.state = "forage"
      self.activity = "foraging for food"
      if dist(self, f) >= 12:
        self.steer_toward(f.x, f.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        self.hunger = min(100.0, self.hunger + f.amount)
        foods.remove(f)
        self._clear_goal()
      return True

    if self.goal_key == "butcher":
      corpse = self.goal_target
      if corpse is None or corpse not in corpses or not corpse.alive or corpse.meat <= 0:
        self._clear_goal()
        return False
      self.state = "butcher"
      self.activity = f"butchering a {corpse.kind}"
      if dist(self, corpse) > corpse.radius + 12:
        self.steer_toward(corpse.x, corpse.y, 1.3)
        self._move_human(1.0, terrain)
      else:
        cut = min(corpse.meat, 18.0)
        corpse.meat -= cut
        economy.food_stock += cut * 0.8
        self.hunger = min(100.0, self.hunger + cut * 0.9)
        self.hide_inventory += corpse.hides
        corpse.hides = 0.0
        self.fulfillment = min(100.0, self.fulfillment + 8.0)
        self.memory.butchered += 1
        self.gain_xp(10.0)
        if corpse.meat <= 0:
          self._clear_goal()
      return True

    if self.goal_key == "pick_arrow":
      ga = self.goal_target
      if ga is None or ga not in ground_arrows:
        self._clear_goal()
        return False
      self.state = "pick_arrow"
      self.activity = "reclaiming an arrow from the dirt"
      if dist(self, ga) > 12:
        self.steer_toward(ga.x, ga.y, 1.3)
        self._move_human(1.0, terrain)
      else:
        self.arrows_left += 1
        ground_arrows.remove(ga)
        self._clear_goal()
      return True

    if self.goal_key == "pick_loot":
      gi = self.goal_target
      if gi is None or gi not in ground_items:
        self._clear_goal()
        return False
      self.state = "pick_loot"
      self.activity = f"picking up {gi.kind}"
      if dist(self, gi) > 12:
        self.steer_toward(gi.x, gi.y, 1.2)
        self._move_human(0.95, terrain)
      else:
        if gi.kind == "sword":
          self.weapon_tier = max(self.weapon_tier, 1)
        elif gi.kind == "bow":
          self.has_bow = True
          self.arrows_left += 5
        elif gi.kind == "pickaxe":
          self.has_pickaxe = True
        elif gi.kind == "fiber":
          self.fiber_inventory += gi.value
        elif gi.kind == "wool":
          self.wool_inventory += gi.value
        elif gi.kind == "hide":
          self.hide_inventory += gi.value
        elif gi.kind == "wood":
          self.carried_wood += gi.value
        elif gi.kind == "ore":
          self.carried_ore += gi.value
        ground_items.remove(gi)
        self._clear_goal()
      return True

    if self.goal_key == "gather_fiber":
      patch = self.goal_target
      if (
          patch is None
          or patch not in fiber_patches
          or patch.fiber <= 0
          or self.fiber_inventory >= 8.0
          or self.clothing_type == "wool"
      ):
        self._clear_goal()
        return False
      self.state = "gather_fiber"
      self.activity = "gathering plant fibers"
      if dist(self, patch) > 12:
        self.steer_toward(patch.x, patch.y, 1.0)
        self._move_human(0.85, terrain)
      else:
        take = min(patch.fiber, 6.0)
        patch.fiber -= take
        self.fiber_inventory += take
        if self.fiber_inventory >= 8.0 or patch.fiber <= 0:
          self._clear_goal()
      return True

    if self.goal_key == "shelter_wood":
      tree = self.goal_target
      if tree is None or tree not in trees or tree.wood <= 0 or self.carried_wood >= 10.0:
        self._clear_goal()
        return False
      self.state = "chop_shelter_wood"
      if dist(self, tree) > tree.radius + 10:
        self.activity = "walking to a tree for shelter wood"
        self.steer_toward(tree.x, tree.y, 1.0)
        self._move_human(0.85, terrain)
      else:
        self.vx = self.vy = 0.0
        self._step_frames_left = 0
        self.activity = "chopping wood for a basic shelter"
        taken = min(tree.wood, 0.28)
        tree.wood -= taken
        self.carried_wood += taken
        if self.goal_ticks % 28 == 0:
          sfx.play("build")
        if self.carried_wood >= 10.0:
          self._ensure_basic_shelter(trees, buildings, sfx)
          self._clear_goal()
      return True

    if self.goal_key == "tend_pen":
      animal = self.goal_target
      if animal is None or not getattr(animal, "alive", False) or animal.hunger >= 95.0:
        self._clear_goal()
        return False
      self.state = "tend_pen"
      self.activity = f"currently tending {animal.species}s in pen"
      if dist(self, animal) > 18:
        self.steer_toward(animal.x, animal.y, 1.1)
        self._move_human(0.85, terrain)
      else:
        animal.hunger = min(100.0, animal.hunger + 0.6)
        self.fulfillment = min(100.0, self.fulfillment + 0.08)
        if animal.hunger >= 95.0:
          self._clear_goal()
      return True

    if self.goal_key == "harvest_wheat":
      crop = self.goal_target
      if crop is None or crop not in wheat_crops or not crop.harvestable:
        self._clear_goal()
        return False
      self.state = "harvest_wheat"
      self.activity = "currently harvesting wheat"
      if dist(self, crop) > 14:
        self.steer_toward(crop.x, crop.y, 1.1)
        self._move_human(0.9, terrain)
      else:
        crop.growth = 0.0
        self.carried_wheat += 12.0
        self.fulfillment = min(100.0, self.fulfillment + 0.08)
        self._clear_goal()
      return True

    if self.goal_key == "grow_wheat":
      crop = self.goal_target
      if crop is None or crop not in wheat_crops or crop.harvestable:
        self._clear_goal()
        return False
      self.state = "grow_wheat"
      self.activity = "currently growing wheat"
      if dist(self, crop) > 14:
        self.steer_toward(crop.x, crop.y, 1.0)
        self._move_human(0.85, terrain)
      else:
        crop.growth = min(1.0, crop.growth + 0.025)
        self.fulfillment = min(100.0, self.fulfillment + 0.08)
        if crop.harvestable:
          self._clear_goal()
      return True

    if self.goal_key == "mine_rock":
      rock = self.goal_target
      if rock is None or rock not in big_rocks or rock.ore <= 0:
        self._clear_goal()
        return False
      if warehouse is not None and self.carried_ore >= 32.0:
        self._clear_goal()
        return False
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
        self.fulfillment = min(100.0, self.fulfillment + 0.08)
        sfx.play("craft")
        if rock.ore <= 0 or (warehouse is not None and self.carried_ore >= 32.0):
          self._clear_goal()
      return True

    if self.goal_key == "chop_tree":
      tree = self.goal_target
      if tree is None or tree not in trees or tree.wood <= 0:
        self._clear_goal()
        return False
      if warehouse is not None and self.carried_wood >= 28.0:
        self._clear_goal()
        return False
      self.state = "chop_tree"
      if dist(self, tree) > tree.radius + 10:
        self.activity = "walking to a tree to chop"
        self.steer_toward(tree.x, tree.y, 1.0)
        self._move_human(0.85, terrain)
      else:
        self.vx = self.vy = 0.0
        self._step_frames_left = 0
        self.activity = "chopping a tree"
        taken = min(tree.wood, 0.28)
        tree.wood -= taken
        self.carried_wood += taken
        self.fulfillment = min(100.0, self.fulfillment + 0.02)
        if self.goal_ticks % 28 == 0:
          sfx.play("build")
        if tree.wood <= 0 or (warehouse is not None and self.carried_wood >= 28.0):
          self._clear_goal()
      return True

    if self.goal_key == "gather_resource":
      node = self.goal_target
      if node is None or node not in resources or node.amount <= 0:
        self._clear_goal()
        return False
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
        self.fulfillment = min(100.0, self.fulfillment + 0.08)
        if node.amount <= 0:
          self._clear_goal()
      return True

    if self.goal_key == "mount_horse":
      horse = self.goal_target
      mounted_ids = {
          id(h.mounted_horse) for h in humans if h is not self and h.mounted_horse is not None
      }
      if (
          self.mounted_horse is not None
          or horse is None
          or not getattr(horse, "alive", False)
          or id(horse) in mounted_ids
          or self.energy < 25
      ):
        self._clear_goal()
        return False
      self.state = "mount_horse"
      self.activity = "currently mounting a horse"
      if dist(self, horse) > 14:
        self.steer_toward(horse.x, horse.y, 1.2)
        self._move_human(1.0, terrain)
      else:
        self.mounted_horse = horse
        self._clear_goal()
      return True

    if self.goal_key in ("patrol", "walk"):
      self.state = self.goal_key
      self.activity = "patrolling" if self.goal_key == "patrol" else "walking"
      self.wander(0.25)
      self._move_human(0.65, terrain)
      return True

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
      dest = self.goal_target
      if dest not in buildings or not getattr(dest, "completed", False):
        dest = mill or silo
      if not dest or self.carried_wheat < 10:
        self._clear_goal()
        return False
      self.state = "haul_mill" if dest is mill else "haul_silo"
      self.activity = "hauling wheat to the mill" if dest is mill else "hauling wheat to silo"
      if dist(self, dest) > dest.radius + 12:
        self.steer_toward(dest.x, dest.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        if dest is mill:
          flour_made = self.carried_wheat * 0.8
          dest.wheat_stored = max(0.0, dest.wheat_stored)
          dest.flour_stored += flour_made
          economy.flour += flour_made
          dest.active_task = f"milling {self.name.split()[0]}'s wheat into flour"
        else:
          dest.wheat_stored += self.carried_wheat
          economy.wheat += self.carried_wheat
          dest.active_task = f"storing wheat from {self.name.split()[0]}"
        self.carried_wheat = 0.0
        sfx.play("craft")
        self._clear_goal()
      return True

    if self.goal_key == "fetch_flour":
      if not mill or mill.flour_stored < 6.0 or not waters or not bakery:
        self._clear_goal()
        return False
      self.state = "fetch_flour"
      if dist(self, mill) > mill.radius + 12:
        self.activity = "walking to mill for flour"
        self.steer_toward(mill.x, mill.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        take = min(mill.flour_stored, 10.0)
        mill.flour_stored -= take
        economy.flour = max(0.0, economy.flour - take)
        self.carried_flour += take
        mill.active_task = f"supplied flour to {self.name.split()[0]}"
        self._clear_goal()
      return True

    if self.goal_key == "fetch_water_for_dough":
      w = self.goal_target
      if w is None or self.carried_flour <= 0:
        self._clear_goal()
        return False
      self.state = "mix_dough"
      if dist(self, w) > w.radius + 6:
        self.activity = "bringing flour to pond for water"
        self.steer_toward(w.x, w.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        self.vx = self.vy = 0.0
        self._step_frames_left = 0
        self.activity = "mixing flour and water into dough"
        dough_made = self.carried_flour * 1.2
        self.carried_dough += dough_made
        self.carried_flour = 0.0
        self.carried_water = 0.0
        economy.dough += dough_made
        sfx.play("splash")
        self._clear_goal()
      return True

    if self.goal_key == "bake_dough":
      if not bakery or self.carried_dough <= 0:
        self.bake_timer = 0
        self._clear_goal()
        return False
      self.state = "bake_bread"
      if dist(self, bakery) > bakery.radius + 12:
        self.activity = "carrying dough to the bakery"
        self.steer_toward(bakery.x, bakery.y, 1.3)
        self._move_human(0.95, terrain)
      else:
        self.vx = self.vy = 0.0
        self._step_frames_left = 0
        self.activity = "baking bread at bakery"
        if self.bake_timer == 0:
          self.bake_timer = 110
          bakery.dough_stored += self.carried_dough
          bakery.active_task = f"baking {self.name.split()[0]}'s dough"
        self.bake_timer -= 1
        if self.bake_timer <= 0:
          bread_made = max(1.0, round(self.carried_dough * 0.65))
          bakery.dough_stored = max(0.0, bakery.dough_stored - self.carried_dough)
          bakery.bread_stored += bread_made
          economy.dough = max(0.0, economy.dough - self.carried_dough)
          economy.bread += bread_made
          economy.food_stock += bread_made * 8.0
          self.carried_dough = 0.0
          bakery.active_task = f"fresh bread by {self.name.split()[0]}"
          self.fulfillment = min(100.0, self.fulfillment + 10.0)
          self.gain_xp(14.0)
          sfx.play("craft")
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

    self._clear_goal()
    return False

  def _pick_job_goal(
      self,
      livestock,
      wheat_crops,
      trees,
      big_rocks,
      resources,
      fish_list,
      fishing_lines: list[FishingLine],
      economy: VillageEconomy,
      sfx: SoundFX,
  ) -> bool:
    if self.job == "farmer":
      if livestock and random.random() < 0.45:
        animal = min(livestock, key=lambda a: dist(self, a))
        if animal.hunger < 95.0:
          self._set_goal(
              "tend_pen",
              duration=300,
              target=animal,
              short_goal=f"tend {animal.species}s in pen",
          )
          return True
      if wheat_crops:
        crop = min(wheat_crops, key=lambda c: dist(self, c))
        if crop.harvestable:
          self._set_goal(
              "harvest_wheat",
              duration=360,
              target=crop,
              short_goal="harvest ripe wheat",
          )
          return True
        self._set_goal(
            "grow_wheat",
            duration=300,
            target=crop,
            short_goal="tend wheat crop",
        )
        return True

    if self.job == "fisherman" and fish_list:
      target_fish = min(fish_list, key=lambda f: dist(self, f))
      self.state = "fishing"
      self.short_term_goal = "fish in pond"
      self.activity = "currently fishing in pond"
      if dist(self, target_fish) <= 30:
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
        self._set_goal(
            "mine_rock",
            duration=420,
            target=rock,
            short_goal="mine ore from rock" if self.has_pickaxe else "chip ore from rock",
        )
        return True

    if trees:
      tree = min(trees, key=lambda t: dist(self, t))
      if dist(self, tree) < self.sense_radius * 1.3:
        self._set_goal(
            "chop_tree",
            duration=1200,
            target=tree,
            short_goal="chop tree for wood",
        )
        return True

    if resources:
      node = min(resources, key=lambda item: dist(self, item))
      if dist(self, node) < self.sense_radius * 1.25:
        self._set_goal(
            "gather_resource",
            duration=360,
            target=node,
            short_goal=f"gather {node.kind}",
        )
        return True

    return False