import math
import random
from .agents import Human, Livestock, Predator, Prey, dist
from .buildings import Building
from .config import DAY_LENGTH, HEIGHT, NIGHT_PHASE_START, WIDTH, SimParams
from .economy import VillageEconomy
from .fx import AttackAnim
from .world import Arrow, Corpse, Fish, Food, ResourceNode, WaterSource, WheatCrop


class SimulationEngine:

  def __init__(self, params: SimParams | None = None):
    self.params = params or SimParams()
    self.tick = 0
    self.paused = False
    self.economy = VillageEconomy()
    self.arrows: list[Arrow] = []
    self.anims: list[AttackAnim] = []
    self.corpses: list[Corpse] = []
    self._collapsed: set[str] = set()

    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    self.waters = [WaterSource(240, 520, 65), WaterSource(940, 230, 70)]
    self.fish: list[Fish] = []
    for idx, w in enumerate(self.waters):
      for _ in range(self.params.fish_per_pond):
        ang = random.uniform(0, math.tau)
        r = random.uniform(0, w.radius * 0.6)
        self.fish.append(
            Fish(idx, w.x + math.cos(ang) * r, w.y + math.sin(ang) * r, math.cos(ang), math.sin(ang))
        )

    pen_cows = Building("pen", cx - 190, cy + 125, radius=42, progress=100.0, active_task="cow pen")
    pen_pigs = Building("pen", cx - 95, cy + 135, radius=38, progress=100.0, active_task="pig pen")
    pen_horses = Building("pen", cx + 15, cy + 135, radius=44, progress=100.0, active_task="horse pen")

    self.buildings = [
        Building("town_hall", cx, cy, radius=26, progress=100.0, active_task="stockpile hub"),
        Building("campfire", cx, cy + 54, radius=14, progress=100.0, active_task="warmth aura"),
        Building("blacksmith", cx - 82, cy + 10, radius=22, progress=100.0, active_task="forging"),
        Building("guard_tower", cx + 82, cy + 10, radius=20, progress=100.0, active_task="watch"),
        Building("silo", cx - 140, cy - 55, radius=22, progress=100.0, wheat_stored=35.0, active_task="wheat storage"),
        Building("warehouse", cx + 140, cy - 55, radius=24, progress=100.0, wood_stored=50.0, ore_stored=30.0, active_task="goods storage"),
        Building("mill", cx, cy - 110, radius=23, progress=100.0, flour_stored=10.0, active_task="grinding grain"),
        Building("house", cx - 50, cy - 62, radius=22, progress=100.0, active_task="shelter"),
        Building("house", cx + 52, cy - 62, radius=22, progress=100.0, active_task="shelter"),
        pen_cows,
        pen_pigs,
        pen_horses,
    ]

    self.wheat_crops = [
        WheatCrop(cx - 210 + (i % 6) * 20, cy - 110 + (i // 6) * 18, growth=random.uniform(0.3, 1.0))
        for i in range(self.params.initial_wheat_patches)
    ]
    self.foods = [Food.random_pos() for _ in range(self.params.initial_foods)]
    self.resources = (
        [ResourceNode.random_node("wood") for _ in range(self.params.initial_wood)]
        + [ResourceNode.random_node("ore") for _ in range(self.params.initial_ore)]
    )

    houses = [b for b in self.buildings if b.kind == "house"]
    self.humans = [
        Human(h.x + random.uniform(-24, 24), h.y + random.uniform(-24, 24), h)
        for h in houses
        for _ in range(self.params.humans_per_house)
    ]

    self.livestock = (
        [Livestock(pen_cows.x + random.uniform(-16, 16), pen_cows.y + random.uniform(-16, 16), "cow", pen_cows) for _ in range(self.params.initial_cows)]
        + [Livestock(pen_pigs.x + random.uniform(-16, 16), pen_pigs.y + random.uniform(-16, 16), "pig", pen_pigs) for _ in range(self.params.initial_pigs)]
        + [Livestock(pen_horses.x + random.uniform(-16, 16), pen_horses.y + random.uniform(-16, 16), "horse", pen_horses) for _ in range(self.params.initial_horses)]
    )

    self.prey = (
        [Prey(random.uniform(60, WIDTH - 60), random.uniform(60, HEIGHT - 60), "rabbit") for _ in range(self.params.initial_rabbits)]
        + [Prey(random.uniform(60, WIDTH - 60), random.uniform(60, HEIGHT - 60), "deer") for _ in range(self.params.initial_deer)]
    )

    self.predators = (
        [Predator(random.uniform(40, 180), random.uniform(40, 180), "wolf") for _ in range(self.params.initial_wolves)]
        + [Predator(random.uniform(120, 320), random.uniform(40, 160), "lion") for _ in range(self.params.initial_lions)]
        + [Predator(WIDTH - 140, HEIGHT - 140, "bear") for _ in range(self.params.initial_bears)]
    )

  @property
  def phase(self) -> float:
    return (self.tick % DAY_LENGTH) / DAY_LENGTH

  @property
  def is_night(self) -> bool:
    return self.phase > NIGHT_PHASE_START

  def queue_church(self) -> bool:
    return self.economy.queue_building("church", WIDTH * 0.5 - 190, HEIGHT * 0.52 - 10)

  def queue_tavern(self) -> bool:
    return self.economy.queue_building("tavern", WIDTH * 0.5 + 190, HEIGHT * 0.52 - 10)

  def queue_silo(self) -> bool:
    return self.economy.queue_building("silo", WIDTH * 0.5 - 240, HEIGHT * 0.52 - 70)

  def queue_warehouse(self) -> bool:
    return self.economy.queue_building("warehouse", WIDTH * 0.5 + 240, HEIGHT * 0.52 - 70)

  def queue_mill(self) -> bool:
    return self.economy.queue_building("mill", WIDTH * 0.5, HEIGHT * 0.52 - 180)

  def spawn_food_cluster(self, x: float, y: float, count: int = 10) -> None:
    for _ in range(count):
      self.foods.append(Food(x + random.uniform(-26, 26), y + random.uniform(-26, 26)))

  def spawn_predator(self, x: float, y: float, species: str = "wolf") -> None:
    self.predators.append(Predator(x, y, species=species))
    self._collapsed.discard("predators")

  def dump_console_report(self, reason: str = "STATUS") -> None:
    print(
        f"[{reason} tick={self.tick}] H={len(self.humans)} Prey={len(self.prey)} "
        f"Live={len(self.livestock)} Pred={len(self.predators)} | "
        f"Wheat={self.economy.wheat:.0f} Flour={self.economy.flour:.0f} "
        f"Wood={self.economy.wood:.0f} Ore={self.economy.ore:.0f} Hides={self.economy.hides:.0f}"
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
    if len(self.resources) < 160 and random.random() < 0.08:
      self.resources.append(ResourceNode.random_node(random.choice(["wood", "ore"])))

    for crop in self.wheat_crops:
      crop.growth = min(1.0, crop.growth + 0.0012)

    for idx, w in enumerate(self.waters):
      pond_fish = [f for f in self.fish if f.pond_index == idx]
      if len(pond_fish) < self.params.fish_per_pond and random.random() < 0.02:
        ang = random.uniform(0, math.tau)
        self.fish.append(Fish(idx, w.x + math.cos(ang) * 12, w.y + math.sin(ang) * 12, math.cos(ang), math.sin(ang)))
      for f in pond_fish:
        f.step(w.x, w.y, w.radius)

    for b in self.buildings:
      if b.kind == "guard_tower" and b.completed:
        if b.cooldown > 0:
          b.cooldown -= 1
        else:
          targets = [p for p in self.predators if p.alive and dist(b, p) < 220]
          if targets:
            t = min(targets, key=lambda p: dist(b, p))
            ang = math.atan2(t.y - b.y, t.x - b.x)
            self.arrows.append(Arrow(b.x, b.y, math.cos(ang), math.sin(ang), -1, 24.0))
            b.cooldown = 120

    for h in self.humans:
      h.update(
          self.humans, self.predators, self.livestock, self.foods,
          self.wheat_crops, self.resources, self.waters, self.fish,
          self.corpses, self.buildings, self.economy, self.arrows, self.anims, night,
      )
    for a in self.prey:
      a.update(self.prey, self.predators, self.foods, self.waters)
    for l in self.livestock:
      l.update(self.predators, self.waters)
    for p in self.predators:
      p.update(self.predators, self.prey, self.livestock, self.humans, self.waters, self.corpses, self.anims, night)

    for arrow in self.arrows:
      arrow.update()
      if not arrow.alive:
        continue
      for pred in self.predators:
        if pred.alive and dist(arrow, pred) < pred.radius + 4:
          pred.hp -= arrow.damage
          arrow.alive = False
          self.anims.append(AttackAnim(pred.x, pred.y, arrow.angle, "hit", ttl=10, max_ttl=10, radius=14))
          if pred.hp <= 0:
            pred.alive = False
            shooter = next((h for h in self.humans if h.id == arrow.owner_id), None)
            if shooter:
              shooter.memory.kills += 1
              shooter.gain_xp(45.0)
          break

    for h in self.humans:
      if not h.alive:
        self.corpses.append(Corpse("human", h.x, h.y, 45.0, 1.0))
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
      c.decay -= 0.035

    self.arrows = [a for a in self.arrows if a.alive]
    self.anims = [fx for fx in self.anims if fx.step()]
    self.corpses = [c for c in self.corpses if c.alive]
    self.resources = [r for r in self.resources if r.amount > 0]
    self.humans = [h for h in self.humans if h.alive]
    self.prey = [a for a in self.prey if a.alive]
    self.livestock = [l for l in self.livestock if l.alive]
    self.predators = [p for p in self.predators if p.alive]
    self._check_collapses()