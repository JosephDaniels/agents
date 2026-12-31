from .base import Agent, dist


class Prey(Agent):

  def __init__(self, x: float, y: float, species: str = "deer"):
    self.species = species
    if species == "rabbit":
      speed, sense, radius, food_val = 2.1, 115.0, 4, 24.0
    else:
      speed, sense, radius, food_val = 1.65, 105.0, 6, 48.0
    super().__init__(x, y, speed=speed, sense_radius=sense)
    self.radius = radius
    self.food_value = food_val

  def update(self, flock, predators, foods, waters) -> None:
    self.decay_needs(energy_rate=0.016, hunger_rate=0.022, thirst_rate=0.026)
    if not self.alive:
      return

    nearby_preds = [p for p in predators if p.alive and dist(self, p) < self.sense_radius]
    if nearby_preds:
      self.state = "flee"
      self.safety = max(0.0, self.safety - 2.0)
      for p in nearby_preds:
        self.steer_away(p.x, p.y, 2.0)
      self.move(1.2)
      return
    self.safety = min(100.0, self.safety + 0.35)

    if self.thirst < 40 and waters:
      self.state = "drink"
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.3)
      else:
        self.thirst = min(100.0, self.thirst + 1.3)
      self.move(0.95)
      return

    if self.hunger < 55 and foods:
      f = min(foods, key=lambda item: dist(self, item))
      if dist(self, f) < self.sense_radius:
        self.state = "forage"
        self.steer_toward(f.x, f.y, 1.2)
        if dist(self, f) < 10:
          self.hunger = min(100.0, self.hunger + f.amount)
          foods.remove(f)
        self.move(0.95)
        return

    neighbors = [
        a for a in flock if a is not self and a.alive and dist(self, a) < 75
    ]
    if neighbors:
      self.state = "herd"
      cx = sum(n.x for n in neighbors) / len(neighbors)
      cy = sum(n.y for n in neighbors) / len(neighbors)
      ax = sum(n.vx for n in neighbors) / len(neighbors)
      ay = sum(n.vy for n in neighbors) / len(neighbors)
      self.steer_toward(cx, cy, 0.35)
      self.vx += ax * 0.3
      self.vy += ay * 0.3
      for n in neighbors:
        if dist(self, n) < 20:
          self.steer_away(n.x, n.y, 0.8)
    else:
      self.state = "wander"
      self.wander()
    self.move(0.8)