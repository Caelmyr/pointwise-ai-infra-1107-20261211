"""Witness attachments and physically installed single-direction recipes."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Certificate:
    name: str
    sweep: str
    reader: str
    difference: Fraction
    serial: str

    def wire(self):
        value = self.difference
        return {'id':self.name,'sweep':self.sweep,'reader':self.reader,
                'difference':[value.numerator,value.denominator],'serial':self.serial}


@dataclass(frozen=True)
class Cartridge:
    name: str
    lot: str
    evidence: str
    sweep: str
    stamp: str
    operator: str
    direction: str
    seed: int
    minimum: int
    maximum: int
    tolerance: int

    def wire(self):
        return {'id':self.name,'lot':self.lot,'evidence':self.evidence,'sweep':self.sweep,'stamp':self.stamp,
                'operator':self.operator,'direction':self.direction,'seed':self.seed,
                'min':self.minimum,'max':self.maximum,'runup':self.tolerance}
