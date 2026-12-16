"""Frame projection; millisecond narrative durations remain authoritative."""
from fractions import Fraction
from decimal import Decimal, ROUND_HALF_UP

def rate(fps):
    common = {"23.976": Fraction(24000,1001), "29.97": Fraction(30000,1001), "59.94": Fraction(60000,1001)}
    return common.get(str(float(fps)), Fraction(str(fps)))

def boundaries(project, include_audio=True):
    fps = rate(project.fps)
    elapsed = Decimal(0)
    result = []
    for b in project.boards:
        duration = max(b.duration_ms, b.audio_duration_ms) if include_audio else b.duration_ms
        start = int((elapsed * Decimal(fps.numerator) / Decimal(fps.denominator) / 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP)) + 1
        elapsed += Decimal(str(duration))
        end = int((elapsed * Decimal(fps.numerator) / Decimal(fps.denominator) / 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP)) + 1
        result.append((b.id, start, end))
    return result

