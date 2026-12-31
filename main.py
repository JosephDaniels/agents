from pathlib import Path
import sys
import pygame

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
  sys.path.insert(0, str(SRC))

from ecosystem_sim.config import FPS, SimParams
from ecosystem_sim.engine import SimulationEngine
from ecosystem_sim.renderer import PygameRenderer


def dump_roster(sim: SimulationEngine) -> None:
  print(f"=== ROSTER tick={sim.tick} ===")
  for h in sim.humans:
    print(
        f"  #{h.id:2d} {h.name:<14} Lv.{h.level} {h.job:<9} "
        f"Wpn:T{h.weapon_tier} Arrows:{h.arrows_left:2d} Kills:{h.memory.kills}"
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
        elif event.key == pygame.K_b:
          print("Queued church:" if sim.queue_church() else "Not enough wood/ore for church")
        elif event.key == pygame.K_t:
          print("Queued tavern:" if sim.queue_tavern() else "Not enough wood/ore for tavern")
      elif event.type == pygame.MOUSEBUTTONDOWN:
        mx, my = pygame.mouse.get_pos()
        shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if event.button == 1:
          if shift or not renderer.select_human_at(sim, mx, my):
            sim.spawn_food_cluster(mx, my)
        elif event.button == 3:
          sim.spawn_predator(mx, my, species="bear" if shift else "wolf")

    sim.step()
    renderer.draw(sim)
    clock.tick(FPS)

  pygame.quit()


if __name__ == "__main__":
  main()