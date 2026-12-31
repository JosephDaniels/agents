from dataclasses import dataclass, field
import random
from ..audio import SoundFX
from ..buildings import Building
from ..economy import VillageEconomy
from ..fx import AttackAnim
from ..terrain import TerrainMap
from ..world import (
    Arrow,
    BigRock,
    Corpse,
    FiberPatch,
    Fish,
    FishingLine,
    Food,
    Fruit,
    GroundArrow,
    GroundItem,
    Tree,
    WheatCrop,
)
from .base import Agent, dist
from .human_combat import HumanCombatMixin
from .human_goals import HumanGoalMixin
from .human_needs import HumanNeedsMixin

FIRST_NAMES = (
    "Greg", "Rowan", "Maren", "Torin", "Lyra", "Bram", "Sable",
    "Cael", "Nadia", "Oren", "Tamsin", "Garrick", "Vera", "Mara",
)
LAST_NAMES = (
    "Ashford", "Brook", "Crest", "Dunne", "Flint", "Hale",
    "Kestrel", "Morrow", "Reed", "Thorn", "Vale", "Wren",
)
TRAIT_POOL = (
    "Brave", "Generous", "Sharp-Eyed", "Studious",
    "Gregarious", "Stoic", "Restless", "Thrifty",
)


@dataclass
class Stats:
  strength: int
  dexterity: int
  constitution: int
  intelligence: int
  wisdom: int
  charisma: int

  @classmethod
  def roll(cls) -> "Stats":
    roll_stat = lambda: random.randint(6, 18)
    return cls(
        strength=roll_stat(),
        dexterity=roll_stat(),
        constitution=roll_stat(),
        intelligence=roll_stat(),
        wisdom=roll_stat(),
        charisma=roll_stat(),
    )


@dataclass
class SocietyMemory:
  reputation: float = 50.0
  meals_shared: int = 0
  kills: int = 0
  butchered: int = 0
  allies: list[int] = field(default_factory=list)


