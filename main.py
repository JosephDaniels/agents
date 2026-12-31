import argparse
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
from ecosystem_sim.scenarios import SCENARIOS, run_scenario

PRED_CYCLE = ("wolf", "lion", "bear")
SCENARIO_KEYS = {
    pygame.K_1: "combat",
    pygame.K_2: "fishing",
    pygame.K_3: "mining",
    pygame.K_4: "social",
    pygame.K_5: "sleep",
    pygame.K_6: "tribe",
}


def cycle_human(sim: SimulationEngine, renderer: PygameRenderer, delta: int) -> None:
  alive = [h for h in sim.humans if h.alive]
  if not alive:
    return
  ids = [h.id for h in alive]
  if renderer.selected_human_id not in ids:
    idx = 0 if delta >= 0 else len(ids) - 1
  else:
    idx = (ids.index(renderer.selected_human_id) + delta) % len(ids)
  target = alive[idx]
  renderer.clear_selection()
  renderer.selected_human_id = target.id
  renderer.show_inspector = True
  renderer.cam_x = target.x
  renderer.cam_y = target.y


def dump_roster(sim: SimulationEngine) -> None:
  print(f"=== ROSTER tick={sim.tick} ===")
  for h in sim.humans:
    print(
        f"  #{h.id:2d} {h.name:<14} Lv.{h.level} {h.job:<9} [{h.faction}] "
        f"Inj:{h.injury:3.0f}% E:{h.energy:3.0f} | {h.activity}"
    )


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(description="Emergent Ecosystem & Village Sim")
  parser.add_argument(
      "--scenario",
      choices=sorted(SCENARIOS.keys()),
      default=None,
      help="Start directly in a feature test scenario",
  )
  return parser.parse_args()


def main() -> None:
  args = parse_args()
  pygame.init()
  sim = SimulationEngine(SimParams())
  if args.scenario:
    print(run_scenario(sim, args.scenario))
  renderer = PygameRenderer()
  clock = pygame.time.Clock()
  pred_idx = 0

  running = True
  try:
    while running:
      for event in pygame.event.get():
        if event.type == pygame.QUIT:
          running = False
        elif event.type == pygame.VIDEORESIZE:
          renderer.resize(event.w, event.h)
        elif event.type == pygame.KEYDOWN:
          shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
          if event.key == pygame.K_ESCAPE:
            running = False
          elif event.key == pygame.K_SPACE:
            sim.paused = not sim.paused
          elif event.key in SCENARIO_KEYS:
            print(run_scenario(sim, SCENARIO_KEYS[event.key]))
            renderer.clear_selection()
          elif event.key == pygame.K_g:
            mx, my = pygame.mouse.get_pos()
            wx, wy = renderer.screen_to_world(mx, my)
            faction = "forest_tribe" if shift else "village"
            h = sim.spawn_human(wx, wy, faction=faction)
            renderer.clear_selection()
            renderer.selected_human_id = h.id
            print(f"Spawned {faction} human #{h.id} ({h.name})")
          elif event.key == pygame.K_LEFTBRACKET:
            cycle_human(sim, renderer, -1)
          elif event.key == pygame.K_RIGHTBRACKET:
            cycle_human(sim, renderer, 1)
          elif event.key == pygame.K_t:
            renderer.tree_brush_mode = not renderer.tree_brush_mode
          elif event.key == pygame.K_f:
            sim.sfx.muted = not sim.sfx.muted
          elif event.key == pygame.K_c:
            sim.dump_console_report("MANUAL")
          elif event.key == pygame.K_s:
            dump_roster(sim)
          elif event.key == pygame.K_i:
            renderer.show_inspector = not renderer.show_inspector
          elif event.key == pygame.K_r:
            renderer.reset_camera()
          elif event.key == pygame.K_h:
            print(
                "Queued house"
                if sim.queue_building("house")
                else "House queue full/low mats"
            )
          elif event.key == pygame.K_b:
            print(
                "Queued church"
                if sim.queue_building("church")
                else "Not enough mats"
            )
          elif event.key == pygame.K_n:
            print(
                "Queued silo"
                if sim.queue_building("silo")
                else "Not enough mats"
            )
          elif event.key == pygame.K_u:
            print(
                "Queued warehouse"
                if sim.queue_building("warehouse")
                else "Not enough mats"
            )
          elif event.key == pygame.K_m:
            print(
                "Queued mill"
                if sim.queue_building("mill")
                else "Not enough mats"
            )
        elif event.type == pygame.MOUSEWHEEL:
          mx, my = pygame.mouse.get_pos()
          old_zoom = renderer.zoom
          factor = 1.15 if event.y > 0 else 1.0 / 1.15
          renderer.zoom = max(0.35, min(2.8, renderer.zoom * factor))
          vw, vh = renderer.view_w, renderer.view_h
          wx = renderer.cam_x + (mx - vw * 0.5) / old_zoom
          wy = renderer.cam_y + (my - vh * 0.5) / old_zoom
          renderer.cam_x = max(
              0.0, min(float(WIDTH), wx - (mx - vw * 0.5) / renderer.zoom)
          )
          renderer.cam_y = max(
              0.0, min(float(HEIGHT), wy - (my - vh * 0.5) / renderer.zoom)
          )
        elif event.type == pygame.MOUSEBUTTONDOWN:
          mx, my = pygame.mouse.get_pos()
          shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
          if event.button == 2:
            renderer.begin_pan(mx, my)
          elif event.button == 1:
            wx, wy = renderer.screen_to_world(mx, my)
            if renderer.tree_brush_mode or shift:
              sim.spawn_tree_cluster(wx, wy)
            elif renderer.select_human_at(sim, mx, my):
              pass
            elif renderer.select_building_at(sim, mx, my):
              pass
            elif renderer.select_object_at(sim, mx, my):
              pass
            else:
              renderer.clear_selection()
          elif event.button == 3:
            wx, wy = renderer.screen_to_world(mx, my)
            species = PRED_CYCLE[pred_idx % len(PRED_CYCLE)]
            pred_idx += 1
            sim.spawn_predator(wx, wy, species=species)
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
  finally:
    pygame.quit()


if __name__ == "__main__":
  main()