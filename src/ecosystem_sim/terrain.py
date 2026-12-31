import math
import random
from .config import HEIGHT, TERRAIN_TILE_SIZE, WIDTH


class TerrainMap:

  def __init__(self):
    self.tile_size = TERRAIN_TILE_SIZE
    self.cols = math.ceil(WIDTH / self.tile_size)
    self.rows = math.ceil(HEIGHT / self.tile_size)

    # Base biome patches
    seeds = [
        (WIDTH * 0.20, HEIGHT * 0.72, "sand", 340),
        (WIDTH * 0.78, HEIGHT * 0.25, "rock", 360),
        (WIDTH * 0.35, HEIGHT * 0.35, "mud", 260),
        (WIDTH * 0.72, HEIGHT * 0.78, "mud", 280),
    ]
    self.tiles: list[list[str]] = []
    self.density: list[list[float]] = []  # trees/rocks clutter
    self.road_wear: list[list[float]] = []  # 0.0 -> 1.0
    self.footprints: list[list[float]] = []  # [x, y, angle, alpha]
    self._foot_side: int = 1

    for r in range(self.rows):
      row_t = []
      row_d = []
      row_w = []
      cy = (r + 0.5) * self.tile_size
      for c in range(self.cols):
        cx = (c + 0.5) * self.tile_size
        biome = "grass"
        for sx, sy, kind, rad in seeds:
          if math.hypot(cx - sx, cy - sy) < rad + random.uniform(-45, 45):
            biome = kind
            break
        clutter = 0.0
        if biome == "grass" and random.random() < 0.22:
          clutter = random.uniform(0.3, 0.85)
        elif biome == "rock":
          clutter = random.uniform(0.45, 1.0)
        row_t.append(biome)
        row_d.append(clutter)
        row_w.append(0.0)
      self.tiles.append(row_t)
      self.density.append(row_d)
      self.road_wear.append(row_w)

  def _cell(self, x: float, y: float) -> tuple[int, int]:
    c = max(0, min(self.cols - 1, int(x // self.tile_size)))
    r = max(0, min(self.rows - 1, int(y // self.tile_size)))
    return c, r

  def biome_at(self, x: float, y: float) -> str:
    c, r = self._cell(x, y)
    return self.tiles[r][c]

  def road_at(self, x: float, y: float) -> float:
    c, r = self._cell(x, y)
    return self.road_wear[r][c]

  def record_footstep(
      self,
      x: float,
      y: float,
      angle: float = 0.0,
      amount: float = 0.014,
  ) -> None:
    c, r = self._cell(x, y)
    self.road_wear[r][c] = min(1.0, self.road_wear[r][c] + amount)
    perp_x = -math.sin(angle) * 2.4 * self._foot_side
    perp_y = math.cos(angle) * 2.4 * self._foot_side
    self._foot_side *= -1
    self.footprints.append([x + perp_x, y + perp_y, angle, 1.0])
    if len(self.footprints) > 450:
      del self.footprints[: len(self.footprints) - 450]

  def fade_footprints(self, rate: float = 0.0018) -> None:
    kept = []
    for fp in self.footprints:
      fp[3] -= rate
      if fp[3] > 0.05:
        kept.append(fp)
    self.footprints = kept

  def speed_multiplier(self, x: float, y: float) -> float:
    c, r = self._cell(x, y)
    biome = self.tiles[r][c]
    base = {
        "grass": 1.0,
        "sand": 0.82,
        "mud": 0.68,
        "rock": 0.62,
    }.get(biome, 1.0)
    clutter_penalty = self.density[r][c] * 0.28
    road_bonus = self.road_wear[r][c] * 0.35
    return max(0.38, base - clutter_penalty + road_bonus)