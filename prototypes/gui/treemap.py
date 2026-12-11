"""Squarified treemap layout (Bruls, Huizing, van Wijk). No Qt imports."""

Rect = tuple[float, float, float, float]


def layout(sizes: list[float], x: float, y: float, w: float, h: float) -> list[Rect]:
    """One rectangle per size, in input order, with area proportional to size."""
    rects: list[Rect] = [(x, y, 0.0, 0.0)] * len(sizes)
    total = sum(sizes)
    if total <= 0 or w <= 0 or h <= 0:
        return rects
    scale = w * h / total
    areas = sorted(((s * scale, i) for i, s in enumerate(sizes) if s > 0), reverse=True)
    start = 0
    while start < len(areas) and w > 0 and h > 0:
        side = min(w, h)
        # Grow a strip along the short side while its worst aspect ratio improves.
        end, strip, worst = start, 0.0, float("inf")
        while end < len(areas):
            grown = strip + areas[end][0]
            thickness = grown / side
            ratio = max(
                max(thickness / (a / thickness), (a / thickness) / thickness)
                for a in (areas[start][0], areas[end][0])
            )
            if ratio > worst:
                break
            strip, worst, end = grown, ratio, end + 1
        thickness = strip / side
        offset = 0.0
        for area, index in areas[start:end]:
            length = area / thickness
            if w >= h:
                rects[index] = (x, y + offset, thickness, length)
            else:
                rects[index] = (x + offset, y, length, thickness)
            offset += length
        if w >= h:
            x, w = x + thickness, w - thickness
        else:
            y, h = y + thickness, h - thickness
        start = end
    return rects
