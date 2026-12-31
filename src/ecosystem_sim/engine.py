import math
import random
from .agents import Human, Livestock, Predator, Prey, dist
from .audio import SoundFX
from .buildings import Building
from .config import ANIMAL_GESTATION_DAYS, DAY_LENGTH, GESTATION_DAYS, HEIGHT, NIGHT_PHASE_START, WIDTH, SimParams
from .economy import VillageEconomy
from .fx import AttackAnim
from .terrain import TerrainMap
from .world import (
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
    ResourceNode,
    SmallRock,
    Tree,
    WaterSource,
    WheatCrop,
)


class SimulationEngine:

  def __init__(self, params: SimParams | None = None):
    self.params = params or SimParams()
    self._reset_world()

  def _reset_world(self) -> None:
    self.tick = 0
    self.paused = False
    self.time_speed = 1
    self.terrain = TerrainMap()
    self.terrain.paved = [
        [False for _ in range(self.terrain.cols)]
        for _ in range(self.terrain.rows)
    ]
    self.sfx = SoundFX()
    self.economy = VillageEconomy(
        wood=self.params.initial_wood,
        ore=self.params.initial_ore,
    )
    self.arrows: list[Arrow] = []
    self.ground_arrows: list[GroundArrow] = []
    self.ground_items: list[GroundItem] = []
    self.small_rocks: list[SmallRock] = []
    self.fishing_lines: list[FishingLine] = []
    self.anims: list[AttackAnim] = []
    self.corpses: list[Corpse] = []
    self._collapsed: set[str] = set()
    self.event_log: list[str] = []
    self.tech_unlocked: set[str] = {"stone_tools"}
    self.tech_tree: tuple[tuple[str, int, str], ...] = (
        ("stone_tools", 1, "Stone axes & clubs"),
        ("pottery", 2, "Clay pots & water jugs"),
        ("animal_husbandry", 4, "Pens & livestock troughs"),
        ("masonry", 7, "Stone roads & masonry"),
        ("metallurgy", 10, "Blacksmith, bronze/iron/steel"),
        ("brewing", 14, "Brewery & trade goods"),
    )

    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    self.waters = [
        # Central river running near the village
        WaterSource(cx - 260, cy + 20, 56),
        WaterSource(cx - 180, cy + 120, 52),
        WaterSource(cx - 90, cy + 200, 54),
        WaterSource(cx + 20, cy + 250, 58),
        WaterSource(cx + 140, cy + 230, 52),
        # Ponds & lakes around the map
        WaterSource(cx - 520, cy + 210, 96),
        WaterSource(cx + 560, cy - 260, 112),
        WaterSource(cx + 420, cy + 340, 88),
        WaterSource(cx - 720, cy - 310, 98),
        WaterSource(cx - 140, cy - 420, 78),
        WaterSource(cx + 820, cy + 40, 84),
        WaterSource(cx + 120, cy + 490, 76),
        WaterSource(cx - 380, cy - 180, 66),
    ]
    self.fish: list[Fish] = []
    for idx, w in enumerate(self.waters):
      for _ in range(self.params.fish_per_pond):
        ang = random.uniform(0, math.tau)
        r = random.uniform(0, w.radius * 0.6)
        self.fish.append(
            Fish(
                idx,
                w.x + math.cos(ang) * r,
                w.y + math.sin(ang) * r,
                math.cos(ang),
                math.sin(ang),
            )
        )

    pen_cows = Building(
        "pen", cx - 220, cy + 145, radius=48, progress=100.0, active_task="cow pen"
    )
    pen_pigs = Building(
        "pen", cx - 105, cy + 155, radius=44, progress=100.0, active_task="pig pen"
    )
    pen_horses = Building(
        "pen", cx + 15, cy + 155, radius=50, progress=100.0, active_task="horse pen"
    )
    pen_sheep = Building(
        "pen", cx + 130, cy + 155, radius=46, progress=100.0, active_task="sheep pen"
    )

    tribe_fire_x, tribe_fire_y = 320.0, HEIGHT - 280.0
    tribe_camp = Building(
        "campfire",
        tribe_fire_x,
        tribe_fire_y,
        radius=16,
        progress=100.0,
        active_task="forest tribe fire",
    )

    self.buildings = [
        Building(
            "campfire", cx, cy + 56, radius=15, progress=100.0, active_task="warmth aura"
        ),
    ]

    self.wheat_crops = [
        WheatCrop(
            cx - 240 + (i % 6) * 22,
            cy - 125 + (i // 6) * 20,
            growth=random.uniform(0.3, 1.0),
        )
        for i in range(self.params.initial_wheat_patches)
    ]
    self.foods = [Food.random_pos() for _ in range(self.params.initial_foods)]
    self.fruits = [Fruit.random_pos() for _ in range(self.params.initial_fruits)]
    self.fiber_patches = [FiberPatch.random_pos() for _ in range(65)]
    self.trees = [Tree.random_pos() for _ in range(self.params.initial_trees)]
    self.big_rocks = [
        BigRock.random_pos() for _ in range(self.params.initial_big_rocks)
    ]
    self.resources = [
        ResourceNode.random_node("wood")
        for _ in range(self.params.initial_wood // 2)
    ] + [
        ResourceNode.random_node("ore")
        for _ in range(self.params.initial_ore // 2)
    ]

    houses = [b for b in self.buildings if b.kind == "house"]
    self.humans = []
    dedicated_jobs = [
        "merchant", "merchant", "mason", "mason",
        "brewmaster", "brewmaster", "miner", "miner",
        "farmer", "farmer", "butcher", "fisherman",
        "cook", "lumberjack", "carpenter", "guard", "guard",
    ]
    for i in range(20):
      home_b = houses[i % len(houses)] if houses else self.buildings[0]
      h = Human(
          home_b.x + random.uniform(-34, 34),
          home_b.y + random.uniform(-34, 34),
          home_b,
          faction="village",
      )
      h.sex = "male" if i % 2 == 0 else "female"
      if i < len(dedicated_jobs):
        h.job = dedicated_jobs[i]
      h.has_knife = True
      h.twigs = 3
      h.flint = 3
      h.fiber_inventory = max(getattr(h, "fiber_inventory", 0.0), 3.0)
      self.humans.append(h)
    # Spawn a few randomly placed bandits on the outskirts
    for _ in range(3):
      bx = random.choice((random.uniform(90, 380), random.uniform(WIDTH - 380, WIDTH - 90)))
      by = random.choice((random.uniform(90, 320), random.uniform(HEIGHT - 320, HEIGHT - 90)))
      b = Human(bx, by, self.buildings[0], faction="bandit")
      b.job = "bandit"
      b.melee_weapon = "sword"
      b.has_bow = True
      b.arrows_left = 6
      self.humans.append(b)
    self.bell_alert_ticks: int = 0

    self.livestock = (
        [
            Livestock(
                pen_cows.x + random.uniform(-18, 18),
                pen_cows.y + random.uniform(-18, 18),
                "cow",
                pen_cows,
            )
            for _ in range(self.params.initial_cows)
        ]
        + [
            Livestock(
                pen_pigs.x + random.uniform(-18, 18),
                pen_pigs.y + random.uniform(-18, 18),
                "pig",
                pen_pigs,
            )
            for _ in range(self.params.initial_pigs)
        ]
        + [
            Livestock(
                pen_horses.x + random.uniform(-18, 18),
                pen_horses.y + random.uniform(-18, 18),
                "horse",
                pen_horses,
            )
            for _ in range(self.params.initial_horses)
        ]
        + [
            Livestock(
                pen_sheep.x + random.uniform(-18, 18),
                pen_sheep.y + random.uniform(-18, 18),
                "sheep",
                pen_sheep,
            )
            for _ in range(8)
        ]
    )

    self.prey = [
        Prey(
            random.uniform(80, WIDTH - 80),
            random.uniform(80, HEIGHT - 80),
            "rabbit",
        )
        for _ in range(self.params.initial_rabbits)
    ] + [
        Prey(
            random.uniform(80, WIDTH - 80),
            random.uniform(80, HEIGHT - 80),
            "deer",
        )
        for _ in range(self.params.initial_deer)
    ]

    self.predators = (
        [
            Predator(
                random.uniform(60, 360), random.uniform(60, 320), "wolf"
            )
            for _ in range(self.params.initial_wolves)
        ]
        + [
            Predator(
                random.uniform(220, 560), random.uniform(80, 300), "lion"
            )
            for _ in range(self.params.initial_lions)
        ]
        + [
            Predator(WIDTH - 220, HEIGHT - 220, "bear")
            for _ in range(self.params.initial_bears)
        ]
    )
    self._update_wolf_alpha()

  def _update_wolf_alpha(self) -> None:
    wolves = [p for p in self.predators if p.alive and p.species == "wolf"]
    if not wolves:
      return
    alphas = [w for w in wolves if getattr(w, "is_alpha", False)]
    if len(alphas) == 1:
      return
    for w in wolves:
      w.is_alpha = False
    leader = max(wolves, key=lambda w: (w.level, w.hp))
    leader.is_alpha = True

  @property
  def day(self) -> int:
    return (self.tick // DAY_LENGTH) + 1

  @property
  def phase(self) -> float:
    return (self.tick % DAY_LENGTH) / DAY_LENGTH

  @property
  def is_night(self) -> bool:
    return self.phase > NIGHT_PHASE_START

  def _find_open_building_spot(self, base_x: float, base_y: float) -> tuple[float, float]:
    existing = list(self.buildings) + list(self.economy.build_queue)
    for ring in range(1, 14):
      radius = ring * 68.0
      steps = ring * 8
      for i in range(steps):
        ang = (math.tau * i) / steps
        x = max(90.0, min(WIDTH - 90.0, base_x + math.cos(ang) * radius))
        y = max(90.0, min(HEIGHT - 90.0, base_y + math.sin(ang) * radius))
        if all(math.hypot(b.x - x, b.y - y) >= b.radius + 48.0 for b in existing):
          return x, y
    return base_x, base_y

  def queue_building(self, kind: str) -> bool:
    if kind == "house":
      queued_houses = sum(1 for b in self.economy.build_queue if b.kind == "house")
      if queued_houses >= 2:
        return False
    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    x, y = self._find_open_building_spot(cx, cy)
    return self.economy.queue_building(kind, x, y)

  def spawn_human(self, x: float, y: float, faction: str = "village") -> Human:
    home = next(
        (b for b in self.buildings if b.kind == ("campfire" if faction == "forest_tribe" else "house")),
        self.buildings[0],
    )
    h = Human(x, y, home, faction=faction)
    self.humans.append(h)
    return h

  def apply_test_scenario(self, name: str) -> str:
    self._reset_world()
    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    if name == "combat":
      self.predators = [
          Predator(cx + 150, cy + 20, "lion"),
          Predator(cx + 185, cy + 55, "wolf"),
          Predator(cx + 210, cy + 10, "wolf"),
      ]
      for h in self.humans[:6]:
        h.x, h.y = cx + 70, cy + random.uniform(-25, 25)
        h.has_bow = True
        h.arrows_left = 10
    elif name == "fishing":
      w = self.waters[0]
      for h in self.humans[:4]:
        h.job = "fisherman"
        h.x, h.y = w.x - w.radius - 16, w.y + random.uniform(-20, 20)
    elif name == "mining":
      self.big_rocks = [BigRock(cx + 140, cy - 30, ore=140.0) for _ in range(3)]
      for h in self.humans[:4]:
        h.has_pickaxe = True
        h.x, h.y = cx + 115, cy - 30 + random.uniform(-25, 25)
    elif name == "social":
      for i, h in enumerate(self.humans[:6]):
        h.x, h.y = cx + (i - 2.5) * 18, cy + 68
        h.social = 25.0
        h.goal_ticks = 0
    elif name == "sleep":
      self.tick = int(DAY_LENGTH * 0.72)
      for h in self.humans:
        h.energy = 15.0
        h.sleeping = False
    elif name == "tribe":
      tribe = next((b for b in self.buildings if b.active_task == "forest tribe fire"), self.buildings[0])
      for h in self.humans:
        if h.faction == "forest_tribe":
          h.x, h.y = tribe.x + random.uniform(-35, 35), tribe.y + random.uniform(-35, 35)
    return f"Scenario loaded: {name}"

  def spawn_tree_cluster(self, x: float, y: float, count: int = 4) -> None:
    for _ in range(count):
      self.trees.append(Tree(x + random.uniform(-38, 38), y + random.uniform(-38, 38)))
      if random.random() < 0.65:
        self.fruits.append(Fruit(x + random.uniform(-44, 44), y + random.uniform(-44, 44)))
      if random.random() < 0.5:
        self.fiber_patches.append(FiberPatch(x + random.uniform(-44, 44), y + random.uniform(-44, 44)))

  def spawn_predator(self, x: float, y: float, species: str = "wolf") -> None:
    self.predators.append(Predator(x, y, species=species))
    self._collapsed.discard("predators")

  def log_event(self, message: str) -> None:
    entry = f"[Day {self.day}] {message}"
    self.event_log.append(entry)
    if len(self.event_log) > 25:
      self.event_log = self.event_log[-25:]
    print(entry)

  def ring_town_bell(self) -> None:
    self.bell_alert_ticks = 900
    self.sfx.play("hit")
    self.log_event("Town bell rung! Villagers sheltering, guards rallying.")
    bell = next((b for b in self.buildings if b.kind == "town_bell"), None)
    for h in self.humans:
      if not h.alive or h.faction != "village":
        continue
      if h.job == "guard":
        h.warned_danger = True
        h.activity = "rallying to town bell!"
        if bell is not None:
          h.steer_toward(bell.x, bell.y, 2.0)
      else:
        h.inside_house = True
        h.activity = "sheltering (town bell rung)"

  def dump_console_report(self, reason: str = "STATUS") -> None:
    print(
        f"[{reason} tick={self.tick}] H={len(self.humans)} Prey={len(self.prey)} "
        f"Live={len(self.livestock)} Pred={len(self.predators)} SmallRocks={len(self.small_rocks)}"
    )

  def _step_animal_mating(self, pool, max_pop: int, factory) -> None:
    if len(pool) >= max_pop:
      return
    newborns = []
    for a in pool:
      if not a.alive:
        continue
      if getattr(a, "sex", None) == "female" and not getattr(a, "pregnant", False):
        if a.hunger > 45 and a.thirst > 45 and a.energy > 35:
          for other in pool:
            if (
                other is not a
                and other.alive
                and other.species == a.species
                and getattr(other, "sex", None) == "male"
                and dist(a, other) < 38
                and random.random() < 0.0012
            ):
              a.pregnant = True
              a.gestation_ticks = 0
              a.activity = f"expecting ({a.species})"
              break
      elif getattr(a, "pregnant", False):
        a.gestation_ticks += 1
        if a.gestation_ticks >= ANIMAL_GESTATION_DAYS * DAY_LENGTH:
          a.pregnant = False
          a.gestation_ticks = 0
          child = factory(a)
          child.activity = f"newborn {a.species}"
          newborns.append(child)
    pool.extend(newborns)

  def _check_collapses(self) -> None:
    for label, pop in (("humans", self.humans), ("prey", self.prey), ("predators", self.predators)):
      if len(pop) == 0 and label not in self._collapsed:
        self._collapsed.add(label)
        self.dump_console_report(reason=f"COLLAPSE:{label.upper()}")
      elif len(pop) > 0:
        self._collapsed.discard(label)

  def step(self) -> None:
    if self.paused:
      return
    self.tick += 1
    night = self.is_night
    self.terrain.fade_footprints()
    self._update_wolf_alpha()

    if len(self.foods) < self.params.max_foods and random.random() < self.params.food_spawn_chance:
      self.foods.append(Food.random_pos())
    if len(self.fruits) < self.params.max_fruits and random.random() < 0.08:
      self.fruits.append(Fruit.random_pos())
    if len(self.fiber_patches) < 85 and random.random() < 0.05:
      self.fiber_patches.append(FiberPatch.random_pos())
    if len(self.trees) < self.params.initial_trees and random.random() < 0.02:
      self.trees.append(Tree.random_pos())
    if len(self.big_rocks) < self.params.initial_big_rocks and random.random() < 0.01:
      self.big_rocks.append(BigRock.random_pos())

    if self.tick % 420 == 0:
      for l in self.livestock:
        if l.alive and l.species == "sheep":
          self.ground_items.append(
              GroundItem("wool", l.x + random.uniform(-8, 8), l.y + random.uniform(-8, 8), 3.0)
          )

    houses = [b for b in self.buildings if b.kind == "house"]
    for h_bld in houses:
      h_bld.occupants = sum(1 for h in self.humans if h.alive and h.home is h_bld)

    for crop in self.wheat_crops:
      crop.growth = min(1.0, crop.growth + 0.0012)

    for idx, w in enumerate(self.waters):
      pond_fish = [f for f in self.fish if f.pond_index == idx]
      if len(pond_fish) < self.params.fish_per_pond and random.random() < 0.025:
        ang = random.uniform(0, math.tau)
        self.fish.append(
            Fish(idx, w.x + math.cos(ang) * 12, w.y + math.sin(ang) * 12, math.cos(ang), math.sin(ang))
        )
      for f in pond_fish:
        f.step(w.x, w.y, w.radius)

    campfires = [b for b in self.buildings if b.kind == "campfire" and b.completed]
    for b in self.buildings:
      if b.kind == "guard_tower" and b.completed:
        manned = any(h.alive and h.faction == "village" and dist(h, b) <= b.radius + 22 for h in self.humans)
        if not manned:
          continue
        if b.cooldown > 0:
          b.cooldown -= 1
        else:
          targets = [p for p in self.predators if p.alive and dist(b, p) < 235] + [
              h for h in self.humans if h.alive and h.faction == "bandit" and dist(b, h) < 235
          ]
          if targets:
            t = min(targets, key=lambda p: dist(b, p))
            ang = math.atan2(t.y - b.y, t.x - b.x)
            self.arrows.append(
                Arrow(b.x, b.y, math.cos(ang), math.sin(ang), -1, 22.0, t.x, t.y, max_range=240.0)
            )
            self.sfx.play("bow")
            b.cooldown = 145

    for h in self.humans:
      if not h.alive:
        continue
      # Water pot usage: drink from carried pot when thirsty before running out
      if h.thirst < 50 and getattr(h, "water_pots", 0) > 0 and getattr(h, "water_in_pots", 0.0) > 0:
        drink = min(25.0, h.water_in_pots)
        h.water_in_pots -= drink
        h.thirst = min(100.0, h.thirst + drink * 0.9)
        h.activity = "drinking from water pot"
      # Stone age progression: craft stone axes from flint + twigs
      if not getattr(h, "has_stone_axe", False) and self.tick % 90 == 0:
        if h.craft_stone_axe():
          self.economy.wood += 2
      # Active blacksmith usage: forge gear upgrades & gain smithing skill
      if self.tick % 240 == 0 and h.carried_ore >= 1.0:
        smith = next((b for b in self.buildings if b.kind == "blacksmith" and b.completed), None)
        if smith is not None and dist(h, smith) <= smith.radius + 32:
          h.carried_ore -= 1.0
          h.smithing_level += 1
          if h.weapon_tier < 3:
            h.weapon_tier += 1
            h.melee_weapon = ("club", "bronze_sword", "iron_sword", "steel_sword")[h.weapon_tier]
          if h.armor_type == "none":
            h.armor_type = "leather"
          elif h.armor_type == "leather" and h.smithing_level >= 3:
            h.armor_type = "iron"
          h.activity = f"forging at blacksmith (Smith Lv.{h.smithing_level})"
      # Make camp and rest when tired so villagers don't die of exhaustion
      if h.energy < 28 and not getattr(h, "player_controlled", False):
        h.sleeping = True
        h.energy = min(100.0, h.energy + 0.35)
        h.activity = "making camp to rest"
        continue
      # Eat carried bread when hungry on trips
      if h.hunger < 45 and getattr(h, "bread", 0) > 0:
        h.bread -= 1
        h.hunger = min(100.0, h.hunger + 35.0)
        h.activity = "eating bread"
      # Sip from carried waterskin when thirsty
      if h.thirst < 45 and getattr(h, "waterskins", 0) > 0:
        h.thirst = min(100.0, h.thirst + 25.0)
        h.activity = "drinking from waterskin"
      # Bleeding out mechanic
      if getattr(h, "bleeding", False) and h.alive:
        h.injury = min(100.0, h.injury + 0.04)
        h.activity = "bleeding out! needs help"
        if h.injury >= 100.0:
          h.alive = False
          h.death_reason = "bled out"
          continue
      # Helpful villagers tend to nearby bleeding/injured allies
      if h.faction == "village" and getattr(h, "disposition", 0.0) > 15.0:
        for ally in self.humans:
          if ally is not h and ally.alive and ally.faction == "village" and getattr(ally, "bleeding", False):
            d_ally = dist(h, ally)
            if d_ally < 160:
              if d_ally > 22:
                h.steer_toward(ally.x, ally.y, 1.8)
                h.activity = f"rushing to help {ally.name.split()[0]}"
              else:
                ally.bleeding = False
                ally.injury = max(0.0, ally.injury - 15.0)
                h.activity = f"bandaging {ally.name.split()[0]}"
              break
      # Very low disposition villagers can turn bandit or steal wealth
      if h.faction == "village" and getattr(h, "disposition", 0.0) < -25.0 and self.tick % 900 == 0:
        if random.random() < 0.08:
          h.faction = "bandit"
          h.job = "bandit"
          h.activity = "turned bandit!"
          self.log_event(f"{h.name} turned bandit!")
      # Night shelter: go inside home house at night unless player controlled
      if night and not getattr(h, "player_controlled", False) and h.home is not None:
        if dist(h, h.home) <= h.home.radius + 26:
          h.inside_house = True
          h.sleeping = True
          h._step_frames_left = 0
          h._step_cooldown = 0
          h.activity = "inside house for the night"
      else:
        h.inside_house = False
      # Butcher can cut fish into fillets
      if getattr(h, "fish_inventory", 0) > 0 and (h.job == "butcher" or getattr(h, "side_hustle", None) == "butcher"):
        h.fish_inventory -= 1
        h.fillets = getattr(h, "fillets", 0) + 2
        h.activity = "butchering fish into fillets"
      # Dedicated job station work
      if h.job == "merchant":
        stall = next((b for b in self.buildings if b.kind == "market_stall"), None)
        if stall is not None and dist(h, stall) <= stall.radius + 26:
          h.activity = "selling goods at market stall"
      elif h.job == "mason":
        shop = next((b for b in self.buildings if b.kind == "masonry"), None)
        if shop is not None and dist(h, shop) <= shop.radius + 26:
          h.activity = "working stone at masonry"
      elif h.job == "brewmaster":
        brew = next((b for b in self.buildings if b.kind == "brewery"), None)
        if brew is not None and dist(h, brew) <= brew.radius + 26:
          h.alcohol = getattr(h, "alcohol", 0) + (1 if self.tick % 600 == 0 else 0)
          h.activity = "brewing alcohol at brewery"
      # Sell fillets at market stall for wealth
      if getattr(h, "fillets", 0) > 0:
        for b in self.buildings:
          if b.kind == "market_stall" and dist(h, b) <= b.radius + 26:
            earned = h.fillets * 3.0
            h.wealth = getattr(h, "wealth", 0.0) + earned
            h.fillets = 0
            h.activity = f"sold fish at market (+{earned:.0f}g)"
            break
      # Water pot/jug refill at well or water pool
      if getattr(h, "water_pots", 0) > 0 and getattr(h, "water_in_pots", 0.0) < 100.0:
        near_well = any(b.kind == "well" and dist(h, b) <= b.radius + 22 for b in self.buildings)
        if near_well or any(dist(h, w) <= w.radius + 18 for w in self.waters):
          h.water_in_pots = 100.0
      # Reproduction: nearby male & female can conceive; 9-month (270 day) gestation
      if getattr(h, "sex", None) == "female" and not getattr(h, "pregnant", False):
        if h.hunger > 45 and h.thirst > 45 and h.energy > 35:
          for other in self.humans:
            if other is not h and other.alive and getattr(other, "sex", None) == "male":
              if dist(h, other) < 42 and random.random() < 0.002:
                h.pregnant = True
                h.gestation_ticks = 0
                h.activity = "expecting a child"
                break
      elif getattr(h, "pregnant", False):
        h.gestation_ticks += 1
        if h.gestation_ticks >= GESTATION_DAYS * DAY_LENGTH:
          h.pregnant = False
          h.gestation_ticks = 0
          child = self.spawn_human(h.x + random.uniform(-10, 10), h.y + random.uniform(-10, 10), faction=h.faction)
          child.activity = "newborn villager"

    for h in self.humans:
      h.update(
          self.humans, self.predators, self.livestock, self.foods, self.fruits,
          self.fiber_patches, self.trees, self.big_rocks, self.wheat_crops,
          self.resources, self.waters, self.fish, self.fishing_lines,
          self.corpses, self.ground_arrows, self.ground_items, self.buildings,
          self.economy, self.arrows, self.anims, self.terrain, self.sfx, night,
      )
    for a in self.prey:
      a.update(self.prey, self.predators, self.foods, self.waters)
    for l in self.livestock:
      l.update(self.predators, self.waters)
    self._step_animal_mating(self.prey, max_pop=90, factory=lambda a: Prey(a.x + random.uniform(-8, 8), a.y + random.uniform(-8, 8), a.species))
    self._step_animal_mating(self.livestock, max_pop=60, factory=lambda a: Livestock(a.x + random.uniform(-8, 8), a.y + random.uniform(-8, 8), a.species, a.pen))
    self._step_animal_mating(self.predators, max_pop=18, factory=lambda a: Predator(a.x + random.uniform(-8, 8), a.y + random.uniform(-8, 8), a.species))
    for p in self.predators:
      for fire in campfires:
        d = dist(p, fire)
        if d < 125 and d > 0:
          p.steer_away(fire.x, fire.y, 2.6)
          p.activity = "wary of campfire"
      p.update(self.predators, self.prey, self.livestock, self.humans, self.waters, self.corpses, self.anims, night)

    for arrow in self.arrows:
      arrow.update()
      hit_pred = False
      for pred in self.predators:
        if pred.alive and dist(arrow, pred) < pred.radius + 4:
          armor = getattr(pred, "arrow_resistance", 0.0)
          eff_dmg = max(2.0, arrow.damage * (1.0 - armor))
          pred.hp -= eff_dmg
          arrow.alive = False
          hit_pred = True
          self.anims.append(AttackAnim(pred.x, pred.y, arrow.angle, "hit", ttl=10, max_ttl=10, radius=14))
          self.sfx.play("hit")
          if pred.hp <= 0:
            pred.alive = False
            shooter = next((h for h in self.humans if h.id == arrow.owner_id), None)
            if shooter:
              shooter.memory.kills += 1
              shooter.fulfillment = min(100.0, shooter.fulfillment + 12.0)
              shooter.gain_xp(45.0)
          break
      if not arrow.alive and not hit_pred:
        self.ground_arrows.append(GroundArrow(arrow.x, arrow.y, arrow.angle, arrow.damage * 0.5))

    for h in self.humans:
      if not h.alive:
        cause = getattr(h, "death_reason", "unknown")
        self.corpses.append(Corpse("human", h.x, h.y, 45.0, 1.0, cause=cause))
        if h.weapon_tier > 0:
          self.ground_items.append(GroundItem("sword", h.x + 6, h.y, 1.0))
        if h.has_bow:
          self.ground_items.append(GroundItem("bow", h.x - 6, h.y, 1.0))
        if h.has_pickaxe:
          self.ground_items.append(GroundItem("pickaxe", h.x, h.y - 6, 1.0))
        if h.hide_inventory > 0:
          self.ground_items.append(GroundItem("hide", h.x, h.y + 6, h.hide_inventory))
    for a in self.prey:
      if not a.alive:
        self.corpses.append(Corpse(a.species, a.x, a.y, a.food_value, a.hides, cause=getattr(a, "death_reason", "unknown")))
    for l in self.livestock:
      if not l.alive:
        self.corpses.append(Corpse(l.species, l.x, l.y, l.meat_value, 2.0, cause=getattr(l, "death_reason", "unknown")))
    for p in self.predators:
      if not p.alive:
        self.corpses.append(Corpse(p.species, p.x, p.y, 65.0, 3.0, cause=getattr(p, "death_reason", "unknown")))

    for c in self.corpses:
      c.decay -= 0.012
    for ga in self.ground_arrows:
      ga.ttl -= 1
    for gi in self.ground_items:
      gi.ttl -= 1
    for fl in self.fishing_lines:
      fl.ttl -= 1

    self.arrows = [a for a in self.arrows if a.alive]
    self.ground_arrows = [ga for ga in self.ground_arrows if ga.ttl > 0]
    self.ground_items = [gi for gi in self.ground_items if gi.ttl > 0]
    self.fishing_lines = [fl for fl in self.fishing_lines if fl.ttl > 0]
    self.small_rocks = [r for r in self.small_rocks if r.ore > 0 and not r.hauled]
    self.anims = [fx for fx in self.anims if fx.step()]
    self.corpses = [c for c in self.corpses if c.alive]
    self.fiber_patches = [fp for fp in self.fiber_patches if fp.fiber > 0]
    self.trees = [t for t in self.trees if t.wood > 0]
    self.big_rocks = [r for r in self.big_rocks if r.ore > 0]
    self.resources = [r for r in self.resources if r.amount > 0]
    self.humans = [h for h in self.humans if h.alive]
    self.prey = [a for a in self.prey if a.alive]
    self.livestock = [l for l in self.livestock if l.alive]
    self.predators = [p for p in self.predators if p.alive]
    if self.tick % 900 == 0:
      cur_day = self.day
      for tech, req_day, _ in self.tech_tree:
        if cur_day >= req_day:
          self.tech_unlocked.add(tech)
      if not self.economy.build_queue:
        existing_kinds = {b.kind for b in self.buildings}
        for kind in ("lean_to", "well", "silo", "blacksmith", "market_stall", "masonry", "brewery"):
          if kind not in existing_kinds and self.queue_building(kind):
            break
    # Organic shelter upgrade: lean_to -> a_frame -> shack -> cabin -> house
    if self.tick % 2400 == 0:
      chain = ("lean_to", "a_frame", "shack", "cabin", "house")
      for b in self.buildings:
        if b.kind in chain[:-1] and b.completed:
          next_kind = chain[chain.index(b.kind) + 1]
          b.kind = next_kind
          b.active_task = f"upgraded to {next_kind}"
          break
    self._check_collapses()