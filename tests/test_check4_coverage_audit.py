"""Round NA：check4 arc / pour / irregular 覆盖审计（特征化测试）。

本文件只固化 check4 的**当前实际行为**，不要求修复。每条用例在注释中标明
「缺口」（应有行为与实际行为不一致）或「正确覆盖」（实际行为符合声明口径）。
check4 的声明口径见 src/geotruth/check4.py 模块 docstring 与报告 not_covered：
G02/G03 圆弧不按曲线重建、FILL/POUR 不折长条、异形 pad 不按 outline 比较。
审计问题是：这些未覆盖项在解析层到底是「干净地跳过」，还是「被误读成别的
几何」（误读会污染 counts/bbox，甚至产生假 finding 或掩盖真 finding）。

运行：python -m pytest tests/test_check4_coverage_audit.py -q
"""

import json
import math
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check4 import (
    ArcPourProbe,
    DrawnTrackSegment,
    GerberLayer,
    PadSource,
    PcbModel,
    PourSource,
    TrackSource,
    check_production,
    load_pcb,
    parse_gerber,
    _gerber_arc_region_metrics,
    _gerber_multi_ring_arc_region_metrics,
    _match_pad_endpoints,
    _match_pour_regions,
    _parse_source_arc_pour_probe,
    _match_track_segments,
    _match_via_points,
    _top_layer_summary,
)


PRODUCTION = Path(__file__).parent / "fixtures" / "production"
PCB = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"

HEADER = (
    "G04 Layer: TopLayer*\n"
    "%FSLAX45Y45*%\n"
    "%MOMM*%\n"
    "%ADD10R,0.8X0.8*%\n"
    "%ADD13C,0.254*%\n"
)


def _layer(body: str):
    return parse_gerber(HEADER + body, "probe.gtl")


def _mutated_result(transform, members=("Gerber_TopLayer.GTL",)) -> dict:
    """复制真实生产包、改写指定 Gerber 层（默认顶层）后跑完整 check4。"""
    pack = Path(tempfile.mkdtemp(prefix="geotruth-na-")) / "production"
    shutil.copytree(PRODUCTION, pack)
    try:
        archive_path = pack / "Gerber_cli-demo.zip"
        with zipfile.ZipFile(archive_path) as source:
            entries = [(info, source.read(info.filename))
                       for info in source.infolist()]
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as target:
            for info, data in entries:
                if info.filename in members:
                    data = transform(data.decode("latin-1")).encode("latin-1")
                target.writestr(info, data)
        return check_production(pack, PCB)
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


# ---------------------------------------------------------------------------
# arc（G02/G03）
# ---------------------------------------------------------------------------

def test_arc_track_bbox_includes_bulge():
    # 已修复 bbox 隆起（Round NE，NA §4.4）：半圆弧 (0,0)->(2,0)
    # 圆心 (1,0)，G03 逆时针自西点经南侧到东点，隆起 y=-1 并入
    # bbox（ND §4 写 ymax->1 是方向笔误：北侧隆起对应 G02 顺时针，
    # 见下方 pad 区段 G02 用例 ymax=1）。track_segments 仍只记
    # 一条弦段，counts/findings 口径不变，弧几何本身仍不对账。
    layer = _layer(
        "G04 Track Start*\nG54D13*\n"
        "G01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\n"
        "G04 Track End*\nM02*\n"
    )
    assert layer.track_segments == (((0.0, 0.0), (2.0, 0.0)),)
    assert _top_layer_summary(layer)["bbox_mm"] == [0.0, -1.0, 2.0, 0.0]
    assert _top_layer_summary(layer)["counts"]["track_segments"] == 1


def test_arc_in_pad_section_endpoints_only():
    # Pad 区段内的弧端点行为不变（Round NE）：仍只贡献首尾两端点
    # 作焊盘中心候选，弧形本身不进入对账，端点恰与焊盘中心重合
    # 时弧形焊盘仍会被判 matched；仅 bbox 并入隆起——G02 顺时针
    # 自西点经北侧到东点，ymax=1。
    layer = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D02*\n"
        "G02X200000Y0I100000J0D01*\n"
        "G04 Pad End*\nM02*\n"
    )
    assert layer.pad_endpoints == [(0.0, 0.0), (2.0, 0.0)]
    assert _top_layer_summary(layer)["bbox_mm"] == [0.0, 0.0, 2.0, 1.0]


def test_injected_arc_track_produces_no_finding():
    # 缺口（端到端）：往真实生产包顶层注入一条远离板区的弧走线，
    # track_segments 9->10、bbox 扩到 (90,90)，但 findings 仍为 0——
    # 走线几何（直线或弧）从不与源工程对账，只计数。Round NE 后
    # bbox 另含弧隆起：起点 (4.49834,-6.604)、圆心偏移 (1,0)，
    # G03 逆时针扫掠经南侧，ymin 由弦口径 -6.604 扩到 -7.604。
    result = _mutated_result(
        lambda t: t.replace(
            "G04 Track End*",
            "G03X9000000Y9000000I100000J0D01*\nG04 Track End*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["counts"]["track_segments"] == 10
    assert result["top_layer"]["bbox_mm"] == [0.254, -7.604, 90.0, 90.0]
    # Round NJ 翻转披露断言：弧段不报 EXTRA，但 track_comparison
    # 与 not_covered 动态计数披露，不再无痕（源弧走线形态未钉，
    # 不猜对应关系）。
    assert result["track_comparison"]["arc_track_segment_count"] == 1
    assert result["track_comparison"]["extra_count"] == 0
    assert any("1 条弧走线段" in line for line in result["not_covered"])


def test_arc_bbox_edge_cases():
    # Round NE 边界钉住：起点=终点整圆、缺 I/J、modal 单轴弧行、
    # modal 插补模式延续；无法采样时退回弦近似，不猜测。
    def track_bbox(body: str):
        layer = _layer(
            "G04 Track Start*\nG54D13*\n" + body
            + "G04 Track End*\nM02*\n"
        )
        return layer, _top_layer_summary(layer)["bbox_mm"]

    # 整圆：起点=终点 (0,0)、圆心 (1,0)，G03 整圈扫掠，
    # bbox 为整圆外接框，弦段计数仍为 1。
    layer, bbox = track_bbox(
        "G01X0Y0D02*\nG03X0Y0I100000J0D01*\n"
    )
    assert layer.track_segments == (((0.0, 0.0), (0.0, 0.0)),)
    assert bbox == [0.0, -1.0, 2.0, 1.0]
    # 缺 I/J（两者都缺、只给 I、I=J=0 半径为零）一律退回弦：
    # bbox 与修复前逐字相同，不按缺省 0 猜圆心。
    for arc_line in (
        "G03X200000Y0D01*\n",
        "G03X200000Y0I100000D01*\n",
        "G03X200000Y0J0D01*\n",
        "G03X200000Y0I0J0D01*\n",
    ):
        _, bbox = track_bbox("G01X0Y0D02*\n" + arc_line)
        assert bbox == [0.0, 0.0, 2.0, 0.0], arc_line
    # modal 单轴弧行：省略轴继承上一坐标，终点补全后正常采样。
    # 只给 X：(0,0)->(2,0) G03 半圆隆起 y=-1。
    _, bbox = track_bbox(
        "G01X0Y0D02*\nG03X200000I100000J0D01*\n"
    )
    assert bbox == [0.0, -1.0, 2.0, 0.0]
    # 只给 Y：(0,0)->(0,2)、圆心 (0,1)，G03 逆时针经东侧，
    # 隆起 x=+1。
    layer, bbox = track_bbox(
        "G01X0Y0D02*\nG03Y200000I0J100000D01*\n"
    )
    assert layer.track_segments == (((0.0, 0.0), (0.0, 2.0)),)
    assert bbox == [0.0, 0.0, 1.0, 2.0]
    # modal 插补：G03 后省略 G 码的 D01 行仍是弧（圆心偏移
    # 逐行给出），G01 后恢复直线不再采样。
    _, bbox = track_bbox(
        "G01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\n"
        "X400000Y0I100000J0D01*\n"
    )
    assert bbox == [0.0, -1.0, 4.0, 0.0]
    # G01 恢复直线后即使带 I/J 也不采样：(2,0)->(2,2) 若误按
    # G03 采样隆起 x=3，正确口径 xmax=2。
    _, bbox = track_bbox(
        "G01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\n"
        "G01X200000Y200000I0J100000D01*\n"
    )
    assert bbox == [0.0, -1.0, 2.0, 2.0]


# ---------------------------------------------------------------------------
# pour / region（G36/G37、Polygon Model）
# ---------------------------------------------------------------------------

def test_standalone_pour_region_is_counted_not_silently_dropped():
    # 已修复静默性（Round NC，NA §4.2）+ Round NI 面积对账：
    # 无区段注释的 G36/G37 浇铜多边形 (0,0)-(5,5) counts 全 0、
    # bbox 为 None（口径不变），region 显式计数、环集捕获；源工程
    # 无浇铜时端到端动态披露未匹配 region，不报 finding（源 POUR
    # 为意图外框、Gerber region 为最终铜皮，面积差不可证明错误）。
    layer = _layer(
        "G36*\n"
        "G01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y500000D01*\nG01X0Y0D01*\n"
        "G37*\nM02*\n"
    )
    summary = _top_layer_summary(layer)
    assert summary["counts"] == {
        "pad_strokes": 0, "pad_endpoints": 0,
        "via_points": 0, "track_segments": 0,
    }
    assert summary["bbox_mm"] is None
    assert layer.region_count == 1
    assert summary["unreconciled_counts"] == {"regions": 1}
    assert layer.regions[0].rings == (
        ((0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0), (0.0, 0.0)),
    )
    # 端到端：注入浇铜后 findings 仍为 0，但报告动态披露本包含
    # region 且 pour_comparison 记 1 条未匹配 Gerber region。
    result = _mutated_result(
        lambda t: t.replace(
            "M02*",
            "G36*\nG01X0Y0D02*\nG01X9000000Y0D01*\n"
            "G01X9000000Y9000000D01*\nG01X0Y0D01*\nG37*\nM02*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["unreconciled_counts"] == {"regions": 1}
    assert result["pour_comparison"]["unmatched_gerber_region_count"] == 1
    assert result["pour_comparison"]["source_pour_count"] == 0
    assert any("1 个 pour region" in line for line in result["not_covered"])
    assert "1 pour region(s)" in result["coverage"][
        "gerber_unreconciled_primitives"
    ]


def test_polygon_model_pour_is_counted_and_captured():
    # Round NI 翻转：EasyEDA 风格的 Polygon Model 区段 region 被
    # 计数并捕获环集（section="polygon"），counts/bbox 口径不变。
    layer = _layer(
        "G04 Polygon Model Start*\nG36*\n"
        "G01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y0D01*\nG37*\n"
        "G04 Polygon Model End*\nM02*\n"
    )
    summary = _top_layer_summary(layer)
    assert summary["counts"]["track_segments"] == 0
    assert summary["counts"]["pad_strokes"] == 0
    assert summary["bbox_mm"] is None
    assert layer.region_count == 1
    assert layer.regions[0].section == "polygon"
    assert layer.regions[0].rings[0][1] == (5.0, 0.0)


def test_region_inside_track_section_is_misread_as_tracks():
    # 缺口（误读，比静默丢弃更差）：若 region 出现在 Track 区段内
    # （导出器区段划分不同即可发生），多边形边被记成 3 条 track_segments，
    # 污染走线计数与 bbox，且与真走线不可区分。
    layer = _layer(
        "G04 Track Start*\nG54D13*\nG36*\n"
        "G01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y0D01*\nG37*\n"
        "G04 Track End*\nM02*\n"
    )
    assert layer.track_segments == (
        ((0.0, 0.0), (5.0, 0.0)),
        ((5.0, 0.0), (5.0, 5.0)),
        ((5.0, 5.0), (0.0, 0.0)),
    )
    # Round NI：环集同时捕获（section="track"），面积对账可判；
    # legacy track_segments 误读口径保留不变（改它须改精确基线）。
    assert layer.regions[0].section == "track"
    assert layer.regions[0].rings == (
        ((0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 0.0)),
    )


def test_injected_pour_region_disclosed_unmatched_no_finding():
    # Round NI 翻转（端到端）：往真实生产包注入 90x90mm 浇铜
    # region，counts/bbox/findings 与基线逐项相同（不报 finding：
    # 面积差不可证明错误），但 pour_comparison 动态披露 1 条
    # 未匹配 Gerber region 并给 reason，不再不可见。
    result = _mutated_result(
        lambda t: t.replace(
            "M02*",
            "G36*\nG01X0Y0D02*\nG01X9000000Y0D01*\n"
            "G01X9000000Y9000000D01*\nG01X0Y0D01*\nG37*\nM02*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["counts"] == {
        "pad_strokes": 2, "pad_endpoints": 4,
        "via_points": 1, "track_segments": 9,
    }
    assert result["top_layer"]["bbox_mm"] == [0.254, -6.604, 6.35, -4.699]
    assert result["pour_comparison"]["unmatched_gerber_region_count"] == 1
    assert "final copper" in result["pour_comparison"]["reason"]


def _pour_model(ring=((0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0))):
    return PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        pours=[PourSource("1", "GND", "POUR", ring)],
    )


def _region_layer(body: str):
    return _layer(body + "M02*\n")


def test_pour_region_exact_match_no_disclosure():
    # Round NI：源浇铜 5x5 与 Gerber region 逐点精确对应（环序
    # 方向相反亦可，面积/周长/质心口径）→ 匹配静默、无披露键。
    layer = _region_layer(
        "G36*\nG01X0Y0D02*\nG01X0Y500000D01*\nG01X500000Y500000D01*\n"
        "G01X500000Y0D01*\nG01X0Y0D01*\nG37*\n"
    )
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes is None
    # 基线 fixture 源侧无浇铜（PCB 文档无 POUR，FILL/POLY 只在
    # FOOTPRINT/SYMBOL 文档），钉住零差 schema 不变的前提。
    model = load_pcb(PCB)
    assert model.pours == []
    assert model.pour_uncovered_count == 0


def test_pour_region_area_change_disclosed_not_finding():
    # Round NI：同质心面积 25→30mm²（宽 5→6）超边界带容差 →
    # area_perimeter_mismatch 计数披露并给 reason，不报 finding
    # （避让挖空 legitimately 改变最终铜皮面积）。
    layer = _region_layer(
        "G36*\nG01X-50000Y0D02*\nG01X550000Y0D01*\n"
        "G01X550000Y500000D01*\nG01X-50000Y500000D01*\n"
        "G01X-50000Y0D01*\nG37*\n"
    )
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["area_perimeter_mismatch_count"] == 1
    assert notes["matched_count"] == 0
    assert "not findings" in notes["reason"]


def test_clear_polarity_region_not_counted_as_pour():
    # Round NI：%LPC% clear region 是挖空不是浇铜——不入环集、
    # gerber_region_count 为 0，单独计数披露；源浇铜因此未匹配。
    layer = _region_layer(
        "%LPC*%\nG36*\nG01X0Y0D02*\nG01X500000Y0D01*\n"
        "G01X500000Y500000D01*\nG01X0Y500000D01*\nG01X0Y0D01*\n"
        "G37*\n%LPD*%\n"
    )
    assert layer.regions == ()
    assert layer.clear_region_count == 1
    assert layer.region_count == 1
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["gerber_region_count"] == 0
    assert notes["clear_region_count"] == 1
    assert notes["unmatched_source_pour_count"] == 1


def test_multi_ring_region_downgraded_uncovered():
    # Round NI：一个 G36 内两环（外框+挖空）语义不可判，不按
    # 净面积猜——multi_ring 计数降级，源浇铜未匹配披露。
    layer = _region_layer(
        "G36*\n"
        "G01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y500000D01*\nG01X0Y0D01*\n"
        "G01X100000Y100000D02*\nG01X400000Y100000D01*\n"
        "G01X400000Y400000D01*\nG01X100000Y400000D01*\n"
        "G01X100000Y100000D01*\n"
        "G37*\n"
    )
    assert len(layer.regions[0].rings) == 2
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["multi_ring_region_count"] == 1
    assert notes["matched_count"] == 0
    assert notes["unmatched_source_pour_count"] == 1


# ---------------------------------------------------------------------------
# irregular pad / 多点 stroke
# ---------------------------------------------------------------------------

def test_closed_irregular_pad_outline_is_counted_uncovered():
    # 已降级（Round ND，NA S1-1）：闭合五边形异形焊盘轮廓在 Pad
    # 区段内不再取首尾角点 (0,0) 作焊盘中心候选，整条 stroke 计入
    # outline 未覆盖计数并披露；轮廓几何本身仍不对账。
    layer = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D02*\nG01X100000Y0D01*\nG01X150000Y80000D01*\n"
        "G01X50000Y120000D01*\nG01X-50000Y80000D01*\nG01X0Y0D01*\n"
        "G04 Pad End*\nM02*\n"
    )
    assert layer.pad_endpoints == []
    assert layer.outline_stroke_count == 1
    summary = _top_layer_summary(layer)
    assert summary["counts"]["pad_strokes"] == 1
    assert summary["counts"]["pad_endpoints"] == 0
    assert summary["bbox_mm"] is None
    assert summary["unreconciled_counts"] == {"outline_strokes": 1}
    # 边界：2 点首尾重合（退化闭合）同样降级；单点 flash 与正常
    # 两点开放 stroke（当前语料形态）行为不变。
    degenerate = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D02*\nG01X0Y0D01*\nG04 Pad End*\nM02*\n"
    )
    assert degenerate.pad_endpoints == []
    assert degenerate.outline_stroke_count == 1
    normal = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D03*\nG01X200000Y0D03*\nG04 Pad End*\nM02*\n"
    )
    assert normal.pad_endpoints == [(0.0, 0.0), (2.0, 0.0)]
    assert normal.outline_stroke_count == 0
    assert "unreconciled_counts" not in _top_layer_summary(normal)


def test_multi_point_pad_stroke_is_counted_uncovered():
    # 已降级（Round ND，NA S2-10）：3 点开放 pad stroke 不再只取
    # 两端点参与对账（中间点 (1, 0.5) 原被静默丢弃），整条计入
    # outline 未覆盖计数；多焊脚/异形 pad 几何仍不对账。
    layer = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D03*\nG01X100000Y50000D03*\nG01X200000Y0D03*\n"
        "G04 Pad End*\nM02*\n"
    )
    assert layer.pad_endpoints == []
    assert layer.outline_stroke_count == 1
    assert _top_layer_summary(layer)["unreconciled_counts"] == {
        "outline_strokes": 1,
    }


