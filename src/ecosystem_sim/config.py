from dataclasses import dataclass

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 780

WIDTH = 2400
HEIGHT = 1520
FPS = 60

# Brisk natural human-scale pacing (use Tab/=/- for fast-forward)
SIM_TIME_SCALE = 0.65

# 2 real-time minutes per full day/night cycle at 1x (60 FPS)
DAY_LENGTH = 7200
NIGHT_PHASE_START = 0.62
GESTATION_DAYS = 40
ANIMAL_GESTATION_DAYS = 40

TERRAIN_TILE_SIZE = 40

TERRAIN_COLORS = {
    "grass": (38, 66, 42),
    "sand": (176, 158, 108),
    "mud": (88, 66, 46),
    "rock": (92, 96, 104),
}
ROAD_COLOR = (148, 128, 96)
BG_NIGHT_TINT = (14, 18, 32)

WATER_COLOR = (48, 118, 208)
FISH_COLOR = (175, 225, 255)
FRUIT_COLOR = (235, 78, 92)
FOOD_COLOR = (90, 220, 100)
WHEAT_COLOR = (232, 200, 92)
TREE_COLOR = (56, 126, 62)
BIG_ROCK_COLOR = (128, 134, 145)
WOOD_COLOR = (120, 82, 45)
ORE_COLOR = (150, 160, 175)
CORPSE_COLOR = (155, 65, 75)
LOOT_COLOR = (255, 215, 110)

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
    "house": {"wood": 18, "ore": 4},
    "church": {"wood": 20, "ore": 8},
    "tavern": {"wood": 24, "ore": 12},
    "silo": {"wood": 15, "ore": 4},
    "warehouse": {"wood": 22, "ore": 10},
    "mill": {"wood": 25, "ore": 12},
    "bakery": {"wood": 22, "ore": 8},
    "tanning_shop": {"wood": 20, "ore": 6},
    "market_stall": {"wood": 14, "ore": 2},
    "well": {"wood": 10, "ore": 12},
    "masonry": {"wood": 14, "ore": 18},
    "brewery": {"wood": 22, "ore": 8},
    "town_bell": {"wood": 12, "ore": 16},
    "pen": {"wood": 12, "ore": 0},
}

ARROW_TIERS = {
    "flint": {"smithing": 0, "damage": 18.0},
    "bronze": {"smithing": 2, "damage": 26.0},
    "iron": {"smithing": 4, "damage": 35.0},
    "steel": {"smithing": 7, "damage": 48.0},
}


@dataclass(frozen=True)
class SimParams:
  initial_foods: int = 180
  max_foods: int = 260
  food_spawn_chance: float = 0.35
  initial_fruits: int = 90
  max_fruits: int = 140
  initial_trees: int = 85
  initial_big_rocks: int = 34
  initial_wheat_patches: int = 36
  initial_wood: int = 180
  initial_ore: int = 110
  fish_per_pond: int = 14
  humans_per_house: int = 4
  initial_houses: int = 3
  initial_rabbits: int = 36
  initial_deer: int = 28
  initial_wolves: int = 3
  initial_lions: int = 1
  initial_bears: int = 1
  initial_cows: int = 8
  initial_pigs: int = 10
  initial_horses: int = 8