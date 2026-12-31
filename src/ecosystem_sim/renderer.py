import pygame
from .config import (
    BEAR_COLOR,
    BG_DAY,
    BG_NIGHT,
    CORPSE_COLOR,
    COW_COLOR,
    DEER_COLOR,
    FISH_COLOR,
    FOOD_COLOR,
    HEIGHT,
    HORSE_COLOR,
    HUMAN_COLOR,
    HUMAN_TOOL_COLOR,
    LION_COLOR,
    ORE_COLOR,
    PIG_COLOR,
    RABBIT_COLOR,
    WATER_COLOR,
    WHEAT_COLOR,
    WIDTH,
    WOLF_COLOR,
    WOOD_COLOR,
)


class PygameRenderer:

  def __init__(self):
    self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Emergent Ecosystem & Village Sim")
    self.font = pygame.font.SysFont("consolas", 14)
    self.small_font = pygame.font.SysFont("consolas", 12)

    self.zoom = 1.0
    self.cam_x = WIDTH * 0.5
    self.cam_y = HEIGHT * 0.5
    self.panning = False
    self._pan_last_pos: tuple[int, int] | None = None

    self.selected_human_id: int | None = None
    self.selected_building = None
    self.show_inspector: bool = True

  def reset_camera(self) -> None:
    self.zoom = 1.0
    self.cam_x = WIDTH * 0.5
    self.cam_y = HEIGHT * 0.5
    self.panning = False
    self._pan_last_pos = None

  def begin_pan(self, sx: int, sy: int) -> None:
    self.panning = True
    self._pan_last_pos = (sx, sy)

  def update_pan(self, sx: int, sy: int) -> None:
    if not self.panning or self._pan_last_pos is None:
      return
    lx, ly = self._pan_last_pos
    self.cam_x -= (sx - lx) / self.zoom
    self.cam_y -= (sy - ly) / self.zoom
    self._pan_last_pos = (sx, sy)

  def end_pan(self) -> None:
    self.panning = False
    self._pan_last_pos = None

  def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
    return (
        self.cam_x + (sx - WIDTH * 0.5) / self.zoom,
        self.cam_y + (sy - HEIGHT * 0.5) / self.zoom,
    )

  def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
    return (
        int((wx - self.cam_x) * self.zoom + WIDTH * 0.5),
        int((wy - self.cam_y) * self.zoom + HEIGHT * 0.5),
    )

  def _scaled_r(self, radius: float) -> int:
    return max(2, int(radius * self.zoom))

  def select_human_at(self, sim, sx: float, sy: float) -> bool:
    wx, wy = self.screen_to_world(sx, sy)
    hits = [h for h in sim.humans if h.alive and (h.x - wx) ** 2 + (h.y - wy) ** 2 <= (h.radius + 9) ** 2]
    if not hits:
      return False
    self.selected_human_id = min(hits, key=lambda h: (h.x - wx) ** 2 + (h.y - wy) ** 2).id
    self.selected_building = None
    self.show_inspector = True
    return True

  def select_building_at(self, sim, sx: float, sy: float) -> bool:
    wx, wy = self.screen_to_world(sx, sy)
    all_b = list(sim.buildings) + list(sim.economy.build_queue)
    hits = [b for b in all_b if (b.x - wx) ** 2 + (b.y - wy) ** 2 <= (b.radius + 10) ** 2]
    if not hits:
      return False
    self.selected_building = min(hits, key=lambda b: (b.x - wx) ** 2 + (b.y - wy) ** 2)
    self.selected_human_id = None
    self.show_inspector = True
    return True

  def get_selected_human(self, sim):
    if self.selected_human_id is None:
      return None
    return next((h for h in sim.humans if h.id == self.selected_human_id), None)

  def _draw_building(self, b, is_night: bool, is_selected: bool) -> None:
    palette = {
        "town_hall": (150, 105, 65),
        "campfire": (235, 120, 35),
        "blacksmith": (95, 100, 115),
        "guard_tower": (125, 125, 140),
        "silo": (215, 185, 85),
        "warehouse": (110, 125, 150),
        "mill": (185, 155, 110),
        "pen": (115, 85, 50),
        "house": (130, 90, 55),
        "church": (210, 215, 235),
        "tavern": (175, 110, 50),
    }
    sx, sy = self.world_to_screen(b.x, b.y)
    sr = self._scaled_r(b.radius)
    color = palette.get(b.kind, (140, 140, 140))

    if b.kind == "pen":
      pygame.draw.circle(self.screen, color, (sx, sy), sr, 3)
    else:
      pygame.draw.circle(self.screen, color, (sx, sy), sr)

    # Stockpile fill bars for silos, warehouses, and mills
    fill_ratio = 0.0
    bar_color = (230, 200, 90)
    if b.kind == "silo":
      fill_ratio = min(1.0, b.wheat_stored / 150.0)
      bar_color = WHEAT_COLOR
    elif b.kind == "warehouse":
      fill_ratio = min(1.0, (b.wood_stored + b.ore_stored + b.hides_stored) / 250.0)
      bar_color = (145, 195, 235)
    elif b.kind == "mill":
      fill_ratio = min(1.0, b.flour_stored / 120.0)
      bar_color = (245, 240, 210)
    if fill_ratio > 0:
      bar_w = max(18, sr * 2)
      pygame.draw.rect(self.screen, (30, 30, 30), (sx - bar_w // 2, sy - sr - 9, bar_w, 5))
      pygame.draw.rect(self.screen, bar_color, (sx - bar_w // 2, sy - sr - 9, int(bar_w * fill_ratio), 5))

    if b.kind == "campfire":
      pygame.draw.circle(self.screen, (255, 220, 90), (sx, sy), max(3, sr // 2))
    elif is_night and b.kind in ("house", "town_hall", "tavern"):
      pygame.draw.circle(self.screen, (255, 225, 120), (sx, sy), max(2, sr // 3))

    if is_selected:
      pygame.draw.circle(self.screen, (80, 235, 255), (sx, sy), sr + 5, 2)

    label = b.kind.replace("_", " ").upper() if b.completed else f"{b.kind.upper()} {int(b.progress)}%"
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
        pygame.draw.circle(self.screen, color, (sx, sy), max(2, int(sr * (1.2 - fx.ttl / max(1, fx.max_ttl)))), 2)
      else:
        pygame.draw.arc(self.screen, color, pygame.Rect(sx - sr, sy - sr, sr * 2, sr * 2), fx.angle - 0.65, fx.angle + 0.65, 3)

  def _draw_human_inspector(self, h) -> None:
    panel = pygame.Surface((355, 290), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 228))
    pygame.draw.rect(panel, (120, 185, 235), panel.get_rect(), width=1, border_radius=6)
    s = h.stats
    lines = [
        f"{h.name} (#{h.id})  Lv.{h.level}  [{h.job.upper()}]",
        f"Doing: {h.activity}",
        f"Traits: {', '.join(h.traits)} | Style: {h.combat_style}",
        f"STR {s.strength:2d} DEX {s.dexterity:2d} CON {s.constitution:2d}",
        f"INT {s.intelligence:2d} WIS {s.wisdom:2d} CHA {s.charisma:2d}",
        f"Bow:{h.has_bow} ({h.arrows_left} arrows)  Wpn:T{h.weapon_tier}",
        f"Carried W:{h.carried_wheat:.0f} Wood:{h.carried_wood:.0f} Ore:{h.carried_ore:.0f}",
        f"E:{h.energy:4.0f} H:{h.hunger:4.0f} T:{h.thirst:4.0f} S:{h.safety:4.0f}",
        f"Kills:{h.memory.kills}  Butchered:{h.memory.butchered}  Allies:{len(h.memory.allies)}",
    ]
    y = 10
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(line, True, (240, 245, 250))
      panel.blit(surf, (12, y))
      y += 23 if i == 0 else 21
    self.screen.blit(panel, (WIDTH - 369, 40))

  def _draw_building_inspector(self, b, sim) -> None:
    panel = pygame.Surface((330, 200), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 228))
    pygame.draw.rect(panel, (120, 220, 190), panel.get_rect(), width=1, border_radius=6)
    lines = [
        b.kind.replace("_", " ").upper(),
        f"Status: {'COMPLETED' if b.completed else f'{b.progress:.1f}%'}",
        f"Task: {b.active_task}",
        f"Wheat: {b.wheat_stored:.0f}  Flour: {b.flour_stored:.0f}",
        f"Wood: {b.wood_stored:.0f}  Ore: {b.ore_stored:.0f}  Hides: {b.hides_stored:.0f}",
        f"Build Queue: {len(sim.economy.build_queue)}",
    ]
    y = 12
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(line, True, (240, 245, 250))
      panel.blit(surf, (12, y))
      y += 26 if i == 0 else 23
    self.screen.blit(panel, (WIDTH - 344, 40))

  def draw(self, sim) -> None:
    is_night = sim.is_night
    self.screen.fill(BG_NIGHT if is_night else BG_DAY)

    for w in sim.waters:
      sx, sy = self.world_to_screen(w.x, w.y)
      sr = self._scaled_r(w.radius)
      pygame.draw.circle(self.screen, WATER_COLOR, (sx, sy), sr)
    for fish in sim.fish:
      fx, fy = self.world_to_screen(fish.x, fish.y)
      pygame.draw.circle(self.screen, FISH_COLOR, (fx, fy), max(2, int(2.5 * self.zoom)))
    for crop in sim.wheat_crops:
      sx, sy = self.world_to_screen(crop.x, crop.y)
      col = WHEAT_COLOR if crop.harvestable else (130, 145, 70)
      pygame.draw.circle(self.screen, col, (sx, sy), self._scaled_r(crop.radius))
    for f in sim.foods:
      sx, sy = self.world_to_screen(f.x, f.y)
      pygame.draw.circle(self.screen, FOOD_COLOR, (sx, sy), self._scaled_r(f.radius))
    for r in sim.resources:
      sx, sy = self.world_to_screen(r.x, r.y)
      pygame.draw.circle(self.screen, WOOD_COLOR if r.kind == "wood" else ORE_COLOR, (sx, sy), self._scaled_r(r.radius))
    for c in sim.corpses:
      sx, sy = self.world_to_screen(c.x, c.y)
      pygame.draw.circle(self.screen, CORPSE_COLOR, (sx, sy), self._scaled_r(c.radius))

    for b in sim.buildings:
      self._draw_building(b, is_night, self.selected_building is b)
    for site in sim.economy.build_queue:
      self._draw_building(site, is_night, self.selected_building is site)

    live_colors = {"cow": COW_COLOR, "pig": PIG_COLOR, "horse": HORSE_COLOR}
    for l in sim.livestock:
      sx, sy = self.world_to_screen(l.x, l.y)
      pygame.draw.circle(self.screen, live_colors.get(l.species, COW_COLOR), (sx, sy), self._scaled_r(l.radius))

    for a in sim.prey:
      sx, sy = self.world_to_screen(a.x, a.y)
      pygame.draw.circle(self.screen, RABBIT_COLOR if a.species == "rabbit" else DEER_COLOR, (sx, sy), self._scaled_r(a.radius))

    pred_colors = {"wolf": WOLF_COLOR, "lion": LION_COLOR, "bear": BEAR_COLOR}
    for p in sim.predators:
      sx, sy = self.world_to_screen(p.x, p.y)
      sr = self._scaled_r(p.radius)
      pygame.draw.circle(self.screen, pred_colors.get(p.species, WOLF_COLOR), (sx, sy), sr)
      lvl = self.small_font.render(f"L{p.level}", True, (255, 215, 215))
      self.screen.blit(lvl, (sx + sr + 2, sy - sr))

    selected_human = self.get_selected_human(sim)
    for h in sim.humans:
      sx, sy = self.world_to_screen(h.x, h.y)
      sr = self._scaled_r(h.radius)
      pygame.draw.circle(self.screen, HUMAN_TOOL_COLOR if h.has_tool else HUMAN_COLOR, (sx, sy), sr)
      lvl = self.small_font.render(f"L{h.level}", True, (255, 248, 215))
      self.screen.blit(lvl, (sx + sr + 2, sy - sr))
      if selected_human is h:
        pygame.draw.circle(self.screen, (80, 235, 255), (sx, sy), sr + 5, 2)

    for arrow in sim.arrows:
      x1, y1 = self.world_to_screen(arrow.x - arrow.vx * 12, arrow.y - arrow.vy * 12)
      x2, y2 = self.world_to_screen(arrow.x, arrow.y)
      pygame.draw.line(self.screen, (245, 225, 160), (x1, y1), (x2, y2), 2)

    self._draw_anims(sim)

    hud = (
        f"{'NIGHT' if is_night else 'DAY'} | H:{len(sim.humans)} Prey:{len(sim.prey)} Live:{len(sim.livestock)} Pred:{len(sim.predators)} | "
        f"Wheat:{sim.economy.wheat:.0f} Flour:{sim.economy.flour:.0f} W:{sim.economy.wood:.0f} O:{sim.economy.ore:.0f} | "
        f"[B:Church T:Tavern N:Silo U:Warehouse M:Mill C:Report S:Roster R:Reset]"
    )
    self.screen.blit(self.font.render(hud, True, (240, 240, 240)), (12, 10))

    if self.show_inspector:
      if selected_human is not None:
        self._draw_human_inspector(selected_human)
      elif self.selected_building is not None:
        self._draw_building_inspector(self.selected_building, sim)

    pygame.display.flip()