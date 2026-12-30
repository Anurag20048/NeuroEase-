"""Zero-order Sugeno inference for visual interaction tuning."""
from dataclasses import dataclass


def ramp(value, start, end):
    return min(1., max(0., (value - start) / (end - start)))


@dataclass(frozen=True)
class VisualTuning:
    smoothing: float
    dwell_scale: float
    gesture_hold: float
    gesture_threshold: float
    reliability: float


def infer_visual(luminance, processing_ms, movement):
    """Infer reliability from measured light, freshness and normalized cursor speed."""
    illuminated = ramp(luminance, 32, 104)
    fast = 1 - ramp(processing_ms, 35, 155)
    steady = 1 - ramp(movement, .015, .12)
    rules = (
        (min(illuminated, fast, steady), 1.0),
        (min(illuminated, fast, 1 - steady), .65),
        (max(1 - illuminated, 1 - fast), .20),
    )
    total = sum(weight for weight, _ in rules)
    quality = sum(weight * output for weight, output in rules) / total
    return VisualTuning(
        smoothing=.18 + .19 * quality,
        dwell_scale=1.35 - .35 * quality,
        gesture_hold=.16 + .16 * (1 - quality),
        gesture_threshold=.24 + .06 * quality,
        reliability=quality,
    )


def infer_action_quality(confidence, quality):
    """Sugeno fusion: confidence and measured environmental quality, not a probability."""
    high=ramp(confidence,.55,.9)
    usable=ramp(quality,.2,.75)
    rules=((min(high,usable),.95),
           (min(high,1-usable),.65),
           (min(1-high,usable),.55),
           (min(1-high,1-usable),.20))
    total=sum(w for w,_ in rules)
    return sum(w*v for w,v in rules)/total if total else 0.
