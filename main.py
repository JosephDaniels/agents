from pathlib import Path
import sys
import pygame

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
  sys.path.insert(0, str(SRC))

from ecosystem_sim.config import FPS, HEIGHT, SimParams, WIDTH
from ecosystem_sim.engine import SimulationEngine
from ecosystem_sim.renderer import PygameRenderer


def dump_roster(sim: SimulationEngine) -> None:
  print(f"=== ROSTER tick={sim.tick} ===")
  for h in sim.humans:
    print(
        f"  #{h.id:2d} {h.name:<14} Lv.{h.level} {h.job:<9} "
        f"Style:{h.combat_style:<5} Wpn:T{h.weapon_tier} Arrows:{h.arrows_left:2d} "
        f"Kills:{h.memory.kills} Butchered:{h.memory.butchered}"
    )


def main() -> None:
  pygame.init()
  sim = SimulationEngine(SimParams())
  renderer = PygameRenderer()
  clock = pygame.time.Clock()

  running = True
  while running:
    for event in pygame.event.get():
      if event.type == pygame.QUIT:
        running = False
      elif event.type == pygame.KEYDOWN:
        if event.key == pygame.K_SPACE:
          sim.paused = not sim.paused
        elif event.key == pygame.K_c:
          sim.dump_console_report("MANUAL")
        elif event.key == pygame.K_s:
          dump_roster(sim)
        elif event.key == pygame.K_i:
          renderer.show_inspector = not renderer.show_inspector
        elif event.key == pygame.K_r:
          renderer.reset_camera()
        elif event.key == pygame.K_b:
          print(
              "Queued church"
              if sim.queue_church()
              else "Not enough wood/ore for church"
          )
        elif event.key == pygame.K_t:
          print(
              "Queued tavern"
              if sim.queue_tavern()
              else "Not enough wood/ore for tavern"
          )
      elif event.type == pygame.MOUSEWHEEL:
        mx, my = pygame.mouse.get_pos()
        old_zoom = renderer.zoom
        factor = 1.15 if event.y > 0 else 1.0 / 1.15
        renderer.zoom = max(0.55, min(2.8, renderer.zoom * factor))
        wx = renderer.cam_x + (mx - WIDTH * 0.5) / old_zoom
        wy = renderer.cam_y + (my - HEIGHT * 0.5) / old_zoom
        renderer.cam_x = wx - (mx - WIDTH * 0.5) / renderer.zoom
        renderer.cam_y = wy - (my - HEIGHT * 0.5) / renderer.zoom
      elif event.type == pygame.MOUSEBUTTONDOWN:
        mx, my = pygame.mouse.get_pos()
        shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if event.button == 2:  # Middle mouse: begin drag pan
          renderer.begin_pan(mx, my)
        elif event.button == 1:
          if shift:
            wx, wy = renderer.screen_to_world(mx, my)
            sim.spawn_food_cluster(wx, wy)
          elif not renderer.select_human_at(
              sim, mx, my
          ) and not renderer.select_building_at(sim, mx, my):
            wx, wy = renderer.screen_to_world(mx, my)
            sim.spawn_food_cluster(wx, wy)
        elif event.button == 3:
          wx, wy = renderer.screen_to_world(mx, my)
          sim.spawn_predator(wx, wy, species="bear" if shift else "wolf")
      elif event.type == pygame.MOUSEMOTION:
        if renderer.panning:
          mx, my = pygame.mouse.get_pos()
          renderer.update_pan(mx, my)
      elif event.type == pygame.MOUSEBUTTONUP:
        if event.button == 2:
          renderer.end_pan()

    sim.step()
    renderer.draw(sim)
    clock.tick(FPS)

  pygame.quit()


if __name__ == "__main__":
  main()