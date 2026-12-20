"""变换矩阵审计测试（Round E）。

覆盖 rotation {0, 90, 180, 270, 45} x mirror {False, True} x 非对称点：
- check1._transform / check2._transform / check4._absolute_for_pad 逐值一致；
- 不变量：连续两次镜像 = 恒等、旋转 360° = 恒等、距离保持；
- 约定标注：只有 rotation 0/180（非镜像）有 Demo fixture 实测证据；
  mirror、90/270/45 均为约定实现（convention-only），不是 fixture 已验证事实。
运行：PYTHONPATH=src python3 tests/test_transform_matrix.py 或 pytest。
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check1 import _transform as c1_transform
from geotruth.check2 import _transform as c2_transform
from geotruth.check4 import _absolute_for_pad as c4_transform

ROTATIONS = (0, 90, 180, 270, 45)
MIRRORS = (False, True)
POINTS = ((3.0, 7.0), (-11.5, 4.25), (2.5, -9.75))
CENTER = (100.0, -40.0)


def _all_three(x, y, rot, mirror, cx, cy):
    return (
        c1_transform(x, y, rot, mirror, cx, cy),
        c2_transform(x, y, rot, mirror, cx, cy),
        c4_transform(cx, cy, rot, mirror, x, y),
    )


def test_modules_agree_exactly_on_matrix():
    """5 旋转 x 2 镜像 x 3 非对称点：三个模块输出逐值相同。"""
    for rot in ROTATIONS:
        for mirror in MIRRORS:
            for x, y in POINTS:
                a, b, c = _all_three(x, y, rot, mirror, *CENTER)
                assert a == b == c, (rot, mirror, x, y, a, b, c)


def test_expected_values_for_asymmetric_point():
    """非对称点 (3,7) 的显式期望值（mirror 约定为只翻转 x，再旋转、平移）。"""
    cases = [
        # rotation=0, no mirror: (100+3, -40+7)
        (0, False, (103.0, -33.0)),
        # rotation=0, mirror: x -> -3
        (0, True, (97.0, -33.0)),
        # rotation=90: (x,y) -> (-y, x) (convention-only)
        (90, False, (93.0, -37.0)),
        # rotation=90 + mirror: (-x,y) -> (-y,-x) (convention-only)
        (90, True, (93.0, -43.0)),
        # rotation=180: (x,y) -> (-x,-y) (fixture-evidenced at Demo R1/D1)
        (180, False, (97.0, -47.0)),
    ]
    for rot, mirror, expected in cases:
        got = c1_transform(3.0, 7.0, rot, mirror, *CENTER)
        assert math.isclose(got[0], expected[0], abs_tol=1e-9), (rot, mirror, got)
        assert math.isclose(got[1], expected[1], abs_tol=1e-9), (rot, mirror, got)


def test_mirror_twice_is_identity():
    """连续两次镜像（在旋转 0 的局部坐标上）回到原点。"""
    for fn, swap in ((c1_transform, False), (c2_transform, False),
                     (c4_transform, True)):
        for x, y in POINTS:
            if swap:
                p1 = fn(0.0, 0.0, 0, True, x, y)
                p2 = fn(0.0, 0.0, 0, True, p1[0], p1[1])
            else:
                p1 = fn(x, y, 0, True, 0.0, 0.0)
                p2 = fn(p1[0], p1[1], 0, True, 0.0, 0.0)
            assert math.isclose(p2[0], x, abs_tol=1e-9), (x, y, p1, p2)
            assert math.isclose(p2[1], y, abs_tol=1e-9), (x, y, p1, p2)


def test_rotation_360_is_identity():
    """旋转 360° 与旋转 0° 等价（浮点容差 1e-9）。"""
    for fn, swap in ((c1_transform, False), (c2_transform, False),
                     (c4_transform, True)):
        for mirror in MIRRORS:
            for x, y in POINTS:
                if swap:
                    p0 = fn(*CENTER, 0, mirror, x, y)
                    p360 = fn(*CENTER, 360, mirror, x, y)
                else:
                    p0 = fn(x, y, 0, mirror, *CENTER)
                    p360 = fn(x, y, 360, mirror, *CENTER)
                assert math.isclose(p0[0], p360[0], abs_tol=1e-9), (p0, p360)
                assert math.isclose(p0[1], p360[1], abs_tol=1e-9), (p0, p360)


def test_distance_preservation():
    """任意镜像/旋转组合保持两点间欧氏距离。"""
    for rot in ROTATIONS:
        for mirror in MIRRORS:
            for i in range(len(POINTS)):
                for j in range(i + 1, len(POINTS)):
                    x1, y1 = POINTS[i]
                    x2, y2 = POINTS[j]
                    d0 = math.hypot(x2 - x1, y2 - y1)
                    a = c1_transform(x1, y1, rot, mirror, *CENTER)
                    b = c1_transform(x2, y2, rot, mirror, *CENTER)
                    d1 = math.hypot(b[0] - a[0], b[1] - a[1])
                    assert math.isclose(d0, d1, rel_tol=1e-9, abs_tol=1e-9), (
                        rot, mirror, i, j, d0, d1)


if __name__ == "__main__":
    test_modules_agree_exactly_on_matrix()
    test_expected_values_for_asymmetric_point()
    test_mirror_twice_is_identity()
    test_rotation_360_is_identity()
    test_distance_preservation()
    print("5 transform-matrix tests passed")
