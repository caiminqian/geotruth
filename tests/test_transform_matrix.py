"""变换矩阵审计测试（Round E）。

覆盖 rotation {0, 90, 180, 270, 45} x mirror {False, True} x 非对称点：
- check1._transform / check2._transform / check4._absolute_for_pad 逐值一致；
- 不变量：连续两次镜像 = 恒等、旋转 360° = 恒等、距离保持；
- Round NT 扩钉：负角/分数角/超 360° 角三模块一致、合成顺序
  （先镜像后旋转 != 先旋转后镜像）、原点退化与零平移。
  无缩放/剪切参数，不可表示；畸形 rotation/isMirror 的解析层
  计数披露在 test_check2.py 钉住。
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
        assert got == expected, (rot, mirror, got, expected)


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
            assert p2 == (x, y), (x, y, p1, p2)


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


def test_extended_rotations_agree_across_modules():
    """负角/分数角/超 360° 角：三模块逐值一致，且与解析式一致。"""
    for rot in (-90, -45, -0.5, 30, 123.4, 450, 720.5):
        for mirror in MIRRORS:
            for x, y in POINTS:
                a, b, c = _all_three(x, y, rot, mirror, *CENTER)
                assert a == b == c, (rot, mirror, x, y, a, b, c)
                lx = -x if mirror else x
                rad = math.radians(rot)
                expected = (CENTER[0] + lx * math.cos(rad) - y * math.sin(rad),
                            CENTER[1] + lx * math.sin(rad) + y * math.cos(rad))
                assert a == expected, (rot, mirror, x, y, a, expected)
    # 负角与等价正角一致（-90 == 270，浮点容差）。
    neg = c1_transform(3.0, 7.0, -90, False, *CENTER)
    pos = c1_transform(3.0, 7.0, 270, False, *CENTER)
    assert math.isclose(neg[0], pos[0], abs_tol=1e-9), (neg, pos)
    assert math.isclose(neg[1], pos[1], abs_tol=1e-9), (neg, pos)


def test_composition_order_is_mirror_then_rotate():
    """合成顺序钉死：先镜像（只翻 x）后旋转；反序结果不同。"""
    # (3,7) rot=90 mirror: 先镜像 (-3,7) 再旋转 (-7,-3) -> (93,-43)。
    got = c1_transform(3.0, 7.0, 90, True, *CENTER)
    assert got == (93.0, -43.0), got
    # 反序（先旋转后镜像 x）: (3,7)->(-7,3)->(7,3) -> (107,-37)，不同。
    rx, ry = c1_transform(3.0, 7.0, 90, False, 0.0, 0.0)
    reversed_order = (CENTER[0] - rx, CENTER[1] + ry)
    assert reversed_order == (107.0, -37.0), reversed_order
    assert got != reversed_order
    # 镜像+180 与单镜像的差：镜像后旋转 180 等于只翻 y。
    got180 = c1_transform(3.0, 7.0, 180, True, *CENTER)
    assert math.isclose(got180[0], 103.0, abs_tol=1e-9), got180
    assert math.isclose(got180[1], -47.0, abs_tol=1e-9), got180


def test_degenerate_origin_and_zero_translation():
    """退化形态：原点在任意旋转/镜像下只受平移；零平移不偏移。"""
    for rot in ROTATIONS + (-33.3, 999.0):
        for mirror in MIRRORS:
            a, b, c = _all_three(0.0, 0.0, rot, mirror, *CENTER)
            assert a == b == c == CENTER, (rot, mirror, a, b, c)
    assert c1_transform(3.0, 7.0, 0, False, 0.0, 0.0) == (3.0, 7.0)
    assert c2_transform(3.0, 7.0, 0, True, 0.0, 0.0) == (-3.0, 7.0)
    assert c4_transform(0.0, 0.0, 0, True, 3.0, 7.0) == (-3.0, 7.0)


if __name__ == "__main__":
    test_modules_agree_exactly_on_matrix()
    test_expected_values_for_asymmetric_point()
    test_mirror_twice_is_identity()
    test_rotation_360_is_identity()
    test_distance_preservation()
    test_extended_rotations_agree_across_modules()
    test_composition_order_is_mirror_then_rotate()
    test_degenerate_origin_and_zero_translation()
    print("8 transform-matrix tests passed")
