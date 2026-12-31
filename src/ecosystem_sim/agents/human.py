from dataclasses import dataclass, field
import math
import random
from ..buildings import Building
from ..economy import VillageEconomy
from ..fx import AttackAnim
from ..world import Arrow
from .base import Agent, dist

FIRST_NAMES = (
    "Rowan",
    "Maren",
    "Torin",
    "Lyra",
    "Bram",
    "Sable",
    "Cael",
    "Nadia",
    "Oren",
    "Tamsin",
    "Garrick",
    "Vera",
)
LAST_NAMES = (
    "Ashford",
    "Brook",
    "Crest",
    "Dunne",
    "Flint",
    "Hale",
    "Kestrel",
    "Morrow",
    "Reed",
    "Thorn",
    "Vale",
    "Wren",
)
TRAIT_POOL = (
    "Brave",
    "Generous",
    "Sharp-Eyed",
    "Studious",
    "Gregarious",
    "Stoic",
    "Restless",
    "Thrifty",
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
  allies: list[int] = field(default_factory=list)


class Human(Agent):
  _next_id = 1

  def __init__(self, x: float, y: float, home: Building):
    self.id = Human._next_id
    Human._next_id += 1

    self.stats = Stats.roll()
    speed = 1.45 + (self.stats.dexterity - 10) * 0.035
    sense = 125.0 + (self.stats.wisdom - 10) * 4.0
    super().__init__(x, y, speed=speed, sense_radius=sense)

    self.name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
    self.traits = random.sample(TRAIT_POOL, k=2)
    self.job = self._pick_job()

    self.home = home
    self.food_inventory = 0
    self.weapon_tier = 0
    self.has_bow = self.job in ("hunter", "guard") and self.stats.dexterity >= 10
    self.arrows_left = 10 if self.has_bow else 0
    self.attack_cooldown = 0
    self.social = 65.0 + (self.stats.charisma - 10) * 2.0
    self.memory = SocietyMemory()
    self.radius = 7

  @property
  def has_tool(self) -> bool:
    return self.weapon_tier > 0 or self.has_bow

  def _pick_job(self) -> str:
    scores = {
        "hunter": self.stats.dexterity * 1.2 + self.stats.wisdom * 0.6,
        "guard": self.stats.strength * 1.2 + self.stats.constitution * 0.7,
        "cook": self.stats.intelligence * 0.9 + self.stats.charisma * 0.8,
        "fisherman": self.stats.wisdom * 1.1 + self.stats.dexterity * 0.7,
    }
    return max(scores, key=scores.get)

  def _nearest_building(self, buildings: list[Building], kind: str):
    matches = [b for b in buildings if b.kind == kind and b.completed]
    if not matches:
      return None
    return min(matches, key=lambda b: dist(self, b))

  def update(
      self,
      humans: list["Human"],
      predators,
      foods,
      resources,
      waters,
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
        energy_rate=0.02 * con_factor,
        hunger_rate=0.028 * con_factor,
        thirst_rate=0.035 * con_factor,
    )
    self.social = max(0.0, self.social - 0.015)
    if not self.alive:
      return

    # Building auras (Campfire, Church, Tavern)
    campfire = self._nearest_building(buildings, "campfire")
    if campfire and dist(self, campfire) < 90:
      self.safety = min(100.0, self.safety + 0.35)
    church = self._nearest_building(buildings, "church")
    if church and dist(self, church) < 110:
      self.social = min(100.0, self.social + 0.15)
      self.safety = min(100.0, self.safety + 0.25)
    tavern = self._nearest_building(buildings, "tavern")
    if tavern and dist(self, tavern) < 100:
      self.energy = min(100.0, self.energy + 0.12)
      self.social = min(100.0, self.social + 0.25)

    # 1. Combat / Threat response
    nearby_preds = [
        p for p in predators if p.alive and dist(self, p) < self.sense_radius * 1.15
    ]
    if nearby_preds:
      self.safety = max(0.0, self.safety - 1.5)
      target = min(nearby_preds, key=lambda p: dist(self, p))
      d = dist(self, target)
      ang = math.atan2(target.y - self.y, target.x - self.x)

      if self.has_bow and self.arrows_left > 0 and d > 48:
        self.state = "shoot"
        if self.attack_cooldown == 0:
          acc = 1.0 + (self.stats.dexterity - 10) * 0.04 + (0.15 if "Sharp-Eyed" in self.traits else 0.0)
          dmg = (18.0 + self.stats.dexterity * 0.9 + self.level * 3.0) * acc
          arrows.append(
              Arrow(
                  x=self.x,
                  y=self.y,
                  vx=math.cos(ang),
                  vy=math.sin(ang),
                  owner_id=self.id,
                  damage=dmg,
              )
          )
          anims.append(AttackAnim(self.x, self.y, ang, "bow", ttl=10, max_ttl=10, radius=14))
          self.arrows_left -= 1
          self.attack_cooldown = max(32, 65 - self.stats.dexterity)
        if d < 110:
          self.steer_away(target.x, target.y, 1.0)
        self.move(0.95)
        return

      brave = self.job == "guard" or "Brave" in self.traits
      if (self.weapon_tier > 0 or brave) and d < 90:
        self.state = "defend"
        self.steer_toward(target.x, target.y, 1.4)
        if d < 18 and self.attack_cooldown == 0:
          dmg = 7.0 + self.stats.strength * 0.7 + self.weapon_tier * 8.0 + self.level * 2.5
          target.hp -= dmg
          anims.append(AttackAnim(target.x, target.y, ang, "slash", ttl=12, max_ttl=12, radius=20))
          self.attack_cooldown = 36
          if target.hp <= 0:
            target.alive = False
            self.memory.kills += 1
            self.gain_xp(45.0)
        self.move(1.05)
        return

      self.state = "flee"
      self.steer_away(target.x, target.y, 1.9)
      self.steer_toward(self.home.x, self.home.y, 1.1)
      self.move(1.15)
      return

    self.safety = min(100.0, self.safety + 0.35)

    # 2. Night shelter / exhaustion
    if is_night or self.energy < 25:
      self.state = "sleep"
      shelter = tavern if (tavern and dist(self, tavern) < dist(self, self.home)) else self.home
      if dist(self, shelter) > shelter.radius:
        self.steer_toward(shelter.x, shelter.y, 1.4)
        self.move(0.95)
      else:
        self.energy = min(100.0, self.energy + 0.25)
        self.gain_xp(0.05)
      return

    # 3. Thirst
    if self.thirst < 45 and waters:
      self.state = "drink"
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 4:
        self.steer_toward(w.x, w.y, 1.4)
        self.move(0.95)
      else:
        self.thirst = min(100.0, self.thirst + 1.4)
      return

    # 4. Share food with hungry humans
    share_cap = 65 if "Generous" in self.traits else 48
    if self.food_inventory > 0:
      hungry = [
          h for h in humans if h.id != self.id and h.hunger < share_cap and dist(self, h) < 95
      ]
      if hungry:
        friend = min(hungry, key=lambda h: h.hunger)
        self.state = "share"
        self.steer_toward(friend.x, friend.y, 1.3)
        if dist(self, friend) < 16:
          self.food_inventory -= 1
          friend.hunger = min(100.0, friend.hunger + (46 if self.job == "cook" else 38))
          self.memory.meals_shared += 1
          self.memory.reputation = min(100.0, self.memory.reputation + 2.0)
          self.gain_xp(12.0)
          if friend.id not in self.memory.allies:
            self.memory.allies.append(friend.id)
        self.move(0.95)
        return

    # 5. Hunger
    if self.hunger < 55:
      if self.food_inventory > 0:
        self.food_inventory -= 1
        self.hunger = min(100.0, self.hunger + (48 if self.job == "cook" else 40))
      elif economy.food_stock >= 10:
        hall = self._nearest_building(buildings, "town_hall") or self.home
        if dist(self, hall) > hall.radius + 8:
          self.state = "hall_food"
          self.steer_toward(hall.x, hall.y, 1.3)
          self.move(0.95)
        else:
          economy.food_stock -= 10
          self.hunger = min(100.0, self.hunger + 45)
      else:
        self.state = "forage"
        if foods:
          f = min(foods, key=lambda item: dist(self, item))
          self.steer_toward(f.x, f.y, 1.3)
          if dist(self, f) < 12:
            self.hunger = min(100.0, self.hunger + f.amount)
            foods.remove(f)
        else:
          self.wander()
        self.move(0.95)
      return

    # 6. Construct queued buildings (Church / Tavern)
    if economy.build_queue:
      site = economy.build_queue[0]
      self.state = f"build_{site.kind}"
      if dist(self, site) > site.radius + 10:
        self.steer_toward(site.x, site.y, 1.1)
        self.move(0.9)
      else:
        work = 0.35 + self.stats.intelligence * 0.02 + self.stats.strength * 0.015
        site.progress = min(100.0, site.progress + work)
        self.gain_xp(0.3)
        if site.completed:
          buildings.append(site)
          economy.build_queue.pop(0)
          self.gain_xp(25.0)
      return

    # 7. Blacksmith crafting (arrows & weapons)
    smith = self._nearest_building(buildings, "blacksmith")
    if smith and self.hunger > 60 and (
        (self.has_bow and self.arrows_left < 5 and economy.can_craft_arrows())
        or (self.weapon_tier < 3 and economy.can_craft_weapon())
    ):
      self.state = "forge"
      if dist(self, smith) > smith.radius + 12:
        self.steer_toward(smith.x, smith.y, 1.0)
        self.move(0.85)
      else:
        if self.has_bow and self.arrows_left < 5:
          got = economy.craft_arrows(10)
          if got:
            self.arrows_left += got
            self.gain_xp(10.0)
        elif self.weapon_tier < 3 and economy.craft_weapon():
          self.weapon_tier += 1
          self.has_bow = True
          self.arrows_left += 8
          self.gain_xp(20.0)
      return

    # 8. Job gathering (fisherman, cook, hunter, guard)
    if self.job == "fisherman" and waters:
      w = min(waters, key=lambda item: dist(self, item))
      if dist(self, w) > w.radius + 14:
        self.state = "fish_walk"
        self.steer_toward(w.x, w.y, 1.0)
        self.move(0.85)
      else:
        self.state = "fishing"
        if random.random() < 0.02:
          economy.food_stock += 6
          self.food_inventory = min(3, self.food_inventory + 1)
          self.gain_xp(5.0)
      return

    if self.job in ("cook", "hunter") and foods:
      f = min(foods, key=lambda item: dist(self, item))
      if dist(self, f) < self.sense_radius * 1.3:
        self.state = "gather_food"
        self.steer_toward(f.x, f.y, 1.0)
        if dist(self, f) < 12:
          economy.food_stock += 8
          self.food_inventory = min(3, self.food_inventory + 1)
          foods.remove(f)
          self.gain_xp(4.0)
        self.move(0.9)
        return

    if resources:
      node = min(resources, key=lambda item: dist(self, item))
      if dist(self, node) < self.sense_radius * 1.2:
        self.state = f"mine_{node.kind}"
        self.steer_toward(node.x, node.y, 1.0)
        if dist(self, node) < 14:
          take = min(node.amount, 8.0)
          node.amount -= take
          if node.kind == "wood":
            economy.wood += take
          else:
            economy.ore += take
          self.gain_xp(4.0)
        self.move(0.85)
        return

    # 9. Socialize / Patrol
    others = [h for h in humans if h.id != self.id and dist(self, h) < self.sense_radius]
    if others and self.social < 76:
      self.state = "social"
      friend = min(others, key=lambda h: dist(self, h))
      if dist(self, friend) > 22:
        self.steer_toward(friend.x, friend.y, 0.75)
      else:
        self.social = min(100.0, self.social + 0.4)
      self.move(0.65)
    else:
      self.state = "patrol" if self.job == "guard" else "wander"
      self.wander(0.25)
      self.move(0.65)