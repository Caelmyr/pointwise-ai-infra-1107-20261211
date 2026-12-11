"""Optical model evidence for one humidity inspection set."""
from dataclasses import dataclass

MAX_CYCLES = 128
MAX_SWEEP_READS = 12288


@dataclass(frozen=True)
class Reading:
    cycle: str
    direction: str
    point: int
    optical: int
    estimate: int

    @property
    def difference(self):
        return self.optical - self.estimate

    def wire(self):
        return {'cycle':self.cycle,'direction':self.direction,'point':self.point,
                'optical':self.optical,'estimate':self.estimate}


@dataclass(frozen=True)
class Set:
    name: str
    gauge: str
    reference: str
    readings: tuple[Reading, ...]

    def wire(self):
        return {'id':self.name,'gauge':self.gauge,'reference':self.reference,
                'readings':[row.wire() for row in self.readings]}
