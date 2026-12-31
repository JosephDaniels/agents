import math
import random
from ..config import HEIGHT, SIM_TIME_SCALE, WIDTH


def dist(a, b) -> float:
  return math.hypot(a.x - b.x, a.y - b.y)


def clamp(val: float, lo: float, hi: float) -> float:
  return max(lo, min(hi, val))


def classify_injury(damage: float) -> str:
  if damage < 6.0:
    return "scratch"
  if damage < 12.0:
    return "bruise"
  if damage < 20.0:
    return "laceration"
  if damage < 30.0:
    return "deep wound"
  return "fracture"


def roll_attack_and_damage(attacker, defender, base_dmg: float) -> tuple[bool, float, str]:
  """d20 attack roll vs defense; on hit, damage roll classifies injury."""
  atk_roll = random.randint(1, 20) + int(getattr(attacker, "level", 1))
  defense = 10 + (3 if getattr(defender, "has_shield", False) else 0)
  armor_type = getattr(defender, "armor_type", "none")
  armor_bonus = {"none": 0, "leather": 2, "iron": 5}.get(armor_type, 0)
  defense += armor_bonus

  if atk_roll < defense:
    msg = f"MISS (roll {atk_roll} vs AC {defense})"
    attacker.last_combat_log = msg
    defender.last_combat_log = msg
    return False, 0.0, "none"

  dmg = max(1.0, base_dmg * random.uniform(0.7, 1.35) - armor_bonus * 0.8)
  injury_type = classify_injury(dmg)
  if hasattr(defender, "injuries"):
    defender.injuries.append(injury_type)
    if len(defender.injuries) > 5:
      defender.injuries = defender.injuries[-5:]
  msg = f"HIT {dmg:.1f} ({injury_type}) [{atk_roll}v{defense}]"
  attacker.last_combat_log = msg
  defender.last_combat_log = msg
  return True, dmg, injury_type


GAIT_MODES: dict[str, dict[str, float | int | str]] = {
    "slow_walk": {
        "speed_mult": 0.45,
        "stride_frames": 6,
        "cooldown": 10,
        "energy_drain": 0.0,
        "min_energy": 0.0,
        "label": "Slow Walk",
    },
    "walk": {
        "speed_mult": 0.80,
        "stride_frames": 5,
        "cooldown": 6,
        "energy_drain": 0.004,
        "min_energy": 0.0,
        "label": "Walk",
    },
    "jog": {
        "speed_mult": 1.08,
        "stride_frames": 4,
        "cooldown": 4,
        "energy_drain": 0.015,
        "min_energy": 10.0,
        "label": "Jog",
    },
    "run": {
        "speed_mult": 1.42,
        "stride_frames": 4,
        "cooldown": 3,
        "energy_drain": 0.045,
        "min_energy": 18.0,
        "label": "Run",
    },
    "sprint": {
        "speed_mult": 1.90,
        "stride_frames": 3,
        "cooldown": 2,
        "energy_drain": 0.11,
        "min_energy": 25.0,
        "label": "Sprint",
    },
}

_GAIT_ORDER = ("slow_walk", "walk", "jog", "run", "sprint")


