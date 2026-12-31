import io
import math
from pathlib import Path
import struct
import time
import wave
import pygame

SFX_PLACEHOLDERS = {
    "bow": "bow_release.wav",
    "slash": "sword_slash.wav",
    "hit": "arrow_impact.wav",
    "bite": "animal_bite.wav",
    "build": "hammer_wood.wav",
    "craft": "anvil_ring.wav",
    "splash": "water_splash.wav",
}

DEFAULT_SYNTH_SPECS = {
    "bow": (540.0, 0.08, 0.14),
    "slash": (230.0, 0.10, 0.16),
    "hit": (125.0, 0.11, 0.18),
    "bite": (170.0, 0.09, 0.14),
    "build": (300.0, 0.07, 0.12),
    "craft": (760.0, 0.12, 0.12),
    "splash": (420.0, 0.08, 0.10),
}


class SoundFX:

  def __init__(self, sfx_dir: Path | None = None):
    project_root = Path(__file__).resolve().parents[2]
    self.sfx_dir = sfx_dir or (project_root / "assets" / "sfx")
    self.muted = False
    self.enabled = False
    self.sounds: dict[str, pygame.mixer.Sound] = {}
    self._last_played: dict[str, float] = {}
    self._cooldowns = {
        "bow": 0.16,
        "slash": 0.18,
        "hit": 0.14,
        "bite": 0.24,
        "build": 0.35,
        "craft": 0.30,
        "splash": 0.35,
    }

    try:
      if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
      self.enabled = True
      self.reload()
    except Exception:
      self.enabled = False

  def _synth_tone(
      self, freq: float, duration: float, volume: float
  ) -> pygame.mixer.Sound:
    sample_rate = 22050
    n_samples = max(1, int(sample_rate * duration))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
      wf.setnchannels(1)
      wf.setsampwidth(2)
      wf.setframerate(sample_rate)
      frames = bytearray()
      for i in range(n_samples):
        env = (1.0 - (i / n_samples)) ** 1.6
        # Slight pitch drop makes impacts/swishes less "beepy"
        inst_freq = freq * (1.0 - 0.25 * (i / n_samples))
        sample = (
            math.sin(2.0 * math.pi * inst_freq * (i / sample_rate))
            * env
            * volume
        )
        frames.extend(struct.pack("<h", int(sample * 32767)))
      wf.writeframes(bytes(frames))
    buf.seek(0)
    return pygame.mixer.Sound(file=buf)

  def reload(self) -> None:
    self.sfx_dir.mkdir(parents=True, exist_ok=True)
    self.sounds.clear()
    if not self.enabled:
      return

    for key, filename in SFX_PLACEHOLDERS.items():
      path = self.sfx_dir / filename
      loaded = None
      if path.exists():
        try:
          loaded = pygame.mixer.Sound(str(path))
          loaded.set_volume(0.45)
        except Exception:
          loaded = None
      if loaded is None:
        freq, dur, vol = DEFAULT_SYNTH_SPECS.get(key, (320.0, 0.08, 0.12))
        loaded = self._synth_tone(freq, dur, vol)
      self.sounds[key] = loaded

  def play(self, name: str) -> None:
    if self.muted or not self.enabled:
      return
    snd = self.sounds.get(name)
    if snd is None:
      return

    now = time.monotonic()
    cd = self._cooldowns.get(name, 0.16)
    if now - self._last_played.get(name, 0.0) < cd:
      return
    self._last_played[name] = now
    snd.play()