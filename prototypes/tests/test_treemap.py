import itertools

import pytest

from gui.treemap import layout

SIZES = [120, 45, 32, 18, 15, 12, 8, 7, 3, 1, 1]


def test_areas_proportional():
    rects = layout(SIZES, 0, 0, 800, 500)
    scale = 800 * 500 / sum(SIZES)
    for size, (_, _, w, h) in zip(SIZES, rects):
        assert w * h == pytest.approx(size * scale, rel=0.001)


def test_inside_bounds_without_overlap():
    rects = layout(SIZES, 10, 20, 800, 500)
    for x, y, w, h in rects:
        assert x >= 10 - 1e-6 and y >= 20 - 1e-6
        assert x + w <= 810 + 1e-6 and y + h <= 520 + 1e-6
    for (ax, ay, aw, ah), (bx, by, bw, bh) in itertools.combinations(rects, 2):
        overlap_w = min(ax + aw, bx + bw) - max(ax, bx)
        overlap_h = min(ay + ah, by + bh) - max(ay, by)
        assert overlap_w <= 1e-6 or overlap_h <= 1e-6


def test_empty():
    assert layout([], 0, 0, 100, 100) == []


def test_zero_size_gets_no_area():
    rects = layout([5, 0, 5], 0, 0, 100, 100)
    assert rects[1][2] * rects[1][3] == 0
    assert rects[0][2] * rects[0][3] == pytest.approx(5000)