class Agent:

  def __init__(
      self,
      x: float,
      y: float,
      speed: float,
      sense_radius: float,
      stride_scale: float = 1.0,
  ):
    self.x = x
    self.y = y
    self.speed = speed
    self.sense_radius = sense_radius
    self.vx = random.uniform(-1, 1)
    self.vy = random.uniform(-1, 1)

    self.energy = random.uniform(70, 100)
    self.hunger = random.uniform(70, 100)
    self.thirst = random.uniform(70, 100)
    self.safety = 100.0
    self.alive = True
    self.state = "idle"
    self.activity = "currently walking"

    # Movement mode (gait) and stride length
    self.gait: str = "walk"
    self.stride_scale: float = stride_scale
    self.stride_length: float = 0.0
    self.player_controlled: bool = False

    # Discrete step-push cadence so movement reads as deliberate steps
    self._step_cooldown: int = random.randint(0, 8)
    self._step_vx: float = 0.0
    self._step_vy: float = 0.0
    self._step_frames_left: int = 0

    self.goal_key: str | None = None
    self.goal_ticks: int = 0
    self.goal_target = None

    self.level = 1
    self.xp = 0.0
    self.xp_to_next = 100.0
    self.sex: str = random.choice(("male", "female"))
    self.pregnant: bool = False
    self.gestation_ticks: int = 0
    self.injuries: list[str] = []
    self.last_combat_log: str = "none"

  def gain_xp(self, amount: float) -> bool:
    self.xp += amount
    leveled = False
    while self.xp >= self.xp_to_next:
      self.xp -= self.xp_to_next
      self.level += 1
      self.xp_to_next *= 1.35
      leveled = True
    return leveled

  def steer_toward(self, tx: float, ty: float, weight: float = 1.0) -> None:
    dx, dy = tx - self.x, ty - self.y
    d = math.hypot(dx, dy)
    if d > 0:
      self.vx += (dx / d) * weight
      self.vy += (dy / d) * weight

  def steer_away(self, tx: float, ty: float, weight: float = 1.0) -> None:
    dx, dy = self.x - tx, self.y - ty
    d = math.hypot(dx, dy)
    if d > 0:
      self.vx += (dx / d) * weight
      self.vy += (dy / d) * weight

  def wander(self, strength: float = 0.25) -> None:
    angle = math.atan2(self.vy, self.vx) + random.uniform(-strength, strength)
    self.vx += math.cos(angle) * 0.35
    self.vy += math.sin(angle) * 0.35

  def _infer_gait(self, mult: float) -> str:
    if mult <= 0.62:
      return "slow_walk"
    if mult <= 0.88:
      return "walk"
    if mult <= 1.12:
      return "jog"
    if mult <= 1.32:
      return "run"
    return "sprint"

  def _resolve_gait(self, requested: str) -> str:
    if requested not in GAIT_MODES:
      requested = "walk"
    idx = _GAIT_ORDER.index(requested)
    while idx > 0:
      candidate = _GAIT_ORDER[idx]
      if self.energy >= float(GAIT_MODES[candidate]["min_energy"]):
        return candidate
      idx -= 1
    return "slow_walk"

  def move(
      self, mult: float = 1.0, terrain=None, gait: str | None = None
  ) -> None:
    mag = math.hypot(self.vx, self.vy)
    if mag > 0:
      self.vx /= mag
      self.vy /= mag

    requested = gait if gait is not None else self._infer_gait(mult)
    active_gait = self._resolve_gait(requested)
    cfg = GAIT_MODES[active_gait]
    self.gait = active_gait

    terrain_mult = terrain.speed_multiplier(self.x, self.y) if terrain else 1.0
    energy_mult = 0.55 + 0.45 * (self.energy / 100.0)
    gait_mult = float(cfg["speed_mult"])
    stride_frames = int(cfg["stride_frames"])
    base_cooldown = int(cfg["cooldown"])
    energy_drain = float(cfg["energy_drain"])

    if energy_drain > 0.0:
      self.energy = max(0.0, self.energy - energy_drain * SIM_TIME_SCALE)

    if self._step_frames_left <= 0:
      if self._step_cooldown > 0:
        self._step_cooldown -= 1
        return
      # Push a discrete step forward with species stride scale and gait pace
      stride_speed = (
          self.speed
          * gait_mult
          * self.stride_scale
          * SIM_TIME_SCALE
          * terrain_mult
          * energy_mult
          * 1.45
      )
      self._step_vx = self.vx * stride_speed
      self._step_vy = self.vy * stride_speed
      self._step_frames_left = stride_frames
      self.stride_length = stride_speed * stride_frames
      self._step_cooldown = base_cooldown + (3 if self.energy < 35 else 0)

    self._step_frames_left -= 1
    self.x += self._step_vx
    self.y += self._step_vy

    if self.x < 16 or self.x > WIDTH - 16:
      self.vx *= -1
      self._step_vx *= -1
      self.x = clamp(self.x, 16, WIDTH - 16)
    if self.y < 16 or self.y > HEIGHT - 16:
      self.vy *= -1
      self._step_vy *= -1
      self.y = clamp(self.y, 16, HEIGHT - 16)

  def decay_needs(
      self,
      energy_rate: float = 0.02,
      hunger_rate: float = 0.025,
      thirst_rate: float = 0.03,
  ) -> None:
    s = SIM_TIME_SCALE
    self.energy = max(0.0, self.energy - energy_rate * s)
    self.hunger = max(0.0, self.hunger - hunger_rate * s)
    self.thirst = max(0.0, self.thirst - thirst_rate * s)
    if self.hunger <= 0:
      self.death_reason = "starvation"
      self.alive = False
    elif self.thirst <= 0:
      self.death_reason = "dehydration"
      self.alive = False
    elif self.energy <= 0:
      self.death_reason = "exhaustion"
      self.alive = False