class Human(HumanCombatMixin, HumanGoalMixin, HumanNeedsMixin, Agent):
  _next_id = 1

  def __init__(self, x: float, y: float, home: Building, faction: str = "village"):
    self.id = Human._next_id
    Human._next_id += 1

    self.stats = Stats.roll()
    speed = 1.12 + (self.stats.dexterity - 10) * 0.022
    sense = 165.0 + (self.stats.wisdom - 10) * 4.5
    super().__init__(x, y, speed=speed, sense_radius=sense)

    self.name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
    self.traits = random.sample(TRAIT_POOL, k=2)
    self.job = self._pick_job()

    self.combat_style = (
        "bow"
        if (self.job == "hunter" or self.stats.dexterity >= self.stats.strength + 2)
        else "sword"
    )
    self.shooting_skill = max(1.0, self.stats.dexterity * 0.65 + random.uniform(0, 3))
    self.melee_skill = max(1.0, self.stats.strength * 0.7 + random.uniform(0, 3))

    self.home = home
    self.mounted_horse = None
    self.food_inventory = 0
    self.carried_wheat = 0.0
    self.carried_wood = 0.0
    self.carried_ore = 0.0
    self.hide_inventory = 0.0
    self.weapon_tier = 1 if self.combat_style == "sword" else 0
    self.has_bow = self.combat_style == "bow"
    self.has_pickaxe = self.stats.strength >= 11 or random.random() < 0.45
    self.arrows_left = 8 if self.has_bow else 0
    self.attack_cooldown = 0
    self.injury: float = 0.0
    self.social = 65.0 + (self.stats.charisma - 10) * 2.0
    self.relations: dict[int, float] = {}
    self.memory = SocietyMemory()
    self.radius = 7
    self._last_terrain: TerrainMap | None = None

    self._init_needs_and_goals()
    self.faction = faction

  @property
  def has_tool(self) -> bool:
    return self.weapon_tier > 0 or self.has_bow or self.has_pickaxe

  def apply_injury(self, amount: float, source: str = "hazard") -> None:
    self.injury = min(100.0, self.injury + amount)
    if self.injury >= 100.0:
      self.alive = False
      self.activity = f"fell to injuries from {source}"

  def adjust_relation(self, other: "Human", delta: float) -> None:
    cur = self.relations.get(other.id, 0.0)
    self.relations[other.id] = max(-100.0, min(100.0, cur + delta))
    rev = other.relations.get(self.id, 0.0)
    other.relations[self.id] = max(-100.0, min(100.0, rev + delta * 0.7))

  def relationship_summary(self, humans: list["Human"]) -> str:
    if not self.relations:
      return "none"
    by_id = {h.id: h.name.split()[0] for h in humans}
    friends = [f"{by_id.get(k, k)}({v:+.0f})" for k, v in self.relations.items() if v >= 20]
    rivals = [f"{by_id.get(k, k)}({v:+.0f})" for k, v in self.relations.items() if v <= -20]
    parts = []
    if friends:
      parts.append("Friends: " + ", ".join(friends[:3]))
    if rivals:
      parts.append("Rivals: " + ", ".join(rivals[:3]))
    return " | ".join(parts) if parts else "acquaintances"

  def _pick_job(self) -> str:
    scores = {
        "farmer": self.stats.wisdom * 0.8 + self.stats.constitution * 0.8 + self.stats.strength * 0.4,
        "hunter": self.stats.dexterity * 1.2 + self.stats.wisdom * 0.6,
        "guard": self.stats.strength * 1.2 + self.stats.constitution * 0.7,
        "cook": self.stats.intelligence * 0.9 + self.stats.charisma * 0.8,
        "fisherman": self.stats.wisdom * 1.1 + self.stats.dexterity * 0.7,
    }
    return max(scores, key=scores.get)

  def update(
      self,
      humans: list["Human"],
      predators,
      livestock,
      foods: list[Food],
      fruits: list[Fruit],
      fiber_patches: list[FiberPatch],
      trees: list[Tree],
      big_rocks: list[BigRock],
      wheat_crops: list[WheatCrop],
      resources,
      waters,
      fish_list: list[Fish],
      fishing_lines: list[FishingLine],
      corpses: list[Corpse],
      ground_arrows: list[GroundArrow],
      ground_items: list[GroundItem],
      buildings: list[Building],
      economy: VillageEconomy,
      arrows: list[Arrow],
      anims: list[AttackAnim],
      terrain: TerrainMap,
      sfx: SoundFX,
      is_night: bool,
  ) -> None:
    self._last_terrain = terrain
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1
    if self.goal_ticks > 0:
      self.goal_ticks -= 1

    con_factor = max(0.65, 1.25 - (self.stats.constitution - 10) * 0.03)
    self.decay_needs(
        energy_rate=0.014 * con_factor,
        hunger_rate=0.021 * con_factor,
        thirst_rate=0.025 * con_factor,
    )
    self.social = max(0.0, self.social - 0.012)
    self.fulfillment = max(0.0, self.fulfillment - 0.006)
    if not self.alive:
      return

    # Warmth from campfires / clothing / night
    near_fire = any(
        b.kind == "campfire" and b.completed and dist(self, b) < 135
        for b in buildings
    )
    cloth_bonus = {"none": 0.0, "plant_fiber": 0.14, "wool": 0.28}[self.clothing_type]
    if near_fire:
      self.warmth = min(100.0, self.warmth + 0.55)
      self.safety = min(100.0, self.safety + 0.35)
    else:
      drain = (0.14 if is_night else 0.04) * max(0.35, 1.0 - cloth_bonus)
      self.warmth = max(0.0, self.warmth - drain)

    if self._handle_combat(predators, buildings, arrows, anims, terrain, sfx):
      self.sleeping = False
      return

    if self._step_sleep_cycle(buildings, terrain, is_night):
      return

    if self._step_fishing(fish_list, fishing_lines, economy, terrain, sfx):
      return

    if self.injury >= 35.0:
      shelter = self.personal_shelter or self.home
      self.state = "heal_injury"
      self.short_term_goal = "recover from injury"
      if dist(self, shelter) > shelter.radius + 10:
        self.activity = "heading to shelter to patch up injuries"
        self.steer_toward(shelter.x, shelter.y, 1.35)
        self._move_human(0.9, terrain)
      else:
        self.activity = "patching up injuries"
        self.injury = max(0.0, self.injury - 0.35)
      return

    self._craft_clothing_if_possible(sfx)

    if self._run_active_goal(buildings, economy, terrain, sfx):
      return

    # Forest tribe members occasionally erect a basic shelter
    if self.faction == "forest_tribe" and self.personal_shelter is None and random.random() < 0.03:
      if self._ensure_basic_shelter(trees, buildings, sfx):
        return

    if self._gather_fiber_if_needed(fiber_patches, terrain):
      return

    smith = self._nearest_building(buildings, "blacksmith") if self.faction == "village" else None
    hall = self._nearest_building(buildings, "town_hall") or self.home
    silo = self._nearest_building(buildings, "silo") if self.faction == "village" else None
    warehouse = self._nearest_building(buildings, "warehouse") if self.faction == "village" else None
    mill = self._nearest_building(buildings, "mill") if self.faction == "village" else None
    tannery = self._nearest_building(buildings, "tanning_shop") if self.faction == "village" else None

    if self.combat_style == "bow" and self.arrows_left <= 2 and smith and economy.can_craft_arrows():
      self.short_term_goal = "restock arrows"
      self._set_goal("fetch_arrows", duration=360, target=smith)
      return

    if self.thirst < 38 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      self.state = "drink"
      self.short_term_goal = "drink fresh water"
      self.activity = "currently drinking water"
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.4)
        self._move_human(0.95, terrain)
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
      return

    if self.hide_inventory > 0 and tannery:
      self.short_term_goal = "tan hides into leather"
      self._set_goal("haul_tannery", duration=360, target=tannery)
      return
    if self.carried_wheat >= 10 and (mill or silo):
      self.short_term_goal = "store/mill wheat"
      self._set_goal("haul_wheat", duration=360, target=mill or silo)
      return
    if (self.carried_wood > 0 or self.carried_ore > 0) and warehouse:
      self.short_term_goal = "stockpile wood & ore"
      self._set_goal("haul_warehouse", duration=360, target=warehouse)
      return

    if self.combat_style == "bow" and self.arrows_left < 8 and ground_arrows:
      ga = min(ground_arrows, key=lambda item: dist(self, item))
      if dist(self, ga) < 220:
        self.state = "pick_arrow"
        self.short_term_goal = "reclaim spent arrows"
        self.activity = "reclaiming an arrow from the dirt"
        if dist(self, ga) > 12:
          self.steer_toward(ga.x, ga.y, 1.3)
          self._move_human(1.0, terrain)
        else:
          self.arrows_left += 1
          ground_arrows.remove(ga)
        return

    if ground_items:
      gi = min(ground_items, key=lambda item: dist(self, item))
      if dist(self, gi) < 160:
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
        return

    open_corpses = [c for c in corpses if c.meat > 0 and c.alive and dist(self, c) < self.sense_radius * 1.35]
    if open_corpses and (self.hunger < 72 or self.job in ("hunter", "cook")):
      corpse = min(open_corpses, key=lambda c: dist(self, c))
      self.state = "butcher"
      self.short_term_goal = "butcher & dress carcass"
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
      return

    if self.hunger < 52:
      if fruits:
        fr = min(fruits, key=lambda item: dist(self, item))
        if dist(self, fr) < self.sense_radius * 1.35:
          self.state = "forage_fruit"
          self.short_term_goal = "forage wild fruit"
          self.activity = "picking wild fruit"
          if dist(self, fr) > 12:
            self.steer_toward(fr.x, fr.y, 1.3)
            self._move_human(0.95, terrain)
          else:
            self.hunger = min(100.0, self.hunger + fr.nutrition)
            fruits.remove(fr)
          return
      if self.faction == "village" and economy.food_stock >= 10:
        self.state = "eat_stock"
        self.short_term_goal = "eat a warm meal"
        self.activity = "eating at town hall"
        if dist(self, hall) > hall.radius + 8:
          self.steer_toward(hall.x, hall.y, 1.3)
          self._move_human(0.95, terrain)
        else:
          economy.food_stock -= 10
          self.hunger = min(100.0, self.hunger + 45)
          self.comfort = min(100.0, self.comfort + 8.0)
      elif foods:
        self.state = "forage"
        self.activity = "foraging for food"
        f = min(foods, key=lambda item: dist(self, item))
        self.steer_toward(f.x, f.y, 1.3)
        if dist(self, f) < 12:
          self.hunger = min(100.0, self.hunger + f.amount)
          foods.remove(f)
        self._move_human(0.95, terrain)
      return

    if self.faction == "village" and economy.build_queue:
      self.short_term_goal = f"build {economy.build_queue[0].kind.replace('_', ' ')}"
      self._set_goal("build", duration=480, target=economy.build_queue[0])
      return

    if self._run_job_routine(
        livestock, wheat_crops, trees, big_rocks, resources,
        fish_list, fishing_lines, economy, terrain, sfx,
    ):
      self.fulfillment = min(100.0, self.fulfillment + 0.08)
      return

    others = [h for h in humans if h.id != self.id and dist(self, h) < self.sense_radius]
    if others and self.social < 74:
      friend = min(others, key=lambda h: dist(self, h))
      self.short_term_goal = f"connect with {friend.name.split()[0]}"
      self._set_goal("social", duration=240, target=friend)
      return

    if self._try_mount_horse(humans, livestock, terrain):
      return

    self.state = "patrol" if self.job == "guard" else "walk"
    self.short_term_goal = "patrol perimeter" if self.job == "guard" else "explore territory"
    self.activity = "patrolling" if self.job == "guard" else "walking"
    self.wander(0.25)
    self._move_human(0.65, terrain)