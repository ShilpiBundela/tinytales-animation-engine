"""Deterministic periodic motion primitives in scene-relative units."""
import math

def pose(motion, seconds):
    phase = 2 * math.pi * seconds / motion.get("period", 2)
    wave = math.sin(phase)
    return (
        -motion.get("bounce", 0) * (1 - math.cos(phase)) / 2,
        1 + motion.get("breathing", 0) * wave,
        motion.get("rotation", 0) * wave,
    )

def blinking(motion, seconds):
    interval = motion.get("blink_interval", 4)
    duration = motion.get("blink_duration", 0.15)
    return seconds % interval >= interval - duration
