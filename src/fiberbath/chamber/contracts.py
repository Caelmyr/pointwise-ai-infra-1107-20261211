"""Immutable device readings in physical acquisition order."""
from dataclasses import dataclass

MAX_FRAMES = 8192
MAX_TICK = 10**9


@dataclass(frozen=True)
class Frame:
    tick: int
    humidity: int
    optical: int

    def wire(self):
        return {'tick':self.tick,'humidity':self.humidity,'optical':self.optical}


@dataclass(frozen=True)
class Excursion:
    name: str
    job: str
    subject: str
    gauge: str
    mounted: str
    frames: tuple[Frame, ...]

    def wire(self):
        return {'id':self.name,'job':self.job,'subject':self.subject,'gauge':self.gauge,
                'cartridge_digest':self.mounted,'frames':[frame.wire() for frame in self.frames]}
