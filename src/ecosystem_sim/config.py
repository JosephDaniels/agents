from dataclasses import dataclass

WIDTH = 1200
HEIGHT = 760
FPS = 60

# Slower overall simulation speed (movement + decay)
SIM_TIME_SCALE = 0.55

DAY_LENGTH = 2400
NIGHT_PHASE_START = 0.60

BG_DAY = (34, 48, 38)
BG_NIGHT = (14, 18, 28)

WATER_COLOR = (50, 120, 210)
FOOD_COLOR = (90, 220, 100)
WOOD_COLOR = (120, 82, 45)
ORE_COLOR = (150, 160, 175)

HUMAN_COLOR = (240, 205, 160)
HUMAN_TOOL_COLOR = (255, 230, 90)
RABBIT_COLOR = (225, 225, 235)
DEER_COLOR = (195, 155, 110)
WOLF_COLOR = (210, 75, 75)
BEAR_COLOR = (125, 55, 45)

BUILDING_COSTS = {
    "church": {"wood": 20, "ore": 8},
    "tavern": {"wood": 24, "ore": 12},
}


@dataclass(frozen=True)
class SimParams:
  initial_foods: int = 110
  max_foods: int = 140
  food_spawn_chance: float = 0.25
  initial_wood: int = 45
  initial_ore: int = 35
  humans_per_house: int = 4
  initial_rabbits: int = 16
  initial_deer: int = 12
  initial_wolves: int = 4
  initial_bears: int = 2