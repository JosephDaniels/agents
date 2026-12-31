import random
from ..audio import SoundFX
from ..buildings import Building
from ..economy import VillageEconomy
from ..terrain import TerrainMap
from ..world import FiberPatch, Fish, FishingLine, Tree
from .base import dist

SHELTER_KINDS = ("a_frame", "lean_to", "shack")


class HumanNeedsMixin:

  def _init_needs_and_goals(self) -> None:
    self.faction: str = "village"  # "village" or "forest_tribe"
    self.comfort: float = 65.0
    self.fulfillment: float = 55.0
    self.warmth: float = 75.0

    self.clothing_type: str = "none"  # "none", "plant_fiber", "wool"
    self.clothing_quality: float = 0.0
    self.fiber_inventory: float = 0.0
    self.wool_inventory: float = 0.0

    self.personal_shelter: Building | None = None
    self.sleeping: bool = False
    self.sleep_spot: str = "none"  # "bed", "shelter"

    self.fishing_timer: int = 0
    self.fishing_target: Fish | None = None

    self.short_term_goal: str = "settle in"
    self.long_term_goal: str = random.choice((
        "build a warm home & family",
        "master the bow & protect kin",
        "stockpile grain & ore",
        "forge friendships across the valley",
        "live wild off the forest",
    ))

  def _craft_clothing_if_possible(self, sfx: SoundFX) -> bool:
    if self.wool_inventory >= 6.0 and (
        self.clothing_type != "wool" or self.clothing_quality < 60
    ):
      self.wool_inventory -= 6.0
      self.clothing_type = "wool"
      self.clothing_quality = 90.0
      self.comfort = min(100.0, self.comfort + 18.0)
      self.fulfillment = min(100.0, self.fulfillment + 8.0)
      sfx.play("craft")
      return True
    if self.fiber_inventory >= 6.0 and self.clothing_type == "none":
      self.fiber_inventory -= 6.0
      self.clothing_type = "plant_fiber"
      self.clothing_quality = 55.0
      self.comfort = min(100.0, self.comfort + 10.0)
      sfx.play("craft")
      return True
    return False

  def _ensure_basic_shelter(
      self,
      trees: list[Tree],
      buildings: list[Building],
      sfx: SoundFX,
  ) -> bool:
    if self.personal_shelter and self.personal_shelter.completed:
      return False
    if self.carried_wood < 10.0 and not trees:
      return False

    if self.carried_wood < 10.0 and trees:
      tree = min(trees, key=lambda t: dist(self, t))
      self.state = "chop_shelter_wood"
      self.short_term_goal = "gather wood for shelter"
      self.activity = "currently chopping wood for a basic shelter"
      if dist(self, tree) > tree.radius + 10:
        self.steer_toward(tree.x, tree.y, 1.0)
        self._move_human(0.85, self._last_terrain)
      else:
        taken = min(tree.wood, 10.0)
        tree.wood -= taken
        self.carried_wood += taken
        sfx.play("build")
      return True

    kind = random.choice(SHELTER_KINDS)
    shelter = Building(
        kind,
        self.x + random.uniform(-16, 16),
        self.y + random.uniform(-16, 16),
        radius=15,
        progress=100.0,
        active_task=f"{self.name.split()[0]}'s {kind.replace('_', ' ')}",
    )
    self.carried_wood -= 10.0
    self.personal_shelter = shelter
    buildings.append(shelter)
    self.fulfillment = min(100.0, self.fulfillment + 14.0)
    sfx.play("build")
    return True

  def _find_indoor_sleep_target(
      self, buildings: list[Building]
  ) -> tuple[Building | None, str]:
    if self.faction == "village":
      indoor = [
          b
          for b in buildings
          if b.completed and b.kind in ("house", "tavern")
      ]
      if self.home and self.home.completed:
        indoor.append(self.home)
      if indoor:
        chosen = min(indoor, key=lambda b: dist(self, b))
        return chosen, "bed"
    shelters = [
        b
        for b in buildings
        if b.completed and b.kind in ("a_frame", "lean_to", "shack", "house")
    ]
    if self.personal_shelter and self.personal_shelter.completed:
      shelters.append(self.personal_shelter)
    if shelters:
      return min(shelters, key=lambda b: dist(self, b)), "shelter"
    return None, "none"

  def _step_sleep_cycle(
      self,
      buildings: list[Building],
      terrain: TerrainMap,
      is_night: bool,
  ) -> bool:
    wants_sleep = self.energy < 24.0 or (is_night and self.energy < 65.0)

    if self.sleeping:
      target, spot = self._find_indoor_sleep_target(buildings)
      if target is None:
        self.sleeping = False
        self.sleep_spot = "none"
        return False
      # Keep the sleeper tucked inside the building/shelter
      self.x = target.x + random.uniform(-4, 4)
      self.y = target.y + random.uniform(-4, 4)
      self.vx = self.vy = 0.0
      self._step_frames_left = 0
      recovery = 0.68 if spot == "bed" else 0.48
      self.energy = min(100.0, self.energy + recovery)
      self.injury = max(0.0, self.injury - 0.28)
      self.comfort = min(100.0, self.comfort + 0.22)
      self.activity = (
          f"sleeping indoors in {target.kind.replace('_', ' ')}"
      )
      if self.energy >= 92.0 and not (is_night and self.energy < 55.0):
        self.sleeping = False
        self.sleep_spot = "none"
      return True

    if not wants_sleep:
      return False

    target, spot = self._find_indoor_sleep_target(buildings)
    if target is None:
      return False

    if dist(self, target) > target.radius * 0.65:
      self.state = "walk_to_house"
      self.short_term_goal = f"enter {target.kind.replace('_', ' ')} to sleep"
      self.activity = f"heading inside {target.kind.replace('_', ' ')}"
      self.steer_toward(target.x, target.y, 1.35)
      self._move_human(0.95, terrain)
      return True

    self.sleeping = True
    self.sleep_spot = spot
    self.state = "sleep"
    self.short_term_goal = "sleep indoors"
    self.x, self.y = target.x, target.y
    self.vx = self.vy = 0.0
    return True

  def _step_fishing(
      self,
      fish_list: list[Fish],
      fishing_lines: list[FishingLine],
      economy: VillageEconomy,
      terrain: TerrainMap,
      sfx: SoundFX,
  ) -> bool:
    if self.fishing_timer > 0:
      self.fishing_timer -= 1
      self.state = "fishing_wait"
      self.short_term_goal = "baiting & waiting for a bite"
      self.activity = "baiting line and waiting for a fish"
      self.vx = self.vy = 0.0
      if self.fishing_timer == 0:
        caught = (
            self.fishing_target
            if (self.fishing_target in fish_list and random.random() < 0.58)
            else None
        )
        if caught is not None:
          fishing_lines.append(
              FishingLine(
                  self.id, self.x, self.y, caught.x, caught.y, ttl=30
              )
          )
          sfx.play("splash")
          economy.food_stock += caught.nutrition
          fish_list.remove(caught)
          self.fulfillment = min(100.0, self.fulfillment + 6.0)
          self.gain_xp(7.0)
          self.activity = "reeled in a fish"
        else:
          self.activity = "line came up empty (no bite)"
        self.fishing_target = None
      return True

    if self.job != "fisherman" or not fish_list:
      return False

    target_fish = min(fish_list, key=lambda f: dist(self, f))
    if dist(self, target_fish) > 36:
      self.state = "fishing_approach"
      self.short_term_goal = "reach pond to cast"
      self.activity = "walking to pond edge"
      self.steer_toward(target_fish.x, target_fish.y, 1.0)
      self._move_human(0.85, terrain)
      return True

    self.fishing_target = target_fish
    self.fishing_timer = random.randint(55, 115)
    fishing_lines.append(
        FishingLine(
            self.id, self.x, self.y, target_fish.x, target_fish.y, ttl=75
        )
    )
    sfx.play("splash")
    self.state = "fishing_bait"
    self.activity = "casting baited line"
    return True

  def _gather_fiber_if_needed(
      self,
      fiber_patches: list[FiberPatch],
      terrain: TerrainMap,
  ) -> bool:
    if (
        self.clothing_type == "wool"
        or self.fiber_inventory >= 8.0
        or not fiber_patches
    ):
      return False
    patch = min(fiber_patches, key=lambda p: dist(self, p))
    if dist(self, patch) > self.sense_radius * 1.1:
      return False
    self.state = "gather_fiber"
    self.short_term_goal = "collect plant fibers for clothing"
    self.activity = "gathering plant fibers"
    if dist(self, patch) > 12:
      self.steer_toward(patch.x, patch.y, 1.0)
      self._move_human(0.85, terrain)
    else:
      take = min(patch.fiber, 6.0)
      patch.fiber -= take
      self.fiber_inventory += take
    return True