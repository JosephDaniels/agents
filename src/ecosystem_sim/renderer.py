import math
import pygame
from .config import (
    BEAR_COLOR,
    BG_NIGHT_TINT,
    BIG_ROCK_COLOR,
    CORPSE_COLOR,
    COW_COLOR,
    DEER_COLOR,
    FISH_COLOR,
    FOOD_COLOR,
    FRUIT_COLOR,
    HEIGHT,
    HORSE_COLOR,
    HUMAN_COLOR,
    HUMAN_TOOL_COLOR,
    LION_COLOR,
    LOOT_COLOR,
    ORE_COLOR,
    PIG_COLOR,
    RABBIT_COLOR,
    ROAD_COLOR,
    TERRAIN_COLORS,
    TREE_COLOR,
    WATER_COLOR,
    WHEAT_COLOR,
    WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    WOLF_COLOR,
    WOOD_COLOR,
)

SHEEP_COLOR = (245, 245, 238)
FIBER_COLOR = (115, 195, 130)
PAVED_ROAD_COLOR = (196, 190, 178)
WARD_RADIUS = 125.0


class PygameRenderer:

  def __init__(self):
    self.screen = pygame.display.set_mode(
        (WINDOW_WIDTH, WINDOW_HEIGHT), pygame.RESIZABLE
    )
    pygame.display.set_caption("Emergent Ecosystem & Village Sim")
    self.font = pygame.font.SysFont("consolas", 14)
    self.small_font = pygame.font.SysFont("consolas", 12)

    self.zoom = 0.62
    self.cam_x = WIDTH * 0.5
    self.cam_y = HEIGHT * 0.52
    self.panning = False
    self._pan_last_pos: tuple[int, int] | None = None
    self.tree_brush_mode: bool = False

    self.selected_human_id: int | None = None
    self.selected_building = None
    self.selected_animal = None
    self.selected_animal_kind: str | None = None
    self.selected_object = None
    self.selected_object_kind: str | None = None
    self.show_inspector: bool = True
    self.show_tech_tree: bool = False

  @property
  def view_w(self) -> int:
    return self.screen.get_width()

  @property
  def view_h(self) -> int:
    return self.screen.get_height()

  def resize(self, w: int, h: int) -> None:
    self.screen = pygame.display.set_mode(
        (max(800, w), max(540, h)), pygame.RESIZABLE
    )

  def reset_camera(self) -> None:
    self.zoom = 0.62
    self.cam_x = WIDTH * 0.5
    self.cam_y = HEIGHT * 0.52
    self.panning = False
    self._pan_last_pos = None

  def begin_pan(self, sx: int, sy: int) -> None:
    self.panning = True
    self._pan_last_pos = (sx, sy)

  def update_pan(self, sx: int, sy: int) -> None:
    if not self.panning or self._pan_last_pos is None:
      return
    lx, ly = self._pan_last_pos
    self.cam_x = max(
        0.0, min(float(WIDTH), self.cam_x - (sx - lx) / self.zoom)
    )
    self.cam_y = max(
        0.0, min(float(HEIGHT), self.cam_y - (sy - ly) / self.zoom)
    )
    self._pan_last_pos = (sx, sy)

  def end_pan(self) -> None:
    self.panning = False
    self._pan_last_pos = None

  def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
    return (
        self.cam_x + (sx - self.view_w * 0.5) / self.zoom,
        self.cam_y + (sy - self.view_h * 0.5) / self.zoom,
    )

  def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
    return (
        int((wx - self.cam_x) * self.zoom + self.view_w * 0.5),
        int((wy - self.cam_y) * self.zoom + self.view_h * 0.5),
    )

  def _scaled_r(self, radius: float) -> int:
    return max(2, int(radius * self.zoom))

  def clear_selection(self) -> None:
    self.selected_human_id = None
    self.selected_building = None
    self.selected_animal = None
    self.selected_animal_kind = None
    self.selected_object = None
    self.selected_object_kind = None

  def select_animal_at(self, sim, sx: float, sy: float) -> bool:
    pools = [
        ("predator", sim.predators),
        ("livestock", sim.livestock),
        ("prey", sim.prey),
    ]
    candidates = []
    for kind, items in pools:
      for a in items:
        if not getattr(a, "alive", True):
          continue
        ax, ay = self.world_to_screen(a.x, a.y)
        hit_r = max(16.0, a.radius * self.zoom + 9.0)
        d2 = (ax - sx) ** 2 + (ay - sy) ** 2
        if d2 <= hit_r**2:
          candidates.append((d2, kind, a))
    if not candidates:
      return False
    _, kind, nearest = min(candidates, key=lambda item: item[0])
    self.clear_selection()
    self.selected_animal = nearest
    self.selected_animal_kind = kind
    self.show_inspector = True
    return True

  def select_human_at(self, sim, sx: float, sy: float) -> bool:
    candidates = []
    for h in sim.humans:
      if not h.alive:
        continue
      hx, hy = self.world_to_screen(h.x, h.y)
      hit_r = max(16.0, h.radius * self.zoom + 10.0)
      d2 = (hx - sx) ** 2 + (hy - sy) ** 2
      if d2 <= hit_r**2:
        candidates.append((d2, h))
    if not candidates:
      return False
    _, nearest = min(candidates, key=lambda item: item[0])
    self.clear_selection()
    self.selected_human_id = nearest.id
    self.show_inspector = True
    return True

  def select_building_at(self, sim, sx: float, sy: float) -> bool:
    all_b = list(sim.buildings) + list(sim.economy.build_queue)
    candidates = []
    for b in all_b:
      bx, by = self.world_to_screen(b.x, b.y)
      hit_r = max(20.0, b.radius * self.zoom + 8.0)
      d2 = (bx - sx) ** 2 + (by - sy) ** 2
      if d2 <= hit_r**2:
        candidates.append((d2, b))
    if not candidates:
      return False
    _, nearest = min(candidates, key=lambda item: item[0])
    self.clear_selection()
    self.selected_building = nearest
    self.show_inspector = True
    return True

  def select_object_at(self, sim, sx: float, sy: float) -> bool:
    pools = [
        ("corpse", sim.corpses),
        ("small_rock", getattr(sim, "small_rocks", [])),
        ("big_rock", getattr(sim, "big_rocks", [])),
        ("tree", getattr(sim, "trees", [])),
        ("wheat_crop", getattr(sim, "wheat_crops", [])),
        ("resource", getattr(sim, "resources", [])),
        ("ground_item", sim.ground_items),
        ("ground_arrow", sim.ground_arrows),
        ("fiber_patch", getattr(sim, "fiber_patches", [])),
        ("fruit", getattr(sim, "fruits", [])),
        ("food", sim.foods),
        ("fish", getattr(sim, "fish", [])),
        ("water", getattr(sim, "waters", [])),
    ]
    candidates = []
    for kind, items in pools:
      for obj in items:
        ox, oy = self.world_to_screen(obj.x, obj.y)
        r = getattr(obj, "radius", 6)
        hit_r = max(14.0, r * self.zoom + (0.0 if kind == "water" else 7.0))
        d2 = (ox - sx) ** 2 + (oy - sy) ** 2
        if d2 <= hit_r**2:
          # Prefer smaller clickable targets (e.g. fish over pond)
          candidates.append((1 if kind == "water" else 0, d2, kind, obj))
    if not candidates:
      return False
    _, _, kind, nearest = min(candidates, key=lambda item: (item[0], item[1]))
    self.clear_selection()
    self.selected_object = nearest
    self.selected_object_kind = kind
    self.show_inspector = True
    return True

  def get_selected_human(self, sim):
    if self.selected_human_id is None:
      return None
    return next((h for h in sim.humans if h.id == self.selected_human_id), None)

  def get_selected_character(self, sim):
    h = self.get_selected_human(sim)
    if h is not None:
      return h
    if self.selected_animal is not None and getattr(self.selected_animal, "alive", True):
      return self.selected_animal
    return None

  def follow_selected(self, sim) -> None:
    if self.panning:
      return
    target = self.get_selected_character(sim)
    if target is None:
      return
    lerp = 0.22
    self.cam_x = max(0.0, min(float(WIDTH), self.cam_x + (target.x - self.cam_x) * lerp))
    self.cam_y = max(0.0, min(float(HEIGHT), self.cam_y + (target.y - self.cam_y) * lerp))

  def _draw_terrain_and_roads(self, sim, is_night: bool) -> None:
    tmap = sim.terrain
    ts = tmap.tile_size
    paved = getattr(tmap, "paved", None)
    vw, vh = self.view_w, self.view_h
    wear_overlay = pygame.Surface((vw, vh), pygame.SRCALPHA)
    for r in range(tmap.rows):
      wy = r * ts
      _, sy = self.world_to_screen(0, wy)
      sh = max(1, int(ts * self.zoom) + 1)
      if sy + sh < 0 or sy > vh:
        continue
      for c in range(tmap.cols):
        wx = c * ts
        sx, _ = self.world_to_screen(wx, 0)
        sw = max(1, int(ts * self.zoom) + 1)
        if sx + sw < 0 or sx > vw:
          continue
        biome = tmap.tiles[r][c]
        col = TERRAIN_COLORS.get(biome, (38, 66, 42))
        if is_night:
          col = (
              max(0, col[0] - 22),
              max(0, col[1] - 26),
              max(0, col[2] - 18),
          )
        pygame.draw.rect(self.screen, col, (sx, sy, sw, sh))
        if paved and paved[r][c]:
          pygame.draw.rect(self.screen, PAVED_ROAD_COLOR, (sx, sy, sw, sh))
          pygame.draw.rect(self.screen, (110, 106, 98), (sx, sy, sw, sh), 1)
        else:
          wear = tmap.road_wear[r][c]
          if wear > 0.08:
            # Soft rounded worn-earth patch instead of a hard grid square
            cx_s = sx + sw // 2
            cy_s = sy + sh // 2
            pr = max(4, int(ts * (0.45 + 0.40 * wear) * self.zoom))
            alpha = min(155, int(wear * 165))
            rcol = (
                (ROAD_COLOR[0] - 28, ROAD_COLOR[1] - 28, ROAD_COLOR[2] - 22, alpha)
                if is_night
                else (ROAD_COLOR[0], ROAD_COLOR[1], ROAD_COLOR[2], alpha)
            )
            pygame.draw.circle(wear_overlay, rcol, (cx_s, cy_s), pr)

    # Fresh angled footprints that fade over time
    for fp in getattr(tmap, "footprints", []):
      fx, fy, fang, falpha = fp
      sx, sy = self.world_to_screen(fx, fy)
      if sx < -8 or sx > vw + 8 or sy < -8 or sy > vh + 8:
        continue
      a = max(0, min(145, int(falpha * 130)))
      dot_col = (28, 22, 16, a) if is_night else (58, 44, 30, a)
      step_len = max(2, int(3.2 * self.zoom))
      x2 = sx + int(math.cos(fang) * step_len)
      y2 = sy + int(math.sin(fang) * step_len)
      pygame.draw.line(wear_overlay, dot_col, (sx, sy), (x2, y2), max(1, int(2.2 * self.zoom)))

    self.screen.blit(wear_overlay, (0, 0))

  def _draw_campfire_wards(self, sim) -> None:
    overlay = pygame.Surface((self.view_w, self.view_h), pygame.SRCALPHA)
    for b in sim.buildings:
      if b.kind == "campfire" and b.completed:
        sx, sy = self.world_to_screen(b.x, b.y)
        wr = max(8, int(WARD_RADIUS * self.zoom))
        pygame.draw.circle(overlay, (255, 165, 65, 38), (sx, sy), wr, 1)
    self.screen.blit(overlay, (0, 0))

  def _draw_relationship_lines(self, selected_human, sim) -> None:
    relations = getattr(selected_human, "relations", None)
    if not relations:
      return

    overlay = pygame.Surface((self.view_w, self.view_h), pygame.SRCALPHA)
    x1, y1 = self.world_to_screen(selected_human.x, selected_human.y)
    by_id = {h.id: h for h in sim.humans if h.alive}

    for other_id, score in relations.items():
      if other_id == selected_human.id:
        continue
      other = by_id.get(other_id)
      if other is None:
        continue

      if score >= 20.0:
        strength = min(1.0, (score - 20.0) / 80.0)
        color = (85, 225, 120, int(65 + strength * 95))
      elif score <= -20.0:
        strength = min(1.0, (-score - 20.0) / 80.0)
        color = (235, 80, 80, int(65 + strength * 95))
      else:
        continue

      x2, y2 = self.world_to_screen(other.x, other.y)
      width = 1 if strength < 0.45 else 2
      pygame.draw.line(overlay, color, (x1, y1), (x2, y2), width)

    self.screen.blit(overlay, (0, 0))

  def _draw_tree(self, t, is_night: bool) -> None:
    sx, sy = self.world_to_screen(t.x, t.y)
    if sx < -40 or sx > self.view_w + 40 or sy < -40 or sy > self.view_h + 40:
      return
    full_ratio = max(0.0, min(1.0, t.wood / 45.0))
    scale = 0.55 + 0.45 * full_ratio
    canopy_r = max(5, int(t.radius * 1.55 * scale * self.zoom))
    trunk_w = max(2, int(t.radius * 0.52 * self.zoom))
    trunk_h = max(3, int(t.radius * 0.9 * self.zoom))

    # Ground shadow
    shadow_w = max(6, int(canopy_r * 1.9))
    shadow_h = max(3, int(canopy_r * 0.85))
    pygame.draw.ellipse(
        self.screen,
        (14, 24, 16) if is_night else (24, 42, 26),
        (sx - shadow_w // 2 + 2, sy + max(1, trunk_h // 2) - shadow_h // 2, shadow_w, shadow_h),
    )

    # Trunk
    trunk_col = (68, 44, 24) if is_night else (104, 68, 36)
    pygame.draw.rect(
        self.screen,
        trunk_col,
        (sx - trunk_w // 2, sy - trunk_h // 4, trunk_w, trunk_h),
    )

    # Layered leafy canopy
    cy = sy - max(2, int(canopy_r * 0.55))
    outer_col = (18, 48, 22) if is_night else (24, 72, 30)
    mid_col = (34, 86, 40) if is_night else TREE_COLOR
    hi_col = (56, 118, 56) if is_night else (96, 174, 82)
    pygame.draw.circle(self.screen, outer_col, (sx, cy), canopy_r)
    pygame.draw.circle(
        self.screen,
        mid_col,
        (sx, cy - max(1, canopy_r // 8)),
        max(3, int(canopy_r * 0.78)),
    )
    pygame.draw.circle(
        self.screen,
        hi_col,
        (sx - max(1, canopy_r // 4), cy - max(1, canopy_r // 3)),
        max(2, int(canopy_r * 0.36)),
    )

  def _draw_building(self, b, is_night: bool, is_selected: bool) -> None:
    palette = {
        "town_hall": (150, 105, 65),
        "campfire": (235, 120, 35),
        "blacksmith": (95, 100, 115),
        "guard_tower": (125, 125, 140),
        "silo": (215, 185, 85),
        "warehouse": (110, 125, 150),
        "mill": (185, 155, 110),
        "bakery": (205, 130, 75),
        "tanning_shop": (145, 92, 62),
        "pottery": (190, 118, 86),
        "market_stall": (205, 165, 82),
        "well": (92, 132, 178),
        "masonry": (132, 136, 144),
        "brewery": (168, 108, 52),
        "town_bell": (232, 200, 72),
        "trough": (138, 102, 64),
        "pen": (115, 85, 50),
        "house": (130, 90, 55),
        "church": (210, 215, 235),
        "tavern": (175, 110, 50),
        "a_frame": (135, 108, 72),
        "lean_to": (120, 98, 66),
        "shack": (105, 86, 62),
    }
    sx, sy = self.world_to_screen(b.x, b.y)
    sr = self._scaled_r(b.radius)
    color = palette.get(b.kind, (140, 140, 140))
    if b.kind == "pen":
      pygame.draw.circle(self.screen, color, (sx, sy), sr, 3)
    else:
      pygame.draw.circle(self.screen, color, (sx, sy), sr)
    if not b.completed:
      bar_w = max(24, sr * 2)
      pygame.draw.rect(
          self.screen, (30, 30, 30), (sx - bar_w // 2, sy - sr - 10, bar_w, 5)
      )
      pygame.draw.rect(
          self.screen,
          (110, 225, 130),
          (sx - bar_w // 2, sy - sr - 10, int(bar_w * (b.progress / 100.0)), 5),
      )
    if b.kind == "campfire":
      pygame.draw.circle(
          self.screen, (255, 220, 90), (sx, sy), max(3, sr // 2)
      )
    elif b.kind == "well":
      pygame.draw.circle(self.screen, (52, 138, 224), (sx, sy), max(3, int(sr * 0.62)))
      pygame.draw.circle(self.screen, (148, 152, 160), (sx, sy), sr, 2)
    elif b.kind == "market_stall":
      rw, rh = max(8, int(sr * 1.4)), max(5, int(sr * 0.65))
      pygame.draw.rect(self.screen, (215, 78, 62), (sx - rw // 2, sy - rh, rw, rh // 2 + 2))
      pygame.draw.rect(self.screen, (152, 108, 62), (sx - rw // 2 + 2, sy, rw - 4, max(3, rh // 2)))
    elif is_night and b.kind in ("house", "town_hall", "tavern", "bakery"):
      pygame.draw.circle(
          self.screen, (255, 225, 120), (sx, sy), max(2, sr // 3)
      )
    if is_selected:
      pygame.draw.circle(self.screen, (80, 235, 255), (sx, sy), sr + 5, 2)
    label = (
        f"HOUSE ({b.occupants})"
        if (b.kind == "house" and b.completed)
        else (
            f"{b.kind.upper()} {int(b.progress)}%"
            if not b.completed
            else b.kind.replace("_", " ").upper()
        )
    )
    txt = self.small_font.render(label, True, (235, 235, 235))
    self.screen.blit(txt, (sx - txt.get_width() // 2, sy + sr + 2))

  def _draw_anims(self, sim) -> None:
    for fx in sim.anims:
      sx, sy = self.world_to_screen(fx.x, fx.y)
      sr = self._scaled_r(fx.radius)
      color = {
          "slash": (255, 240, 150),
          "bow": (220, 255, 200),
          "bite": (255, 90, 90),
          "claw": (255, 150, 70),
          "hit": (255, 255, 255),
      }.get(fx.kind, (255, 255, 255))
      if fx.kind == "hit":
        pygame.draw.circle(
            self.screen,
            color,
            (sx, sy),
            max(2, int(sr * (1.2 - fx.ttl / max(1, fx.max_ttl)))),
            2,
        )
      else:
        pygame.draw.arc(
            self.screen,
            color,
            pygame.Rect(sx - sr, sy - sr, sr * 2, sr * 2),
            fx.angle - 0.65,
            fx.angle + 0.65,
            3,
        )

  def _draw_human_inspector(self, h, sim) -> None:
    alive_humans = [x for x in sim.humans if x.alive]
    idx = next(
        (i + 1 for i, x in enumerate(alive_humans) if x.id == h.id), 0
    )
    faction = getattr(h, "faction", "village").replace("_", " ").upper()
    sleep_info = (
        f"ASLEEP ({getattr(h, 'sleep_spot', 'bed')})"
        if getattr(h, "sleeping", False)
        else "AWAKE"
    )
    clothing = getattr(h, "clothing_type", "none")

    panel = pygame.Surface((425, 505), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 232))
    pygame.draw.rect(
        panel, (120, 185, 235), panel.get_rect(), width=1, border_radius=6
    )

    s = h.stats
    gait_label = getattr(h, "gait", "walk").replace("_", " ").upper()
    stride_len = getattr(h, "stride_length", 0.0)
    sex_tag = getattr(h, "sex", "?").upper()
    preg_tag = " | PREGNANT" if getattr(h, "pregnant", False) else ""
    primary_job = h.job.replace("_", " ").title()
    secondary_raw = getattr(h, "side_hustle", None)
    secondary_job = secondary_raw.replace("_", " ").title() if secondary_raw else "None"
    inj_list = ", ".join(getattr(h, "injuries", [])[-3:]) or "none"
    combat_log = getattr(h, "last_combat_log", "none")
    gear_line = (
        f"Gear: {getattr(h, 'melee_weapon', 'none').title()} | "
        f"Shield:{'Y' if getattr(h, 'has_shield', False) else 'N'} | "
        f"Armor:{getattr(h, 'armor_type', 'none').title()}"
    )
    lines = [
        f"[{idx}/{len(alive_humans)}  [ / ]]  {h.name} (#{h.id}) Lv.{h.level} [{sex_tag}{preg_tag}]",
        f"Primary: {primary_job} | Secondary: {secondary_job} | {getattr(h, 'wealth', 0):.0f}g",
        f"Doing: {h.activity}",
        f"Gait: {gait_label}  |  Stride: {stride_len:.2f}  |  Smith:Lv.{getattr(h, 'smithing_level', 0)}",
        gear_line,
        f"Injuries: {inj_list}{' [BLEEDING]' if getattr(h, 'bleeding', False) else ''} | Disp: {getattr(h, 'disposition', 0):+.0f}",
        f"Last Combat: {combat_log}",
        "Keys: WASD Move | Q:Swing E:Arrow X:CraftArrow",
        f"Pots:{getattr(h, 'water_pots', 0)} ({getattr(h, 'water_in_pots', 0):.0f}%) Jugs:{getattr(h, 'water_jugs', 0)} Baskets:{getattr(h, 'baskets', 0)} | Twigs:{getattr(h, 'twigs', 0)} Flint:{getattr(h, 'flint', 0)}",
        f"Inv: Fish:{getattr(h, 'fish_inventory', 0)} Fillets:{getattr(h, 'fillets', 0)} Beer:{getattr(h, 'beer', 0)} Alc:{getattr(h, 'alcohol', 0)} Arrows:{h.arrows_left}",
        f"Short Goal: {getattr(h, 'short_term_goal', 'none')}",
        f"Long Goal:  {getattr(h, 'long_term_goal', 'none')}",
        f"Traits: {', '.join(h.traits)} | Mount:{'YES' if h.mounted_horse else 'NO'}",
        f"Inj:{h.injury:3.0f}%  E:{h.energy:3.0f}  H:{h.hunger:3.0f}  T:{h.thirst:3.0f}  S:{h.safety:3.0f}",
        f"Comfort:{getattr(h, 'comfort', 0):3.0f}  Warm:{getattr(h, 'warmth', 0):3.0f}  Fulfill:{getattr(h, 'fulfillment', 0):3.0f}",
        f"STR {s.strength:2d} DEX {s.dexterity:2d} CON {s.constitution:2d} INT {s.intelligence:2d}",
        f"Bow:{h.has_bow} ({h.arrows_left} arrows)  Wpn:T{h.weapon_tier}  Pick:{h.has_pickaxe}",
        f"Wheat:{getattr(h, 'carried_wheat', 0):.0f}  Flour:{getattr(h, 'carried_flour', 0):.0f}  Dough:{getattr(h, 'carried_dough', 0):.0f}",
        f"Fiber:{getattr(h, 'fiber_inventory', 0):.0f}  Wool:{getattr(h, 'wool_inventory', 0):.0f}  Wood:{h.carried_wood:.0f}  Ore:{h.carried_ore:.0f}",
        f"Relations: {h.relationship_summary(sim.humans)}",
        f"Kills:{h.memory.kills}  Butchered:{h.memory.butchered}  Allies:{len(h.memory.allies)}",
    ]
    y = 10
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(
          line, True, (240, 245, 250)
      )
      panel.blit(surf, (12, y))
      y += 23 if i == 0 else 21
    self.screen.blit(panel, (self.view_w - 424, 40))

  def _draw_building_inspector(self, b) -> None:
    panel = pygame.Surface((335, 232), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 228))
    pygame.draw.rect(
        panel, (120, 220, 190), panel.get_rect(), width=1, border_radius=6
    )
    lines = [
        b.kind.replace("_", " ").upper(),
        f"Status: {'COMPLETED' if b.completed else f'{b.progress:.1f}%'}",
        f"Task: {b.active_task}  |  Occupants: {b.occupants}",
        f"Wheat: {b.wheat_stored:.0f}  Flour: {b.flour_stored:.0f}",
        f"Dough: {getattr(b, 'dough_stored', 0):.0f}  Bread: {getattr(b, 'bread_stored', 0):.0f}",
        f"Wood: {b.wood_stored:.0f}  Ore: {b.ore_stored:.0f}",
        f"Hides: {b.hides_stored:.1f}  Leather: {b.leather_stored:.1f}",
    ]
    y = 12
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(
          line, True, (240, 245, 250)
      )
      panel.blit(surf, (12, y))
      y += 26 if i == 0 else 24
    self.screen.blit(panel, (self.view_w - 349, 40))

  def _draw_animal_inspector(self, a, kind: str) -> None:
    species = getattr(a, "species", kind).upper()
    is_alpha = getattr(a, "is_alpha", False)
    title = f"ALPHA {species}" if is_alpha else f"{kind.upper()}: {species}"
    panel = pygame.Surface((375, 290), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 232))
    border = (255, 215, 70) if is_alpha else (235, 130, 110)
    pygame.draw.rect(panel, border, panel.get_rect(), width=1, border_radius=6)
    role_line = (
        "Role: ALPHA WOLF (pack leader)"
        if (species == "WOLF" and is_alpha)
        else ("Role: Wolf pack member" if species == "WOLF" else f"Category: {kind}")
    )
    gait_label = getattr(a, "gait", "walk").replace("_", " ").upper()
    stride_len = getattr(a, "stride_length", 0.0)
    inj_list = ", ".join(getattr(a, "injuries", [])[-3:]) or "none"
    combat_log = getattr(a, "last_combat_log", "none")
    lines = [
        f"{title}  Lv.{a.level}",
        role_line,
        f"Doing: {a.activity}",
        f"Gait: {gait_label}  |  Stride: {stride_len:.2f}  |  Follow: ON",
        f"State: {a.state}  |  Pos: ({a.x:.0f}, {a.y:.0f})",
        f"E:{a.energy:3.0f}  H:{a.hunger:3.0f}  T:{a.thirst:3.0f}  S:{a.safety:3.0f}",
        f"Injuries: {inj_list}",
        f"Last Combat: {combat_log}",
        "Control: WASD/Arrows Move | Shift:Sprint Alt:Slow",
    ]
    if hasattr(a, "hp"):
      lines.append(f"HP: {a.hp:.0f} / {getattr(a, 'max_hp', a.hp):.0f}")
    y = 12
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(
          line, True, (255, 232, 145) if (i == 0 and is_alpha) else (240, 245, 250)
      )
      panel.blit(surf, (12, y))
      y += 26 if i == 0 else 24
    self.screen.blit(panel, (self.view_w - 369, 40))

  def _draw_object_inspector(self, obj, kind: str) -> None:
    panel = pygame.Surface((340, 165), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 230))
    pygame.draw.rect(
        panel, (245, 200, 110), panel.get_rect(), width=1, border_radius=6
    )
    lines = [f"OBJECT: {kind.replace('_', ' ').upper()}"]
    lines.append(f"Pos: ({obj.x:.0f}, {obj.y:.0f})")
    if kind == "corpse":
      lines.append(f"Species: {obj.kind}")
      lines.append(f"Cause: {getattr(obj, 'cause', 'unknown')}")
      lines.append(f"Meat: {obj.meat:.1f}  |  Hides: {obj.hides:.1f}")
      lines.append(f"Decay: {obj.decay:.1f}%")
    elif kind == "small_rock":
      lines.append(f"Ore chunk: {obj.ore:.1f}  |  Hauled: {obj.hauled}")
    elif kind == "big_rock":
      lines.append(f"Remaining ore: {obj.ore:.1f}")
    elif kind == "tree":
      lines.append(f"Remaining wood: {obj.wood:.1f}")
    elif kind == "ground_item":
      lines.append(f"Item: {obj.kind}  |  Qty: {obj.value:.1f}")
    elif kind == "ground_arrow":
      lines.append(f"Stuck arrow  |  TTL: {obj.ttl}")
    elif kind == "fiber_patch":
      lines.append(f"Plant fiber: {obj.fiber:.1f}")
    elif kind == "fruit":
      lines.append(f"Nutrition: {obj.nutrition:.1f}")
    elif kind == "food":
      lines.append(f"Forage amount: {obj.amount:.1f}")
    elif kind == "wheat_crop":
      lines.append(f"Growth: {obj.growth * 100:.0f}%  |  Harvestable: {obj.harvestable}")
    elif kind == "resource":
      lines.append(f"Type: {obj.kind}  |  Remaining: {obj.amount:.1f}")
    elif kind == "water":
      lines.append(f"Pond radius: {obj.radius:.0f}")
    elif kind == "fish":
      lines.append(f"Pond #{obj.pond_index + 1}  |  Nutrition: {obj.nutrition:.1f}")

    y = 12
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(
          line, True, (240, 245, 250)
      )
      panel.blit(surf, (12, y))
      y += 26 if i == 0 else 22
    self.screen.blit(panel, (self.view_w - 354, 40))

  def draw(self, sim) -> None:
    is_night = sim.is_night
    self.screen.fill(BG_NIGHT_TINT if is_night else (38, 66, 42))
    self._draw_terrain_and_roads(sim, is_night)
    self._draw_campfire_wards(sim)

    for w in sim.waters:
      sx, sy = self.world_to_screen(w.x, w.y)
      pygame.draw.circle(
          self.screen, WATER_COLOR, (sx, sy), self._scaled_r(w.radius)
      )
    for fish in sim.fish:
      fx, fy = self.world_to_screen(fish.x, fish.y)
      pygame.draw.circle(
          self.screen, FISH_COLOR, (fx, fy), max(2, int(2.5 * self.zoom))
      )
    for fl in sim.fishing_lines:
      x1, y1 = self.world_to_screen(fl.start_x, fl.start_y)
      x2, y2 = self.world_to_screen(fl.bob_x, fl.bob_y)
      pygame.draw.line(self.screen, (235, 245, 255), (x1, y1), (x2, y2), 1)
      pygame.draw.circle(self.screen, (255, 95, 95), (x2, y2), 3)

    for fp in getattr(sim, "fiber_patches", []):
      sx, sy = self.world_to_screen(fp.x, fp.y)
      pygame.draw.circle(
          self.screen, FIBER_COLOR, (sx, sy), self._scaled_r(fp.radius)
      )
    for t in getattr(sim, "trees", []):
      self._draw_tree(t, is_night)
    for r in getattr(sim, "big_rocks", []):
      sx, sy = self.world_to_screen(r.x, r.y)
      pygame.draw.circle(
          self.screen, BIG_ROCK_COLOR, (sx, sy), self._scaled_r(r.radius)
      )
    for sr_obj in getattr(sim, "small_rocks", []):
      sx, sy = self.world_to_screen(sr_obj.x, sr_obj.y)
      pygame.draw.circle(
          self.screen, (172, 178, 190), (sx, sy), self._scaled_r(sr_obj.radius)
      )
    for fr in getattr(sim, "fruits", []):
      sx, sy = self.world_to_screen(fr.x, fr.y)
      pygame.draw.circle(
          self.screen, FRUIT_COLOR, (sx, sy), self._scaled_r(fr.radius)
      )
    for crop in sim.wheat_crops:
      sx, sy = self.world_to_screen(crop.x, crop.y)
      col = WHEAT_COLOR if crop.harvestable else (130, 145, 70)
      pygame.draw.circle(
          self.screen, col, (sx, sy), self._scaled_r(crop.radius)
      )
    for f in sim.foods:
      sx, sy = self.world_to_screen(f.x, f.y)
      pygame.draw.circle(
          self.screen, FOOD_COLOR, (sx, sy), self._scaled_r(f.radius)
      )
    for r in sim.resources:
      sx, sy = self.world_to_screen(r.x, r.y)
      pygame.draw.circle(
          self.screen,
          WOOD_COLOR if r.kind == "wood" else ORE_COLOR,
          (sx, sy),
          self._scaled_r(r.radius),
      )

    for c in sim.corpses:
      sx, sy = self.world_to_screen(c.x, c.y)
      fade = max(0.3, c.decay / 100.0)
      col = (
          int(CORPSE_COLOR[0] * fade),
          int(CORPSE_COLOR[1] * fade),
          int(CORPSE_COLOR[2] * fade),
      )
      pygame.draw.circle(self.screen, col, (sx, sy), self._scaled_r(c.radius))

    for ga in sim.ground_arrows:
      x1, y1 = self.world_to_screen(
          ga.x - math.cos(ga.angle) * 9, ga.y - math.sin(ga.angle) * 9
      )
      x2, y2 = self.world_to_screen(ga.x, ga.y)
      pygame.draw.line(self.screen, (225, 200, 120), (x1, y1), (x2, y2), 2)
    for gi in sim.ground_items:
      sx, sy = self.world_to_screen(gi.x, gi.y)
      pygame.draw.rect(self.screen, LOOT_COLOR, (sx - 3, sy - 3, 6, 6))

    if self.selected_object is not None:
      ox, oy = self.world_to_screen(self.selected_object.x, self.selected_object.y)
      orad = self._scaled_r(getattr(self.selected_object, "radius", 6))
      if self.selected_object_kind == "tree":
        ratio = max(0.0, min(1.0, self.selected_object.wood / 45.0))
        canopy_r = max(5, int(self.selected_object.radius * 1.55 * (0.55 + 0.45 * ratio) * self.zoom))
        oy -= max(2, int(canopy_r * 0.55))
        orad = canopy_r
      pygame.draw.circle(self.screen, (245, 200, 110), (ox, oy), orad + 5, 2)

    for b in sim.buildings:
      self._draw_building(b, is_night, self.selected_building is b)
    for site in sim.economy.build_queue:
      self._draw_building(site, is_night, self.selected_building is site)

    live_colors = {
        "cow": COW_COLOR,
        "pig": PIG_COLOR,
        "horse": HORSE_COLOR,
        "sheep": SHEEP_COLOR,
    }
    for l in sim.livestock:
      sx, sy = self.world_to_screen(l.x, l.y)
      pygame.draw.circle(
          self.screen,
          live_colors.get(l.species, COW_COLOR),
          (sx, sy),
          self._scaled_r(l.radius),
      )

    for a in sim.prey:
      sx, sy = self.world_to_screen(a.x, a.y)
      pygame.draw.circle(
          self.screen,
          RABBIT_COLOR if a.species == "rabbit" else DEER_COLOR,
          (sx, sy),
          self._scaled_r(a.radius),
      )

    pred_colors = {"wolf": WOLF_COLOR, "lion": LION_COLOR, "bear": BEAR_COLOR}
    for p in sim.predators:
      sx, sy = self.world_to_screen(p.x, p.y)
      is_alpha = getattr(p, "is_alpha", False)
      sr = self._scaled_r(p.radius) + (2 if is_alpha else 0)
      pygame.draw.circle(
          self.screen, pred_colors.get(p.species, WOLF_COLOR), (sx, sy), sr
      )
      if is_alpha:
        pygame.draw.circle(self.screen, (255, 215, 70), (sx, sy), sr + 2, 2)
        lvl = self.small_font.render(f"ALPHA L{p.level}", True, (255, 225, 95))
      else:
        lvl = self.small_font.render(f"L{p.level}", True, (255, 215, 215))
      self.screen.blit(lvl, (sx + sr + 3, sy - sr))

    if self.selected_animal is not None and getattr(self.selected_animal, "alive", True):
      ax, ay = self.world_to_screen(self.selected_animal.x, self.selected_animal.y)
      ar = self._scaled_r(self.selected_animal.radius)
      pygame.draw.circle(self.screen, (80, 235, 255), (ax, ay), ar + 6, 2)

    selected_human = self.get_selected_human(sim)
    if selected_human is not None:
      self._draw_relationship_lines(selected_human, sim)

    for h in sim.humans:
      if getattr(h, "inside_house", False):
        continue
      sx, sy = self.world_to_screen(h.x, h.y)
      sr = self._scaled_r(h.radius)
      color = (
          (125, 210, 145)
          if getattr(h, "faction", "village") == "forest_tribe"
          else (HUMAN_TOOL_COLOR if h.has_tool else HUMAN_COLOR)
      )
      pygame.draw.circle(self.screen, color, (sx, sy), sr)
      if getattr(h, "water_pots", 0) > 0:
        px, py = sx - sr - 3, sy + 2
        pygame.draw.circle(self.screen, (196, 114, 72), (px, py), max(2, sr // 2))
        if getattr(h, "water_in_pots", 0.0) > 10:
          pygame.draw.circle(self.screen, (72, 165, 240), (px, py - 1), max(1, sr // 4))
      if h.injury > 5:
        pygame.draw.circle(self.screen, (235, 70, 70), (sx, sy), sr + 2, 1)
      if getattr(h, "sleeping", False):
        z_txt = self.small_font.render("z", True, (180, 220, 255))
        self.screen.blit(z_txt, (sx - sr - 6, sy - sr - 8))
      lvl = self.small_font.render(f"L{h.level}", True, (255, 248, 215))
      self.screen.blit(lvl, (sx + sr + 2, sy - sr))
      if selected_human is h:
        pygame.draw.circle(self.screen, (80, 235, 255), (sx, sy), sr + 5, 2)

    for arrow in sim.arrows:
      x1, y1 = self.world_to_screen(
          arrow.x - arrow.vx * 12, arrow.y - arrow.vy * 12
      )
      x2, y2 = self.world_to_screen(arrow.x, arrow.y)
      pygame.draw.line(self.screen, (245, 225, 160), (x1, y1), (x2, y2), 2)

    self._draw_anims(sim)

    mode_tag = "TREE-BRUSH[T]" if self.tree_brush_mode else "INSPECT"
    mute_tag = "MUTED" if sim.sfx.muted else "SFX"
    speed_tag = f"{getattr(sim, 'time_speed', 1)}x"
    day_num = getattr(sim, "day", 1)
    hud = (
        f"DAY {day_num} ({'NIGHT' if is_night else 'DAY'}) | {speed_tag} [Tab/+/-] | {mode_tag} | {mute_tag} | "
        f"H:{len(sim.humans)} Prey:{len(sim.prey)} Live:{len(sim.livestock)} Pred:{len(sim.predators)} | "
        f"[Esc:Quit [/]:Cycle 1-6:Test T:Tree R:Reset]"
    )
    self.screen.blit(self.font.render(hud, True, (240, 240, 240)), (12, 10))

    if self.show_tech_tree:
      tree = getattr(sim, "tech_tree", ())
      unlocked = getattr(sim, "tech_unlocked", set())
      panel = pygame.Surface((380, 32 + len(tree) * 26), pygame.SRCALPHA)
      panel.fill((15, 20, 28, 232))
      pygame.draw.rect(panel, (185, 210, 120), panel.get_rect(), width=1, border_radius=6)
      hdr = self.font.render(f"TECH TREE [Y]  (Day {getattr(sim, 'day', 1)})", True, (240, 240, 180))
      panel.blit(hdr, (12, 8))
      yy = 34
      for name, req_day, desc in tree:
        done = name in unlocked
        mark = "[DONE]" if done else f"[D{req_day}]"
        col = (120, 235, 145) if done else (185, 195, 205)
        txt = self.small_font.render(f"{mark} {name.replace('_', ' ').title()}: {desc}", True, col)
        panel.blit(txt, (12, yy))
        yy += 24
      self.screen.blit(panel, (12, 40))

    if self.show_inspector:
      if selected_human is not None:
        self._draw_human_inspector(selected_human, sim)
      elif self.selected_building is not None:
        self._draw_building_inspector(self.selected_building)
      elif self.selected_animal is not None and self.selected_animal_kind:
        self._draw_animal_inspector(self.selected_animal, self.selected_animal_kind)
      elif self.selected_object is not None and self.selected_object_kind:
        self._draw_object_inspector(self.selected_object, self.selected_object_kind)

    pygame.display.flip()