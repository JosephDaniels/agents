import argparse
import math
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

DRAG_THRESHOLD = 5
PRED_CYCLE = ("wolf", "lion", "bear")
TIME_SPEEDS = (1, 2, 5, 10, 30)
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


def apply_player_control(sim: SimulationEngine, renderer: PygameRenderer) -> None:
  target = renderer.get_selected_character(sim)
  if target is None or not getattr(target, "alive", True):
    return
  keys = pygame.key.get_pressed()
  dx = 0.0
  dy = 0.0
  if keys[pygame.K_w] or keys[pygame.K_UP]:
    dy -= 1.0
  if keys[pygame.K_s] or keys[pygame.K_DOWN]:
    dy += 1.0
  if keys[pygame.K_a] or keys[pygame.K_LEFT]:
    dx -= 1.0
  if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
    dx += 1.0
  if dx == 0.0 and dy == 0.0:
    return

  mods = pygame.key.get_mods()
  if mods & pygame.KMOD_SHIFT:
    gait = "sprint"
  elif mods & pygame.KMOD_ALT:
    gait = "slow_walk"
  else:
    gait = "jog"

  target.vx = dx
  target.vy = dy
  target.player_controlled = True
  if hasattr(target, "sleeping"):
    target.sleeping = False
  target.move(terrain=sim.terrain, gait=gait)
  label = target.gait.replace("_", " ")
  target.activity = f"player controlled ({label})"


def main() -> None:
  args = parse_args()
  pygame.init()
  sim = SimulationEngine(SimParams())
  if args.scenario:
    print(run_scenario(sim, args.scenario))
  renderer = PygameRenderer()
  clock = pygame.time.Clock()
  pred_idx = 0
  left_press_pos: tuple[int, int] | None = None
  left_dragging = False
  pan_button: int | None = None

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
            if renderer.get_selected_character(sim) is None:
              dump_roster(sim)
          elif event.key == pygame.K_i:
            renderer.show_inspector = not renderer.show_inspector
          elif event.key == pygame.K_y:
            renderer.show_tech_tree = not renderer.show_tech_tree
          elif event.key == pygame.K_l:
            sim.ring_town_bell()
            print("Town bell rung! Villagers sheltering, guards rallying.")
          elif event.key == pygame.K_q:
            # Player melee swing for selected human
            h = renderer.get_selected_human(sim)
            if h is not None and h.alive:
              ang = math.atan2(h.vy, h.vx) if (h.vx or h.vy) else 0.0
              from ecosystem_sim.fx import AttackAnim
              sim.anims.append(AttackAnim(h.x, h.y, ang, "slash", ttl=12, max_ttl=12, radius=24))
              sim.sfx.play("hit")
              dmg = 12.0 + h.weapon_tier * 8.0
              for pred in sim.predators:
                if pred.alive and math.hypot(pred.x - h.x, pred.y - h.y) <= pred.radius + 30:
                  pred.hp -= dmg
                  if pred.hp <= 0:
                    pred.alive = False
                    h.memory.kills += 1
              h.activity = "swinging weapon"
          elif event.key == pygame.K_e:
            # Player shoot arrow toward cursor for selected human
            h = renderer.get_selected_human(sim)
            if h is not None and h.alive and h.arrows_left > 0:
              mx, my = pygame.mouse.get_pos()
              wx, wy = renderer.screen_to_world(mx, my)
              ang = math.atan2(wy - h.y, wx - h.x)
              from ecosystem_sim.world import Arrow
              sim.arrows.append(
                  Arrow(h.x, h.y, math.cos(ang), math.sin(ang), h.id, 22.0, wx, wy, max_range=280.0)
              )
              h.arrows_left -= 1
              sim.sfx.play("bow")
              h.activity = "shooting arrow"
          elif event.key == pygame.K_x:
            # Craft arrow: knife + twig -> shaft + flint + fiber -> arrow
            h = renderer.get_selected_human(sim)
            if h is not None and h.alive:
              res = h.craft_arrow()
              print(f"{h.name} craft_arrow -> {res} (arrows={h.arrows_left})")
          elif event.key in (pygame.K_TAB, pygame.K_EQUALS):
            idx = TIME_SPEEDS.index(sim.time_speed) if sim.time_speed in TIME_SPEEDS else 0
            sim.time_speed = TIME_SPEEDS[(idx + 1) % len(TIME_SPEEDS)]
            print(f"Time speed: {sim.time_speed}x")
          elif event.key == pygame.K_MINUS:
            idx = TIME_SPEEDS.index(sim.time_speed) if sim.time_speed in TIME_SPEEDS else 0
            sim.time_speed = TIME_SPEEDS[(idx - 1) % len(TIME_SPEEDS)]
            print(f"Time speed: {sim.time_speed}x")
          elif event.key == pygame.K_r:
            renderer.reset_camera()
            left_press_pos = None
            left_dragging = False
            pan_button = None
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
          elif event.key == pygame.K_k:
            print(
                "Queued bakery"
                if sim.queue_building("bakery")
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
          mx, my = event.pos
          shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
          if event.button == 2:
            left_press_pos = None
            left_dragging = False
            pan_button = 2
            renderer.begin_pan(mx, my)
          elif event.button == 1:
            if renderer.tree_brush_mode or shift:
              wx, wy = renderer.screen_to_world(mx, my)
              sim.spawn_tree_cluster(wx, wy)
            else:
              left_press_pos = (mx, my)
              left_dragging = False
          elif event.button == 3:
            wx, wy = renderer.screen_to_world(mx, my)
            species = PRED_CYCLE[pred_idx % len(PRED_CYCLE)]
            pred_idx += 1
            sim.spawn_predator(wx, wy, species=species)
        elif event.type == pygame.MOUSEMOTION:
          mx, my = event.pos
          if pan_button is not None and not event.buttons[pan_button - 1]:
            renderer.end_pan()
            pan_button = None
            left_press_pos = None
            left_dragging = False
          elif left_press_pos is not None and not left_dragging and pan_button is None:
            if not event.buttons[0]:
              left_press_pos = None
            elif math.hypot(mx - left_press_pos[0], my - left_press_pos[1]) >= DRAG_THRESHOLD:
              left_dragging = True
              pan_button = 1
              renderer.begin_pan(left_press_pos[0], left_press_pos[1])
              renderer.update_pan(mx, my)
          elif renderer.panning:
            renderer.update_pan(mx, my)
        elif event.type == pygame.MOUSEBUTTONUP:
          mx, my = event.pos
          if event.button == 1:
            if left_dragging or pan_button == 1:
              renderer.end_pan()
              pan_button = None
            elif left_press_pos is not None:
              if renderer.select_human_at(sim, mx, my):
                pass
              elif renderer.select_animal_at(sim, mx, my):
                pass
              elif renderer.select_building_at(sim, mx, my):
                pass
              elif renderer.select_object_at(sim, mx, my):
                pass
              else:
                renderer.clear_selection()
            left_press_pos = None
            left_dragging = False
          elif event.button == 2 and pan_button == 2:
            renderer.end_pan()
            pan_button = None

      apply_player_control(sim, renderer)
      for _ in range(max(1, getattr(sim, "time_speed", 1))):
        sim.step()
      renderer.follow_selected(sim)
      renderer.draw(sim)
      clock.tick(FPS)
  finally:
    pygame.quit()


if __name__ == "__main__":
  main()