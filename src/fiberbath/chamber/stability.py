"""Compatibility entry point for trajectory stability and motion gates."""
from .qualify import (
    directed_legs,
    frame_humidity,
    frame_tick,
    merge_frames,
    motion_verdict,
    stable_verdict,
    ticket_qualification,
    require_ticket_qualification,
)

__all__ = [
    'directed_legs', 'frame_humidity', 'frame_tick', 'merge_frames',
    'motion_verdict', 'stable_verdict', 'ticket_qualification',
    'require_ticket_qualification',
]
