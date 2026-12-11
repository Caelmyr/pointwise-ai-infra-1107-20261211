"""Compatibility entry point for the residual loop-gap diagnostic.

The implementation lives in :mod:`fiberbath.sweep.loopgap`; this module keeps
the domain-oriented name ``fiberbath.sweep.loop`` importable.
"""
from .loopgap import (
    MIN_ABS_MEAN,
    MIN_COMPLETE_CYCLES,
    STABLE_BEATS,
    STABLE_MAX_GAP,
    assert_shift_permitted,
    cycle_gap,
    fraction_pair,
    loop_report,
    permission_rule,
    residual_table,
)

loop_gap_report = loop_report

__all__ = [
    'MIN_ABS_MEAN', 'MIN_COMPLETE_CYCLES', 'STABLE_BEATS', 'STABLE_MAX_GAP',
    'assert_shift_permitted', 'cycle_gap', 'fraction_pair', 'loop_report',
    'loop_gap_report', 'permission_rule', 'residual_table',
]
