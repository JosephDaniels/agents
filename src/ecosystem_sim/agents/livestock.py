import random
from .base import Agent, dist


class Livestock(Agent):

  def __init__(self, x: float, y: float, species: str, pen):
    self.species = species  # "cow", "pig", "horse"
    self.pen = pen
    presets = {
        "cow": (1.05, 85.0, 7, 65.0),
        "pig": (1.15, 80.0, 5, 45.0),
        "horse": (1.85, 115.0, 7, 40.0),
    }
    speed, sense, radius, meat_val = presets.get(species, presets["cow"])
    super().__init__(x, y, speed=speed, sense_radius=sense)
    self.radius = radius
    self.meat_value = meat_val

  def update(self, predators, waters) -> None:
    self.decay_needs(energy_rate=0.012, hunger_rate=0.016, thirst_rate=0.020)
    if not self.alive:
      return

    threats = [p for p in predators if p.alive and dist(self, p) < self.sense_radius]
    if threats:
      self.activity = "panicking from predators"
      for p in threats:
        self.steer_away(p.x, p.y, 2.0)
      self.move(1.2)
      return

    # Stay inside pen perimeter
    if self.pen is not None:
      d_pen = dist(self, self.pen)
      if d_pen > self.pen.radius - 6:
        self.activity = f"grazing in {self.species} pen"
        self.steer_toward(self.pen.x, self.pen.y, 1.8)
        self.move(0.95)
        return

    if self.thirst < 40 and waters:
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.2)
      else:
        self.thirst = min(100.0, self.thirst + 1.2)
      self.activity = "drinking water"
      self.move(0.8)
      return

    if random.random() < 0.05:
      self.wander(0.45)
    self.activity = f"resting ({self.species})"
    self.move(0.55)