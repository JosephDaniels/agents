import math
import random
from .agents import Human, Predator, Prey, dist
from .buildings import Building
from .config import DAY_LENGTH, HEIGHT, NIGHT_PHASE_START, WIDTH, SimParams
from .economy import VillageEconomy
from .fx import AttackAnim
from .world import Arrow, Food, ResourceNode, WaterSource


class SimulationEngine:

  def __init__(self, params: SimParams | None = None):
    self.params = params or SimParams()
    self.tick = 0
    self.paused = False
    self.economy = VillageEconomy()
    self.arrows: list[Arrow] = []
    self.anims: list[AttackAnim] = []
    self._collapsed: set[str] = set()

    cx, cy = WIDTH * 0.5, HEIGHT * 0.52
    self.waters = [WaterSource(240, 520, 58), WaterSource(940, 230, 62)]
    self.buildings = [
        Building("town_hall", cx, cy, radius=26, progress=100.0),
        Building("campfire", cx, cy + 52, radius=14, progress=100.0),
        Building("blacksmith", cx - 78, cy + 12, radius=22, progress=100.0),
        Building("guard_tower", cx + 78, cy + 12, radius=20, progress=100.0),
        Building("house", cx - 45, cy - 58, radius=22, progress=100.0),
        Building("house", cx + 48, cy - 58, radius=22, progress=100.0),
    ]

    self.foods = [Food.random_pos() for _ in range(self.params.initial_foods)]
    self.resources = [ResourceNode.random_node("wood") for _ in range(self.params.initial_wood)] + [
        ResourceNode.random_node("ore") for _ in range(self.params.initial_ore)
    ]

    houses = [b for b in self.buildings if b.kind == "house"]
    self.humans = [
        Human(h.x + random.uniform(-24, 24), h.y + random.uniform(-24, 24), h)
        for h in houses
        for _ in range(self.params.humans_per_house)
    ]

    self.prey = [
        Prey(random.uniform(60, WIDTH - 60), random.uniform(60, HEIGHT - 60), "rabbit")
        for _ in range(self.params.initial_rabbits)
    ] + [
        Prey(random.uniform(60, WIDTH - 60), random.uniform(60, HEIGHT - 60), "deer")
        for _ in range(self.params.initial_deer)
    ]

    self.predators = [
        Predator(random.uniform(40, 180), random.uniform(40, 180), "wolf")
        for _ in range(self.params.initial_wolves)
    ] + [
        Predator(WIDTH - 120, HEIGHT - 120, "bear")
        for _ in range(self.params.initial_bears)
    ]

  @property
  def phase(self) -> float:
    return (self.tick % DAY_LENGTH) / DAY_LENGTH

  @property
  def is_night(self) -> bool:
    return self.phase > NIGHT_PHASE_START

  def queue_church(self) -> bool:
    return self.economy.queue_building("church", WIDTH * 0.5 - 135, HEIGHT * 0.52 - 20)

  def queue_tavern(self) -> bool:
    return self.economy.queue_building("tavern", WIDTH * 0.5 + 135, HEIGHT * 0.52 - 20)

  def spawn_food_cluster(self, x: float, y: float, count: int = 6) -> None:
    for _ in range(count):
      self.foods.append(Food(x + random.uniform(-20, 20), y + random.uniform(-20, 20)))

  def spawn_predator(self, x: float, y: float, species: str = "wolf") -> None:
    self.predators.append(Predator(x, y, species=species))
    self._collapsed.discard("predators")

  def dump_console_report(self, reason: str = "STATUS") -> None:
    jobs: dict[str, int] = {}
    for h in self.humans:
      jobs[h.job] = jobs.get(h.job, 0) + 1
    print(
        f"[{reason} tick={self.tick}] "
        f"Humans={len(self.humans)} (jobs={jobs}) | "
        f"Prey={len(self.prey)} | Predators={len(self.predators)} | "
        f"Stock(food={self.economy.food_stock:.0f}, wood={self.economy.wood:.0f}, ore={self.economy.ore:.0f}) | "
        f"Arrows={len(self.arrows)}"
    )

  def _check_collapses(self) -> None:
    for label, pop in (
        ("humans", self.humans),
        ("prey", self.prey),
        ("predators", self.predators),
    ):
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
    if len(self.resources) < 80 and random.random() < 0.04:
      self.resources.append(ResourceNode.random_node(random.choice(["wood", "ore"])))

    # Guard towers fire support arrows
    for b in self.buildings:
      if b.kind == "guard_tower" and b.completed:
        if b.cooldown > 0:
          b.cooldown -= 1
        else:
          targets = [p for p in self.predators if p.alive and dist(b, p) < 220]
          if targets:
            t = min(targets, key=lambda p: dist(b, p))
            ang = math.atan2(t.y - b.y, t.x - b.x)
            self.arrows.append(Arrow(b.x, b.y, math.cos(ang), math.sin(ang), owner_id=-1, damage=24.0))
            self.anims.append(AttackAnim(b.x, b.y, ang, "bow", ttl=10, max_ttl=10, radius=16))
            b.cooldown = 95

    for h in self.humans:
      h.update(
          self.humans,
          self.predators,
          self.foods,
          self.resources,
          self.waters,
          self.buildings,
          self.economy,
          self.arrows,
          self.anims,
          night,
      )
    for a in self.prey:
      a.update(self.prey, self.predators, self.foods, self.waters)
    for p in self.predators:
      p.update(self.predators, self.prey, self.humans, self.waters, self.anims, night)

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

    self.arrows = [a for a in self.arrows if a.alive]
    self.anims = [fx for fx in self.anims if fx.step()]
    self.resources = [r for r in self.resources if r.amount > 0]
    self.humans = [h for h in self.humans if h.alive]
    self.prey = [a for a in self.prey if a.alive]
    self.predators = [p for p in self.predators if p.alive]
    self._check_collapses()