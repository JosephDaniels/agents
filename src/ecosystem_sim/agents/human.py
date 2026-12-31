from dataclasses import dataclass, field
import math
import random
from ..buildings import Building
from ..economy import VillageEconomy
from ..fx import AttackAnim
from ..world import Arrow, Corpse, Fish, WheatCrop
from .base import Agent, dist

FIRST_NAMES = (
    "Greg", "Rowan", "Maren", "Torin", "Lyra", "Bram", "Sable",
    "Cael", "Nadia", "Oren", "Tamsin", "Garrick", "Vera", "Mara",
)
LAST_NAMES = (
    "Ashford", "Brook", "Crest", "Dunne", "Flint", "Hale",
    "Kestrel", "Morrow", "Reed", "Thorn", "Vale", "Wren",
)
TRAIT_POOL = (
    "Brave", "Generous", "Sharp-Eyed", "Studious",
    "Gregarious", "Stoic", "Restless", "Thrifty",
)


@dataclass
class Stats:
  strength: int
  dexterity: int
  constitution: int
  intelligence: int
  wisdom: int
  charisma: int

  @classmethod
  def roll(cls) -> "Stats":
    roll_stat = lambda: random.randint(6, 18)
    return cls(
        strength=roll_stat(),
        dexterity=roll_stat(),
        constitution=roll_stat(),
        intelligence=roll_stat(),
        wisdom=roll_stat(),
        charisma=roll_stat(),
    )


@dataclass
class SocietyMemory:
  reputation: float = 50.0
  meals_shared: int = 0
  kills: int = 0
  butchered: int = 0
  allies: list[int] = field(default_factory=list)


