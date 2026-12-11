"""Residual loop gap between rising and falling survey branches.

The residual is measured minus predicted (``optical - estimate``).  For one
physical cycle each branch is a piecewise-linear polyline through its actual
humidity marks.  The signed loop gap is the signed area between the rising
and falling polylines divided by the total width of the registered grid, with
rising minus falling as the sign convention.

All arithmetic stays exact with :class:`fractions.Fraction`; wire values are
reduced ``[numerator, denominator]`` pairs.  A cycle whose two branches do not
each cover the complete grid is reported as incomplete and is never filled or
admitted into the statistics.
"""
from fractions import Fraction

from fiberbath.rack.contracts import DIRECTIONS

MIN_COMPLETE_CYCLES = 2
MIN_ABS_MEAN = Fraction(3, 1)
STABLE_BEATS = 4
STABLE_MAX_GAP = 2


def fraction_pair(value):
    """Return the reduced exact wire form ``[numerator, denominator]``."""
    return [value.numerator, value.denominator]


def residual_table(evidence):
    """Index residuals as ``cycle -> direction -> humidity mark -> residual``."""
    table = {}
    for row in evidence.readings:
        branches = table.setdefault(row.cycle, {})
        marks = branches.setdefault(row.direction, {})
        marks[row.point] = row.difference
    return table


def cycle_gap(rack, cycle, branches):
    """Compute one cycle's exact signed loop gap, or mark it incomplete."""
    grid = tuple(rack.grid)
    total_width = grid[-1] - grid[0]
    indexed = {direction: dict(branches.get(direction, {})) for direction in DIRECTIONS}
    missing = {
        direction: sorted(set(grid) - set(indexed[direction]))
        for direction in DIRECTIONS
    }
    complete = not missing['rising'] and not missing['falling']
    result = {
        'cycle': cycle,
        'complete': complete,
        'missing': missing,
        'area': None,
        'loop_difference': None,
        'sign': None,
    }
    if not complete:
        # No point may be interpolated or borrowed from another cycle.
        return result

    rising = indexed['rising']
    falling = indexed['falling']
    area = Fraction(0, 1)
    for left, right in zip(grid, grid[1:]):
        width = right - left
        # Trapezoid contribution of (R - F); the factor 1/2 stays exact.
        endpoint_sum = (rising[left] + rising[right]
                        - falling[left] - falling[right])
        area += Fraction(width * endpoint_sum, 2)

    gap = area / Fraction(total_width, 1)
    result['area'] = fraction_pair(area)
    result['loop_difference'] = fraction_pair(gap)
    result['sign'] = (gap > 0) - (gap < 0)
    return result


def permission_rule():
    return {
        'min_complete_cycles': MIN_COMPLETE_CYCLES,
        'same_nonzero_sign': True,
        'min_abs_mean': fraction_pair(MIN_ABS_MEAN),
        'stable_beats': STABLE_BEATS,
        'stable_max_gap': STABLE_MAX_GAP,
        'runup_distance': None,  # filled from the rack by the report
    }


def loop_report(rack, evidence):
    """Full per-cycle exact loop report and the direction-shift permission."""
    table = residual_table(evidence)
    cycles = [cycle_gap(rack, cycle, table[cycle]) for cycle in sorted(table)]
    complete = [row for row in cycles if row['complete']]
    gaps = [Fraction(row['loop_difference'][0], row['loop_difference'][1])
            for row in complete]
    mean = sum(gaps, Fraction(0, 1)) / len(gaps) if gaps else None

    signs = {row['sign'] for row in complete}
    same_nonzero_sign = bool(complete) and len(signs) == 1 and 0 not in signs
    eligible = (
        len(complete) >= MIN_COMPLETE_CYCLES
        and same_nonzero_sign
        and mean is not None
        and abs(mean) >= MIN_ABS_MEAN
    )
    if mean is None or mean == 0:
        authorized_direction = None
    else:
        authorized_direction = 'rising' if mean > 0 else 'falling'

    rule = permission_rule()
    rule['runup_distance'] = rack.runup
    return {
        'sweep': evidence.name,
        'gauge': evidence.gauge,
        'reference': evidence.reference,
        'grid': list(rack.grid),
        'total_width': rack.grid[-1] - rack.grid[0],
        'rule': rule,
        'cycles': cycles,
        'registered_cycles': len(cycles),
        'complete_cycles': len(complete),
        'mean': fraction_pair(mean) if mean is not None else None,
        'mean_abs': fraction_pair(abs(mean)) if mean is not None else None,
        'same_nonzero_sign': same_nonzero_sign,
        'eligible': eligible,
        'authorized_direction': authorized_direction,
    }


def assert_shift_permitted(report, direction=None):
    """Raise a domain error unless the report can open a direction shift."""
    if not report['eligible']:
        raise ValueError(
            f"sweep {report['sweep']} cannot open a direction shift: "
            f"complete_cycles={report['complete_cycles']} "
            f"mean={report['mean']} rule={report['rule']}"
        )
    if direction is not None and direction not in DIRECTIONS:
        raise ValueError('direction must be rising or falling')
    return report['authorized_direction']
