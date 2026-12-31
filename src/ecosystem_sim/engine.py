import math
import random
from .agents import Human, Livestock, Predator, Prey, dist
from .audio import SoundFX
from .buildings import Building
from .config import DAY_LENGTH, HEIGHT, NIGHT_PHASE_START, WIDTH, SimParams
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

    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    self.waters = [
        WaterSource(cx - 520, cy + 210, 82),
        WaterSource(cx + 560, cy - 260, 88),
        WaterSource(cx + 420, cy + 340, 74),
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
            "town_hall", cx, cy, radius=28, progress=100.0, active_task="stockpile hub"
        ),
        Building(
            "campfire", cx, cy + 56, radius=15, progress=100.0, active_task="warmth aura"
        ),
        tribe_camp,
        Building(
            "blacksmith", cx - 88, cy + 12, radius=22, progress=100.0, active_task="forging"
        ),
        Building(
            "guard_tower", cx + 88, cy + 12, radius=21, progress=100.0, active_task="watch"
        ),
        Building(
            "silo",
            cx - 155,
            cy - 60,
            radius=23,
            progress=100.0,
            wheat_stored=45.0,
            active_task="wheat storage",
        ),
        Building(
            "warehouse",
            cx + 155,
            cy - 60,
            radius=25,
            progress=100.0,
            wood_stored=80.0,
            ore_stored=50.0,
            active_task="goods storage",
        ),
        Building(
            "mill",
            cx,
            cy - 118,
            radius=24,
            progress=100.0,
            flour_stored=15.0,
            active_task="grinding grain",
        ),
        Building(
            "tanning_shop",
            cx + 195,
            cy + 65,
            radius=22,
            progress=100.0,
            hides_stored=8.0,
            active_task="tanning hides",
        ),
        Building(
            "house", cx - 55, cy - 64, radius=22, progress=100.0, active_task="shelter"
        ),
        Building(
            "house", cx + 55, cy - 64, radius=22, progress=100.0, active_task="shelter"
        ),
        Building(
            "house", cx - 165, cy + 45, radius=22, progress=100.0, active_task="shelter"
        ),
        pen_cows,
        pen_pigs,
        pen_horses,
        pen_sheep,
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
    village_humans = [
        Human(
            h.x + random.uniform(-24, 24),
            h.y + random.uniform(-24, 24),
            h,
            faction="village",
        )
        for h in houses
        for _ in range(self.params.humans_per_house)
    ]
    forest_humans = [
        Human(
            tribe_fire_x + random.uniform(-55, 55),
            tribe_fire_y + random.uniform(-55, 55),
            tribe_camp,
            faction="forest_tribe",
        )
        for _ in range(5)
    ]
    self.humans = village_humans + forest_humans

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

  def dump_console_report(self, reason: str = "STATUS") -> None:
    print(
        f"[{reason} tick={self.tick}] H={len(self.humans)} Prey={len(self.prey)} "
        f"Live={len(self.livestock)} Pred={len(self.predators)} SmallRocks={len(self.small_rocks)}"
    )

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
        if b.cooldown > 0:
          b.cooldown -= 1
        else:
          targets = [p for p in self.predators if p.alive and dist(b, p) < 235]
          if targets:
            t = min(targets, key=lambda p: dist(b, p))
            ang = math.atan2(t.y - b.y, t.x - b.x)
            self.arrows.append(
                Arrow(b.x, b.y, math.cos(ang), math.sin(ang), -1, 22.0, t.x, t.y, max_range=240.0)
            )
            self.sfx.play("bow")
            b.cooldown = 145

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
          pred.hp -= arrow.damage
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
        self.corpses.append(Corpse("human", h.x, h.y, 45.0, 1.0))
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
        self.corpses.append(Corpse(a.species, a.x, a.y, a.food_value, a.hides))
    for l in self.livestock:
      if not l.alive:
        self.corpses.append(Corpse(l.species, l.x, l.y, l.meat_value, 2.0))
    for p in self.predators:
      if not p.alive:
        self.corpses.append(Corpse(p.species, p.x, p.y, 65.0, 3.0))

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
    self._check_collapses()