def test_irregular_closed_pad_is_disclosed_uncovered():
    # 已降级披露（Round ND，NA S1-1）：把 D1 的两焊盘 flash 换成
    # 一条闭合三角轮廓（首顶点恰在 D1 pad2 中心）。轮廓角点不再
    # 冒充 pad2 中心，D1 两焊盘均无候选、报 2 条 MISSING（修复前
    # 角点偶然命中 pad2、只报 1 条）；但 pad_comparison 计数与
    # coverage/not_covered 动态文案明说本包含 1 条 outline stroke
    # 未对账，MISSING 须结合该披露解读，不再是无痕迹的假阳性。
    # MISSING 本身未被抑制——outline 可能覆盖哪些源焊盘无法判定。
    def irregular(text: str) -> str:
        return text.replace(
            "G54D10*\nG01X449956Y-582807D03*\nG01X599968Y-582807D03*",
            "G54D10*\nG01X449956Y-582807D02*\nG01X499956Y-582807D01*\n"
            "G01X549956Y-532807D01*\nG01X449956Y-582807D01*",
        )

    result = _mutated_result(irregular)
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds == ["GERBER_PAD_MISSING", "GERBER_PAD_MISSING"]
    assert result["summary"]["gerber_pad_missing"] == 2
    assert result["summary"]["gerber_pad_extra"] == 0
    assert result["pad_comparison"]["outline_strokes_uncovered"] == 1
    assert result["pad_comparison"]["pad_endpoint_count"] == 2
    assert result["pad_comparison"]["candidate_count"] == 2
    assert result["top_layer"]["unreconciled_counts"] == {
        "outline_strokes": 1,
    }
    assert any(
        "1 条闭合/多点 pad outline stroke" in line
        for line in result["not_covered"]
    )
    assert "1 closed/multi-point pad outline stroke(s)" in result[
        "coverage"
    ]["gerber_unreconciled_primitives"]


# ---------------------------------------------------------------------------
# 相邻几何缺口（审计中顺带实证）
# ---------------------------------------------------------------------------

def test_modal_coordinate_lines_inherit_unchanged_axis():
    # 已修复（Round NB，NA §4.1）：Gerber 允许省略未变轴（modal 坐标）。
    # 只带 X 或只带 Y 的行用另一轴的上一值补全，
    # (0,0)->(1,0)->(1,1)->(2,1) 折线完整保留，不再塌缩为
    # 一条 (0,0)->(2,1) 斜线。修复前本用例断言的正是塌缩行为。
    layer = _layer(
        "G04 Track Start*\nG54D13*\n"
        "G01X0Y0D02*\n"
        "G01X100000D01*\n"
        "G01Y100000D01*\n"
        "G01X200000Y100000D01*\n"
        "G04 Track End*\nM02*\n"
    )
    assert layer.track_segments == (
        ((0.0, 0.0), (1.0, 0.0)),
        ((1.0, 0.0), (1.0, 1.0)),
        ((1.0, 1.0), (2.0, 1.0)),
    )
    # Pad 区段同理：单轴行补全后 3 点 stroke 完整解析（Round ND 后
    # 多点 pad stroke 降级为 outline 未覆盖计数，端点不作候选）。
    pad_layer = _layer(
        "G04 Pad Start*\nG54D10*\n"
        "G01X0Y0D02*\n"
        "G01X200000D01*\n"
        "G01Y100000D01*\n"
        "G04 Pad End*\nM02*\n"
    )
    assert pad_layer.pad_strokes[0].n == 3
    assert pad_layer.pad_endpoints == []
    assert pad_layer.outline_stroke_count == 1


def test_clear_polarity_pad_is_excluded_and_counted():
    # 已修复（Round NC，NA S1-4）：%LPC*% 清除极性（浇铜挖空/keepout
    # 常用）的 flash 不再记为 pad 端点候选，消除假 GERBER_PAD_EXTRA；
    # clear 图元被显式计数披露。修复前本用例断言的正是误读行为。
    layer = _layer(
        "G04 Pad Start*\n%LPC*%\nG54D10*\n"
        "G01X300000Y300000D03*\n%LPD*%\n"
        "G04 Pad End*\nM02*\n"
    )
    assert layer.pad_endpoints == []
    assert layer.clear_primitive_count == 1
    assert _top_layer_summary(layer)["unreconciled_counts"] == {
        "clear_primitives": 1,
    }
    # 端到端：往真实生产包 Pad 区段注入远离板区的 clear flash，
    # 不产生假 EXTRA，报告动态披露 clear 图元数。
    result = _mutated_result(
        lambda t: t.replace(
            "G04 Pad End*",
            "%LPC*%\nG54D10*\nG01X9000000Y9000000D03*\n%LPD*%\n"
            "G04 Pad End*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["summary"]["gerber_pad_extra"] == 0
    assert result["top_layer"]["unreconciled_counts"] == {
        "clear_primitives": 1,
    }
    assert any(
        "1 个 clear 极性图元" in line for line in result["not_covered"]
    )


def test_step_repeat_expanded_into_pad_endpoints():
    # Round NC/NO 计数披露 + Round NP 展开：闭合、格式良好、
    # 非嵌套块把块内 pad flash 端点按 X/Y/I/J 网格展开为实例
    # 端点候选（原点实例即基础端点，只加 3 个非原点实例）。
    # I/J 无小数点时按 FS 小数位解码（HEADER 5 位，100000 ->
    # 1.0mm）。
    layer = _layer(
        "%SRX2Y2I100000J100000*%\n"
        "G04 Pad Start*\nG54D10*\nG01X0Y0D03*\nG04 Pad End*\n"
        "%SR*%\nM02*\n"
    )
    assert sorted(layer.pad_endpoints) == [
        (0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0),
    ]
    assert layer.step_repeat_block_count == 1
    assert layer.step_repeat_instance_count == 4
    assert layer.step_repeat_malformed_block_count == 0
    assert layer.step_repeat_pitches_mm == ((1.0, 1.0),)
    assert len(layer.step_repeat_expanded_endpoints) == 3
    assert layer.step_repeat_expansion_downgraded_block_count == 0
    summary = _top_layer_summary(layer)
    assert summary["unreconciled_counts"] == {
        "step_repeat_blocks": 1,
        "step_repeat_instances": 4,
        "step_repeat_expanded_endpoints": 3,
    }
    assert summary["step_repeat_pitch_mm"] == {
        "min_i": 1.0, "max_i": 1.0, "min_j": 1.0, "max_j": 1.0,
    }


def test_step_repeat_multi_block_instances_and_pitch():
    # Round NO：多个格式良好块实例数求和、pitch 取 min/max；
    # 单重复轴步距可为 0（不校验），带小数点的 I/J 按当前单位
    # 十进制读，inch 单位换算 mm。端到端注入真实包（Round NP
    # 翻转）：整段 pad 被 SR 包住时 4 个基础端点展开出 20 个
    # 非原点实例端点，源焊盘只有原点 4 个，故 missing 仍 0、
    # extra 20；coverage/not_covered 同步动态披露展开数。
    layer = _layer(
        "%SRX3Y1I200000J0*%\n%SR*%\n"
        "%SRX1Y4I0J50000*%\n%SR*%\nM02*\n"
    )
    assert layer.step_repeat_block_count == 2
    assert layer.step_repeat_instance_count == 7
    assert layer.step_repeat_pitches_mm == ((2.0, 0.0), (0.0, 0.5))
    assert _top_layer_summary(layer)["step_repeat_pitch_mm"] == {
        "min_i": 0.0, "max_i": 2.0, "min_j": 0.0, "max_j": 0.5,
    }
    inch = parse_gerber(
        "%FSLAX24Y24*%\n%MOIN*%\n"
        "%SRX2Y3I1.0J0.5*%\n%SR*%\nM02*\n",
        "probe.gtl",
    )
    assert inch.step_repeat_instance_count == 6
    assert inch.step_repeat_pitches_mm == ((25.4, 12.7),)
    result = _mutated_result(
        lambda t: t.replace(
            "G04 Pad Start*",
            "%SRX2Y3I100000J200000*%\nG04 Pad Start*",
        ).replace("G04 Pad End*", "G04 Pad End*\n%SR*%")
    )
    assert result["summary"]["total_findings"] == 20
    assert result["summary"]["gerber_pad_missing"] == 0
    assert result["summary"]["gerber_pad_extra"] == 20
    assert result["pad_comparison"]["candidate_count"] == 24
    assert result["top_layer"]["unreconciled_counts"] == {
        "step_repeat_blocks": 1,
        "step_repeat_instances": 6,
        "step_repeat_expanded_endpoints": 20,
    }
    assert result["top_layer"]["step_repeat_pitch_mm"] == {
        "min_i": 1.0, "max_i": 1.0, "min_j": 2.0, "max_j": 2.0,
    }
    assert any(
        "共 6 个实例" in line and "pitch I 1..1 mm" in line
        for line in result["not_covered"]
    )
    assert "6 instance(s) total" in result["coverage"][
        "gerber_unreconciled_primitives"
    ]


def test_step_repeat_malformed_blocks_counted_only():
    # Round NO 降级不猜：缺字段、X/Y<1、重复轴步距非正、EOF
    # 未闭合、嵌套（内外层一并）、孤立 %SR*% 只计 malformed，
    # 不披露实例/pitch；既有 step_repeat_blocks 计数口径不变
    # （每个带参数开启行计 1，孤立结束标记不计块数）。
    layer = _layer(
        "%SRX2Y2*%\n%SR*%\n"
        "%SRX0Y2I100000J100000*%\n%SR*%\n"
        "%SRX2Y2I0J100000*%\n%SR*%\n"
        "%SRX2Y2I100000J-100000*%\n%SR*%\n"
        "M02*\n"
    )
    assert layer.step_repeat_block_count == 4
    assert layer.step_repeat_instance_count == 0
    assert layer.step_repeat_malformed_block_count == 4
    assert layer.step_repeat_pitches_mm == ()
    assert _top_layer_summary(layer)["unreconciled_counts"] == {
        "step_repeat_blocks": 4,
        "step_repeat_malformed_blocks": 4,
    }
    assert "step_repeat_pitch_mm" not in _top_layer_summary(layer)
    unclosed = _layer("%SRX2Y2I100000J100000*%\nM02*\n")
    assert unclosed.step_repeat_block_count == 1
    assert unclosed.step_repeat_instance_count == 0
    assert unclosed.step_repeat_malformed_block_count == 1
    nested = _layer(
        "%SRX2Y2I100000J100000*%\n"
        "%SRX3Y3I100000J100000*%\n%SR*%\n%SR*%\nM02*\n"
    )
    assert nested.step_repeat_block_count == 2
    assert nested.step_repeat_instance_count == 0
    assert nested.step_repeat_malformed_block_count == 2
    stray = _layer("%SR*%\nM02*\n")
    assert stray.step_repeat_block_count == 0
    assert stray.step_repeat_malformed_block_count == 1
    assert stray.unreconciled_counts == {
        "step_repeat_malformed_blocks": 1,
    }
    # 混合：格式良好块照常披露，畸形块另计，两者互不污染。
    mixed = _layer(
        "%SRX2Y2I100000J100000*%\n%SR*%\n"
        "%SRX2Y2*%\n%SR*%\nM02*\n"
    )
    assert mixed.unreconciled_counts == {
        "step_repeat_blocks": 2,
        "step_repeat_instances": 4,
        "step_repeat_malformed_blocks": 1,
    }


def test_step_repeat_zero_case_schema_unchanged():
    # Round NO 零差：无 SR 块时不加任何动态键/文案（全量 JSON
    # sha256 与 NN 基线一致，见 ROUND_NO_REPORT）。
    layer = _layer("G04 Pad Start*\nG54D10*\nG01X0Y0D03*\nM02*\n")
    assert layer.step_repeat_block_count == 0
    assert layer.step_repeat_instance_count == 0
    assert layer.step_repeat_malformed_block_count == 0
    assert layer.step_repeat_expanded_endpoints == ()
    assert layer.step_repeat_expansion_downgraded_block_count == 0
    assert layer.step_repeat_expanded_via_point_count == 0
    assert layer.step_repeat_expanded_track_segment_count == 0
    assert layer.step_repeat_track_suppression_required is False
    assert layer.step_repeat_expanded_region_count == 0
    assert layer.step_repeat_unexpanded_region_count == 0
    assert layer.step_repeat_unexpanded_clear_primitive_count == 0
    assert layer.unreconciled_counts == {}
    assert "step_repeat_pitch_mm" not in _top_layer_summary(layer)
    result = check_production(PRODUCTION, PCB)
    assert "unreconciled_counts" not in result["top_layer"]
    assert "step_repeat_pitch_mm" not in result["top_layer"]
    assert not any("step-repeat" in line for line in result["not_covered"])


def _grid_pads(points):
    return [
        PadSource("R1", str(index + 1), "N1", (0.0, 0.0), point, 0.8, 0.8)
        for index, point in enumerate(points)
    ]


def test_step_repeat_expansion_matches_grid_missing_not_suppressed():
    # Round NP 特征化钉住 suppress_missing 交互：GERBER_PAD_MISSING
    # 从不因 SR 抑制（展开前 2x2 阵列假报 3 条 missing，见 NO
    # 报告口径）；展开后真实例命中、missing 归零，但网格外源
    # 焊盘仍照常报 missing。走线 suppress_missing 自 Round NQ
    # 收窄为仅未展开块抑制：此处手工层模拟畸形块
    # （suppression_required 置位），抑制口径不弱化。
    layer = _layer(
        "%SRX2Y2I100000J100000*%\n"
        "G04 Pad Start*\nG54D10*\nG01X0Y0D03*\nG04 Pad End*\n"
        "%SR*%\nM02*\n"
    )
    grid = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    model = PcbModel(
        path="probe.epcb2", components={}, pads=_grid_pads(grid), holes=[]
    )
    findings, notes = _match_pad_endpoints(model, layer, 0.01)
    assert findings == []
    assert notes["missing_count"] == 0
    assert notes["extra_count"] == 0
    assert notes["candidate_count"] == 4
    far = PcbModel(
        path="probe.epcb2", components={},
        pads=_grid_pads(grid + [(5.0, 5.0)]), holes=[],
    )
    findings, notes = _match_pad_endpoints(far, layer, 0.01)
    assert [finding.kind for finding in findings] == ["GERBER_PAD_MISSING"]
    assert notes["missing_count"] == 1
    track_layer = GerberLayer(
        path="probe.gtl", display_name="probe.gtl", units="mm",
        decimal_places=5, apertures={13: {"shape": "C", "raw": "0.254"}},
        pad_strokes=(), pad_section_present=False,
        track_section_present=True,
        drawn_track_segments=(
            DrawnTrackSegment((9.0, 9.0), (11.0, 9.0), 13),
        ),
        step_repeat_block_count=1,
        step_repeat_malformed_block_count=1,
        step_repeat_track_suppression_required=True,
    )
    track_model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=[TrackSource("1", "N1", (0.0, 0.0), (2.0, 0.0), 0.254)],
    )
    findings, notes = _match_track_segments(
        track_model, [(track_layer, "1", "TOP:Top Layer")], 0.01
    )
    assert "GERBER_TRACK_MISSING" not in [f.kind for f in findings]
    assert notes["missing_count"] == 0
    assert notes["missing_suppressed_count"] == 1


def test_step_repeat_malformed_blocks_not_expanded():
    # Round NP：畸形/未闭合/嵌套块不展开，块内 flash 保持基础
    # 端点当前行为，网格源焊盘的 missing 照常报（不抑制）。
    bodies = [
        "%SRX2Y2*%\nG04 Pad Start*\nG54D10*\nG01X0Y0D03*\n"
        "G04 Pad End*\n%SR*%\nM02*\n",
        "%SRX2Y2I100000J100000*%\nG04 Pad Start*\nG54D10*\n"
        "G01X0Y0D03*\nG04 Pad End*\nM02*\n",
        "%SRX2Y2I100000J100000*%\nG04 Pad Start*\nG54D10*\n"
        "G01X0Y0D03*\n%SRX3Y3I100000J100000*%\n%SR*%\n"
        "G04 Pad End*\n%SR*%\nM02*\n",
    ]
    grid = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    model = PcbModel(
        path="probe.epcb2", components={}, pads=_grid_pads(grid), holes=[]
    )
    for body in bodies:
        layer = _layer(body)
        assert layer.pad_endpoints == [(0.0, 0.0)]
        assert layer.step_repeat_expanded_endpoints == ()
        assert layer.step_repeat_expansion_downgraded_block_count == 0
        findings, notes = _match_pad_endpoints(model, layer, 0.01)
        assert [f.kind for f in findings] == ["GERBER_PAD_MISSING"] * 3
        assert notes["missing_count"] == 3


def test_step_repeat_expansion_cap_downgrade():
    # Round NP 展开上限钉住：单块实例数 <=256 且基础端点数 x
    # 实例数 <=8192 才展开；超限整块降级只披露（实例/pitch
    # 照常披露），动态计 downgraded，端点保持基础集。
    def block(repeats, flashes=1):
        lines = "".join(
            f"G54D{10 if index % 2 == 0 else 13}*\n"
            f"G01X{index * 100000}Y0D03*\n"
            for index in range(flashes)
        )
        return _layer(
            f"%SR{repeats}I100000J100000*%\n"
            f"G04 Pad Start*\n{lines}G04 Pad End*\n%SR*%\nM02*\n"
        )

    at_cap = block("X16Y16")
    assert len(at_cap.step_repeat_expanded_endpoints) == 255
    assert at_cap.step_repeat_expansion_downgraded_block_count == 0
    over = block("X17Y16")
    assert over.pad_endpoints == [(0.0, 0.0)]
    assert over.step_repeat_instance_count == 272
    assert over.unreconciled_counts == {
        "step_repeat_blocks": 1,
        "step_repeat_instances": 272,
        "step_repeat_expansion_downgraded_blocks": 1,
    }
    endpoints_at_cap = block("X16Y16", flashes=32)
    assert len(endpoints_at_cap.step_repeat_expanded_endpoints) == 8160
    assert endpoints_at_cap.step_repeat_expansion_downgraded_block_count == 0
    endpoints_over = block("X16Y16", flashes=33)
    assert len(endpoints_over.pad_endpoints) == 33
    assert endpoints_over.step_repeat_expanded_endpoints == ()
    assert endpoints_over.step_repeat_expansion_downgraded_block_count == 1


def test_step_repeat_via_expansion_matches_grid():
    # Round NQ 特征化翻转：展开前块内 via 点只有原点 1 个，
    # 2x2 网格源过孔假报 3 条 GERBER_VIA_MISSING（extra 0）；
    # 展开后真实例命中、missing/extra 归零。源只有原点时
    # 3 个实例点照常报 extra；网格外源过孔照常报 missing
    # （VIA_MISSING 从不因 SR 抑制，与 pad 同口径）。
    layer = _layer(
        "%SRX2Y2I100000J100000*%\n"
        "G04 Via Start*\nG54D13*\nG01X0Y0D03*\nG04 Via End*\n"
        "%SR*%\nM02*\n"
    )
    assert sorted(layer.via_points) == [
        (0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0),
    ]
    assert layer.step_repeat_expanded_via_point_count == 3
    assert layer.unreconciled_counts == {
        "step_repeat_blocks": 1,
        "step_repeat_instances": 4,
        "step_repeat_expanded_via_points": 3,
    }
    assert _top_layer_summary(layer)["counts"]["via_points"] == 4
    grid = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        vias=[(point, 0.3) for point in grid],
    )
    findings, notes = _match_via_points(model, [(layer, "TOP")], 0.01)
    assert findings == []
    assert notes is None
    origin = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        vias=[((0.0, 0.0), 0.3)],
    )
    findings, notes = _match_via_points(origin, [(layer, "TOP")], 0.01)
    assert [f.kind for f in findings] == ["GERBER_VIA_EXTRA"] * 3
    assert notes["extra_count"] == 3
    far = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        vias=[(point, 0.3) for point in grid + [(5.0, 5.0)]],
    )
    findings, notes = _match_via_points(far, [(layer, "TOP")], 0.01)
    assert [f.kind for f in findings] == ["GERBER_VIA_MISSING"]
    assert notes["missing_count"] == 1


