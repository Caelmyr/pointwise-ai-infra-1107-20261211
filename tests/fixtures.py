"""Small physical fixtures used throughout the workbench regressions."""
import json
from pathlib import Path

from fiberbath.chamber.service import record
from fiberbath.permit.service import install
from fiberbath.rack.service import read

EXAMPLES=Path(__file__).resolve().parents[1]/'examples'


def source(name):
    return json.loads((EXAMPLES/(name+'.json')).read_text())


def rack():
    return read(source('lot'))


def card():
    return {'id':'paper','sweep':'loop','reader':'lab-reader','serial':'w-1','difference':[4,1]}


def installation(direction='rising'):
    return {'id':'shift','certificate':'paper','cartridge':'fib-1','direction':direction,'operator':'foreman'}


def mounted(direction='rising'):
    return install(rack(),card(),installation(direction))


def excursion(shift=None,marks=None,name='log',subject='wire-a'):
    if shift is None:
        shift=mounted()
    if marks is None:
        # Continuous rising run of 5 units followed by target holds whose
        # adjacent samples (ticks 4,6,8) cover exactly 4 stable beats.
        marks=[0,3,5,5,5]
    return {'id':name,'gauge':'bench-h','job':'label-control','subject':subject,
            'cartridge_digest':shift['digest'],'frames':[
                {'tick':2*i,'humidity':x,'optical':80+x} for i,x in enumerate(marks)]}


def witnessed(marks=None):
    shift=mounted()
    return record(rack(),shift,excursion(shift,marks))
