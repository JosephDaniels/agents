import pygame
from .config import (
    BEAR_COLOR,
    BG_DAY,
    BG_NIGHT,
    DEER_COLOR,
    FOOD_COLOR,
    HEIGHT,
    HUMAN_COLOR,
    HUMAN_TOOL_COLOR,
    ORE_COLOR,
    RABBIT_COLOR,
    WATER_COLOR,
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
    self.selected_human_id: int | None = None
    self.show_inspector: bool = True

  def select_human_at(self, sim, mx: float, my: float) -> bool:
    hits = [
        h
        for h in sim.humans
        if h.alive and (h.x - mx) ** 2 + (h.y - my) ** 2 <= (h.radius + 8) ** 2
    ]
    if not hits:
      return False
    nearest = min(hits, key=lambda h: (h.x - mx) ** 2 + (h.y - my) ** 2)
    self.selected_human_id = nearest.id
    self.show_inspector = True
    return True

  def get_selected_human(self, sim):
    if self.selected_human_id is None:
      return None
    return next((h for h in sim.humans if h.id == self.selected_human_id), None)

  def _draw_building(self, b, is_night: bool) -> None:
    palette = {
        "town_hall": (150, 105, 65),
        "campfire": (235, 120, 35),
        "blacksmith": (95, 100, 115),
        "guard_tower": (125, 125, 140),
        "house": (130, 90, 55),
        "church": (210, 215, 235),
        "tavern": (175, 110, 50),
    }
    color = palette.get(b.kind, (140, 140, 140))
    pygame.draw.circle(self.screen, color, (int(b.x), int(b.y)), int(b.radius))
    if b.kind == "campfire":
      pygame.draw.circle(self.screen, (255, 220, 90), (int(b.x), int(b.y)), 6)
    elif is_night and b.kind in ("house", "town_hall", "tavern"):
      pygame.draw.circle(self.screen, (255, 225, 120), (int(b.x), int(b.y)), 5)

    label = b.kind.replace("_", " ").upper()
    if not b.completed:
      label = f"{label} {int(b.progress)}%"
    txt = self.small_font.render(label, True, (235, 235, 235))
    self.screen.blit(txt, (b.x - txt.get_width() // 2, b.y + b.radius + 2))

  def _draw_anims(self, sim) -> None:
    for fx in sim.anims:
      color = {
          "slash": (255, 240, 150),
          "bow": (220, 255, 200),
          "bite": (255, 90, 90),
          "claw": (255, 150, 70),
          "hit": (255, 255, 255),
      }.get(fx.kind, (255, 255, 255))
      if fx.kind == "hit":
        radius = int(fx.radius * (1.2 - fx.ttl / max(1, fx.max_ttl)))
        pygame.draw.circle(
            self.screen, color, (int(fx.x), int(fx.y)), max(2, radius), 2
        )
      else:
        rect = pygame.Rect(
            fx.x - fx.radius, fx.y - fx.radius, fx.radius * 2, fx.radius * 2
        )
        pygame.draw.arc(
            self.screen, color, rect, fx.angle - 0.6, fx.angle + 0.6, 3
        )

  def _draw_inspector(self, h) -> None:
    panel = pygame.Surface((315, 275), pygame.SRCALPHA)
    panel.fill((15, 20, 28, 225))
    pygame.draw.rect(
        panel, (120, 185, 235), panel.get_rect(), width=1, border_radius=6
    )
    s = h.stats
    lines = [
        f"{h.name} (#{h.id})  Lv.{h.level}",
        f"Job: {h.job.upper()}  |  State: {h.state}",
        f"Traits: {', '.join(h.traits)}",
        f"STR {s.strength:2d} DEX {s.dexterity:2d} CON {s.constitution:2d}",
        f"INT {s.intelligence:2d} WIS {s.wisdom:2d} CHA {s.charisma:2d}",
        f"E:{h.energy:4.0f} H:{h.hunger:4.0f} T:{h.thirst:4.0f} S:{h.safety:4.0f}",
        f"Weapon T{h.weapon_tier} | Bow:{h.has_bow} ({h.arrows_left} arrows)",
        f"Rep:{h.memory.reputation:4.0f} Kills:{h.memory.kills} Shared:{h.memory.meals_shared}",
    ]
    y = 10
    for i, line in enumerate(lines):
      surf = (self.font if i == 0 else self.small_font).render(
          line, True, (240, 245, 250)
      )
      panel.blit(surf, (12, y))
      y += 24 if i == 0 else 22
    self.screen.blit(panel, (WIDTH - 329, 40))

  def draw(self, sim) -> None:
    is_night = sim.is_night
    self.screen.fill(BG_NIGHT if is_night else BG_DAY)

    for w in sim.waters:
      pygame.draw.circle(
          self.screen, WATER_COLOR, (int(w.x), int(w.y)), int(w.radius)
      )
    for f in sim.foods:
      pygame.draw.circle(
          self.screen, FOOD_COLOR, (int(f.x), int(f.y)), f.radius
      )
    for r in sim.resources:
      col = WOOD_COLOR if r.kind == "wood" else ORE_COLOR
      pygame.draw.circle(self.screen, col, (int(r.x), int(r.y)), r.radius)

    for b in sim.buildings:
      self._draw_building(b, is_night)
    for site in sim.economy.build_queue:
      self._draw_building(site, is_night)

    for a in sim.prey:
      col = RABBIT_COLOR if a.species == "rabbit" else DEER_COLOR
      pygame.draw.circle(self.screen, col, (int(a.x), int(a.y)), a.radius)

    for p in sim.predators:
      col = BEAR_COLOR if p.species == "bear" else WOLF_COLOR
      pygame.draw.circle(self.screen, col, (int(p.x), int(p.y)), p.radius)
      lvl_txt = self.small_font.render(f"L{p.level}", True, (255, 210, 210))
      self.screen.blit(lvl_txt, (p.x - 8, p.y - p.radius - 13))

    selected = self.get_selected_human(sim)
    for h in sim.humans:
      col = HUMAN_TOOL_COLOR if h.has_tool else HUMAN_COLOR
      pygame.draw.circle(self.screen, col, (int(h.x), int(h.y)), h.radius)
      if selected is h:
        pygame.draw.circle(
            self.screen, (80, 235, 255), (int(h.x), int(h.y)), h.radius + 5, 2
        )

    for arrow in sim.arrows:
      pygame.draw.line(
          self.screen,
          (245, 225, 160),
          (arrow.x - arrow.vx * 11, arrow.y - arrow.vy * 11),
          (arrow.x, arrow.y),
          2,
      )

    self._draw_anims(sim)

    hud = (
        f"{'NIGHT' if is_night else 'DAY'} | H:{len(sim.humans)} Prey:{len(sim.prey)} Pred:{len(sim.predators)} | "
        f"Stock F:{sim.economy.food_stock:.0f} W:{sim.economy.wood:.0f} O:{sim.economy.ore:.0f} | "
        f"[B:Church T:Tavern C:Report S:Roster I:Inspect Space:Pause]"
    )
    self.screen.blit(self.font.render(hud, True, (240, 240, 240)), (12, 10))

    if self.show_inspector and selected is not None:
      self._draw_inspector(selected)

    pygame.display.flip()