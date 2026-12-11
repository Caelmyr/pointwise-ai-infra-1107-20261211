"""Validation at the lot registration boundary."""
import re

from .contracts import DIRECTIONS,MAX_GRID,MAX_JOBS,MAX_MARK,Rack,Use

_KEY = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}\Z')


def fields(raw, required, optional=()):
    if not isinstance(raw, dict):
        raise ValueError('expected an object')
    missing = set(required) - raw.keys()
    unknown = raw.keys() - set(required) - set(optional)
    if missing:
        raise ValueError(f'{min(missing)} is required')
    if unknown:
        raise ValueError(f'{min(unknown)} is unexpected')
    return raw


def token(value, name):
    if not isinstance(value,str) or not _KEY.fullmatch(value):
        raise ValueError(f'{name} requires an identifier')
    return value


def integer(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} must be an integer between {low} and {high}')
    return value


def array(value, name, low, high):
    if not isinstance(value,list) or not low <= len(value) <= high:
        raise ValueError(f'{name} needs {low} to {high} entries')
    return value


def branch(value):
    if value not in DIRECTIONS:
        raise ValueError('branch must be rising or falling')
    return value


def use_from(raw, low, high):
    fields(raw, ('id','goal','office','medium'))
    return Use(token(raw['id'], 'job'), integer(raw['goal'],'goal',low,high),
               token(raw['office'],'office'), token(raw['medium'],'medium'))


def read(raw):
    fields(raw, ('id','gauge','reference','grid','low','high','runup','uses'))
    low = integer(raw['low'],'range start',0,MAX_MARK-1)
    high = integer(raw['high'],'range end',low+1,MAX_MARK)
    runup = integer(raw['runup'],'settling distance',1,high-low)
    grid = tuple(integer(x,'inspection grid point',low,high) for x in array(raw['grid'],'grid',2,MAX_GRID))
    if any(a >= b for a,b in zip(grid,grid[1:])):
        raise ValueError('inspection grid must be strictly increasing')
    uses = tuple(use_from(row,low,high) for row in array(raw['uses'],'uses',1,MAX_JOBS))
    if len({use.key for use in uses}) != len(uses):
        raise ValueError('conditioning job identities must be distinct')
    return Rack(token(raw['id'],'lot'),token(raw['gauge'],'gauge'),token(raw['reference'],'reference'),
                grid,low,high,runup,tuple(sorted(uses,key=lambda item:item.key)))
