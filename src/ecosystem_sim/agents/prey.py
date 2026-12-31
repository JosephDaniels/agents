from .base import Agent, dist


class Prey(Agent):

  def __init__(self, x: float, y: float, species: str = "deer"):
    self.species = species  # "rabbit" or "deer"
    if species == "rabbit":
      speed, sense, radius, food_val, hides, stride = 2.15, 115.0, 4, 24.0, 1.0, 0.85
    else:
      speed, sense, radius, food_val, hides, stride = 1.65, 105.0, 6, 48.0, 2.5, 1.30
    super().__init__(x, y, speed=speed, sense_radius=sense, stride_scale=stride)
    self.radius = radius
    self.food_value = food_val
    self.hides = hides

  def update(self, flock, predators, foods, waters) -> None:
    if self.player_controlled:
      self.player_controlled = False
      return
    self.decay_needs(energy_rate=0.015, hunger_rate=0.02, thirst_rate=0.024)
    if not self.alive:
      return

    nearby_preds = [p for p in predators if p.alive and dist(self, p) < self.sense_radius]
    if nearby_preds:
      self.activity = f"fleeing {nearby_preds[0].species}"
      self.safety = max(0.0, self.safety - 2.0)
      for p in nearby_preds:
        self.steer_away(p.x, p.y, 2.0)
      self.move(1.5, gait="sprint")
      return
    self.safety = min(100.0, self.safety + 0.35)

    if self.thirst < 62 and waters:
      self.activity = "gathering at water pool to drink"
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 10:
        self.steer_toward(w.x, w.y, 1.35)
      else:
        self.thirst = min(100.0, self.thirst + 1.3)
      self.move(0.95, gait="walk")
      return

    if self.hunger < 55 and foods:
      self.activity = "foraging"
      f = min(foods, key=lambda item: dist(self, item))
      if dist(self, f) < self.sense_radius:
        self.steer_toward(f.x, f.y, 1.2)
        if dist(self, f) < 10:
          self.hunger = min(100.0, self.hunger + f.amount)
          foods.remove(f)
      self.move(0.95, gait="walk")
      return

    neighbors = [a for a in flock if a is not self and a.alive and dist(self, a) < 75]
    if neighbors:
      self.activity = f"herding with {self.species}"
      cx = sum(n.x for n in neighbors) / len(neighbors)
      cy = sum(n.y for n in neighbors) / len(neighbors)
      self.steer_toward(cx, cy, 0.35)
      for n in neighbors:
        if dist(self, n) < 20:
          self.steer_away(n.x, n.y, 0.8)
    else:
      self.activity = "wandering"
      self.wander()
    self.move(0.6, gait="slow_walk")