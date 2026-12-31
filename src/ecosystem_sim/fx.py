from dataclasses import dataclass


@dataclass
class AttackAnim:
  x: float
  y: float
  angle: float
  kind: str  # "slash", "bow", "bite", "claw", "hit"
  ttl: int = 14
  max_ttl: int = 14
  radius: float = 18.0

  def step(self) -> bool:
    self.ttl -= 1
    return self.ttl > 0