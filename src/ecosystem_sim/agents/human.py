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
GOOD_TRAITS = ("Kind", "Brave", "Generous", "Helpful", "Honest")
NEUTRAL_TRAITS = ("Stoic", "Restless", "Quiet", "Cautious", "Curious")
BAD_TRAITS = ("Greedy", "Cruel", "Hot-Tempered", "Deceitful", "Lazy")
TRAIT_POOL = GOOD_TRAITS + NEUTRAL_TRAITS + BAD_TRAITS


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
    self.carried_flour = 0.0
    self.carried_water = 0.0
    self.carried_dough = 0.0
    self.carried_wood = 0.0
    self.carried_ore = 0.0
    self.hide_inventory = 0.0
    self.bake_timer = 0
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
    self._is_night: bool = False
    self._near_fire: bool = False
    self._last_footprint_pos: tuple[float, float] | None = None

    self._init_needs_and_goals()
    self.faction = faction
    self.sex: str = random.choice(("male", "female"))
    self.pregnant: bool = False
    self.gestation_ticks: int = 0
    self.water_pots: int = 1
    self.water_in_pots: float = 100.0
    self.water_jugs: int = 0
    self.waterskins: int = 1
    self.bread: int = 2
    self.baskets: int = 1
    self.wealth: float = 10.0
    self.side_hustle: str | None = random.choice((None, "fisher", "gatherer", "butcher", "fletcher"))
    self.smithing_level: int = random.randint(0, 3)
    self.inside_house: bool = False
    self.fish_inventory: int = 0
    self.fillets: int = 0
    self.has_knife: bool = True
    self.twigs: int = 2
    self.arrow_shafts: int = 0
    self.flint: int = 2
    self.arrow_type: str = "flint"
    self.arrows_by_tier: dict[str, int] = {"flint": 0, "bronze": 0, "iron": 0, "steel": 0}
    self.melee_weapon: str = "club"
    self.has_shield: bool = False
    self.armor_type: str = "none"
    self.has_stone_axe: bool = False
    self.tech_stage: str = "stone_age"
    self.happiness: float = 65.0
    self.beer: int = 0
    self.warned_danger: bool = False
    self.bleeding: bool = False
    self.disposition: float = random.uniform(-40.0, 80.0)
    self.traits = [
        random.choice(GOOD_TRAITS),
        random.choice(NEUTRAL_TRAITS),
        random.choice(BAD_TRAITS) if random.random() < 0.35 else random.choice(GOOD_TRAITS),
    ]

  def craft_stone_axe(self) -> bool:
    """Knap rocks/flint with a stick to make a primitive stone axe."""
    if not self.has_stone_axe and self.flint > 0 and self.twigs > 0:
      self.flint -= 1
      self.twigs -= 1
      self.has_stone_axe = True
      self.melee_weapon = "stone_axe"
      self.activity = "knapped a stone axe"
      return True
    return False

  def craft_arrow(self, tier: str = "flint") -> str:
    """Whittle twig with knife into arrow shaft, then bind tip + fiber."""
    from ..config import ARROW_TIERS
    req = ARROW_TIERS.get(tier, ARROW_TIERS["flint"])["smithing"]
    if self.smithing_level < req:
      return f"need_smithing_{req}"
    if self.twigs > 0 and self.has_knife:
      self.twigs -= 1
      self.arrow_shafts += 1
      self.activity = "whittling twig into arrow shaft"
    has_tip = self.flint > 0 if tier == "flint" else self.carried_ore >= 1.0
    if self.arrow_shafts > 0 and has_tip and getattr(self, "fiber_inventory", 0.0) >= 1.0:
      self.arrow_shafts -= 1
      if tier == "flint":
        self.flint -= 1
      else:
        self.carried_ore = max(0.0, self.carried_ore - 1.0)
      self.fiber_inventory -= 1.0
      self.arrows_left += 1
      self.arrows_by_tier[tier] = self.arrows_by_tier.get(tier, 0) + 1
      self.arrow_type = tier
      self.has_bow = True
      self.activity = f"crafted {tier} arrow"
      return f"{tier}_arrow"
    if self.arrow_shafts > 0:
      return "shaft"
    return "missing_mats"

  @property
  def has_tool(self) -> bool:
    return self.weapon_tier > 0 or self.has_bow or self.has_pickaxe

  def apply_injury(self, amount: float, source: str = "hazard") -> None:
    self.injury = min(100.0, self.injury + amount)
    if amount >= 12.0:
      self.bleeding = True
    if self.injury >= 100.0:
      self.alive = False
      self.death_reason = "bled out" if self.bleeding else f"fatal {source}"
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
    self._is_night = is_night
    if self.player_controlled:
      self.player_controlled = False
      return
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1
    if self.goal_ticks > 0:
      self.goal_ticks -= 1

    con_factor = max(0.65, 1.25 - (self.stats.constitution - 10) * 0.03)
    self.decay_needs(
        energy_rate=0.006 * con_factor,
        hunger_rate=0.010 * con_factor,
        thirst_rate=0.009 * con_factor,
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
    self._near_fire = near_fire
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

    self._craft_clothing_if_possible(sfx)

    # Allow critical emergencies to interrupt non-survival goals
    if self.injury >= 35.0 and self.goal_key != "heal_injury":
      shelter = self.personal_shelter or self.home
      self._set_goal("heal_injury", duration=600, target=shelter, short_goal="recover from injury")
    elif self.thirst < 20.0 and waters and self.goal_key not in ("heal_injury", "drink"):
      w = min(waters, key=lambda item: dist(self, item))
      self._set_goal("drink", duration=480, target=w, short_goal="drink fresh water")
    elif self.hunger < 20.0 and self.goal_key not in (
        "heal_injury", "drink", "eat_stock", "forage_fruit", "forage", "butcher"
    ):
      if self.faction == "village" and economy.food_stock >= 10:
        hall = self._nearest_building(buildings, "town_hall") or self.home
        self._set_goal("eat_stock", duration=420, target=hall, short_goal="eat a warm meal")
      elif fruits:
        fr = min(fruits, key=lambda item: dist(self, item))
        self._set_goal("forage_fruit", duration=300, target=fr, short_goal="forage wild fruit")
      elif foods:
        f = min(foods, key=lambda item: dist(self, item))
        self._set_goal("forage", duration=360, target=f, short_goal="forage for food")

    goal_args = (
        humans, livestock, foods, fruits, fiber_patches, trees, big_rocks,
        wheat_crops, resources, waters, corpses, ground_arrows, ground_items,
        buildings, economy, terrain, sfx,
    )
    if self._run_active_goal(*goal_args):
      return

    # Forest tribe members occasionally erect a basic shelter
    if self.faction == "forest_tribe" and self.personal_shelter is None and random.random() < 0.03:
      if self._ensure_basic_shelter(trees, buildings, sfx):
        if self.goal_key:
          self._run_active_goal(*goal_args)
        return

    if self._gather_fiber_if_needed(fiber_patches, terrain):
      if self.goal_key:
        self._run_active_goal(*goal_args)
      return

    smith = self._nearest_building(buildings, "blacksmith") if self.faction == "village" else None
    hall = self._nearest_building(buildings, "town_hall") or self.home
    silo = self._nearest_building(buildings, "silo") if self.faction == "village" else None
    warehouse = self._nearest_building(buildings, "warehouse") if self.faction == "village" else None
    mill = self._nearest_building(buildings, "mill") if self.faction == "village" else None
    bakery = self._nearest_building(buildings, "bakery") if self.faction == "village" else None
    tannery = self._nearest_building(buildings, "tanning_shop") if self.faction == "village" else None

    if self.combat_style == "bow" and self.arrows_left <= 2 and smith and economy.can_craft_arrows():
      self._set_goal("fetch_arrows", duration=360, target=smith, short_goal="restock arrows")
      self._run_active_goal(*goal_args)
      return

    if self.thirst < 38 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      self._set_goal("drink", duration=480, target=w, short_goal="drink fresh water")
      self._run_active_goal(*goal_args)
      return

    if self.hide_inventory > 0 and tannery:
      self._set_goal("haul_tannery", duration=360, target=tannery, short_goal="tan hides into leather")
      self._run_active_goal(*goal_args)
      return
    if self.carried_dough > 0 and bakery:
      self._set_goal("bake_dough", duration=1200, target=bakery, short_goal="bake dough at bakery")
      self._run_active_goal(*goal_args)
      return
    if self.carried_flour > 0 and waters and bakery:
      w = min(waters, key=lambda item: dist(self, item))
      self._set_goal("fetch_water_for_dough", duration=1200, target=w, short_goal="add water to make dough")
      self._run_active_goal(*goal_args)
      return
    if self.carried_wheat >= 10 and (mill or silo):
      dest = mill or silo
      self._set_goal(
          "haul_wheat",
          duration=1200,
          target=dest,
          short_goal="mill wheat into flour" if dest is mill else "store wheat in silo",
      )
      self._run_active_goal(*goal_args)
      return
    if (
        self.faction == "village"
        and self.job in ("cook", "farmer")
        and mill
        and mill.flour_stored >= 6.0
        and bakery
        and waters
    ):
      self._set_goal("fetch_flour", duration=1200, target=mill, short_goal="pick up flour from mill")
      self._run_active_goal(*goal_args)
      return
    if (self.carried_wood > 0 or self.carried_ore > 0) and warehouse:
      self._set_goal("haul_warehouse", duration=360, target=warehouse, short_goal="stockpile wood & ore")
      self._run_active_goal(*goal_args)
      return

    if self.combat_style == "bow" and self.arrows_left < 8 and ground_arrows:
      ga = min(ground_arrows, key=lambda item: dist(self, item))
      if dist(self, ga) < 220:
        self._set_goal("pick_arrow", duration=240, target=ga, short_goal="reclaim spent arrows")
        self._run_active_goal(*goal_args)
        return

    if ground_items:
      gi = min(ground_items, key=lambda item: dist(self, item))
      if dist(self, gi) < 160:
        self._set_goal("pick_loot", duration=240, target=gi, short_goal=f"pick up {gi.kind}")
        self._run_active_goal(*goal_args)
        return

    open_corpses = [c for c in corpses if c.meat > 0 and c.alive and dist(self, c) < self.sense_radius * 1.35]
    if open_corpses and (self.hunger < 72 or self.job in ("hunter", "cook")):
      corpse = min(open_corpses, key=lambda c: dist(self, c))
      self._set_goal("butcher", duration=360, target=corpse, short_goal="butcher & dress carcass")
      self._run_active_goal(*goal_args)
      return

    if self.hunger < 52:
      if fruits:
        fr = min(fruits, key=lambda item: dist(self, item))
        if dist(self, fr) < self.sense_radius * 1.35:
          self._set_goal("forage_fruit", duration=300, target=fr, short_goal="forage wild fruit")
          self._run_active_goal(*goal_args)
          return
      if self.faction == "village" and economy.food_stock >= 10:
        self._set_goal("eat_stock", duration=420, target=hall, short_goal="eat a warm meal")
        self._run_active_goal(*goal_args)
        return
      if foods:
        f = min(foods, key=lambda item: dist(self, item))
        self._set_goal("forage", duration=360, target=f, short_goal="forage for food")
        self._run_active_goal(*goal_args)
        return

    if self.faction == "village" and economy.build_queue:
      site = economy.build_queue[0]
      self._set_goal(
          "build",
          duration=480,
          target=site,
          short_goal=f"build {site.kind.replace('_', ' ')}",
      )
      self._run_active_goal(*goal_args)
      return

    if self._pick_job_goal(
        livestock, wheat_crops, trees, big_rocks, resources,
        fish_list, fishing_lines, economy, sfx,
    ):
      if self.goal_key:
        self._run_active_goal(*goal_args)
      return

    others = [h for h in humans if h.id != self.id and dist(self, h) < self.sense_radius]
    if others and self.social < 74:
      friend = min(others, key=lambda h: dist(self, h))
      self._set_goal(
          "social",
          duration=300,
          target=friend,
          short_goal=f"connect with {friend.name.split()[0]}",
      )
      self._run_active_goal(*goal_args)
      return

    if self._try_mount_horse(humans, livestock, terrain):
      if self.goal_key:
        self._run_active_goal(*goal_args)
      return

    if self.job == "guard":
      self._set_goal("patrol", duration=random.randint(180, 300), short_goal="patrol perimeter")
    else:
      self._set_goal("walk", duration=random.randint(180, 300), short_goal="explore territory")
    self._run_active_goal(*goal_args)