class Human(Agent):
  _next_id = 1

  def __init__(self, x: float, y: float, home: Building):
    self.id = Human._next_id
    Human._next_id += 1

    self.stats = Stats.roll()
    speed = 1.45 + (self.stats.dexterity - 10) * 0.035
    sense = 135.0 + (self.stats.wisdom - 10) * 4.0
    super().__init__(x, y, speed=speed, sense_radius=sense)

    self.name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
    self.traits = random.sample(TRAIT_POOL, k=2)
    self.job = self._pick_job()

    self.combat_style = (
        "bow"
        if (self.job == "hunter" or self.stats.dexterity >= self.stats.strength + 2)
        else "sword"
    )
    self.shooting_skill = max(1.0, self.stats.dexterity * 0.7 + random.uniform(0, 4))
    self.melee_skill = max(1.0, self.stats.strength * 0.7 + random.uniform(0, 4))

    self.home = home
    self.food_inventory = 0
    self.carried_wheat = 0.0
    self.carried_wood = 0.0
    self.carried_ore = 0.0
    self.hide_inventory = 0.0
    self.weapon_tier = 1 if self.combat_style == "sword" else 0
    self.has_bow = self.combat_style == "bow"
    self.arrows_left = 8 if self.has_bow else 0
    self.attack_cooldown = 0
    self.social = 65.0 + (self.stats.charisma - 10) * 2.0
    self.memory = SocietyMemory()
    self.radius = 7

  @property
  def has_tool(self) -> bool:
    return self.weapon_tier > 0 or self.has_bow

  def _pick_job(self) -> str:
    scores = {
        "farmer": self.stats.wisdom * 0.8 + self.stats.constitution * 0.8 + self.stats.strength * 0.4,
        "hunter": self.stats.dexterity * 1.2 + self.stats.wisdom * 0.6,
        "guard": self.stats.strength * 1.2 + self.stats.constitution * 0.7,
        "cook": self.stats.intelligence * 0.9 + self.stats.charisma * 0.8,
        "fisherman": self.stats.wisdom * 1.1 + self.stats.dexterity * 0.7,
    }
    return max(scores, key=scores.get)

  def _nearest_building(self, buildings: list[Building], kind: str, completed_only: bool = True):
    matches = [b for b in buildings if b.kind == kind and (not completed_only or b.completed)]
    if not matches:
      return None
    return min(matches, key=lambda b: dist(self, b))

  def _fire_aimed_arrow(self, target, arrows: list[Arrow], anims: list[AttackAnim]) -> None:
    dx, dy = target.x - self.x, target.y - self.y
    if math.hypot(dx, dy) == 0:
      return
    base_angle = math.atan2(dy, dx)
    accuracy = min(0.96, (self.stats.dexterity * 0.035) + (self.shooting_skill * 0.025))
    if "Sharp-Eyed" in self.traits:
      accuracy = min(0.98, accuracy + 0.12)
    spread = (1.0 - accuracy) * 0.55
    shot_angle = base_angle + random.uniform(-spread, spread)

    dmg = (18.0 + self.shooting_skill * 1.3 + self.level * 3.0) * (0.75 + accuracy * 0.45)
    arrows.append(
        Arrow(self.x, self.y, math.cos(shot_angle), math.sin(shot_angle), self.id, dmg)
    )
    anims.append(AttackAnim(self.x, self.y, shot_angle, "bow", ttl=12, max_ttl=12, radius=15))
    self.arrows_left -= 1
    self.shooting_skill = min(30.0, self.shooting_skill + 0.15)
    self.attack_cooldown = max(75, 145 - self.stats.dexterity * 2 - int(self.shooting_skill))

  def update(
      self,
      humans: list["Human"],
      predators,
      livestock,
      foods,
      wheat_crops: list[WheatCrop],
      resources,
      waters,
      fish_list: list[Fish],
      corpses: list[Corpse],
      buildings: list[Building],
      economy: VillageEconomy,
      arrows: list[Arrow],
      anims: list[AttackAnim],
      is_night: bool,
  ) -> None:
    if self.attack_cooldown > 0:
      self.attack_cooldown -= 1

    con_factor = max(0.65, 1.25 - (self.stats.constitution - 10) * 0.03)
    self.decay_needs(
        energy_rate=0.018 * con_factor,
        hunger_rate=0.026 * con_factor,
        thirst_rate=0.032 * con_factor,
    )
    self.social = max(0.0, self.social - 0.014)
    if not self.alive:
      return

    campfire = self._nearest_building(buildings, "campfire")
    if campfire and dist(self, campfire) < 95:
      self.safety = min(100.0, self.safety + 0.35)
    church = self._nearest_building(buildings, "church")
    if church and dist(self, church) < 115:
      self.social = min(100.0, self.social + 0.18)
      self.safety = min(100.0, self.safety + 0.25)
    tavern = self._nearest_building(buildings, "tavern")
    if tavern and dist(self, tavern) < 105:
      self.energy = min(100.0, self.energy + 0.14)
      self.social = min(100.0, self.social + 0.25)

    # 1. Combat
    nearby_preds = [p for p in predators if p.alive and dist(self, p) < self.sense_radius * 1.15]
    if nearby_preds:
      self.safety = max(0.0, self.safety - 1.4)
      target = min(nearby_preds, key=lambda p: dist(self, p))
      d = dist(self, target)
      ang = math.atan2(target.y - self.y, target.x - self.x)

      if self.combat_style == "bow" and self.has_bow and self.arrows_left > 0 and d > 42:
        self.state = "shoot_bow"
        self.activity = f"currently shooting a bow at {target.species}"
        if self.attack_cooldown == 0:
          self._fire_aimed_arrow(target, arrows, anims)
        if d < 115:
          self.steer_away(target.x, target.y, 1.0)
        self.move(0.95)
        return

      brave = self.job == "guard" or "Brave" in self.traits or self.combat_style == "sword"
      if (self.weapon_tier > 0 or brave) and d < 105:
        self.state = "sword_fight"
        self.activity = f"currently fighting a {target.species}"
        self.steer_toward(target.x, target.y, 1.45)
        if d < 20 and self.attack_cooldown == 0:
          dmg = 9.0 + self.melee_skill * 1.1 + self.weapon_tier * 8.5 + self.level * 2.5
          target.hp -= dmg
          self.melee_skill = min(30.0, self.melee_skill + 0.15)
          anims.append(AttackAnim(target.x, target.y, ang, "slash", ttl=14, max_ttl=14, radius=22))
          self.attack_cooldown = 42
          if target.hp <= 0:
            target.alive = False
            self.memory.kills += 1
            self.gain_xp(45.0)
        self.move(1.08)
        return

      self.state = "flee"
      self.activity = f"currently fleeing from a {target.species}"
      self.steer_away(target.x, target.y, 1.9)
      self.steer_toward(self.home.x, self.home.y, 1.1)
      self.move(1.15)
      return

    self.safety = min(100.0, self.safety + 0.35)

    # 2. Fetch arrows at blacksmith
    smith = self._nearest_building(buildings, "blacksmith")
    hall = self._nearest_building(buildings, "town_hall") or self.home
    silo = self._nearest_building(buildings, "silo")
    warehouse = self._nearest_building(buildings, "warehouse")
    mill = self._nearest_building(buildings, "mill")

    if self.combat_style == "bow" and self.arrows_left <= 2 and smith and economy.can_craft_arrows():
      self.state = "fetch_arrows"
      self.activity = "currently running to get arrows"
      if dist(self, smith) > smith.radius + 14:
        self.steer_toward(smith.x, smith.y, 1.55)
        self.move(1.18)
      else:
        got = economy.craft_arrows(10)
        self.arrows_left += got
        smith.active_task = f"supplied arrows to {self.name.split()[0]}"
        self.gain_xp(8.0)
      return

    # 3. Night shelter
    if is_night or self.energy < 25:
      self.state = "sleep"
      self.activity = "currently sleeping"
      shelter = tavern if (tavern and dist(self, tavern) < dist(self, self.home)) else self.home
      if dist(self, shelter) > shelter.radius:
        self.steer_toward(shelter.x, shelter.y, 1.4)
        self.move(0.95)
      else:
        self.energy = min(100.0, self.energy + 0.25)
      return

    # 4. Thirst
    if self.thirst < 45 and waters:
      self.state = "drink"
      self.activity = "currently drinking water"
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.4)
        self.move(0.95)
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
      return

    # 5. Hauling carried goods to stockpiles / mill
    if self.carried_wheat >= 10:
      if mill and economy.wheat >= 15:
        self.state = "haul_mill"
        self.activity = "currently hauling wheat to the mill"
        if dist(self, mill) > mill.radius + 12:
          self.steer_toward(mill.x, mill.y, 1.3)
          self.move(0.95)
        else:
          mill.flour_stored += self.carried_wheat * 0.8
          economy.flour += self.carried_wheat * 0.8
          economy.food_stock += self.carried_wheat * 1.1
          mill.active_task = f"milling {self.name.split()[0]}'s wheat"
          self.carried_wheat = 0.0
          self.gain_xp(10.0)
        return
      if silo:
        self.state = "haul_silo"
        self.activity = "currently hauling wheat to silo"
        if dist(self, silo) > silo.radius + 12:
          self.steer_toward(silo.x, silo.y, 1.3)
          self.move(0.95)
        else:
          silo.wheat_stored += self.carried_wheat
          economy.wheat += self.carried_wheat
          silo.active_task = f"storing wheat from {self.name.split()[0]}"
          self.carried_wheat = 0.0
          self.gain_xp(8.0)
        return

    if (self.carried_wood > 0 or self.carried_ore > 0 or self.hide_inventory > 0) and warehouse:
      self.state = "haul_warehouse"
      self.activity = "currently stockpiling in warehouse"
      if dist(self, warehouse) > warehouse.radius + 12:
        self.steer_toward(warehouse.x, warehouse.y, 1.3)
        self.move(0.95)
      else:
        warehouse.wood_stored += self.carried_wood
        warehouse.ore_stored += self.carried_ore
        warehouse.hides_stored += self.hide_inventory
        economy.wood += self.carried_wood
        economy.ore += self.carried_ore
        economy.hides += self.hide_inventory
        warehouse.active_task = f"stocked by {self.name.split()[0]}"
        self.carried_wood = self.carried_ore = self.hide_inventory = 0.0
        self.gain_xp(8.0)
      return

    # 6. Butcher corpses
    open_corpses = [c for c in corpses if c.alive and dist(self, c) < self.sense_radius * 1.35]
    if open_corpses and (self.hunger < 75 or self.job in ("hunter", "cook")):
      corpse = min(open_corpses, key=lambda c: dist(self, c))
      self.state = "butcher"
      self.activity = f"currently butchering a {corpse.kind}"
      if dist(self, corpse) > corpse.radius + 12:
        self.steer_toward(corpse.x, corpse.y, 1.3)
        self.move(1.0)
      else:
        cut = min(corpse.meat, 18.0)
        corpse.meat -= cut
        economy.food_stock += cut * 0.8
        self.hunger = min(100.0, self.hunger + cut * 0.9)
        self.hide_inventory += corpse.hides
        corpse.hides = 0.0
        self.memory.butchered += 1
        self.gain_xp(10.0)
      return

    # 7. Hunger
    if self.hunger < 55:
      if economy.food_stock >= 10:
        self.state = "eat_stock"
        self.activity = "currently eating at town hall"
        if dist(self, hall) > hall.radius + 8:
          self.steer_toward(hall.x, hall.y, 1.3)
          self.move(0.95)
        else:
          economy.food_stock -= 10
          self.hunger = min(100.0, self.hunger + 45)
      elif foods:
        self.state = "forage"
        self.activity = "currently foraging for food"
        f = min(foods, key=lambda item: dist(self, item))
        self.steer_toward(f.x, f.y, 1.3)
        if dist(self, f) < 12:
          self.hunger = min(100.0, self.hunger + f.amount)
          foods.remove(f)
        self.move(0.95)
      return

    # 8. Build queued buildings
    if economy.build_queue:
      site = economy.build_queue[0]
      label = site.kind.replace("_", " ")
      self.state = f"build_{site.kind}"
      self.activity = f"currently building {label}"
      if dist(self, site) > site.radius + 12:
        self.steer_toward(site.x, site.y, 1.15)
        self.move(0.95)
      else:
        work = 0.45 + self.stats.intelligence * 0.02 + self.stats.strength * 0.015
        site.progress = min(100.0, site.progress + work)
        site.active_task = f"built by {self.name.split()[0]}"
        self.gain_xp(0.35)
        if site.completed:
          site.active_task = "operational"
          buildings.append(site)
          economy.build_queue.pop(0)
          self.gain_xp(25.0)
      return

    # 9. Farmer routines: grow wheat & tend pens (cows, pigs, horses)
    if self.job == "farmer":
      if livestock and random.random() < 0.45:
        animal = min(livestock, key=lambda a: dist(self, a))
        self.state = "tend_pen"
        self.activity = f"currently tending {animal.species}s in pen"
        if dist(self, animal) > 18:
          self.steer_toward(animal.x, animal.y, 1.1)
          self.move(0.85)
        else:
          animal.hunger = min(100.0, animal.hunger + 0.6)
          animal.energy = min(100.0, animal.energy + 0.4)
          self.gain_xp(0.25)
        return

      if wheat_crops:
        crop = min(wheat_crops, key=lambda c: dist(self, c))
        if crop.harvestable:
          self.state = "harvest_wheat"
          self.activity = "currently harvesting wheat"
          if dist(self, crop) > 14:
            self.steer_toward(crop.x, crop.y, 1.1)
            self.move(0.9)
          else:
            crop.growth = 0.0
            self.carried_wheat += 12.0
            self.gain_xp(5.0)
          return
        self.state = "grow_wheat"
        self.activity = "currently growing wheat"
        if dist(self, crop) > 14:
          self.steer_toward(crop.x, crop.y, 1.0)
          self.move(0.85)
        else:
          crop.growth = min(1.0, crop.growth + 0.025)
        return

    # 10. Fisherman
    if self.job == "fisherman" and fish_list:
      target_fish = min(fish_list, key=lambda f: dist(self, f))
      self.state = "fishing"
      self.activity = "currently fishing in pond"
      if dist(self, target_fish) > 22:
        self.steer_toward(target_fish.x, target_fish.y, 1.0)
        self.move(0.85)
      else:
        economy.food_stock += target_fish.nutrition
        fish_list.remove(target_fish)
        self.gain_xp(6.0)
      return

    # 11. Socialize with named humans
    others = [h for h in humans if h.id != self.id and dist(self, h) < self.sense_radius]
    if others and self.social < 78:
      friend = min(others, key=lambda h: dist(self, h))
      first_name = friend.name.split()[0]
      self.state = "social"
      self.activity = f"currently talking to {first_name}"
      if dist(self, friend) > 22:
        self.steer_toward(friend.x, friend.y, 0.8)
        self.move(0.75)
      else:
        self.social = min(100.0, self.social + 0.5)
        if friend.id not in self.memory.allies:
          self.memory.allies.append(friend.id)
      return

    # 12. Gather wood/ore for stockpiles
    if resources:
      node = min(resources, key=lambda item: dist(self, item))
      if dist(self, node) < self.sense_radius * 1.25:
        self.state = f"gather_{node.kind}"
        self.activity = f"currently gathering {node.kind}"
        if dist(self, node) > 14:
          self.steer_toward(node.x, node.y, 1.0)
          self.move(0.85)
        else:
          take = min(node.amount, 10.0)
          node.amount -= take
          if node.kind == "wood":
            self.carried_wood += take
          else:
            self.carried_ore += take
        return

    self.state = "patrol" if self.job == "guard" else "walk"
    self.activity = "currently patrolling" if self.job == "guard" else "currently walking"
    self.wander(0.25)
    self.move(0.65)