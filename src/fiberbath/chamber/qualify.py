"""Ticket-time physical evidence gates.

A release ticket is only written when the actual device trajectory proves
both physical conditions:

1. The last directional leg before reaching the job goal runs along the
   mounted cartridge direction for at least the rack ``runup`` distance.
   A reversal starts a fresh leg and resets distance; a flat sample (equal
   humidity between adjacent frames) holds the current leg without resetting.
2. The endpoint stays at the target humidity for ``STABLE_BEATS`` beats.
   Evidence for a time span exists only between two adjacent sampled frames
   that are both at the target and whose tick gap is at most
   ``STABLE_MAX_GAP`` beats; the chained coverage must reach the last frame.

Cached supplement frames are interior observations of the original trace and
are merged by tick before these checks; they never replace stored readings.
"""
from fiberbath.sweep.loopgap import STABLE_BEATS, STABLE_MAX_GAP


def frame_tick(frame):
    return frame['tick'] if isinstance(frame, dict) else frame.tick


def frame_humidity(frame):
    return frame['humidity'] if isinstance(frame, dict) else frame.humidity


def merge_frames(original, supplements=()):
    """Merge an original trace with its cache supplements into tick order.

    Supplements must already have been validated against tick collisions;
    this still refuses two observations claiming the same physical tick.
    """
    frames = [dict(frame) for frame in original['frames']]
    for supplement in supplements:
        frames.extend(dict(frame) for frame in supplement.get('frames', []))
    frames.sort(key=frame_tick)
    ticks = [frame_tick(frame) for frame in frames]
    if len(set(ticks)) != len(ticks):
        raise ValueError('merged trajectory contains two readings at one tick')
    return frames


def directed_legs(frames):
    """Split a trajectory into maximal same-direction travel legs.

    Flat transitions are skipped (they neither extend nor reset a leg).  A
    nonzero move opposite to the current leg opens a new leg with distance
    reset to that transition's travel.
    """
    legs = []
    current = None
    for previous, current_frame in zip(frames, frames[1:]):
        delta = frame_humidity(current_frame) - frame_humidity(previous)
        if delta == 0:
            continue
        direction = 'rising' if delta > 0 else 'falling'
        travel = abs(delta)
        if current is None or current['direction'] != direction:
            current = {
                'direction': direction,
                'distance': 0,
                'start_tick': frame_tick(previous),
                'end_tick': frame_tick(current_frame),
                'start_humidity': frame_humidity(previous),
                'end_humidity': frame_humidity(current_frame),
            }
            legs.append(current)
        current['distance'] += travel
        current['end_tick'] = frame_tick(current_frame)
        current['end_humidity'] = frame_humidity(current_frame)
    return legs


def motion_verdict(mounted, frames):
    """Check the final oriented leg against the mounted direction/runup."""
    required_direction = mounted['direction']
    required_distance = int(mounted.get('runup', 0))
    legs = directed_legs(frames)
    last = legs[-1] if legs else None
    passed = (
        last is not None
        and last['direction'] == required_direction
        and last['distance'] >= required_distance
    )
    return {
        'required_direction': required_direction,
        'required_distance': required_distance,
        'last_direction': last['direction'] if last else None,
        'last_distance': last['distance'] if last else 0,
        'last_leg': last,
        'passed': passed,
        'reason': None if passed else (
            'last directional leg is missing or does not follow the mounted '
            f"{required_direction} direction for {required_distance} grid units"
        ),
    }


def stable_verdict(goal, frames, required_beats=STABLE_BEATS, max_gap=STABLE_MAX_GAP):
    """Chain target-target adjacent pairs backward from the last frame."""
    if not frames:
        return {
            'goal': goal, 'required_beats': required_beats, 'max_pair_gap': max_gap,
            'covered_interval': None, 'duration': 0, 'edges': [],
            'target_samples': 0, 'passed': False,
            'reason': 'trace has no frames',
        }
    last_frame = frames[-1]
    if frame_humidity(last_frame) != goal:
        return {
            'goal': goal, 'required_beats': required_beats, 'max_pair_gap': max_gap,
            'covered_interval': None, 'duration': 0, 'edges': [],
            'target_samples': sum(frame_humidity(f) == goal for f in frames),
            'passed': False,
            'reason': 'last frame is not at the target humidity',
        }

    edges = []
    chain_start = len(frames) - 1
    index = len(frames) - 2
    while index >= 0:
        left = frames[index]
        right = frames[index + 1]
        gap = frame_tick(right) - frame_tick(left)
        if (frame_humidity(left) == goal and frame_humidity(right) == goal
                and 0 < gap <= max_gap):
            edges.append([frame_tick(left), frame_tick(right)])
            chain_start = index
            index -= 1
        else:
            # Coverage must be continuous all the way to the last frame;
            # the nearest broken edge terminates the evidenced suffix.
            break
    edges.reverse()
    start_tick = frame_tick(frames[chain_start])
    end_tick = frame_tick(last_frame)
    duration = end_tick - start_tick
    passed = duration >= required_beats
    reason = None if passed else (
        f'endpoint stable coverage is {duration} beats but {required_beats} '
        f'are required with adjacent target samples at gaps <= {max_gap}'
    )
    return {
        'goal': goal,
        'required_beats': required_beats,
        'max_pair_gap': max_gap,
        'covered_interval': [start_tick, end_tick],
        'duration': duration,
        'edges': edges,
        'target_samples': sum(frame_humidity(f) == goal for f in frames),
        'passed': passed,
        'reason': reason,
    }


def ticket_qualification(rack, mounted, trace, frames=None, supplements=()):
    """Run both gates over the effective trajectory; never raises itself."""
    if frames is None:
        frames = merge_frames(trace, supplements)
    job = rack.lookup(trace['job'])
    motion = motion_verdict(mounted, frames)
    stable = stable_verdict(job.goal, frames)
    reasons = [view['reason'] for view in (motion, stable) if not view['passed']]
    return {
        'passed': not reasons,
        'reasons': reasons,
        'motion': motion,
        'stable': stable,
        'frame_count': len(frames),
    }


def require_ticket_qualification(rack, mounted, trace, frames=None, supplements=()):
    verdict = ticket_qualification(rack, mounted, trace, frames, supplements)
    if not verdict['passed']:
        raise ValueError('ticket evidence rejected: ' + '; '.join(verdict['reasons']))
    return verdict
