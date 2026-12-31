from dataclasses import dataclass

WIDTH = 1200
HEIGHT = 760
FPS = 60

SIM_TIME_SCALE = 0.55

DAY_LENGTH = 2400
NIGHT_PHASE_START = 0.60

BG_DAY = (34, 48, 38)
BG_NIGHT = (14, 18, 28)

WATER_COLOR = (50, 120, 210)
FISH_COLOR = (175, 225, 255)
FOOD_COLOR = (90, 220, 100)
WHEAT_COLOR = (232, 200, 92)
WOOD_COLOR = (120, 82, 45)
ORE_COLOR = (150, 160, 175)
CORPSE_COLOR = (155, 65, 75)

HUMAN_COLOR = (240, 205, 160)
HUMAN_TOOL_COLOR = (255, 230, 90)

RABBIT_COLOR = (225, 225, 235)
DEER_COLOR = (195, 155, 110)

WOLF_COLOR = (195, 75, 75)
LION_COLOR = (225, 165, 65)
BEAR_COLOR = (115, 58, 46)

COW_COLOR = (238, 236, 230)
PIG_COLOR = (235, 155, 165)
HORSE_COLOR = (145, 95, 55)

BUILDING_COSTS = {
    "church": {"wood": 20, "ore": 8},
    "tavern": {"wood": 24, "ore": 12},
    "silo": {"wood": 15, "ore": 4},
    "warehouse": {"wood": 22, "ore": 10},
    "mill": {"wood": 25, "ore": 12},
    "pen": {"wood": 12, "ore": 0},
}


@dataclass(frozen=True)
class SimParams:
  initial_foods: int = 160
  max_foods: int = 220
  food_spawn_chance: float = 0.40
  initial_wheat_patches: int = 24
  initial_wood: int = 100
  initial_ore: int = 60
  fish_per_pond: int = 10
  humans_per_house: int = 4
  initial_rabbits: int = 22
  initial_deer: int = 16
  initial_wolves: int = 4
  initial_lions: int = 2
  initial_bears: int = 2
  initial_cows: int = 6
  initial_pigs: int = 8
  initial_horses: int = 5