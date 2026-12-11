"""Physical bounds and labels registered for a fiber lot."""
from dataclasses import dataclass

MAX_GRID = 256
MAX_JOBS = 96
MAX_MARK = 1_000_000
MAX_SIGNAL = 10**12
DIRECTIONS = ('rising', 'falling')


@dataclass(frozen=True)
class Use:
    key: str
    goal: int
    office: str
    medium: str

    def wire(self):
        return {'id': self.key, 'goal': self.goal, 'office': self.office, 'medium': self.medium}


@dataclass(frozen=True)
class Rack:
    lot: str
    gauge: str
    reference: str
    grid: tuple[int, ...]
    low: int
    high: int
    runup: int
    uses: tuple[Use, ...]

    def wire(self):
        return {
            'id':self.lot, 'gauge':self.gauge, 'reference':self.reference,
            'grid':list(self.grid), 'low':self.low, 'high':self.high,
            'runup':self.runup, 'uses':[use.wire() for use in self.uses],
        }

    def lookup(self, job):
        for use in self.uses:
            if use.key == job:
                return use
        raise KeyError(job)
