import random
from .agents import Predator
from .config import DAY_LENGTH, HEIGHT, WIDTH
from .world import BigRock, SmallRock


def _setup_combat(sim) -> str:
  cx, cy = WIDTH * 0.5, HEIGHT * 0.52
  sim.predators = [
      Predator(cx + 150, cy + 20, "lion"),
      Predator(cx + 185, cy + 55, "wolf"),
      Predator(cx + 210, cy + 10, "wolf"),
  ]
  for h in sim.humans[:6]:
    h.x, h.y = cx + 70, cy + random.uniform(-25, 25)
    h.has_bow = True
    h.arrows_left = 10
  return "Scenario: combat"


def _setup_fishing(sim) -> str:
  w = sim.waters[0]
  for h in sim.humans[:4]:
    h.job = "fisherman"
    h.x, h.y = w.x - w.radius - 16, w.y + random.uniform(-20, 20)
  return "Scenario: fishing"


def _setup_mining(sim) -> str:
  cx, cy = WIDTH * 0.5, HEIGHT * 0.52
  sim.big_rocks = [BigRock(cx + 140, cy - 30, ore=140.0) for _ in range(3)]
  sim.small_rocks = [
      SmallRock(cx + 165, cy - 10, ore=18.0),
      SmallRock(cx + 178, cy - 26, ore=18.0),
  ]
  for h in sim.humans[:4]:
    h.has_pickaxe = True
    h.x, h.y = cx + 115, cy - 30 + random.uniform(-25, 25)
  return "Scenario: mining"


def _setup_social(sim) -> str:
  cx, cy = WIDTH * 0.5, HEIGHT * 0.52
  for i, h in enumerate(sim.humans[:6]):
    h.x, h.y = cx + (i - 2.5) * 18, cy + 68
    h.social = 25.0
    h.goal_ticks = 0
  return "Scenario: social"


def _setup_sleep(sim) -> str:
  sim.tick = int(DAY_LENGTH * 0.72)
  for h in sim.humans:
    h.energy = 15.0
    h.sleeping = False
  return "Scenario: sleep (indoor)"


def _setup_tribe(sim) -> str:
  tribe = next(
      (b for b in sim.buildings if b.active_task == "forest tribe fire"),
      sim.buildings[0],
  )
  for h in sim.humans:
    if h.faction == "forest_tribe":
      h.x, h.y = tribe.x + random.uniform(-35, 35), tribe.y + random.uniform(-35, 35)
  return "Scenario: tribe"


SCENARIOS: dict[str, callable] = {
    "combat": _setup_combat,
    "fishing": _setup_fishing,
    "mining": _setup_mining,
    "social": _setup_social,
    "sleep": _setup_sleep,
    "tribe": _setup_tribe,
}


def run_scenario(sim, name: str) -> str:
  fn = SCENARIOS.get(name)
  if fn is None:
    return f"Unknown scenario: {name}"
  sim._reset_world()
  return fn(sim)