def test_step_repeat_track_expansion_narrows_suppression():
    # Round NQ 特征化翻转：展开前块内绘制段只有原点段，
    # 实例源段 missing 被任一 SR 块 suppress_missing 抑制
    # （matched 1、suppressed 1、extra 0）；展开后实例段
    # 命中、notes 归零。源只有原点段时实例段报 extra；
    # 网格外源段 missing 不再抑制、照常报（抑制收窄到
    # 未展开块）。legacy track_segments 计数口径不变，
    # bbox 含展开实例段端点。
    layer = _layer(
        "%SRX2Y1I300000J0*%\n"
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\nG01X200000Y0D01*\n"
        "G04 Track End*\n%SR*%\nM02*\n"
    )
    assert [(seg.start, seg.end) for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (2.0, 0.0)),
        ((3.0, 0.0), (5.0, 0.0)),
    ]
    assert layer.step_repeat_expanded_track_segment_count == 1
    assert layer.step_repeat_track_suppression_required is False
    assert layer.unreconciled_counts == {
        "step_repeat_blocks": 1,
        "step_repeat_instances": 2,
        "step_repeat_expanded_track_segments": 1,
    }
    summary = _top_layer_summary(layer)
    assert summary["counts"]["track_segments"] == 1
    assert summary["bbox_mm"] == [0.0, 0.0, 5.0, 0.0]
    lines = [
        TrackSource("1", "N1", (0.0, 0.0), (2.0, 0.0), 0.254),
        TrackSource("1", "N1", (3.0, 0.0), (5.0, 0.0), 0.254),
    ]
    model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[], lines=lines,
    )
    findings, notes = _match_track_segments(
        model, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert findings == []
    assert notes is None
    origin = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=lines[:1],
    )
    findings, notes = _match_track_segments(
        origin, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert [f.kind for f in findings] == ["GERBER_TRACK_EXTRA"]
    assert notes["extra_count"] == 1
    far = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=[TrackSource("1", "N1", (9.0, 9.0), (11.0, 9.0), 0.254)],
    )
    findings, notes = _match_track_segments(
        far, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert [f.kind for f in findings] == [
        "GERBER_TRACK_MISSING",
        "GERBER_TRACK_EXTRA",
        "GERBER_TRACK_EXTRA",
    ]
    assert notes["missing_count"] == 1
    assert "missing_suppressed_count" not in notes


def test_step_repeat_unexpanded_blocks_keep_track_suppression():
    # Round NQ 安全边界：畸形/未闭合/嵌套/超上限降级块不展开
    # via/track、走线抑制不弱化；孤立 %SR*% 从不抑制（既有
    # 口径）；跨 SR 边界 D01 续画（起点在块外、该腿未记录）
    # 保留抑制。弧段展开复制后仍按弧口径抑制。
    far = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=[TrackSource("1", "N1", (9.0, 9.0), (11.0, 9.0), 0.254)],
    )
    track_body = (
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\nG01X200000Y0D01*\n"
        "G04 Track End*\n"
    )
    bodies = [
        "%SRX2Y2*%\n" + track_body + "%SR*%\nM02*\n",
        "%SRX2Y1I300000J0*%\n" + track_body + "M02*\n",
        "%SRX2Y1I300000J0*%\n" + track_body
        + "%SRX3Y3I100000J100000*%\n%SR*%\n%SR*%\nM02*\n",
        "%SRX17Y16I100000J100000*%\n" + track_body + "%SR*%\nM02*\n",
    ]
    for body in bodies:
        layer = _layer(body)
        assert len(layer.drawn_track_segments) == 1
        assert layer.step_repeat_expanded_track_segment_count == 0
        assert layer.step_repeat_track_suppression_required is True
        findings, notes = _match_track_segments(
            far, [(layer, "1", "TOP:Top Layer")], 0.01
        )
        assert "GERBER_TRACK_MISSING" not in [f.kind for f in findings]
        assert notes["missing_suppressed_count"] == 1
    downgraded = _layer(bodies[-1])
    assert downgraded.step_repeat_expansion_downgraded_block_count == 1
    stray = _layer("%SR*%\n" + track_body + "M02*\n")
    assert stray.step_repeat_track_suppression_required is False
    findings, notes = _match_track_segments(
        far, [(stray, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["missing_count"] == 1
    continuation = _layer(
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\n"
        "%SRX2Y1I300000J0*%\nG01X200000Y0D01*\n"
        "G04 Track End*\n%SR*%\nM02*\n"
    )
    # YJ 期望更新：TX 跨 SR 边界 draw 口径
    # 为基础段照常记录、实例不展开逐段计
    # step_repeat_unexpanded_draws（原断言
    # drawn == () 为 TX 前口径，本文件无
    # __main__ 从未真跑而陈旧）。
    assert len(continuation.drawn_track_segments) == 1
    assert continuation.step_repeat_unexpanded_draw_count == 1
    assert continuation.step_repeat_track_suppression_required is True
    arc = _layer(
        "%SRX2Y1I300000J0*%\n"
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\n"
        "G04 Track End*\n%SR*%\nM02*\n"
    )
    assert len(arc.drawn_track_segments) == 2
    assert all(seg.arc for seg in arc.drawn_track_segments)
    findings, notes = _match_track_segments(
        far, [(arc, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["arc_track_segment_count"] == 2
    assert notes["missing_suppressed_count"] == 1
    malformed_via = _layer(
        "%SRX2Y2*%\n"
        "G04 Via Start*\nG54D13*\nG01X0Y0D03*\nG04 Via End*\n"
        "%SR*%\nM02*\n"
    )
    assert malformed_via.via_points == ((0.0, 0.0),)
    assert malformed_via.step_repeat_expanded_via_point_count == 0


_SR_RING = (
    "G36*\nG01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
    "G01X0Y500000D01*\nG01X0Y0D01*\nG37*\n"
)
_SR_2X2_PITCH10 = "%SRX2Y2I1000000J1000000*%\n"


def test_step_repeat_region_expansion_matches_grid():
    # Round NR 特征化翻转：展开前块内 dark region 只有原点
    # 1 个，2x2 网格源浇铜 matched 1、unmatched_source 3
    # （实例浇铜假报未匹配），源只有原点时实例 region 不
    # 可见。环点平移面积/周长不变、质心精确平移，弧边 I/J
    # 为相对圆心不变，故展开安全：展开后网格源浇铜全命中
    # 静默，源只有原点时 3 个实例 region 照常披露未匹配。
    layer = _layer(_SR_2X2_PITCH10 + _SR_RING + "%SR*%\nM02*\n")
    assert len(layer.regions) == 4
    assert layer.region_count == 4
    assert layer.step_repeat_expanded_region_count == 3
    assert layer.step_repeat_unexpanded_region_count == 0
    assert layer.unreconciled_counts == {
        "regions": 4,
        "step_repeat_blocks": 1,
        "step_repeat_instances": 4,
        "step_repeat_expanded_regions": 3,
    }
    # region 不进 counts/bbox 口径不变（展开实例同样不进）。
    summary = _top_layer_summary(layer)
    assert summary["counts"]["track_segments"] == 0
    assert summary["bbox_mm"] is None
    grid = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        pours=[
            PourSource(
                "1", "GND", "POUR",
                tuple(
                    (x + dx, y + dy)
                    for x, y in ((0, 0), (5, 0), (5, 5), (0, 5))
                ),
            )
            for dx, dy in ((0, 0), (10, 0), (0, 10), (10, 10))
        ],
    )
    assert _match_pour_regions(
        grid, [(layer, "1", "TOP:Top Layer")], 0.01
    ) is None
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["gerber_region_count"] == 4
    assert notes["matched_count"] == 1
    assert notes["unmatched_gerber_region_count"] == 3
    # 弧边 region 复制后精确面积不变、质心按网格平移披露。
    arc = _layer(
        _SR_2X2_PITCH10
        + "G36*\nG01X0Y0D02*\nG01X500000Y0D01*\n"
        "G03X0Y0I-250000J0D01*\nG37*\n"
        "%SR*%\nM02*\n"
    )
    assert len(arc.regions) == 4
    assert all(region.arc for region in arc.regions)
    notes = _match_pour_regions(
        PcbModel(path="probe.epcb2", components={}, pads=[], holes=[]),
        [(arc, "1", "TOP:Top Layer")], 0.01,
    )
    probes = notes["gerber_arc_region_area_perimeter"]
    assert len(probes) == 4
    assert {probe["area_mm2"] for probe in probes} == {9.817477}
    assert {
        (probe["centroid_x_mm"], probe["centroid_y_mm"])
        for probe in probes
    } == {
        (2.5, 1.061033), (12.5, 1.061033),
        (2.5, 11.061033), (12.5, 11.061033),
    }
    # 多环 region 复制后仍按多环降级计数（每实例 1 个）。
    multi = _layer(
        _SR_2X2_PITCH10
        + "G36*\nG01X0Y0D02*\nG01X500000Y0D01*\n"
        "G01X500000Y500000D01*\nG01X0Y500000D01*\nG01X0Y0D01*\n"
        "G01X100000Y100000D02*\nG01X400000Y100000D01*\n"
        "G01X400000Y400000D01*\nG01X100000Y400000D01*\n"
        "G01X100000Y100000D01*\nG37*\n"
        "%SR*%\nM02*\n"
    )
    notes = _match_pour_regions(
        _pour_model(), [(multi, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["multi_ring_region_count"] == 4
    # 端到端：注入 SR 包裹的 region，findings 仍 0，pour
    # 披露 4 个实例 region，coverage/not_covered 同步动态文案。
    result = _mutated_result(
        lambda t: t.replace(
            "M02*",
            _SR_2X2_PITCH10 + _SR_RING + "%SR*%\nM02*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["pour_comparison"]["gerber_region_count"] == 4
    assert result["pour_comparison"]["unmatched_gerber_region_count"] == 4
    assert result["top_layer"]["unreconciled_counts"][
        "step_repeat_expanded_regions"
    ] == 3
    assert any(
        "region 环集 3 个" in line for line in result["not_covered"]
    )
    assert "3 expanded pour region(s) reconciled" in result["coverage"][
        "gerber_unreconciled_primitives"
    ]


def test_step_repeat_clear_primitives_disclosure_only():
    # Round NR clear 评估：非 region clear 图元几何未保留、
    # 无对账目标（只计数），clear region 只做面积/质心披露
    # 不进匹配；部分展开（只复制 clear 环集）会使 clear
    # 计数口径自相矛盾，故 clear 一律不展开，已展开块内
    # 未展开数动态披露，基础计数与 pour 披露口径不变。
    layer = _layer(
        _SR_2X2_PITCH10
        + "%LPC*%\n" + _SR_RING
        + "G54D10*\nG01X0Y0D03*\nG01X100000Y0D01*\n%LPD*%\n"
        "%SR*%\nM02*\n"
    )
    assert layer.regions == ()
    assert len(layer.clear_regions) == 1
    assert layer.clear_region_count == 1
    assert layer.clear_primitive_count == 3
    assert layer.step_repeat_expanded_region_count == 0
    assert layer.step_repeat_unexpanded_clear_primitive_count == 3
    assert layer.unreconciled_counts == {
        "regions": 1,
        "clear_primitives": 3,
        "step_repeat_blocks": 1,
        "step_repeat_instances": 4,
        "step_repeat_unexpanded_clear_primitives": 3,
    }
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert notes["clear_region_count"] == 1
    assert notes["gerber_region_count"] == 0
    # clear 弧边 region 披露仍只有基础 1 个探针（不复制）。
    arc = _layer(
        _SR_2X2_PITCH10
        + "%LPC*%\nG36*\nG01X0Y0D02*\nG01X500000Y0D01*\n"
        "G03X0Y0I-250000J0D01*\nG37*\n%LPD*%\n%SR*%\nM02*\n"
    )
    notes = _match_pour_regions(
        PcbModel(path="probe.epcb2", components={}, pads=[], holes=[]),
        [(arc, "1", "TOP:Top Layer")], 0.01,
    )
    assert notes["clear_arc_region_count"] == 1
    assert len(notes["gerber_clear_arc_region_area_perimeter"]) == 1
    assert arc.step_repeat_unexpanded_clear_primitive_count == 1
    # 跨边界 clear region（G36 在块外）同样计未展开。
    crossing = _layer(
        "%LPC*%\nG36*\nG01X0Y0D02*\n" + _SR_2X2_PITCH10
        + "G01X500000Y0D01*\nG01X0Y0D01*\nG37*\n%LPD*%\n%SR*%\nM02*\n"
    )
    assert crossing.clear_primitive_count == 1
    assert crossing.step_repeat_unexpanded_clear_primitive_count == 1
    # 畸形块与单实例块不加未展开披露（块级计数/基础集即全集）。
    malformed = _layer(
        "%SRX2Y2*%\n%LPC*%\nG54D10*\nG01X0Y0D03*\n%LPD*%\n"
        "%SR*%\nM02*\n"
    )
    assert malformed.step_repeat_unexpanded_clear_primitive_count == 0
    single = _layer(
        "%SRX1Y1I0J0*%\n%LPC*%\nG54D10*\nG01X0Y0D03*\n%LPD*%\n"
        "%SR*%\nM02*\n"
    )
    assert single.step_repeat_unexpanded_clear_primitive_count == 0


def test_step_repeat_region_boundary_and_unexpanded_blocks():
    # Round NR 安全边界：跨 SR 边界 region（G36/G37 分居
    # 块内外）环集含块外点/未收尾，不展开、动态计数；
    # 畸形/嵌套/未闭合块 region 不展开且不重复计未展开
    # （块级 malformed 披露）；region 环集计入展开上限
    # 基础图元数，超限整块降级、走线抑制不弱化。
    crossing_out = _layer(
        _SR_2X2_PITCH10
        + "G36*\nG01X0Y0D02*\nG01X500000Y0D01*\n%SR*%\n"
        "G01X500000Y500000D01*\nG01X0Y0D01*\nG37*\nM02*\n"
    )
    assert len(crossing_out.regions) == 1
    assert crossing_out.step_repeat_expanded_region_count == 0
    assert crossing_out.step_repeat_unexpanded_region_count == 1
    crossing_in = _layer(
        "G36*\nG01X0Y0D02*\n" + _SR_2X2_PITCH10
        + "G01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y0D01*\nG37*\n%SR*%\nM02*\n"
    )
    assert len(crossing_in.regions) == 1
    assert crossing_in.step_repeat_expanded_region_count == 0
    assert crossing_in.step_repeat_unexpanded_region_count == 1
    # 跨边界与完全在块内 region 并存：只展开后者。
    mixed = _layer(
        "G36*\nG01X0Y0D02*\n" + _SR_2X2_PITCH10
        + "G01X500000Y0D01*\nG01X0Y0D01*\nG37*\n"
        + _SR_RING + "%SR*%\nM02*\n"
    )
    assert len(mixed.regions) == 5
    assert mixed.step_repeat_expanded_region_count == 3
    assert mixed.step_repeat_unexpanded_region_count == 1
    bodies = [
        "%SRX2Y2*%\n" + _SR_RING + "%SR*%\nM02*\n",
        _SR_2X2_PITCH10 + _SR_RING
        + "%SRX3Y3I100000J100000*%\n%SR*%\n%SR*%\nM02*\n",
        _SR_2X2_PITCH10 + _SR_RING + "M02*\n",
    ]
    for body in bodies:
        layer = _layer(body)
        assert len(layer.regions) == 1
        assert layer.region_count == 1
        assert layer.step_repeat_expanded_region_count == 0
        assert layer.step_repeat_unexpanded_region_count == 0
        assert layer.step_repeat_track_suppression_required is True
    # region-only 块超实例上限：环集计入基础数后整块降级
    # （展开前基础数为 0、不降级），走线抑制保留。
    over_cap = _layer(
        "%SRX17Y16I100000J100000*%\n" + _SR_RING + "%SR*%\nM02*\n"
    )
    assert len(over_cap.regions) == 1
    assert over_cap.step_repeat_expansion_downgraded_block_count == 1
    assert over_cap.step_repeat_track_suppression_required is True
    # 上限边界（YJ 期望更新）：UO 起 region 按环点计，
    # 27 flash + 环集 5 环点 = 32 基础图元 x 256 实例
    # = 8192 展开；28 flash + 5 环点超限整块降级
    # （原 31/32 为环集计 1 的 NR 口径）。
    def block(flashes):
        lines = "".join(
            f"G54D{10 if index % 2 == 0 else 13}*\n"
            f"G01X{index * 100000}Y0D03*\n"
            for index in range(flashes)
        )
        return _layer(
            "%SRX16Y16I100000J100000*%\n"
            f"G04 Pad Start*\n{lines}G04 Pad End*\n"
            + _SR_RING + "%SR*%\nM02*\n"
        )

    at_cap = block(27)
    assert at_cap.step_repeat_expanded_region_count == 255
    assert at_cap.step_repeat_expansion_downgraded_block_count == 0
    over = block(28)
    assert over.step_repeat_expanded_region_count == 0
    assert len(over.regions) == 1
    assert over.step_repeat_expansion_downgraded_block_count == 1


def test_aperture_macro_definition_ignored_but_name_kept():
    # 部分覆盖：%AM% 宏定义被忽略，宏光圈只记名字与参数串；
    # 异形焊盘的实际轮廓（宏原语）不进入任何对账。
    layer = parse_gerber(
        HEADER
        + "%AMRoundRect*0,1,1,1,0,0,0*%\n%ADD15RoundRect,1X2*%\n"
        + "G04 Pad Start*\nG54D15*\nG01X0Y0D03*\nG04 Pad End*\nM02*\n",
        "probe.gtl",
    )
    assert layer.apertures[15] == {"shape": "RoundRect", "raw": "1X2"}
    assert layer.pad_endpoints == [(0.0, 0.0)]


def test_aperture_size_change_produces_finding():
    # 已修复（Round NF，翻转原 test_aperture_size_change_produces_
    # no_finding）：D10 光圈 0.8x0.8 改成 8x8（10 倍），D1 两焊盘
    # 各报一条 GERBER_PAD_SIZE_MISMATCH；光圈原始记录不变。
    result = _mutated_result(
        lambda t: t.replace("%ADD10R,0.8X0.8*%", "%ADD10R,8X8*%")
    )
    assert result["summary"]["total_findings"] == 2
    assert result["summary"]["gerber_pad_size_mismatch"] == 2
    assert [f["kind"] for f in result["findings"]] == [
        "GERBER_PAD_SIZE_MISMATCH", "GERBER_PAD_SIZE_MISMATCH",
    ]
    assert result["pad_comparison"]["pad_size_mismatch_count"] == 2
    assert result["pad_comparison"]["status"] == "degraded"
    assert result["top_layer"]["apertures"]["10"] == {
        "shape": "R", "raw": "8X8",
    }
    detail = result["findings"][0]["detail"]
    assert detail["designator"] == "D1"
    assert detail["aperture"] == 10
    assert detail["aperture_size_mm"] == [8.0, 8.0]
    assert detail["source_size_mm"] == [0.799998, 0.799998]
    assert detail["match_mode"] == "pad-aperture-size"


def test_aperture_size_within_tolerance_and_axis_swap_no_finding():
    # Round NF 边界：容差内（0.805x0.795 对 0.8x0.8，偏差 0.005
    # <= 0.01）不报；非方焊盘 R1 的光圈宽高互换（旋转/镜像轴向）
    # 按排序对比较不报。零超差时 summary/pad_comparison 不加键。
    within = _mutated_result(
        lambda t: t.replace("%ADD10R,0.8X0.8*%", "%ADD10R,0.805X0.795*%")
    )
    assert within["summary"]["total_findings"] == 0
    assert "gerber_pad_size_mismatch" not in within["summary"]
    assert "pad_size_mismatch_count" not in within["pad_comparison"]
    assert "pad_size_uncovered_count" not in within["pad_comparison"]
    swapped = _mutated_result(
        lambda t: t.replace(
            "%ADD11R,0.80648X0.86401*%", "%ADD11R,0.86401X0.80648*%"
        )
    )
    assert swapped["summary"]["total_findings"] == 0
    assert "gerber_pad_size_mismatch" not in swapped["summary"]


def test_macro_and_unknown_aperture_size_uncovered_counted():
    # Round NF 降级：宏光圈（%AM%）与未知形状不猜测
    # 尺寸，D1 两端点计入 pad_size_uncovered_count 并在
    # not_covered/coverage 动态披露，findings 仍为 0。
    # YJ 期望更新：O obround 已纳入尺寸对账（宽 X 高，
    # 1.6X1.6 对 0.8 方焊盘报 2 条 mismatch），未知
    # 形状案改 Z（原 O 案为 NF 口径）。
    obround = _mutated_result(
        lambda t: t.replace("%ADD10R,0.8X0.8*%", "%ADD10O,1.6X1.6*%")
    )
    assert obround["summary"]["total_findings"] == 2
    assert "pad_size_uncovered_count" not in obround["pad_comparison"]
    for replacement in (
        "%AMRoundRect*0,1,1,1,0,0,0*%\n%ADD10RoundRect,0.8X0.8*%",
        "%ADD10Z,0.8X0.8*%",
    ):
        result = _mutated_result(
            lambda t, r=replacement: t.replace("%ADD10R,0.8X0.8*%", r)
        )
        assert result["summary"]["total_findings"] == 0, replacement
        assert result["pad_comparison"]["pad_size_uncovered_count"] == 2
        assert result["pad_comparison"]["pad_size_uncovered_reasons"] == {
            "unknown_aperture_shape": 2,
        }
        assert any(
            "2 个已匹配焊盘端点的光圈尺寸未对账" in line
            for line in result["not_covered"]
        )
        assert "2 matched pad endpoint(s)" in result["coverage"][
            "gerber_unreconciled_primitives"
        ]


def test_circle_aperture_diameter_vs_square_pad():
    # Round NF：C 光圈直径按 (直径, 直径) 与源宽高排序对比较。
    # D1 方焊盘 0.8x0.8 对 C,0.8 不报、C,1.6 报 2 条；R1 非方
    # 焊盘 0.806x0.864 对 C,0.86401 因短边差 0.058 超差报 2 条。
    matched = _mutated_result(
        lambda t: t.replace("%ADD10R,0.8X0.8*%", "%ADD10C,0.8*%")
    )
    assert matched["summary"]["total_findings"] == 0
    oversized = _mutated_result(
        lambda t: t.replace("%ADD10R,0.8X0.8*%", "%ADD10C,1.6*%")
    )
    assert oversized["summary"]["gerber_pad_size_mismatch"] == 2
    rect = _mutated_result(
        lambda t: t.replace("%ADD11R,0.80648X0.86401*%", "%ADD11C,0.86401*%")
    )
    assert rect["summary"]["gerber_pad_size_mismatch"] == 2
    assert rect["summary"]["total_findings"] == 2


def test_deleted_track_section_unavailable_disclosed():
    # 已修复（Round NH，翻转原 test_deleted_tracks_produce_no_
    # finding）：删光整个 Track 区块后走线对账不可执行——与过孔
    # 无 Via 区块同口径，不报 MISSING（区块缺失不可证明逐段
    # 缺失），但 track_comparison/not_covered 动态披露，不再无痕。
    no_tracks = _mutated_result(
        lambda t: t.split("G04 Track Start*")[0] + "M02*\n"
    )
    assert no_tracks["summary"]["total_findings"] == 0
    assert no_tracks["top_layer"]["counts"]["track_segments"] == 0
    assert no_tracks["track_comparison"]["status"] == "unavailable"
    assert no_tracks["track_comparison"][
        "unavailable_source_line_count"
    ] == 7
    assert any(
        "无 Track Start 区块" in line for line in no_tracks["not_covered"]
    )


def test_track_exact_match_no_finding_no_new_keys():
    # Round NH 钉住映射：源 7 条 LINE（顶层、宽 0.254mm）与
    # Gerber 7 条 D01 绘制段逐条端点精确对应、光圈 D13 C0.254
    # 与线宽一致；legacy track_segments 计数 9 另含 2 条 D02
    # 跳转幻影段，不参与对账。零 finding 且不加 track 键
    # （零差 schema 与基线逐字一致，另有快照核对）。
    model = load_pcb(PCB)
    assert len(model.lines) == 7
    assert {line.layer_id for line in model.lines} == {"1"}
    assert {round(line.width_mm, 6) for line in model.lines} == {0.254}
    with zipfile.ZipFile(PRODUCTION / "Gerber_cli-demo.zip") as archive:
        top = parse_gerber(
            archive.read("Gerber_TopLayer.GTL").decode("latin-1"),
            "Gerber_TopLayer.GTL",
        )
    assert len(top.track_segments) == 9
    assert len(top.drawn_track_segments) == 7
    assert {seg.aperture for seg in top.drawn_track_segments} == {13}
    assert top.apertures[13] == {"shape": "C", "raw": "0.254"}
    result = check_production(PRODUCTION, PCB)
    assert result["summary"]["total_findings"] == 0
    assert "gerber_track_missing" not in result["summary"]
    assert "gerber_track_extra" not in result["summary"]
    assert "track_comparison" not in result


def test_deleted_track_segment_produces_missing():
    # Round NH：删掉最后一条绘制段（GND 竖段，Track 区块保留）
    # 报 1 条 GERBER_TRACK_MISSING，不报 EXTRA。
    result = _mutated_result(
        lambda t: t.replace("G01X449834Y-660400D01*\n", "")
    )
    assert result["summary"]["total_findings"] == 1
    assert result["summary"]["gerber_track_missing"] == 1
    assert "gerber_track_extra" not in result["summary"]
    assert [f["kind"] for f in result["findings"]] == [
        "GERBER_TRACK_MISSING",
    ]
    detail = result["findings"][0]["detail"]
    assert detail["net"] == "GND"
    assert detail["layer"] == "TOP:Top Layer"
    assert detail["source_start_mm"] == [4.49834, -5.8293]
    assert detail["source_end_mm"] == [4.49834, -6.604]
    assert detail["match_mode"] == "track-segment-per-layer"
    assert result["track_comparison"]["missing_count"] == 1
    assert result["track_comparison"]["matched_count"] == 6


def test_moved_track_endpoint_produces_missing_and_extra():
    # Round NH：GND 段终点横移 4mm 后源段无对应、绘制段无
    # 对应，各报 1 条 MISSING/EXTRA（斜段不被共线覆盖降级）。
    result = _mutated_result(
        lambda t: t.replace(
            "G01X449834Y-660400D01*", "G01X849834Y-660400D01*"
        )
    )
    assert result["summary"]["total_findings"] == 2
    assert result["summary"]["gerber_track_missing"] == 1
    assert result["summary"]["gerber_track_extra"] == 1
    assert {f["kind"] for f in result["findings"]} == {
        "GERBER_TRACK_MISSING",
        "GERBER_TRACK_EXTRA",
    }
    extra = next(
        f for f in result["findings"]
        if f["kind"] == "GERBER_TRACK_EXTRA"
    )
    assert extra["detail"]["end_mm"] == [8.49834, -6.604]
    assert extra["detail"]["aperture"] == 13
    assert result["track_comparison"]["missing_count"] == 1
    assert result["track_comparison"]["extra_count"] == 1


def test_split_track_segment_covered_disclosed_no_finding():
    # Round NH 拆分降级：GND 段被导出器拆成两条共线子段时
    # 段级不匹配，但源段被绘制并集覆盖、子段被源段覆盖，
    # 零 finding、split/merge 计数动态披露、不猜身份。
    result = _mutated_result(
        lambda t: t.replace(
            "G01X449834Y-660400D01*",
            "G01X449834Y-620400D01*\nG01X449834Y-660400D01*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert "gerber_track_missing" not in result["summary"]
    assert "gerber_track_extra" not in result["summary"]
    notes = result["track_comparison"]
    assert notes["split_merge_covered_source_count"] == 1
    assert notes["split_merge_covered_gerber_count"] == 2
    assert any("共线段" in line for line in result["not_covered"])


def test_track_width_mismatch_disclosed_no_finding():
    # Round NH 线宽：绘制光圈 D13 由 C0.254 改 C0.508 后 7 条
    # 已匹配段线宽全超差——计数披露、不另报 finding（段几何
    # 本身仍精确对应）。
    result = _mutated_result(
        lambda t: t.replace("%ADD13C,0.254*%", "%ADD13C,0.508*%")
    )
    assert result["summary"]["total_findings"] == 0
    assert result["track_comparison"]["width_mismatch_count"] == 7
    assert result["track_comparison"]["matched_count"] == 7
    assert any("光圈直径与源线宽超差" in line
               for line in result["not_covered"])


def test_track_arc_and_unmapped_suppression_unit():
    # Round NH 单元钉住（fixture 构造不出弧段抑制/未映射抑制
    # 的组合）：层内有弧段或未映射层有绘制段时 MISSING 被抑制
    # 并计数；EXTRA 仍可判定、照常报。
    def layer(drawn):
        return GerberLayer(
            path="probe.gtl", display_name="probe.gtl", units="mm",
            decimal_places=5, apertures={13: {"shape": "C", "raw": "0.254"}},
            pad_strokes=(), pad_section_present=False,
            track_section_present=True,
            drawn_track_segments=tuple(drawn),
        )

    model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=[TrackSource("1", "N1", (0.0, 0.0), (2.0, 0.0), 0.254)],
    )
    arc_layer = layer([
        DrawnTrackSegment((0.0, 0.0), (2.0, 0.0), 13, arc=True),
        DrawnTrackSegment((9.0, 9.0), (11.0, 9.0), 13),
    ])
    findings, notes = _match_track_segments(
        model, [(arc_layer, "1", "TOP:Top Layer")], 0.01
    )
    assert [f.kind for f in findings] == ["GERBER_TRACK_EXTRA"]
    assert notes["missing_count"] == 0
    assert notes["missing_suppressed_count"] == 1
    assert notes["arc_track_segment_count"] == 1

    findings, notes = _match_track_segments(
        model,
        [(layer([]), "1", "TOP:Top Layer")],
        0.01,
        unmapped_track_segment_count=3,
    )
    assert findings == []
    assert notes["missing_count"] == 0
    assert notes["missing_suppressed_count"] == 1
    assert notes["unmapped_track_segment_count"] == 3


def test_moved_via_produces_finding():
    # 已修复（Round NG，翻转原 test_deleted_tracks_and_moved_via_
    # produce_no_finding 的 via 一半）：顶层过孔挪 4mm 后，挪走的
    # 点无源过孔对应、报 1 条 GERBER_VIA_EXTRA；底层同点仍在，
    # 并集仍命中源过孔、不报 MISSING（源 VIA 无 layerId，不猜
    # 层归属）。bbox 口径不变。
    moved_via = _mutated_result(
        lambda t: t.replace(
            "G01X508000Y-469900D03*", "G01X908000Y-469900D03*"
        )
    )
    assert moved_via["summary"]["total_findings"] == 1
    assert moved_via["summary"]["gerber_via_extra"] == 1
    assert "gerber_via_missing" not in moved_via["summary"]
    assert [f["kind"] for f in moved_via["findings"]] == [
        "GERBER_VIA_EXTRA",
    ]
    detail = moved_via["findings"][0]["detail"]
    assert detail["point_mm"] == [9.08, -4.699]
    assert detail["layers"] == ["TOP:Top Layer"]
    assert detail["match_mode"] == "via-point-union"
    assert moved_via["via_comparison"]["extra_count"] == 1
    assert moved_via["via_comparison"]["missing_count"] == 0
    assert moved_via["top_layer"]["bbox_mm"] == [0.254, -6.604, 9.08, -4.699]


def test_via_exact_match_no_finding_no_new_keys():
    # Round NG 钉住：基线包过孔精确匹配，零 finding 且 summary/
    # 报告不加 via 键（零差 schema 与基线逐字一致，另有快照核对）。
    result = check_production(PRODUCTION, PCB)
    assert result["summary"]["total_findings"] == 0
    assert "gerber_via_missing" not in result["summary"]
    assert "gerber_via_extra" not in result["summary"]
    assert "via_comparison" not in result


def test_via_within_tolerance_no_finding():
    # Round NG 边界：顶层过孔挪 0.005mm（<= 容差 0.01）不报
    # finding；但并集两点同在容差内对应同一源过孔，歧义计数
    # 动态披露、不猜身份。
    result = _mutated_result(
        lambda t: t.replace(
            "G01X508000Y-469900D03*", "G01X508500Y-469900D03*"
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert "gerber_via_extra" not in result["summary"]
    assert result["via_comparison"]["ambiguous_source_via_count"] == 1
    assert result["via_comparison"]["ambiguous_gerber_point_count"] == 0
    assert any(
        "过孔容差内多对一/一对多歧义" in line
        for line in result["not_covered"]
    )


def test_via_missing_and_single_layer_deletion_blind_spot():
    # Round NG 钉住：顶+底层过孔点全删（Via 区块保留）报 1 条
    # GERBER_VIA_MISSING；只删顶层时底层同点仍命中并集、不报
    # ——层归属不可判定的已知盲区，如实钉住不掩盖。
    both = _mutated_result(
        lambda t: t.replace("G01X508000Y-469900D03*\n", ""),
        members=("Gerber_TopLayer.GTL", "Gerber_BottomLayer.GBL"),
    )
    assert both["summary"]["total_findings"] == 1
    assert both["summary"]["gerber_via_missing"] == 1
    assert [f["kind"] for f in both["findings"]] == ["GERBER_VIA_MISSING"]
    detail = both["findings"][0]["detail"]
    assert detail["source_center_mm"] == [5.08, -4.699]
    assert detail["hole_diameter_mm"] == 0.508
    assert detail["nearest_gerber_via_mm"] is None
    assert both["via_comparison"]["missing_count"] == 1

    top_only = _mutated_result(
        lambda t: t.replace("G01X508000Y-469900D03*\n", "")
    )
    assert top_only["summary"]["total_findings"] == 0
    assert "via_comparison" not in top_only


def test_via_extra_point_produces_finding():
    # Round NG 钉住：Via 区块多一个远离源过孔的点，报 1 条
    # GERBER_VIA_EXTRA，原过孔仍命中、不报 MISSING。
    result = _mutated_result(
        lambda t: t.replace(
            "G01X508000Y-469900D03*",
            "G01X508000Y-469900D03*\nG01X908000Y-469900D03*",
        )
    )
    assert result["summary"]["total_findings"] == 1
    assert result["summary"]["gerber_via_extra"] == 1
    assert [f["kind"] for f in result["findings"]] == ["GERBER_VIA_EXTRA"]
    assert result["via_comparison"]["gerber_via_point_count"] == 2
    assert result["via_comparison"]["source_via_count"] == 1


def test_duplicate_via_points_deduped_and_disclosed():
    # Round NG 钉住：顶层 Via 区块内同点重复 flash，去重后仍
    # 精确匹配、零 finding，重复计数动态披露（counts 仍记原始
    # 2 点；跨层同点是通孔正常 flash、不计重复）。
    result = _mutated_result(
        lambda t: t.replace(
            "G01X508000Y-469900D03*",
            "G01X508000Y-469900D03*\nG01X508000Y-469900D03*",
        )
    )
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["counts"]["via_points"] == 2
    assert result["via_comparison"]["duplicate_via_point_count"] == 1
    assert result["via_comparison"]["gerber_via_point_count"] == 1
    assert any(
        "1 个重复 Gerber 过孔点" in line for line in result["not_covered"]
    )
    assert "1 duplicate Gerber via point(s)" in result["coverage"][
        "gerber_unreconciled_primitives"
    ]


def test_via_ambiguous_and_unmapped_suppression_unit():
    # Round NG 单元钉住（端到端 fixture 只有 1 个源过孔，构造
    # 不出歧义/未映射）：两源过孔同在容差内对应一点时歧义计数
    # 披露、零 finding；未映射层有点时 MISSING 被抑制并计数。
    def layer(points):
        return GerberLayer(
            path="probe.gtl", display_name="probe.gtl", units="mm",
            decimal_places=5, apertures={}, pad_strokes=(),
            pad_section_present=False, via_points=tuple(points),
            via_section_present=True,
        )

    model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        vias=[((0.0, 0.0), 0.3), ((0.005, 0.0), 0.3)],
    )
    findings, notes = _match_via_points(
        model, [(layer([(0.0, 0.0)]), "TOP:Top Layer")], 0.01
    )
    assert findings == []
    assert notes["ambiguous_gerber_point_count"] == 1
    assert notes["ambiguous_source_via_count"] == 0

    findings, notes = _match_via_points(
        model,
        [(layer([(9.0, 9.0)]), "TOP:Top Layer")],
        0.01,
        unmapped_via_point_count=2,
    )
    assert [f.kind for f in findings] == ["GERBER_VIA_EXTRA"]
    assert notes["missing_count"] == 0
    assert notes["missing_suppressed_count"] == 2
    assert notes["unmapped_via_point_count"] == 2



# ---------------------------------------------------------------------------
# source ARC（Round NJ：形态探查 + 动态披露）
# ---------------------------------------------------------------------------

def _arc_probe_pcb(tmpdir: str) -> Path:
    """合成源工程：含 ARC 段的 POUR + 独立 ARC/CARC 记录。

    记录格式与 fixture 相同（head||body|）；POUR path 为 check3
    语料钉住的嵌套格式，ARC 段为「起点 ARC 扫掠角 端点」。
    """
    def record(kind, body, head=None):
        the_head = {"type": kind, "ticket": 1}
        if head:
            the_head.update(head)
        return (json.dumps(the_head) + "||"
                + json.dumps(body) + "|")

    lines = [
        record("DOCHEAD", {"docType": "PCB"}),
        record("LAYER", {"layerType": "TOP", "layerName": "Top Layer"},
               {"id": '["LAYER",1]'}),
        record("LAYER",
               {"layerType": "BOTTOM", "layerName": "Bottom Layer"},
               {"id": '["LAYER",2]'}),
        record("POUR", {
            "netName": "GND", "layerId": 1,
            "path": [[0, 0, "ARC", 90, 1000, 1000,
                      "L", 0, 1000, 0, 0]],
        }),
        record("ARC", {"layerId": 1, "netName": "N1"}),
        record("CARC", {"layerId": 1, "netName": "N2"}),
    ]
    path = Path(tmpdir) / "arc-probe.epcb2"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_source_arc_path_segment_disclosed_uncovered():
    # Round NJ/NK/NL：源 POUR path 内 ARC 段（起点+有符号扫掠
    # 角+端点，mil）单环可判——不再计 pour_uncovered，
    # source_arc_segment_count 另记弧段 1 条并进 pour_comparison
    # 动态披露；无已映射层时降级计 without_mapped、不进匹配。
    # 基线 fixture 两计数均为 0，零差 schema 不变的前提钉住。
    baseline = load_pcb(PCB)
    assert baseline.source_arc_segment_count == 0
    assert baseline.arc_record_uncovered_count == 0
    with tempfile.TemporaryDirectory() as tmpdir:
        model = load_pcb(_arc_probe_pcb(tmpdir))
    assert model.pours == []
    assert model.pour_uncovered_count == 0
    assert model.source_arc_segment_count == 1
    notes = _match_pour_regions(model, [], 0.01)
    assert notes["source_arc_segment_count"] == 1
    assert "source_pour_uncovered_count" not in notes
    assert notes["source_pours_without_mapped_layer_count"] == 1
    assert "arc_pour_matching" not in notes
    # Round NK/NL 扩展：披露精确面积/周长/质心——轮廓为四分
    # 之一圆盘（r=25.4mm，圆心 (0, 25.4)，两直边为半径），
    # 面积 = πr²/4，周长 = 弧长 + 两半径，质心相对圆心
    # (4r/(3π), −4r/(3π))。
    probe = notes["source_arc_pour_area_perimeter"]
    assert len(probe) == 1
    assert probe[0]["arc_segment_count"] == 1
    assert abs(probe[0]["area_mm2"]
               - math.pi * 25.4 ** 2 / 4) < 1e-6
    assert abs(probe[0]["perimeter_mm"]
               - (math.pi * 25.4 / 2 + 2 * 25.4)) < 1e-6
    offset = 4 * 25.4 / (3 * math.pi)
    assert abs(probe[0]["centroid_x_mm"] - offset) < 1e-6
    assert abs(probe[0]["centroid_y_mm"] - (25.4 - offset)) < 1e-6
    assert "centroid" in notes["arc_area_perimeter_note"]
    assert "matching" in notes["arc_area_perimeter_note"]


def test_standalone_arc_record_disclosed_not_parsed():
    # Round NJ：独立 ARC/CARC 记录 fixture/corpus 均无、形态
    # 未钉——load_pcb 只计数不解析几何；直走线精确匹配时仍
    # 动态披露 arc_record_uncovered_count（零 finding），无已
    # 映射层时同样披露，不静默丢弃。
    with tempfile.TemporaryDirectory() as tmpdir:
        model = load_pcb(_arc_probe_pcb(tmpdir))
    assert model.arc_record_uncovered_count == 2
    model.lines = [TrackSource("1", "N1", (0.0, 0.0), (2.0, 0.0), 0.254)]
    layer = GerberLayer(
        path="probe.gtl", display_name="probe.gtl", units="mm",
        decimal_places=5, apertures={13: {"shape": "C", "raw": "0.254"}},
        pad_strokes=(), pad_section_present=False,
        track_section_present=True,
        drawn_track_segments=(
            DrawnTrackSegment((0.0, 0.0), (2.0, 0.0), 13),
        ),
    )
    findings, notes = _match_track_segments(
        model, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert findings == []
    assert notes["matched_count"] == 1
    assert notes["arc_record_uncovered_count"] == 2
    findings, notes = _match_track_segments(model, [], 0.01)
    assert findings == []
    assert notes["arc_record_uncovered_count"] == 2


def test_gerber_arc_center_and_direction_pinned():
    # Round NJ：Gerber 弧段钉住方向与 I/J 圆心偏移（G03 逆时针
    # clockwise=False、G02 顺时针 True，圆心=起点+偏移）；弧行
    # 缺 I/J 时 center_offset=None 不按 0 猜，方向仍钉住。弧段
    # 本身仍不参与段匹配（见注入弧走线用例）。
    layer = _layer(
        "G04 Track Start*\nG54D13*\n"
        "G01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\n"
        "G02X400000Y0I100000J0D01*\n"
        "G03X600000Y0D01*\n"
        "G04 Track End*\nM02*\n"
    )
    segs = layer.drawn_track_segments
    assert [(seg.arc, seg.clockwise, seg.center_offset)
            for seg in segs] == [
        (True, False, (1.0, 0.0)),
        (True, True, (1.0, 0.0)),
        (True, False, None),
    ]


def test_source_arc_end_to_end_disclosure():
    # Round NJ 端到端：源含 ARC 段浇铜 + 独立 ARC/CARC 记录时，
    # pour_comparison/track_comparison/not_covered/coverage 四处
    # 动态披露计数；弧本身不产生 finding（其余 finding 来自
    # 合成源无焊盘/走线与真实包的既有对账，不在此断言）。
    with tempfile.TemporaryDirectory() as tmpdir:
        result = check_production(PRODUCTION, _arc_probe_pcb(tmpdir))
    assert result["pour_comparison"]["source_arc_segment_count"] == 1
    assert result["track_comparison"]["arc_record_uncovered_count"] == 2
    assert any("ARC/CARC 弧段" in line for line in result["not_covered"])
    assert any("独立 ARC/CARC 记录" in line
               for line in result["not_covered"])
    unreconciled = result["coverage"]["gerber_unreconciled_primitives"]
    assert "source ARC/CARC path segment" in unreconciled
    assert "source ARC record" in unreconciled
    # Round NK/NL 扩展：精确面积/周长/质心披露进
    # pour_comparison；源弧边浇铜在已映射顶层进披露匹配，
    # 真实包无 region 故 unmatched 1 条，coverage/not_covered
    # 同步动态文案（参与披露匹配、不报 finding）。
    pour_notes = result["pour_comparison"]
    assert pour_notes["source_arc_pour_area_perimeter"]
    assert pour_notes["matched_count"] == 0
    assert pour_notes["unmatched_source_pour_count"] == 1
    assert pour_notes["arc_pour_matching"][
        "unmatched_source_arc_pour_count"] == 1
    assert "exact area/perimeter/centroid disclosed" in unreconciled
    assert any("参与披露匹配" in line
               for line in result["not_covered"])


def test_not_covered_declares_arc_pour_irregular():
    # 正确覆盖（声明层）：报告 not_covered 如实声明三类未覆盖，
    # 使用者不会把「0 findings」误读为弧/浇铜/异形已验证。
    result = check_production(PRODUCTION, PCB)
    joined = "\n".join(result["not_covered"])
    assert "G02/G03" in joined
    assert "FILL/POUR" in joined
    assert "异形" in joined


# ---------------------------------------------------------------------------
# 弧边浇铜精确面积/周长/质心与披露匹配（Round NK/NL：只披露）
# ---------------------------------------------------------------------------

def test_source_arc_pour_exact_area_perimeter():
    # Round NK：单环源弧边轮廓精确面积/周长（r=1000mil=25.4mm）。
    # 半圆 CCW 与 CW 面积/周长相同（符号只定隆起侧）；四分之一
    # 圆盘；整圆以两段半圆给出。解析值逐项对账。
    r = 25.4
    for sweep in (180, -180):
        area, perimeter, arcs, _centroid, _edges = _parse_source_arc_pour_probe(
            [[-1000, 0, "ARC", sweep, 1000, 0, "L", -1000, 0]])
        assert arcs == 1
        assert abs(area - math.pi * r * r / 2) < 1e-9
        assert abs(perimeter - (math.pi * r + 2 * r)) < 1e-9
    area, perimeter, arcs, _centroid, _edges = _parse_source_arc_pour_probe(
        [[1000, 0, "ARC", 90, 0, 1000, "L", 0, 0, 1000, 0]])
    assert abs(area - math.pi * r * r / 4) < 1e-9
    assert abs(perimeter - (math.pi * r / 2 + 2 * r)) < 1e-9
    area, perimeter, arcs, _centroid, _edges = _parse_source_arc_pour_probe(
        [[1000, 0, "ARC", 180, -1000, 0, "ARC", 180, 1000, 0]])
    assert arcs == 2
    assert abs(area - math.pi * r * r) < 1e-9
    assert abs(perimeter - 2 * math.pi * r) < 1e-9


def test_source_arc_pour_degenerate_downgraded():
    # Round NK 降级口径：单段 360°、零弦、零扫掠、多环、未闭合、
    # 其他曲线一律不判（保留既有计数披露，不猜）。
    assert _parse_source_arc_pour_probe(
        [[0, 0, "ARC", 360, 0, 0]]) is None
    assert _parse_source_arc_pour_probe(
        [[0, 0, "ARC", 90, 0, 0, "L", 0, 0]]) is None
    assert _parse_source_arc_pour_probe(
        [[0, 0, "ARC", 0, 1000, 0, "L", 0, 0]]) is None
    assert _parse_source_arc_pour_probe(
        [[-1000, 0, "ARC", 180, 1000, 0, "L", -1000, 0],
         [0, 0, "L", 100, 0, 100, 100, 0, 0]]) is None
    assert _parse_source_arc_pour_probe(
        [[-1000, 0, "ARC", 180, 1000, 0]]) is None
    assert _parse_source_arc_pour_probe(
        [[0, 0, "C", 100, 100, 1000, 0, "L", 0, 0]]) is None


def test_gerber_arc_region_exact_area_perimeter():
    # Round NK：单环弧边 Gerber region 精确面积/周长（r=1mm）。
    # G03/G02 半圆、四分之一圆盘、起点=终点整圆，解析值对账。
    for code in ("G03", "G02"):
        layer = _layer(
            "G36*\nG01X-100000Y0D02*\n"
            f"{code}X100000Y0I100000J0D01*\n"
            "G01X-100000Y0D01*\nG37*\nM02*\n")
        area, perimeter, arcs, _centroid, _edges = _gerber_arc_region_metrics(
            layer.regions[0], 0.01)
        assert arcs == 1
        assert abs(area - math.pi / 2) < 1e-12
        assert abs(perimeter - (math.pi + 2)) < 1e-12
    layer = _layer(
        "G36*\nG01X100000Y0D02*\n"
        "G03X0Y100000I-100000J0D01*\n"
        "G01X0Y0D01*\nX100000Y0D01*\nG37*\nM02*\n")
    area, perimeter, _arcs, _centroid, _edges = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    assert abs(area - math.pi / 4) < 1e-12
    assert abs(perimeter - (math.pi / 2 + 2)) < 1e-12
    layer = _layer(
        "G36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG37*\nM02*\n")
    area, perimeter, _arcs, _centroid, _edges = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    assert abs(area - math.pi) < 1e-12
    assert abs(perimeter - 2 * math.pi) < 1e-12


def test_gerber_arc_region_degenerate_downgraded():
    # Round NK 降级口径：缺 I/J、端点不在圆上、G36 无 G37
    # 收尾一律不判，保留 arc_or_unclosed 计数。
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\nG03X100000Y0D01*\n"
        "G01X-100000Y0D01*\nG37*\nM02*\n")
    assert layer.regions[0].arc_edges[0][2] is None
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    # 多环弧边 region：单环函数不判（Round NM 多环净面积另见
    # test_multi_ring_arc_region_net_area_centroid_disclosure）。
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\n"
        "G03X100000Y0I100000J0D01*\nG01X-100000Y0D01*\n"
        "G01X0Y200000D02*\nX100000Y200000D01*\n"
        "X100000Y300000D01*\nX0Y200000D01*\nG37*\nM02*\n")
    assert len(layer.regions[0].rings) == 2
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\nG03X200000Y0I100000J0D01*\n"
        "G01X-100000Y0D01*\nG37*\nM02*\n")
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\nG03X100000Y0I100000J0D01*\n"
        "G01X-100000Y0D01*\nM02*\n")
    assert layer.regions[0].unclosed is True
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None


def test_arc_pour_disclosure_only_no_matching_change():
    # Round NL（翻 NK）：源弧边浇铜 + Gerber 弧边 region 同层
    # 均可判时进披露匹配——质心不同故双侧 unmatched，不再计
    # arc_or_unclosed/source_pour_uncovered 降级计数；只披露、
    # 不报 finding。无弧边时 notes 为 None（零差 schema 不加
    # 键的前提）。
    with tempfile.TemporaryDirectory() as tmpdir:
        model = load_pcb(_arc_probe_pcb(tmpdir))
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\nG03X100000Y0I100000J0D01*\n"
        "G01X-100000Y0D01*\nG37*\nM02*\n")
    notes = _match_pour_regions(
        model, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["source_pour_count"] == 1
    assert notes["gerber_region_count"] == 1
    assert notes["matched_count"] == 0
    assert notes["unmatched_source_pour_count"] == 1
    assert notes["unmatched_gerber_region_count"] == 1
    assert "arc_or_unclosed_region_count" not in notes
    assert "source_pour_uncovered_count" not in notes
    assert notes["source_arc_segment_count"] == 1
    arc_matching = notes["arc_pour_matching"]
    assert arc_matching["matched_count"] == 0
    assert arc_matching["unmatched_source_arc_pour_count"] == 1
    assert arc_matching["unmatched_gerber_arc_region_count"] == 1
    assert arc_matching["mismatch_deltas"] == []
    gerber_probe = notes["gerber_arc_region_area_perimeter"]
    assert len(gerber_probe) == 1
    assert abs(gerber_probe[0]["area_mm2"] - math.pi / 2) < 1e-6
    assert abs(gerber_probe[0]["perimeter_mm"]
               - (math.pi + 2)) < 1e-6
    assert abs(gerber_probe[0]["centroid_y_mm"]
               + 4 / (3 * math.pi)) < 1e-6
    assert notes["source_arc_pour_area_perimeter"]
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    assert _match_pour_regions(empty, [], 0.01) is None


def test_source_arc_pour_exact_centroid():
    # Round NL：单环源弧边轮廓精确质心（r=1000mil=25.4mm）。
    # 半圆 CCW 隆起在下、CW 在上，质心 y 符号随之翻转、面积
    # 不变；四分之一圆盘质心 (4r/(3π), 4r/(3π))；双半圆整圆
    # 质心即圆心；直边+弧边混合（方块+右侧半圆帽）按两部分
    # 一阶矩合成对账。
    r = 25.4
    offset = 4 * r / (3 * math.pi)
    _a, _p, _n, centroid, _e = _parse_source_arc_pour_probe(
        [[-1000, 0, "ARC", 180, 1000, 0, "L", -1000, 0]])
    assert abs(centroid[0]) < 1e-9
    assert abs(centroid[1] + offset) < 1e-9
    _a, _p, _n, centroid, _e = _parse_source_arc_pour_probe(
        [[-1000, 0, "ARC", -180, 1000, 0, "L", -1000, 0]])
    assert abs(centroid[0]) < 1e-9
    assert abs(centroid[1] - offset) < 1e-9
    _a, _p, _n, centroid, _e = _parse_source_arc_pour_probe(
        [[1000, 0, "ARC", 90, 0, 1000, "L", 0, 0, 1000, 0]])
    assert abs(centroid[0] - offset) < 1e-9
    assert abs(centroid[1] - offset) < 1e-9
    _a, _p, _n, centroid, _e = _parse_source_arc_pour_probe(
        [[1000, 0, "ARC", 180, -1000, 0, "ARC", 180, 1000, 0]])
    assert abs(centroid[0]) < 1e-9
    assert abs(centroid[1]) < 1e-9
    area, _p, _n, centroid, _e = _parse_source_arc_pour_probe(
        [[0, 0, 1000, 0, "ARC", 180, 1000, 1000,
          "L", 0, 1000, 0, 0]])
    cap_r = r / 2
    cap_area = math.pi * cap_r ** 2 / 2
    assert abs(area - (r * r + cap_area)) < 1e-9
    expect_x = (
        r * r * (r / 2)
        + cap_area * (r + 4 * cap_r / (3 * math.pi))
    ) / area
    assert abs(centroid[0] - expect_x) < 1e-9
    assert abs(centroid[1] - r / 2) < 1e-9


def test_gerber_arc_region_exact_centroid():
    # Round NL：单环弧边 Gerber region 精确质心（r=1mm）。
    # G03 半圆隆起在下、G02 在上，质心 y 符号翻转；四分之一
    # 圆盘；起点=终点整圆质心即 I/J 圆心（偏移圆心案例）；
    # 直边+弧边混合（方块+右侧半圆帽）一阶矩合成对账。
    offset = 4 / (3 * math.pi)
    for code, sign in (("G03", -1), ("G02", 1)):
        layer = _layer(
            "G36*\nG01X-100000Y0D02*\n"
            f"{code}X100000Y0I100000J0D01*\n"
            "G01X-100000Y0D01*\nG37*\nM02*\n")
        _a, _p, _n, centroid, _e = _gerber_arc_region_metrics(
            layer.regions[0], 0.01)
        assert abs(centroid[0]) < 1e-12
        assert abs(centroid[1] - sign * offset) < 1e-12
    layer = _layer(
        "G36*\nG01X100000Y0D02*\n"
        "G03X0Y100000I-100000J0D01*\n"
        "G01X0Y0D01*\nX100000Y0D01*\nG37*\nM02*\n")
    _a, _p, _n, centroid, _e = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    assert abs(centroid[0] - offset) < 1e-12
    assert abs(centroid[1] - offset) < 1e-12
    layer = _layer(
        "G36*\nG01X200000Y100000D02*\n"
        "G03X200000Y100000I-100000J0D01*\nG37*\nM02*\n")
    _a, _p, _n, centroid, _e = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    assert abs(centroid[0] - 1.0) < 1e-12
    assert abs(centroid[1] - 1.0) < 1e-12
    layer = _layer(
        "G36*\nG01X0Y0D02*\nX100000Y0D01*\n"
        "G03X100000Y100000I0J50000D01*\n"
        "G01X0Y100000D01*\nX0Y0D01*\nG37*\nM02*\n")
    area, _p, _n, centroid, _e = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    cap_area = math.pi * 0.5 ** 2 / 2
    assert abs(area - (1.0 + cap_area)) < 1e-12
    expect_x = (
        0.5 + cap_area * (1.0 + 4 * 0.5 / (3 * math.pi))
    ) / area
    assert abs(centroid[0] - expect_x) < 1e-12
    assert abs(centroid[1] - 0.5) < 1e-12


def test_arc_pour_matching_exact_and_mismatch_deltas():
    # Round NL：同层同几何弧边源浇铜与弧边 Gerber region 精确
    # 匹配（matched 披露、无 unmatched/mismatch 键）；同质心
    # 面积/周长超差配对为 mismatch 并披露差值（Gerber−源）；
    # 全程只披露、不产生 finding（_match_pour_regions 无
    # findings 返回）。
    with tempfile.TemporaryDirectory() as tmpdir:
        model = load_pcb(_arc_probe_pcb(tmpdir))
    # 与源四分之一圆盘同几何：圆心 (0, 25.4)，G03 弧
    # (0,0)→(25.4,25.4)，直边回 (0,25.4)→(0,0)。
    layer = _layer(
        "G36*\nG01X0Y0D02*\n"
        "G03X2540000Y2540000I0J2540000D01*\n"
        "G01X0Y2540000D01*\nX0Y0D01*\nG37*\nM02*\n")
    notes = _match_pour_regions(
        model, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["matched_count"] == 1
    assert "unmatched_source_pour_count" not in notes
    assert "unmatched_gerber_region_count" not in notes
    assert "area_perimeter_mismatch_count" not in notes
    assert notes["arc_pour_matching"]["matched_count"] == 1
    assert notes["arc_pour_matching"]["mismatch_deltas"] == []
    # 同质心超差：源弧边探针面积/周长人为放大，质心与 Gerber
    # 半圆（r=1，质心 (0, −4/(3π))）重合。
    model = PcbModel(path="probe", components={}, pads=[], holes=[])
    model.arc_pour_probes = [ArcPourProbe(
        layer_id="1", kind="POUR", area_mm2=2.0,
        perimeter_mm=6.0, arc_segment_count=1,
        centroid_mm=(0.0, -4 / (3 * math.pi)), edge_count=2,
    )]
    layer = _layer(
        "G36*\nG01X-100000Y0D02*\n"
        "G03X100000Y0I100000J0D01*\n"
        "G01X-100000Y0D01*\nG37*\nM02*\n")
    notes = _match_pour_regions(
        model, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["matched_count"] == 0
    assert notes["area_perimeter_mismatch_count"] == 1
    arc_matching = notes["arc_pour_matching"]
    assert arc_matching["area_perimeter_mismatch_count"] == 1
    assert arc_matching["unmatched_source_arc_pour_count"] == 0
    assert arc_matching["unmatched_gerber_arc_region_count"] == 0
    deltas = arc_matching["mismatch_deltas"]
    assert len(deltas) == 1
    assert abs(deltas[0]["area_delta_mm2"]
               - (math.pi / 2 - 2.0)) < 1e-6
    assert abs(deltas[0]["perimeter_delta_mm"]
               - (math.pi + 2 - 6.0)) < 1e-6
    assert deltas[0]["centroid_delta_mm"] == 0.0
    assert deltas[0]["source_arc"] is True
    assert deltas[0]["gerber_arc"] is True


# ---------------------------------------------------------------------------
# G74/G75 象限模式与多环弧边 region（Round NM：只披露）
# ---------------------------------------------------------------------------

def test_g74_g75_quadrant_mode_region_and_bbox():
    # Round NM：G75 多象限（及未声明的既有口径）弧边起点=终点
    # 按整圆；G74 单象限起点=终点不按整圆、扫掠超 90° 不可判，
    # 一律降级不猜。G74 四分之一圆（扫掠恰 90°）仍可判。
    full = (
        "G36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG37*\nM02*\n"
    )
    for prefix in ("", "G75*\n"):
        layer = _layer(prefix + full)
        assert layer.regions[0].arc_edges[0][4] is False
        area, perimeter, _a, centroid, _e = (
            _gerber_arc_region_metrics(layer.regions[0], 0.01)
        )
        assert abs(area - math.pi) < 1e-12
        assert abs(perimeter - 2 * math.pi) < 1e-12
        assert abs(centroid[0]) < 1e-12
        assert abs(centroid[1]) < 1e-12
    layer = _layer("G74*\n" + full)
    assert layer.regions[0].arc_edges[0][4] is True
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    # G74 降级进 arc_or_unclosed 计数，不进匹配、不报 finding。
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["arc_or_unclosed_region_count"] == 1
    assert notes["matched_count"] == 0
    assert "gerber_arc_region_area_perimeter" not in notes
    # G74 四分之一圆盘可判，解析值同 NL。
    layer = _layer(
        "G74*\nG36*\nG01X100000Y0D02*\n"
        "G03X0Y100000I-100000J0D01*\n"
        "G01X0Y0D01*\nX100000Y0D01*\nG37*\nM02*\n")
    area, _p, _a, centroid, _e = _gerber_arc_region_metrics(
        layer.regions[0], 0.01)
    offset = 4 / (3 * math.pi)
    assert abs(area - math.pi / 4) < 1e-12
    assert abs(centroid[0] - offset) < 1e-12
    assert abs(centroid[1] - offset) < 1e-12
    # G74 半圆扫掠 180° 超单象限，不可判。
    layer = _layer(
        "G74*\nG36*\nG01X-100000Y0D02*\n"
        "G03X100000Y0I100000J0D01*\n"
        "G01X-100000Y0D01*\nG37*\nM02*\n")
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    # bbox 同口径：G74 起点=终点不采样整圆、半圆退回弦；
    # G75 整圆/半圆采样不变。绘制段钉住 single_quadrant。
    def track_bbox(prefix, arc_line):
        layer = _layer(
            prefix + "G04 Track Start*\nG54D13*\n"
            "G01X0Y0D02*\n" + arc_line + "G04 Track End*\nM02*\n")
        return layer, _top_layer_summary(layer)["bbox_mm"]

    layer, bbox = track_bbox("G74*\n", "G03X0Y0I100000J0D01*\n")
    assert bbox == [0.0, 0.0, 0.0, 0.0]
    assert layer.drawn_track_segments[0].single_quadrant is True
    layer, bbox = track_bbox("G75*\n", "G03X0Y0I100000J0D01*\n")
    assert bbox == [0.0, -1.0, 2.0, 1.0]
    assert layer.drawn_track_segments[0].single_quadrant is False
    _layer74, bbox = track_bbox(
        "G74*\n", "G03X200000Y0I100000J0D01*\n")
    assert bbox == [0.0, 0.0, 2.0, 0.0]
    _layer75, bbox = track_bbox(
        "G75*\n", "G03X200000Y0I100000J0D01*\n")
    assert bbox == [0.0, -1.0, 2.0, 0.0]


def test_g74_g75_mode_switch_mid_file():
    # Round NM：象限模式 modal，文件内切换逐弧边生效——同一
    # 整圆几何 G74 下降级、切 G75 后可判、切回 G74 再降级；
    # region 内切换逐边钉住（四段四分之一弧拼整圆）。
    full = (
        "G36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG37*\n"
    )
    layer = _layer("G74*\n" + full + "G75*\n" + full
                   + "G74*\n" + full + "M02*\n")
    assert [region.arc_edges[0][4] for region in layer.regions] == [
        True, False, True]
    assert _gerber_arc_region_metrics(layer.regions[0], 0.01) is None
    area, _p, _a, _c, _e = _gerber_arc_region_metrics(
        layer.regions[1], 0.01)
    assert abs(area - math.pi) < 1e-12
    assert _gerber_arc_region_metrics(layer.regions[2], 0.01) is None
    # region 内切换：首边 G74 四分之一弧，其余 G75，四边拼
    # 整圆 r=1，面积/周长/质心解析值对账，逐边标记钉住。
    layer = _layer(
        "G74*\nG36*\nG01X100000Y0D02*\n"
        "G03X0Y100000I-100000J0D01*\n"
        "G75*\nG03X-100000Y0I0J-100000D01*\n"
        "G03X0Y-100000I100000J0D01*\n"
        "G03X100000Y0I0J100000D01*\nG37*\nM02*\n")
    assert [edge[4] for edge in layer.regions[0].arc_edges] == [
        True, False, False, False]
    area, perimeter, arcs, centroid, _e = (
        _gerber_arc_region_metrics(layer.regions[0], 0.01))
    assert arcs == 4
    assert abs(area - math.pi) < 1e-12
    assert abs(perimeter - 2 * math.pi) < 1e-12
    assert abs(centroid[0]) < 1e-12
    assert abs(centroid[1]) < 1e-12


def _circle_ring(cx, radius, code):
    x = int(round((cx + radius) * 100000))
    i = int(round(-radius * 100000))
    return f"G01X{x}Y0D02*\n{code}X{x}Y0I{i}J0D01*\n"


def test_multi_ring_arc_region_net_area_centroid_disclosure():
    # Round NM：多环弧边 region 嵌套/环向可判时披露精确净
    # 面积/质心（外减挖空、带符号合成），不进浇铜匹配、不计
    # unmatched、不报 finding。外圆 r=2 CCW、挖空 r=1 CW
    # 圆心 (0.5,0)：净面积 3π、周长和 6π、质心 (-1/6, 0)。
    layer = _layer(
        "G75*\nG36*\n" + _circle_ring(0, 2, "G03")
        + _circle_ring(0.5, 1, "G02") + "G37*\nM02*\n")
    area, perimeter, arcs, centroid, rings = (
        _gerber_multi_ring_arc_region_metrics(layer.regions[0], 0.01))
    assert (arcs, rings) == (2, 2)
    assert abs(area - 3 * math.pi) < 1e-12
    assert abs(perimeter - 6 * math.pi) < 1e-12
    assert abs(centroid[0] + 1 / 6) < 1e-12
    assert abs(centroid[1]) < 1e-12
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["multi_ring_arc_region_count"] == 1
    assert notes["matched_count"] == 0
    assert "arc_or_unclosed_region_count" not in notes
    assert "multi_ring_region_count" not in notes
    assert "unmatched_gerber_region_count" not in notes
    assert "arc_pour_matching" not in notes
    probe = notes["gerber_multi_ring_arc_region_area_perimeter"]
    assert len(probe) == 1
    assert abs(probe[0]["area_mm2"] - 3 * math.pi) < 1e-6
    assert abs(probe[0]["centroid_x_mm"] + 1 / 6) < 1e-6
    assert probe[0]["ring_count"] == 2
    assert "not included in pour matching" in (
        notes["multi_ring_arc_region_note"])
    # 外环 CW、挖空 CCW（环向整体翻转）净值不变。
    layer = _layer(
        "G36*\n" + _circle_ring(0, 2, "G02")
        + _circle_ring(0.5, 1, "G03") + "G37*\nM02*\n")
    area, _p, _a, centroid, _r = (
        _gerber_multi_ring_arc_region_metrics(layer.regions[0], 0.01))
    assert abs(area - 3 * math.pi) < 1e-12
    assert abs(centroid[0] + 1 / 6) < 1e-12
    # 两孤岛同向：净面积为和，质心居中。
    layer = _layer(
        "G36*\n" + _circle_ring(0, 1, "G03")
        + _circle_ring(4, 1, "G03") + "G37*\nM02*\n")
    area, perimeter, _a, centroid, _r = (
        _gerber_multi_ring_arc_region_metrics(layer.regions[0], 0.01))
    assert abs(area - 2 * math.pi) < 1e-12
    assert abs(perimeter - 4 * math.pi) < 1e-12
    assert abs(centroid[0] - 2.0) < 1e-12
    # 三环嵌套（外 r=3、挖空 r=2、孤岛 r=1，同心）：净 6π。
    layer = _layer(
        "G36*\n" + _circle_ring(0, 3, "G03")
        + _circle_ring(0, 2, "G02") + _circle_ring(0, 1, "G03")
        + "G37*\nM02*\n")
    area, _p, _a, centroid, rings = (
        _gerber_multi_ring_arc_region_metrics(layer.regions[0], 0.01))
    assert rings == 3
    assert abs(area - 6 * math.pi) < 1e-12
    assert abs(centroid[0]) < 1e-12
    assert abs(centroid[1]) < 1e-12
    # 直边外框 + 弧边挖空：方框 4x4 CCW 减 r=1 圆，质心居中。
    layer = _layer(
        "G36*\nG01X-200000Y-200000D02*\nG01X200000Y-200000D01*\n"
        "G01X200000Y200000D01*\nG01X-200000Y200000D01*\n"
        "G01X-200000Y-200000D01*\n"
        + _circle_ring(0, 1, "G02") + "G37*\nM02*\n")
    area, perimeter, arcs, centroid, _r = (
        _gerber_multi_ring_arc_region_metrics(layer.regions[0], 0.01))
    assert arcs == 1
    assert abs(area - (16 - math.pi)) < 1e-12
    assert abs(perimeter - (16 + 2 * math.pi)) < 1e-12
    assert abs(centroid[0]) < 1e-12
    assert abs(centroid[1]) < 1e-12


def test_multi_ring_arc_region_ambiguous_downgraded():
    # Round NM 降级口径：环向与嵌套不一致、环界相交/相切、
    # 缺 I/J、G74 整圆环、环未闭合、G36 无 G37，一律不判，
    # 保留 arc_or_unclosed 计数，不猜挖空/孤岛语义。
    bodies = [
        # 嵌套同向（挖空未反向）
        _circle_ring(0, 2, "G03") + _circle_ring(0, 1, "G03"),
        # 孤岛反向
        _circle_ring(0, 1, "G03") + _circle_ring(4, 1, "G02"),
        # 环界相交
        _circle_ring(0, 2, "G03") + _circle_ring(2, 2, "G02"),
        # 挖空与外环相切
        _circle_ring(0, 2, "G03") + _circle_ring(1, 1, "G02"),
        # 缺 I/J
        _circle_ring(0, 2, "G03")
        + "G01X100000Y0D02*\nG02X100000Y0D01*\n",
        # 第二环未闭合（首尾不重合）
        _circle_ring(0, 2, "G03")
        + "G01X0Y0D02*\nG01X100000Y0D01*\nG01X100000Y100000D01*\n",
        # 端点不在圆上
        _circle_ring(0, 2, "G03")
        + "G01X100000Y0D02*\nG02X200000Y0I-100000J0D01*\n"
        + "G01X100000Y0D01*\n",
    ]
    for body in bodies:
        layer = _layer("G36*\n" + body + "G37*\nM02*\n")
        assert _gerber_multi_ring_arc_region_metrics(
            layer.regions[0], 0.01) is None, body
    # G74 下整圆环不可判，多环同样降级。
    layer = _layer(
        "G74*\nG36*\n" + _circle_ring(0, 2, "G03")
        + _circle_ring(0, 1, "G02") + "G37*\nM02*\n")
    assert _gerber_multi_ring_arc_region_metrics(
        layer.regions[0], 0.01) is None
    # G36 无 G37 收尾：unclosed 降级并进 arc_or_unclosed 计数。
    layer = _layer(
        "G36*\n" + _circle_ring(0, 2, "G03")
        + _circle_ring(0, 1, "G02") + "M02*\n")
    assert layer.regions[0].unclosed is True
    assert _gerber_multi_ring_arc_region_metrics(
        layer.regions[0], 0.01) is None
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["arc_or_unclosed_region_count"] == 1
    assert "multi_ring_arc_region_count" not in notes
    assert "gerber_multi_ring_arc_region_area_perimeter" not in notes


# ---------------------------------------------------------------------------
# clear 极性弧边 region 精确面积/质心披露（Round NN：只披露）
# ---------------------------------------------------------------------------

def test_clear_arc_region_single_ring_exact_disclosure_only():
    # Round NN：%LPC% clear 弧边 region 环集与 dark 分开保留，单环
    # 精确面积/周长/质心只在 pour_comparison 动态披露，不进匹配、
    # 不计 unmatched、不报 finding；既有 clear_region_count 不变。
    layer = _layer(
        "G75*\n%LPC*%\nG36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG37*\n%LPD*%\nM02*\n")
    assert layer.regions == ()
    assert layer.clear_region_count == 1
    assert layer.clear_primitive_count == 1
    assert len(layer.clear_regions) == 1
    region = layer.clear_regions[0]
    assert region.arc is True and region.unclosed is False
    assert len(region.rings) == 1
    assert len(region.arc_edges) == 1
    area, perimeter, arcs, centroid, _e = _gerber_arc_region_metrics(
        region, 0.01)
    assert arcs == 1
    assert abs(area - math.pi) < 1e-12
    assert abs(perimeter - 2 * math.pi) < 1e-12
    assert abs(centroid[0]) < 1e-12 and abs(centroid[1]) < 1e-12
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["clear_region_count"] == 1
    assert notes["clear_arc_region_count"] == 1
    assert "clear_multi_ring_arc_region_count" not in notes
    assert notes["matched_count"] == 0
    assert notes["gerber_region_count"] == 0
    assert "unmatched_gerber_region_count" not in notes
    assert "unmatched_source_pour_count" not in notes
    assert "arc_pour_matching" not in notes
    assert "gerber_arc_region_area_perimeter" not in notes
    probes = notes["gerber_clear_arc_region_area_perimeter"]
    assert len(probes) == 1
    assert abs(probes[0]["area_mm2"] - math.pi) < 1e-6
    assert abs(probes[0]["perimeter_mm"] - 2 * math.pi) < 1e-6
    assert probes[0]["arc_segment_count"] == 1
    assert abs(probes[0]["centroid_x_mm"]) < 1e-6
    assert abs(probes[0]["centroid_y_mm"]) < 1e-6
    assert "not included in pour matching" in notes["clear_arc_region_note"]


def test_clear_arc_region_multi_ring_net_disclosure_only():
    # Round NN：clear 极性多环弧边 region 复用 NM 安全子集（嵌套
    # 深度 + 环向一致），净面积/质心只披露，不进匹配/不计数 unmatched。
    layer = _layer(
        "G75*\n%LPC*%\nG36*\n" + _circle_ring(0, 2, "G03")
        + _circle_ring(0.5, 1, "G02") + "G37*\n%LPD*%\nM02*\n")
    assert layer.regions == ()
    assert layer.clear_region_count == 1
    assert len(layer.clear_regions) == 1
    region = layer.clear_regions[0]
    assert len(region.rings) == 2 and region.arc is True
    area, perimeter, arcs, centroid, rings = (
        _gerber_multi_ring_arc_region_metrics(region, 0.01))
    assert (arcs, rings) == (2, 2)
    assert abs(area - 3 * math.pi) < 1e-12
    assert abs(perimeter - 6 * math.pi) < 1e-12
    assert abs(centroid[0] + 1 / 6) < 1e-12
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["clear_region_count"] == 1
    assert notes["clear_arc_region_count"] == 1
    assert notes["clear_multi_ring_arc_region_count"] == 1
    assert notes["matched_count"] == 0
    assert notes["gerber_region_count"] == 0
    assert "unmatched_gerber_region_count" not in notes
    assert "unmatched_source_pour_count" not in notes
    assert "arc_pour_matching" not in notes
    assert "multi_ring_arc_region_count" not in notes
    assert "gerber_multi_ring_arc_region_area_perimeter" not in notes
    assert "clear_region_count" in notes
    probes = notes["gerber_clear_multi_ring_arc_region_area_perimeter"]
    assert len(probes) == 1
    assert abs(probes[0]["area_mm2"] - 3 * math.pi) < 1e-6
    assert abs(probes[0]["centroid_x_mm"] + 1 / 6) < 1e-6
    assert probes[0]["ring_count"] == 2


def test_clear_arc_region_ambiguous_and_unmapped_stay_downgraded():
    # Round NN：clear 弧边不可判/退化（缺 I/J、端点不在圆上、
    # G74 整圆环、未闭合、嵌套/环向不可判、未映射层）一律保留
    # clear_region_count 降级，不披露、不猜。
    bodies = [
        # 缺 I/J
        "G36*\nG01X100000Y0D02*\nG03X100000Y0D01*\nG37*\n",
        # 端点不在圆上
        "G36*\nG01X100000Y0D02*\n"
        "G03X200000Y0I-100000J0D01*\nG37*\n",
        # G74 整圆环
        "G74*\nG36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG75*\nG37*\n",
        # 多环嵌套同向（环向与深度不一致）
        "G36*\n" + _circle_ring(0, 2, "G03")
        + _circle_ring(0, 1, "G03") + "G37*\n",
        # 多环孤岛反向
        "G36*\n" + _circle_ring(0, 1, "G03")
        + _circle_ring(4, 1, "G02") + "G37*\n",
    ]
    empty = PcbModel(path="probe", components={}, pads=[], holes=[])
    for body in bodies:
        layer = _layer("%LPC*%\n" + body + "%LPD*%\nM02*\n")
        assert layer.regions == () and layer.clear_region_count == 1, body
        assert len(layer.clear_regions) == 1, body
        notes = _match_pour_regions(
            empty, [(layer, "1", "TOP:Top Layer")], 0.01)
        assert notes["clear_region_count"] == 1, body
        assert "clear_arc_region_count" not in notes, body
        assert "clear_multi_ring_arc_region_count" not in notes, body
        assert "gerber_clear_arc_region_area_perimeter" not in notes, body
        assert (
            "gerber_clear_multi_ring_arc_region_area_perimeter"
            not in notes), body
        assert "clear_arc_region_note" not in notes, body
        assert notes["matched_count"] == 0, body
        assert "arc_pour_matching" not in notes, body
    # 未闭合 clear region（G36 无 G37）：解析保留但 marked unclosed，
    # 降级不披露。
    layer = _layer(
        "%LPC*%\nG36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nM02*\n")
    assert layer.clear_region_count == 1
    assert len(layer.clear_regions) == 1
    assert layer.clear_regions[0].unclosed is True
    notes = _match_pour_regions(
        empty, [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["clear_region_count"] == 1
    assert "clear_arc_region_count" not in notes
    # 未映射层 clear region：只保留既有 unmapped_clear 降级计数。
    notes = _match_pour_regions(
        empty, [], 0.01,
        unmapped_clear_region_count=layer.clear_region_count)
    assert notes["clear_region_count"] == 1
    assert "clear_arc_region_count" not in notes


def test_clear_arc_disclosure_keeps_dark_matching_and_counts_unchanged():
    # Round NN：dark region 仍只进 layer.regions；clear 弧边另存
    # 只披露，不改变 dark 匹配/计数/unmatched 口径。
    layer = _region_layer(
        "G36*\nG01X0Y0D02*\nG01X0Y500000D01*\n"
        "G01X500000Y500000D01*\nG01X500000Y0D01*\n"
        "G01X0Y0D01*\nG37*\n"
        "%LPC*%\nG75*\nG36*\nG01X100000Y0D02*\n"
        "G03X100000Y0I-100000J0D01*\nG37*\n%LPD*%\n")
    assert len(layer.regions) == 1
    assert len(layer.clear_regions) == 1
    assert layer.region_count == 2
    assert layer.clear_region_count == 1
    notes = _match_pour_regions(
        _pour_model(), [(layer, "1", "TOP:Top Layer")], 0.01)
    assert notes["source_pour_count"] == 1
    assert notes["gerber_region_count"] == 1
    assert notes["matched_count"] == 1
    assert notes["clear_region_count"] == 1
    assert notes["clear_arc_region_count"] == 1
    assert "area_perimeter_mismatch_count" not in notes
    assert "unmatched_source_pour_count" not in notes
    assert "unmatched_gerber_region_count" not in notes
    assert "arc_pour_matching" not in notes


# ---------------------------------------------------------------------------
# 畸形变换输入（Round NV：严格 angle/mirror + coverage 动态键）
# ---------------------------------------------------------------------------

def _transform_probe_pcb(tmpdir: str) -> Path:
    """合成源工程：PCB COMPONENT 变换输入各形态。

    c1 angle/isMirror 畸形；c2 angle/isMirror 为 None（未设，
    回退字段不读）；c3 只给 rotation/mirror 回退字段且畸形；
    c4 合法 90/true；c5 bool 角；c6 合法主字段遮蔽畸形
    回退字段（不读、不计数）。
    """
    def record(kind, body, head=None):
        the_head = {"type": kind, "ticket": 1}
        if head:
            the_head.update(head)
        return (json.dumps(the_head) + "||"
                + json.dumps(body) + "|")

    def component(cid, designator, **fields):
        body = {"x": 1000, "y": 2000}
        body.update(fields)
        return [
            record("COMPONENT", body, {"id": cid}),
            record("ATTR", {"key": "Designator",
                            "parentId": cid, "value": designator}),
        ]

    lines = [record("DOCHEAD", {"docType": "PCB"})]
    lines += component("c1", "U1", angle="90", isMirror="false")
    lines += component("c2", "U2", angle=None, rotation="180",
                       isMirror=None, mirror="true")
    lines += component("c3", "U3", rotation=float("nan"), mirror=1)
    lines += component("c4", "U4", angle=90, isMirror=True)
    lines += component("c5", "U5", angle=True)
    lines += component("c6", "U6", angle=45.5, rotation="junk",
                       isMirror=False, mirror="junk")
    path = Path(tmpdir) / "transform-probe.epcb2"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_malformed_transform_inputs_counted_not_guessed():
    # Round NV：与 check1/check2/extract 同口径——角只认有限
    # JSON 数字（非 bool），镜像只认 JSON true；None 未设计数
    # 0；畸形计数并回退既有默认（0.0/非镜像），不猜几何。
    # 回退链只对实际取用的值计数：c2 的 rotation/mirror 与
    # c6 被遮蔽的回退字段均不读、不双计。
    baseline = load_pcb(PCB)
    assert baseline.malformed_rotation_inputs == 0
    assert baseline.malformed_mirror_inputs == 0
    with tempfile.TemporaryDirectory() as tmpdir:
        model = load_pcb(_transform_probe_pcb(tmpdir))
    # rotation 畸形：c1 "90"、c3 NaN、c5 True，共 3。
    assert model.malformed_rotation_inputs == 3
    # mirror 畸形：c1 "false"、c3 1，共 2。
    assert model.malformed_mirror_inputs == 2
    by_designator = {c.designator: c
                     for c in model.components.values()}
    assert by_designator["U1"].rotation == 0.0
    assert by_designator["U1"].mirror is False
    assert by_designator["U2"].rotation == 0.0
    assert by_designator["U2"].mirror is False
    assert by_designator["U3"].rotation == 0.0
    assert by_designator["U3"].mirror is False
    assert by_designator["U4"].rotation == 90.0
    assert by_designator["U4"].mirror is True
    assert by_designator["U5"].rotation == 0.0
    assert by_designator["U6"].rotation == 45.5
    assert by_designator["U6"].mirror is False


def test_malformed_transform_inputs_coverage_dynamic_keys():
    # Round NV：计数进 coverage 同名动态键（与 check1/check2/
    # extract 一致），非零才出现；零畸形基线 coverage 无此
    # 两键、schema 不变（23 精确基线未改全过另证）。
    baseline = check_production(PRODUCTION, PCB)
    assert "malformed_rotation_inputs" not in baseline["coverage"]
    assert "malformed_mirror_inputs" not in baseline["coverage"]
    with tempfile.TemporaryDirectory() as tmpdir:
        result = check_production(
            PRODUCTION, _transform_probe_pcb(tmpdir))
    assert result["coverage"]["malformed_rotation_inputs"] == 3
    assert result["coverage"]["malformed_mirror_inputs"] == 2


def _run_all():
    # YJ：本文件此前无 __main__ 入口、plain
    # runner 直跑为空转 rc=0，三条陈旧期望
    # 长期未暴露。现同 test_kicad 自动收集
    # test_* 全跑，plain runner 真绿才算绿。
    # 本模块过滤+72 对账（YK，YJ 交叉残
    # 留）：只收本模块定义的 test_*（导入
    # 的同名 callable 不混入），收集数与
    # README 分项 72 计数对账（只核收集
    # 数、不核名字集，YO 降表述：名字
    # 集须另维护清单与用例同步、收益
    # 仅防等量增删互换，故降为计数
    # 门），增删
    # 用例须
    # 同步更新此数与 README。
    tests = sorted(
        name for name, value in globals().items()
        if name.startswith("test_")
        and callable(value)
        and getattr(value, "__module__", None)
        == __name__)
    assert len(tests) == 72, len(tests)
    for name in tests:
        globals()[name]()
        print(f"PASS {name}")
    print(f"{len(tests)} check4 coverage audit tests passed")


if __name__ == "__main__":
    _run_all()
