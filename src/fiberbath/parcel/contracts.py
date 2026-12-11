"""Issued fiber lots and acknowledgements from the receiving office."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Issued:
    key: str
    lot: str
    shift: str
    job: str
    trace: str
    specimen: str
    office: str
    label: dict
    cartridge: str

    def wire(self):
        return {'id':self.key,'lot':self.lot,'shift':self.shift,'job':self.job,'trace':self.trace,
                'specimen':self.specimen,'office':self.office,'label':self.label,'cartridge_digest':self.cartridge}
