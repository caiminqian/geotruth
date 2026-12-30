"""检查③的 KiCad ``.kicad_pcb`` 直解与两套走线建模口径测试。

语料是仓库外的 SHT40 FPC 项目（逐字节复制到
``tests/fixtures/kicad/``）：

- ``sht40-bare-accident.kicad_pcb``：裸芯片版，10 个焊盘、13 条走线；
- ``sht40-mod-fixed.kicad_pcb``：模块版修复稿，8 个焊盘、8 条走线。

判定复用 ``geotruth.check3.scan_elements``，不另写阈值或短路规则。
默认 ``centerline`` 口径保留 check3 对 .epcb2 的既有语义（线中心距），
另提供 ``track_width="copper"``，把走线宽度展开成矩形，验证铜包络是否
真的接触。这里的断言同时覆盖两者：无论采用哪种几何解释，修复版都必须
是 0，事故版至少要留下可解释的 HARD；不允许靠调低阈值制造“干净”。

运行：``python3 tests/test_kicad.py``（无需 pytest），或由测试发现器导入
本文件后执行 ``test_*`` 函数。
"""

from __future__ import annotations

import atexit
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

# 测试临时文件清理（Round UL，UK 交叉残留）：
# 各用例 write/check 辅助以 delete=False 建临时
# .kicad_pcb 后从不删除，整套跑完在 /tmp 累积
# 数百文件。现统一登记路径、退出时清理。登记
# 改局部（Round UM，UL 交叉残留）：此前
# monkeypatch 全局 tempfile.NamedTemporaryFile，
# 同进程其它测试模块一并被登记；现本模块调用
# 点改走 _tracked_named_temporary_file 辅助，
# 全局 tempfile 不动。
_TEMP_PATHS: list[str] = []


def _tracked_named_temporary_file(*args, **kwargs):
    handle = tempfile.NamedTemporaryFile(*args, **kwargs)
    _TEMP_PATHS.append(handle.name)
    return handle


def _cleanup_temp_files() -> None:
    for path in _TEMP_PATHS:
        try:
            os.unlink(path)
        except OSError:
            pass


def _cleanup_temp_file(path: str) -> None:
    # 单文件清理（Round UN，UM 交叉残留）：用例
    # 内断言清理此前调全量 _cleanup_temp_files，
    # 把其它用例登记文件一并删掉、断言不隔离。
    # 现只删本文件并摘登记，全量清理只留 atexit。
    try:
        os.unlink(path)
    except OSError:
        pass
    while path in _TEMP_PATHS:
        _TEMP_PATHS.remove(path)


atexit.register(_cleanup_temp_files)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import kicad
from geotruth.check3 import summarize_elements


FIXTURES = Path(__file__).parent / "fixtures" / "kicad"
ACCIDENT = FIXTURES / "sht40-bare-accident.kicad_pcb"
FIXED = FIXTURES / "sht40-mod-fixed.kicad_pcb"


def _close(a: float, b: float, eps: float = 1e-6) -> bool:
    return abs(a - b) <= eps


def _point_close(a, b, eps: float = 1e-6) -> bool:
    return _close(a.x, b.x, eps) and _close(a.y, b.y, eps)


def _pad(board, footprint: str, pad_id: str):
    for pad in board.pads:
        if pad.footprint == footprint and pad.id == pad_id:
            return pad
    raise AssertionError(f"缺少焊盘 {footprint}:{pad_id}")


def _trace(board, net: str, start=None, end=None):
    for trace in board.traces:
        if trace.net != net:
            continue
        if start is not None and (trace.start.x != start[0]
                                  or trace.start.y != start[1]):
            continue
        if end is not None and (trace.end.x != end[0]
                                or trace.end.y != end[1]):
            continue
        return trace
    raise AssertionError(f"缺少走线 net={net!r} start={start!r} end={end!r}")


# ---------------------------------------------------------------------------
# 模型层
# ---------------------------------------------------------------------------


def test_parse_inventory_counts():
    accident = kicad.parse_kicad_pcb(ACCIDENT)
    fixed = kicad.parse_kicad_pcb(FIXED)

    # 板框 gr_rect stroke width 0.1 非零披露
    # （Round VX）：两 fixture 板框线宽均非
    # 零，此前静默，现入 summary 计数。两
    # fixture 板框 gr_rect 缺 uuid 披露一
    # （Round XP 图形图元 uuid 必备性）。
    assert kicad.summarize_board(accident) == {
        "pads": 10,
        "traces": 13,
        "vias": 0,
        "nets": 5,
        "copper_layers": 2,
        "board_edge_unknown_count": 1,
        "board_edge_nonzero_stroke_count": 1,
    }
    assert kicad.summarize_board(fixed) == {
        "pads": 8,
        "traces": 8,
        "vias": 0,
        "nets": 5,
        "copper_layers": 2,
        "board_edge_unknown_count": 1,
        "board_edge_nonzero_stroke_count": 1,
    }
    # Cu layers in both files are F.Cu = 0 and B.Cu = 31.
    assert fixed.copper_layer_names == ("F.Cu", "B.Cu")
    assert accident.copper_layer_names == ("F.Cu", "B.Cu")
    assert [t.identifier for t in accident.traces] == [f"segment:{i}" for i in range(1, 14)]
    assert [t.identifier for t in fixed.traces] == [f"segment:{i}" for i in range(1, 9)]
    assert sorted(set(p.net for p in accident.pads)) == ["3V3", "GND", "SCL", "SDA"]
    assert [(p.footprint, p.id, p.net) for p in fixed.pads] == [("SHT40-MOD-4P-2.54", "1", "3V3"), ("SHT40-MOD-4P-2.54", "2", "GND"), ("SHT40-MOD-4P-2.54", "3", "SDA"), ("SHT40-MOD-4P-2.54", "4", "SCL"), ("J1-4P-TH-2.54", "1", "GND"), ("J1-4P-TH-2.54", "2", "3V3"), ("J1-4P-TH-2.54", "3", "SDA"), ("J1-4P-TH-2.54", "4", "SCL")]
    assert [(p.footprint, p.id, p.net) for p in accident.pads] == [("SHT40-DFN-4", "1", "SDA"), ("SHT40-DFN-4", "2", "SCL"), ("SHT40-DFN-4", "3", "3V3"), ("SHT40-DFN-4", "4", "GND"), ("C-0603", "1", "3V3"), ("C-0603", "2", "GND"), ("J1-4P-TH-2.54", "1", "3V3"), ("J1-4P-TH-2.54", "2", "GND"), ("J1-4P-TH-2.54", "3", "SDA"), ("J1-4P-TH-2.54", "4", "SCL")]
    assert [t.net for t in fixed.traces] == ["3V3", "3V3", "GND", "GND", "SDA", "SDA", "SCL", "SCL"]
    assert [t.net for t in accident.traces] == ["SDA", "SDA", "SDA", "GND", "GND", "3V3", "3V3", "3V3", "SCL", "SCL", "SCL", "3V3", "GND"]
    assert [t.width_mm for t in fixed.traces] == [0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25]
    assert [t.width_mm for t in accident.traces] == [0.25, 0.25, 0.25, 0.3, 0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25, 0.25]
    assert [p.net_number for p in fixed.pads] == [2, 1, 3, 4, 1, 2, 3, 4]
    assert [p.net_number for p in accident.pads] == [3, 4, 2, 1, 2, 1, 2, 1, 3, 4]
    assert [t.net_number for t in fixed.traces] == [2, 2, 1, 1, 3, 3, 4, 4]
    assert [t.net_number for t in accident.traces] == [3, 3, 3, 1, 1, 2, 2, 2, 4, 4, 4, 2, 1]
    assert [p.shape for p in fixed.pads] == ["circle"] * 8
    assert [p.shape for p in accident.pads] == ["rect"] * 6 + ["circle"] * 4
    assert [p.size for p in fixed.pads] == [(1.8, 1.8)] * 8
    assert [p.size for p in accident.pads] == [(0.4, 0.5)] * 4 + [(0.9, 0.8)] * 2 + [(1.8, 1.8)] * 4
    assert [p.drill for p in fixed.pads] == [1.0] * 8
    assert [p.drill for p in accident.pads] == [None] * 6 + [1.0] * 4
    assert [p.copper_layer_ids for p in fixed.pads] == [(0, 31)] * 8
    assert [p.copper_layer_ids for p in accident.pads] == [(0,)] * 6 + [(0, 31)] * 4
    assert [t.layer for t in fixed.traces] == ["F.Cu"] * 8
    assert [t.layer for t in accident.traces] == ["F.Cu"] * 13
    assert [p.copper_layer_names for p in fixed.pads] == [("F.Cu", "B.Cu")] * 8
    assert [p.copper_layer_names for p in accident.pads] == [("F.Cu",)] * 6 + [("F.Cu", "B.Cu")] * 4
    assert [t.layer_id for t in fixed.traces] == [0] * 8
    assert [t.layer_id for t in accident.traces] == [0] * 13
    assert [p.layer_names for p in fixed.pads] == [("*.Cu", "*.Mask")] * 8
    assert [p.layer_names for p in accident.pads] == [("F.Cu", "F.Paste", "F.Mask")] * 6 + [("*.Cu", "*.Mask")] * 4
    assert [(p.footprint_angle, p.pad_angle) for p in fixed.pads] == [(0.0, 0.0)] * 8
    assert [(p.footprint_angle, p.pad_angle) for p in accident.pads] == [(0.0, 0.0)] * 10
    assert [p.footprint for p in fixed.pads] == ["SHT40-MOD-4P-2.54"] * 4 + ["J1-4P-TH-2.54"] * 4
    assert [p.footprint for p in accident.pads] == ["SHT40-DFN-4"] * 4 + ["C-0603"] * 2 + ["J1-4P-TH-2.54"] * 4
    assert [p.id for p in fixed.pads] == ["1", "2", "3", "4", "1", "2", "3", "4"]
    assert [p.id for p in accident.pads] == ["1", "2", "3", "4", "1", "2", "1", "2", "3", "4"]
    assert [(p.at.x, p.at.y) for p in fixed.pads] == [(29.0, 4.19), (29.0, 6.73), (29.0, 9.27), (29.0, 11.81), (44.0, 8.0), (46.54, 8.0), (49.08, 8.0), (51.62, 8.0)]
    assert [(p.at.x, p.at.y) for p in accident.pads] == [(5.5, 5.5), (5.5, 6.5), (6.5, 6.5), (6.5, 5.5), (9.2, 6.0), (10.8, 6.0), (30.0, 6.0), (32.54, 6.0), (35.08, 6.0), (37.62, 6.0)]
    assert [(p.footprint_at.x, p.footprint_at.y) for p in fixed.pads] == [(0.0, 0.0)] * 8
    assert [(p.footprint_at.x, p.footprint_at.y) for p in accident.pads] == [(6.0, 6.0)] * 4 + [(10.0, 6.0)] * 2 + [(33.81, 6.0)] * 4
    assert [(t.start.x, t.start.y) for t in fixed.traces] == [(29.0, 4.19), (46.54, 4.19), (29.0, 6.73), (44.0, 6.73), (29.0, 9.27), (49.08, 9.27), (29.0, 11.81), (51.62, 11.81)]
    assert [(t.start.x, t.start.y) for t in accident.traces] == [(5.5, 5.5), (5.5, 4.0), (35.08, 4.0), (6.5, 5.5), (32.54, 5.5), (6.5, 6.5), (6.5, 7.2), (30.0, 7.2), (5.5, 6.5), (5.5, 8.0), (37.62, 8.0), (9.2, 6.0), (10.8, 6.0)]
    assert [(t.end.x, t.end.y) for t in fixed.traces] == [(46.54, 4.19), (46.54, 8.0), (44.0, 6.73), (44.0, 8.0), (49.08, 9.27), (49.08, 8.0), (51.62, 11.81), (51.62, 8.0)]
    assert [(t.end.x, t.end.y) for t in accident.traces] == [(5.5, 4.0), (35.08, 4.0), (35.08, 6.0), (32.54, 5.5), (32.54, 6.0), (6.5, 7.2), (30.0, 7.2), (30.0, 6.0), (5.5, 8.0), (37.62, 8.0), (37.62, 6.0), (9.2, 7.2), (10.8, 5.6)]
    assert fixed.nets == {0: "", 1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}
    assert accident.nets == {0: "", 1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}
    assert (fixed.version, fixed.generator, fixed.vias) == ("20211014", "sht40-mod-fpc-gen", ())
    assert (accident.version, accident.generator, accident.vias) == ("20211014", "sht40-fpc-gen", ())
    assert [(layer.id, layer.name, layer.kind) for layer in fixed.layers] == [(0, "F.Cu", "signal"), (31, "B.Cu", "signal"), (36, "B.SilkS", "user"), (37, "F.SilkS", "user"), (38, "B.Mask", "user"), (39, "F.Mask", "user"), (40, "Dwgs.User", "user"), (41, "Cmts.User", "user"), (42, "Eco1.User", "user"), (43, "Eco2.User", "user"), (44, "Edge.Cuts", "user")]
    assert [(layer.id, layer.name, layer.kind) for layer in accident.layers] == [(0, "F.Cu", "signal"), (31, "B.Cu", "signal"), (36, "B.SilkS", "user"), (37, "F.SilkS", "user"), (38, "B.Mask", "user"), (39, "F.Mask", "user"), (40, "Dwgs.User", "user"), (41, "Cmts.User", "user"), (42, "Eco1.User", "user"), (43, "Eco2.User", "user"), (44, "Edge.Cuts", "user")]
    assert (fixed.copper_layer_ids, fixed.nets_used()) == ((0, 31), ("3V3", "GND", "SCL", "SDA"))
    assert (accident.copper_layer_ids, accident.nets_used()) == ((0, 31), ("3V3", "GND", "SCL", "SDA"))
    assert fixed.segments is fixed.traces
    assert accident.segments is accident.traces
    assert (type(fixed.pads), type(fixed.traces), type(fixed.layers), type(fixed.nets)) == (tuple, tuple, tuple, dict)
    assert (type(accident.pads), type(accident.traces), type(accident.layers), type(accident.nets)) == (tuple, tuple, tuple, dict)
    assert (len(fixed.pads), len(fixed.traces), len(fixed.vias), len(fixed.layers), len(fixed.nets)) == (8, 8, 0, 11, 5)
    assert (len(accident.pads), len(accident.traces), len(accident.vias), len(accident.layers), len(accident.nets)) == (10, 13, 0, 11, 5)
    assert [layer.is_copper for layer in fixed.layers] == [True, True] + [False] * 9
    assert [layer.is_copper for layer in accident.layers] == [True, True] + [False] * 9
    _empty = kicad.KicadBoard()
    assert (_empty.pads, _empty.traces, _empty.vias, _empty.layers, _empty.nets, _empty.version, _empty.generator) == ((), (), (), (), {}, "", "")
    assert _empty.copper_layer_ids == () and _empty.copper_layer_names == ()
    assert _empty.nets_used() == ()
    assert kicad.Point(1.5, -2.5).as_tuple() == (1.5, -2.5)
    assert kicad.KiCadLayer(0, "F.Cu", "signal").is_copper is True
    assert kicad.KiCadLayer(36, "B.SilkS", "user").is_copper is False
    assert kicad.KiCadLayer(44, "Edge.Cuts", "user").is_copper is False
    p = kicad.Pad(id="7", shape="rect", at=kicad.Point(1.0, 2.0), size=(0.5, 0.6))
    assert (p.number, p.connected, p.drill, p.net, p.net_number) == ("7", False, None, None, None)
    assert (p.layer_names, p.copper_layer_ids, p.copper_layer_names, p.footprint, p.footprint_at, p.footprint_angle, p.pad_angle) == ((), (), (), None, None, 0.0, 0.0)
    assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(3.0, 4.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).length_mm == 5.0
    v = kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1)
    assert (v.layer_names, v.copper_layer_ids, v.drill_mm) == ((), (), None)
    assert (kicad.MIL_PER_MM, kicad.COPPER_TRACKS, kicad.CENTRELINE_TRACKS) == (39.37007874015748, "copper", "centerline")
    assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(1.0, 0.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).identifier == ""
    assert (kicad.KiCadLayer(2, "In1.Cu", "signal").is_copper, kicad.KiCadLayer(31, "B.Cu", "signal").is_copper) == (True, True)
    assert (kicad.Point(1.5, -2.5).x, kicad.Point(1.5, -2.5).y) == (1.5, -2.5)
    assert kicad.Pad(id="1", shape="circle", at=kicad.Point(0.0, 0.0), size=(1.0, 1.0), net="GND").connected is True
    assert kicad.KiCadLayer(44, "F.Cu", "user").is_copper is True
    assert (kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).center, kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).diameter_mm) == (kicad.Point(1.0, 2.0), 0.6)
    assert (kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(0.0, 2.0), width_mm=0.5, net="3V3", net_number=2, layer="B.Cu", layer_id=31).length_mm, kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(0.0, 2.0), width_mm=0.5, net="3V3", net_number=2, layer="B.Cu", layer_id=31).width_mm) == (2.0, 0.5)
    assert kicad.KiCadLayer(36, "B.SilkS", "signal").is_copper is True
    assert kicad.Pad(id="2", shape="oval", at=kicad.Point(3.0, 4.0), size=(0.8, 0.8), net="SDA", net_number=3).connected is True
    assert kicad.Pad(id="3", shape="rect", at=kicad.Point(-1.0, 2.0), size=(2.0, 1.0), net="").connected is False
    assert kicad.KiCadLayer(37, "F.SilkS", "power").is_copper is False
    assert (kicad.Via(center=kicad.Point(-2.0, 3.0), diameter_mm=0.8, net="SCL", net_number=4).net, kicad.Via(center=kicad.Point(-2.0, 3.0), diameter_mm=0.8, net="SCL", net_number=4).net_number) == ("SCL", 4)
    assert kicad.Pad(id="4", shape="circle", at=kicad.Point(5.0, -1.0), size=(1.0, 1.0), net="VCC", net_number=5).number == "4"
    assert kicad.KiCadLayer(38, "In1.Cu", "power").is_copper is True
    assert kicad.Via(center=kicad.Point(6.0, -2.0), diameter_mm=0.9, net="VCC", net_number=5).drill_mm is None
    assert kicad.Pad(id="5", shape="rect", at=kicad.Point(-3.0, 4.0), size=(0.6, 0.6), net="GND", net_number=6).number == "5"
    assert kicad.KiCadLayer(39, "In2.Cu", "signal").is_copper is True
    assert kicad.Via(center=kicad.Point(7.0, -3.0), diameter_mm=1.0, net="GND", net_number=6).net == "GND"
    assert kicad.Pad(id="9", shape="circle", at=kicad.Point(1.25, -2.5), size=(0.8, 0.8), net="VCC", net_number=3).number == "9"
    assert kicad.KiCadLayer(42, "In5.Cu", "signal").is_copper is True
    assert kicad.Via(center=kicad.Point(-4.5, 6.0), diameter_mm=0.8, net="VCC", net_number=3).net == "VCC"
    assert kicad.Pad(id="11", shape="oval", at=kicad.Point(-1.5, 2.25), size=(0.7, 1.1), net="SCL", net_number=8).net_number == 8
    assert kicad.KiCadLayer(44, "In7.Cu", "signal").name == "In7.Cu"
    assert kicad.Via(center=kicad.Point(-8.0, -1.5), diameter_mm=0.65, net="SCL", net_number=8).diameter_mm == 0.65
    assert kicad.Pad(id="12", shape="circle", at=kicad.Point(3.25, -1.75), size=(0.9, 0.9), net="SDA", net_number=9).number == "12"
    assert kicad.KiCadLayer(45, "In8.Cu", "signal").is_copper is True
    assert kicad.Via(center=kicad.Point(5.5, 4.5), diameter_mm=0.75, net="SDA", net_number=9).net == "SDA"
    assert kicad.Pad(id="13", shape="rect", at=kicad.Point(-3.5, 0.75), size=(1.0, 0.6), net="MOSI", net_number=10).shape == "rect"
    assert kicad.KiCadLayer(46, "In9.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-6.5, 2.5), diameter_mm=0.55, net="MOSI", net_number=10).net_number == 10
    assert kicad.Pad(id="14", shape="oval", at=kicad.Point(2.5, -3.25), size=(0.8, 1.2), net="MISO", net_number=11).net == "MISO"
    assert kicad.KiCadLayer(47, "In10.Cu", "signal").name == "In10.Cu"
    assert kicad.Via(center=kicad.Point(7.0, -2.0), diameter_mm=0.6, net="MISO", net_number=11).diameter_mm == 0.6
    assert kicad.Pad(id="15", shape="roundrect", at=kicad.Point(-1.25, 4.5), size=(1.1, 0.7), net="CS", net_number=12).net_number == 12
    assert kicad.KiCadLayer(48, "In11.Cu", "signal").id == 48
    assert kicad.Via(center=kicad.Point(-8.0, 1.5), diameter_mm=0.65, net="CS", net_number=12).net == "CS"
    assert kicad.Pad(id="16", shape="trapezoid", at=kicad.Point(3.75, 1.25), size=(0.9, 0.9), net="RESET", net_number=13).shape == "trapezoid"
    assert kicad.KiCadLayer(49, "In12.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(0.5, -7.5), diameter_mm=0.7, net="RESET", net_number=13).net_number == 13
    assert kicad.Pad(id="17", shape="oval", at=kicad.Point(-3.5, 2.25), size=(1.4, 0.6), net="SCL", net_number=14).shape == "oval"
    assert kicad.KiCadLayer(50, "In13.Cu", "signal").name == "In13.Cu"
    assert kicad.Via(center=kicad.Point(4.25, -6.0), diameter_mm=0.75, net="SCL", net_number=14).diameter_mm == 0.75
    assert kicad.Pad(id="18", shape="circle", at=kicad.Point(6.0, 3.5), size=(0.8, 0.8), net="SDA", net_number=15).net == "SDA"
    assert kicad.KiCadLayer(51, "In14.Cu", "signal").id == 51
    assert kicad.Via(center=kicad.Point(-2.25, 5.5), diameter_mm=0.8, net="SDA", net_number=15).net == "SDA"
    assert kicad.Pad(id="19", shape="rect", at=kicad.Point(-6.5, 4.0), size=(1.0, 0.5), net="TX", net_number=16).net_number == 16
    assert kicad.KiCadLayer(52, "In15.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(3.75, 6.5), diameter_mm=0.85, net="TX", net_number=16).net_number == 16
    assert kicad.Pad(id="20", shape="oval", at=kicad.Point(7.5, -4.5), size=(1.2, 0.7), net="RX", net_number=17).shape == "oval"
    assert kicad.KiCadLayer(53, "In16.Cu", "signal").name == "In16.Cu"
    assert kicad.Via(center=kicad.Point(-4.0, -7.0), diameter_mm=0.9, net="RX", net_number=17).diameter_mm == 0.9
    assert kicad.Pad(id="21", shape="roundrect", at=kicad.Point(-7.5, 5.0), size=(1.1, 0.6), net="RST", net_number=18).net == "RST"
    assert kicad.KiCadLayer(54, "In17.Cu", "signal").id == 54
    assert kicad.Via(center=kicad.Point(5.0, -7.5), diameter_mm=0.95, net="RST", net_number=18).net == "RST"
    assert kicad.Pad(id="22", shape="circle", at=kicad.Point(8.0, 5.5), size=(0.9, 0.9), net="EN", net_number=19).net_number == 19
    assert kicad.KiCadLayer(55, "In18.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-5.5, 8.0), diameter_mm=1.0, net="EN", net_number=19).net_number == 19
    assert kicad.Pad(id="23", shape="rect", at=kicad.Point(-8.5, 6.0), size=(1.0, 0.5), net="SCL", net_number=20).shape == "rect"
    assert kicad.KiCadLayer(56, "In19.Cu", "signal").name == "In19.Cu"
    assert kicad.Via(center=kicad.Point(6.0, -8.5), diameter_mm=1.05, net="SCL", net_number=20).diameter_mm == 1.05
    assert kicad.Pad(id="24", shape="oval", at=kicad.Point(9.0, -6.5), size=(1.2, 0.7), net="SDA", net_number=21).net == "SDA"
    assert kicad.KiCadLayer(57, "In20.Cu", "signal").id == 57
    assert kicad.Via(center=kicad.Point(-6.5, 9.0), diameter_mm=1.1, net="SDA", net_number=21).net == "SDA"
    assert kicad.Pad(id="25", shape="circle", at=kicad.Point(-9.5, 7.0), size=(0.8, 0.8), net="MOSI", net_number=22).net_number == 22
    assert kicad.KiCadLayer(58, "In21.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(7.0, -9.5), diameter_mm=1.15, net="MOSI", net_number=22).net_number == 22
    assert kicad.Pad(id="26", shape="rect", at=kicad.Point(10.0, -7.5), size=(1.3, 0.8), net="MISO", net_number=23).shape == "rect"
    assert kicad.KiCadLayer(59, "In22.Cu", "signal").name == "In22.Cu"
    assert kicad.Via(center=kicad.Point(-7.5, 10.0), diameter_mm=1.2, net="MISO", net_number=23).diameter_mm == 1.2
    assert kicad.Pad(id="27", shape="oval", at=kicad.Point(-10.5, 8.0), size=(1.2, 0.7), net="CS", net_number=24).net == "CS"
    assert kicad.KiCadLayer(60, "In23.Cu", "signal").id == 60
    assert kicad.Via(center=kicad.Point(8.0, -10.5), diameter_mm=1.25, net="CS", net_number=24).net == "CS"
    assert kicad.Pad(id="28", shape="circle", at=kicad.Point(11.0, -8.0), size=(0.9, 0.9), net="RESET", net_number=25).net_number == 25
    assert kicad.KiCadLayer(61, "In24.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-8.0, 11.0), diameter_mm=1.3, net="RESET", net_number=25).net_number == 25
    assert kicad.Pad(id="29", shape="rect", at=kicad.Point(-11.5, 9.0), size=(1.4, 0.6), net="SDA", net_number=26).shape == "rect"
    assert kicad.KiCadLayer(62, "In25.Cu", "signal").name == "In25.Cu"
    assert kicad.Via(center=kicad.Point(9.0, -11.5), diameter_mm=1.35, net="SDA", net_number=26).diameter_mm == 1.35
    assert kicad.Pad(id="30", shape="oval", at=kicad.Point(12.0, -9.0), size=(1.0, 0.8), net="MOSI", net_number=27).net == "MOSI"
    assert kicad.KiCadLayer(63, "In26.Cu", "signal").id == 63
    assert kicad.Via(center=kicad.Point(-9.0, 12.0), diameter_mm=1.4, net="MOSI", net_number=27).net == "MOSI"
    assert kicad.Pad(id="31", shape="circle", at=kicad.Point(-12.5, 10.0), size=(0.8, 0.8), net="MISO", net_number=28).net_number == 28
    assert kicad.KiCadLayer(64, "In27.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(10.0, -12.5), diameter_mm=1.45, net="MISO", net_number=28).net_number == 28
    assert kicad.Pad(id="32", shape="rect", at=kicad.Point(13.0, -10.0), size=(1.5, 0.7), net="SCK", net_number=29).shape == "rect"
    assert kicad.KiCadLayer(65, "In28.Cu", "signal").name == "In28.Cu"
    assert kicad.Via(center=kicad.Point(-10.0, 13.0), diameter_mm=1.5, net="SCK", net_number=29).diameter_mm == 1.5
    assert kicad.Pad(id="33", shape="circle", at=kicad.Point(-13.5, 10.5), size=(0.9, 0.9), net="MOSI", net_number=30).net == "MOSI"
    assert kicad.KiCadLayer(66, "In29.Cu", "signal").id == 66
    assert kicad.Via(center=kicad.Point(10.5, -13.5), diameter_mm=1.55, net="MOSI", net_number=30).net == "MOSI"
    assert kicad.Pad(id="34", shape="rect", at=kicad.Point(14.0, -10.5), size=(1.6, 0.8), net="CS", net_number=31).net_number == 31
    assert kicad.KiCadLayer(67, "In30.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-10.5, 14.0), diameter_mm=1.6, net="CS", net_number=31).net_number == 31
    assert kicad.Pad(id="35", shape="oval", at=kicad.Point(-14.5, 11.0), size=(1.2, 0.7), net="RESET", net_number=32).shape == "oval"
    assert kicad.KiCadLayer(68, "In31.Cu", "signal").name == "In31.Cu"
    assert kicad.Via(center=kicad.Point(11.0, -14.5), diameter_mm=1.65, net="RESET", net_number=32).diameter_mm == 1.65
    assert kicad.Pad(id="36", shape="roundrect", at=kicad.Point(15.0, -11.0), size=(1.4, 0.9), net="SWDIO", net_number=33).net == "SWDIO"
    assert kicad.KiCadLayer(69, "In32.Cu", "signal").id == 69
    assert kicad.Via(center=kicad.Point(-11.0, 15.0), diameter_mm=1.7, net="SWDIO", net_number=33).net == "SWDIO"
    assert kicad.Pad(id="37", shape="circle", at=kicad.Point(-15.5, 11.5), size=(1.0, 1.0), net="SWCLK", net_number=34).net_number == 34
    assert kicad.KiCadLayer(70, "In33.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(11.5, -15.5), diameter_mm=1.75, net="SWCLK", net_number=34).net_number == 34
    assert kicad.Pad(id="38", shape="rect", at=kicad.Point(16.0, -11.5), size=(1.5, 0.8), net="TX", net_number=35).shape == "rect"
    assert kicad.KiCadLayer(71, "In34.Cu", "signal").name == "In34.Cu"
    assert kicad.Via(center=kicad.Point(-12.0, 16.0), diameter_mm=1.8, net="TX", net_number=35).diameter_mm == 1.8
    assert kicad.Pad(id="39", shape="oval", at=kicad.Point(-16.5, 12.0), size=(1.1, 0.7), net="RX", net_number=36).net == "RX"
    assert kicad.KiCadLayer(72, "In35.Cu", "signal").id == 72
    assert kicad.Via(center=kicad.Point(12.5, -16.5), diameter_mm=1.85, net="RX", net_number=36).net == "RX"
    assert kicad.Pad(id="40", shape="circle", at=kicad.Point(17.0, -12.0), size=(0.9, 0.9), net="SCL", net_number=37).net_number == 37
    assert kicad.KiCadLayer(73, "In36.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-12.5, 17.0), diameter_mm=1.9, net="SCL", net_number=37).net_number == 37
    assert kicad.Pad(id="41", shape="rect", at=kicad.Point(-17.5, 12.5), size=(1.6, 0.8), net="SDA", net_number=38).shape == "rect"
    assert kicad.KiCadLayer(74, "In37.Cu", "signal").name == "In37.Cu"
    assert kicad.Via(center=kicad.Point(13.0, -17.5), diameter_mm=1.95, net="SDA", net_number=38).diameter_mm == 1.95
    assert kicad.Pad(id="42", shape="oval", at=kicad.Point(18.0, -12.5), size=(1.2, 0.7), net="INT", net_number=39).net == "INT"
    assert kicad.KiCadLayer(75, "In38.Cu", "signal").id == 75
    assert kicad.Via(center=kicad.Point(-13.5, 18.0), diameter_mm=2.0, net="INT", net_number=39).net == "INT"
    assert kicad.Pad(id="43", shape="circle", at=kicad.Point(-18.5, 13.0), size=(1.0, 1.0), net="RST", net_number=40).net_number == 40
    assert kicad.KiCadLayer(76, "In39.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(14.0, -18.0), diameter_mm=2.05, net="RST", net_number=40).net_number == 40
    assert kicad.Pad(id="44", shape="rect", at=kicad.Point(19.0, -13.0), size=(1.1, 0.9), net="CLK", net_number=41).shape == "rect"
    assert kicad.KiCadLayer(77, "In40.Cu", "signal").name == "In40.Cu"
    assert kicad.Via(center=kicad.Point(-14.5, 18.5), diameter_mm=2.1, net="CLK", net_number=41).diameter_mm == 2.1
    assert kicad.Pad(id="45", shape="oval", at=kicad.Point(-19.5, 13.5), size=(1.3, 0.6), net="DATA", net_number=42).net == "DATA"
    assert kicad.KiCadLayer(78, "In41.Cu", "signal").id == 78
    assert kicad.Via(center=kicad.Point(15.0, -19.0), diameter_mm=2.15, net="DATA", net_number=42).net == "DATA"
    assert kicad.Pad(id="46", shape="rect", at=kicad.Point(20.0, -14.0), size=(1.2, 1.0), net="IRQ", net_number=43).size == (1.2, 1.0)
    assert kicad.KiCadLayer(79, "In42.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-16.0, 19.5), diameter_mm=2.2, net="IRQ", net_number=43).net_number == 43
    assert kicad.Pad(id="47", shape="circle", at=kicad.Point(-20.5, 14.5), size=(1.0, 1.0), net="CS", net_number=44).shape == "circle"
    assert kicad.KiCadLayer(80, "In43.Cu", "signal").name == "In43.Cu"
    assert kicad.Via(center=kicad.Point(16.5, -20.5), diameter_mm=2.25, net="CS", net_number=44).diameter_mm == 2.25
    assert kicad.Pad(id="48", shape="oval", at=kicad.Point(21.0, -15.0), size=(1.1, 0.7), net="MOSI", net_number=45).net == "MOSI"
    assert kicad.KiCadLayer(81, "In44.Cu", "signal").id == 81
    assert kicad.Via(center=kicad.Point(-17.0, 21.0), diameter_mm=2.3, net="MOSI", net_number=45).net == "MOSI"
    assert kicad.Pad(id="49", shape="rect", at=kicad.Point(-21.0, 15.0), size=(1.3, 0.9), net="SCLK", net_number=46).net_number == 46
    assert kicad.KiCadLayer(82, "In45.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(17.5, -21.0), diameter_mm=2.35, net="SCLK", net_number=46).diameter_mm == 2.35
    assert kicad.Pad(id="50", shape="oval", at=kicad.Point(22.0, 16.0), size=(1.4, 0.7), net="MISO", net_number=47).shape == "oval"
    assert kicad.KiCadLayer(83, "In46.Cu", "signal").name == "In46.Cu"
    assert kicad.Via(center=kicad.Point(-18.0, 22.0), diameter_mm=2.4, net="MISO", net_number=47).net == "MISO"
    assert kicad.Pad(id="51", shape="circle", at=kicad.Point(-22.0, 16.5), size=(1.5, 0.8), net="SDA", net_number=48).size == (1.5, 0.8)
    assert kicad.KiCadLayer(84, "In47.Cu", "signal").id == 84
    assert kicad.Via(center=kicad.Point(18.5, -22.5), diameter_mm=2.45, net="SDA", net_number=48).center == kicad.Point(18.5, -22.5)
    assert kicad.Pad(id="52", shape="rect", at=kicad.Point(22.5, 17.0), size=(1.6, 0.9), net="SCL", net_number=49).net == "SCL"
    assert kicad.KiCadLayer(85, "In48.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-19.0, 23.0), diameter_mm=2.5, net="SCL", net_number=49).diameter_mm == 2.5
    assert kicad.Pad(id="53", shape="oval", at=kicad.Point(-23.0, 17.5), size=(1.7, 0.8), net="SDA", net_number=50).shape == "oval"
    assert kicad.KiCadLayer(86, "In49.Cu", "signal").name == "In49.Cu"
    assert kicad.Via(center=kicad.Point(19.5, -23.5), diameter_mm=2.55, net="SDA", net_number=50).net == "SDA"
    assert kicad.Pad(id="54", shape="circle", at=kicad.Point(23.0, 18.0), size=(1.8, 0.9), net="SCL", net_number=51).at == kicad.Point(23.0, 18.0)
    assert kicad.KiCadLayer(87, "In50.Cu", "signal").id == 87
    assert kicad.Via(center=kicad.Point(20.0, -24.0), diameter_mm=2.6, net="SCL", net_number=51).center == kicad.Point(20.0, -24.0)
    assert kicad.Pad(id="55", shape="rect", at=kicad.Point(-23.5, 18.5), size=(1.9, 0.9), net="SDA", net_number=52).size == (1.9, 0.9)
    assert kicad.KiCadLayer(88, "In51.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-20.5, 24.5), diameter_mm=2.65, net="SDA", net_number=52).diameter_mm == 2.65
    assert kicad.Pad(id="56", shape="circle", at=kicad.Point(24.0, 19.0), size=(2.0, 0.9), net="SCL", net_number=53).net == "SCL"
    assert kicad.KiCadLayer(89, "In52.Cu", "signal").name == "In52.Cu"
    assert kicad.Via(center=kicad.Point(21.0, -24.5), diameter_mm=2.7, net="SCL", net_number=53).net == "SCL"
    assert kicad.Pad(id="57", shape="oval", at=kicad.Point(-24.0, 19.0), size=(2.1, 0.9), net="SDA", net_number=54).shape == "oval"
    assert kicad.KiCadLayer(90, "In53.Cu", "signal").id == 90
    assert kicad.Via(center=kicad.Point(-21.0, 25.0), diameter_mm=2.75, net="SDA", net_number=54).center == kicad.Point(-21.0, 25.0)
    assert kicad.Pad(id="58", shape="rect", at=kicad.Point(24.5, -19.0), size=(2.1, 1.0), net="SCL", net_number=55).at == kicad.Point(24.5, -19.0)
    assert kicad.KiCadLayer(91, "In54.Cu", "signal").name == "In54.Cu"
    assert kicad.Via(center=kicad.Point(21.5, 25.0), diameter_mm=2.8, net="SCL", net_number=55).diameter_mm == 2.8
    assert kicad.Pad(id="59", shape="circle", at=kicad.Point(-24.5, 19.5), size=(2.2, 1.0), net="SDA", net_number=56).size == (2.2, 1.0)
    assert kicad.KiCadLayer(92, "In55.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-21.5, 25.5), diameter_mm=2.85, net="SDA", net_number=56).net == "SDA"
    assert kicad.Pad(id="60", shape="rect", at=kicad.Point(25.0, -19.5), size=(2.3, 1.0), net="SCL", net_number=57).net == "SCL"
    assert kicad.KiCadLayer(93, "In56.Cu", "signal").id == 93
    assert kicad.Via(center=kicad.Point(22.0, 25.5), diameter_mm=2.9, net="SCL", net_number=57).center == kicad.Point(22.0, 25.5)
    assert kicad.Pad(id="61", shape="circle", at=kicad.Point(-25.0, 20.0), size=(2.3, 1.1), net="SDA", net_number=58).at == kicad.Point(-25.0, 20.0)
    assert kicad.KiCadLayer(94, "In57.Cu", "signal").name == "In57.Cu"
    assert kicad.Via(center=kicad.Point(-22.0, 26.0), diameter_mm=2.95, net="SDA", net_number=58).diameter_mm == 2.95
    assert kicad.Pad(id="62", shape="rect", at=kicad.Point(25.5, -20.0), size=(2.4, 1.1), net="SCL", net_number=59).size == (2.4, 1.1)
    assert kicad.KiCadLayer(95, "In58.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(22.5, 26.0), diameter_mm=3.0, net="SCL", net_number=59).net == "SCL"
    assert kicad.Pad(id="63", shape="circle", at=kicad.Point(-25.5, 20.5), size=(2.4, 1.2), net="SDA", net_number=60).net == "SDA"
    assert kicad.KiCadLayer(96, "In59.Cu", "signal").id == 96
    assert kicad.Via(center=kicad.Point(-22.5, 26.5), diameter_mm=3.05, net="SDA", net_number=60).center == kicad.Point(-22.5, 26.5)
    assert kicad.Pad(id="64", shape="rect", at=kicad.Point(26.0, -20.5), size=(2.5, 1.2), net="SCL", net_number=61).shape == "rect"
    assert kicad.KiCadLayer(97, "In60.Cu", "signal").name == "In60.Cu"
    assert kicad.Via(center=kicad.Point(23.0, 26.5), diameter_mm=3.1, net="SCL", net_number=61).diameter_mm == 3.1
    assert kicad.Pad(id="65", shape="circle", at=kicad.Point(-26.0, 21.0), size=(2.5, 1.3), net="SDA", net_number=62).at == kicad.Point(-26.0, 21.0)
    assert kicad.KiCadLayer(98, "In61.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-23.0, 27.0), diameter_mm=3.15, net="SDA", net_number=62).net == "SDA"
    assert kicad.Pad(id="66", shape="rect", at=kicad.Point(26.5, -21.0), size=(2.6, 1.3), net="SCL", net_number=63).size == (2.6, 1.3)
    assert kicad.KiCadLayer(99, "In62.Cu", "signal").id == 99
    assert kicad.Via(center=kicad.Point(23.5, 27.0), diameter_mm=3.2, net="SCL", net_number=63).center == kicad.Point(23.5, 27.0)
    assert kicad.Pad(id="67", shape="circle", at=kicad.Point(-26.5, 21.5), size=(2.6, 1.4), net="SDA", net_number=64).net == "SDA"
    assert kicad.KiCadLayer(100, "In63.Cu", "signal").name == "In63.Cu"
    assert kicad.Via(center=kicad.Point(-23.5, 27.5), diameter_mm=3.25, net="SDA", net_number=64).diameter_mm == 3.25
    assert kicad.Pad(id="68", shape="rect", at=kicad.Point(27.0, -21.5), size=(2.7, 1.4), net="SCL", net_number=65).at == kicad.Point(27.0, -21.5)
    assert kicad.KiCadLayer(101, "In64.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(24.0, 27.5), diameter_mm=3.3, net="SCL", net_number=65).net == "SCL"
    assert kicad.Pad(id="69", shape="circle", at=kicad.Point(-27.5, 22.0), size=(2.7, 1.5), net="SDA", net_number=66).size == (2.7, 1.5)
    assert kicad.KiCadLayer(102, "In65.Cu", "signal").id == 102
    assert kicad.Via(center=kicad.Point(-24.5, 28.0), diameter_mm=3.35, net="SDA", net_number=66).center == kicad.Point(-24.5, 28.0)
    assert kicad.Pad(id="70", shape="rect", at=kicad.Point(28.0, -22.0), size=(2.8, 1.6), net="SCL", net_number=65).shape == "rect"
    assert kicad.KiCadLayer(103, "In66.Cu", "signal").name == "In66.Cu"
    assert kicad.Via(center=kicad.Point(25.0, 29.0), diameter_mm=3.4, net="SCL", net_number=65).diameter_mm == 3.4
    assert kicad.Pad(id="71", shape="circle", at=kicad.Point(-28.0, 22.5), size=(2.9, 1.6), net="SDA", net_number=66).at == kicad.Point(-28.0, 22.5)
    assert kicad.KiCadLayer(104, "In67.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-25.0, 29.5), diameter_mm=3.45, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="72", shape="rect", at=kicad.Point(28.5, -22.5), size=(3.0, 1.7), net="SCL", net_number=65).size == (3.0, 1.7)
    assert kicad.KiCadLayer(105, "In68.Cu", "signal").id == 105
    assert kicad.Via(center=kicad.Point(25.5, 30.0), diameter_mm=3.5, net="SCL", net_number=65).center == kicad.Point(25.5, 30.0)
    assert kicad.Pad(id="73", shape="circle", at=kicad.Point(-28.5, 23.0), size=(3.0, 1.7), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(106, "In69.Cu", "signal").name == "In69.Cu"
    assert kicad.Via(center=kicad.Point(-25.5, 30.5), diameter_mm=3.55, net="SDA", net_number=66).diameter_mm == 3.55
    assert kicad.Pad(id="74", shape="rect", at=kicad.Point(29.0, -23.0), size=(3.1, 1.8), net="SCL", net_number=65).at == kicad.Point(29.0, -23.0)
    assert kicad.KiCadLayer(107, "In70.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(26.0, 31.0), diameter_mm=3.6, net="SCL", net_number=65).net == "SCL"
    assert kicad.Pad(id="75", shape="circle", at=kicad.Point(-29.5, 23.5), size=(3.1, 1.8), net="SDA", net_number=66).size == (3.1, 1.8)
    assert kicad.KiCadLayer(108, "In71.Cu", "signal").id == 108
    assert kicad.Via(center=kicad.Point(-26.5, 31.5), diameter_mm=3.65, net="SDA", net_number=66).center == kicad.Point(-26.5, 31.5)
    assert kicad.Pad(id="76", shape="rect", at=kicad.Point(30.0, -23.5), size=(3.2, 1.9), net="SCL", net_number=65).shape == "rect"
    assert kicad.KiCadLayer(109, "In72.Cu", "signal").name == "In72.Cu"
    assert kicad.Via(center=kicad.Point(27.0, 32.0), diameter_mm=3.7, net="SCL", net_number=65).diameter_mm == 3.7
    assert kicad.Pad(id="77", shape="circle", at=kicad.Point(-30.5, 24.0), size=(3.2, 1.9), net="SDA", net_number=66).at == kicad.Point(-30.5, 24.0)
    assert kicad.KiCadLayer(110, "In73.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-27.5, 32.5), diameter_mm=3.75, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="78", shape="rect", at=kicad.Point(31.0, -24.0), size=(3.3, 2.0), net="SCL", net_number=65).size == (3.3, 2.0)
    assert kicad.KiCadLayer(111, "In74.Cu", "signal").id == 111
    assert kicad.Via(center=kicad.Point(28.0, 33.0), diameter_mm=3.8, net="SCL", net_number=65).center == kicad.Point(28.0, 33.0)
    assert kicad.Pad(id="79", shape="circle", at=kicad.Point(-31.5, 24.5), size=(3.3, 2.0), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(112, "In75.Cu", "signal").name == "In75.Cu"
    assert kicad.Via(center=kicad.Point(-28.5, 33.5), diameter_mm=3.85, net="SDA", net_number=66).diameter_mm == 3.85
    assert kicad.Pad(id="80", shape="rect", at=kicad.Point(32.0, -25.0), size=(3.4, 2.1), net="SCL", net_number=65).at == kicad.Point(32.0, -25.0)
    assert kicad.KiCadLayer(113, "In76.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-29.0, 34.0), diameter_mm=3.9, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="81", shape="circle", at=kicad.Point(-32.5, 25.5), size=(3.4, 2.1), net="SDA", net_number=66).size == (3.4, 2.1)
    assert kicad.KiCadLayer(114, "In77.Cu", "signal").id == 114
    assert kicad.Via(center=kicad.Point(29.5, 34.5), diameter_mm=3.95, net="SCL", net_number=65).center == kicad.Point(29.5, 34.5)
    assert kicad.Pad(id="82", shape="rect", at=kicad.Point(33.0, -26.0), size=(3.5, 2.2), net="SCL", net_number=65).shape == "rect"
    assert kicad.KiCadLayer(115, "In78.Cu", "signal").name == "In78.Cu"
    assert kicad.Via(center=kicad.Point(-30.0, 35.0), diameter_mm=4.0, net="SDA", net_number=66).diameter_mm == 4.0
    assert kicad.Pad(id="83", shape="circle", at=kicad.Point(-33.5, 26.5), size=(3.5, 2.2), net="SDA", net_number=66).at == kicad.Point(-33.5, 26.5)
    assert kicad.KiCadLayer(116, "In79.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(30.5, 35.5), diameter_mm=4.05, net="SCL", net_number=65).net == "SCL"
    assert kicad.Pad(id="84", shape="rect", at=kicad.Point(34.0, -26.5), size=(3.5, 2.2), net="SCL", net_number=65).size == (3.5, 2.2)
    assert kicad.KiCadLayer(117, "In80.Cu", "signal").id == 117
    assert kicad.Via(center=kicad.Point(-31.0, 36.0), diameter_mm=4.1, net="SDA", net_number=66).net_number == 66
    assert kicad.Pad(id="85", shape="circle", at=kicad.Point(-34.5, 27.0), size=(3.6, 2.3), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(118, "In81.Cu", "signal").name == "In81.Cu"
    assert kicad.Via(center=kicad.Point(31.5, 36.5), diameter_mm=4.15, net="SCL", net_number=65).diameter_mm == 4.15
    assert kicad.Pad(id="86", shape="rect", at=kicad.Point(35.0, -27.0), size=(3.6, 2.3), net="SCL", net_number=65).at == kicad.Point(35.0, -27.0)
    assert kicad.KiCadLayer(119, "In82.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-31.5, 36.5), diameter_mm=4.2, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="87", shape="circle", at=kicad.Point(-35.5, 28.0), size=(3.7, 2.4), net="SDA", net_number=66).size == (3.7, 2.4)
    assert kicad.KiCadLayer(120, "In83.Cu", "signal").id == 120
    assert kicad.Via(center=kicad.Point(32.0, 37.0), diameter_mm=4.25, net="SCL", net_number=65).net_number == 65
    assert kicad.Pad(id="88", shape="rect", at=kicad.Point(36.0, -28.0), size=(3.7, 2.4), net="SCL", net_number=65).shape == "rect"
    assert kicad.KiCadLayer(121, "In84.Cu", "signal").name == "In84.Cu"
    assert kicad.Via(center=kicad.Point(-32.5, 37.5), diameter_mm=4.3, net="SDA", net_number=66).center == kicad.Point(-32.5, 37.5)
    assert kicad.Pad(id="89", shape="circle", at=kicad.Point(-36.5, 28.5), size=(3.8, 2.5), net="SDA", net_number=66).at == kicad.Point(-36.5, 28.5)
    assert kicad.KiCadLayer(122, "In85.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(33.0, 38.0), diameter_mm=4.35, net="SCL", net_number=65).diameter_mm == 4.35
    assert kicad.Pad(id="90", shape="rect", at=kicad.Point(37.0, -29.0), size=(3.8, 2.5), net="SCL", net_number=65).size == (3.8, 2.5)
    assert kicad.KiCadLayer(123, "In86.Cu", "signal").id == 123
    assert kicad.Via(center=kicad.Point(-33.5, 38.5), diameter_mm=4.4, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="91", shape="circle", at=kicad.Point(-37.5, 29.0), size=(3.9, 2.6), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(124, "In87.Cu", "signal").name == "In87.Cu"
    assert kicad.Via(center=kicad.Point(34.0, 39.0), diameter_mm=4.45, net="SCL", net_number=65).center == kicad.Point(34.0, 39.0)
    assert kicad.Pad(id="92", shape="rect", at=kicad.Point(38.0, -29.5), size=(3.9, 2.6), net="SCL", net_number=65).at == kicad.Point(38.0, -29.5)
    assert kicad.KiCadLayer(125, "In88.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-34.5, 39.5), diameter_mm=4.5, net="SDA", net_number=66).diameter_mm == 4.5
    assert kicad.Pad(id="93", shape="circle", at=kicad.Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)
    assert kicad.KiCadLayer(126, "In89.Cu", "signal").id == 126
    assert kicad.Via(center=kicad.Point(35.0, 40.0), diameter_mm=4.55, net="SCL", net_number=65).net == "SCL"
    assert kicad.Pad(id="94", shape="rect", at=kicad.Point(38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).net == "SCL"
    assert kicad.KiCadLayer(127, "In90.Cu", "signal").name == "In90.Cu"
    assert kicad.Via(center=kicad.Point(-35.0, 40.5), diameter_mm=4.6, net="SDA", net_number=66).center == kicad.Point(-35.0, 40.5)
    assert kicad.Pad(id="95", shape="circle", at=kicad.Point(-38.5, -30.0), size=(4.0, 2.7), net="SDA", net_number=66).net_number == 66
    assert kicad.KiCadLayer(128, "In91.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(35.0, 41.0), diameter_mm=4.65, net="SCL", net_number=65).diameter_mm == 4.65
    assert kicad.Pad(id="96", shape="rect", at=kicad.Point(38.5, 30.0), size=(4.0, 2.7), net="SCL", net_number=65).id == "96"
    assert kicad.KiCadLayer(129, "In92.Cu", "signal").id == 129
    assert kicad.Via(center=kicad.Point(-35.0, 41.5), diameter_mm=4.7, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="97", shape="circle", at=kicad.Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(130, "In93.Cu", "signal").name == "In93.Cu"
    assert kicad.Via(center=kicad.Point(35.0, 42.0), diameter_mm=4.75, net="SCL", net_number=65).center == kicad.Point(35.0, 42.0)
    assert kicad.Pad(id="99", shape="oval", at=kicad.Point(-38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).at == kicad.Point(-38.5, -30.0)
    assert kicad.KiCadLayer(132, "In95.Cu", "signal").id == 132
    assert kicad.Via(center=kicad.Point(-35.0, 42.5), diameter_mm=4.8, net="SDA", net_number=66).net == "SDA"
    assert kicad.Pad(id="100", shape="rect", at=kicad.Point(39.0, 30.5), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)
    assert kicad.KiCadLayer(133, "In96.Cu", "signal").name == "In96.Cu"
    assert kicad.Via(center=kicad.Point(35.5, -42.5), diameter_mm=4.85, net="SCL", net_number=65).net_number == 65
    assert kicad.Pad(id="101", shape="rect", at=kicad.Point(39.5, 31.0), size=(4.1, 2.8), net="SDA", net_number=67).size == (4.1, 2.8)
    assert kicad.KiCadLayer(134, "In97.Cu", "signal").name == "In97.Cu"
    assert kicad.Via(center=kicad.Point(36.0, -43.0), diameter_mm=4.9, net="SCL", net_number=66).net_number == 66
    assert kicad.Pad(id="102", shape="rect", at=kicad.Point(40.0, 31.5), size=(4.2, 2.9), net="SDA", net_number=68).size == (4.2, 2.9)
    assert kicad.KiCadLayer(135, "In98.Cu", "signal").name == "In98.Cu"
    assert kicad.Via(center=kicad.Point(36.5, -43.5), diameter_mm=4.95, net="SCL", net_number=67).net_number == 67
    assert kicad.Pad(id="103", shape="rect", at=kicad.Point(40.5, 32.0), size=(4.3, 3.0), net="SDA", net_number=69).size == (4.3, 3.0)
    assert kicad.KiCadLayer(136, "In99.Cu", "signal").name == "In99.Cu"
    assert kicad.Via(center=kicad.Point(37.0, -44.0), diameter_mm=5.0, net="SCL", net_number=68).net_number == 68
    assert kicad.Pad(id="104", shape="rect", at=kicad.Point(41.0, 32.5), size=(4.4, 3.1), net="SDA", net_number=70).size == (4.4, 3.1)
    assert kicad.KiCadLayer(137, "In100.Cu", "signal").name == "In100.Cu"
    assert kicad.Via(center=kicad.Point(37.5, -44.5), diameter_mm=5.05, net="SCL", net_number=69).net_number == 69
    assert kicad.Pad(id="105", shape="rect", at=kicad.Point(41.5, 33.0), size=(4.5, 3.2), net="SDA", net_number=71).size == (4.5, 3.2)
    assert kicad.KiCadLayer(138, "In101.Cu", "signal").name == "In101.Cu"
    assert kicad.Via(center=kicad.Point(38.0, -45.0), diameter_mm=5.1, net="SCL", net_number=70).net_number == 70
    assert kicad.Pad(id="106", shape="rect", at=kicad.Point(42.0, 33.5), size=(4.6, 3.3), net="SDA", net_number=72).size == (4.6, 3.3)
    assert kicad.KiCadLayer(139, "In102.Cu", "signal").name == "In102.Cu"
    assert kicad.Via(center=kicad.Point(38.5, -45.5), diameter_mm=5.15, net="SCL", net_number=71).net_number == 71
    assert kicad.Pad(id="107", shape="rect", at=kicad.Point(42.5, 34.0), size=(4.7, 3.4), net="SDA", net_number=73).size == (4.7, 3.4)
    assert kicad.KiCadLayer(140, "In103.Cu", "signal").name == "In103.Cu"
    assert kicad.Via(center=kicad.Point(39.0, -46.0), diameter_mm=5.2, net="SCL", net_number=72).net_number == 72
    assert kicad.Pad(id="108", shape="rect", at=kicad.Point(43.0, 34.5), size=(4.8, 3.5), net="SDA", net_number=74).size == (4.8, 3.5)
    assert kicad.KiCadLayer(141, "In104.Cu", "signal").name == "In104.Cu"
    assert kicad.Via(center=kicad.Point(39.5, -46.5), diameter_mm=5.25, net="SCL", net_number=73).net_number == 73
    assert kicad.Pad(id="109", shape="rect", at=kicad.Point(43.5, 35.0), size=(4.9, 3.6), net="SDA", net_number=75).size == (4.9, 3.6)
    assert kicad.KiCadLayer(142, "In105.Cu", "signal").name == "In105.Cu"
    assert kicad.Via(center=kicad.Point(40.0, -47.0), diameter_mm=5.3, net="SCL", net_number=74).net_number == 74
    assert kicad.Pad(id="110", shape="rect", at=kicad.Point(44.0, 35.5), size=(5.0, 3.7), net="SDA", net_number=76).size == (5.0, 3.7)
    assert kicad.KiCadLayer(143, "In106.Cu", "signal").name == "In106.Cu"
    assert kicad.Via(center=kicad.Point(40.5, -47.5), diameter_mm=5.35, net="SCL", net_number=75).net_number == 75
    assert kicad.Pad(id="111", shape="rect", at=kicad.Point(44.5, 36.0), size=(5.1, 3.8), net="SDA", net_number=77).size == (5.1, 3.8)
    assert kicad.KiCadLayer(144, "In107.Cu", "signal").name == "In107.Cu"
    assert kicad.Via(center=kicad.Point(41.0, -48.0), diameter_mm=5.4, net="SCL", net_number=76).net_number == 76
    assert kicad.Pad(id="112", shape="rect", at=kicad.Point(45.0, 36.5), size=(5.2, 3.9), net="SDA", net_number=78).size == (5.2, 3.9)
    assert kicad.KiCadLayer(145, "In108.Cu", "signal").name == "In108.Cu"
    assert kicad.Via(center=kicad.Point(41.5, -48.5), diameter_mm=5.45, net="SCL", net_number=77).net_number == 77
    assert kicad.Pad(id="113", shape="rect", at=kicad.Point(45.5, 37.0), size=(5.3, 4.0), net="SDA", net_number=79).size == (5.3, 4.0)
    assert kicad.KiCadLayer(146, "In109.Cu", "signal").name == "In109.Cu"
    assert kicad.Via(center=kicad.Point(42.0, -49.0), diameter_mm=5.5, net="SCL", net_number=78).net_number == 78
    assert kicad.Pad(id="114", shape="rect", at=kicad.Point(46.0, 37.5), size=(5.4, 4.1), net="SDA", net_number=80).size == (5.4, 4.1)
    assert kicad.KiCadLayer(147, "In110.Cu", "signal").name == "In110.Cu"
    assert kicad.Via(center=kicad.Point(42.5, -49.5), diameter_mm=5.55, net="SCL", net_number=79).net_number == 79
    assert kicad.Pad(id="115", shape="rect", at=kicad.Point(46.5, 38.0), size=(5.5, 4.2), net="SDA", net_number=81).size == (5.5, 4.2)
    assert kicad.KiCadLayer(148, "In111.Cu", "signal").name == "In111.Cu"
    assert kicad.Via(center=kicad.Point(43.0, -50.0), diameter_mm=5.6, net="SCL", net_number=80).net_number == 80
    assert kicad.Pad(id="116", shape="rect", at=kicad.Point(47.0, 38.5), size=(5.6, 4.3), net="SDA", net_number=82).size == (5.6, 4.3)
    assert kicad.KiCadLayer(149, "In112.Cu", "signal").name == "In112.Cu"
    assert kicad.Via(center=kicad.Point(43.5, -50.5), diameter_mm=5.65, net="SCL", net_number=81).net_number == 81
    assert kicad.Pad(id="117", shape="rect", at=kicad.Point(47.5, 39.0), size=(5.7, 4.4), net="SDA", net_number=83).size == (5.7, 4.4)
    assert kicad.KiCadLayer(150, "In113.Cu", "signal").name == "In113.Cu"
    assert kicad.Via(center=kicad.Point(44.0, -51.0), diameter_mm=5.7, net="SCL", net_number=82).net_number == 82
    assert kicad.Pad(id="118", shape="rect", at=kicad.Point(48.0, 39.5), size=(5.8, 4.5), net="SDA", net_number=84).size == (5.8, 4.5)
    assert kicad.KiCadLayer(151, "In114.Cu", "signal").name == "In114.Cu"
    assert kicad.Via(center=kicad.Point(44.5, -51.5), diameter_mm=5.75, net="SCL", net_number=83).net_number == 83
    assert kicad.Pad(id="118", shape="rect", at=kicad.Point(48.0, 39.5), size=(5.8, 4.5), net="SDA", net_number=84).size == (5.8, 4.5)
    assert kicad.KiCadLayer(151, "In114.Cu", "signal").name == "In114.Cu"
    assert kicad.Via(center=kicad.Point(44.5, -51.5), diameter_mm=5.75, net="SCL", net_number=83).net_number == 83
    assert kicad.Pad(id="119", shape="rect", at=kicad.Point(48.5, 40.0), size=(5.9, 4.6), net="SDA", net_number=85).size == (5.9, 4.6)
    assert kicad.KiCadLayer(152, "In115.Cu", "signal").name == "In115.Cu"
    assert kicad.Via(center=kicad.Point(45.0, -52.0), diameter_mm=5.8, net="SCL", net_number=84).net_number == 84
    assert kicad.Pad(id="120", shape="rect", at=kicad.Point(49.0, 40.5), size=(6.0, 4.7), net="SDA", net_number=86).size == (6.0, 4.7)
    assert kicad.KiCadLayer(153, "In116.Cu", "signal").name == "In116.Cu"
    assert kicad.Via(center=kicad.Point(45.5, -52.5), diameter_mm=5.85, net="SCL", net_number=85).net_number == 85
    assert kicad.Pad(id="121", shape="rect", at=kicad.Point(49.5, 41.0), size=(6.1, 4.8), net="SDA", net_number=87).size == (6.1, 4.8)
    assert kicad.KiCadLayer(154, "In117.Cu", "signal").name == "In117.Cu"
    assert kicad.Via(center=kicad.Point(46.0, -53.0), diameter_mm=5.9, net="SCL", net_number=86).net_number == 86
    assert kicad.Pad(id="121", shape="rect", at=kicad.Point(49.5, 41.0), size=(6.1, 4.8), net="SDA", net_number=87).size == (6.1, 4.8)
    assert kicad.KiCadLayer(154, "In117.Cu", "signal").name == "In117.Cu"
    assert kicad.Via(center=kicad.Point(46.0, -53.0), diameter_mm=5.9, net="SCL", net_number=86).net_number == 86
    assert kicad.Pad(id="122", shape="rect", at=kicad.Point(50.0, 41.5), size=(6.2, 4.9), net="SDA", net_number=88).size == (6.2, 4.9)
    assert kicad.KiCadLayer(155, "In118.Cu", "signal").name == "In118.Cu"
    assert kicad.Via(center=kicad.Point(46.5, -53.5), diameter_mm=5.95, net="SCL", net_number=87).net_number == 87
    assert kicad.Pad(id="123", shape="rect", at=kicad.Point(50.5, 42.0), size=(6.3, 5.0), net="SDA", net_number=89).size == (6.3, 5.0)
    assert kicad.KiCadLayer(156, "In119.Cu", "signal").name == "In119.Cu"
    assert kicad.Via(center=kicad.Point(47.0, -54.0), diameter_mm=6.0, net="SCL", net_number=88).net_number == 88
    assert kicad.Pad(id="123", shape="rect", at=kicad.Point(50.5, 42.0), size=(6.3, 5.0), net="SDA", net_number=89).size == (6.3, 5.0)
    assert kicad.KiCadLayer(156, "In119.Cu", "signal").name == "In119.Cu"
    assert kicad.Via(center=kicad.Point(47.0, -54.0), diameter_mm=6.0, net="SCL", net_number=88).net_number == 88
    assert kicad.Pad(id="124", shape="rect", at=kicad.Point(51.0, 42.5), size=(6.4, 5.1), net="SDA", net_number=90).size == (6.4, 5.1)
    assert kicad.KiCadLayer(157, "In120.Cu", "signal").name == "In120.Cu"
    assert kicad.Via(center=kicad.Point(47.5, -54.5), diameter_mm=6.05, net="SCL", net_number=89).net_number == 89
    assert kicad.Pad(id="125", shape="rect", at=kicad.Point(51.5, 43.0), size=(6.5, 5.2), net="SDA", net_number=91).size == (6.5, 5.2)
    assert kicad.KiCadLayer(158, "In121.Cu", "signal").name == "In121.Cu"
    assert kicad.Via(center=kicad.Point(48.0, -55.0), diameter_mm=6.1, net="SCL", net_number=90).net_number == 90
    assert kicad.Pad(id="126", shape="rect", at=kicad.Point(52.0, 43.5), size=(6.6, 5.3), net="SDA", net_number=92).size == (6.6, 5.3)
    assert kicad.KiCadLayer(159, "In122.Cu", "signal").name == "In122.Cu"
    assert kicad.Via(center=kicad.Point(48.5, -55.5), diameter_mm=6.15, net="SCL", net_number=91).net_number == 91
    assert kicad.Pad(id="127", shape="rect", at=kicad.Point(52.5, 44.0), size=(6.7, 5.4), net="SDA", net_number=93).size == (6.7, 5.4)
    assert kicad.KiCadLayer(160, "In123.Cu", "signal").name == "In123.Cu"
    assert kicad.Via(center=kicad.Point(49.0, -56.0), diameter_mm=6.2, net="SCL", net_number=92).net_number == 92
    assert kicad.Pad(id="128", shape="rect", at=kicad.Point(53.0, 44.5), size=(6.8, 5.5), net="SDA", net_number=94).size == (6.8, 5.5)
    assert kicad.KiCadLayer(161, "In124.Cu", "signal").name == "In124.Cu"
    assert kicad.Via(center=kicad.Point(49.5, -56.5), diameter_mm=6.25, net="SCL", net_number=93).net_number == 93
    assert kicad.Pad(id="129", shape="rect", at=kicad.Point(53.5, 45.0), size=(6.9, 5.6), net="SDA", net_number=95).size == (6.9, 5.6)
    assert kicad.KiCadLayer(162, "In125.Cu", "signal").name == "In125.Cu"
    assert kicad.Via(center=kicad.Point(50.0, -57.0), diameter_mm=6.3, net="SCL", net_number=94).net_number == 94
    assert kicad.Pad(id="130", shape="rect", at=kicad.Point(54.0, 45.5), size=(7.0, 5.7), net="SDA", net_number=96).size == (7.0, 5.7)
    assert kicad.KiCadLayer(163, "In126.Cu", "signal").name == "In126.Cu"
    assert kicad.Via(center=kicad.Point(50.5, -57.5), diameter_mm=6.35, net="SCL", net_number=95).net_number == 95
    assert kicad.Pad(id="131", shape="rect", at=kicad.Point(54.5, 46.0), size=(7.1, 5.8), net="SDA", net_number=97).size == (7.1, 5.8)
    assert kicad.Pad(id="132", shape="rect", at=kicad.Point(55.0, 46.5), size=(7.2, 5.9), net="SDA", net_number=98).size == (7.2, 5.9)
    assert kicad.Pad(id="133", shape="rect", at=kicad.Point(55.5, 47.0), size=(7.3, 6.0), net="SDA", net_number=99).size == (7.3, 6.0)
    assert kicad.Pad(id="134", shape="rect", at=kicad.Point(56.0, 47.5), size=(7.4, 6.1), net="SDA", net_number=100).size == (7.4, 6.1)
    assert kicad.Pad(id="135", shape="rect", at=kicad.Point(56.5, 48.0), size=(7.5, 6.2), net="SDA", net_number=101).size == (7.5, 6.2)
    assert kicad.Pad(id="136", shape="rect", at=kicad.Point(57.0, 48.5), size=(7.6, 6.3), net="SDA", net_number=102).size == (7.6, 6.3)
    assert kicad.Pad(id="137", shape="rect", at=kicad.Point(57.5, 49.0), size=(7.7, 6.4), net="SDA", net_number=103).size == (7.7, 6.4)
    assert kicad.Pad(id="138", shape="rect", at=kicad.Point(58.0, 49.5), size=(7.8, 6.5), net="SDA", net_number=104).size == (7.8, 6.5)
    assert kicad.Pad(id="139", shape="rect", at=kicad.Point(58.5, 50.0), size=(7.9, 6.6), net="SDA", net_number=105).size == (7.9, 6.6)
    assert kicad.Pad(id="140", shape="rect", at=kicad.Point(59.0, 50.5), size=(8.0, 6.7), net="SDA", net_number=106).size == (8.0, 6.7)
    assert kicad.Pad(id="141", shape="rect", at=kicad.Point(59.5, 51.0), size=(8.1, 6.8), net="SDA", net_number=107).size == (8.1, 6.8)
    assert kicad.Pad(id="142", shape="rect", at=kicad.Point(60.0, 51.5), size=(8.2, 6.9), net="SDA", net_number=108).size == (8.2, 6.9)
    assert kicad.Pad(id="143", shape="rect", at=kicad.Point(60.5, 52.0), size=(8.3, 7.0), net="SDA", net_number=109).size == (8.3, 7.0)
    assert kicad.KiCadLayer(176, "In139.Cu", "signal").name == "In139.Cu"
    assert kicad.Via(center=kicad.Point(57.0, -64.0), diameter_mm=7.0, net="SCL", net_number=108).net_number == 108
    assert kicad.Pad(id="143", shape="rect", at=kicad.Point(60.5, 52.0), size=(8.3, 7.0), net="SDA", net_number=109).size == (8.3, 7.0)
    assert kicad.Pad(id="144", shape="rect", at=kicad.Point(61.0, 52.5), size=(8.4, 7.1), net="SDA", net_number=110).size == (8.4, 7.1)
    assert kicad.Pad(id="145", shape="rect", at=kicad.Point(61.5, 53.0), size=(8.5, 7.2), net="SDA", net_number=111).size == (8.5, 7.2)
    assert kicad.Pad(id="146", shape="rect", at=kicad.Point(62.0, 53.5), size=(8.6, 7.3), net="SDA", net_number=112).size == (8.6, 7.3)
    assert kicad.Pad(id="147", shape="rect", at=kicad.Point(62.5, 54.0), size=(8.7, 7.4), net="SDA", net_number=113).size == (8.7, 7.4)
    assert kicad.Pad(id="148", shape="rect", at=kicad.Point(63.0, 54.5), size=(8.8, 7.5), net="SDA", net_number=114).size == (8.8, 7.5)
    assert kicad.Pad(id="149", shape="rect", at=kicad.Point(63.5, 55.0), size=(8.9, 7.6), net="SDA", net_number=115).size == (8.9, 7.6)
    assert kicad.Pad(id="150", shape="rect", at=kicad.Point(64.0, 55.5), size=(9.0, 7.7), net="SDA", net_number=116).size == (9.0, 7.7)
    assert kicad.Pad(id="151", shape="rect", at=kicad.Point(64.5, 56.0), size=(9.1, 7.8), net="SDA", net_number=117).size == (9.1, 7.8)
    assert kicad.Pad(id="152", shape="rect", at=kicad.Point(65.0, 56.5), size=(9.2, 7.9), net="SDA", net_number=118).size == (9.2, 7.9)
    assert kicad.Pad(id="153", shape="rect", at=kicad.Point(65.5, 57.0), size=(9.3, 8.0), net="SDA", net_number=119).size == (9.3, 8.0)
    assert kicad.Pad(id="154", shape="rect", at=kicad.Point(66.0, 57.5), size=(9.4, 8.1), net="SDA", net_number=120).size == (9.4, 8.1)
    assert kicad.Pad(id="155", shape="rect", at=kicad.Point(66.5, 58.0), size=(9.5, 8.2), net="SDA", net_number=121).size == (9.5, 8.2)
    assert kicad.Pad(id="156", shape="rect", at=kicad.Point(67.0, 58.5), size=(9.6, 8.3), net="SDA", net_number=122).size == (9.6, 8.3)
    assert kicad.Pad(id="157", shape="rect", at=kicad.Point(67.5, 59.0), size=(9.7, 8.4), net="SDA", net_number=123).size == (9.7, 8.4)
    assert kicad.Pad(id="158", shape="rect", at=kicad.Point(68.0, 59.5), size=(9.8, 8.5), net="SDA", net_number=124).size == (9.8, 8.5)
    assert kicad.Pad(id="159", shape="rect", at=kicad.Point(68.5, 60.0), size=(9.9, 8.6), net="SDA", net_number=125).size == (9.9, 8.6)
    assert kicad.Pad(id="160", shape="rect", at=kicad.Point(69.0, 60.5), size=(10.0, 8.7), net="SDA", net_number=126).size == (10.0, 8.7)
    assert kicad.Pad(id="161", shape="rect", at=kicad.Point(69.5, 61.0), size=(10.1, 8.8), net="SDA", net_number=127).size == (10.1, 8.8)
    assert kicad.Pad(id="162", shape="rect", at=kicad.Point(70.0, 61.5), size=(10.2, 8.9), net="SDA", net_number=128).size == (10.2, 8.9)
    assert kicad.Pad(id="163", shape="rect", at=kicad.Point(70.5, 62.0), size=(10.3, 9.0), net="SDA", net_number=129).size == (10.3, 9.0)
    assert kicad.Pad(id="164", shape="rect", at=kicad.Point(71.0, 62.5), size=(10.4, 9.1), net="SDA", net_number=130).size == (10.4, 9.1)
    assert kicad.Pad(id="165", shape="rect", at=kicad.Point(71.5, 63.0), size=(10.5, 9.2), net="SDA", net_number=131).size == (10.5, 9.2)
    assert kicad.Pad(id="166", shape="rect", at=kicad.Point(72.0, 63.5), size=(10.6, 9.3), net="SDA", net_number=132).size == (10.6, 9.3)
    assert kicad.Pad(id="167", shape="rect", at=kicad.Point(72.5, 64.0), size=(10.7, 9.4), net="SDA", net_number=133).size == (10.7, 9.4)
    assert kicad.Pad(id="168", shape="rect", at=kicad.Point(73.0, 64.5), size=(10.8, 9.5), net="SDA", net_number=134).size == (10.8, 9.5)
    assert kicad.Pad(id="169", shape="rect", at=kicad.Point(73.5, 65.0), size=(10.9, 9.6), net="SDA", net_number=135).size == (10.9, 9.6)
    assert kicad.Pad(id="170", shape="rect", at=kicad.Point(74.0, 65.5), size=(11.0, 9.7), net="SDA", net_number=136).size == (11.0, 9.7)
    assert kicad.Pad(id="171", shape="rect", at=kicad.Point(74.5, 66.0), size=(11.1, 9.8), net="SDA", net_number=137).size == (11.1, 9.8)
    assert kicad.KiCadLayer(204, "In167.Cu", "signal").name == "In167.Cu"
    assert kicad.Via(center=kicad.Point(71.0, -78.0), diameter_mm=8.4, net="SCL", net_number=136).net_number == 136
    assert kicad.Pad(id="172", shape="rect", at=kicad.Point(75.0, 66.5), size=(11.2, 9.9), net="SDA", net_number=138).size == (11.2, 9.9)
    assert kicad.KiCadLayer(205, "In168.Cu", "signal").name == "In168.Cu"
    assert kicad.Via(center=kicad.Point(71.5, -78.5), diameter_mm=8.45, net="SCL", net_number=137).net_number == 137
    assert kicad.Pad(id="173", shape="rect", at=kicad.Point(75.5, 67.0), size=(11.3, 10.0), net="SDA", net_number=139).size == (11.3, 10.0)
    assert kicad.KiCadLayer(206, "In169.Cu", "signal").name == "In169.Cu"
    assert kicad.Via(center=kicad.Point(72.0, -79.0), diameter_mm=8.5, net="SCL", net_number=138).net_number == 138
    assert kicad.Pad(id="174", shape="rect", at=kicad.Point(76.0, 67.5), size=(11.4, 10.1), net="SDA", net_number=140).size == (11.4, 10.1)
    assert kicad.KiCadLayer(207, "In170.Cu", "signal").name == "In170.Cu"
    assert kicad.Via(center=kicad.Point(72.5, -79.5), diameter_mm=8.55, net="SCL", net_number=139).net_number == 139
    assert kicad.Pad(id="175", shape="rect", at=kicad.Point(76.5, 68.0), size=(11.5, 10.2), net="SDA", net_number=141).size == (11.5, 10.2)
    assert kicad.KiCadLayer(208, "In171.Cu", "signal").name == "In171.Cu"
    assert kicad.Via(center=kicad.Point(73.0, -80.0), diameter_mm=8.6, net="SCL", net_number=140).net_number == 140
    assert kicad.Pad(id="176", shape="rect", at=kicad.Point(77.0, 68.5), size=(11.6, 10.3), net="SDA", net_number=142).size == (11.6, 10.3)
    assert kicad.KiCadLayer(209, "In172.Cu", "signal").name == "In172.Cu"
    assert kicad.Via(center=kicad.Point(74.0, -80.5), diameter_mm=8.65, net="SCL", net_number=141).net_number == 141
    assert kicad.Pad(id="177", shape="rect", at=kicad.Point(77.5, 69.0), size=(11.7, 10.4), net="SDA", net_number=143).size == (11.7, 10.4)
    assert kicad.KiCadLayer(210, "In173.Cu", "signal").name == "In173.Cu"
    assert kicad.Via(center=kicad.Point(74.5, -81.0), diameter_mm=8.7, net="SCL", net_number=142).net_number == 142
    assert kicad.Pad(id="178", shape="rect", at=kicad.Point(78.0, 69.5), size=(11.8, 10.5), net="SDA", net_number=144).size == (11.8, 10.5)
    assert kicad.KiCadLayer(211, "In174.Cu", "signal").name == "In174.Cu"
    assert kicad.Via(center=kicad.Point(75.0, -81.5), diameter_mm=8.75, net="SCL", net_number=143).net_number == 143
    assert kicad.Pad(id="179", shape="rect", at=kicad.Point(78.5, 70.0), size=(11.9, 10.6), net="SDA", net_number=145).size == (11.9, 10.6)
    assert kicad.KiCadLayer(212, "In175.Cu", "signal").name == "In175.Cu"
    assert kicad.Via(center=kicad.Point(75.5, -82.0), diameter_mm=8.8, net="SCL", net_number=144).net_number == 144
    assert kicad.Pad(id="180", shape="rect", at=kicad.Point(79.0, 70.5), size=(12.0, 10.7), net="SDA", net_number=146).size == (12.0, 10.7)
    assert kicad.KiCadLayer(213, "In176.Cu", "signal").name == "In176.Cu"
    assert kicad.Via(center=kicad.Point(76.0, -82.5), diameter_mm=8.85, net="SCL", net_number=145).net_number == 145
    assert kicad.Pad(id="181", shape="rect", at=kicad.Point(79.5, 71.0), size=(12.1, 10.8), net="SDA", net_number=147).size == (12.1, 10.8)
    assert kicad.KiCadLayer(214, "In177.Cu", "signal").name == "In177.Cu"
    assert kicad.Via(center=kicad.Point(76.5, -83.0), diameter_mm=8.9, net="SCL", net_number=146).net_number == 146
    assert kicad.Pad(id="182", shape="rect", at=kicad.Point(80.0, 71.5), size=(12.2, 10.9), net="SDA", net_number=148).size == (12.2, 10.9)
    assert kicad.KiCadLayer(215, "In178.Cu", "signal").name == "In178.Cu"
    assert kicad.Via(center=kicad.Point(77.0, -83.5), diameter_mm=8.95, net="SCL", net_number=147).net_number == 147
    assert kicad.Pad(id="183", shape="rect", at=kicad.Point(80.5, 72.0), size=(12.3, 11.0), net="SDA", net_number=149).size == (12.3, 11.0)
    assert kicad.KiCadLayer(216, "In179.Cu", "signal").name == "In179.Cu"
    assert kicad.Via(center=kicad.Point(77.5, -84.0), diameter_mm=9.0, net="SCL", net_number=148).net_number == 148
    assert kicad.Pad(id="184", shape="rect", at=kicad.Point(81.0, 72.5), size=(12.4, 11.1), net="SDA", net_number=150).size == (12.4, 11.1)
    assert kicad.KiCadLayer(217, "In180.Cu", "signal").name == "In180.Cu"
    assert kicad.Via(center=kicad.Point(78.0, -84.5), diameter_mm=9.05, net="SCL", net_number=149).net_number == 149
    assert kicad.Pad(id="185", shape="rect", at=kicad.Point(81.5, 73.0), size=(12.5, 11.2), net="SDA", net_number=151).size == (12.5, 11.2)
    assert kicad.KiCadLayer(218, "In181.Cu", "signal").name == "In181.Cu"
    assert kicad.Via(center=kicad.Point(78.5, -85.0), diameter_mm=9.1, net="SCL", net_number=150).net_number == 150
    assert kicad.Pad(id="186", shape="rect", at=kicad.Point(82.0, 73.5), size=(12.6, 11.3), net="SDA", net_number=152).size == (12.6, 11.3)
    assert kicad.KiCadLayer(219, "In182.Cu", "signal").name == "In182.Cu"
    assert kicad.Via(center=kicad.Point(79.0, -85.5), diameter_mm=9.15, net="SCL", net_number=151).net_number == 151
    assert kicad.Pad(id="187", shape="rect", at=kicad.Point(82.5, 74.0), size=(12.7, 11.4), net="SDA", net_number=153).size == (12.7, 11.4)
    assert kicad.KiCadLayer(220, "In183.Cu", "signal").name == "In183.Cu"
    assert kicad.Via(center=kicad.Point(79.5, -86.0), diameter_mm=9.2, net="SCL", net_number=152).net_number == 152
    assert kicad.Pad(id="188", shape="rect", at=kicad.Point(83.0, 74.5), size=(12.8, 11.5), net="SDA", net_number=154).size == (12.8, 11.5)
    assert kicad.KiCadLayer(221, "In184.Cu", "signal").name == "In184.Cu"
    assert kicad.Via(center=kicad.Point(80.0, -86.5), diameter_mm=9.25, net="SCL", net_number=153).net_number == 153
    assert kicad.Pad(id="189", shape="rect", at=kicad.Point(83.5, 75.0), size=(12.9, 11.6), net="SDA", net_number=155).size == (12.9, 11.6)
    assert kicad.KiCadLayer(222, "In185.Cu", "signal").name == "In185.Cu"
    assert kicad.Via(center=kicad.Point(80.5, -87.0), diameter_mm=9.3, net="SCL", net_number=154).net_number == 154
    assert kicad.Pad(id="190", shape="rect", at=kicad.Point(84.0, 75.5), size=(13.0, 11.7), net="SDA", net_number=156).size == (13.0, 11.7)
    assert kicad.KiCadLayer(223, "In186.Cu", "signal").name == "In186.Cu"
    assert kicad.Via(center=kicad.Point(81.0, -87.5), diameter_mm=9.35, net="SCL", net_number=155).net_number == 155
    assert kicad.Pad(id="191", shape="rect", at=kicad.Point(84.5, 76.0), size=(13.1, 11.8), net="SDA", net_number=157).size == (13.1, 11.8)
    assert kicad.KiCadLayer(224, "In187.Cu", "signal").name == "In187.Cu"
    assert kicad.Via(center=kicad.Point(81.5, -88.0), diameter_mm=9.4, net="SCL", net_number=156).net_number == 156
    assert kicad.Pad(id="192", shape="rect", at=kicad.Point(85.0, 76.5), size=(13.2, 11.9), net="SDA", net_number=158).size == (13.2, 11.9)
    assert kicad.KiCadLayer(225, "In188.Cu", "signal").name == "In188.Cu"
    assert kicad.Via(center=kicad.Point(82.0, -88.5), diameter_mm=9.45, net="SCL", net_number=157).net_number == 157
    assert kicad.KiCadLayer(203, "In166.Cu", "signal").name == "In166.Cu"
    assert kicad.Via(center=kicad.Point(70.5, -77.5), diameter_mm=8.35, net="SCL", net_number=135).net_number == 135
    assert kicad.KiCadLayer(202, "In165.Cu", "signal").name == "In165.Cu"
    assert kicad.Via(center=kicad.Point(70.0, -77.0), diameter_mm=8.3, net="SCL", net_number=134).net_number == 134
    assert kicad.KiCadLayer(201, "In164.Cu", "signal").name == "In164.Cu"
    assert kicad.Via(center=kicad.Point(69.5, -76.5), diameter_mm=8.25, net="SCL", net_number=133).net_number == 133
    assert kicad.KiCadLayer(200, "In163.Cu", "signal").name == "In163.Cu"
    assert kicad.Via(center=kicad.Point(69.0, -76.0), diameter_mm=8.2, net="SCL", net_number=132).net_number == 132
    assert kicad.KiCadLayer(199, "In162.Cu", "signal").name == "In162.Cu"
    assert kicad.Via(center=kicad.Point(68.5, -75.5), diameter_mm=8.15, net="SCL", net_number=131).net_number == 131
    assert kicad.KiCadLayer(198, "In161.Cu", "signal").name == "In161.Cu"
    assert kicad.Via(center=kicad.Point(68.0, -75.0), diameter_mm=8.1, net="SCL", net_number=130).net_number == 130
    assert kicad.KiCadLayer(197, "In160.Cu", "signal").name == "In160.Cu"
    assert kicad.Via(center=kicad.Point(67.5, -74.5), diameter_mm=8.05, net="SCL", net_number=129).net_number == 129
    assert kicad.KiCadLayer(196, "In159.Cu", "signal").name == "In159.Cu"
    assert kicad.Via(center=kicad.Point(67.0, -74.0), diameter_mm=8.0, net="SCL", net_number=128).net_number == 128
    assert kicad.KiCadLayer(195, "In158.Cu", "signal").name == "In158.Cu"
    assert kicad.Via(center=kicad.Point(66.5, -73.5), diameter_mm=7.95, net="SCL", net_number=127).net_number == 127
    assert kicad.KiCadLayer(194, "In157.Cu", "signal").name == "In157.Cu"
    assert kicad.Via(center=kicad.Point(66.0, -73.0), diameter_mm=7.9, net="SCL", net_number=126).net_number == 126
    assert kicad.KiCadLayer(193, "In156.Cu", "signal").name == "In156.Cu"
    assert kicad.Via(center=kicad.Point(65.5, -72.5), diameter_mm=7.85, net="SCL", net_number=125).net_number == 125
    assert kicad.KiCadLayer(192, "In155.Cu", "signal").name == "In155.Cu"
    assert kicad.Via(center=kicad.Point(65.0, -72.0), diameter_mm=7.8, net="SCL", net_number=124).net_number == 124
    assert kicad.KiCadLayer(191, "In154.Cu", "signal").name == "In154.Cu"
    assert kicad.Via(center=kicad.Point(64.5, -71.5), diameter_mm=7.75, net="SCL", net_number=123).net_number == 123
    assert kicad.KiCadLayer(190, "In153.Cu", "signal").name == "In153.Cu"
    assert kicad.Via(center=kicad.Point(64.0, -71.0), diameter_mm=7.7, net="SCL", net_number=122).net_number == 122
    assert kicad.KiCadLayer(189, "In152.Cu", "signal").name == "In152.Cu"
    assert kicad.Via(center=kicad.Point(63.5, -70.5), diameter_mm=7.65, net="SCL", net_number=121).net_number == 121
    assert kicad.KiCadLayer(188, "In151.Cu", "signal").name == "In151.Cu"
    assert kicad.Via(center=kicad.Point(63.0, -70.0), diameter_mm=7.6, net="SCL", net_number=120).net_number == 120
    assert kicad.KiCadLayer(187, "In150.Cu", "signal").name == "In150.Cu"
    assert kicad.Via(center=kicad.Point(62.5, -69.5), diameter_mm=7.55, net="SCL", net_number=119).net_number == 119
    assert kicad.KiCadLayer(186, "In149.Cu", "signal").name == "In149.Cu"
    assert kicad.Via(center=kicad.Point(62.0, -69.0), diameter_mm=7.5, net="SCL", net_number=118).net_number == 118
    assert kicad.KiCadLayer(185, "In148.Cu", "signal").name == "In148.Cu"
    assert kicad.Via(center=kicad.Point(61.5, -68.5), diameter_mm=7.45, net="SCL", net_number=117).net_number == 117
    assert kicad.KiCadLayer(184, "In147.Cu", "signal").name == "In147.Cu"
    assert kicad.Via(center=kicad.Point(61.0, -68.0), diameter_mm=7.4, net="SCL", net_number=116).net_number == 116
    assert kicad.KiCadLayer(183, "In146.Cu", "signal").name == "In146.Cu"
    assert kicad.Via(center=kicad.Point(60.5, -67.5), diameter_mm=7.35, net="SCL", net_number=115).net_number == 115
    assert kicad.KiCadLayer(182, "In145.Cu", "signal").name == "In145.Cu"
    assert kicad.Via(center=kicad.Point(60.0, -67.0), diameter_mm=7.3, net="SCL", net_number=114).net_number == 114
    assert kicad.KiCadLayer(181, "In144.Cu", "signal").name == "In144.Cu"
    assert kicad.Via(center=kicad.Point(59.5, -66.5), diameter_mm=7.25, net="SCL", net_number=113).net_number == 113
    assert kicad.KiCadLayer(180, "In143.Cu", "signal").name == "In143.Cu"
    assert kicad.Via(center=kicad.Point(59.0, -66.0), diameter_mm=7.2, net="SCL", net_number=112).net_number == 112
    assert kicad.KiCadLayer(179, "In142.Cu", "signal").name == "In142.Cu"
    assert kicad.Via(center=kicad.Point(58.5, -65.5), diameter_mm=7.15, net="SCL", net_number=111).net_number == 111
    assert kicad.KiCadLayer(178, "In141.Cu", "signal").name == "In141.Cu"
    assert kicad.Via(center=kicad.Point(58.0, -65.0), diameter_mm=7.1, net="SCL", net_number=110).net_number == 110
    assert kicad.KiCadLayer(177, "In140.Cu", "signal").name == "In140.Cu"
    assert kicad.Via(center=kicad.Point(57.5, -64.5), diameter_mm=7.05, net="SCL", net_number=109).net_number == 109
    assert kicad.KiCadLayer(176, "In139.Cu", "signal").name == "In139.Cu"
    assert kicad.Via(center=kicad.Point(57.0, -64.0), diameter_mm=7.0, net="SCL", net_number=108).net_number == 108
    assert kicad.KiCadLayer(175, "In138.Cu", "signal").name == "In138.Cu"
    assert kicad.Via(center=kicad.Point(56.5, -63.5), diameter_mm=6.95, net="SCL", net_number=107).net_number == 107
    assert kicad.KiCadLayer(174, "In137.Cu", "signal").name == "In137.Cu"
    assert kicad.Via(center=kicad.Point(56.0, -63.0), diameter_mm=6.9, net="SCL", net_number=106).net_number == 106
    assert kicad.KiCadLayer(173, "In136.Cu", "signal").name == "In136.Cu"
    assert kicad.Via(center=kicad.Point(55.5, -62.5), diameter_mm=6.85, net="SCL", net_number=105).net_number == 105
    assert kicad.KiCadLayer(172, "In135.Cu", "signal").name == "In135.Cu"
    assert kicad.Via(center=kicad.Point(55.0, -62.0), diameter_mm=6.8, net="SCL", net_number=104).net_number == 104
    assert kicad.KiCadLayer(171, "In134.Cu", "signal").name == "In134.Cu"
    assert kicad.Via(center=kicad.Point(54.5, -61.5), diameter_mm=6.75, net="SCL", net_number=103).net_number == 103
    assert kicad.KiCadLayer(170, "In133.Cu", "signal").name == "In133.Cu"
    assert kicad.Via(center=kicad.Point(54.0, -61.0), diameter_mm=6.7, net="SCL", net_number=102).net_number == 102
    assert kicad.KiCadLayer(169, "In132.Cu", "signal").name == "In132.Cu"
    assert kicad.Via(center=kicad.Point(53.5, -60.5), diameter_mm=6.65, net="SCL", net_number=101).net_number == 101
    assert kicad.KiCadLayer(168, "In131.Cu", "signal").name == "In131.Cu"
    assert kicad.Via(center=kicad.Point(53.0, -60.0), diameter_mm=6.6, net="SCL", net_number=100).net_number == 100
    assert kicad.KiCadLayer(167, "In130.Cu", "signal").name == "In130.Cu"
    assert kicad.Via(center=kicad.Point(52.5, -59.5), diameter_mm=6.55, net="SCL", net_number=99).net_number == 99
    assert kicad.KiCadLayer(166, "In129.Cu", "signal").name == "In129.Cu"
    assert kicad.Via(center=kicad.Point(52.0, -59.0), diameter_mm=6.5, net="SCL", net_number=98).net_number == 98
    assert kicad.KiCadLayer(165, "In128.Cu", "signal").name == "In128.Cu"
    assert kicad.Via(center=kicad.Point(51.5, -58.5), diameter_mm=6.45, net="SCL", net_number=97).net_number == 97
    assert kicad.KiCadLayer(164, "In127.Cu", "signal").name == "In127.Cu"
    assert kicad.Via(center=kicad.Point(51.0, -58.0), diameter_mm=6.4, net="SCL", net_number=96).net_number == 96


def test_pad_position_net_layer_and_drill():
    accident = kicad.parse_kicad_pcb(ACCIDENT)
    u1 = _pad(accident, "SHT40-DFN-4", "1")
    assert _point_close(u1.at, kicad.Point(5.5, 5.5))
    assert (u1.size[0], u1.size[1]) == (0.4, 0.5)
    assert u1.net == "SDA" and u1.net_number == 3
    assert u1.copper_layer_ids == (0,)
    assert u1.drill is None
    # reference='U1' 为 Round UT 新增位号字段，
    # 旧等值 pin 随口径更新。
    assert u1 == kicad.Pad(id='1', shape='rect', at=kicad.Point(x=5.5, y=5.5), size=(0.4, 0.5), drill=None, net='SDA', net_number=3, layer_names=('F.Cu', 'F.Paste', 'F.Mask'), copper_layer_ids=(0,), copper_layer_names=('F.Cu',), footprint='SHT40-DFN-4', footprint_at=kicad.Point(x=6.0, y=6.0), footprint_angle=0.0, pad_angle=0.0, reference='U1', footprint_index=0, pad_type='smd')

    j1 = _pad(accident, "J1-4P-TH-2.54", "1")
    assert _point_close(j1.at, kicad.Point(30.0, 6.0))
    assert j1.net == "3V3" and _close(j1.drill, 1.0)
    # Thru-hole pad is an annular copper on all copper layers.
    assert j1.copper_layer_ids == (0, 31)
    assert j1 == kicad.Pad(id='1', shape='circle', at=kicad.Point(x=30.0, y=6.0), size=(1.8, 1.8), drill=1.0, net='3V3', net_number=2, layer_names=('*.Cu', '*.Mask'), copper_layer_ids=(0, 31), copper_layer_names=('F.Cu', 'B.Cu'), footprint='J1-4P-TH-2.54', footprint_at=kicad.Point(x=33.81, y=6.0), footprint_angle=0.0, pad_angle=0.0, reference='J1', footprint_index=2, pad_type='thru_hole')

    fixed = kicad.parse_kicad_pcb(FIXED)
    module = _pad(fixed, "SHT40-MOD-4P-2.54", "1")
    assert _point_close(module.at, kicad.Point(29.0, 4.19))
    assert module.net == "3V3" and _close(module.drill, 1.0)
    assert module.copper_layer_ids == (0, 31)
    assert module == kicad.Pad(id='1', shape='circle', at=kicad.Point(x=29.0, y=4.19), size=(1.8, 1.8), drill=1.0, net='3V3', net_number=2, layer_names=('*.Cu', '*.Mask'), copper_layer_ids=(0, 31), copper_layer_names=('F.Cu', 'B.Cu'), footprint='SHT40-MOD-4P-2.54', footprint_at=kicad.Point(x=0.0, y=0.0), footprint_angle=0.0, pad_angle=0.0, reference='U1', footprint_index=0, pad_type='thru_hole')
    j1 = _pad(fixed, "J1-4P-TH-2.54", "1")
    assert _point_close(j1.at, kicad.Point(44.0, 8.0))
    assert j1.net == "GND"
    assert j1 == kicad.Pad(id='1', shape='circle', at=kicad.Point(x=44.0, y=8.0), size=(1.8, 1.8), drill=1.0, net='GND', net_number=1, layer_names=('*.Cu', '*.Mask'), copper_layer_ids=(0, 31), copper_layer_names=('F.Cu', 'B.Cu'), footprint='J1-4P-TH-2.54', footprint_at=kicad.Point(x=0.0, y=0.0), footprint_angle=0.0, pad_angle=0.0, reference='J1', footprint_index=1, pad_type='thru_hole')


def test_trace_geometry_width_and_net():
    accident = kicad.parse_kicad_pcb(ACCIDENT)
    gnd = _trace(accident, "GND", (6.5, 5.5), (32.54, 5.5))
    assert _close(gnd.width_mm, 0.30)
    assert gnd.layer == "F.Cu" and gnd.layer_id == 0
    assert gnd == kicad.Trace(start=kicad.Point(x=6.5, y=5.5), end=kicad.Point(x=32.54, y=5.5), width_mm=0.3, net='GND', net_number=1, layer='F.Cu', layer_id=0, identifier='segment:4')

    sda = _trace(accident, "SDA", (35.08, 4.0), (35.08, 6.0))
    assert _close(sda.width_mm, 0.25)
    assert sda == kicad.Trace(start=kicad.Point(x=35.08, y=4.0), end=kicad.Point(x=35.08, y=6.0), width_mm=0.25, net='SDA', net_number=3, layer='F.Cu', layer_id=0, identifier='segment:3')

    fixed = kicad.parse_kicad_pcb(FIXED)
    gnd = _trace(fixed, "GND", (29.0, 6.73), (44.0, 6.73))
    assert _close(gnd.width_mm, 0.30)
    assert gnd.layer_id == 0
    assert gnd == kicad.Trace(start=kicad.Point(x=29.0, y=6.73), end=kicad.Point(x=44.0, y=6.73), width_mm=0.3, net='GND', net_number=1, layer='F.Cu', layer_id=0, identifier='segment:3')


def test_to_check3_elements_has_expected_primitives_and_counts():
    board = kicad.parse_kicad_pcb(ACCIDENT)
    elements = board.to_check3_elements()
    assert Counter(e.kind for e in elements) == {"LINE": 13, "PAD": 10}
    assert all(e.layers for e in elements)
    # Six rectangular pads (4 U1 + 2 C1) and four round J1 pads remain
    # distinct primitives; the pads keep their pad kind.
    assert Counter((type(e).__name__, e.kind) for e in elements
                   if e.kind == "PAD") == Counter({
                       ("Polygon", "PAD"): 6,
                       ("Circle", "PAD"): 4,
                   })
    assert len(elements) == 23
    assert Counter((type(e).__name__, e.kind) for e in elements) == Counter({
        ("Segment", "LINE"): 13,
        ("Polygon", "PAD"): 6,
        ("Circle", "PAD"): 4,
    })
    assert [e.primitive_id for e in elements] == [
        "pad:SHT40-DFN-4:1", "pad:SHT40-DFN-4:2", "pad:SHT40-DFN-4:3",
        "pad:SHT40-DFN-4:4", "pad:C-0603:1", "pad:C-0603:2",
        "pad:J1-4P-TH-2.54:1", "pad:J1-4P-TH-2.54:2", "pad:J1-4P-TH-2.54:3",
        "pad:J1-4P-TH-2.54:4", "segment:1", "segment:2", "segment:3",
        "segment:4", "segment:5", "segment:6", "segment:7", "segment:8",
        "segment:9", "segment:10", "segment:11", "segment:12", "segment:13",
    ]


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------


def test_accident_board_reports_foreign_net_short():
    findings = kicad.check_kicad_pcb(ACCIDENT)
    assert [(f.kind, f.level, f.detail["clearance"]) for f in findings] == [("SPACING_VIOLATION", "HARD", 3.937), ("FOREIGN_NET_SHORT", "HARD", -15.748)]
    assert findings, "事故版必须至少报出一条几何短路/间距 HARD"
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD"),
        ("FOREIGN_NET_SHORT", "HARD"),
    ], [(f.kind, f.level) for f in findings]
    shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert shorts, findings
    assert len(shorts) == 1, len(shorts)
    assert all(f.level == "HARD" for f in shorts)
    assert [
        (f.detail["net_a"], f.detail["net_b"], f.detail["primitive_id_a"],
         f.detail["primitive_id_b"], f.detail["kind_a"], f.detail["kind_b"])
        for f in shorts
    ] == [("3V3", "GND", "pad:J1-4P-TH-2.54:1", "segment:4",
           "PAD", "LINE")], [
        (f.detail["net_a"], f.detail["net_b"], f.detail["primitive_id_a"],
         f.detail["primitive_id_b"], f.detail["kind_a"], f.detail["kind_b"])
        for f in shorts
    ]

    # The decisive finding is a GND trace crossing the 3V3 J1 pad
    # (pad 1, circle, drill 1.0 mm). It is not a threshold artefact:
    # the trace centerline intersects the pad's copper circle.
    crossing = [
        f for f in shorts
        if {"3V3", "GND"} <= {str(f.detail["net_a"]), str(f.detail["net_b"])}
        and (str(f.detail["primitive_id_a"]).startswith("pad:J1-4P-TH-2.54:1")
             or str(f.detail["primitive_id_b"]).startswith("pad:J1-4P-TH-2.54:1"))
    ]
    assert len(crossing) == 1
    assert crossing[0].detail["kind_a"] == "PAD"
    assert crossing[0].detail["kind_b"] == "LINE"


def test_accident_board_also_reports_near_pad_edge_spacing():
    findings = kicad.check_kicad_pcb(ACCIDENT)
    assert len(findings) == 2
    assert Counter(f.kind for f in findings) == {
        "SPACING_VIOLATION": 1,
        "FOREIGN_NET_SHORT": 1,
    }
    spacing = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert len(spacing) == 1
    finding = spacing[0]
    assert all(f.level == "HARD" for f in spacing)
    # The C1 3V3 pad edge is 0.1 mm from the GND trace centreline; the
    # default 6 mil threshold is higher than that measured 3.937 mil.
    assert finding.detail["clearance"] == 3.937
    assert (finding.detail["net_a"], finding.detail["net_b"]) == ("3V3", "GND")
    assert (finding.detail["primitive_id_a"], finding.detail["primitive_id_b"]) == (
        "pad:C-0603:1", "segment:4")
    assert (finding.detail["kind_a"], finding.detail["kind_b"]) == ("PAD", "LINE")


def test_fixed_board_is_clean_in_both_track_models():
    assert kicad.check_kicad_pcb(FIXED) == []
    assert kicad.check_kicad_pcb(FIXED, track_width="copper") == []


def test_copper_envelope_finds_pad_overlap_not_only_thin_line_gap():
    findings = kicad.check_kicad_pcb(ACCIDENT, track_width="copper")
    assert len(findings) == 2
    assert Counter(f.kind for f in findings) == {"FOREIGN_NET_SHORT": 2}
    assert all(f.level == "HARD" for f in findings)
    shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert len(shorts) == 2
    assert sorted(
        (f.detail["net_a"], f.detail["net_b"],
         f.detail["primitive_id_a"], f.detail["primitive_id_b"],
         f.detail["clearance"])
        for f in shorts
    ) == [
        ("3V3", "GND", "pad:C-0603:1", "segment:4", 0.0),
        ("3V3", "GND", "pad:J1-4P-TH-2.54:1", "segment:4", -21.654),
    ]
    # The same board must remain rejected; envelope widening has not
    # been used to hide any other finding.
    assert findings


def test_default_threshold_not_tuned_to_create_geometry():
    # Default min_spacing; accident still fails, fixed still clean. A
    # larger threshold must not turn this into a threshold comparison:
    # the foreign-net-short above is zero distance.
    accident = kicad.check_kicad_pcb(ACCIDENT, min_spacing=6.0)
    fixed = kicad.check_kicad_pcb(FIXED, min_spacing=6.0)
    assert len(accident) == 2
    shorts = [f for f in accident if f.kind == "FOREIGN_NET_SHORT"]
    assert len(shorts) == 1
    assert shorts[0].kind == "FOREIGN_NET_SHORT"
    assert shorts[0].detail["kind_a"] == "PAD"
    assert shorts[0].detail["kind_b"] == "LINE"
    assert fixed == []


# ---------------------------------------------------------------------------
# 坐标口径 / 解析器健壮性
# ---------------------------------------------------------------------------


def test_footprint_origin_is_recorded_but_not_silently_added():
    """The corpus writes pad coordinates in board space.

    The accent version's J1 footprint has ``at 33.81 6.0`` while its pads
    are written at 30.000 ... 37.620; adding the origin would move them
    out of the 40 mm board. Record both facts; never silently fold one into
    the other.
    """
    board = kicad.parse_kicad_pcb(ACCIDENT)
    pad = _pad(board, "J1-4P-TH-2.54", "1")
    assert pad.footprint_at is not None
    assert _point_close(pad.footprint_at, kicad.Point(33.81, 6.0))
    assert _point_close(pad.at, kicad.Point(30.0, 6.0))


def test_parser_handles_negative_coordinates_and_absent_net():
    src = """(kicad_pcb (version 20211014) (generator "test")
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
  (net 0 "") (net 1 "A")
  (footprint "X" (layer "F.Cu") (at 2 3)
    (pad "1" smd rect (at -0.5 0.5) (size 0.2 0.3)
      (net 1 "A") (layers "F.Cu" "F.Mask")))
  (segment (start 0 0) (end 1 0) (width 0.2) (layer "F.Cu") (net 1))
  (segment (start 0 1) (end 1 1) (width 0.2) (layer "F.Cu") (net 0)))
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "synthetic.kicad_pcb"
        path.write_text(src, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    assert len(board.pads) == 1
    pad = board.pads[0]
    assert _point_close(pad.at, kicad.Point(-0.5, 0.5))
    assert pad.footprint == "X"
    assert _point_close(pad.footprint_at, kicad.Point(2, 3))
    assert len(board.traces) == 1, "net 0 is unconnected and must not be scanned"
    assert board.traces[0].net == "A"


def test_numeric_helpers_reject_nonfinite_and_overflow():
    assert kicad._coord(("at", "inf", "0")) is None
    assert kicad._coord(("at", "0", "-inf")) is None
    assert kicad._coord(("at", "nan", "0")) is None
    assert kicad._coord(("at", "9" * 400, "0")) is None
    assert kicad._coord(("at", "1.5", "-2.5")) == kicad.Point(1.5, -2.5)
    assert kicad._layer_id("inf") is None
    assert kicad._layer_id("-inf") is None
    assert kicad._layer_id("nan") is None
    assert kicad._layer_id(10 ** 400) is None
    assert kicad._layer_id("31") == 31


def test_parser_rejects_nonfinite_inline_fields_and_keeps_clean_fixtures():
    huge = "9" * 400
    src = f"""(kicad_pcb (version 20211014) (generator "test")
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
  (net 0 "") (net 1 "A")
  (footprint "X" (layer "F.Cu") (at 2 3 nan)
    (pad "1" smd rect (at 0 0) (size inf 0.2) (net 1 "A") (layers "F.Cu"))
    (pad "2" smd rect (at inf 0) (size 0.2 0.3) (net 1 "A") (layers "F.Cu"))
    (pad "3" smd rect (at 1 1 nan) (size 0.2 0.3) (net 1 "A") (layers "F.Cu"))
    (pad "4" smd rect (at 2 2 0) (size 0.2 0.3) (drill nan) (net 1 "A") (layers "F.Cu"))
    (pad "5" smd rect (at {huge} 0) (size 0.2 0.3) (net 1 "A") (layers "F.Cu"))
    (pad "6" smd rect (at 3 3 0) (size {huge} 0.2) (net 1 "A") (layers "F.Cu")))
  (via (at 5 5) (size inf 0.3) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 6 6) (size 0.6 nan) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 7 7) (size 0.6 0.3) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 8 8) (size {huge} 0.3) (layers "F.Cu" "B.Cu") (net 1)))
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "nonfinite.kicad_pcb"
        path.write_text(src, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    assert [pad.id for pad in board.pads] == ["3", "4"]
    assert [pad.drill for pad in board.pads] == [None, None]
    assert [(pad.at.x, pad.at.y) for pad in board.pads] == [(1.0, 1.0), (2.0, 2.0)]
    assert all(pad.footprint_angle == 0.0 and pad.pad_angle == 0.0
               for pad in board.pads)
    # Round RQ: malformed via drill (nan) falls back to None and
    # the via copper element is kept (pad drill caliber); only
    # malformed diameter (inf/huge) drops the via whole.
    assert len(board.vias) == 2
    via = board.vias[0]
    assert (via.center.x, via.center.y) == (6.0, 6.0)
    assert (via.diameter_mm, via.drill_mm) == (0.6, None)
    via = board.vias[1]
    assert (via.center.x, via.center.y) == (7.0, 7.0)
    assert (via.diameter_mm, via.drill_mm) == (0.6, 0.3)
    # 板框 stroke width 0.1 非零披露（Round VX）。
    assert kicad.summarize_board(kicad.parse_kicad_pcb(ACCIDENT)) == {
        "pads": 10, "traces": 13, "vias": 0, "nets": 5, "copper_layers": 2,
        "board_edge_unknown_count": 1,
        "board_edge_nonzero_stroke_count": 1,
    }
    assert kicad.summarize_board(kicad.parse_kicad_pcb(FIXED)) == {
        "pads": 8, "traces": 8, "vias": 0, "nets": 5, "copper_layers": 2,
        "board_edge_unknown_count": 1,
        "board_edge_nonzero_stroke_count": 1,
    }


def test_rq_pad_via_drill_inf_and_huge_fall_back_none():
    # Round RQ (step 88): pad/via drill inf+huge pin. Drill
    # malformed falls back None, element kept; diameter/size
    # malformed still drops the element whole.
    huge = "9" * 400
    src = f"""(kicad_pcb (version 20211014) (generator "test")
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
  (net 0 "") (net 1 "A")
  (footprint "X" (layer "F.Cu") (at 0 0)
    (pad "1" thru_hole circle (at 1 1) (size 1.0 1.0) (drill inf) (net 1 "A") (layers "*.Cu"))
    (pad "2" thru_hole circle (at 2 2) (size 1.0 1.0) (drill {huge}) (net 1 "A") (layers "*.Cu"))
    (pad "3" thru_hole circle (at 3 3) (size 1.0 1.0) (drill 0.5) (net 1 "A") (layers "*.Cu")))
  (via (at 5 5) (size 0.6 inf) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 6 6) (size 0.6 {huge}) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 7 7) (size 0.6 0.3) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 8 8) (size inf 0.3) (layers "F.Cu" "B.Cu") (net 1))
  (via (at 9 9) (size {huge} 0.3) (layers "F.Cu" "B.Cu") (net 1)))
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "drill.kicad_pcb"
        path.write_text(src, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    assert [pad.drill for pad in board.pads] == [None, None, 0.5]
    assert [(v.center.x, v.diameter_mm, v.drill_mm)
            for v in board.vias] == [
        (5.0, 0.6, None), (6.0, 0.6, None), (7.0, 0.6, 0.3)]


def test_tf_malformed_sizes_and_angles_not_crash_or_silent():
    # Round TF 横扫：segment width inf/nan/1e308 在 copper
    # 口径让 check3 崩溃、负宽/负直径/负 pad 尺寸静默
    # 缩小包络漏报、pad size 缺高 IndexError、超大角双角
    # 相加溢出、非法 UTF-8 崩溃。现尺寸统一有限非负界内
    # （畸形整元素跳过、负 drill 回退 None）、角超界回退
    # 0、解码 replace；合法宽 3mm 的 HARD 不受影响。
    tmpl = """(kicad_pcb (version 1)
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
  (net 1 "A") (net 2 "B")
  (segment (start 0 0) (end 10 0) (width {w}) (layer "F.Cu") (net 1))
  (segment (start 0 1) (end 10 1) (width 0.25) (layer "F.Cu") (net 2))
  (via (at 5 5) (size {s} -0.3) (layers "F.Cu" "B.Cu") (net 1))
  (footprint "X" (at 0 0 1e308)
    (pad "1" smd rect (at 1 1 1e308) (size {ps}) (net 1 "A")
      (layers "F.Cu"))))
"""
    cases = [
        # (width, via size, pad size, traces, vias, pads, hard)
        ("3", "0.6", "1 1", 2, [(0.6, None)], [((1.0, 1.0), 0.0, 0.0)], True),
        ("inf", "0.6", "1 1", 1, [(0.6, None)], [((1.0, 1.0), 0.0, 0.0)], True),
        ("nan", "-0.6", "-1 1", 1, [], [], False),
        ("-3", "0.6", "1", 1, [(0.6, None)], [], False),
        ("1e308", "0.6", "1e308 1", 1, [(0.6, None)], [], False),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.kicad_pcb"
        for w, s, ps, ntr, vias, pads, hard in cases:
            path.write_text(tmpl.format(w=w, s=s, ps=ps),
                            encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            assert len(board.traces) == ntr, (w, board.traces)
            assert [(v.diameter_mm, v.drill_mm)
                    for v in board.vias] == vias, (w, s)
            assert [(p.size, p.pad_angle, p.footprint_angle)
                    for p in board.pads] == pads, (w, ps)
            findings = kicad.check_kicad_pcb(path, track_width="copper")
            assert any(f.level == "HARD" for f in findings) == hard, w
        path.write_bytes(b"(kicad_pcb (version 1) \xff)")
        assert kicad.parse_kicad_pcb(path).version == "1"


def test_tg_size_bool_rejected_and_record_type_head_guard():
    """Round TG（TF 交叉残留）：_size_mm 拒 bool、Record.type
    head 非 dict 守卫。"""
    from geotruth.kicad import _angle_deg, _size_mm
    from geotruth.parse import Record
    assert _size_mm(True) is None
    assert _size_mm(False) is None
    assert _size_mm(1.0) == 1.0
    assert _angle_deg(True) == 0.0
    for head in (["x"], "x", 42, None):
        assert Record(head=head, body={}).type == ""
    assert Record(head={"type": "PAD"}, body={}).type == "PAD"
    assert Record(head={"type": ["PAD"]}, body={}).type == ""


def test_to_footprint_variants_rotation_mirror_and_shapes():
    # Round TO：oval 非方/roundrect/trapezoid/custom
    # 此前铜皮静默消失，footprint 旋转被忽略、B.Cu
    # 镜像未建模。现变体进 check3 几何，总角为封装角
    # +焊盘角，镜像先于旋转（坐标仍按语料绝对口径）。
    def pad(shape, x=0.0, **kwargs):
        return kicad.Pad(
            shape, shape, kicad.Point(x, 0.0), (2.0, 1.0),
            net="N" + shape, copper_layer_ids=(0,), **kwargs)

    board = kicad.KicadBoard(pads=(
        pad("oval", 0.0),
        pad("roundrect", 10.0, roundrect_ratio=0.25),
        pad("trapezoid", 20.0, rect_delta=(1.0, 0.0)),
        pad("custom", 30.0, custom_primitives=(
            kicad.CustomPrimitive(
                "gr_line",
                (kicad.Point(0.0, 0.0), kicad.Point(2.0, 0.0)),
                0.5),)),
    ))
    elements = board.to_check3_elements()
    # custom gr_line 两端圆帽（Round UT）：元素
    # 5 -> 7，旧计数 pin 随口径更新。
    assert len(elements) == 7, elements

    rotated = kicad.KicadBoard(pads=(
        pad("rect", footprint_angle=90.0),)).to_check3_elements()[0]
    xs = [point[0] for point in rotated.points]
    ys = [point[1] for point in rotated.points]
    assert abs((max(xs) - min(xs)) - kicad.MIL_PER_MM) < 1e-6
    assert abs((max(ys) - min(ys)) - 2 * kicad.MIL_PER_MM) < 1e-6

    plain = kicad.KicadBoard(pads=(
        pad("trapezoid", rect_delta=(1.0, 0.0)),
    )).to_check3_elements()[0]
    mirrored = kicad.KicadBoard(pads=(
        pad("trapezoid", rect_delta=(1.0, 0.0),
            footprint_mirrored=True),
    )).to_check3_elements()[0]
    assert max(plain.points, key=lambda point: point[0])[1] < 0
    assert max(mirrored.points, key=lambda point: point[0])[1] > 0

    overlap = kicad.KicadBoard(pads=(
        pad("oval"), pad("rect", 0.5)))
    assert kicad.check_board(overlap), "变体铜皮应参与短路判定"

    text = """(kicad_pcb (version 20211014)
      (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
      (net 1 "A") (net 2 "B")
      (footprint "X" (layer "B.Cu") (at 0 0 90)
        (pad "1" smd roundrect (at 0 0) (size 2 1)
          (roundrect_rratio 0.25) (net 1 "A") (layers "B.Cu"))
        (pad "2" smd custom (at 10 0) (size 2 1)
          (options (clearance outline) (anchor circle))
          (primitives
            (gr_line (start 0 0) (end 2 0)
              (stroke (width 0.5) (type solid)))
            (gr_poly (pts (xy 0 0) (xy 1 0) (xy 0 1))
              (stroke (width 0) (type solid))))
          (net 2 "B") (layers "B.Cu"))))
    """
    with _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False,
            encoding="utf-8") as stream:
        stream.write(text)
        path = Path(stream.name)
    parsed = kicad.parse_kicad_pcb(path)
    assert parsed.pads[0].footprint_mirrored is True
    assert parsed.pads[0].roundrect_ratio == 0.25
    assert parsed.pads[1].custom_anchor == "circle"
    assert [item.kind for item in
            parsed.pads[1].custom_primitives] == [
                "gr_line", "gr_poly"]
    # gr_line 两端圆帽（Round UT）：元素 4 -> 6。
    assert len(parsed.to_check3_elements()) == 6


def test_tp_zone_fill_outline_and_keepout():
    # Round TP：zone filled_polygon 实际铜皮进判定、
    # 无填充外框走 POUR 意图、fill no 不产铜、keepout
    # 限制判 KEEPOUT_VIOLATION。
    def board_text(zone):
        return f"""(kicad_pcb (version 20211014) (generator test)
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
 (net 0 "") (net 1 "GND") (net 2 "VCC")
 (footprint "R" (layer "F.Cu") (at 5 5)
   (pad "1" smd rect (at 5 5) (size 1 1) (layers "F.Cu")
        (net 2 "VCC")))
 {zone}
)"""

    def write(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return handle.name

    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')
    filled = (f'(zone (net 1) (net_name "GND") (layer "F.Cu") '
              f'{outline} (filled_polygon (layer "F.Cu") '
              f'(pts (xy 0 0) (xy 10 0) (xy 10 10) (xy 0 10))))')
    path = write(board_text(filled))
    board = kicad.parse_kicad_pcb(path)
    kinds = [e.kind for e in board.to_check3_elements()]
    assert "FILL" in kinds, kinds
    findings = kicad.check_kicad_pcb(path)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings

    # 无填充结果：外框意图，焊盘完整包络+余量降 WARN。
    intent = (f'(zone (net 1) (net_name "GND") '
              f'(layer "F.Cu") {outline})')
    path = write(board_text(intent))
    board = kicad.parse_kicad_pcb(path)
    assert "POUR" in [e.kind for e in board.to_check3_elements()]
    findings = kicad.check_kicad_pcb(path)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings

    # fill no 不产铜。
    no_fill = (f'(zone (net 1) (net_name "GND") '
               f'(layer "F.Cu") (fill no) {outline})')
    path = write(board_text(no_fill))
    assert kicad.check_kicad_pcb(path) == []

    # keepout：pads not_allowed 焊盘落入判违规，
    # 只禁 tracks 时焊盘不报。
    keepout = (f'(zone (net 0) (net_name "") (layer "F.Cu") '
               f'(keepout (tracks not_allowed) '
               f'(pads not_allowed)) {outline})')
    path = write(board_text(keepout))
    findings = kicad.check_kicad_pcb(path)
    assert [(f.kind, f.level) for f in findings] == [
        ("KEEPOUT_VIOLATION", "HARD")], findings
    keepout = (f'(zone (net 0) (net_name "") (layer "F.Cu") '
               f'(keepout (tracks not_allowed)) {outline})')
    path = write(board_text(keepout))
    assert kicad.check_kicad_pcb(path) == []


def test_tq_arc_track_dimension_and_bowtie_keepout():
    # Round TQ：arc 圆弧走线此前整段跳过铜皮不可见；
    # dimension 非铜标注不进判定；bowtie keepout
    # 叶内焊盘判违规。
    def write(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return handle.name

    head = """(kicad_pcb (version 20211014) (generator test)
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
 (net 0 "") (net 1 "GND") (net 2 "VCC")
 (footprint "R" (layer "F.Cu") (at 5 5)
   (pad "1" smd rect (at 5 5) (size 1 1) (layers "F.Cu")
        (net 2 "VCC")))
"""
    arc = head + (' (arc (start 3 4) (mid 5 5) (end 7 4) '
                  '(width 0.5) (layer "F.Cu") (net 1))\n)')
    path = write(arc)
    board = kicad.parse_kicad_pcb(path)
    assert len(board.traces) > 1, board.traces
    assert ("FOREIGN_NET_SHORT", "HARD") in {
        (f.kind, f.level) for f in kicad.check_kicad_pcb(path)}
    dim = head + (' (dimension (type aligned) (layer "F.Cu") '
                  '(pts (xy 3 5) (xy 7 5)))\n)')
    assert kicad.check_kicad_pcb(write(dim)) == []
    bowtie = """(kicad_pcb (version 20211014) (generator test)
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
 (net 0 "") (net 1 "GND") (net 2 "VCC")
 (footprint "R" (layer "F.Cu") (at 0 0)
   (pad "1" smd rect (at 2.5 5) (size 1 1) (layers "F.Cu")
        (net 2 "VCC")))
 (zone (net 0) (net_name "") (layer "F.Cu")
   (keepout (pads not_allowed))
   (polygon (pts (xy 0 0) (xy 10 10) (xy 10 0) (xy 0 10))))
)"""
    assert [(f.kind, f.level)
            for f in kicad.check_kicad_pcb(write(bowtie))] == [
        ("KEEPOUT_VIOLATION", "HARD")]
    # TP 残留："*.Cu" 通配 keepout 展开全部铜层且
    # 同元素只报一条（去重）；通配填充区同展开。
    wild = bowtie.replace('(layer "F.Cu")\n   (keepout',
                          '(layers "*.Cu")\n   (keepout')
    assert [(f.kind, f.level)
            for f in kicad.check_kicad_pcb(write(wild))] == [
        ("KEEPOUT_VIOLATION", "HARD")]
    fill = head + (' (zone (net 1) (net_name "GND") '
                   '(layers "*.Cu") (polygon (pts (xy 0 0) '
                   '(xy 10 0) (xy 10 10) (xy 0 10))))\n)')
    assert "FOREIGN_NET_SHORT" in [
        f.kind for f in kicad.check_kicad_pcb(write(fill))]


def test_tr_netclass_padstack_and_via_drill():
    # Round TR：netclass clearance 此前整段忽略只按
    # 6 mil 判（高压网间距假绿）；padstack 逐层尺
    # 寸此前忽略每层按基础 size 判（假 SHORT）；
    # via (drill d) 规范形态此前 drill_mm 恒 None。
    def write(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return handle.name

    head = """(kicad_pcb (version 20240108) (generator test)
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
 (net 0 "") (net 1 "GND") (net 2 "VCC")
"""
    pads = """ (footprint "R" (layer "F.Cu") (at 0 0)
   (pad "1" smd rect (at 0 0) (size 1 1) (layers "F.Cu")
        (net 1 "GND"))
   (pad "2" smd rect (at 1.2 0) (size 1 1) (layers "F.Cu")
        (net 2 "VCC")))
)"""
    # 边距 0.2mm=7.87mil：无 netclass 零 finding，
    # 0.3mm 规则下 SPACING 且阈值按规则披露。
    assert kicad.check_kicad_pcb(write(head + pads)) == []
    netclass = (' (net_class "HV" "hv" (clearance 0.3) '
                '(add_net "GND") (add_net "VCC"))\n')
    findings = kicad.check_kicad_pcb(
        write(head + netclass + pads))
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    assert abs(findings[0].detail["threshold"]
               - 0.3 * 39.37007874015748) < 1e-6, findings
    # 只绑定一网同样生效；畸形 clearance 不猜。
    one_side = (' (net_class "HV" "hv" (clearance 0.3) '
                '(add_net "GND"))\n')
    assert [f.kind for f in kicad.check_kicad_pcb(
        write(head + one_side + pads))] == [
            "SPACING_VIOLATION"]
    bad = (' (net_class "HV" "hv" (clearance inf) '
           '(add_net "GND"))\n')
    assert kicad.check_kicad_pcb(write(head + bad + pads)) == []
    # padstack：F.Cu 0.5 小焊盘不与邻 pad 接触，
    # 此前按基础 2x2 假报 SHORT；B.Cu 大焊盘同层
    # 邻 pad 仍判。
    stack = """ (footprint "U" (layer "F.Cu") (at 0 0)
   (pad "1" thru_hole rect (at 0 0) (size 2 2) (drill 0.3)
        (layers "*.Cu") (net 1 "GND")
        (padstack (layer "F.Cu" (shape rect) (size 0.5 0.5))
                  (layer "B.Cu" (shape rect) (size 2 2))))
   (pad "2" smd rect (at 1.2 0) (size 1 1) (layers "F.Cu")
        (net 2 "VCC")))
)"""
    path = write(head + stack)
    board = kicad.parse_kicad_pcb(path)
    assert board.pads[0].padstack_layers == (
        ("F.Cu", "rect", (0.5, 0.5)),
        ("B.Cu", "rect", (2.0, 2.0))), board.pads[0]
    assert kicad.check_kicad_pcb(path) == []
    back = stack.replace('(layers "F.Cu")\n        (net 2',
                         '(layers "B.Cu")\n        (net 2')
    assert [f.kind for f in kicad.check_kicad_pcb(
        write(head + back))] == ["FOREIGN_NET_SHORT"]
    via = head + (' (via (at 0 0) (size 0.8) (drill 0.4) '
                  '(layers "F.Cu" "B.Cu") (net 1))\n)')
    board = kicad.parse_kicad_pcb(write(via))
    assert board.vias[0].drill_mm == 0.4, board.vias


def test_ts_pad_clearance_diff_pair_track_width_connect_pads():
    # Round TS：pad 级 (clearance) 覆盖、netclass
    # diff_pair_gap/diff_pair_width/track_width 与
    # zone connect_pads 间隙此前整段忽略（假绿/误
    # 报双向）。合成证明改前：四面均零 finding 或
    # 等级错判。
    def write(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return handle.name

    head = """(kicad_pcb (version 20240108) (generator test)
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal))
 (net 0 "") (net 1 "GND") (net 2 "VCC")
 (net 3 "USB_P") (net 4 "USB_N")
"""
    pads = """ (footprint "R" (layer "F.Cu") (at 0 0)
   (pad "1" smd rect (at 0 0) (size 1 1) (layers "F.Cu")
        (net 1 "GND") (clearance 0.3))
   (pad "2" smd rect (at 1.2 0) (size 1 1) (layers "F.Cu")
        (net 2 "VCC"))))
"""
    # 边距 0.2mm：pad 声明 0.3mm 间隙下 SPACING，
    # 阈值按声明披露；畸形 clearance 不猜。
    findings = kicad.check_kicad_pcb(write(head + pads))
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    assert abs(findings[0].detail["threshold"]
               - 0.3 * 39.37007874015748) < 1e-6, findings
    bad = pads.replace("(clearance 0.3)", "(clearance inf)")
    assert kicad.check_kicad_pcb(write(head + bad)) == []
    # diff_pair_gap 只判差分对两网：同类非对网与
    # 单侧绑定均不猜。
    dpads = pads.replace('(net 1 "GND") (clearance 0.3)',
                         '(net 3 "USB_P")').replace(
                             '(net 2 "VCC")', '(net 4 "USB_N")')
    dp_class = (' (net_class "DP" "dp" (clearance 0.1) '
                '(diff_pair_gap 0.3) (add_net "USB_P") '
                '(add_net "USB_N"))\n')
    findings = kicad.check_kicad_pcb(
        write(head + dp_class + dpads))
    assert [f.kind for f in findings] == [
        "SPACING_VIOLATION"], findings
    assert abs(findings[0].detail["threshold"]
               - 0.3 * 39.37007874015748) < 1e-6, findings
    nonpair = dp_class.replace('"USB_P") (add_net "USB_N"',
                               '"GND") (add_net "VCC"')
    plain = pads.replace(" (clearance 0.3)", "")
    assert kicad.check_kicad_pcb(
        write(head + nonpair + plain)) == []
    one_side = (' (net_class "DP" "dp" (clearance 0.1) '
                '(diff_pair_gap 0.3) (add_net "USB_P"))\n')
    assert kicad.check_kicad_pcb(
        write(head + one_side + dpads)) == []
    # track_width/diff_pair_width：窄于声明报
    # TRACK_WIDTH_VIOLATION，等宽不报，arc 采样段
    # 同组只报一条；单项畸形不连带其余规则。
    seg = (' (segment (start 0 5) (end 10 5) '
           '(width 0.1) (layer "F.Cu") (net 1))\n')
    pwr = (' (net_class "PWR" "p" (clearance inf) '
           '(track_width 0.25) (add_net "GND"))\n')
    findings = kicad.check_kicad_pcb(write(head + pwr + seg + ")"))
    assert [f.kind for f in findings] == [
        "TRACK_WIDTH_VIOLATION"], findings
    assert abs(findings[0].detail["threshold"]
               - 0.25 * 39.37007874015748) < 1e-6, findings
    equal = seg.replace("(width 0.1)", "(width 0.25)")
    assert kicad.check_kicad_pcb(write(head + pwr + equal + ")")) == []
    arc = (' (arc (start 0 5) (mid 5 8) (end 10 5) '
           '(width 0.1) (layer "F.Cu") (net 1))\n')
    assert [f.kind for f in kicad.check_kicad_pcb(
        write(head + pwr + arc + ")"))] == [
            "TRACK_WIDTH_VIOLATION"]
    dp_width = (' (net_class "DP" "dp" (track_width 0.1) '
                '(diff_pair_width 0.2) (add_net "USB_P") '
                '(add_net "USB_N"))\n')
    pair_seg = seg.replace("(width 0.1)", "(width 0.15)").replace(
        "(net 1)", "(net 3)")
    assert [f.kind for f in kicad.check_kicad_pcb(
        write(head + dp_width + pair_seg + ")"))] == [
            "TRACK_WIDTH_VIOLATION"]
    # connect_pads 间隙双向：声明 0.5mm、余量
    # 15.7mil 不足恢复 HARD；声明 0.05mm、余量
    # 3.9mil 达标降 WARN；filled 实际铜皮不适用。
    zone = """ (footprint "R" (layer "F.Cu") (at 0 0)
   (pad "1" smd rect (at 0.9 0.9) (size 1 1)
        (layers "F.Cu") (net 2 "VCC")))
 (zone (net 1) (net_name "GND") (layer "F.Cu")
   (connect_pads (clearance 0.5))
   (polygon (pts (xy 0 0) (xy 1.8 0) (xy 1.8 1.8)
                 (xy 0 1.8)))))
"""
    findings = kicad.check_kicad_pcb(write(head + zone))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    small = zone.replace("(clearance 0.5)",
                         "(clearance 0.05)").replace(
        "(xy 1.8 0) (xy 1.8 1.8) (xy 0 1.8)",
        "(xy 1.2 0) (xy 1.2 1.2) (xy 0 1.2)").replace(
            "(at 0.9 0.9)", "(at 0.6 0.6)")
    findings = kicad.check_kicad_pcb(write(head + small))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    filled = zone.replace(
        "(clearance 0.5)", "(clearance 0.05)").replace(
            "))))\n", "))\n   (filled_polygon (layer \"F.Cu\") "
            "(pts (xy 0 0) (xy 1.8 0) (xy 1.8 1.8) "
            "(xy 0 1.8)))))\n")
    findings = kicad.check_kicad_pcb(write(head + filled))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings


def _run_all():
    tests = sorted(name for name, value in globals().items()
                   if name.startswith("test_") and callable(value))
    for name in tests:
        globals()[name]()
        print(f"PASS {name}")
    print(f"{len(tests)} KiCad parser/geometry tests passed")


def test_tr_keepout_merge_caliber():
    # Round TR（TQ 交叉残留文档化）：同一图元同一
    # 限制集的重复 keepout 区合并一条，layer 取
    # 首个命中层。
    zone = ("(zone (net 0) (net_name \"\") (layers \"F.Cu\") "
            "(keepout (tracks not_allowed) (vias allowed) "
            "(pads allowed) (copperpour allowed) "
            "(footprints allowed)) "
            "(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) "
            "(xy 0 20))))")
    text = ("(kicad_pcb (version 20221018) "
            "(layers (0 \"F.Cu\" signal) (2 \"B.Cu\" signal)) "
            "(net 0 \"\") (net 1 \"GND\") "
            "(segment (start 5 5) (end 15 5) (width 0.25) "
            "(layer \"F.Cu\") (net 1)) " + zone + zone + ")")
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(text)
    handle.close()
    keepouts = [f for f in kicad.check_kicad_pcb(handle.name)
                if f.kind == "KEEPOUT_VIOLATION"]
    assert len(keepouts) == 1, keepouts
    assert keepouts[0].detail["layer"] == "F.Cu", keepouts


def test_tt_via_thermal_and_residual_sweep():
    # Round TT：netclass via_dia/via_drill、zone
    # thermal_bridge_width<min_thickness 此前忽略；
    # thermal_gap 不改异网 anti-pad 口径。TR 残留：
    # SHORT detail threshold 不被 netclass 覆写、
    # padstack *.Cu 通配展开+未识别层计数。TS 残
    # 留：connect_pads 重判限 PAD、pour_clearance
    # 只在 SHORT+margin 分支赋值。
    head = ('(kicad_pcb (version 20221018) (generator test) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return kicad.check_kicad_pcb(handle.name)

    cls = ('(net_class "Default" "" (clearance 0.2) '
           '(via_dia 0.8) (via_drill 0.4) '
           '(add_net "GND")) ')
    via = ('(via (at 5 5) (size 0.6) (drill 0.3) '
           '(layers "F.Cu" "B.Cu") (net 1))')
    findings = check(head + cls + via + ")")
    assert [f.kind for f in findings] == [
        "VIA_DIAMETER_VIOLATION", "VIA_DRILL_VIOLATION"], \
        findings
    via_ok = ('(via (at 5 5) (size 0.8) (drill 0.4) '
              '(layers "F.Cu" "B.Cu") (net 1))')
    assert check(head + cls + via_ok + ")") == []
    zone = ('(zone (net 1) (net_name "GND") (layer "F.Cu") '
            '(connect_pads (clearance 0.05)) '
            '(min_thickness 0.25) '
            '(fill yes (thermal_gap 0.5) '
            '(thermal_bridge_width 0.1)) '
            '(polygon (pts (xy 0 0) (xy 0.3 0) '
            '(xy 0.3 0.3) (xy 0 0.3))))')
    pad = ('(footprint "R" (layer "F.Cu") (at 0 0) '
           '(pad "1" smd rect (at 0.15 0.15) (size 0.1 0.1) '
           '(layers "F.Cu") (net 2 "VCC")))')
    findings = check(head + zone + pad + ")")
    kinds = [(f.kind, f.level) for f in findings]
    assert ("THERMAL_BRIDGE_WIDTH_VIOLATION", "HARD") \
        in kinds, kinds
    # thermal_gap 0.5 不放大异网余量：connect 0.05
    # 口径下 margin 3.9mil 仍 WARN 不升 HARD。
    assert ("FOREIGN_NET_SHORT", "WARN") in kinds, kinds
    # TS 残留：LINE 不被 connect_pads 小间隙降级。
    line = ('(segment (start 0.14 0.15) (end 0.16 0.15) '
            '(width 0.02) (layer "F.Cu") (net 2))')
    findings = check(head + zone + line + ")")
    shorts = [f for f in findings
              if f.kind == "FOREIGN_NET_SHORT"]
    assert [(f.level, f.detail.get("foreign_kind"),
             f.detail.get("pour_clearance"))
            for f in shorts] == [("HARD", "LINE", 6.0)], \
        findings
    # TR 残留：SHORT threshold 还原全局 6。
    cls2 = ('(net_class "Default" "" (clearance 0.3) '
            '(add_net "GND") (add_net "VCC")) ')
    pads = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND")) '
            '(pad "2" smd rect (at 0.5 0) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC")))')
    findings = check(head + cls2 + pads + ")")
    shorts = [f for f in findings
              if f.kind == "FOREIGN_NET_SHORT"]
    assert shorts and all(
        f.detail.get("threshold") == 6.0 for f in shorts), \
        findings
    # TR 残留：padstack *.Cu 展开小尺寸、不假报；
    # 未识别列明层计数披露。
    stack = ('(footprint "R" (layer "F.Cu") (at 0 0) '
             '(pad "1" thru_hole rect (at 0 0) (size 2 2) '
             '(drill 0.5) (layers "*.Cu") (net 1 "GND") '
             '(options (clearance outline) (anchor rect)) '
             '(padstack (layer "*.Cu" (shape rect) '
             '(size 0.5 0.5)) '
             '(layer "Nope.Cu" (shape rect) '
             '(size 0.5 0.5)))) '
             '(pad "2" smd rect (at 1.2 0) (size 1 1) '
             '(layers "F.Cu") (net 2 "VCC")))')
    findings = check(head + stack + ")")
    assert [f for f in findings
            if f.kind == "FOREIGN_NET_SHORT"] == [], findings
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(head + stack + ")")
    handle.close()
    board = kicad.parse_kicad_pcb(handle.name)
    assert board.padstack_unrecognized_layer_count == 1, \
        board.padstack_unrecognized_layer_count


def test_tu_zone_priority_and_filled_keyhole_holes():
    # Round TU：(priority N) 此前整段忽略，异网
    # zone 外框重叠一律 HARD——KiCad fill 按优先
    # 级裁决、低优先级被切，重叠是正常意图。现
    # 优先级不同且至少一侧未填充外框时降 WARN
    # 披露；同优先级与 filled-filled 实际铜皮
    # 相交维持 HARD。filled_polygon keyhole 带
    # 洞环此前整环单多边形、桥段成幻影铜边，
    # 现切分子环按深度分类洞环进 holes。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def findings(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    overlap = (
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority {p1}) (polygon (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10) (xy 0 10)))) '
        '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority {p2}) (polygon (pts (xy 5 0) (xy 15 0) '
        '(xy 15 10) (xy 5 10)))))')
    board, found = findings(overlap.format(p1=1, p2=2))
    assert [zone.priority for zone in board.zones] == [1, 2]
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "WARN")], found
    assert found[0].detail["tag"] == "zone-priority-resolved"
    board, found = findings(overlap.format(p1=0, p2=0))
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # filled 高优先级 vs outline 低优先级：外框
    # 意图被实际铜皮裁决，同样 WARN。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) (polygon (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10) (xy 0 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 10 0) (xy 10 10) (xy 0 10)))) '
        '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) (polygon (pts (xy 5 0) (xy 15 0) '
        '(xy 15 10) (xy 5 10)))))')
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "WARN")], found
    # filled-filled 实际铜皮相交不因优先级降级。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) (polygon (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10) (xy 0 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 10 0) (xy 10 10) (xy 0 10)))) '
        '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) (polygon (pts (xy 5 0) (xy 15 0) '
        '(xy 15 10) (xy 5 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 5 0) '
        '(xy 15 0) (xy 15 10) (xy 5 10)))))')
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # keyhole 带洞 filled：洞环进 holes，落洞心
    # 异网焊盘不报；洞内岛 filled 仍是实际铜。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) '
        '(xy 0 20))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 20 0) (xy 20 20) (xy 0 20) (xy 0 0) '
        '(xy 5 5) (xy 15 5) (xy 15 15) (xy 5 15) '
        '(xy 5 5)))) '
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    fills = [e for e in board.to_check3_elements()
             if e.kind == "FILL"]
    assert len(fills) == 1 and len(fills[0].holes) == 1, fills
    assert found == [], found
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) '
        '(xy 0 20))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 20 0) (xy 20 20) (xy 0 20) (xy 0 0) '
        '(xy 5 5) (xy 15 5) (xy 15 15) (xy 5 15) '
        '(xy 5 5))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 8 8) '
        '(xy 12 8) (xy 12 12) (xy 8 12)))) '
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # TT 交叉残留：zone 规则多处冲突声明计数
    # 披露（取值优先级不变）；thermal detail
    # 单位键统一（mm/mil 后缀）。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(min_thickness 0.25) '
        '(connect_pads (clearance 0.5) '
        '(thermal_bridge_width 0.1)) '
        '(fill yes (thermal_gap 0.5) '
        '(thermal_bridge_width 0.2)) '
        '(polygon (pts (xy 0 0) (xy 10 0) (xy 10 10) '
        '(xy 0 10)))))')
    assert board.zone_rule_conflict_count == 1, \
        board.zone_rule_conflict_count
    assert board.zones[0].thermal_bridge_width_mm == 0.2
    thermal = [f for f in found
               if f.kind == "THERMAL_BRIDGE_WIDTH_VIOLATION"]
    assert len(thermal) == 1, found
    detail = thermal[0].detail
    assert detail["thermal_bridge_width_mm"] == 0.2
    assert detail["min_thickness_mm"] == 0.25
    assert abs(detail["threshold_mil"]
               - 0.25 * kicad.MIL_PER_MM) < 1e-9
    assert "thermal_bridge_width" not in detail
    assert "threshold" not in detail
    # 同值多处声明不计冲突。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(thermal_bridge_width 0.2) '
        '(fill yes (thermal_bridge_width 0.2)) '
        '(polygon (pts (xy 0 0) (xy 10 0) (xy 10 10) '
        '(xy 0 10)))))')
    assert board.zone_rule_conflict_count == 0


def test_tv_stale_zone_fill_disclosure_and_fallback():
    # Round TV：filled_polygon 与 outline/层声明
    # 不一致（陈旧填充）此前静默——filled 层未知
    # 整区无元素且 outline 意图不回退（铜皮消失
    # 假绿）、filled 落错层判到错层、filled 点落
    # outline 外零披露、fill no 残留 filled 被忽
    # 略。现逐 zone 计 stale_zone_fill_count 披露，
    # filled 仍按实际铜皮判；filled 全部不可用且
    # 外框可用时回退 POUR 意图口径。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def findings(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    def zone(extra, filled):
        return ('(zone (net 1) (net_name "GND") '
                '(layer "F.Cu") ' + extra + ' '
                '(polygon (pts (xy 0 0) (xy 10 0) '
                '(xy 10 10) (xy 0 10))) ' + filled + ')')

    pad = ('(footprint "X" (layer "F.Cu") (at 0 0) '
           '(pad "1" smd rect (at {x} {y}) (size 1 1) '
           '(layers "F.Cu") (net 2 "VCC")))')
    # 一致 filled：零计数、FILL 判定不变。
    board, found = findings(
        zone("", '(filled_polygon (layer "F.Cu") '
                 '(pts (xy 0 0) (xy 10 0) (xy 10 10) '
                 '(xy 0 10)))') + pad.format(x=5, y=5) + ")")
    assert board.stale_zone_fill_count == 0
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # filled 层未知：计数披露 + 回退 POUR 意图，
    # 落外框内异网焊盘不再假绿。
    board, found = findings(
        zone("", '(filled_polygon (layer "In1.Cu") '
                 '(pts (xy 0 0) (xy 10 0) (xy 10 10) '
                 '(xy 0 10)))') + pad.format(x=5, y=5) + ")")
    assert board.stale_zone_fill_count == 1
    kinds = [e.kind for e in board.to_check3_elements()]
    assert "POUR" in kinds and "FILL" not in kinds, kinds
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "WARN")], found
    # filled 落错层：计数披露，仍按 filled 实际
    # 层判（B.Cu 铜不与 F.Cu 焊盘误判）。
    board, found = findings(
        zone("", '(filled_polygon (layer "B.Cu") '
                 '(pts (xy 0 0) (xy 10 0) (xy 10 10) '
                 '(xy 0 10)))') + pad.format(x=5, y=5) + ")")
    assert board.stale_zone_fill_count == 1
    assert found == [], found
    # filled 点落 outline 外：计数披露，filled
    # 实际铜皮照常判 HARD。
    board, found = findings(
        zone("", '(filled_polygon (layer "F.Cu") '
                 '(pts (xy 20 20) (xy 30 20) (xy 30 30) '
                 '(xy 20 30)))') + pad.format(x=25, y=25)
        + ")")
    assert board.stale_zone_fill_count == 1
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # fill no 残留 filled：计数披露、不产铜。
    board, found = findings(
        zone("(fill no)",
             '(filled_polygon (layer "F.Cu") '
             '(pts (xy 0 0) (xy 10 0) (xy 10 10) '
             '(xy 0 10)))') + pad.format(x=5, y=5) + ")")
    assert board.stale_zone_fill_count == 1
    assert found == [], found
    # 无 filled 的 POUR 意图口径不变、零计数。
    board, found = findings(
        zone("", "") + pad.format(x=5, y=5) + ")")
    assert board.stale_zone_fill_count == 0
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "WARN")], found
    # TU 交叉残留一：四层嵌套 filled（外环/洞/
    # 岛/岛洞分两 filled_polygon）洞环只挂最近
    # 偶深度祖先——岛洞内异网无 finding、岛铜
    # 异网只报一条 HARD。
    four = (
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) '
        '(xy 0 20))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 20 0) (xy 20 20) (xy 0 20) (xy 0 0) '
        '(xy 4 4) (xy 16 4) (xy 16 16) (xy 4 16) '
        '(xy 4 4))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 7 7) '
        '(xy 13 7) (xy 13 13) (xy 7 13) (xy 7 7) '
        '(xy 9 9) (xy 11 9) (xy 11 11) (xy 9 11) '
        '(xy 9 9))))')
    board, found = findings(
        four + pad.format(x=10, y=10) + ")")
    assert found == [], found
    board, found = findings(
        four + pad.format(x=8, y=10) + ")")
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # TU 交叉残留三：负 priority 回退 0 并计数
    # 披露——与 0 优先级异网 zone 重叠不再降
    # WARN（同优先级 HARD）；合法 priority 不计。
    board, found = findings(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority -2) (polygon (pts (xy 0 0) (xy 20 0) '
        '(xy 20 20) (xy 0 20)))) '
        '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(polygon (pts (xy 10 0) (xy 30 0) (xy 30 20) '
        '(xy 10 20)))))')
    assert board.zones[0].priority == 0
    assert board.malformed_zone_priority_count == 1
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    board, found = findings(
        zone("(priority 2)", "") + ")")
    assert board.zones[0].priority == 2
    assert board.malformed_zone_priority_count == 0


def test_tw_zone_fill_area_ratio_mismatch():
    # Round TW：filled/outline 面积比不一致披露。
    # 点包含/层一致时此前零信号：outline 100mm²
    # 只填 1mm²、声明两层只填一层、重复 filled
    # 岛面积和超 outline，现逐 zone 计
    # zone_fill_area_mismatch_count（任一声明层
    # 净面积比 <0.5 或 >1）；正常内缩填充不计，
    # 判定口径不变（仅披露）。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def board_of(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            kicad.check_board(board)
            return board

    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10))) ')
    # 小填充：比值 0.01，计一；stale 不计（层/
    # 点包含一致），两计数正交。
    board = board_of(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        + outline
        + '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
          '(xy 1 0) (xy 1 1) (xy 0 1)))))')
    assert board.zone_fill_area_mismatch_count == 1, board
    assert board.stale_zone_fill_count == 0, board
    # 声明两层只填一层：B.Cu 比值 0，计一。
    board = board_of(
        '(zone (net 1) (net_name "GND") '
        '(layers "F.Cu" "B.Cu") ' + outline
        + '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
          '(xy 10 0) (xy 10 10) (xy 0 10)))))')
    assert board.zone_fill_area_mismatch_count == 1, board
    # 重复 filled 岛：Round TX 起跨条目去重，
    # 面积比按单岛 1.0 不计 mismatch（此前双计
    # 200 > outline 100 误计）。
    board = board_of(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        + outline
        + '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
          '(xy 10 0) (xy 10 10) (xy 0 10))) '
          '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
          '(xy 10 0) (xy 10 10) (xy 0 10)))))')
    assert board.zone_fill_area_mismatch_count == 0, board
    # 正常内缩填充（比值 0.81）与带洞填充（净
    # 面积比 0.75）不计。
    board = board_of(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        + outline
        + '(filled_polygon (layer "F.Cu") (pts (xy 0.5 0.5) '
          '(xy 9.5 0.5) (xy 9.5 9.5) (xy 0.5 9.5)))))')
    assert board.zone_fill_area_mismatch_count == 0, board
    board = board_of(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) '
        '(xy 0 20))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 20 0) (xy 20 20) (xy 0 20) (xy 0 0) '
        '(xy 5 5) (xy 15 5) (xy 15 15) (xy 5 15) '
        '(xy 5 5)))))')
    assert board.zone_fill_area_mismatch_count == 0, board
    # 无 filled（POUR 意图）不计面积比。
    board = board_of(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        + outline + '))')
    assert board.zone_fill_area_mismatch_count == 0, board


def test_tx_zone_fill_island_overlap_and_self_intersect():
    # Round TX：filled 岛间重叠/自交环面积与判定
    # 复核。同 zone 同层岛部分重叠此前零披露、异
    # 网焊盘落重叠区逐岛重复 HARD、面积双计掩盖
    # mismatch；现计 zone_fill_island_overlap_count
    # 且共享 primitive_id 去重只报一条。重复岛跨
    # 条目去重。自交 bowtie 环计
    # zone_fill_self_intersecting_count，奇偶判定
    # 不变（叶内报、腰外不报）。岛落洞内不计重叠。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") '
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at PADXY) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC"))) ')

    def board_of(pad_xy, zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(
                head.replace("PADXY", pad_xy) + zone + ")",
                encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            findings = kicad.check_board(board)
            return board, findings

    outline20 = ('(polygon (pts (xy 0 0) (xy 20 0) '
                 '(xy 20 20) (xy 0 20))) ')
    zone_head = ('(zone (net 1) (net_name "GND") '
                 '(layer "F.Cu") ' + outline20)
    sq1 = ('(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
           '(xy 10 0) (xy 10 10) (xy 0 10))) ')
    sq2 = ('(filled_polygon (layer "F.Cu") (pts (xy 5 0) '
           '(xy 15 0) (xy 15 10) (xy 5 10)))')
    # 重叠岛：计一对，焊盘落重叠区只报一条 HARD。
    board, findings = board_of(
        "7.5 5", zone_head + sq1 + sq2 + ")")
    assert board.zone_fill_island_overlap_count == 1, board
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 重复岛：去重后面积比 100/400=0.25 计
    # mismatch（此前双计 0.5 掩盖），不计重叠。
    board, findings = board_of(
        "5 5", zone_head + sq1 + sq1 + ")")
    assert board.zone_fill_island_overlap_count == 0, board
    assert board.zone_fill_area_mismatch_count == 1, board
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # bowtie 自交环：计自交，叶内焊盘报、腰外不报。
    bowtie = ('(zone (net 1) (net_name "GND") '
              '(layer "F.Cu") '
              '(polygon (pts (xy 0 0) (xy 10 0) '
              '(xy 10 10) (xy 0 10))) '
              '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
              '(xy 10 10) (xy 10 0) (xy 0 10))))')
    board, findings = board_of("2 5", bowtie)
    assert board.zone_fill_self_intersecting_count == 1, board
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    board, findings = board_of("5 1", bowtie)
    assert findings == [], findings
    # 岛落洞内：不计重叠，洞内焊盘不报。
    keyhole = ('(filled_polygon (layer "F.Cu") (pts '
               '(xy 0 0) (xy 20 0) (xy 20 20) (xy 0 20) '
               '(xy 0 0) (xy 5 5) (xy 15 5) (xy 15 15) '
               '(xy 5 15) (xy 5 5))) ')
    island = ('(filled_polygon (layer "F.Cu") (pts '
              '(xy 8 8) (xy 12 8) (xy 12 12) (xy 8 12)))')
    board, findings = board_of(
        "6.5 10", zone_head + keyhole + island + ")")
    assert board.zone_fill_island_overlap_count == 0, board
    assert findings == [], findings
    # 披露计数接 summary 输出（TW 交叉残留）：
    # 非零动态键入 summarize_board，全零不加键。
    board, _findings = board_of(
        "7.5 5", zone_head + sq1 + sq2 + ")")
    summary = kicad.summarize_board(board)
    assert summary["zone_fill_island_overlap_count"] == 1, \
        summary
    board, _findings = board_of(
        "6.5 10", zone_head + keyhole + island + ")")
    summary = kicad.summarize_board(board)
    assert "zone_fill_island_overlap_count" not in summary
    assert "stale_zone_fill_count" not in summary
    assert "malformed_zone_priority_count" not in summary
    # 面积比阈值对称容差（TW 交叉残留）：比值
    # 0.5-5e-10 与 1+5e-10 均在容差内不计，
    # 0.499 计。
    def area_board(width):
        return board_of(
            "15 15",
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") '
            '(polygon (pts (xy 0 0) (xy 10 0) '
            '(xy 10 10) (xy 0 10))) '
            f'(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
            f'(xy {width} 0) (xy {width} 10) '
            '(xy 0 10))))')[0]

    assert area_board(
        "4.999999995").zone_fill_area_mismatch_count == 0
    assert area_board(
        "10.000000005").zone_fill_area_mismatch_count == 0
    assert area_board(
        "4.99").zone_fill_area_mismatch_count == 1

def test_ty_filled_keepout_and_priority_direction():
    # Round TY：filled 岛与 keepout/异网 zone 优先
    # 级重叠判定。copperpour keepout 内 filled 实
    # 际铜皮报 KEEPOUT_VIOLATION（限制项不含
    # copperpour 时不报）。优先级降级分方向：低
    # 优先级 FILL 实际铜皮落入高优先级外框是陈
    # 旧填充实体铜，此前不分方向降 WARN 假绿，
    # 现维持 HARD；高 FILL 对低外框、双外框仍
    # WARN（被切的是低优先级意图）。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def findings(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text + ")",
                            encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return kicad.check_board(board)

    def zone(net, name, outline, extra=""):
        pts = " ".join(f"(xy {x} {y})" for x, y in outline)
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (polygon (pts {pts})) '
                f'{extra} ')

    sq = [(0, 0), (20, 0), (20, 20), (0, 20)]
    fill10 = ('(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
              '(xy 10 0) (xy 10 10) (xy 0 10)))')
    filled_zone = zone(1, "GND", sq, fill10 + ")")
    for restrictions, expected in (
            ("(copperpour not_allowed)",
             [("KEEPOUT_VIOLATION", "HARD")]),
            ("(tracks not_allowed) (vias not_allowed) "
             "(pads not_allowed)", [])):
        keepout = (
            '(zone (net 0) (layer "F.Cu") '
            f'(keepout {restrictions}) '
            '(polygon (pts (xy -5 -5) (xy 25 -5) '
            '(xy 25 25) (xy -5 25))))')
        found = findings(filled_zone + keepout)
        assert [(f.kind, f.level) for f in found] == \
            expected, found
    overlap_outline = [(5, 5), (25, 5), (25, 25), (5, 25)]
    # 低 FILL vs 高 POUR：实际铜皮维持 HARD。
    found = findings(
        zone(1, "GND", sq, "(priority 0) " + fill10 + ")")
        + zone(2, "VCC", overlap_outline, "(priority 1) )"))
    assert [(f.kind, f.level) for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD")], found
    # 高 FILL vs 低 POUR / 双 POUR：WARN 不变。
    for body in (
            zone(1, "GND", sq,
                 "(priority 1) " + fill10 + ")")
            + zone(2, "VCC", overlap_outline,
                   "(priority 0) )"),
            zone(1, "GND", sq, "(priority 0) )")
            + zone(2, "VCC", overlap_outline,
                   "(priority 1) )")):
        found = findings(body)
        assert [(f.kind, f.level) for f in found] == [
            ("FOREIGN_NET_SHORT", "WARN")], found
        assert found[0].detail["tag"] == \
            "zone-priority-resolved"
    # 近距 spacing 同方向口径：低 FILL 近高 POUR
    # 维持 HARD，高 FILL 近低 POUR 降 WARN。
    near_outline = [(10.1, 0), (30, 0), (30, 20),
                    (10.1, 20)]
    found = findings(
        zone(1, "GND", sq, "(priority 0) " + fill10 + ")")
        + zone(2, "VCC", near_outline, "(priority 1) )"))
    assert [(f.kind, f.level) for f in found] == [
        ("SPACING_VIOLATION", "HARD")], found
    found = findings(
        zone(1, "GND", sq, "(priority 1) " + fill10 + ")")
        + zone(2, "VCC", near_outline, "(priority 0) )"))
    assert [(f.kind, f.level) for f in found] == [
        ("SPACING_VIOLATION", "WARN")], found
    # TX 交叉残留一：共享 zone id 限于重叠岛组。
    # 分离岛保留环序号归因，同走线贯穿两岛各报
    # 一条；重叠岛组仍共享 id 只报一条。
    track = ('(segment (start -5 5) (end 35 5) '
             '(width 0.25) (layer "F.Cu") (net 2))')
    separate = (
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 30 0) (xy 30 10) '
        '(xy 0 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 10 0) (xy 10 10) (xy 0 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 20 0) '
        '(xy 30 0) (xy 30 10) (xy 20 10))))')
    found = findings(separate + track)
    assert [(f.kind, f.level, f.detail["primitive_id_a"])
            for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD", "zone:1:1"),
        ("FOREIGN_NET_SHORT", "HARD", "zone:1:2")], found
    overlapping = (
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 20 0) (xy 20 20) '
        '(xy 0 20))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 10 0) (xy 10 10) (xy 0 10))) '
        '(filled_polygon (layer "F.Cu") (pts (xy 5 0) '
        '(xy 15 0) (xy 15 10) (xy 5 10))))')
    found = findings(overlapping + track)
    assert [(f.kind, f.level, f.detail["primitive_id_a"])
            for f in found] == [
        ("FOREIGN_NET_SHORT", "HARD", "zone:1:1")], found
    # TX 交叉残留二：同外环异洞岛重叠检测补洞边
    # 采样（外环采样全落对方边界此前漏检）；
    # 同洞重复岛去重不计。
    def keyhole(hole):
        x0, y0, x1, y1 = hole
        return (
            '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
            '(xy 20 0) (xy 20 20) (xy 0 20) (xy 0 0) '
            f'(xy {x0} {y0}) (xy {x1} {y0}) (xy {x1} {y1}) '
            f'(xy {x0} {y1}) (xy {x0} {y0}))) ')

    def overlap_count(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(
                head
                + '(zone (net 1) (net_name "GND") '
                  '(layer "F.Cu") (polygon (pts (xy 0 0) '
                  '(xy 20 0) (xy 20 20) (xy 0 20))) '
                + body + "))", encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            kicad.check_board(board)
            return board.zone_fill_island_overlap_count

    assert overlap_count(
        keyhole((5, 5, 15, 15))
        + keyhole((8, 8, 12, 12))) == 1
    assert overlap_count(
        '(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
        '(xy 20 0) (xy 20 20) (xy 0 20))) '
        + keyhole((5, 5, 15, 15))) == 1
    assert overlap_count(
        keyhole((5, 5, 15, 15))
        + keyhole((5, 5, 15, 15))) == 0


def test_tz_keepout_multi_instance_attribution():
    # Round TZ：zone filled 岛组与 keepout 多层/
    # 通配归因。pad primitive_id 是
    # pad:<封装名>:<脚号>，同封装多实例同脚号
    # 此前共用 keepout 去重键——第二实例落另一
    # keepout 区的违规被吞。现去重键带网名与锚
    # 点：多实例各报一条；同焊盘通配 "*.Cu" 多
    # 层与重复区仍合并一条（TQ/TR 口径不变）。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def findings(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text + ")",
                            encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return kicad.check_board(board)

    def pad(x, y, net, name, layers='"F.Cu"'):
        return (f'(footprint "R_0603" (layer "F.Cu") '
                f'(at {x} {y}) (pad "1" smd rect '
                f'(at {x} {y}) (size 1 1) '
                f'(layers {layers}) (net {net} "{name}")))')

    def keepout(x0, y0, x1, y1, layer='"F.Cu"',
                layers_node="layer"):
        return (f'(zone (net 0) ({layers_node} {layer}) '
                '(keepout (pads not_allowed)) '
                f'(polygon (pts (xy {x0} {y0}) '
                f'(xy {x1} {y0}) (xy {x1} {y1}) '
                f'(xy {x0} {y1}))))')

    found = findings(
        pad(10, 10, 1, "GND") + pad(50, 50, 2, "VCC")
        + keepout(5, 5, 15, 15)
        + keepout(45, 45, 55, 55))
    assert [(f.kind, f.detail["net_a"]) for f in found] == [
        ("KEEPOUT_VIOLATION", "GND"),
        ("KEEPOUT_VIOLATION", "VCC")], found
    # 同焊盘通配多层 + 重复区：仍合并一条。
    found = findings(
        pad(10, 10, 1, "GND", layers='"F.Cu" "B.Cu"')
        + keepout(5, 5, 15, 15, layer='"*.Cu"',
                  layers_node="layers")
        + keepout(5, 5, 15, 15, layer='"*.Cu"',
                  layers_node="layers"))
    assert [(f.kind, f.detail["layer"]) for f in found] == [
        ("KEEPOUT_VIOLATION", "F.Cu")], found


def test_ua_keepout_unknown_restriction_and_layer():
    # Round UA：keepout 未知限制项/未知层名披露。
    # 限制项拼写错误（track）、未知取值
    # （forbidden）、zone 层名不在层表（Top.Cu/
    # 尾随空格）此前整区静默零 finding 无信号。
    # 现逐项计数入 summary，判定不猜语义；已知
    # 项与通配口径不变。TZ 交叉残留：去重锚点
    # 精确坐标——同封装同脚号同网两实例锚点相
    # 距小于旧舍入粒度仍各报一条。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") (net 2 "VCC") ')

    def board_of(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + text + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    pad = ('(footprint "R" (layer "F.Cu") (at 10 10) '
           '(pad "1" smd rect (at 10 10) (size 1 1) '
           '(layers "F.Cu") (net 1 "GND")))')

    def keepout(restrictions, layer='"F.Cu"'):
        return (f'(zone (net 0) (layer {layer}) '
                f'(keepout {restrictions}) '
                '(polygon (pts (xy 5 5) (xy 15 5) '
                '(xy 15 15) (xy 5 15))))')

    for restrictions, layer, key in (
            ("(track not_allowed)", '"F.Cu"',
             "keepout_unknown_restriction_count"),
            ("(pads forbidden)", '"F.Cu"',
             "keepout_unknown_restriction_count"),
            ("(pads not_allowed)", '"Top.Cu"',
             "zone_unknown_layer_count"),
            ("(pads not_allowed)", '"F.Cu "',
             "zone_unknown_layer_count")):
        board = board_of(pad + keepout(restrictions, layer))
        assert kicad.check_board(board) == []
        summary = kicad.summarize_board(board)
        assert summary.get(key) == 1, summary
    # 已知项照常判、计数零不入 summary。
    board = board_of(pad + keepout("(pads not_allowed)"))
    assert [f.kind for f in kicad.check_board(board)] == [
        "KEEPOUT_VIOLATION"]
    summary = kicad.summarize_board(board)
    assert "keepout_unknown_restriction_count" not in summary
    assert "zone_unknown_layer_count" not in summary
    # 精确锚点：两实例锚点相距 0.0001mm
    # （0.0039 mil，旧 round 0.001 mil 仍可分；
    # 取 0.00001mm=0.00039 mil 小于粒度）分落
    # 两 keepout 区，各报一条。
    def pad_at(x):
        return (f'(footprint "R" (layer "F.Cu") '
                f'(at {x} 10) (pad "1" smd rect '
                f'(at {x} 10) (size 0.001 0.001) '
                '(layers "F.Cu") (net 1 "GND")))')
    board = board_of(
        pad_at("10") + pad_at("10.00001")
        + keepout("(pads not_allowed)"))
    found = [f for f in kicad.check_board(board)
             if f.kind == "KEEPOUT_VIOLATION"]
    assert len(found) == 2, found

def test_ub_zone_unknown_fill_connect_pads():
    # Round UB：zone 未知 fill/connect_pads 形态披露。
    # fill 未知值此前当 yes、畸形 clearance 静默回退
    # 全局余量、未知模式/嵌套项/重复声明全无信号。
    # 现逐项计数入 summary，判定口径不变；已知
    # smoothing/island 选项与 thru_hole_only 不计数。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    def zone(extra):
        return (f'(zone (net 1) (layer "F.Cu") {extra} '
                f'{outline})')

    for extra, fill_count, connect_count in (
            ("(fill maybe)", 1, 0),
            ("(fill)", 1, 0),
            ("(fill yes) (fill no)", 1, 0),
            ("(fill yes (bogus 1))", 1, 0),
            ("(fill yes (smoothing fillet) "
             "(island_removal_mode 1))", 0, 0),
            # Round UD：缺模式另计一项（UB 交叉
            # 残留），下两形态各 2（缺模式+畸形
            # clearance）。
            ("(connect_pads (clearance abc))", 0, 2),
            ("(connect_pads (clearance))", 0, 2),
            ("(connect_pads bogus (clearance 0.5))", 0, 1),
            ("(connect_pads yes (clearance 0.5) "
             "(clearance 0.9))", 0, 1),
            ("(connect_pads yes (bogus 1) "
             "(clearance 0.5))", 0, 1),
            ("(connect_pads thru_hole_only "
             "(clearance 0.5))", 0, 0),
            ("(fill no) (connect_pads no "
             "(clearance 0.5))", 0, 0)):
        board = board_of(zone(extra))
        summary = kicad.summarize_board(board)
        assert summary.get(
            "zone_unknown_fill_count", 0) == fill_count, \
            (extra, summary)
        assert summary.get(
            "zone_unknown_connect_pads_count", 0) \
            == connect_count, (extra, summary)
    # 判定口径不变：未知 fill 保守按有铜、首声明胜。
    board = board_of(zone("(fill maybe)"))
    assert board.zones[0].fill is True
    board = board_of(zone(
        "(connect_pads yes (clearance 0.5) "
        "(clearance 0.9))"))
    assert board.zones[0].connect_pads_clearance_mm == 0.5


def test_uc_zone_hatch_island_smoothing_disclosure():
    # Round UC：zone hatch/island_removal 未应用形
    # 态披露。zone 级 (hatch style pitch) 此前整段
    # 忽略；fill 子项 smoothing/island_removal_
    # mode/island_area_min/radius 此前只认名字不
    # 验取值。现逐项计数入 summary（hatch 独立
    # 键），判定口径不变；合法形态不计数。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    def zone(extra):
        return (f'(zone (net 1) (layer "F.Cu") {extra} '
                f'{outline})')

    for extra, fill_count, hatch_count in (
            ("(hatch bogus 0.5)", 0, 1),
            ("(hatch edge -1)", 0, 1),
            ("(hatch)", 0, 1),
            ("(hatch edge 0.5) (hatch full 0.5)", 0, 1),
            ("(hatch edge 0.5)", 0, 0),
            ("(hatch none 0.5)", 0, 0),
            ("(fill yes (island_removal_mode 9))", 1, 0),
            ("(fill yes (island_removal_mode))", 1, 0),
            ("(fill yes (island_area_min abc))", 1, 0),
            ("(fill yes (smoothing bogus))", 1, 0),
            ("(fill yes (smoothing fillet) (radius -1))",
             1, 0),
            ("(fill yes (smoothing fillet) "
             "(smoothing chamfer))", 1, 0),
            ("(fill yes (smoothing fillet) (radius 0.1) "
             "(island_removal_mode 2) "
             "(island_area_min 0.5))", 0, 0),
            ("(fill yes (smoothing none) "
             "(island_removal_mode 0))", 0, 0)):
        summary = kicad.summarize_board(
            board_of(zone(extra)))
        assert summary.get(
            "zone_unknown_fill_count", 0) == fill_count, \
            (extra, summary)
        assert summary.get(
            "zone_unknown_hatch_count", 0) == hatch_count, \
            (extra, summary)


def test_ud_zone_polygon_unknown_and_ub_residuals():
    # Round UD：KiCad zone 未知 outline/polygon
    # 形态披露 + UB 交叉残留。未知 zone 子节点
    # （outline 误拼）、重复 polygon/pts、多余
    # 子节点、畸形 xy、环 <3 点、filled 缺
    # layer 此前全静默；connect_pads 缺模式与
    # fill/connect 额外裸标量同样静默。现逐项
    # 计数入 summary，判定口径不变；合法形态不
    # 计数。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 1 "GND") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    def zone(extra, poly=outline):
        return (f'(zone (net 1) (layer "F.Cu") {extra} '
                f'{poly})')

    cases = (
        # (zone 文本, polygon 计数, fill 计数,
        #  connect 计数, hatch 计数)
        (zone("", "(outline (pts (xy 0 0) (xy 10 0) "
                  "(xy 10 10)))"), 1, 0, 0, 0),
        (zone("", outline + " " + outline), 1, 0, 0, 0),
        (zone("", "(polygon (pts (xy 0 0) (xy 10 0) "
                  "(xy x y) (xy 0 10)))"), 1, 0, 0, 0),
        (zone("", "(polygon (pts (xy 0 0) "
                  "(xy 10 0)))"), 1, 0, 0, 0),
        (zone("", "(polygon (pts (xy 0 0) (xy 10 0) "
                  "(xy 10 10) (xy 0 10)) "
                  "(arc (start 0 0)))"), 1, 0, 0, 0),
        (zone("", "(polygon (pts (xy 0 0) (xy 10 0) "
                  "(xy 10 10) (xy 0 10)) "
                  "(pts (xy 1 1) (xy 2 1) (xy 2 2)))"),
         # UE 修：UD 两元组少 hatch 值、基线即
         # unpack 崩，补 0 后 UD pin 真跑通。
         1, 0, 0, 0),
        (zone("(filled_polygon (layer \"F.Cu\") "
              "(pts (xy 0 0) (xy 5 0)))"), 1, 0, 0, 0),
        (zone("(filled_polygon "
              "(pts (xy 0 0) (xy 5 0) (xy 5 5) "
              "(xy 0 5)))"), 1, 0, 0, 0),
        (zone("(filled_polygon (layer \"F.Cu\") "
              "(pts (xy 0 0) (xy 5 0) (xy x y) "
              "(xy 0 5)))"), 1, 0, 0, 0),
        (zone("(connect_pads)"), 0, 0, 1, 0),
        (zone("(connect_pads (clearance 0.5))"),
         0, 0, 1, 0),
        (zone("(fill yes bogus)"), 0, 1, 0, 0),
        (zone("(connect_pads yes bogus)"), 0, 0, 1, 0),
        # UC 残留：hatch style/pitch 双畸形独立
        # 计 2、多余项逐项计；island_removal_
        # mode 合法集 0/1/2（1 不计数）。
        (zone("(hatch bogus -1)"), 0, 0, 0, 2),
        (zone("(hatch edge 0.5 extra)"), 0, 0, 0, 1),
        (zone("(hatch full 0.5)"), 0, 0, 0, 0),
        (zone("(fill yes (island_removal_mode 1))"),
         0, 0, 0, 0),
        (zone("(uuid \"abc\") (name \"z\") (hatch edge "
              "0.5) (priority 1) (connect_pads yes "
              "(clearance 0.5)) (fill yes) "
              "(filled_polygon (layer \"F.Cu\") "
              "(pts (xy 0 0) (xy 5 0) (xy 5 5) "
              "(xy 0 5)))"), 0, 0, 0, 0),
    )
    for text, poly_count, fill_count, conn_count, \
            hatch_count in cases:
        summary = kicad.summarize_board(board_of(text))
        assert summary.get(
            "zone_unknown_polygon_count", 0) == poly_count, \
            (text, summary)
        assert summary.get(
            "zone_unknown_fill_count", 0) == fill_count, \
            (text, summary)
        assert summary.get(
            "zone_unknown_connect_pads_count", 0) \
            == conn_count, (text, summary)
        assert summary.get(
            "zone_unknown_hatch_count", 0) \
            == hatch_count, (text, summary)


def test_ue_zone_net_layer_unknown_disclosure():
    # Round UE：KiCad zone 未知 net/layer 子节点
    # 形态披露。重复 net/net_name/layer/layers
    # （首胜）、net 与 net_name 名冲突、net id
    # 不在网表/缺值/多余项、layer 与 layers 并
    # 存（合并扩层）、层名重复、缺值/空/多余
    # 项、无 net 无 layer 此前全静默。现逐项计
    # zone_unknown_net_layer_count 入 summary，
    # 判定口径不变；正常 (net id)+(net_name 同
    # 名)、net 0 keepout、layers 多层不计数。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    cases = (
        # (zone 文本, 计数, net, layer_names)
        (f'(zone (net 1) (net_name "GND") '
         f'(layer "F.Cu") {outline})',
         0, "GND", ("F.Cu",)),
        (f'(zone (net 0) (net_name "") (layer "F.Cu") '
         f'(keepout (tracks not_allowed)) {outline})',
         0, None, ("F.Cu",)),
        (f'(zone (net 1) (layers "F.Cu" "B.Cu") '
         f'{outline})', 0, "GND", ("F.Cu", "B.Cu")),
        (f'(zone (net 1) (net 2) (layer "F.Cu") '
         f'{outline})', 1, "GND", ("F.Cu",)),
        (f'(zone (net 1) (net_name "VCC") '
         f'(layer "F.Cu") {outline})',
         1, "GND", ("F.Cu",)),
        (f'(zone (net 1) (net_name "GND") '
         f'(net_name "VCC") (layer "F.Cu") {outline})',
         1, "GND", ("F.Cu",)),
        (f'(zone (net) (layer "F.Cu") {outline})',
         1, None, ("F.Cu",)),
        (f'(zone (net 99) (layer "F.Cu") {outline})',
         1, None, ("F.Cu",)),
        (f'(zone (net 1 "GND" extra) (layer "F.Cu") '
         f'{outline})', 1, "GND", ("F.Cu",)),
        (f'(zone (net 1 "VCC") (layer "F.Cu") '
         f'{outline})', 1, "VCC", ("F.Cu",)),
        (f'(zone (layer "F.Cu") {outline})',
         1, None, ("F.Cu",)),
        (f'(zone (net 1) (layer "F.Cu") '
         f'(layers "B.Cu") {outline})',
         1, "GND", ("F.Cu", "B.Cu")),
        (f'(zone (net 1) (layer "F.Cu") '
         f'(layer "B.Cu") {outline})',
         1, "GND", ("F.Cu",)),
        (f'(zone (net 1) (layers "F.Cu") '
         f'(layers "B.Cu") {outline})',
         1, "GND", ("F.Cu",)),
        (f'(zone (net 1) (layers "F.Cu" "F.Cu") '
         f'{outline})', 1, "GND", ("F.Cu", "F.Cu")),
        (f'(zone (net 1) (layer) {outline})',
         1, "GND", ()),
        (f'(zone (net 1) (layers) {outline})',
         1, "GND", ()),
        (f'(zone (net 1) (layer "F.Cu" "B.Cu") '
         f'{outline})', 1, "GND", ("F.Cu",)),
        (f'(zone (net 1) {outline})', 1, "GND", ()),
    )
    for text, count, net, layer_names in cases:
        board = board_of(text)
        summary = kicad.summarize_board(board)
        assert summary.get(
            "zone_unknown_net_layer_count", 0) == count, \
            (text, summary)
        assert board.zones[0].net == net, text
        assert board.zones[0].layer_names == layer_names, \
            text
    # UD 交叉残留：pts 内 arc 合法形态采样入环
    # （此前当畸形点丢弃、弧外凸铜区不可见且误
    # 计 unknown）；畸形 arc 仍逐项计数。
    arc_zone = (
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(fill yes) (polygon (pts (xy 0 0) (xy 10 0) '
        '(arc (start 10 0) (mid 15 5) (end 10 10)) '
        '(xy 0 10))) (filled_polygon (layer "F.Cu") '
        '(pts (xy 0 0) (xy 10 0) '
        '(arc (start 10 0) (mid 15 5) (end 10 10)) '
        '(xy 0 10))))')
    board = board_of(arc_zone)
    summary = kicad.summarize_board(board)
    assert "zone_unknown_polygon_count" not in summary, \
        summary
    assert max(point.x for point in
               board.zones[0].outline) > 14.9
    bad_board = board_of(arc_zone.replace(
        "(mid 15 5)", "(mid x y)"))
    assert kicad.summarize_board(bad_board).get(
        "zone_unknown_polygon_count") == 2


def test_uf_zone_meta_unknown_disclosure():
    # Round UF：KiCad zone 未知 name/uuid/locked/
    # min_thickness 子节点形态披露。真洞：四子节点
    # 此前只认名字不验取值——重复声明首胜、缺值/
    # 多余项、locked 未知值、min_thickness 畸形回
    # 退 None 全静默。现逐项计 zone_unknown_meta_
    # count 入 summary，判定口径不变；(locked)/
    # (locked yes)/(locked no)、min_thickness 0
    # 为合法形态不计数。空 name 为合法空值不计
    # 畸形（Round UT，US 交叉残留；US 曾与空
    # uuid 同口径，旧 pin 期望随之更新），空
    # uuid 维持畸形。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    cases = (
        # (zone 附加子节点, 计数, min_thickness)
        ('(name "z1") (uuid "abc") (locked yes) '
         '(min_thickness 0.25)', 0, 0.25),
        ('(locked)', 0, None),
        ('(locked no) (name "") (min_thickness 0)',
         0, 0.0),
        ('(name) (uuid) (locked) (min_thickness)',
         3, None),
        ('(name "a" "b") (uuid "a" "b") '
         '(locked yes no) (min_thickness 0.25 0.5)',
         4, 0.25),
        ('(name "a") (name "b") (uuid "a") (uuid "b") '
         '(locked yes) (locked no) '
         '(min_thickness 0.25) (min_thickness 0.5)',
         4, 0.25),
        ('(uuid "") (locked maybe) '
         '(min_thickness abc)', 3, None),
        ('(min_thickness -1)', 1, None),
        ('(min_thickness (0.25))', 1, None),
        ('(name (nested))', 1, None),
    )
    for extra, count, thickness in cases:
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        summary = kicad.summarize_board(board)
        assert summary.get(
            "zone_unknown_meta_count", 0) == count, \
            (extra, summary)
        assert board.zones[0].min_thickness_mm == \
            thickness, extra
        if count == 0:
            assert "zone_unknown_meta_count" not in summary
    # UE 交叉残留：arc 子节点坐标个数严格校验
    # （多余坐标此前被静默忽略）、arc 链连续性
    # （起点与前一点不重合计数丢弃不猜）、list 型
    # 层名计数后不追加 layer_names、net/layer 三
    # 组合计数口径（缺一计 1、双缺计 2）。
    arc_head = ('(zone (net 1) (layer "F.Cu") (fill yes) '
                '(polygon (pts (xy 0 0) (xy 10 0) ')
    arc_tail = ' (xy 0 10))))'
    board = board_of(
        arc_head + '(arc (start 10 0 99) (mid 15 5) '
        '(end 10 10))' + arc_tail)
    assert kicad.summarize_board(board).get(
        "zone_unknown_polygon_count") == 1
    assert max(point.x for point in
               board.zones[0].outline) == 10.0
    board = board_of(
        arc_head + '(arc (start 12 0) (mid 15 5) '
        '(end 10 10))' + arc_tail)
    assert kicad.summarize_board(board).get(
        "zone_unknown_polygon_count") == 1
    assert max(point.x for point in
               board.zones[0].outline) == 10.0
    board = board_of(
        arc_head + '(arc (start 10 0) (mid 15 5) '
        '(end 10 10))' + arc_tail)
    assert "zone_unknown_polygon_count" not in \
        kicad.summarize_board(board)
    assert max(point.x for point in
               board.zones[0].outline) > 14.9
    board = board_of(
        f'(zone (net 1) (layer ("F.Cu")) {outline})')
    summary = kicad.summarize_board(board)
    assert summary.get("zone_unknown_net_layer_count") == 1
    assert "zone_unknown_layer_count" not in summary
    assert board.zones[0].layer_names == ()
    board = board_of(
        f'(zone (net 1) (layers "F.Cu" ("B.Cu")) '
        f'{outline})')
    assert kicad.summarize_board(board).get(
        "zone_unknown_net_layer_count") == 1
    assert board.zones[0].layer_names == ("F.Cu",)
    for zone, count in (
            (f'(zone (layer "F.Cu") {outline})', 1),
            (f'(zone (net 1) {outline})', 1),
            (f'(zone {outline})', 2)):
        assert kicad.summarize_board(board_of(zone)).get(
            "zone_unknown_net_layer_count") == count, zone


def test_ug_zone_filled_attr_clearance_disclosure():
    # Round UG：KiCad zone 未知 filled_areas_
    # thickness/attr/clearance 子节点形态披露。
    # 真洞：三子节点此前只认名字不验取值全静默，
    # 直挂 clearance 合法值整段忽略、anti-pad
    # 余量恒按全局口径假降 WARN。现逐项计
    # zone_unknown_attr_count 入 summary，直挂
    # clearance 作 connect_pads 未声明时回退、
    # 冲突计数 connect 优先；attr 只验结构不猜
    # teardrop type 取值集。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    cases = (
        ('(filled_areas_thickness yes)', 0, None),
        ('(filled_areas_thickness no) '
         '(attr (teardrop (type pth)))', 0, None),
        ('(filled_areas_thickness maybe)', 1, None),
        ('(filled_areas_thickness)', 1, None),
        ('(filled_areas_thickness yes no)', 1, None),
        ('(filled_areas_thickness yes) '
         '(filled_areas_thickness no)', 1, None),
        ('(attr bogus)', 1, None),
        ('(attr)', 1, None),
        ('(attr (teardrop (type)))', 1, None),
        ('(attr (teardrop (type pth extra)))', 1, None),
        # UH：空 teardrop 逐个计数（重复 attr 1
        # + 空 teardrop 2），此前只计重复一项。
        ('(attr (teardrop)) (attr (teardrop))', 3, None),
        ('(clearance 0.5)', 0, 0.5),
        ('(clearance abc)', 1, None),
        ('(clearance)', 1, None),
        ('(clearance 0.5 0.6)', 1, 0.5),
        ('(clearance 0.5) (clearance 0.6)', 1, 0.5),
        ('(clearance -1)', 1, None),
    )
    for extra, count, clearance in cases:
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        summary = kicad.summarize_board(board)
        assert summary.get(
            "zone_unknown_attr_count", 0) == count, \
            (extra, summary)
        assert board.zones[0].connect_pads_clearance_mm \
            == clearance, extra
        if count == 0:
            assert "zone_unknown_attr_count" not in summary
    # 直挂与 connect 声明冲突计数、connect 优先；
    # 同值不计数。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes (clearance 0.25)) {outline})')
    assert kicad.summarize_board(board).get(
        "zone_rule_conflict_count") == 1
    assert board.zones[0].connect_pads_clearance_mm == 0.25
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes (clearance 0.5)) {outline})')
    assert "zone_rule_conflict_count" not in \
        kicad.summarize_board(board)
    # 直挂 clearance 余量判定：声明 0.5mm、余量
    # 不足维持 HARD（此前忽略假降 WARN）。
    zone = (' (footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0.9 0.9) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC"))) '
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") (clearance 0.5) '
            '(polygon (pts (xy 0 0) (xy 1.8 0) '
            '(xy 1.8 1.8) (xy 0 1.8))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "b.kicad_pcb"
        path.write_text(head + zone + ")",
                        encoding="utf-8")
        findings = kicad.check_kicad_pcb(path)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # UF 交叉残留：重复 meta/attr 节点畸形取值
    # 逐项计数（重复与畸形分别计）；arc 起点与
    # 前一点近重合（<=1e-6mm）吸附不计数、超
    # 容差仍计数丢弃。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (locked yes) '
        f'(locked maybe) (min_thickness 0.25) '
        f'(min_thickness abc) {outline})')
    assert kicad.summarize_board(board).get(
        "zone_unknown_meta_count") == 4
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") '
        f'(filled_areas_thickness yes) '
        f'(filled_areas_thickness maybe) '
        f'(clearance 0.5) (clearance abc) {outline})')
    assert kicad.summarize_board(board).get(
        "zone_unknown_attr_count") == 4
    assert board.zones[0].connect_pads_clearance_mm == 0.5
    arc_head = ('(zone (net 1) (layer "F.Cu") (fill yes) '
                '(polygon (pts (xy 0 0) (xy 10 0) ')
    arc_tail = ' (xy 0 10))))'
    board = board_of(
        arc_head + '(arc (start 10.0000005 0) '
        '(mid 15 5) (end 10 10))' + arc_tail)
    assert "zone_unknown_polygon_count" not in \
        kicad.summarize_board(board)
    assert max(point.x for point in
               board.zones[0].outline) > 14.9
    board = board_of(
        arc_head + '(arc (start 10.000002 0) '
        '(mid 15 5) (end 10 10))' + arc_tail)
    assert kicad.summarize_board(board).get(
        "zone_unknown_polygon_count") == 1
    assert max(point.x for point in
               board.zones[0].outline) == 10.0


def test_uh_zone_priority_keepout_repeat_nested():
    # Round UH：KiCad zone 未知 priority/keepout
    # 子节点重复与嵌套形态披露。真洞：重复
    # priority 静默首胜、空 priority/多余项静
    # 默；重复 keepout 只取首个、后续限制整段
    # 丢失（vias 限制不可见），空 keepout/限制
    # 项多余项/同名限制重复静默。现逐项计数，
    # keepout 限制取并集、priority 首声明胜。
    # UG 交叉残留：connect clearance 畸形不回
    # 退直挂值、冲突比较 1e-9 容差、attr 合法
    # 形态集按规范核定 (teardrop (type pth|via))、
    # filled_areas_thickness 组合畸形逐项计数。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    for extra, count, priority in (
            ('(priority 2)', 0, 2),
            ('(priority 2) (priority 5)', 1, 2),
            ('(priority)', 1, 0),
            ('(priority 2 3)', 1, 2),
            ('(priority -1) (priority 3)', 2, 0),
            ('(priority 2) (priority abc)', 2, 2)):
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        assert kicad.summarize_board(board).get(
            "malformed_zone_priority_count", 0) \
            == count, extra
        assert board.zones[0].priority == priority, extra
    for extra, count, keepout in (
            ('(keepout (tracks not_allowed))',
             0, {"tracks"}),
            ('(keepout (tracks not_allowed)) '
             '(keepout (vias not_allowed))',
             1, {"tracks", "vias"}),
            ('(keepout)', 1, set()),
            ('(keepout (tracks not_allowed extra))',
             1, {"tracks"}),
            ('(keepout (tracks not_allowed) '
             '(tracks allowed))', 1, {"tracks"}),
            ('(keepout (tracks allowed) '
             '(tracks not_allowed))', 1, {"tracks"}),
            ('(keepout (tracks allowed))', 0, set())):
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        assert kicad.summarize_board(board).get(
            "keepout_unknown_restriction_count", 0) \
            == count, extra
        assert set(board.zones[0].keepout) == keepout, \
            extra
    # UG 残留：connect clearance 畸形不回退直
    # 挂值（余量回全局口径）；未声明才回退。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes (clearance abc)) {outline})')
    assert board.zones[0].connect_pads_clearance_mm \
        is None
    assert kicad.summarize_board(board).get(
        "zone_unknown_connect_pads_count") == 1
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes) {outline})')
    assert board.zones[0].connect_pads_clearance_mm \
        == 0.5
    # 冲突比较容差：表述差 1e-10 不计冲突、
    # 差 1e-6 计冲突 connect 优先。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes (clearance 0.5000000001)) '
        f'{outline})')
    assert "zone_rule_conflict_count" not in \
        kicad.summarize_board(board)
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") (clearance 0.5) '
        f'(connect_pads yes (clearance 0.500001)) '
        f'{outline})')
    assert kicad.summarize_board(board).get(
        "zone_rule_conflict_count") == 1
    # attr 合法形态集：pth/via 合法，未知 type/
    # teardrop 与 type 重复逐项计数。
    for extra, count in (
            ('(attr (teardrop (type pth)))', 0),
            ('(attr (teardrop (type via)))', 0),
            ('(attr (teardrop (type bogus)))', 1),
            ('(attr (teardrop (type pth) (type via)))',
             1),
            ('(attr (teardrop (type pth)) '
             '(teardrop (type via)))', 1),
            ('(attr (teardrop))', 1)):
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        assert kicad.summarize_board(board).get(
            "zone_unknown_attr_count", 0) == count, extra
    # filled_areas_thickness 组合畸形：重复+
    # 畸形值+多余项逐项计数。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") '
        f'(filled_areas_thickness yes) '
        f'(filled_areas_thickness maybe extra) '
        f'{outline})')
    assert kicad.summarize_board(board).get(
        "zone_unknown_attr_count") == 3
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") '
        f'(filled_areas_thickness maybe) '
        f'(filled_areas_thickness) {outline})')
    assert kicad.summarize_board(board).get(
        "zone_unknown_attr_count") == 3


def test_ui_zone_connect_thermal_repeat_nested():
    # Round UI：KiCad zone 未知 connect_pads
    # thermal 子节点重复与嵌套形态披露。真洞：
    # thermal_gap/thermal_bridge_width/min_
    # thickness 在 connect_pads/fill/zone 直挂
    # 三父节点只认名字取首声明合法值，重复声
    # 明、缺值/多余项/嵌套列表/非数值全静默，
    # 畸形值使规则整段消失零披露。现逐声明验
    # 形态计数（connect 父计 zone_unknown_
    # connect_pads_count、fill 父计 zone_
    # unknown_fill_count、直挂 thermal 计 zone_
    # unknown_attr_count），判定首声明合法值胜。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(zone):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + zone + ")",
                            encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    for extra, key, count in (
            ('(connect_pads yes (clearance 0.5) '
             '(thermal_gap 0.3) (thermal_bridge_width 0.4)) '
             '(fill yes)', "zone_unknown_connect_pads_count", 0),
            ('(connect_pads yes (thermal_gap 0.3) '
             '(thermal_gap 0.9)) (fill yes)',
             "zone_unknown_connect_pads_count", 1),
            ('(connect_pads yes (thermal_gap abc)) (fill yes)',
             "zone_unknown_connect_pads_count", 1),
            ('(connect_pads yes (thermal_gap (0.3))) '
             '(fill yes)',
             "zone_unknown_connect_pads_count", 1),
            ('(connect_pads yes (thermal_bridge_width 0.3 0.9)) '
             '(fill yes)',
             "zone_unknown_connect_pads_count", 1),
            ('(connect_pads yes (thermal_gap)) (fill yes)',
             "zone_unknown_connect_pads_count", 1),
            ('(connect_pads yes (min_thickness abc)) '
             '(fill yes)',
             "zone_unknown_connect_pads_count", 1),
            # 重复 connect 子节点内畸形 thermal 逐项
            # 计（重复父节点 1 + 畸形值 1）。
            ('(connect_pads yes (clearance 0.5)) '
             '(connect_pads yes (thermal_gap abc)) '
             '(fill yes)',
             "zone_unknown_connect_pads_count", 2),
            ('(fill yes (thermal_gap abc) '
             '(thermal_bridge_width))',
             "zone_unknown_fill_count", 2),
            ('(fill yes) (thermal_gap 0.3) '
             '(thermal_gap 0.9)',
             "zone_unknown_attr_count", 1),
            ('(fill yes) (thermal_bridge_width xyz)',
             "zone_unknown_attr_count", 1)):
        board = board_of(
            f'(zone (net 1) (layer "F.Cu") {extra} '
            f'{outline})')
        assert kicad.summarize_board(board).get(
            key, 0) == count, extra
    # 首声明合法值胜、畸形不猜。
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") '
        f'(connect_pads yes (thermal_gap 0.3) '
        f'(thermal_gap 0.9)) (fill yes) {outline})')
    assert board.zones[0].thermal_gap_mm == 0.3
    board = board_of(
        f'(zone (net 1) (layer "F.Cu") '
        f'(connect_pads yes (thermal_gap abc)) '
        f'(fill yes) {outline})')
    assert board.zones[0].thermal_gap_mm is None


def test_uj_zone_fill_thermal_connect_clearance_conflicts():
    # Round UJ：KiCad zone 未知 fill thermal 与
    # connect clearance 组合冲突披露复核。真洞：
    # 重复 fill/connect 父节点（及同父重复声明）
    # 内的合法冲突值只计重复未知数、不计规则
    # 冲突；fill/connect 内 min_thickness 合法
    # 声明整段静默忽略、bridge 违规不判。现冲突
    # 值集含全部父节点全部声明，min_thickness
    # 直挂缺席时 fill/connect 回退（直挂畸形不
    # 回退）。fill thermal_gap 与 connect
    # clearance 是不同规则（同网热焊盘 vs 异网
    # anti-pad），并存不计冲突，pin 锁定。
    head = ('(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    outline = ('(polygon (pts (xy 0 0) (xy 10 0) '
               '(xy 10 10) (xy 0 10)))')

    def board_of(extra):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(
                head + f'(zone (net 1) (layer "F.Cu") '
                f'{extra} {outline}))', encoding="utf-8")
            return kicad.parse_kicad_pcb(path)

    board = board_of(
        '(fill yes (thermal_gap 0.5)) '
        '(connect_pads yes (clearance 0.2))')
    assert board.zones[0].thermal_gap_mm == 0.5
    assert board.zones[0].connect_pads_clearance_mm == 0.2
    assert "zone_rule_conflict_count" not in \
        kicad.summarize_board(board)
    for extra in (
            '(fill yes (thermal_gap 0.5)) '
            '(fill yes (thermal_gap 0.3))',
            '(connect_pads yes (thermal_gap 0.3)) '
            '(connect_pads yes (thermal_gap 0.5)) '
            '(fill yes)',
            '(fill yes (thermal_gap 0.5) '
            '(thermal_gap 0.3))',
            '(connect_pads yes (clearance 0.2)) '
            '(connect_pads yes (clearance 0.5)) '
            '(fill yes)',
            '(connect_pads yes (clearance 0.2) '
            '(clearance 0.5)) (fill yes)'):
        board = board_of(extra)
        assert kicad.summarize_board(board).get(
            "zone_rule_conflict_count") == 1, extra
    # 首声明合法值胜口径不变。
    board = board_of(
        '(fill yes (thermal_gap 0.5)) '
        '(fill yes (thermal_gap 0.3))')
    assert board.zones[0].thermal_gap_mm == 0.5
    board = board_of(
        '(connect_pads yes (clearance 0.2)) '
        '(connect_pads yes (clearance 0.5)) (fill yes)')
    assert board.zones[0].connect_pads_clearance_mm == 0.2
    # min_thickness 直挂缺席时 fill/connect 回退；
    # 直挂畸形不回退。
    for extra in (
            '(fill yes (min_thickness 0.5) '
            '(thermal_bridge_width 0.3))',
            '(fill yes (thermal_bridge_width 0.3)) '
            '(connect_pads yes (min_thickness 0.5))'):
        board = board_of(extra)
        assert board.zones[0].min_thickness_mm == 0.5, extra
        assert board.zones[0].thermal_bridge_width_mm == 0.3
    board = board_of(
        '(fill yes (min_thickness 0.5)) '
        '(min_thickness abc)')
    assert board.zones[0].min_thickness_mm is None


def test_uk_netclass_zone_connect_clearance_combination():
    # Round UK：KiCad netclass clearance 与 zone
    # connect clearance 组合冲突披露复核。真
    # 洞：POUR 内异网焊盘余量重判只看 connect
    # 声明（无声明只看全局假设），两网 netclass
    # 间隙更大时余量不足仍降 WARN 假绿——
    # connect 0.05mm + netclass 0.2mm、余量
    # 3.9mil 此前 WARN。现要求取 connect（仅
    # PAD）/全局假设与两网 netclass 对阈值之
    # 大，netclass 占优时 detail 披露两声明值；
    # LINE 不受 connect 约束但受 netclass 约束。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        with _tracked_named_temporary_file(
                "w", suffix=".kicad_pcb",
                delete=False) as handle:
            handle.write(text)
            path = handle.name
        return kicad.check_kicad_pcb(path)

    # 余量 0.1mm=3.937mil，connect 0.05mm。
    zone = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0.6 0.6) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC")))'
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") '
            '(connect_pads (clearance 0.05)) '
            '(polygon (pts (xy 0 0) (xy 1.2 0) '
            '(xy 1.2 1.2) (xy 0 1.2)))))')
    findings = check(head + zone)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    for who in ("GND", "VCC"):
        cls = (f'(net_class "C" "" (clearance 0.2) '
               f'(add_net "{who}")) ')
        findings = check(head + cls + zone)
        assert [(f.kind, f.level) for f in findings] == [
            ("FOREIGN_NET_SHORT", "HARD")], (who, findings)
        detail = findings[0].detail
        assert abs(detail["pour_clearance"]
                   - 0.2 * 39.37007874015748) < 1e-6
        assert abs(detail["netclass_clearance"]
                   - 0.2 * 39.37007874015748) < 1e-6
        assert abs(detail["connect_pads_clearance"]
                   - 0.05 * 39.37007874015748) < 1e-6
    # netclass 0.08mm 占优于 connect 但余量达
    # 标：仍 WARN，要求按 netclass 披露。
    cls = ('(net_class "C" "" (clearance 0.08) '
           '(add_net "GND")) ')
    findings = check(head + cls + zone)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    assert abs(findings[0].detail["pour_clearance"]
               - 0.08 * 39.37007874015748) < 1e-6
    # 无 connect 声明：netclass 0.5mm 大于余量
    # 15.7mil 恢复 HARD；无 netclass 维持 WARN。
    zone2 = zone.replace(
        "(connect_pads (clearance 0.05)) ", "").replace(
            "(at 0.6 0.6)", "(at 0.9 0.9)").replace(
                "(xy 1.2 0) (xy 1.2 1.2) (xy 0 1.2)",
                "(xy 1.8 0) (xy 1.8 1.8) (xy 0 1.8)")
    findings = check(head + zone2)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    cls = ('(net_class "C" "" (clearance 0.5) '
           '(add_net "GND")) ')
    findings = check(head + cls + zone2)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert "connect_pads_clearance" not in \
        findings[0].detail
    # LINE 内落 POUR：connect 小间隙不降级口径
    # 不变，netclass 大间隙余量不足恢复 HARD。
    line = ('(segment (start 0.55 0.6) (end 0.65 0.6) '
            '(width 0.02) (layer "F.Cu") (net 2))'
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") '
            '(connect_pads (clearance 0.05)) '
            '(polygon (pts (xy 0 0) (xy 1.2 0) '
            '(xy 1.2 1.2) (xy 0 1.2)))))')
    findings = check(head + line)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    cls = ('(net_class "C" "" (clearance 1.0) '
           '(add_net "GND")) ')
    findings = check(head + cls + line)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings


    # UJ 交叉残留：clearance 两关系并存计数口
    # 径——netclass 与 connect 声明值不同是两
    # 关系取大生效，不计 zone_rule_conflict，
    # 冲突披露只在 finding detail 两声明值。
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(
        head + '(net_class "C" "" (clearance 0.2) '
        '(add_net "GND")) ' + zone)
    handle.close()
    board = kicad.parse_kicad_pcb(handle.name)
    assert "zone_rule_conflict_count" not in \
        kicad.summarize_board(board)


def test_ul_netclass_pad_clearance_combination():
    # Round UL：KiCad netclass clearance 与 pad
    # clearance 组合冲突披露复核。真洞：POUR 内
    # 异网焊盘余量重判不看 pad 级 clearance 与
    # diff_pair_gap——pad 声明 0.5mm、余量
    # 15.7mil 实测 WARN 假绿（无 connect/
    # netclass 时整段不入）。现要求取 connect/
    # 全局假设与 netclass、pad、diff_pair_gap
    # 之大，声明逐项 detail 披露；间距对两声明
    # 并存同披露。UK 交叉残留：netclass 占优无
    # connect 时 detail 披露全局假设值；测试临
    # 时文件登记清理。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')
    mil = 39.37007874015748

    def write(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        return handle.name

    def check(text):
        return kicad.check_kicad_pcb(write(text))

    # 余量 0.4mm=15.7mil，pad 声明 0.5mm。
    zone = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0.9 0.9) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC") '
            '(clearance 0.5)))'
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") '
            '(polygon (pts (xy 0 0) (xy 1.8 0) '
            '(xy 1.8 1.8) (xy 0 1.8)))))')
    findings = check(head + zone)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    detail = findings[0].detail
    assert abs(detail["pad_clearance"] - 0.5 * mil) < 1e-6
    assert abs(detail["global_pour_clearance"] - 6.0) < 1e-6
    assert abs(detail["pour_clearance"] - 0.5 * mil) < 1e-6
    # pad 与 netclass/connect 并存：取大恢复
    # HARD，声明逐项披露。
    cls = ('(net_class "C" "" (clearance 0.2) '
           '(add_net "GND")) ')
    findings = check(head + cls + zone)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    detail = findings[0].detail
    assert abs(detail["netclass_clearance"]
               - 0.2 * mil) < 1e-6
    assert abs(detail["pad_clearance"] - 0.5 * mil) < 1e-6
    findings = check(head + zone.replace(
        "(polygon", "(connect_pads (clearance 0.05)) "
        "(polygon"))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    detail = findings[0].detail
    assert abs(detail["connect_pads_clearance"]
               - 0.05 * mil) < 1e-6
    assert "global_pour_clearance" not in detail
    # pad 小声明余量达标维持 WARN；netclass 占
    # 优无 connect 披露全局假设（UK 残留）。
    findings = check(head + zone.replace(
        "(clearance 0.5)", "(clearance 0.05)"))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    plain = zone.replace(" (clearance 0.5)", "")
    cls = ('(net_class "C" "" (clearance 0.5) '
           '(add_net "GND")) ')
    findings = check(head + cls + plain)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    detail = findings[0].detail
    assert abs(detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    assert abs(detail["global_pour_clearance"] - 6.0) < 1e-6
    assert "connect_pads_clearance" not in detail
    # diff_pair_gap 同入余量要求：差分对焊盘落
    # 对方 zone 外框，gap 0.5mm 余量不足 HARD。
    dpzone = zone.replace(
        '(net 2 "VCC") (clearance 0.5)',
        '(net 3 "USB_P")').replace(
            '(net 1) (net_name "GND")',
            '(net 4) (net_name "USB_N")')
    dp = ('(net_class "DP" "" (clearance 0.1) '
          '(diff_pair_gap 0.5) (add_net "USB_P") '
          '(add_net "USB_N")) ')
    findings = check(head + dp + dpzone)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert abs(findings[0].detail["diff_pair_gap"]
               - 0.5 * mil) < 1e-6
    # 间距对 pad+netclass 并存：阈值取大，两声
    # 明逐项披露（占优方互换同理）。
    pads = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(clearance 0.3)) '
            '(pad "2" smd rect (at 1.25 0) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC"))))')
    for cls_mm, want in ((0.2, 0.3), (0.4, 0.4)):
        cls = (f'(net_class "C" "" (clearance {cls_mm}) '
               '(add_net "GND")) ')
        findings = check(head + cls + pads)
        assert [(f.kind, f.level) for f in findings] == [
            ("SPACING_VIOLATION", "HARD")], findings
        detail = findings[0].detail
        assert abs(detail["threshold"] - want * mil) < 1e-6
        assert abs(detail["netclass_clearance"]
                   - cls_mm * mil) < 1e-6
        assert abs(detail["pad_clearance"]
                   - 0.3 * mil) < 1e-6
    # 临时文件登记清理（UK 交叉残留；UN 改单
    # 文件断言，哨兵登记文件不受影响）。
    path = write(head + ")")
    sentinel = write(head + ")")
    assert path in _TEMP_PATHS
    _cleanup_temp_file(path)
    assert not os.path.exists(path)
    assert os.path.exists(sentinel)
    _cleanup_temp_file(sentinel)


def test_um_zone_priority_clearance_combination_arbitration():
    # Round UM：KiCad zone priority WARN 降级与
    # pad/netclass clearance 组合仲裁复核。真
    # 洞：声明（netclass/pad/diff）在场时
    # SHORT message 被间距文案覆写——priority
    # WARN 与 pad-pad SHORT 皆报「间距 0.000
    # 小于阈值」，裁决/接触语义全丢；priority
    # 降级 detail 无声明值，fill 须维持的间隙
    # 无从归因。现 SHORT 保留原 message、
    # SPACING 按对阈值重写并明示 priority 裁
    # 决，降级项逐项披露 netclass/diff 声明；
    # level 仲裁口径不变（priority 不同降
    # WARN、低 FILL 对高外框 HARD）。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    mil = 39.37007874015748

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        findings = kicad.check_kicad_pcb(handle.name)
        # 单文件清理（Round UO，UN 交叉残留）。
        _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return findings

    def zone(net, name, pri, x0, x1, filled=False):
        text = (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) '
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')
        if filled:
            text += (f' (filled_polygon (layer "F.Cu") '
                     f'(pts (xy {x0} 0) (xy {x1} 0) '
                     f'(xy {x1} 10) (xy {x0} 10)))')
        return text + ')'

    cls = ('(net_class "C" "" (clearance 0.5) '
           '(add_net "GND") (add_net "VCC")) ')
    # 重叠 priority 降级 + netclass：WARN 不
    # 变，message 明示裁决，detail 披露声明。
    findings = check(
        cls + zone(1, "GND", 1, 0, 10)
        + zone(2, "VCC", 2, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    assert "fill 按优先级裁决" in findings[0].message
    assert "异网间距" not in findings[0].message
    detail = findings[0].detail
    assert detail["tag"] == "zone-priority-resolved"
    assert abs(detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    assert detail["threshold"] == 6.0
    # 相离 0.2mm priority 降级 + netclass：
    # SPACING WARN，message 对阈值 + 裁决明示。
    findings = check(
        cls + zone(1, "GND", 1, 0, 10)
        + zone(2, "VCC", 2, 10.2, 20) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "WARN")], findings
    assert "fill 按优先级裁决" in findings[0].message
    assert abs(findings[0].detail["threshold"]
               - 0.5 * mil) < 1e-6
    assert abs(findings[0].detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    # 低 FILL 对高外框相离：HARD 不变，message
    # 不带裁决文案。
    findings = check(
        cls + zone(1, "GND", 1, 0, 10, filled=True)
        + zone(2, "VCC", 2, 10.2, 20) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    assert "优先级裁决" not in findings[0].message
    # pad-pad SHORT + netclass/pad clearance：
    # message 保留接触语义，不再覆写间距文案。
    pads = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 2 2) '
            '(layers "F.Cu") (net 1 "GND") '
            '(clearance 0.5)) '
            '(pad "2" smd rect (at 1 0) (size 2 2) '
            '(layers "F.Cu") (net 2 "VCC"))))')
    for prefix in (cls, ""):
        findings = check(prefix + pads)
        assert [(f.kind, f.level) for f in findings] == [
            ("FOREIGN_NET_SHORT", "HARD")], findings
        assert "接触/重叠" in findings[0].message
        assert "异网间距" not in findings[0].message
    # UL 交叉残留：占优标签相等口径——pad 与
    # netclass 同为 0.5mm 标签归 pad，connect
    # 与 netclass 同值标签归 connect，detail
    # 两声明逐项披露。
    zone = ('(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0.9 0.9) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC") '
            '(clearance 0.5)))'
            '(zone (net 1) (net_name "GND") '
            '(layer "F.Cu") {extra}'
            '(polygon (pts (xy 0 0) (xy 1.8 0) '
            '(xy 1.8 1.8) (xy 0 1.8)))))')
    findings = check(cls + zone.format(extra=""))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert "pad clearance 间隙" in findings[0].message
    assert abs(findings[0].detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    assert abs(findings[0].detail["pad_clearance"]
               - 0.5 * mil) < 1e-6
    plain = zone.replace(" (clearance 0.5)", "")
    findings = check(cls + plain.format(
        extra="(connect_pads (clearance 0.5)) "))
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert "connect_pads 间隙" in findings[0].message
    assert abs(findings[0].detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    assert abs(findings[0].detail[
        "connect_pads_clearance"] - 0.5 * mil) < 1e-6
    # UL 交叉残留：临时文件登记改局部——全局
    # tempfile 未被 monkeypatch，本模块辅助登记
    # 且清理删除。
    assert tempfile.NamedTemporaryFile is not \
        _tracked_named_temporary_file
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.close()
    sentinel = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    sentinel.close()
    assert handle.name in _TEMP_PATHS
    _cleanup_temp_file(handle.name)
    assert not os.path.exists(handle.name)
    assert os.path.exists(sentinel.name)
    _cleanup_temp_file(sentinel.name)


def test_un_zone_priority_connect_thermal_combination_arbitration():
    # Round UN：KiCad zone priority 降级与
    # connect_pads/thermal 声明组合仲裁复核。
    # 真洞：UM 裁决文案与声明披露只在
    # netclass/pad/diff 在场分支内——只有
    # connect/thermal 声明（或无声明）时
    # priority SPACING message 无裁决文案、
    # detail 无声明值。现独立 pass 补文案后缀
    # 与两 zone 声明逐侧披露，level/threshold
    # 不变（connect/thermal 不管 zone-zone 间
    # 距）；connect 余量重判不覆写 priority
    # 裁决 tag/level。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    mil = 39.37007874015748

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        findings = kicad.check_kicad_pcb(handle.name)
        # 单文件清理（Round UO，UN 交叉残留）。
        _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return findings

    def zone(net, name, pri, x0, x1, extra=""):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) {extra}'
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    decl = ('(connect_pads (clearance 0.5)) '
            '(fill yes (thermal_gap 0.5) '
            '(thermal_bridge_width 0.3)) '
            '(min_thickness 0.25) ')
    # 相离 0.1mm priority 降级 + connect/thermal
    # （无 netclass）：WARN、裁决文案、逐侧披露。
    findings = check(
        zone(1, "GND", 1, 0, 10, decl)
        + zone(2, "VCC", 2, 10.1, 20,
               "(connect_pads (clearance 0.2)) ") + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "WARN")], findings
    assert "fill 按优先级裁决" in findings[0].message
    detail = findings[0].detail
    assert detail["tag"] == "zone-priority-resolved"
    assert detail["threshold"] == 6.0
    assert abs(detail["connect_pads_clearance_a"]
               - 0.5 * mil) < 1e-6
    assert abs(detail["connect_pads_clearance_b"]
               - 0.2 * mil) < 1e-6
    assert abs(detail["thermal_gap_a"] - 0.5 * mil) < 1e-6
    assert detail["thermal_bridge_width_mm_a"] == 0.3
    assert "thermal_gap_b" not in detail
    # 无声明 priority SPACING 同补裁决文案，
    # 不虚构声明键。
    findings = check(
        zone(1, "GND", 1, 0, 10)
        + zone(2, "VCC", 2, 10.1, 20) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "WARN")], findings
    assert "fill 按优先级裁决" in findings[0].message
    assert not any(
        key.startswith("connect_pads_clearance_")
        for key in findings[0].detail)
    # 重叠 priority SHORT + 两侧 connect：裁决
    # tag/level 不被 connect 余量重判覆写，逐侧
    # 披露，message 不重复后缀。
    findings = check(
        zone(1, "GND", 1, 0, 10,
             "(connect_pads (clearance 0.5)) ")
        + zone(2, "VCC", 2, 5, 15,
               "(connect_pads (clearance 0.2)) ") + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    assert findings[0].detail["tag"] == \
        "zone-priority-resolved"
    assert findings[0].message.count(
        "fill 按优先级裁决") == 1
    assert abs(findings[0].detail[
        "connect_pads_clearance_b"] - 0.2 * mil) < 1e-6
    # netclass 在场时文案不重复、netclass 与
    # connect 披露并存。
    cls = ('(net_class "C" "" (clearance 0.5) '
           '(add_net "GND") (add_net "VCC")) ')
    findings = check(
        cls + zone(1, "GND", 1, 0, 10, decl)
        + zone(2, "VCC", 2, 10.1, 20) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "WARN")], findings
    assert findings[0].message.count(
        "fill 按优先级裁决") == 1
    assert abs(findings[0].detail["netclass_clearance"]
               - 0.5 * mil) < 1e-6
    assert abs(findings[0].detail[
        "connect_pads_clearance_a"] - 0.5 * mil) < 1e-6


def test_uo_zone_priority_keepout_fill_combination_arbitration():
    # Round UO：KiCad zone priority 降级与
    # keepout/fill 声明组合仲裁复核。语义探针
    # 全正确 pin：keepout 区不产铜、异网 POUR
    # 落入 copperpour 限制区 HARD（priority
    # 不同不裁决 keepout）；fill no 不产铜无
    # finding、残留 filled 计 stale；filled 高
    # 优先级对低外框 WARN、低 filled 对高外框
    # HARD、双 filled HARD。真洞在披露：
    # priority detail 漏 min_thickness 声明，
    # KEEPOUT detail 无两区 priority/fill
    # 声明，HARD 易误读为裁决漏判。现逐项
    # 披露，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        board = kicad.parse_kicad_pcb(handle.name)
        # 单文件清理（Round UO，UN 交叉残留）：
        # 解析后只删本文件并摘登记，不等 atexit
        # 全量清理、不影响其它用例登记文件。
        _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def zone(net, name, pri, x0, x1, extra=""):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) {extra}'
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    keep = ('(keepout (tracks not_allowed) '
            '(copperpour not_allowed)) ')
    filled = ('(filled_polygon (layer "F.Cu") '
              '(pts (xy 0 0) (xy 10 0) (xy 10 10) '
              '(xy 0 10))) ')
    # priority 不同 + keepout：HARD 不降级，
    # detail 披露两 priority 与 keepout fill
    # 声明，文案明示不裁决。
    findings, _board = check(
        zone(1, "GND", 1, 0, 10,
             "(min_thickness 0.25) ")
        + zone(2, "VCC", 2, 5, 15, keep) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("KEEPOUT_VIOLATION", "HARD")], findings
    detail = findings[0].detail
    assert detail["zone_priority_a"] == 1
    assert detail["keepout_zone_priority"] == 2
    assert detail["keepout_zone_fill"] is True
    assert "不裁决 keepout" in findings[0].message
    # fill no 不产铜；残留 filled 计 stale。
    findings, _board = check(
        zone(1, "GND", 1, 0, 10)
        + zone(2, "VCC", 2, 5, 15, "(fill no) ") + ")")
    assert findings == [], findings
    findings, board = check(
        zone(1, "GND", 1, 0, 10)
        + zone(2, "VCC", 2, 5, 15,
               "(fill no) " + filled) + ")")
    assert findings == [], findings
    assert kicad.summarize_board(board)[
        "stale_zone_fill_count"] == 1
    # filled 方向仲裁与双 filled 口径不变。
    findings, _board = check(
        zone(1, "GND", 2, 0, 10, filled)
        + zone(2, "VCC", 1, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    findings, _board = check(
        zone(1, "GND", 1, 0, 10, filled)
        + zone(2, "VCC", 2, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # priority 降级 detail 补 min_thickness
    # 逐侧披露，未声明侧不虚构键。
    findings, _board = check(
        zone(1, "GND", 1, 0, 10,
             "(min_thickness 0.25) ")
        + zone(2, "VCC", 2, 10.1, 20) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "WARN")], findings
    assert findings[0].detail["min_thickness_mm_a"] == 0.25
    assert "min_thickness_mm_b" not in findings[0].detail


def test_up_zone_priority_hatch_island_combination_arbitration():
    # Round UP：KiCad zone priority 降级与 hatch/
    # island_removal 声明组合仲裁复核。真洞：
    # hatch/island/smoothing 此前只验形态计数、
    # 不入 Zone，priority 降级 detail 披露
    # connect/thermal/min_thickness 却漏 fill 侧
    # 声明，裁决后孤岛去留/轮廓平滑无从归因。
    # 现合法首声明入表逐侧披露，畸形只计数不
    # 入表，未声明侧不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def zone(net, name, pri, x0, x1, extra=""):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) {extra}'
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    fill_a = ('(hatch full 0.5) '
              '(fill yes (island_removal_mode 1) '
              '(island_area_min 2.5) (smoothing fillet) '
              '(radius 0.1)) ')
    fill_b = ('(hatch edge 0.25) '
              '(fill yes (island_removal_mode 2) '
              '(island_area_min 1.5) (smoothing chamfer) '
              '(radius 0.2)) ')
    findings, board = check(
        zone(1, "GND", 1, 0, 10, fill_a)
        + zone(2, "VCC", 2, 5, 15, fill_b) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    assert detail["hatch_style_a"] == "full"
    assert detail["hatch_pitch_mm_a"] == 0.5
    assert detail["island_removal_mode_a"] == 1
    assert detail["island_area_min_mm2_a"] == 2.5
    assert detail["smoothing_a"] == "fillet"
    assert detail["smoothing_radius_mm_a"] == 0.1
    assert detail["hatch_style_b"] == "edge"
    assert detail["hatch_pitch_mm_b"] == 0.25
    assert detail["island_removal_mode_b"] == 2
    assert detail["island_area_min_mm2_b"] == 1.5
    assert detail["smoothing_b"] == "chamfer"
    assert detail["smoothing_radius_mm_b"] == 0.2
    assert board.zones[0].island_removal_mode == 1
    # 未声明侧不虚构键；畸形声明只计数不入表。
    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(hatch bogus -1) '
             '(fill yes (island_removal_mode 9) '
             '(smoothing bogus)) ')
        + zone(2, "VCC", 2, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    for key in ("hatch_style_a", "hatch_pitch_mm_a",
                "island_removal_mode_a", "smoothing_a",
                "hatch_style_b", "island_removal_mode_b"):
        assert key not in detail, key
    summary = kicad.summarize_board(board)
    assert summary["zone_unknown_hatch_count"] == 2
    assert summary["zone_unknown_fill_count"] == 2


def test_uq_zone_priority_filled_thickness_attr_combination_arbitration():
    # Round UQ：KiCad zone priority 降级与
    # filled_areas_thickness/attr 声明组合仲裁
    # 复核。真洞在披露：两声明此前只验形态计
    # 数、不入 Zone，priority 降级 detail 漏
    # 披露，裁决后填充厚度/泪滴适用对象无从
    # 归因。现合法首声明入表逐侧披露，畸形只
    # 计数不入表，未声明侧不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def zone(net, name, pri, x0, x1, extra=""):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) {extra}'
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(filled_areas_thickness yes) '
             '(attr (teardrop (type pth))) ')
        + zone(2, "VCC", 2, 5, 15,
               '(filled_areas_thickness no) '
               '(attr (teardrop (type via))) ')
        + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    assert detail["filled_areas_thickness_a"] is True
    assert detail["teardrop_type_a"] == "pth"
    assert detail["filled_areas_thickness_b"] is False
    assert detail["teardrop_type_b"] == "via"
    assert board.zones[0].filled_areas_thickness is True
    assert board.zones[1].teardrop_type == "via"
    # 首声明胜：重复合法声明不覆盖首值（重复
    # 本身计数口径不变）。
    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(filled_areas_thickness yes) '
             '(filled_areas_thickness no) '
             '(attr (teardrop (type pth))) '
             '(attr (teardrop (type via))) ')
        + zone(2, "VCC", 2, 5, 15) + ")")
    detail = findings[0].detail
    assert detail["filled_areas_thickness_a"] is True
    assert detail["teardrop_type_a"] == "pth"
    assert "filled_areas_thickness_b" not in detail
    assert "teardrop_type_b" not in detail
    # 畸形声明只计数不入表、未声明侧不虚构键。
    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(filled_areas_thickness bogus) '
             '(attr (teardrop (type bogus))) ')
        + zone(2, "VCC", 2, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    for key in ("filled_areas_thickness_a",
                "teardrop_type_a",
                "filled_areas_thickness_b",
                "teardrop_type_b"):
        assert key not in detail, key
    assert board.zones[0].filled_areas_thickness is None
    assert board.zones[0].teardrop_type is None
    summary = kicad.summarize_board(board)
    assert summary["zone_unknown_attr_count"] == 2
    # UP 交叉残留部分畸形组合：hatch 任一字段
    # 畸形/多余项整声明不入表（计数逐项不变），
    # 无 pitch 合法整声明照常入表；radius 仅
    # smoothing 合法非 none 时披露，none/未声
    # 明/畸形 smoothing 时不入表。
    for extra, style, pitch, smooth, radius in (
            ('(hatch full -1) ', None, None, None, None),
            ('(hatch bogus 0.5) ', None, None, None, None),
            ('(hatch full 0.5 extra) ',
             None, None, None, None),
            ('(hatch full) ', "full", None, None, None),
            ('(hatch full 0.5) ',
             "full", 0.5, None, None),
            ('(fill yes (smoothing none) (radius 0.1)) ',
             None, None, "none", None),
            ('(fill yes (radius 0.1)) ',
             None, None, None, None),
            ('(fill yes (smoothing bogus) (radius 0.1)) ',
             None, None, None, None),
            ('(fill yes (smoothing fillet) (radius 0.1)) ',
             None, None, "fillet", 0.1),
            ('(fill yes (smoothing chamfer) (radius -1)) ',
             None, None, "chamfer", None)):
        findings, board = check(
            zone(1, "GND", 1, 0, 10, extra)
            + zone(2, "VCC", 2, 5, 15) + ")")
        zone0 = board.zones[0]
        assert zone0.hatch_style == style, extra
        assert zone0.hatch_pitch_mm == pitch, extra
        assert zone0.smoothing == smooth, extra
        assert zone0.smoothing_radius_mm == radius, extra
        detail = findings[0].detail
        assert ("hatch_style_a" in detail) == (
            style is not None), extra
        assert ("hatch_pitch_mm_a" in detail) == (
            pitch is not None), extra
        assert ("smoothing_radius_mm_a" in detail) == (
            radius is not None), extra

def test_ur_zone_priority_name_locked_meta_combination_arbitration():
    # Round UR：KiCad zone priority 降级与
    # name/locked/meta 声明组合仲裁复核。真洞
    # 在披露：name/locked/uuid 此前只验形态计
    # 数、不入 Zone，priority 降级 detail 漏
    # 披露，裁决对象标识/锁定状态/追踪键无从
    # 归因。现合法首声明入表逐侧披露，畸形只
    # 计数不入表，未声明侧不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def zone(net, name, pri, x0, x1, extra=""):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {pri}) {extra}'
                f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(name "GND pour") (locked yes) '
             '(uuid "abc-123") ')
        + zone(2, "VCC", 2, 5, 15,
               '(name "VCC pour") (locked no) '
               '(uuid "def-456") ')
        + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    assert detail["zone_name_a"] == "GND pour"
    assert detail["zone_locked_a"] is True
    assert detail["zone_uuid_a"] == "abc-123"
    assert detail["zone_name_b"] == "VCC pour"
    assert detail["zone_locked_b"] is False
    assert detail["zone_uuid_b"] == "def-456"
    assert board.zones[0].name == "GND pour"
    assert board.zones[1].locked is False
    # 裸 (locked) 为 True；首声明胜，重复合法
    # 声明不覆盖首值。
    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(name "first") (name "second") '
             '(locked) (locked no) '
             '(uuid "first-id") (uuid "second-id") ')
        + zone(2, "VCC", 2, 5, 15) + ")")
    detail = findings[0].detail
    assert detail["zone_name_a"] == "first"
    assert detail["zone_locked_a"] is True
    assert detail["zone_uuid_a"] == "first-id"
    for key in ("zone_name_b", "zone_locked_b",
                "zone_uuid_b"):
        assert key not in detail, key
    # 畸形首声明只计数不入表、后续重复不补位，
    # 未声明侧不虚构键，判定不变。
    findings, board = check(
        zone(1, "GND", 1, 0, 10,
             '(name) (name "late") '
             '(locked bogus) (locked yes) '
             '(uuid "") (uuid "late-id") ')
        + zone(2, "VCC", 2, 5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    for key in ("zone_name_a", "zone_locked_a",
                "zone_uuid_a", "zone_name_b",
                "zone_locked_b", "zone_uuid_b"):
        assert key not in detail, key
    assert board.zones[0].name is None
    assert board.zones[0].locked is None
    assert board.zones[0].uuid is None
    summary = kicad.summarize_board(board)
    # 畸形 3 项 + 重复 3 项，计数口径不变。
    assert summary["zone_unknown_meta_count"] == 6
    # UQ 交叉残留：filled_areas_thickness/
    # teardrop 多余项整声明不入表（与 hatch 同
    # 口径，计数逐项不变）；首声明畸形后续合
    # 法不补位（首胜含畸形口径明示）。
    for extra in (
            '(filled_areas_thickness yes extra) ',
            '(attr (teardrop (type pth) extra)) ',
            '(attr (teardrop (type pth)) extra) ',
            '(attr (teardrop (type pth extra))) ',
            '(filled_areas_thickness bogus) '
            '(filled_areas_thickness yes) ',
            '(attr (teardrop (type bogus))) '
            '(attr (teardrop (type pth))) '):
        findings, board = check(
            zone(1, "GND", 1, 0, 10, extra)
            + zone(2, "VCC", 2, 5, 15) + ")")
        assert board.zones[0].filled_areas_thickness \
            is None, extra
        assert board.zones[0].teardrop_type is None, \
            extra
        detail = findings[0].detail
        assert "filled_areas_thickness_a" not in detail
        assert "teardrop_type_a" not in detail
        summary = kicad.summarize_board(board)
        assert summary["zone_unknown_attr_count"] >= 1


def test_us_zone_priority_net_layer_combination_arbitration():
    # Round US：KiCad zone priority 降级与
    # net/net_name/layer 声明组合仲裁复核。真洞在
    # 披露：priority detail 此前只有元素级
    # net_a/layer_a（单层 id），zone 声明的多层/
    # 通配层集与 net 编号无从归因。现逐侧披露
    # zone_net/zone_net_number/zone_layers，判定
    # 不变；net_name 与编号冲突时编号胜、冲突计数。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    # 多层 zone：声明层集逐侧披露，元素层仍单层。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") '
        '(layers "F.Cu" "B.Cu") (priority 1) ' + poly(0, 10)
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 2) ' + poly(5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    assert detail["zone_net_a"] == "GND"
    assert detail["zone_net_number_a"] == 1
    assert detail["zone_layers_a"] == ["F.Cu", "B.Cu"]
    assert detail["zone_net_b"] == "VCC"
    assert detail["zone_net_number_b"] == 2
    assert detail["zone_layers_b"] == ["F.Cu"]
    # 通配层集原样披露，不展开成元素层。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") (layers "*.Cu") '
        '(priority 1) ' + poly(0, 10)
        + '(zone (net 2) (net_name "VCC") (layer "B.Cu") '
        '(priority 2) ' + poly(5, 15) + ")")
    detail = findings[0].detail
    assert detail["zone_layers_a"] == ["*.Cu"]
    assert detail["zone_layers_b"] == ["B.Cu"]
    # net_name 与编号冲突：编号胜（GND），冲突计数，
    # 披露以生效 net 为准，判定不变。
    findings, board = check(
        '(zone (net 1) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) ' + poly(0, 10)
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 2) ' + poly(5, 15) + ")")
    assert board.zone_unknown_net_layer_count == 1
    assert findings[0].detail["zone_net_a"] == "GND"
    assert findings[0].level == "WARN"
    # 空 name 合法空值入表披露 ""、不计畸形，后续
    # 重复仍计重复且不补位；空 uuid 计畸形不入表
    # （Round UT，US 交叉残留）。
    findings, board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 1) (name "") (name "late") '
        '(uuid "") ' + poly(0, 10)
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 2) ' + poly(5, 15) + ")")
    assert board.zones[0].name == ""
    assert board.zones[0].uuid is None
    assert board.zone_unknown_meta_count == 2
    assert findings[0].detail["zone_name_a"] == ""
    assert "zone_uuid_a" not in findings[0].detail


def test_ut_zone_priority_outline_filled_layer_arbitration():
    # Round UT：KiCad zone priority 降级与 outline/
    # filled 层声明组合仲裁。US 披露声明层集，但
    # filled 实际落层与 outline 在场性无从归因——
    # filled 层与声明不一致（改层未重填）时裁决
    # 对象是陈旧铜还是意图外框不可见。现逐侧披露
    # zone_filled_layers/zone_outline_present，
    # 无 filled 不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    def filled(layer, x0, x1):
        return (f'(filled_polygon (layer "{layer}") '
                f'(pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    # 一侧 filled 落 B.Cu 与声明 F.Cu 不一致：披露
    # filled 层集与 outline 在场，另一侧纯 outline
    # 无 filled 键。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) ' + poly(0, 10)[:-1]
        + filled("B.Cu", 0, 10) + ')'
        + '(zone (net 2) (net_name "VCC") (layer "B.Cu") '
        '(priority 1) ' + poly(5, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    detail = findings[0].detail
    assert detail["zone_layers_a"] == ["F.Cu"]
    assert detail["zone_filled_layers_a"] == ["B.Cu"]
    assert detail["zone_outline_present_a"] is True
    assert detail["zone_layers_b"] == ["B.Cu"]
    assert "zone_filled_layers_b" not in detail
    assert detail["zone_outline_present_b"] is True
    # filled 同层重复条目：层集声明序去重披露；
    # 另一侧纯 outline 无 filled 键（双 FILL 无
    # POUR 不降级，TY 口径不变）。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) ' + poly(0, 10)[:-1]
        + filled("F.Cu", 0, 10) + filled("F.Cu", 0, 5) + ')'
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) ' + poly(5, 15) + ")")
    assert findings[0].level == "WARN"
    detail = findings[0].detail
    assert detail["zone_filled_layers_a"] == ["F.Cu"]
    assert "zone_filled_layers_b" not in detail


def test_uu_zone_priority_stale_area_arbitration():
    # Round UU：KiCad zone priority 降级与 filled
    # 陈旧层/面积不一致组合仲裁。板级 stale/area
    # 计数此前无从归因到裁决对象：filled 落声明
    # 外层、点落外框外、面积比异常时 WARN 对象是
    # 陈旧铜还是意图不可见。现逐 zone 标记、detail
    # 逐侧披露真值，未标记不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10))))')

    def filled(layer, x0, x1):
        return (f'(filled_polygon (layer "{layer}") '
                f'(pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    # 陈旧层 + 面积不一致同区：声明 F.Cu、filled
    # 只落 B.Cu 且仅 2/10 宽，detail 双标记在场，
    # 另一侧纯 outline 无标记键；计数各一不变。
    findings, board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) ' + poly(0, 10)[:-1]
        + filled("B.Cu", 0, 2) + ')'
        + '(zone (net 2) (net_name "VCC") (layer "B.Cu") '
        '(priority 1) ' + poly(1, 15) + ")")
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    assert board.stale_zone_fill_count == 1
    assert board.zone_fill_area_mismatch_count == 1
    assert board.zone_stale_fill_flags == (True, False)
    assert board.zone_fill_area_mismatch_flags == (True, False)
    detail = findings[0].detail
    assert detail["zone_stale_fill_a"] is True
    assert detail["zone_fill_area_mismatch_a"] is True
    assert "zone_stale_fill_b" not in detail
    assert "zone_fill_area_mismatch_b" not in detail
    # filled 点落外框外（层一致亦陈旧）：stale 标
    # 记在场；面积比 filled/outline=1 不误标。
    findings, board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) ' + poly(0, 10)[:-1]
        + filled("F.Cu", 5, 15) + ')'
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) ' + poly(6, 16) + ")")
    assert findings[0].level == "WARN"
    assert board.zone_stale_fill_flags == (True, False)
    assert board.zone_fill_area_mismatch_flags == (False, False)
    detail = findings[0].detail
    assert detail["zone_stale_fill_a"] is True
    assert "zone_fill_area_mismatch_a" not in detail
    # filled 与声明一致且面积比正常：双标记皆无，
    # detail 不虚构键（UT 形态回归）。
    findings, board = check(
        '(zone (net 1) (net_name "GND") (layer "F.Cu") '
        '(priority 2) ' + poly(0, 10)[:-1]
        + filled("F.Cu", 0, 10) + ')'
        + '(zone (net 2) (net_name "VCC") (layer "F.Cu") '
        '(priority 1) ' + poly(5, 15) + ")")
    assert findings[0].level == "WARN"
    assert board.zone_stale_fill_flags == (False, False)
    assert board.zone_fill_area_mismatch_flags == (False, False)
    detail = findings[0].detail
    assert "zone_stale_fill_a" not in detail
    assert "zone_fill_area_mismatch_a" not in detail
    # UT 交叉残留：*.Cu zone 无 filled 展开全部
    # 铜层建 POUR（探针证实既有口径，pin 锁定，
    # 不计数不丢层）。
    findings, board = check(
        '(zone (net 1) (net_name "GND") (layers "*.Cu") '
        + poly(0, 10) + ")")
    els = board.to_check3_elements()
    assert [(e.kind, e.layer) for e in els] == [
        ("POUR", 0), ("POUR", 31)], els
    assert board.zone_unknown_layer_count == 0
    # UT 交叉残留：位号双形态冲突计数披露，首
    # 声明胜、同值重复不计，summary 动态键在场。
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(
        head + '(footprint "PKG" (layer "F.Cu") (at 0 0) '
        '(fp_text reference "U1" (at 0 -2)) '
        '(property "Reference" "U2") '
        '(property "Reference" "U1") '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(net 1 "GND") (layers "F.Cu"))))')
    handle.close()
    try:
        board = kicad.parse_kicad_pcb(handle.name)
    finally:
        _cleanup_temp_file(handle.name)
    assert board.footprints[0].reference == "U1"
    assert board.footprint_reference_conflict_count == 1
    assert kicad.summarize_board(board)[
        "footprint_reference_conflict_count"] == 1
    # UT 交叉残留：via drill=0 与缺失区分，显式
    # 0 入账 0.0、缺失 None；netclass via_drill
    # 规则下 0 判违规、缺失不猜不判。
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(
        head + '(net_class "Default" "" (via_drill 0.3) '
        '(add_net "GND")) '
        '(via (at 0 0) (size 0.8) (drill 0) '
        '(layers "F.Cu" "B.Cu") (net 1)) '
        '(via (at 5 0) (size 0.8) '
        '(layers "F.Cu" "B.Cu") (net 1)))')
    handle.close()
    try:
        board = kicad.parse_kicad_pcb(handle.name)
    finally:
        _cleanup_temp_file(handle.name)
    assert [v.drill_mm for v in board.vias] == [0.0, None]
    findings = kicad.check_board(board)
    assert [f.kind for f in findings] == [
        "VIA_DRILL_VIOLATION"], findings

def test_uv_zone_priority_island_overlap_selfx_arbitration():
    # Round UV：KiCad zone priority 降级与 filled
    # 岛重叠/自交组合仲裁。板级 overlap/selfx
    # 计数此前无从归因到裁决对象：重叠岛/自交
    # 环 filled 铜形本身不可靠时降级 WARN 对象
    # 不可见。现逐 zone 标记、detail 逐侧披露
    # 真值，未标记不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    def filled(x0, x1):
        return (f'(filled_polygon (layer "F.Cu") '
                f'(pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    def zone(net, name, prio, inner):
        return (f'(zone (net {net}) (net_name "{name}") '
                f'(layer "F.Cu") (priority {prio}) {inner})')

    # 重叠双岛：overlap 标记在场、自交无键，
    # 另一侧双无键；计数一不变。
    findings, board = check(
        zone(1, "GND", 2,
             poly(0, 10) + filled(0, 6) + filled(4, 10))
        + zone(2, "VCC", 1, poly(5, 15)) + ")")
    assert findings and all(
        f.level == "WARN" for f in findings), findings
    assert board.zone_fill_island_overlap_count == 1
    assert board.zone_fill_island_overlap_flags == (True, False)
    assert board.zone_fill_self_intersecting_flags == (
        False, False)
    detail = findings[0].detail
    assert detail["zone_fill_island_overlap_a"] is True
    assert "zone_fill_self_intersecting_a" not in detail
    assert "zone_fill_island_overlap_b" not in detail
    # 自交 bowtie filled：selfx 标记在场、重叠无键。
    bow = ('(filled_polygon (layer "F.Cu") (pts (xy 0 0) '
           '(xy 10 10) (xy 10 0) (xy 0 10)))')
    findings, board = check(
        zone(1, "GND", 2, poly(0, 10) + bow)
        + zone(2, "VCC", 1, poly(5, 15)) + ")")
    assert findings[0].level == "WARN"
    assert board.zone_fill_self_intersecting_count == 1
    assert board.zone_fill_self_intersecting_flags == (
        True, False)
    assert board.zone_fill_island_overlap_flags == (
        False, False)
    detail = findings[0].detail
    assert detail["zone_fill_self_intersecting_a"] is True
    assert "zone_fill_island_overlap_a" not in detail
    # 干净 filled：双标记皆无，detail 不虚构键。
    findings, board = check(
        zone(1, "GND", 2, poly(0, 10) + filled(0, 10))
        + zone(2, "VCC", 1, poly(5, 15)) + ")")
    assert findings[0].level == "WARN"
    assert board.zone_fill_island_overlap_flags == (
        False, False)
    assert board.zone_fill_self_intersecting_flags == (
        False, False)
    detail = findings[0].detail
    assert "zone_fill_island_overlap_a" not in detail
    assert "zone_fill_self_intersecting_a" not in detail


def test_uw_zone_priority_keepout_unknown_layer_arbitration():
    # Round UW：KiCad zone priority 降级与
    # keepout 限制/zone 未知层组合仲裁。此前
    # 未知层/未知限制只有板级计数，priority
    # 降级与 KEEPOUT detail 无从归因声明层不
    # 存在（该层裁决整段缺席）、限制拼写错误
    # 被丢弃后限制集不完整。现逐区入表、detail
    # 逐侧披露，空集不虚构键，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    # priority 降级侧声明未知层：detail 逐侧
    # 披露，另一侧无键，WARN 不变。
    findings, board = check(
        '(zone (net 1) (net_name "GND") '
        '(layers "F.Cu" "Nope.Cu") (priority 2) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) '
        + poly(5, 15) + '))')
    assert findings[0].level == "WARN"
    assert board.zones[0].unknown_layer_names == ("Nope.Cu",)
    assert board.zone_unknown_layer_count == 1
    detail = findings[0].detail
    assert detail["zone_unknown_layers_a"] == ["Nope.Cu"]
    assert "zone_unknown_layers_b" not in detail
    # keepout 违规：未知限制/未知层入 detail，
    # priority 不同仍 HARD 不裁决。
    findings, board = check(
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) '
        + poly(0, 10) + ') '
        '(zone (net 0) (layers "F.Cu" "Ghost.Cu") '
        '(priority 1) (keepout '
        '(copperpour not_allowed) (bogus not_allowed)) '
        + poly(5, 15) + '))')
    assert [f.kind for f in findings] == ["KEEPOUT_VIOLATION"]
    assert findings[0].level == "HARD"
    assert board.zones[1].keepout_unknown_restrictions == (
        "bogus",)
    assert board.keepout_unknown_restriction_count == 1
    detail = findings[0].detail
    assert detail["keepout_unknown_restrictions"] == ["bogus"]
    assert detail["keepout_unknown_layers"] == ["Ghost.Cu"]
    assert detail["keepout_restrictions"] == ["copperpour"]
    # 干净声明：detail 不虚构未知键。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) '
        + poly(5, 15) + '))')
    detail = findings[0].detail
    assert "zone_unknown_layers_a" not in detail
    assert "zone_keepout_unknown_restrictions_a" not in detail


def test_ux_zone_priority_fill_connect_unknown_arbitration():
    # Round UX：KiCad zone priority 降级与
    # fill/connect_pads 未知形态组合仲裁。
    # 此前未知 fill/connect 形态只有板级计
    # 数、fill yes/no 与 connect 模式不入
    # detail，priority 裁决对象声明畸形（未
    # 知 fill 当 yes、畸形 clearance 回退）
    # 无从归因。现逐区计数入 Zone、detail
    # 逐侧披露，判定不变。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        assert handle.name not in _TEMP_PATHS
        return kicad.check_board(board), board

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) (xy {x1} 0) '
                f'(xy {x1} 10) (xy {x0} 10)))')

    findings, board = check(
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) '
        '(fill bogus (thermal_gap 0.3)) '
        '(connect_pads bogus_mode (clearance xyz)) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        '(connect_pads thru_hole_only '
        '(clearance 0.5)) '
        + poly(5, 15) + '))')
    assert findings[0].level == "WARN"
    assert board.zones[0].unknown_fill_count == 1
    assert board.zones[0].unknown_connect_pads_count == 2
    assert board.zones[0].connect_pads_mode is None
    assert board.zones[1].unknown_fill_count == 0
    assert board.zones[1].unknown_connect_pads_count == 0
    assert board.zones[1].connect_pads_mode == \
        "thru_hole_only"
    # 逐区计数与板级计数同账。
    assert board.zone_unknown_fill_count == 1
    assert board.zone_unknown_connect_pads_count == 2
    detail = findings[0].detail
    assert detail["zone_fill_a"] is True
    assert detail["zone_fill_b"] is True
    assert detail["zone_unknown_fill_count_a"] == 1
    assert detail["zone_unknown_connect_pads_count_a"] == 2
    assert "zone_unknown_fill_count_b" not in detail
    assert "zone_unknown_connect_pads_count_b" not in detail
    assert "zone_connect_pads_mode_a" not in detail
    assert detail["zone_connect_pads_mode_b"] == \
        "thru_hole_only"
    # 干净声明：fill/mode 披露在场，未知键不虚构。
    findings, _board = check(
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) (fill yes) '
        '(connect_pads yes (clearance 0.5)) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        + poly(5, 15) + '))')
    detail = findings[0].detail
    assert detail["zone_connect_pads_mode_a"] == "yes"
    assert "zone_unknown_fill_count_a" not in detail
    assert "zone_unknown_connect_pads_count_a" not in detail
    # UW 交叉残留：keepout 多余项/嵌套/裸标
    # 量形态入逐区披露名（此前只计数），限制
    # 集与板级计数不变。
    _findings, board = check(
        '(zone (net 0) (layer "F.Cu") (keepout '
        '(tracks not_allowed extra) '
        '((vias not_allowed)) bogus_scalar '
        '(pads not_allowed)) '
        + poly(0, 10) + '))')
    assert board.zones[0].keepout == frozenset(
        {"tracks", "pads"})
    assert board.zones[0].keepout_unknown_restrictions == (
        "tracks", "vias", "bogus_scalar")
    assert board.keepout_unknown_restriction_count == 3
    # UW 交叉残留：gr_poly 畸形点逐点计数键
    # + cli 白名单（scan/check3 动态披露），
    # 整图元丢弃口径不变。
    from geotruth import cli
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(
        head
        + '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd custom (at 0 0) '
        '(size 0.254 0.254) (layers "F.Cu") '
        '(net 1 "GND") (options (anchor rect)) '
        '(primitives (gr_poly '
        '(pts (xy 1 0) (xy bogus 0) (xy 2) (xy 0 1)) '
        '(stroke (width 0.254)) (fill solid))))))')
    handle.close()
    try:
        board = kicad.parse_kicad_pcb(handle.name)
        assert board.custom_primitive_malformed_point_count == 2
        assert board.pads[0].custom_primitives == ()
        assert cli.scan(handle.name)[
            "custom_primitive_malformed_point_count"] == 2
        assert cli.check3(handle.name)[
            "custom_primitive_malformed_point_count"] == 2
    finally:
        _cleanup_temp_file(handle.name)


def test_uy_zone_polygon_unknown_and_custom_anchor_unknown():
    # Round UY：zone priority 降级与 polygon/
    # filled_polygon 未知形态逐区披露。此前未
    # 知 polygon 形态只有板级计数，裁决对象
    # 外框/填充环被畸形改写无从归因。现逐区
    # 计数入 Zone、detail 非零逐侧披露，逐区
    # 与板级同账，判定不变。另 custom 未知
    # anchor/图元 kind 此前静默回退/丢弃，现
    # 计 custom_primitive_unknown_count 入
    # cli scan/check3 动态披露。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1, extra=""):
        return (f'(polygon {extra}(pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    findings, board, _scan = check(
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) (fill yes) '
        '(bogus_child 1) '
        + poly(0, 10, "(bogus 1) ")
        + '(filled_polygon (pts (xy 6 0) '
          '(xy 7 0) (xy 7 1)))'
        + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        + poly(5, 15) + '))')
    assert findings[0].level == "WARN"
    # 未知子节点 1 + polygon 多余子节点 1 +
    # filled 缺 layer 1 = 3，逐区与板级同账。
    assert board.zones[0].unknown_polygon_count == 3
    assert board.zones[1].unknown_polygon_count == 0
    assert board.zone_unknown_polygon_count == 3
    detail = findings[0].detail
    assert detail["zone_unknown_polygon_count_a"] == 3
    assert "zone_unknown_polygon_count_b" not in detail
    # custom 未知 anchor/图元：anchor bogus 回
    # 退 rect 计数、未知 gr_future 整图元丢弃
    # 计数，合法 gr_circle fill none 照常入表。
    _findings, board, scan = check(
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd custom (at 0 0) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND") '
        '(options (anchor bogus)) '
        '(primitives '
        '(gr_future (center 0 0) (end 1 0)) '
        '(gr_circle (center 2 0) (end 3 0) '
        '(stroke (width 0.254)) (fill none))'
        '))))')
    assert board.custom_primitive_unknown_count == 2
    assert board.pads[0].custom_anchor == "rect"
    assert [p.kind for p in
            board.pads[0].custom_primitives] == [
                "gr_circle"]
    assert scan["custom_primitive_unknown_count"] == 2
    # UX 交叉残留：未知 fill 值计数、保守实心；
    # gr_line (fill none) 无填充语义描边铜照
    # 常（矩形+两端帽），不计数。
    _findings, board, scan = check(
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd custom (at 0 0) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives '
        '(gr_circle (center 2 0) (end 3 0) '
        '(stroke (width 0.254)) (fill bogus)) '
        '(gr_line (start 0 2) (end 2 2) '
        '(stroke (width 0.254)) (fill none))'
        '))))')
    assert board.custom_primitive_unknown_count == 1
    prims = board.pads[0].custom_primitives
    assert prims[0].fill is True
    assert prims[1].kind == "gr_line"
    # 锚点矩形 + 实心圆 + 线矩形 + 两端帽。
    assert len(board.to_check3_elements()) == 5
    assert scan["custom_primitive_unknown_count"] == 1


def test_uz_zone_priority_netclass_keepout_unknown():
    # Round UZ：zone priority 降级与 netclass/
    # keepout 未知形态逐区披露。合成证明：
    # netclass clearance 首声明畸形阻断后续合
    # 法 0.3、未知子节点/add_net 重复与不在网
    # 表全静默（间隙规则消失假绿）；keepout 重
    # 复/空/同名重复只有板级计数，priority
    # detail 无从归因。现 netclass 未知逐项计
    # 数入白名单、规则首合法胜、逐网归因入
    # detail；keepout 逐区计数入 detail。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    findings, board, scan = check(
        '(net_class "HV" "desc" (clearance bogus) '
        '(clearance 0.3) (bogus_rule 1) '
        '(add_net "GND") (add_net "GND") '
        '(add_net "NOPE") (add_net)) '
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) (fill yes) '
        '(keepout (tracks allowed) '
        '(tracks allowed) (bogus allowed)) '
        '(keepout) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        + poly(5, 15) + '))')
    # 首合法 clearance 生效（0.3mm），未知六项：
    # 畸形值+重复规则+未知子节点+add_net 重复
    # +不在网表+缺名。
    assert abs(board.net_clearances["GND"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 6
    assert board.netclass_unknown_by_net["GND"] == 6
    assert scan["netclass_unknown_count"] == 6
    # keepout 未知四项逐区与板级同账。
    assert board.zones[0].unknown_keepout_count == 4
    assert board.zones[1].unknown_keepout_count == 0
    assert board.keepout_unknown_restriction_count == 4
    assert findings[0].level == "WARN"
    detail = findings[0].detail
    assert detail["zone_unknown_keepout_count_a"] == 4
    assert "zone_unknown_keepout_count_b" not in detail
    assert detail["zone_netclass_unknown_count_a"] == 6
    assert "zone_netclass_unknown_count_b" not in detail
    # 干净 netclass/keepout 不计数、不虚构键。
    findings, board, scan = check(
        '(net_class "HV" "desc" (clearance 0.3) '
        '(add_net "GND")) '
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) (fill yes) '
        '(keepout (tracks allowed)) '
        + poly(0, 10) + ') '
        '(zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        + poly(5, 15) + '))')
    assert board.netclass_unknown_count == 0
    assert "netclass_unknown_count" not in scan
    detail = findings[0].detail
    assert "zone_unknown_keepout_count_a" not in detail
    assert "zone_netclass_unknown_count_a" not in detail
    # UY 交叉残留：重复 options 逐项计数（首
    # options 口径）、anchor 首合法补位、重复
    # fill 逐项计数。此前重复 options 内 anchor
    # 不计数、首 anchor 畸形阻断后续合法、重复
    # fill 静默首胜。
    _findings, board, _scan = check(
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd custom (at 0 0) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND") '
        '(options (anchor bogus) (anchor circle)) '
        '(options (anchor rect) (anchor rect)) '
        '(primitives '
        '(gr_circle (center 2 0) (end 3 0) '
        '(stroke (width 0.254)) (fill none) '
        '(fill solid) (fill solid extra))'
        '))))')
    # anchor: 重复1+畸形1=2，首合法 circle 补位；
    # 重复 options: 1+内 anchor 2=3；fill: 重复
    # 2（多余 token 在重复声明内不另计）。
    assert board.pads[0].custom_anchor == "circle"
    assert board.pads[0].custom_primitives[0].fill \
        is False
    assert board.custom_primitive_unknown_count == 7


def test_va_zone_priority_diff_pair_via_unknown():
    # Round VA：zone priority 降级与 netclass
    # diff_pair 对端缺失/via 规则未知形态逐区
    # 披露。合成证明：diff_pair_gap/width 声明
    # 在场但对端不在同类 add_net 此前静默不绑
    # 定（规则消失零披露）；via_dia 零声明入表
    # 恒不触发且阻断后续合法；via_dia<via_
    # drill 不可能组合静默接受。现逐未绑定网
    # 计 unknown 入逐区归因、via 零按畸形后续
    # 合法补位、dia<drill 计 unknown 照常绑
    # 定。UZ 残留：gr_line 未知/重复 fill 计
    # 数、netclass 逐网全额摊派口径、gr_arc
    # 缺省 fill 按 solid。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    # 对端缺失：gap+width 两规则各计 1，逐区
    # detail 披露；对端齐全不计数照常绑定。
    findings, board, scan = check(
        '(net_class "DP" "d" (diff_pair_gap 0.5) '
        '(diff_pair_width 0.2) (add_net "USB_P")) '
        + zones)
    assert board.net_diff_pair_gaps == {}
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net["USB_P"] == 2
    assert scan["netclass_unknown_count"] == 2
    assert findings[0].level == "WARN"
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2
    findings, board, scan = check(
        '(net_class "DP" "d" (diff_pair_gap 0.5) '
        '(add_net "USB_P") (add_net "USB_N")) '
        + zones)
    assert board.netclass_unknown_count == 0
    assert "netclass_unknown_count" not in scan
    assert abs(board.net_diff_pair_gaps["USB_P"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    # 非差分网名挂 diff 规则同计未绑定。
    _f, board, _s = check(
        '(net_class "DP" "d" (diff_pair_gap 0.5) '
        '(add_net "GND")) ' + zones)
    assert board.netclass_unknown_count == 1
    # via 零声明畸形后续合法补位；dia<drill 计
    # unknown 照常绑定。
    _f, board, _s = check(
        '(net_class "V" "d" (via_dia 0) '
        '(via_dia 0.6) (via_drill 0.3) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_via_dias["USB_P"]
               - 0.6 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 2
    _f, board, _s = check(
        '(net_class "V" "d" (via_dia 0.2) '
        '(via_drill 0.3) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 1
    assert board.net_via_dias["USB_P"] > 0
    # 逐网全额摊派口径：两网各得本类未知全额，
    # by_net 之和（2+2）大于板级（2）。
    _f, board, _s = check(
        '(net_class "HV" "d" (clearance bogus) '
        '(bogus_rule 1) (add_net "GND") '
        '(add_net "VCC")) ' + zones)
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "GND": 2, "VCC": 2}
    # gr_line 未知/重复 fill 计数同其它图元，
    # fill none 描边照常；gr_arc 缺省 fill 按
    # solid 入表。
    _f, board, _s = check(
        '(footprint "X" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd custom (at 0 0) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives '
        '(gr_line (start 0 0) (end 1 0) '
        '(stroke (width 0.254)) (fill bogus) '
        '(fill none) (fill none extra))'
        '(gr_arc (start 1 0) (mid 0 1) (end -1 0) '
        '(stroke (width 0.254)))'
        '))))')
    # gr_line fill: 未知首声明 1 + 重复 2 = 3
    # （重复声明内多余 token 不另计，同 UZ）；
    # gr_arc 无 fill 节点必备性计一（Round
    # WV 更新，原缺省 solid 静默），共四。
    assert board.custom_primitive_unknown_count == 4
    prims = board.pads[0].custom_primitives
    assert prims[0].kind == "gr_line"
    assert prims[0].fill is True
    assert prims[1].kind == "gr_arc"
    assert prims[1].fill is True


def test_vb_zone_priority_track_diff_width_zero_unknown():
    # Round VB：zone priority 降级与 netclass
    # track_width/diff_pair_width 未知形态逐区
    # 披露。合成证明：track/diff width（及
    # clearance/diff gap）零声明此前入表恒不
    # 触发且阻断后续合法声明（同 VA via 零），
    # 规则静默消失。现零声明计 unknown、后续
    # 合法补位绑定，priority detail 逐侧披露；
    # 只有零声明不入表；重复合法首胜、额外
    # token 计数照常绑定、负值不入表。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    # track_width 零后合法补位，unknown 入逐区
    # detail（重复 1 + 零 1 = 2）。
    findings, board, scan = check(
        '(net_class "C" "d" (track_width 0) '
        '(track_width 0.5) (add_net "USB_P")) '
        + zones)
    assert abs(board.net_track_widths["USB_P"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net["USB_P"] == 2
    assert scan["netclass_unknown_count"] == 2
    assert findings[0].level == "WARN"
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2
    # diff_pair_width 零后合法补位双网绑定。
    _f, board, _s = check(
        '(net_class "C" "d" (diff_pair_width 0) '
        '(diff_pair_width 0.2) (add_net "USB_P") '
        '(add_net "USB_N")) ' + zones)
    assert abs(board.net_diff_pair_widths["USB_P"]
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.net_diff_pair_widths["USB_N"]
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 2
    # clearance/diff_pair_gap 零语义（Round
    # VC，VB 交叉残留核规范后更正）：最小间
    # 距约束的 0 是合法最小值，恢复绑定首胜
    # （VB 按畸形补位口径作废）；重复声明各
    # 计 1，零本身不计 unknown。
    _f, board, _s = check(
        '(net_class "C" "d" (clearance 0) '
        '(clearance 0.5) (diff_pair_gap 0) '
        '(diff_pair_gap 0.4) (add_net "USB_P") '
        '(add_net "USB_N")) ' + zones)
    assert board.net_clearances["USB_P"] == 0.0
    assert board.net_diff_pair_gaps["USB_P"] == 0.0
    assert board.netclass_unknown_count == 2
    # 只有零声明：不入表、unknown 披露。
    _f, board, _s = check(
        '(net_class "C" "d" (track_width 0) '
        '(add_net "GND")) ' + zones)
    assert board.net_track_widths == {}
    assert board.netclass_unknown_count == 1
    # 重复合法首胜、额外 token 计数照常绑定、
    # 负值不入表。
    _f, board, _s = check(
        '(net_class "C" "d" (track_width 0.5) '
        '(track_width 0.9) (add_net "GND")) '
        + zones)
    assert abs(board.net_track_widths["GND"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 1
    _f, board, _s = check(
        '(net_class "C" "d" (track_width 0.5 extra) '
        '(add_net "GND")) ' + zones)
    assert board.net_track_widths["GND"] > 0
    assert board.netclass_unknown_count == 1
    _f, board, _s = check(
        '(net_class "C" "d" (track_width -0.5) '
        '(add_net "GND")) ' + zones)
    assert board.net_track_widths == {}
    assert board.netclass_unknown_count == 1

def test_vc_zone_priority_netclass_cross_class_conflict():
    # Round VC：zone priority 降级与 netclass
    # 规则跨类同网最大值/冲突未知逐区披露。
    # 合成证明：同网被两类绑定异值 clearance/
    # track_width 此前逐网取最大静默合并、冲
    # 突零披露；via_dia/via_drill 分属两类合
    # 并后 dia<drill 类内检查看不见。现异值
    # 逐声明计 unknown 入逐区 detail（最大值
    # 口径不变）、同值不计、跨类 via 不可能
    # 组合逐网计数归因，类内已计不重复。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    # 跨类 clearance 异值：取最大、冲突计 1
    # 入 priority detail 逐侧披露。
    findings, board, scan = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (clearance 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_clearances["USB_P"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net["USB_P"] == 1
    assert scan["netclass_unknown_count"] == 1
    assert findings[0].level == "WARN"
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    # 同值跨类重复绑定不计冲突。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.5) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (clearance 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 0
    # track_width 跨类异值同口径；三类两异值
    # 逐声明计 2。
    _f, board, _s = check(
        '(net_class "A" "d" (track_width 0.2) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (track_width 0.5) '
        '(add_net "USB_P")) '
        '(net_class "C" "d" (track_width 0.3) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_track_widths["USB_P"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 2
    # via 跨类 dia<drill：合并复核计数归因；
    # 类内已计形态不重复（仍 1）。
    findings, board, _s = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net["USB_P"] == 1
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(via_drill 0.5) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 1
    # 跨类合并后 dia>=drill 不计。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.6) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 0
    # VB 交叉残留：clearance/diff_pair_gap 零
    # 为合法最小间距恢复绑定（不计 unknown、
    # 入表 0.0，判定阈值取 max 不降全局门
    # 槛）；跨类零 vs 正值属异值冲突计数取
    # 最大；尺寸类零仍畸形（VB pin 锁定）。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0) '
        '(diff_pair_gap 0) (add_net "USB_P") '
        '(add_net "USB_N")) ' + zones)
    assert board.net_clearances["USB_P"] == 0.0
    assert board.net_diff_pair_gaps["USB_N"] == 0.0
    assert board.netclass_unknown_count == 0
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (clearance 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_clearances["USB_P"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 1

def test_vd_zone_priority_netclass_diff_pair_split_multi_class():
    # Round VD：zone priority 降级与 netclass
    # diff_pair 跨类拆对/同网多类绑定未知逐
    # 区披露。探针全口径正确 pin 锁定：P/N
    # 分属两类各带 diff_pair_gap/width 时规
    # 则不绑定、逐未绑定网计 unknown 入
    # priority detail；整对类 + 拆对异值类
    # 计 unknown 且整对值不被拆对类覆盖；两
    # 整对类异 gap 同 width 逐网计冲突取最
    # 大；同网多类分绑不同规则无冲突不计。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    # 跨类拆对 gap/width：不绑定、逐网计 1、
    # detail 逐侧披露，scan 同账。
    for rule, table in (
            ("diff_pair_gap", "net_diff_pair_gaps"),
            ("diff_pair_width", "net_diff_pair_widths")):
        findings, board, scan = check(
            f'(net_class "A" "d" ({rule} 0.3) '
            '(add_net "USB_P")) '
            f'(net_class "B" "d" ({rule} 0.3) '
            '(add_net "USB_N")) ' + zones)
        assert getattr(board, table) == {}
        assert board.netclass_unknown_count == 2
        assert board.netclass_unknown_by_net == {
            "USB_P": 1, "USB_N": 1}
        assert scan["netclass_unknown_count"] == 2
        assert findings[0].detail[
            "zone_netclass_unknown_count_a"] == 1
    # 整对类 + 拆对异值类：拆对计 unknown，
    # 整对绑定值不被覆盖。
    _f, board, _s = check(
        '(net_class "A" "d" (diff_pair_gap 0.3) '
        '(add_net "USB_P") (add_net "USB_N")) '
        '(net_class "B" "d" (diff_pair_gap 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_diff_pair_gaps["USB_P"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {
        "USB_P": 1}
    # 两整对类异 gap 同 width：gap 逐网冲突
    # 计 2 取最大，width 同值不计，detail
    # 精确归因该网 1（Round VD，VC 交叉残
    # 留：冲突不经 class_unknown 摊派）。
    findings, board, _s = check(
        '(net_class "A" "d" (diff_pair_gap 0.3) '
        '(diff_pair_width 0.2) (add_net "USB_P") '
        '(add_net "USB_N")) '
        '(net_class "B" "d" (diff_pair_gap 0.5) '
        '(diff_pair_width 0.2) (add_net "USB_P") '
        '(add_net "USB_N")) ' + zones)
    assert abs(board.net_diff_pair_gaps["USB_N"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.net_diff_pair_widths["USB_P"]
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "USB_P": 1, "USB_N": 1}
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    # 精确归因：冲突类含无冲突网 GND 时，
    # GND 不摊派冲突计数。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (clearance 0.5) '
        '(add_net "USB_P") (add_net "GND")) '
        + zones)
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {
        "USB_P": 1}
    # 同网多类分绑不同规则：各自绑定、无冲突。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (track_width 0.3) '
        '(add_net "USB_P")) ' + zones)
    assert abs(board.net_clearances["USB_P"]
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.net_track_widths["USB_P"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    assert board.netclass_unknown_count == 0
    # 单侧声明无对端规则类：只计声明网，
    # 对端网不摊派。
    _f, board, _s = check(
        '(net_class "A" "d" (diff_pair_gap 0.3) '
        '(add_net "USB_P")) ' + zones)
    assert board.net_diff_pair_gaps == {}
    assert board.netclass_unknown_by_net == {
        "USB_P": 1}

def test_ve_zone_priority_netclass_via_split_multi_class():
    # Round VE：zone priority 降级与 netclass
    # via 跨类拆对/同网多类绑定未知逐区披
    # 露。探针全口径正确 pin 锁定：via_dia/
    # via_drill 分属两类同网各自绑定、合并
    # dia<drill 计 unknown 入 detail（VC 已
    # 覆盖同网拆对，本轮补异网拆对不互扰、
    # dia/drill 各自跨类异值冲突逐声明计、
    # 拆对+第三类异值救援/恶化计数、类内
    # 不可能+救援不重复、单侧规则只绑本
    # 网、同值拆对不计）。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    mil = kicad.MIL_PER_MM
    # 异网拆对：dia 绑 P、drill 绑 N 互不
    # 扰、无 unknown。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(add_net "USB_N")) ' + zones)
    assert abs(board.net_via_dias["USB_P"]
               - 0.3 * mil) < 1e-9
    assert abs(board.net_via_drills["USB_N"]
               - 0.5 * mil) < 1e-9
    assert board.netclass_unknown_count == 0
    # dia/drill 各自跨类异值：逐声明计冲突
    # 取最大，detail 精确归因。
    findings, board, scan = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(via_drill 0.2) (add_net "USB_P")) '
        '(net_class "B" "d" (via_dia 0.6) '
        '(via_drill 0.5) (add_net "USB_P")) '
        + zones)
    assert abs(board.net_via_dias["USB_P"]
               - 0.6 * mil) < 1e-9
    assert abs(board.net_via_drills["USB_P"]
               - 0.5 * mil) < 1e-9
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "USB_P": 2}
    assert scan["netclass_unknown_count"] == 2
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2
    # 拆对不可能 + 第三类大 dia 救援：只计
    # dia 异值冲突 1，合并后 dia>=drill 不
    # 再计不可能。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(add_net "USB_P")) '
        '(net_class "C" "d" (via_dia 0.6) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {
        "USB_P": 1}
    # 拆对可行 + 第三类大 drill 恶化：drill
    # 冲突 1 + 合并不可能 1。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.6) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(add_net "USB_P")) '
        '(net_class "C" "d" (via_drill 0.7) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    # 类内不可能 + 第三类救援：类内计 1 +
    # dia 冲突 1，跨类复核不重复计不可能。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.3) '
        '(via_drill 0.5) (add_net "USB_P")) '
        '(net_class "B" "d" (via_dia 0.6) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    # 同网多类分绑 via 与其它规则无冲突；
    # 单侧 via 规则只绑本网不猜对侧；同值
    # 拆对 dia 不计冲突。
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.6) '
        '(clearance 0.2) (add_net "USB_P")) '
        '(net_class "B" "d" (via_drill 0.5) '
        '(track_width 0.3) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 0
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.6) '
        '(add_net "USB_P")) ' + zones)
    assert board.net_via_drills == {}
    assert board.netclass_unknown_count == 0
    _f, board, _s = check(
        '(net_class "A" "d" (via_dia 0.6) '
        '(add_net "USB_P")) '
        '(net_class "B" "d" (via_dia 0.6) '
        '(via_drill 0.5) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 0
    # VD 交叉残留：precise 精确归因与
    # class_unknown 摊派叠加口径——同类既
    # 有未知子节点（摊派本类全部 add_net）
    # 又有跨类异值冲突（precise 只归冲突
    # 网）时，冲突网 by_net 为两者叠加、
    # 无冲突网只得摊派，板级计数为两者之
    # 和不重复计，detail 同叠加值。
    findings, board, scan = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(bogus_rule 1) (add_net "USB_P") '
        '(add_net "GND")) '
        '(net_class "B" "d" (clearance 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "USB_P": 2, "GND": 1}
    assert scan["netclass_unknown_count"] == 2
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2


def test_vf_zone_priority_netclass_duplicate_extra_token():
    # Round VF：zone priority 降级与 netclass
    # 同类重复声明首胜/额外 token 未知逐区
    # 披露。合成证明：重复声明首合法胜、首
    # 畸形后续合法补位，pin 锁定。真洞三处：
    # 首合法后重复声明的畸形值/额外 token
    # 此前不再计数且额外 token 无论几个只
    # 计 1（add_net 同）；类名/描述后裸标量
    # 子项整项静默（裸规则名整条消失零信
    # 号）；同名 net_class 重复声明同值零信
    # 号。现全声明逐项校验计数、额外 token
    # 逐个计、标量逐个计、重名类逐个计，
    # 绑定口径不变，detail/scan 同账。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    mil = kicad.MIL_PER_MM
    # 重复首胜异值计 1 取首值；首畸形补位
    # 计 2（重复+畸形）取合法值。
    findings, board, scan = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(clearance 0.5) (add_net "USB_P")) ' + zones)
    assert abs(board.net_clearances["USB_P"]
               - 0.2 * mil) < 1e-9
    assert board.netclass_unknown_count == 1
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    assert scan["netclass_unknown_count"] == 1
    _f, board, _s = check(
        '(net_class "A" "d" (clearance bogus) '
        '(clearance 0.5) (add_net "USB_P")) ' + zones)
    assert abs(board.net_clearances["USB_P"]
               - 0.5 * mil) < 1e-9
    assert board.netclass_unknown_count == 2
    # 首合法后重复畸形/额外 token 逐项计：
    # 重复 1 + 畸形 1 = 2；额外 token 两个
    # 计 2；重复声明带额外 token 计 2。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(clearance bogus) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "USB_P": 2}
    _f, board, _s = check(
        '(net_class "A" "d" '
        '(clearance 0.2 extra1 extra2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(clearance 0.5 extra) (add_net "USB_P")) '
        + zones)
    assert board.netclass_unknown_count == 2
    assert abs(board.net_clearances["USB_P"]
               - 0.2 * mil) < 1e-9
    # add_net 额外 token 逐个计。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P" x y)) ' + zones)
    assert board.netclass_unknown_count == 2
    # 裸标量子项逐个计：未知词、裸规则名、
    # 多余描述串均计 1，绑定不变/不猜。
    _f, board, _s = check(
        '(net_class "A" "d" bogus (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert abs(board.net_clearances["USB_P"]
               - 0.2 * mil) < 1e-9
    _f, board, _s = check(
        '(net_class "A" "d" clearance '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert board.net_clearances == {}
    _f, board, _s = check(
        '(net_class "A" "d" "extra" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    # 同名类重复：同值计 1（重名本身），异
    # 值计 2（重名+跨类冲突）取最大。
    _f, board, _s = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    findings, board, scan = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "A" "d" (clearance 0.5) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    assert abs(board.net_clearances["USB_P"]
               - 0.5 * mil) < 1e-9
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2
    assert scan["netclass_unknown_count"] == 2
    # 无 add_net 重复声明仍板级计数、detail
    # 不虚构逐区归因。
    findings, board, scan = check(
        '(net_class "A" "d" (clearance 0.2) '
        '(clearance 0.5)) ' + zones)
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {}
    assert scan["netclass_unknown_count"] == 1


def test_vg_zone_priority_netclass_name_description_malformed():
    # Round VG：zone priority 降级与 netclass
    # 类名/描述畸形形态未知逐区披露。合成证
    # 明：合法名/描述（含空描述、数字串名）
    # 不计数、大小写异名不算重复 pin 锁定。
    # 真洞：(net_class) 无名整段静默跳过；
    # 类名槽为规则子节点、空/全空格类名、
    # 描述槽缺失或为规则子节点时规则照常绑
    # 定且 unknown 零信号，priority detail
    # 无从归因。现逐项计 unknown 入本类归
    # 因（未知子节点槽不重复计），绑定不变，
    # detail/scan 同账；无 add_net 只板级计。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 3) (net_name "USB_P") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    mil = kicad.MIL_PER_MM
    # 合法形态零计数：空描述、数字串类名、
    # 大小写异名两类。
    _f, board, _s = check(
        '(net_class "C" "" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 0
    _f, board, _s = check(
        '(net_class "123" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "c" "d" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 0
    # 无名整段板级计 1、不虚构逐区归因。
    _f, board, scan = check('(net_class) ' + zones)
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {}
    assert scan["netclass_unknown_count"] == 1
    # 类名槽为规则子节点+描述槽为 add_net：
    # 两槽缺失计 2，规则照常绑定，detail
    # 逐侧披露。
    findings, board, scan = check(
        '(net_class (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 2
    assert abs(board.net_clearances["USB_P"]
               - 0.2 * mil) < 1e-9
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2
    assert scan["netclass_unknown_count"] == 2
    # 空/全空格类名、描述缺失各计 1。
    for cls in ('(net_class "" "d" (clearance 0.2) '
                '(add_net "USB_P")) ',
                '(net_class "  " "d" (clearance 0.2) '
                '(add_net "USB_P")) ',
                '(net_class "C" (clearance 0.2) '
                '(add_net "USB_P")) '):
        findings, board, _s = check(cls + zones)
        assert board.netclass_unknown_count == 1, cls
        assert findings[0].detail[
            "zone_netclass_unknown_count_a"] == 1
    # 类名/描述槽未知子节点只计一次不重复。
    for cls in ('(net_class (name "C") "d" '
                '(clearance 0.2) (add_net "USB_P")) ',
                '(net_class "C" (description "d") '
                '(clearance 0.2) (add_net "USB_P")) '):
        _f, board, _s = check(cls + zones)
        assert board.netclass_unknown_count == 1, cls
    # 重复空类名逐项计：空名两条+重复一条。
    _f, board, _s = check(
        '(net_class "" "d" (clearance 0.2) '
        '(add_net "USB_P")) '
        '(net_class "" "d" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 3
    # VF 交叉残留：描述位裸标量计数——描述
    # 槽为已知规则名（裸 clearance 被当描述
    # 吞掉、规则消失）计 1 且不绑定；描述
    # 槽普通标量串与合法描述不可区分不计数。
    _f, board, _s = check(
        '(net_class "C" clearance '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert "USB_P" not in board.net_clearances
    _f, board, _s = check(
        '(net_class "C" "bogus" (clearance 0.2) '
        '(add_net "USB_P")) ' + zones)
    assert board.netclass_unknown_count == 0


def test_vh_zone_priority_netclass_add_net_name_normalize():
    # Round VH：zone priority 降级与 netclass
    # add_net 网名大小写/空白归一未知逐区披
    # 露。合成证明：精确网名零计数 pin 锁
    # 定。真洞：add_net " GND " 原样入绑定
    # 表与归因键，clearance 绑幻影网名不生
    # 效、unknown 归因 zone detail 查无；
    # add_net "gnd" 对声明网 "GND" 大小写异
    # 名同理归因落空。现空白去首尾绑定/归
    # 因且空白形态计 unknown；大小写异名不
    # 绑定（KiCad 网名大小写敏感）但 unknown
    # 归因唯一大小写折叠匹配的声明网，detail
    # 逐侧披露。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def poly(x0, x1):
        return (f'(polygon (pts (xy {x0} 0) '
                f'(xy {x1} 0) (xy {x1} 10) '
                f'(xy {x0} 10)))')

    zones = ('(zone (net 1) (net_name "GND") '
             '(layer "F.Cu") (priority 2) (fill yes) '
             + poly(0, 10) + ') '
             '(zone (net 2) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             + poly(5, 15) + '))')
    mil = kicad.MIL_PER_MM

    def check(text):
        from geotruth import cli
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(head + text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            scan = cli.scan(handle.name)
        finally:
            _cleanup_temp_file(handle.name)
        return kicad.check_board(board), board, scan

    # 精确网名零计数、绑定生效。
    _f, board, _s = check(
        '(net_class "C" "d" (clearance 0.5) '
        '(add_net "GND")) ' + zones)
    assert board.netclass_unknown_count == 0
    assert abs(board.net_clearances["GND"]
               - 0.5 * mil) < 1e-9
    # 空白形态计 1、去空白绑定、detail 披露。
    findings, board, scan = check(
        '(net_class "C" "d" (clearance 0.5) '
        '(add_net " GND ")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert abs(board.net_clearances["GND"]
               - 0.5 * mil) < 1e-9
    assert board.netclass_unknown_by_net == {"GND": 1}
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    assert scan["netclass_unknown_count"] == 1
    # 大小写异名不绑定、unknown 归因声明网。
    findings, board, _s = check(
        '(net_class "C" "d" (clearance 0.5) '
        '(add_net "gnd")) ' + zones)
    assert board.netclass_unknown_count == 1
    assert "GND" not in board.net_clearances
    assert board.netclass_unknown_by_net == {"GND": 1}
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 1
    # 精确+空白重复：空白计 1 + 重复计 1，
    # 归因同网叠加 2。
    findings, board, _s = check(
        '(net_class "C" "d" (clearance 0.5) '
        '(add_net "GND") (add_net " GND ")) ' + zones)
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {"GND": 2}
    assert findings[0].detail[
        "zone_netclass_unknown_count_a"] == 2


def test_vi_zone_priority_netclass_diff_pair_name_normalize():
    # Round VI：zone priority 与 netclass
    # add_net 差分对端大小写/空白归一未知逐区
    # 披露。合成证明：精确差分对绑
    # diff_pair_gap、add_net 空白 strip 绑+
    # 计数、大小写异名不绑逐区归因 pin 锁定。
    # 真洞：声明侧网表名带空白此前原样入表，
    # zone/trace 网名带空白、差分对端识别与
    # 规则绑定静默失败且 unknown=0（VH 只归
    # 一 add_net 侧）；重复 net id 静默覆盖改
    # 名、add_net 旧名绑幽灵；重复 net 名静
    # 默。现声明侧 strip 入表+计数归因、重复
    # id 首胜计数、重复名计数，大小写仍敏感
    # 不绑。VH 交叉残留：class_unknown 摊派
    # 归因目标去重，大小写异名+精确条目同类
    # 不再双倍摊派同一声明网。
    def poly(x0, x1):
        return (f"(polygon (pts (xy {x0} 0) (xy {x1} 0) "
                f"(xy {x1} 10) (xy {x0} 10)))")

    def run(net_table, add_p, add_n, zone_nets):
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            + net_table
            + '(net_class "HS" "d" (diff_pair_gap 0.5) '
            f'(add_net "{add_p}") (add_net "{add_n}")) '
            f'(zone (net 1) (net_name "{zone_nets[0]}") '
            '(layer "F.Cu") (priority 2) (fill yes) '
            + poly(0, 10)
            + f') (zone (net 2) (net_name "{zone_nets[1]}") '
            '(layer "F.Cu") (priority 1) (fill yes) '
            + poly(5, 15) + "))")
        handle = _tracked_named_temporary_file(
            "w", suffix=".kicad_pcb", delete=False)
        handle.write(text)
        handle.close()
        try:
            board = kicad.parse_kicad_pcb(handle.name)
            findings = kicad.check_board(board)
        finally:
            _cleanup_temp_file(handle.name)
        shorts = [f for f in findings
                  if f.kind == "FOREIGN_NET_SHORT"]
        assert len(shorts) == 1, findings
        return board, shorts[0]

    exact = '(net 1 "USB_P") (net 2 "USB_N") '
    # 精确差分对：绑 gap、零未知、逐区披露。
    board, short = run(exact, "USB_P", "USB_N",
                       ("USB_P", "USB_N"))
    assert board.netclass_unknown_count == 0
    assert short.detail["zone_priority_a"] == 2
    assert short.detail["zone_priority_b"] == 1
    assert set(board.net_diff_pair_gaps) == {"USB_P", "USB_N"}
    # 声明侧空白：strip 入表、计数归因、绑 gap。
    board, short = run(
        '(net 1 " USB_P ") (net 2 " USB_N ") ',
        "USB_P", "USB_N", ("USB_P", "USB_N"))
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {
        "USB_P": 1, "USB_N": 1}
    assert set(board.net_diff_pair_gaps) == {"USB_P", "USB_N"}
    assert short.detail[
        "zone_netclass_unknown_count_a"] == 1
    assert short.detail[
        "zone_netclass_unknown_count_b"] == 1
    # 重复 net id 首胜计数，zone 网名不变。
    board, short = run(
        '(net 1 "USB_P") (net 1 "OTHER") '
        '(net 2 "USB_N") ',
        "USB_P", "USB_N", ("USB_P", "USB_N"))
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {"USB_P": 1}
    assert board.zones[0].net == "USB_P"
    # 重复 net 名不同 id 计数。
    board, _short = run(
        '(net 1 "USB_P") (net 2 "USB_N") '
        '(net 3 "USB_P") ',
        "USB_P", "USB_N", ("USB_P", "USB_N"))
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {"USB_P": 1}
    # 大小写异名不绑、逐区归因（大小写敏感）。
    board, short = run(exact, "usb_p", "usb_n",
                       ("USB_P", "USB_N"))
    assert board.netclass_unknown_count == 4
    assert board.net_diff_pair_gaps == {}
    assert short.detail[
        "zone_netclass_unknown_count_a"] == 4
    assert short.detail[
        "zone_netclass_unknown_count_b"] == 4
    # VH 残留：class_unknown 摊派去重。
    text = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (net 2 "VCC") '
        '(net_class "C" "d" (clearance bogus) '
        '(add_net "gnd") (add_net "GND")) '
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") (priority 2) (fill yes) '
        + poly(0, 10)
        + ') (zone (net 2) (net_name "VCC") '
        '(layer "F.Cu") (priority 1) (fill yes) '
        + poly(5, 15) + "))")
    handle = _tracked_named_temporary_file(
        "w", suffix=".kicad_pcb", delete=False)
    handle.write(text)
    handle.close()
    try:
        board = kicad.parse_kicad_pcb(handle.name)
    finally:
        _cleanup_temp_file(handle.name)
    assert board.netclass_unknown_count == 2
    assert board.netclass_unknown_by_net == {"GND": 2}


def test_vj_zone_priority_netclass_inline_blank_net_name():
    # Round VJ：zone priority 与 netclass
    # diff_pair_width/track_width 声明侧空白
    # 网名逐区披露。合成证明改前：声明侧网表
    # 名（VI）与 add_net 名（VH）已去空白绑
    # 定，唯 (net id " GND ") 内联名与 zone
    # (net_name " GND ") 原样入网名，宽度规
    # 则表按去空白名键控全落空静默失效、
    # priority detail 逐区 netclass unknown
    # 归因查无、zone 冲突比较误计。现内联名
    # 同口径去首尾绑定，空白形态逐处计
    # netclass unknown 归因声明网，冲突比较
    # strip 感知。VI 交叉残留：重复
    # (net 0 "") 豁免重复计数；net 预扫与主
    # 表首胜统一（首声明空/畸形后声明合法名
    # 不入声明集，add_net 绑幽灵网计数归因，
    # 声明集为空不短路在表检查）。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net 3 "USB_P") (net 4 "USB_N") ')

    def board_findings(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    dp = ('(net_class "DP" "dp" (track_width 0.1) '
          '(diff_pair_width 0.2) (add_net "USB_P") '
          '(add_net "USB_N")) ')
    seg = ('(segment (start 0 5) (end 10 5) '
           '(width 0.15) (layer "F.Cu") (net 3))')
    board, found = board_findings(
        head + dp + seg.replace(
            "(net 3)", '(net 3 " USB_P ")') + ")")
    assert [f.kind for f in found] == [
        "TRACK_WIDTH_VIOLATION"], found
    assert board.netclass_unknown_count == 1
    assert board.netclass_unknown_by_net == {"USB_P": 1}
    pwr = ('(net_class "PWR" "p" (track_width 0.25) '
           '(add_net "GND")) ')
    seg1 = ('(segment (start 0 5) (end 10 5) '
            '(width 0.1) (layer "F.Cu") (net 1))')
    board, found = board_findings(
        head + pwr + seg1.replace(
            "(net 1)", '(net 1 " GND ")') + ")")
    assert [f.kind for f in found] == [
        "TRACK_WIDTH_VIOLATION"], found
    assert board.netclass_unknown_by_net == {"GND": 1}
    # zone 内联空白/net_name 空白：区网名归一，
    # priority detail 逐区归因在场、冲突不误计。
    cls = ('(net_class "PWR" "p" (track_width 0.25) '
           '(add_net " GND ") (bogus_rule 1)) ')
    zone = ('(zone (net {n}) (net_name "{nn}") '
            '(layer "F.Cu") (priority {p}) '
            '(polygon (pts (xy {x} 0) (xy {x2} 0) '
            '(xy {x2} 10) (xy {x} 10)))) ')
    z1 = zone.format(n=1, nn="GND", p=1, x=0, x2=10)
    z2 = zone.format(n=2, nn="VCC", p=2, x=5, x2=15)
    for z1_variant in (
            z1.replace("(net 1)", '(net 1 " GND ")'),
            '(zone (net_name " GND ") (layer "F.Cu") '
            '(priority 1) (polygon (pts (xy 0 0) '
            '(xy 10 0) (xy 10 10) (xy 0 10)))) '):
        board, found = board_findings(
            head + cls + z1_variant + z2 + ")")
        assert board.zones[0].net == "GND"
        assert board.zone_unknown_net_layer_count == 0
        assert found[0].detail[
            "zone_netclass_unknown_count_a"] == 3, found
    # VI 残留：重复 (net 0 "") 豁免，带名冲突照计。
    board, _found = board_findings(
        '(kicad_pcb (version 1) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 0 "") (net 1 "GND"))')
    assert board.netclass_unknown_count == 0
    board, _found = board_findings(
        '(kicad_pcb (version 1) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 0 "GND") (net 1 "VCC"))')
    assert board.netclass_unknown_count == 1
    # VI 残留：预扫首胜统一，幽灵绑定计数归因；
    # 合法声明在场时 add_net 照常绑定不误计。
    for nets in ('(net 0 "") (net 1 "") (net 1 "GND")',
                 '(net 0 "") (net 1 (foo)) (net 1 "GND")'):
        board, _found = board_findings(
            '(kicad_pcb (version 1) '
            '(layers (0 "F.Cu" signal)) ' + nets
            + '(net_class "PWR" "p" (track_width 0.25) '
              '(add_net "GND"))'
            + '(segment (start 0 5) (end 10 5) '
              '(width 0.1) (layer "F.Cu") (net 1)))')
        assert board.netclass_unknown_count == 3, nets
        assert board.netclass_unknown_by_net == {
            "GND": 1}, nets
    board, found = board_findings(
        '(kicad_pcb (version 1) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 2 "GND") (net 1 "") '
        '(net 1 "GND")'
        '(net_class "PWR" "p" (track_width 0.25) '
        '(add_net "GND"))'
        '(segment (start 0 5) (end 10 5) '
        '(width 0.1) (layer "F.Cu") (net 2)))')
    assert board.netclass_unknown_count == 2
    assert [f.kind for f in found] == [
        "TRACK_WIDTH_VIOLATION"], found


def test_vk_zone_priority_netclass_clearance_via_inline_blank():
    # Round VK：zone priority 与 netclass
    # clearance/via 声明侧内联空白网名逐区披露。
    # 合成证明改前：(net 1 " ") 空白-only 内联名
    # 使 via 整条静默丢弃、zone 网名成 None，
    # (net 1 (GND)) 非标量名成幻影网名
    # "['GND']"，(net 1 "GND" extra) 额外 token
    # 静默——clearance/via 规则按声明名键控全
    # 落空、unknown 零计数。现回退网表声明名
    # 绑定（规则照常判定）、逐处计 netclass
    # unknown 归因声明网，zone net_name 空白-
    # only/非标量同计，priority detail 逐侧同账。
    head = ('(kicad_pcb (version 20221018) '
            '(layers (0 "F.Cu" signal) '
            '(31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") '
            '(net_class "HV" "" (clearance 0.5) '
            '(via_dia 0.8) (via_drill 0.4) '
            '(add_net "GND")) ')

    def board_of(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.summarize_board(board), \
                kicad.check_board(board)

    for netnode in ('(net 1 " ")', '(net 1 (GND))',
                    '(net 1 "GND" extra)',
                    '(net 1 " GND ")'):
        board, summary, findings = board_of(
            f'(via (at 10 10) (size 0.6) (drill 0.3) '
            f'(layers "F.Cu" "B.Cu") {netnode})')
        assert board.vias[0].net == "GND", netnode
        assert summary["netclass_unknown_count"] == 1, \
            (netnode, summary)
        assert board.netclass_unknown_by_net == \
            {"GND": 1}, netnode
        kinds = [f.kind for f in findings]
        assert "VIA_DIAMETER_VIOLATION" in kinds, \
            (netnode, kinds)
        assert "VIA_DRILL_VIOLATION" in kinds, \
            (netnode, kinds)
    # segment 纯空白内联名不静默丢段（VJ 交叉
    # 残留）：回退声明名、计数披露。
    board, summary, _findings = board_of(
        '(segment (start 0 0) (end 10 0) '
        '(width 0.25) (layer "F.Cu") (net 1 " "))')
    assert len(board.traces) == 1
    assert board.traces[0].net == "GND"
    assert summary["netclass_unknown_count"] == 1
    # 正常内联名零计数、规则照常。
    board, summary, _findings = board_of(
        '(via (at 10 10) (size 0.6) (drill 0.3) '
        '(layers "F.Cu" "B.Cu") (net 1 "GND"))')
    assert "netclass_unknown_count" not in summary
    # zone 内联空白-only/list 名：区网名回退声明
    # 名，priority 降级 detail 归因同账。
    zone = ('(zone {netnode} (layer "F.Cu") '
            '(priority 1) '
            '(connect_pads (clearance 0.5)) '
            '(polygon (pts (xy 0 0) (xy 20 0) '
            '(xy 20 20) (xy 0 20))) '
            '(filled_polygon (layer "F.Cu") '
            '(pts (xy 0 0) (xy 20 0) (xy 20 20) '
            '(xy 0 20)))) '
            '(segment (start 5 5) (end 15 5) '
            '(width 0.25) (layer "F.Cu") '
            '(net 2 "VCC"))')
    for netnode in ('(net 1 " ")', '(net 1 (GND))',
                    '(net 1) (net_name " ")',
                    '(net 1) (net_name (GND))'):
        board, summary, findings = board_of(
            zone.format(netnode=netnode))
        assert board.zones[0].net == "GND", netnode
        assert summary["netclass_unknown_count"] >= 1, \
            (netnode, summary)
        assert board.netclass_unknown_by_net.get(
            "GND", 0) >= 1, netnode


def test_vl_zone_priority_netclass_diff_pair_gap_inline_blank():
    # Round VL：zone priority 与 netclass
    # diff_pair_gap 声明侧内联空白网名逐区披
    # 露。合成证明改前：两区分离间距违
    # diff_pair_gap、或 filled 铜重叠 SHORT
    # （priority 不裁决）时 detail 无 priority/
    # diff_pair_gap/netclass unknown 归因，内
    # 联空白计数只在板级逐区查无。现 zone-zone
    # 项逐侧补 priority、差分对 gap、unknown
    # 非零计数，只披露不改判。
    def poly(x0, x1, filled=True):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        text = f"(polygon {pts})"
        if filled:
            text += f' (filled_polygon (layer "F.Cu") {pts})'
        return text

    def run(z1, z2, x2=10.3):
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "USB_P") (net 2 "USB_N") '
            '(net_class "HS" "d" (diff_pair_gap 0.5) '
            '(add_net "USB_P") (add_net "USB_N")) '
            f'(zone {z1} (layer "F.Cu") (priority 2) '
            f'(fill yes) {poly(0, 10)}) '
            f'(zone {z2} (layer "F.Cu") (priority 1) '
            f'(fill yes) {poly(x2, x2 + 10)}))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    # 分离 0.3mm 违 gap 0.5：HARD 不变，detail
    # 逐侧 priority/gap，内联空白 unknown 归因。
    for z1 in ('(net 1 "USB_P")', '(net 1 " ")',
               '(net 1) (net_name " ")'):
        board, findings = run(z1, '(net 2 "USB_N")')
        spacing = [f for f in findings
                   if f.kind == "SPACING_VIOLATION"]
        assert len(spacing) == 1, (z1, findings)
        detail = spacing[0].detail
        assert spacing[0].level == "HARD"
        assert detail["zone_priority_a"] == 2
        assert detail["zone_priority_b"] == 1
        assert abs(detail["diff_pair_gap"]
                   - 0.5 * kicad.MIL_PER_MM) < 1e-9
        if "USB_P" in z1:
            assert "zone_netclass_unknown_count_a" \
                not in detail
        else:
            assert detail[
                "zone_netclass_unknown_count_a"] == 1
    # filled 重叠 SHORT：priority 不裁决 HARD
    # 不变，逐侧归因同账。
    board, findings = run('(net 1 " ")', '(net 2 " ")',
                          x2=5)
    shorts = [f for f in findings
              if f.kind == "FOREIGN_NET_SHORT"]
    assert len(shorts) == 1, findings
    assert shorts[0].level == "HARD"
    detail = shorts[0].detail
    assert detail["zone_priority_a"] == 2
    assert detail["zone_priority_b"] == 1
    assert detail["zone_netclass_unknown_count_a"] == 1
    assert detail["zone_netclass_unknown_count_b"] == 1
    assert abs(detail["diff_pair_gap"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9

def test_vm_zone_priority_diff_pair_width_inline_blank():
    # Round VM：zone priority 与 netclass
    # diff_pair_width 声明侧内联空白逐区披露。
    # 合成证明改前：TRACK_WIDTH_VIOLATION
    # detail 只剩取大 threshold，track_width/
    # diff_pair_width 哪项抬高门槛、内联空白
    # 回退计数逐网多少全不可见；zone-zone 项
    # 只披露 diff_pair_gap 不披露 diff_pair_
    # width。现逐项动态披露（非零才带键），判
    # 定/threshold 不变。账本语义 pin（VL 交叉
    # 残留）：unknown 是 per-net 总账（zone 内
    # 联空白 1 + segment 内联空白 1 = 2），同
    # 一总账重复带在 spacing 与 track-width 两
    # 条 finding 上，不是逐区/逐段单次计数。
    def poly(x0, x1):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        return (f"(polygon {pts}) "
                f'(filled_polygon (layer "F.Cu") {pts})')

    def run(znet, snet):
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "USB_P") (net 2 "USB_N") '
            '(net_class "HS" "d" (track_width 0.2) '
            '(diff_pair_gap 0.5) '
            '(diff_pair_width 0.5) '
            '(add_net "USB_P") (add_net "USB_N")) '
            f'(zone {znet} (layer "F.Cu") '
            f'(priority 2) (fill yes) {poly(0, 10)}) '
            '(zone (net 2 "USB_N") (layer "F.Cu") '
            f'(priority 1) (fill yes) {poly(10.3, 20.3)}) '
            '(segment (start 0 20) (end 10 20) '
            f'(width 0.3) (layer "F.Cu") {snet}))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    board, findings = run('(net 1 " ")', '(net 1 " ")')
    assert board.netclass_unknown_by_net == {"USB_P": 2}
    spacing = [f for f in findings
               if f.kind == "SPACING_VIOLATION"]
    widths = [f for f in findings
              if f.kind == "TRACK_WIDTH_VIOLATION"]
    assert len(spacing) == 1 and len(widths) == 1, findings
    detail = spacing[0].detail
    assert detail["zone_priority_a"] == 2
    assert detail["zone_priority_b"] == 1
    assert detail["zone_netclass_unknown_count_a"] == 2
    assert abs(detail["diff_pair_width"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    wdetail = widths[0].detail
    assert abs(wdetail["track_width"]
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert abs(wdetail["diff_pair_width"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert abs(wdetail["threshold"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert wdetail["netclass_unknown_count"] == 2
    # 干净形态：unknown 键不出现，声明披露照常。
    board, findings = run('(net 1 "USB_P")',
                          '(net 1 "USB_P")')
    assert board.netclass_unknown_by_net == {}
    for finding in findings:
        assert "netclass_unknown_count" not in finding.detail
        assert "zone_netclass_unknown_count_a" \
            not in finding.detail


def test_vl_vk_residual_hide_empty_inline_conflict_pcb_property():
    # VK 交叉验证窄残留四项（Round VL）：
    # 1 property (hide yes)/(hide) 合法形态
    #   （新版直挂/旧版 effects 内，VM 更正注释）
    #   此前计 malformed 3；2 空串内联名/zone
    #   net_name "" 与空格形态同计 unknown（net 0
    #   空名规范不计）；3 内联名与声明名冲突计数
    #   披露（绑定不变）；4 PCB property 非标量值
    #   计冲突不静默跳过。
    from geotruth import cli as _cli
    sch = (
        '(kicad_sch (version 20230121) (lib_symbols '
        '(symbol "Device:R" (symbol "R_1_1" '
        '(pin passive line (at 0 0 0) (length 1) '
        '(name "~") (number "1"))))) '
        '(symbol (lib_id "Device:R") (at 10 10 0) '
        '(unit 1) (property "Reference" "R1" (hide yes)) '
        '(property "Value" "10k" (hide)) '
        '(property "Footprint" "Lib:R" (id 0) '
        '(hide yes))))')
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "a.kicad_sch"
        p.write_text(sch)
        assert "kicad_sch_malformed_properties" not in \
            _cli.check1(str(p))
        place = _cli.scan(str(p))["placements"][0]
        assert place["reference"] == "R1"
        assert place["value"] == "10k"
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (net 2 "VCC") '
            '(net_class "C" "d" (clearance 0.5) '
            '(add_net "GND")) ')

    def board(body):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "b.kicad_pcb"
            p.write_text(head + body + ")")
            return kicad.parse_kicad_pcb(p)

    for body, net, by_net in [
            ('(segment (start 0 0) (end 10 0) '
             '(width 0.25) (layer "F.Cu") (net 1 ""))',
             "GND", {"GND": 1}),
            ('(segment (start 0 0) (end 10 0) '
             '(width 0.25) (layer "F.Cu") (net 1 " "))',
             "GND", {"GND": 1}),
            ('(segment (start 0 0) (end 10 0) '
             '(width 0.25) (layer "F.Cu") '
             '(net 1 "VCC"))',
             "VCC", {"VCC": 1}),
            ('(via (at 10 10) (size 0.6) (drill 0.3) '
             '(layers "F.Cu") (net 1 ""))',
             "GND", {"GND": 1}),
            ('(zone (net 1) (net_name "") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             '(polygon (pts (xy 0 0) (xy 10 0) '
             '(xy 10 10) (xy 0 10))))',
             "GND", {"GND": 1}),
            ('(zone (net 1) (net_name "VCC") '
             '(layer "F.Cu") (priority 1) (fill yes) '
             '(polygon (pts (xy 0 0) (xy 10 0) '
             '(xy 10 10) (xy 0 10))))',
             "GND", {"GND": 1}),
            ('(segment (start 0 0) (end 10 0) '
             '(width 0.25) (layer "F.Cu") (net 0 ""))',
             None, {})]:
        b = board(body)
        nets = ([t.net for t in b.traces]
                + [v.net for v in b.vias]
                + [z.net for z in b.zones])
        assert nets == ([] if net is None else [net]), \
            (body, nets)
        assert b.netclass_unknown_by_net == by_net, \
            (body, b.netclass_unknown_by_net)
    for props in [
            '(property "Reference" "R1") '
            '(property "Value" (bogus 1))',
            '(property "Reference" "R1") '
            '(property "Value")',
            '(property "Reference" "R1") '
            '(property "Footprint" (bogus))',
            '(property "Reference" (bogus)) '
            '(property "Value" "10k")',
            '(property (bogus) "R1") '
            '(property "Value" "10k")',
            '(property "Reference" "R1" extra) '
            '(property "Value" "10k")']:
        b = board(
            '(footprint "Lib:R" (layer "F.Cu") (at 0 0) '
            + props
            + ' (pad "1" smd rect (at 0 0) (size 1 1) '
              '(layers "F.Cu") (net 1 "GND")))')
        assert b.footprint_property_conflict_count == 1, \
            (props, b.footprint_property_conflict_count)
    # 合法附属列表节点与空串未填值不计数
    b = board(
        '(footprint "Lib:R" (layer "F.Cu") (at 0 0) '
        '(property "Reference" "R1" (at 0 0) '
        '(hide yes)) (property "Value" "") '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")))')
    assert b.footprint_property_conflict_count == 0

def test_vn_zone_priority_via_dia_drill_inline_blank():
    # Round VN：zone priority 与 netclass
    # via_dia/via_drill 内联空白逐区披露。合
    # 成证明改前：VIA_DIAMETER/DRILL detail
    # 只剩本项 threshold，配对声明与内联空
    # 白回退计数逐网不可见；zone-zone 项无
    # via 规则逐侧披露。现非零逐项动态披露
    # （unknown 为 per-net 总账），判定不变；
    # 干净形态 unknown 键不出现。
    def poly(x0, x1):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        return (f"(polygon {pts}) "
                f'(filled_polygon (layer "F.Cu") {pts})')

    def run(znet, vnet):
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "USB_P") (net 2 "USB_N") '
            '(net_class "HS" "d" (via_dia 0.8) '
            '(via_drill 0.4) '
            '(add_net "USB_P") (add_net "USB_N")) '
            f'(zone {znet} (layer "F.Cu") '
            f'(priority 2) (fill yes) {poly(0, 10)}) '
            '(zone (net 2 "USB_N") (layer "F.Cu") '
            f'(priority 1) (fill yes) {poly(10.1, 20.1)}) '
            '(via (at 5 20) (size 0.6) (drill 0.3) '
            f'(layers "F.Cu") {vnet}))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    board, findings = run('(net 1 " ")', '(net 1 " ")')
    assert board.netclass_unknown_by_net == {"USB_P": 2}
    spacing = [f for f in findings
               if f.kind == "SPACING_VIOLATION"]
    vias = [f for f in findings
            if f.kind in ("VIA_DIAMETER_VIOLATION",
                          "VIA_DRILL_VIOLATION")]
    assert len(spacing) == 1 and len(vias) == 2, findings
    detail = spacing[0].detail
    assert detail["zone_priority_a"] == 2
    assert detail["zone_priority_b"] == 1
    assert detail["zone_netclass_unknown_count_a"] == 2
    assert abs(detail["via_dia_a"]
               - 0.8 * kicad.MIL_PER_MM) < 1e-9
    assert abs(detail["via_drill_a"]
               - 0.4 * kicad.MIL_PER_MM) < 1e-9
    assert abs(detail["via_dia_b"]
               - 0.8 * kicad.MIL_PER_MM) < 1e-9
    for finding in vias:
        assert abs(finding.detail["via_dia"]
                   - 0.8 * kicad.MIL_PER_MM) < 1e-9
        assert abs(finding.detail["via_drill"]
                   - 0.4 * kicad.MIL_PER_MM) < 1e-9
        assert finding.detail[
            "netclass_unknown_count"] == 2
    # 干净形态：unknown 键不出现，声明披露照常。
    board, findings = run('(net 1 "USB_P")',
                          '(net 1 "USB_P")')
    assert board.netclass_unknown_by_net == {}
    for finding in findings:
        assert "netclass_unknown_count" not in finding.detail
        assert "zone_netclass_unknown_count_a" \
            not in finding.detail


def test_vo_zone_priority_clearance_inline_blank():
    # Round VO：zone priority 与 netclass
    # clearance 内联空白逐区披露。合成证明改
    # 前：两网 clearance 不对称（HV 0.5/GND
    # 0.2）、HV zone 内联空白回退绑定后
    # zone-zone 间距 detail 只剩取大
    # threshold，哪侧声明抬高门槛逐区查无
    # （netclass_clearance 最大值仅 pad 共存
    # 或 priority 裁决时披露）。现逐侧
    # clearance_a/b 非零披露，判定不变；零/
    # 未声明侧不虚构键，干净形态 unknown 键
    # 不出现。
    def poly(x0, x1):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        return (f"(polygon {pts}) "
                f'(filled_polygon (layer "F.Cu") {pts})')

    def run(znet, prio_a, prio_b, lv=True):
        lv_class = ('(net_class "LV" "d" '
                    '(clearance 0.2) '
                    '(add_net "GND")) ') if lv else ""
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "HV") (net 2 "GND") '
            '(net_class "HV" "d" (clearance 0.5) '
            '(add_net "HV")) ' + lv_class +
            f'(zone {znet} (layer "F.Cu") '
            f'(priority {prio_a}) (fill yes) '
            f'{poly(0, 10)}) '
            '(zone (net 2 "GND") (layer "F.Cu") '
            f'(priority {prio_b}) (fill yes) '
            f'{poly(10.3, 20.3)}))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    for prio_a, prio_b in ((1, 1), (2, 1)):
        board, findings = run('(net 1 " ")',
                              prio_a, prio_b)
        assert board.netclass_unknown_by_net == \
            {"HV": 1}
        spacing = [f for f in findings
                   if f.kind == "SPACING_VIOLATION"]
        assert len(spacing) == 1, findings
        detail = spacing[0].detail
        assert detail["zone_priority_a"] == prio_a
        assert detail["zone_priority_b"] == prio_b
        assert detail[
            "zone_netclass_unknown_count_a"] == 1
        assert abs(detail["clearance_a"]
                   - 0.5 * kicad.MIL_PER_MM) < 1e-9
        assert abs(detail["clearance_b"]
                   - 0.2 * kicad.MIL_PER_MM) < 1e-9
        assert abs(detail["threshold"]
                   - 0.5 * kicad.MIL_PER_MM) < 1e-9
    # GND 无声明：b 侧不虚构键；干净内联名
    # unknown 键不出现、clearance 照常披露。
    board, findings = run('(net 1 "HV")', 1, 1,
                          lv=False)
    assert board.netclass_unknown_by_net == {}
    detail = next(f.detail for f in findings
                  if f.kind == "SPACING_VIOLATION")
    assert abs(detail["clearance_a"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert "clearance_b" not in detail
    assert "zone_netclass_unknown_count_a" \
        not in detail


def test_vp_zone_priority_track_width_inline_blank():
    # Round VP：zone priority 与 netclass
    # track_width 内联空白逐区披露。合成证明
    # 改前：两网 track_width 不对称（HV 0.4/
    # GND 0.25）、HV zone 内联空白回退绑定后
    # zone-zone 间距 detail 有 clearance/via/
    # diff_pair 逐侧披露，唯 track_width 缺
    # 席，线宽规则是否生效逐区查无。现逐侧
    # track_width_a/b 非零披露，判定不变；未
    # 声明侧不虚构键，干净形态 unknown 键不
    # 出现。
    def poly(x0, x1):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        return (f"(polygon {pts}) "
                f'(filled_polygon (layer "F.Cu") {pts})')

    def run(znet, prio_a, prio_b, lv=True):
        lv_class = ('(net_class "LV" "d" '
                    '(clearance 0.2) '
                    '(track_width 0.25) '
                    '(add_net "GND")) ') if lv else ""
        text = (
            "(kicad_pcb (version 20240108) "
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "HV") (net 2 "GND") '
            '(net_class "HV" "d" (clearance 0.5) '
            '(track_width 0.4) (add_net "HV")) '
            + lv_class +
            f'(zone {znet} (layer "F.Cu") '
            f'(priority {prio_a}) (fill yes) '
            f'{poly(0, 10)}) '
            '(zone (net 2 "GND") (layer "F.Cu") '
            f'(priority {prio_b}) (fill yes) '
            f'{poly(10.3, 20.3)}))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(path)
            return board, kicad.check_board(board)

    for prio_a, prio_b in ((1, 1), (2, 1)):
        board, findings = run('(net 1 " ")',
                              prio_a, prio_b)
        assert board.netclass_unknown_by_net == \
            {"HV": 1}
        spacing = [f for f in findings
                   if f.kind == "SPACING_VIOLATION"]
        assert len(spacing) == 1, findings
        detail = spacing[0].detail
        assert detail["zone_priority_a"] == prio_a
        assert detail["zone_priority_b"] == prio_b
        assert detail[
            "zone_netclass_unknown_count_a"] == 1
        assert abs(detail["track_width_a"]
                   - 0.4 * kicad.MIL_PER_MM) < 1e-9
        assert abs(detail["track_width_b"]
                   - 0.25 * kicad.MIL_PER_MM) < 1e-9
    # GND 无声明：b 侧不虚构键；干净内联名
    # unknown 键不出现、track_width 照常披露。
    board, findings = run('(net 1 "HV")', 1, 1,
                          lv=False)
    assert board.netclass_unknown_by_net == {}
    detail = next(f.detail for f in findings
                  if f.kind == "SPACING_VIOLATION")
    assert abs(detail["track_width_a"]
               - 0.4 * kicad.MIL_PER_MM) < 1e-9
    assert "track_width_b" not in detail
    assert "zone_netclass_unknown_count_a" \
        not in detail
    # zone.net 空跳过 clearance/track_width 查
    # 表（VP，VO 交叉残留）：无名 zone 不入元
    # 素判定，add_net "" 声明的 clearance/
    # track_width 不误绑无名区逐侧披露。
    # poly 复用（VQ，VP 交叉残留）：原 poly2
    # 与 poly 同体，删重复定义。
    text = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 2 "GND") '
        '(net_class "X" "d" (clearance 0.5) '
        '(track_width 0.4) (add_net "")) '
        f'(zone (net 0 "") (layer "F.Cu") '
        f'(priority 1) (fill yes) {poly(0, 10)}) '
        '(zone (net 2 "GND") (layer "F.Cu") '
        f'(priority 1) (fill yes) {poly(5, 15)}))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "b.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
        findings = kicad.check_board(board)
    assert board.zones[0].net is None
    for finding in findings:
        assert "clearance_a" not in finding.detail
        assert "track_width_a" not in finding.detail


def test_vq_zone_priority_microvia_inline_blank():
    # Round VQ：zone priority 与 netclass
    # microvia_dia/microvia_drill 声明解析逐区
    # 披露。合成证明改前：microvia_* 计
    # unknown 2 不绑定，micro via 按 via_dia
    # 0.6 判定假 HARD（外径 0.2 对 microvia
    # 声明 0.3 本应报、阈值却取通孔规则）。
    # 现 microvia_*（含旧版 uvia_* 别名）同
    # via_* 口径绑定：零值畸形计数、dia<drill
    # 组合计数、跨类冲突精确归因；micro via
    # 只按 microvia_* 判定，blind/buried/通孔
    # 按 via_*；zone-zone detail 逐侧
    # microvia_dia_a/b、microvia_drill_a/b 非
    # 零披露，内联空白回退绑定同账。
    def poly(x0, x1):
        pts = (f"(pts (xy {x0} 0) (xy {x1} 0) "
               f"(xy {x1} 10) (xy {x0} 10))")
        return (f"(polygon {pts}) "
                f'(filled_polygon (layer "F.Cu") {pts})')

    text = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (2 "B.Cu" signal)) '
        '(net 0 "") (net 1 "HV") (net 2 "GND") '
        '(net_class "HV" "d" (clearance 0.5) '
        '(via_dia 0.6) (via_drill 0.3) '
        '(microvia_dia 0.3) (microvia_drill 0.15) '
        '(add_net "HV")) '
        '(net_class "LV" "d" (clearance 0.2) '
        '(uvia_dia 0.25) (uvia_drill 0.1) '
        '(add_net "GND")) '
        '(zone (net 1 " ") (layer "F.Cu") '
        f'(priority 1) (fill yes) {poly(0, 10)}) '
        '(zone (net 2 "GND") (layer "F.Cu") '
        f'(priority 1) (fill yes) {poly(10.3, 20.3)}) '
        '(via micro (at 5 20) (size 0.2) '
        '(drill 0.1) (layers "F.Cu" "B.Cu") (net 1)) '
        '(via blind (at 8 20) (size 0.2) '
        '(drill 0.1) (layers "F.Cu" "B.Cu") (net 1)) '
        '(via micro (at 11 20) (size 0.2) '
        '(drill 0.05) (layers "F.Cu" "B.Cu") '
        '(net 2)))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "b.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
        findings = kicad.check_board(board)
    # 内联空白 1 计入 HV，microvia 声明本身
    # 不再计 unknown；uvia 别名绑定 GND。
    assert board.netclass_unknown_by_net == {"HV": 1}
    assert abs(board.net_microvia_dias["HV"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.net_microvia_dias["GND"]
               - 0.25 * kicad.MIL_PER_MM) < 1e-9
    assert [v.via_type for v in board.vias] == \
        ["micro", "blind", "micro"]
    detail = next(f.detail for f in findings
                  if f.kind == "SPACING_VIOLATION")
    assert abs(detail["microvia_dia_a"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    assert abs(detail["microvia_drill_a"]
               - 0.15 * kicad.MIL_PER_MM) < 1e-9
    assert abs(detail["microvia_dia_b"]
               - 0.25 * kicad.MIL_PER_MM) < 1e-9
    assert abs(detail["microvia_drill_b"]
               - 0.1 * kicad.MIL_PER_MM) < 1e-9
    # micro via 按 microvia 阈值报（0.3/0.15），
    # blind 按 via 阈值报（0.6/0.3），GND micro
    # 外径 0.2<0.25 报、钻孔 0.05<0.1 报。
    via_findings = [f for f in findings
                    if f.kind.startswith("VIA_")]
    assert len(via_findings) == 6, via_findings
    thresholds = sorted(
        round(f.detail["threshold"]
              / kicad.MIL_PER_MM, 3)
        for f in via_findings)
    assert thresholds == [0.1, 0.15, 0.25, 0.3,
                          0.3, 0.6], thresholds
    micro_detail = next(
        f.detail for f in via_findings
        if f.detail.get("via_type") == "micro"
        and f.kind == "VIA_DIAMETER_VIOLATION"
        and f.detail["net_a"] == "HV")
    assert abs(micro_detail["microvia_dia"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-9
    # 零值 microvia 声明畸形计数、dia<drill
    # 组合计数、未知 via 类型 token 计数不猜。
    text = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") '
        '(net_class "P" "d" (microvia_dia 0) '
        '(microvia_dia 0.1) (microvia_drill 0.2) '
        '(add_net "GND")) '
        '(via bogus (at 5 5) (size 0.2) '
        '(drill 0.1) (layers "F.Cu") (net 1)))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "b.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    # 零值 1 + 重复声明 1 + dia<drill 组合 1。
    assert board.netclass_unknown_by_net == {"GND": 3}
    assert board.via_unknown_type_count == 1
    assert board.vias[0].via_type == ""


def test_vr_mount_type_setup_rules_and_vq_residuals():
    # Round VR：footprint attr smd/through_hole
    # 与 pad type 一致性对账 + board setup 全局
    # 规则判定 + VQ 交叉残留五项。合成证明改
    # 前：声明 smd 全通孔焊盘/声明 through_hole
    # 全贴片焊盘/双 token/bogus pad type 全零信
    # 号；setup 四规则整段忽略，7.9mil 间距/
    # 0.1mm 线宽/0.4-0.2mm via 全假绿。
    from geotruth import cli

    def parse(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(path), \
                cli.scan(str(path))

    head = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    text = head + (
        '(footprint "A" (layer "F.Cu") (at 0 0) '
        '(attr smd) (pad "1" thru_hole circle '
        '(at 0 0) (size 1.6 1.6) (drill 0.8) '
        '(layers "*.Cu") (net 1 "GND"))) '
        '(footprint "B" (layer "F.Cu") (at 0 0) '
        '(attr through_hole) (pad "1" smd rect '
        '(at 10 0) (size 1 1) (layers "F.Cu") '
        '(net 2 "VCC"))) '
        '(footprint "C" (layer "F.Cu") (at 0 0) '
        '(attr smd through_hole) (pad "1" smd rect '
        '(at 20 0) (size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))) '
        '(footprint "D" (layer "F.Cu") (at 0 0) '
        '(attr smd) (pad "1" bogus rect (at 30 0) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND")) '
        '(pad "2" np_thru_hole circle (at 33 0) '
        '(size 2 2) (drill 1) (layers "*.Cu"))) '
        '(footprint "E" (layer "F.Cu") (at 0 0) '
        '(attr through_hole) (pad "1" thru_hole '
        'circle (at 40 0) (size 1.6 1.6) '
        '(drill 0.8) (layers "*.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 44 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = parse(text)
    # A/B 双向不一致各计一；C 双 token 冲突计
    # unknown_attr 且 mount_type 不猜；D bogus
    # pad type 计一、NPTH 定位孔不触发 smd 不
    # 一致；E 混合焊盘声明 through_hole 不计。
    assert board.footprint_mount_type_mismatch_count == 2
    assert board.footprint_unknown_attr_count == 1
    assert board.footprint_unknown_pad_type_count == 1
    assert [fp.mount_type for fp in board.footprints] == [
        "smd", "through_hole", None, "smd",
        "through_hole"]
    assert board.pads[0].pad_type == "thru_hole"
    summary = kicad.summarize_board(board)
    assert summary["footprint_mount_type_mismatch_count"] == 2
    assert scan["placements"][0]["mount_type"] == "smd"
    assert "mount_type" not in scan["placements"][2]

    # setup 四规则判定：间隙 0.3mm 抬对阈值、
    # 线宽 0.25/via 0.6-0.3 入 required 取大，
    # detail 逐项披露 board_min_*；micro via
    # 不受 min_via 约束。
    text = head + (
        "(setup (min_clearance 0.3) "
        "(min_track_width 0.25) "
        "(min_via_diameter 0.6) (min_via_drill 0.3) "
        "(pad_to_mask_clearance 0)) "
        "(segment (start 0 0) (end 5 0) (width 0.1) "
        '(layer "F.Cu") (net 1)) '
        "(via (at 0 5) (size 0.4) (drill 0.2) "
        '(layers "F.Cu" "B.Cu") (net 1)) '
        "(via micro (at 3 5) (size 0.4) (drill 0.2) "
        '(layers "F.Cu" "B.Cu") (net 1)) '
        '(footprint "A" (layer "F.Cu") (at 0 0) '
        '(attr smd) (pad "1" smd rect (at 0 10) '
        '(size 1 1) (layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 1.2 10) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    board, _scan = parse(text)
    assert board.board_setup_unknown_count == 0
    findings = kicad.check_board(board)
    kinds = [f.kind for f in findings]
    assert kinds.count("SPACING_VIOLATION") == 1, kinds
    assert kinds.count("TRACK_WIDTH_VIOLATION") == 1
    assert kinds.count("VIA_DIAMETER_VIOLATION") == 1
    assert kinds.count("VIA_DRILL_VIOLATION") == 1
    for finding in findings:
        detail = finding.detail or {}
        if finding.kind == "SPACING_VIOLATION":
            assert abs(detail["board_min_clearance"]
                       - 0.3 * kicad.MIL_PER_MM) < 1e-9
            assert abs(detail["threshold"]
                       - 0.3 * kicad.MIL_PER_MM) < 1e-9
        if finding.kind == "TRACK_WIDTH_VIOLATION":
            assert abs(detail["board_min_track_width"]
                       - 0.25 * kicad.MIL_PER_MM) < 1e-9
        if finding.kind.startswith("VIA_"):
            assert detail["board_min_via_diameter"] > 0
            assert detail["board_min_via_drill"] > 0
    # setup 畸形：重复规则/尺寸零值/dia<drill/
    # 重复 setup 节点逐项计数，首合法胜；
    # min_clearance 零合法绑定不计。
    text = head + (
        "(setup (min_clearance 0) "
        "(min_track_width 0) (min_track_width 0.2) "
        "(min_track_width 0.3) "
        "(min_via_diameter 0.2) (min_via_drill 0.3)) "
        "(setup (min_clearance 0.5)))")
    board, _scan = parse(text)
    # 零线宽 1 + 重复线宽 1 + dia<drill 1 +
    # 重复 setup 1 + 重复 min_clearance 1。
    assert board.board_setup_unknown_count == 5, \
        board.board_setup_unknown_count
    assert board.setup_min_clearance == 0.0
    assert abs(board.setup_min_track_width
               - 0.2 * kicad.MIL_PER_MM) < 1e-9

    # VQ 残留：别名同值重复不计、异值计冲突；
    # 重复 attr 节点去叠加；via 多合法 token
    # 首胜后续逐个计 unknown。
    text = head + (
        '(net_class "P" "d" (microvia_dia 0.3) '
        "(uvia_dia 0.3) (microvia_drill 0.15) "
        "(uvia_drill 0.2) (add_net \"GND\")) "
        '(footprint "A" (layer "F.Cu") (at 0 0) '
        "(attr smd dnp) (attr smd dnp bogus) "
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))) '
        "(via micro blind micro (at 5 5) "
        "(size 0.4) (drill 0.2) "
        '(layers "F.Cu" "B.Cu") (net 1)))')
    board, _scan = parse(text)
    # uvia_dia 同值豁免、uvia_drill 异值计一。
    assert board.netclass_unknown_by_net == {"GND": 1}, \
        board.netclass_unknown_by_net
    # 重复 attr 节点 1 + 其内未知 bogus 1，
    # 已见 smd/dnp 不再叠加计数。
    assert board.footprint_unknown_attr_count == 2
    assert board.footprints[0].dnp is True
    assert board.vias[0].via_type == "micro"
    assert board.via_unknown_type_count == 2


def test_vs_setup_microvia_edge_clearance_allow_flags():
    # Round VS：setup min_microvia_*/
    # min_copper_edge_clearance 全局规则判定 +
    # footprint attr allow_* 声明绑定披露。合
    # 成证明改前：三规则不在 VR 名单整段静
    # 默，声明 0.5/0.25mm microvia 下
    # 0.3/0.1mm 微孔、声明 0.5mm 铜边距下焊
    # 盘压 Edge.Cuts 板边全假绿；allow_* 只
    # 认 token 不绑定，scan 不可见。
    from geotruth import cli

    def parse(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(path), \
                cli.scan(str(path))

    head = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
        '(44 "Edge.Cuts" user) (37 "F.SilkS" user)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    text = head + (
        "(setup (min_microvia_diameter 0.5) "
        "(min_microvia_drill 0.25) "
        "(min_copper_edge_clearance 0.5)) "
        "(gr_rect (start 0 0) (end 20 20) "
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")) '
        "(gr_line (start 0 25) (end 5 25) "
        '(stroke (width 0.1)) (layer "F.SilkS")) '
        "(via micro (at 10 10) (size 0.3) "
        '(drill 0.1) (layers "F.Cu" "B.Cu") (net 1)) '
        "(via (at 15 10) (size 0.3) (drill 0.1) "
        '(layers "F.Cu" "B.Cu") (net 1)) '
        '(footprint "R_0603" (layer "F.Cu") '
        "(at 0.3 10) (attr smd "
        "allow_soldermask_bridges "
        "allow_missing_courtyard) "
        '(fp_text reference "R1" (at 0 0) '
        '(layer "F.SilkS")) '
        '(pad "1" smd rect (at 0.3 10) (size 0.8 0.8) '
        '(layers "F.Cu") (net 1 "GND"))) '
        '(footprint "R_0603" (layer "F.Cu") '
        "(at 5 5) (attr smd) "
        '(fp_text reference "R2" (at 0 0) '
        '(layer "F.SilkS")) '
        '(pad "1" smd rect (at 5 5) (size 0.8 0.8) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    board, scan = parse(text)
    assert abs(board.setup_min_microvia_diameter
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.setup_min_copper_edge_clearance
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert len(board.board_edge_segments) == 4
    assert board.board_edge_unknown_count == 0
    assert board.board_setup_unknown_count == 0
    # allow_* 绑定 + scan 动态披露；未声明
    # R2 不虚构键。
    assert board.footprints[0].allow_soldermask_bridges
    assert board.footprints[0].allow_missing_courtyard
    assert scan["placements"][0][
        "allow_soldermask_bridges"] is True
    assert scan["placements"][0][
        "allow_missing_courtyard"] is True
    assert "allow_soldermask_bridges" not in \
        scan["placements"][1]
    findings = kicad.check_board(board)
    kinds = [f.kind for f in findings]
    # micro via 外径/钻孔各一；同尺寸通孔不
    # 受 microvia setup 约束；压板边焊盘一。
    assert kinds.count("VIA_DIAMETER_VIOLATION") == 1, kinds
    assert kinds.count("VIA_DRILL_VIOLATION") == 1
    assert kinds.count(
        "COPPER_EDGE_CLEARANCE_VIOLATION") == 1
    for finding in findings:
        detail = finding.detail or {}
        if finding.kind.startswith("VIA_"):
            assert detail["via_type"] == "micro"
            assert detail[
                "board_min_microvia_diameter"] > 0
            assert detail[
                "board_min_microvia_drill"] > 0
            assert "board_min_via_diameter" not in detail
        if finding.kind == \
                "COPPER_EDGE_CLEARANCE_VIOLATION":
            assert detail["kind_a"] == "PAD"
            assert abs(detail["threshold"]
                       - 0.5 * kicad.MIL_PER_MM) < 1e-9
            assert detail[
                "board_min_copper_edge_clearance"] > 0

    # 边距满足不报：焊盘距板边 0.6mm > 声明
    # 0.5mm；gr_arc/gr_circle/gr_poly 板框段
    # 绑定；gr_curve/畸形 gr_line 计 unknown。
    text = head + (
        "(setup (min_copper_edge_clearance 0.5)) "
        "(gr_line (start 0 0) (end 20 0) "
        '(layer "Edge.Cuts")) '
        "(gr_arc (start 20 0) (mid 22 10) "
        '(end 20 20) (layer "Edge.Cuts")) '
        "(gr_poly (pts (xy 20 20) (xy 0 20) "
        '(xy 0 0)) (layer "Edge.Cuts")) '
        "(gr_curve (pts (xy 0 0) (xy 1 1) "
        '(xy 2 2) (xy 3 3)) (layer "Edge.Cuts")) '
        "(gr_line (start bogus 0) (end 1 1) "
        '(layer "Edge.Cuts")) '
        '(footprint "R_0603" (layer "F.Cu") '
        "(at 1.0 10) (attr smd) "
        '(pad "1" smd rect (at 1.0 10) (size 0.8 0.8) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = parse(text)
    assert len(board.board_edge_segments) > 5
    # gr_curve 1 + 畸形 start 1 + gr_arc 无
    # stroke/fill 必备性 2（Round WV）+
    # gr_line 两条无 stroke 各 1、gr_poly
    # 无 stroke/fill 2（Round WW）+
    # gr_curve 无 stroke/fill 必备性 2
    # （Round WX）、五图元缺 uuid 五
    # （Round XP），共十五。
    assert board.board_edge_unknown_count == 15
    assert scan["board_edge_unknown_count"] == 15
    assert not [f for f in kicad.check_board(board)
                if f.kind ==
                "COPPER_EDGE_CLEARANCE_VIOLATION"]

    # setup 畸形：microvia 尺寸零值/dia<drill
    # 逐项计数首合法胜；铜边距零合法绑定；
    # 声明边距无板框计 board_edge unknown。
    text = head + (
        "(setup (min_microvia_diameter 0) "
        "(min_microvia_diameter 0.2) "
        "(min_microvia_drill 0.3) "
        "(min_copper_edge_clearance 0) "
        "(min_copper_edge_clearance 0.5)))")
    board, _scan = parse(text)
    # 零直径 1 + dia<drill 1 + 重复边距 1。
    assert board.board_setup_unknown_count == 3, \
        board.board_setup_unknown_count
    assert abs(board.setup_min_microvia_diameter
               - 0.2 * kicad.MIL_PER_MM) < 1e-9
    assert board.setup_min_copper_edge_clearance == 0.0
    text = head + (
        "(setup (min_copper_edge_clearance 0.5)))")
    board, scan = parse(text)
    assert board.board_edge_unknown_count == 1
    assert scan["board_edge_unknown_count"] == 1

    # VR 交叉残留一：setup 声明在场即披露
    # board_min_clearance——setup 小于全局
    # min_spacing 时间距 detail 此前缺席，
    # POUR setup ≤ base 时同缺；现两处统一
    # >0 口径，判定不变。
    pads = (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 1.05 0) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    board, _scan = parse(head +
        "(setup (min_clearance 0.1)) " + pads)
    findings = kicad.check_board(board)
    assert [f.kind for f in findings] == [
        "SPACING_VIOLATION"], findings
    assert abs(findings[0].detail["board_min_clearance"]
               - 0.1 * kicad.MIL_PER_MM) < 1e-9
    assert findings[0].detail["threshold"] == 6.0
    zone = (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0.9 0.9) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC")))'
        '(zone (net 1) (net_name "GND") '
        '(layer "F.Cu") '
        '(polygon (pts (xy 0 0) (xy 1.8 0) '
        '(xy 1.8 1.8) (xy 0 1.8)))))')
    board, _scan = parse(head +
        "(setup (min_clearance 0.1)) " + zone)
    findings = kicad.check_board(board)
    assert len(findings) == 1, findings
    assert abs(findings[0].detail["board_min_clearance"]
               - 0.1 * kicad.MIL_PER_MM) < 1e-9
    # VR 交叉残留二：POUR required_label 相等
    # 优先级明示 pad > diff > setup > netclass
    # > connect > 全局——setup 与 netclass 同
    # 为 0.5mm 标签归 setup，detail 两声明逐
    # 项披露；setup 等于 base（pour_clearance
    # 同值）不入标签、仍披露 board_min。
    cls = ('(net_class "C" "" (clearance 0.5) '
           '(add_net "GND") (add_net "VCC")) ')
    board, _scan = parse(head +
        "(setup (min_clearance 0.5)) " + cls + zone)
    findings = kicad.check_board(board)
    assert len(findings) == 1, findings
    assert "board setup min_clearance 间隙" in \
        findings[0].message
    assert abs(findings[0].detail["netclass_clearance"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert abs(findings[0].detail["board_min_clearance"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    board, _scan = parse(head +
        "(setup (min_clearance 0.5)) " + zone)
    findings = kicad.check_board(
        board, pour_clearance=0.5 * kicad.MIL_PER_MM)
    assert len(findings) == 1, findings
    assert "board setup min_clearance" not in \
        findings[0].message
    assert abs(findings[0].detail["board_min_clearance"]
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    # VR 交叉残留三：双 attr 节点双 mount
    # token 计数——重复节点一 + 冲突一共二，
    # 单节点双 token 只计冲突一，mount_type
    # 皆 None。
    text = head + (
        '(footprint "A" (layer "F.Cu") (at 0 0) '
        "(attr smd) (attr through_hole) "
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))) '
        '(footprint "B" (layer "F.Cu") (at 0 0) '
        "(attr smd through_hole) "
        '(pad "1" smd rect (at 5 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, _scan = parse(text)
    assert board.footprint_unknown_attr_count == 3
    assert [fp.mount_type for fp in board.footprints] == [
        None, None]
    # VR 交叉残留四：setup 多余 token 整项不
    # 绑定（合法值亦不取），后续合法同名照
    # 常绑定；缺值同口径。
    text = head + (
        "(setup (min_track_width 0.2 extra) "
        "(min_track_width 0.25) "
        "(min_clearance) (min_clearance 0.3)))")
    board, _scan = parse(text)
    assert board.board_setup_unknown_count == 2
    assert abs(board.setup_min_track_width
               - 0.25 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.setup_min_clearance
               - 0.3 * kicad.MIL_PER_MM) < 1e-9

def test_vt_setup_hole_rules_fp_edge():
    # Round VT：setup min_hole_to_hole/
    # min_hole_clearance 全局规则判定 +
    # footprint fp_line/fp_arc Edge.Cuts 板框
    # 段绑定披露。合成证明改前：两规则不在
    # VS 名单整段静默，声明 0.5mm 孔距下孔
    # 边距 0.2mm、声明 0.5mm 孔铜距下异网
    # 走线贴孔全假绿；板框只写在 footprint
    # 内时铜边距无段可判只计 unknown。
    from geotruth import cli

    def parse(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(path), \
                cli.scan(str(path))

    head = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
        '(44 "Edge.Cuts" user) (37 "F.SilkS" user)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    text = head + (
        "(setup (min_hole_to_hole 0.5) "
        "(min_hole_clearance 0.5)) "
        '(footprint "R" (layer "F.Cu") (at 10 10) '
        "(attr through_hole) "
        '(pad "1" thru_hole circle (at 10 10) '
        '(size 1.2 1.2) (drill 0.8) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole circle (at 11 10) '
        '(size 1.2 1.2) (drill 0.8) '
        '(layers "*.Cu") (net 1 "GND"))) '
        "(segment (start 9 10.8) (end 10 10.8) "
        '(width 0.2) (layer "F.Cu") (net 2)))')
    board, _scan = parse(text)
    assert abs(board.setup_min_hole_to_hole
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.setup_min_hole_clearance
               - 0.5 * kicad.MIL_PER_MM) < 1e-9
    assert board.board_setup_unknown_count == 0
    findings = kicad.check_board(board)
    kinds = [f.kind for f in findings]
    # 孔边距 0.2mm 一；VCC 走线距两孔边
    # 0.3/约 0.51mm，只近孔一；同网焊盘环
    # 不判孔铜距。
    assert kinds.count("HOLE_TO_HOLE_VIOLATION") == 1, \
        kinds
    assert kinds.count(
        "HOLE_CLEARANCE_VIOLATION") == 1, kinds
    for finding in findings:
        detail = finding.detail or {}
        if finding.kind == "HOLE_TO_HOLE_VIOLATION":
            assert abs(detail["gap"]
                       - 0.2 * kicad.MIL_PER_MM) < 0.01
            assert detail["board_min_hole_to_hole"] > 0
        if finding.kind == "HOLE_CLEARANCE_VIOLATION":
            assert detail["net_b"] == "VCC"
            assert detail[
                "board_min_hole_clearance"] > 0

    # 等值不报：孔边距恰 0.5mm、异网铜距
    # 孔边恰 0.5mm；零声明合法绑定不判；
    # 畸形/重复逐项计数首合法胜。
    text = head + (
        "(setup (min_hole_to_hole 0.5) "
        "(min_hole_clearance 0.5)) "
        '(footprint "R" (layer "F.Cu") (at 10 10) '
        "(attr through_hole) "
        '(pad "1" thru_hole circle (at 10 10) '
        '(size 1.6 1.6) (drill 0.8) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole circle (at 11.3 10) '
        '(size 1.6 1.6) (drill 0.8) '
        '(layers "*.Cu") (net 1 "GND"))) '
        "(segment (start 10 11.0) (end 12 11.0) "
        '(width 0.2) (layer "F.Cu") (net 2)))')
    board, _scan = parse(text)
    assert not [f for f in kicad.check_board(board)
                if f.kind.startswith("HOLE_")]
    text = head + (
        "(setup (min_hole_to_hole bogus) "
        "(min_hole_to_hole 0) "
        "(min_hole_to_hole 0.5) "
        "(min_hole_clearance 0.5 extra) "
        "(min_hole_clearance 0.25)))")
    board, _scan = parse(text)
    # 畸形值 1 + 重复 1 + 多余 token 1。
    assert board.board_setup_unknown_count == 3, \
        board.board_setup_unknown_count
    assert board.setup_min_hole_to_hole == 0.0
    assert abs(board.setup_min_hole_clearance
               - 0.25 * kicad.MIL_PER_MM) < 1e-9

    # fp 板框：fp_line/fp_arc Edge.Cuts 绑定
    # 入段表，铜边距照常判定；非 Edge.Cuts
    # fp_line 不计数；fp_curve/畸形 fp_arc
    # 计 unknown。
    text = head + (
        "(setup (min_copper_edge_clearance 0.5)) "
        '(footprint "MH" (layer "F.Cu") (at 10 10) '
        "(attr through_hole) "
        "(fp_line (start -5 -5) (end 5 -5) "
        '(stroke (width 0.1)) (layer "Edge.Cuts")) '
        "(fp_arc (start 5 -5) (mid 7 0) (end 5 5) "
        '(stroke (width 0.1)) (layer "Edge.Cuts")) '
        "(fp_line (start -5 5) (end 5 5) "
        '(stroke (width 0.1)) (layer "F.SilkS")) '
        "(fp_curve (pts (xy 0 0) (xy 1 1) "
        '(xy 2 2) (xy 3 3)) (layer "Edge.Cuts")) '
        "(fp_arc (start bogus 0) (mid 1 1) "
        '(end 2 2) (layer "Edge.Cuts")) '
        '(pad "1" smd rect (at 10 5.2) '
        '(size 0.8 0.8) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = parse(text)
    assert len(board.board_edge_segments) > 5
    # fp_curve 1 + 畸形 start 1 + fp_arc 无
    # fill 一、畸形 fp_arc 无 stroke/fill
    # 二（Round WV 必备性更新）+ fp_curve
    # 无 stroke/fill 必备性二（Round WX）+
    # 四图元缺 uuid 四（Round XP）；声明边
    # 距有板框段不再叠加无板框 unknown，
    # 共十一。
    assert board.board_edge_unknown_count == 11, \
        board.board_edge_unknown_count
    assert scan["board_edge_unknown_count"] == 11
    kinds = [f.kind for f in kicad.check_board(board)]
    assert kinds.count(
        "COPPER_EDGE_CLEARANCE_VIOLATION") == 1, kinds

    # fp 板框变换：footprint 旋转 90° 后
    # fp_line 本地水平段成竖直板边；B.Cu
    # 镜像 y 取反。段端点逐字 pin。
    text = head + (
        '(footprint "MH" (layer "F.Cu") '
        "(at 10 10 90) "
        "(fp_line (start -5 -5) (end 5 -5) "
        '(layer "Edge.Cuts"))))')
    board, _scan = parse(text)
    assert len(board.board_edge_segments) == 1
    (x1, y1), (x2, y2) = (
        (board.board_edge_segments[0][0].x,
         board.board_edge_segments[0][0].y),
        (board.board_edge_segments[0][1].x,
         board.board_edge_segments[0][1].y))
    assert abs(x1 - 15) < 1e-9 and abs(y1 - 5) < 1e-9
    assert abs(x2 - 15) < 1e-9 and abs(y2 - 15) < 1e-9
    text = head + (
        '(footprint "MH" (layer "B.Cu") (at 10 10) '
        "(fp_line (start -5 -5) (end 5 -5) "
        '(layer "Edge.Cuts"))))')
    board, _scan = parse(text)
    seg = board.board_edge_segments[0]
    assert (seg[0].x, seg[0].y) == (5.0, 15.0)
    assert (seg[1].x, seg[1].y) == (15.0, 15.0)

    # VS 交叉残留：重复 layer 先筛 Edge.Cuts
    # 再计数绑定（首丝印次板框照常绑定）；
    # gr_poly arc 子节点采样入段；退化零长
    # 板框段计 unknown 并剔除；铜边距包围
    # 盒预筛判定不变（圆板框大板性能 pin：
    # 远铜不报、近铜照报）。
    text = head + (
        "(gr_line (start 0 0) (end 20 0) "
        '(layer "F.SilkS") (layer "Edge.Cuts")) '
        "(gr_poly (pts (xy 20 0) "
        "(arc (start 20 0) (mid 22 10) (end 20 20)) "
        '(xy 0 20)) (layer "Edge.Cuts")) '
        "(gr_line (start 5 5) (end 5 5) "
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    # 重复 layer 1 + 零长段 1 + gr_line 两条
    # 无 stroke 各 1、gr_poly 无 stroke/fill
    # 2（Round WW）+ 三图元缺 uuid 三
    # （Round XP）；arc 采样段入表（>3
    # 段），零长段不在表内，共九。
    assert board.board_edge_unknown_count == 9, \
        board.board_edge_unknown_count
    assert len(board.board_edge_segments) > 3
    assert all(first != second for first, second
               in board.board_edge_segments)
    text = head + (
        "(setup (min_copper_edge_clearance 0.5)) "
        "(gr_circle (center 50 50) (end 90 50) "
        '(layer "Edge.Cuts")) '
        '(footprint "R" (layer "F.Cu") (at 50 50) '
        '(pad "1" smd rect (at 50 50) '
        '(size 0.8 0.8) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at 89.8 50) '
        '(size 0.8 0.8) (layers "F.Cu") '
        '(net 2 "VCC"))))')
    board, _scan = parse(text)
    assert len(board.board_edge_segments) > 100
    kinds = [f.kind for f in kicad.check_board(board)]
    assert kinds.count(
        "COPPER_EDGE_CLEARANCE_VIOLATION") == 1, kinds


def test_vu_setup_annular_width_edge_integrity():
    # Round VU：setup min_annular_width 环宽
    # 判定 + fp_text/gr_text Edge.Cuts 标注与
    # 板框未闭合完整性披露。合成证明改前：
    # 环宽规则不在 VT 名单整段静默，声明
    # 0.15mm 下 via 环宽 0.05、焊盘环宽 0.1
    # 全假绿；Edge.Cuts 文字与三边矩形板框
    # 零信号。
    from geotruth import cli

    def parse(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(path), \
                cli.scan(str(path))

    head = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
        '(44 "Edge.Cuts" user) (37 "F.SilkS" user)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    text = head + (
        "(setup (min_annular_width 0.15)) "
        "(via (at 10 10) (size 0.6) (drill 0.5) "
        '(layers "F.Cu" "B.Cu") (net 1)) '
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        "(attr through_hole) "
        '(pad "1" thru_hole circle (at 20 10) '
        "(size 1.0 1.0) (drill 0.8) "
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" np_thru_hole circle (at 24 10) '
        "(size 1.0 1.0) (drill 0.9) "
        '(layers "*.Cu"))))')
    board, _scan = parse(text)
    assert abs(board.setup_min_annular_width
               - 0.15 * kicad.MIL_PER_MM) < 1e-9
    assert board.board_setup_unknown_count == 0
    findings = [f for f in kicad.check_board(board)
                if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    # via 环宽 0.05、焊盘 0.1 各一；NPTH
    # 无铜环不判。
    assert len(findings) == 2, findings
    rings = sorted(
        f.detail["annular_width"] for f in findings)
    assert abs(rings[0]
               - 0.05 * kicad.MIL_PER_MM) < 0.01
    assert abs(rings[1]
               - 0.1 * kicad.MIL_PER_MM) < 0.01
    assert all(
        f.detail["board_min_annular_width"] > 0
        for f in findings)

    # 等值不报；零声明合法绑定不判；畸形/
    # 重复/多余 token 逐项计数首合法胜。
    text = head + (
        "(setup (min_annular_width 0.1)) "
        "(via (at 10 10) (size 0.7) (drill 0.5) "
        '(layers "F.Cu" "B.Cu") (net 1)))')
    board, _scan = parse(text)
    assert not [f for f in kicad.check_board(board)
                if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    text = head + (
        "(setup (min_annular_width bogus) "
        "(min_annular_width 0) "
        "(min_annular_width 0.15) "
        "(min_annular_width 0.2 extra)))")
    board, _scan = parse(text)
    # 畸形值 1 + 重复 1 + 多余 token 1。
    assert board.board_setup_unknown_count == 3, \
        board.board_setup_unknown_count
    assert board.setup_min_annular_width == 0.0

    # 板框完整性：三边矩形两悬空端点计二，
    # gr_text/fp_text Edge.Cuts 各计一入
    # scan 动态披露；闭合矩形/圆板框零计，
    # 非 Edge.Cuts 文字不计数。
    text = head + (
        "(setup (min_copper_edge_clearance 0.5)) "
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 20) (end 0 20) '
        '(layer "Edge.Cuts")) '
        '(gr_text "REV" (at 5 5) '
        '(layer "Edge.Cuts")) '
        '(gr_text "SILK" (at 5 6) '
        '(layer "F.SilkS")) '
        '(footprint "MH" (layer "F.Cu") (at 10 10) '
        '(fp_text user "BOARD" (at 0 -12) '
        '(layer "Edge.Cuts")) '
        '(pad "1" smd rect (at 10 10) '
        '(size 0.8 0.8) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = parse(text)
    assert board.board_edge_open_endpoint_count == 2
    assert board.board_edge_text_count == 2
    assert scan["board_edge_open_endpoint_count"] == 2
    assert scan["board_edge_text_count"] == 2
    text = head + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_circle (center 50 50) (end 60 50) '
        '(layer "Edge.Cuts")))')
    board, scan = parse(text)
    assert board.board_edge_open_endpoint_count == 0
    assert board.board_edge_text_count == 0
    assert "board_edge_open_endpoint_count" not in scan
    assert "board_edge_text_count" not in scan
    # 单段槽孔两端计二，只披露不猜意图。
    text = head + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_open_endpoint_count == 2

    # VT 交叉残留：零长段计数区分解析重合
    # 点与采样重合段。gr_line 起终重合 +
    # gr_poly 相邻 xy 重合各计一，另 gr_line
    # 无 stroke 一、gr_poly 无 stroke/fill
    # 二（Round WW）、两图元缺 uuid 二
    # （Round XP），共七；poly arc 采样
    # 端点与相邻 xy 重合静默剔除不计。
    text = head + (
        '(gr_line (start 5 5) (end 5 5) '
        '(layer "Edge.Cuts")) '
        '(gr_poly (pts (xy 0 0) (xy 10 0) '
        '(xy 10 0) (xy 10 10) (xy 0 10)) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_unknown_count == 7, \
        board.board_edge_unknown_count
    assert len(board.board_edge_segments) == 4
    assert board.board_edge_open_endpoint_count == 0
    text = head + (
        '(gr_poly (pts (xy 0 0) '
        '(arc (start 0 0) (mid 5 -5) (end 10 0)) '
        '(xy 10 0) (xy 10 10) (xy 0 10)) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    # gr_poly 无 stroke/fill 必备性二
    # （Round WW 更新，原裸形态静默）+
    # 缺 uuid 一（Round XP）。
    assert board.board_edge_unknown_count == 3, \
        board.board_edge_unknown_count
    assert len(board.board_edge_segments) > 4
    # fp_rect 退化（x1==x2）与 fp_circle 零
    # 半径各计 unknown 一、无段入表；
    # fp_circle 无 stroke/fill 必备性另计
    # 二（Round WV）、fp_rect 无 stroke/
    # fill 另计二（Round WW）、两图元缺
    # uuid 二（Round XP），共八。
    text = head + (
        '(footprint "MH" (layer "F.Cu") (at 10 10) '
        '(fp_rect (start -5 -5) (end -5 5) '
        '(layer "Edge.Cuts")) '
        '(fp_circle (center 0 0) (end 0 0) '
        '(layer "Edge.Cuts"))))')
    board, _scan = parse(text)
    assert board.board_edge_unknown_count == 8, \
        board.board_edge_unknown_count
    assert len(board.board_edge_segments) == 0
    # element.net 归一空串再比同网：未连接
    # 孔对空网 zone 填充不报孔铜距，异网
    # VCC 填充照报一。
    zone = (
        '(zone (net {nid}) (net_name "{name}") '
        '(layer "F.Cu") '
        '(polygon (pts (xy 10.6 9) (xy 12 9) '
        '(xy 12 11) (xy 10.6 11))) '
        '(filled_polygon (layer "F.Cu") '
        '(pts (xy 10.6 9) (xy 12 9) '
        '(xy 12 11) (xy 10.6 11))))')
    for nid, name, expected in (
            (0, "", 0), (2, "VCC", 1)):
        text = head + (
            "(setup (min_hole_clearance 0.5)) "
            '(footprint "R" (layer "F.Cu") '
            "(at 10 10) "
            '(pad "1" thru_hole circle (at 10 10) '
            "(size 1.6 1.6) (drill 0.8) "
            '(layers "*.Cu"))) '
            + zone.format(nid=nid, name=name) + ")")
        board, _scan = parse(text)
        kinds = [f.kind
                 for f in kicad.check_board(board)]
        assert kinds.count(
            "HOLE_CLEARANCE_VIOLATION") == expected, \
            kinds


def test_vv_setup_mask_dimension_edge_self_intersection():
    # Round VV：setup pad_to_mask_clearance/
    # solder_mask_min_width 声明解析披露 +
    # dimension Edge.Cuts 标注与板框多环自交
    # 完整性披露。合成证明改前：两阻焊声明
    # 不在 VU 名单整段静默（畸形重复亦零计
    # 数）；dimension 标注静默；bowtie 自交
    # 环/双环相交端点全偶、未闭合为零，与完
    # 好闭合环不可区分。
    from geotruth import cli

    def parse(text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(path), \
                cli.scan(str(path))

    head = (
        "(kicad_pcb (version 20240108) "
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
        '(44 "Edge.Cuts" user) (37 "F.SilkS" user)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") ')
    # 阻焊声明绑定披露：正值入 scan（mil），
    # 畸形重复计一首合法胜。
    text = head + (
        "(setup (pad_to_mask_clearance 0.05) "
        "(solder_mask_min_width 0.1) "
        "(pad_to_mask_clearance bogus)))")
    board, scan = parse(text)
    assert abs(board.setup_pad_to_mask_clearance
               - 0.05 * kicad.MIL_PER_MM) < 1e-9
    assert abs(board.setup_solder_mask_min_width
               - 0.1 * kicad.MIL_PER_MM) < 1e-9
    assert board.board_setup_unknown_count == 1
    assert abs(scan["setup_pad_to_mask_clearance"]
               - 0.05 * kicad.MIL_PER_MM) < 1e-9
    assert abs(scan["setup_solder_mask_min_width"]
               - 0.1 * kicad.MIL_PER_MM) < 1e-9
    # 负值合法绑定（开窗小于焊盘）入 scan；
    # 零声明合法绑定不虚构键；负的 min_width
    # 畸形计数不绑定、后续合法照常。
    text = head + (
        "(setup (pad_to_mask_clearance -0.05) "
        "(solder_mask_min_width -0.1) "
        "(solder_mask_min_width 0.25)))")
    board, scan = parse(text)
    assert abs(board.setup_pad_to_mask_clearance
               + 0.05 * kicad.MIL_PER_MM) < 1e-9
    assert scan["setup_pad_to_mask_clearance"] < 0
    assert board.board_setup_unknown_count == 1
    assert abs(board.setup_solder_mask_min_width
               - 0.25 * kicad.MIL_PER_MM) < 1e-9
    text = head + (
        "(setup (pad_to_mask_clearance 0) "
        "(solder_mask_min_width 0)))")
    board, scan = parse(text)
    assert board.setup_pad_to_mask_clearance == 0.0
    assert board.setup_solder_mask_min_width == 0.0
    assert board.board_setup_unknown_count == 0
    assert "setup_pad_to_mask_clearance" not in scan
    assert "setup_solder_mask_min_width" not in scan
    # 多余 token 整项不绑定计一（同 VS 口径）。
    text = head + (
        "(setup (pad_to_mask_clearance 0.05 extra)))")
    board, _scan = parse(text)
    assert board.setup_pad_to_mask_clearance is None
    assert board.board_setup_unknown_count == 1

    # dimension Edge.Cuts 逐条计数入 scan，
    # 非 Edge.Cuts 不计数，嵌套 gr_text 不重
    # 复计 text；bowtie 自交一处、未闭合零。
    text = head + (
        '(dimension (type aligned) '
        '(layer "Edge.Cuts") '
        '(gr_text "20.00" (at 10 -2) '
        '(layer "Edge.Cuts")) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))) '
        '(dimension (type aligned) '
        '(layer "F.SilkS") '
        '(gr_text "5" (at 1 1) '
        '(layer "F.SilkS"))) '
        '(gr_line (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 20) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 0) (end 0 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0 20) (end 0 0) '
        '(layer "Edge.Cuts")))')
    board, scan = parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_text_count == 0
    assert board.board_edge_open_endpoint_count == 0
    assert board.board_edge_self_intersection_count == 1
    assert scan["board_edge_dimension_count"] == 1
    assert scan["board_edge_self_intersection_count"] == 1
    # 双环相交两处；嵌套挖孔环零；闭合矩形
    # +圆板框零且 scan 无键。
    text = head + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 10 10) (end 30 30) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_self_intersection_count == 2
    assert board.board_edge_open_endpoint_count == 0
    text = head + (
        '(gr_rect (start 0 0) (end 40 40) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 10 10) (end 20 20) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_self_intersection_count == 0
    text = head + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_circle (center 50 50) (end 60 50) '
        '(layer "Edge.Cuts")))')
    board, scan = parse(text)
    assert board.board_edge_self_intersection_count == 0
    assert board.board_edge_dimension_count == 0
    assert "board_edge_self_intersection_count" \
        not in scan
    assert "board_edge_dimension_count" not in scan
    # T 接端点相接/共线重叠不计真交叉。
    text = head + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 10 0) (end 10 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_self_intersection_count == 0

    # VU 交叉残留：padstack 环宽短边只取铜
    # 层。F.Mask 小尺寸不参与（铜环 0.4mm
    # 合格不假 HARD，未识别层计数照常），
    # F.Cu 小尺寸真违规照报，通配同口径。
    def annular(board):
        return [f for f in kicad.check_board(board)
                if f.kind
                == "ANNULAR_WIDTH_VIOLATION"]

    for layer_name, expected in (
            ("F.Mask", 0), ("F.Cu", 1),
            ("*.Cu", 1), ("Bogus.Cu", 0)):
        text = head + (
            "(setup (min_annular_width 0.15)) "
            '(footprint "R" (layer "F.Cu") (at 20 10) '
            '(pad "1" thru_hole circle (at 20 10) '
            "(size 1.6 1.6) (drill 0.8) "
            '(layers "*.Cu" "F.Mask") (net 1 "GND") '
            f'(padstack (layer "{layer_name}" '
            "(shape circle) (size 0.9 0.9))))))")
        board, _scan = parse(text)
        assert len(annular(board)) == expected, \
            layer_name
    # connect 焊盘同 smd 排除环宽（带 drill
    # 亦不判）；via drill=0/缺失跳过不猜，
    # 真钻孔小环照报。
    text = head + (
        "(setup (min_annular_width 0.15)) "
        '(footprint "J" (layer "F.Cu") (at 20 10) '
        '(pad "1" connect rect (at 20 10) '
        "(size 0.9 0.9) (drill 0.8) "
        '(layers "F.Cu") (net 1 "GND"))))')
    board, _scan = parse(text)
    assert not annular(board)
    for drill in ("(drill 0) ", ""):
        text = head + (
            "(setup (min_annular_width 0.15)) "
            f"(via (at 10 10) (size 0.2) {drill}"
            '(layers "F.Cu" "B.Cu") (net 1)))')
        board, _scan = parse(text)
        assert not annular(board), drill
    text = head + (
        "(setup (min_annular_width 0.15)) "
        "(via (at 10 10) (size 0.6) (drill 0.5) "
        '(layers "F.Cu" "B.Cu") (net 1)))')
    board, _scan = parse(text)
    assert len(annular(board)) == 1
    # 端点容差聚类：角点跨 0.1μm 舍入边界
    # （相距 20nm）归并闭合零悬空；超容差
    # 真缺口照计二。
    text = head + (
        "(gr_line (start 0 0) (end 20.000049 0) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 20.000051 0) (end 20 20) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 20 20) (end 0 20) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 0 20) (end 0 0) "
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_open_endpoint_count == 0
    text = head + (
        "(gr_line (start 0 0) (end 19.99 0) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 20 0) (end 20 20) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 20 20) (end 0 20) "
        '(layer "Edge.Cuts")) '
        "(gr_line (start 0 20) (end 0 0) "
        '(layer "Edge.Cuts")))')
    board, _scan = parse(text)
    assert board.board_edge_open_endpoint_count == 2


def _vw_parse(text):
    from geotruth import cli
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "b.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        return kicad.parse_kicad_pcb(path), \
            cli.scan(str(path))


_VW_HEAD = (
    "(kicad_pcb (version 20240108) "
    '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) '
    '(44 "Edge.Cuts" user)) '
    '(net 0 "") (net 1 "GND") (net 2 "VCC") ')


def test_vw_pad_solder_margins_disclosure():
    # Round VW：pad solder_mask_margin /
    # solder_paste_margin（/ratio）逐焊盘声明
    # 解析披露。合成证明改前整段忽略（畸形
    # 重复亦零计数）。正/负值绑定入 Pad 与
    # scan 放置表（mm），计数入板级披露键，
    # 重复畸形声明计一首合法胜。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(solder_mask_margin 0.05) "
        "(solder_paste_margin -0.02) "
        "(solder_paste_margin_ratio -0.1) "
        "(solder_mask_margin bogus)) "
        '(pad "2" smd rect (at 22 10) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    board, scan = _vw_parse(text)
    pad = board.pads[0]
    assert pad.solder_mask_margin_mm == 0.05
    assert pad.solder_paste_margin_mm == -0.02
    assert pad.solder_paste_margin_ratio == -0.1
    assert board.pads[1].solder_mask_margin_mm \
        is None
    assert board.pad_solder_mask_margin_count == 1
    assert board.pad_solder_paste_margin_count == 1
    assert board.pad_solder_paste_margin_ratio_count \
        == 1
    # XA 更新：重复畸形余量重复一+畸形
    # 一共二（此前重复内部跳过只计一）。
    assert board.pad_margin_unknown_count == 2
    assert scan["pad_solder_mask_margin_count"] == 1
    assert scan["pad_margin_unknown_count"] == 2
    placement = scan["placements"][0]
    assert placement["solder_mask_margins_mm"] == [0.05]
    assert placement["solder_paste_margins_mm"] \
        == [-0.02]
    assert placement["solder_paste_margin_ratios"] \
        == [-0.1]
    # 畸形首声明不阻断后续合法；多余 token
    # 整项不绑定；零声明绑定计数在场、放置
    # 表不虚构值键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(solder_mask_margin bogus) "
        "(solder_mask_margin 0.03) "
        "(solder_paste_margin 0.01 extra) "
        "(solder_paste_margin_ratio 0))))")
    board, scan = _vw_parse(text)
    pad = board.pads[0]
    assert pad.solder_mask_margin_mm == 0.03
    assert pad.solder_paste_margin_mm is None
    assert pad.solder_paste_margin_ratio == 0.0
    assert board.pad_margin_unknown_count == 2
    assert board.pad_solder_paste_margin_count == 0
    assert board.pad_solder_paste_margin_ratio_count \
        == 1
    placement = scan["placements"][0]
    assert placement["solder_mask_margins_mm"] == [0.03]
    assert "solder_paste_margins_mm" not in placement
    assert "solder_paste_margin_ratios" \
        not in placement
    # 未声明：计数全零、scan 无键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pad_solder_mask_margin_count == 0
    assert board.pad_margin_unknown_count == 0
    assert "pad_solder_mask_margin_count" not in scan
    assert "pad_margin_unknown_count" not in scan


def test_vw_board_edge_duplicate_collinear_overlap():
    # Round VW：板框重复/共线重叠段完整性披
    # 露。合成证明改前整框复制端点全偶自交
    # 为零与完好单环不可区分，单边重复/共
    # 线重叠只表现为未闭合端点误读缺边。
    rect = ('(gr_rect (start 0 0) (end 20 20) '
            '(layer "Edge.Cuts")) ')
    board, scan = _vw_parse(_VW_HEAD + rect + rect + ")")
    assert board.board_edge_duplicate_segment_count \
        == 4
    assert board.board_edge_collinear_overlap_count \
        == 0
    assert board.board_edge_open_endpoint_count == 0
    assert board.board_edge_self_intersection_count \
        == 0
    assert scan["board_edge_duplicate_segment_count"] \
        == 4
    board, _scan = _vw_parse(_VW_HEAD + rect + (
        '(gr_line (start 20 0) (end 0 0) '
        '(layer "Edge.Cuts")))'))
    assert board.board_edge_duplicate_segment_count \
        == 1
    assert board.board_edge_collinear_overlap_count \
        == 0
    for segment in (
            '(gr_line (start 5 0) (end 25 0) '
            '(layer "Edge.Cuts"))',
            '(gr_line (start 5 0) (end 15 0) '
            '(layer "Edge.Cuts"))',
            '(gr_line (start 0 5) (end 0 25) '
            '(layer "Edge.Cuts"))'):
        board, scan = _vw_parse(
            _VW_HEAD + rect + segment + ")")
        assert board.board_edge_duplicate_segment_count \
            == 0, segment
        assert board.board_edge_collinear_overlap_count \
            == 1, segment
        assert scan[
            "board_edge_collinear_overlap_count"] == 1
    for segment in (
            '(gr_line (start 20 0) (end 40 0) '
            '(layer "Edge.Cuts"))',
            '(gr_line (start 10 0) (end 10 20) '
            '(layer "Edge.Cuts"))'):
        board, _scan = _vw_parse(
            _VW_HEAD + rect + segment + ")")
        assert board.board_edge_duplicate_segment_count \
            == 0, segment
        assert board.board_edge_collinear_overlap_count \
            == 0, segment
    board, scan = _vw_parse(_VW_HEAD + rect + ")")
    assert board.board_edge_duplicate_segment_count \
        == 0
    assert board.board_edge_collinear_overlap_count \
        == 0
    assert "board_edge_duplicate_segment_count" \
        not in scan
    assert "board_edge_collinear_overlap_count" \
        not in scan


def test_vw_edge_endpoint_clustering_caliber():
    # VV 交叉残留：端点聚类传递性与切比雪夫
    # 口径。旧并查集链式合并：端点沿边每步
    # 0.09um 链移可把相距任意远的端点并成
    # 一簇、掩盖真悬空；切比雪夫方形容差对
    # 角 0.127um 亦合并。现代表点（首点）+
    # 欧氏 0.1um 判定，链移不传递、对角不合
    # 并，轴向 0.09um 照常合并（跨舍入边界
    # 口径不变）。
    # 链移区分形态：底端点 x=0 一次、0.09um
    # 两次、0.18um 一次，顶端点全重合偶度。
    # 代表点聚类底得度 3+1 两奇簇悬空二；
    # 旧传递合并底一簇度 4 悬空零（掩盖）。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 10 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.00009 0) (end 10 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.00009 0) (end 10 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.00018 0) (end 10 20) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_open_endpoint_count == 2
    # 对角偏移 (0.09, 0.09)um：欧氏 0.127um
    # 超容差不合并，两悬空端照计（切比雪夫
    # 旧口径误合并为零）。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 20) (end 0.00009 20.00009) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0 20) (end 0 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_open_endpoint_count == 2
    # 轴向 0.09um 偏移照常合并闭合。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 0) (end 20 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 20 20) (end 0.00009 20) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0 20) (end 0 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_open_endpoint_count == 0


def test_vw_edge_self_intersection_same_x_sweep():
    # VV 交叉残留：自交 x 预筛 y 方向最坏复
    # 杂度。注释降级明示：预筛只剪 x 不交
    # 叠对，同 x 区间密集段（竖线阵）仍逐对
    # 比较 O(n^2)，正确性不依赖预筛。pin：
    # 五十条同 x 区间竖线零自交，混入一条
    # 斜穿线真交叉逐条计数不漏。
    lines = "".join(
        f'(gr_line (start {i} 0) (end {i} 20) '
        '(layer "Edge.Cuts")) '
        for i in range(50))
    board, _scan = _vw_parse(_VW_HEAD + lines + ")")
    assert board.board_edge_self_intersection_count \
        == 0
    board, _scan = _vw_parse(_VW_HEAD + lines + (
        '(gr_line (start -1 10) (end 50 10) '
        '(layer "Edge.Cuts")))'))
    # 横线穿五十竖线内部真交叉五十处（端点
    # 在阵外不相接）。
    assert board.board_edge_self_intersection_count \
        == 50


def test_vx_footprint_margin_defaults_override():
    # Round VX：footprint 级 solder_mask_margin
    # /solder_paste_margin（/ratio）默认声明与
    # 逐焊盘覆盖仲裁。合成证明改前整段忽略：
    # 无覆盖焊盘余量为 None、畸形重复零计数、
    # scan 不可见。现默认绑定入放置记录、无
    # 覆盖焊盘继承、逐焊盘声明（含零）覆盖、
    # 畸形/重复逐项计 footprint unknown 首合
    # 法胜，scan 默认值与有效值分开披露。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        "(solder_mask_margin 0.05) "
        "(solder_paste_margin 0.01) "
        "(solder_paste_margin_ratio -0.1) "
        "(solder_mask_margin bogus) "
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 22 10) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC") '
        "(solder_mask_margin -0.02) "
        "(solder_paste_margin_ratio 0))))")
    board, scan = _vw_parse(text)
    fp = board.footprints[0]
    assert fp.solder_mask_margin_mm == 0.05
    assert fp.solder_paste_margin_mm == 0.01
    assert fp.solder_paste_margin_ratio == -0.1
    # 焊盘 1 全继承；焊盘 2 mask/ratio 覆盖
    # （零声明亦覆盖）、paste 继承。
    assert board.pads[0].solder_mask_margin_mm == 0.05
    assert board.pads[0].solder_paste_margin_mm == 0.01
    assert board.pads[0].solder_paste_margin_ratio \
        == -0.1
    assert board.pads[1].solder_mask_margin_mm == -0.02
    assert board.pads[1].solder_paste_margin_mm == 0.01
    assert board.pads[1].solder_paste_margin_ratio == 0.0
    assert board.footprint_solder_mask_margin_count == 1
    assert board.footprint_solder_paste_margin_count == 1
    assert board.footprint_solder_paste_margin_ratio_count \
        == 1
    # 重复 bogus 计二（WU 重复内部照核：
    # 重复一 + 畸形首槽一，旧口径只计一）。
    assert board.footprint_margin_unknown_count == 2
    # pad 计数为有效值在场焊盘数。
    assert board.pad_solder_mask_margin_count == 2
    assert board.pad_solder_paste_margin_count == 2
    assert board.pad_solder_paste_margin_ratio_count == 2
    assert scan["footprint_margin_unknown_count"] == 2
    placement = scan["placements"][0]
    assert placement["footprint_solder_mask_margin_mm"] \
        == 0.05
    assert placement["footprint_solder_paste_margin_mm"] \
        == 0.01
    assert placement[
        "footprint_solder_paste_margin_ratio"] == -0.1
    assert placement["solder_mask_margins_mm"] == \
        [-0.02, 0.05]
    assert placement["solder_paste_margins_mm"] == [0.01]
    assert placement["solder_paste_margin_ratios"] \
        == [-0.1]
    # 畸形首声明不阻断后续合法；多余 token 整
    # 项不绑定；零默认绑定计数在场、放置表不
    # 虚构默认键，焊盘继承零为有效值在场。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        "(solder_mask_margin bogus) "
        "(solder_mask_margin 0.03) "
        "(solder_paste_margin 0.01 extra) "
        "(solder_paste_margin_ratio 0) "
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pads[0].solder_mask_margin_mm == 0.03
    assert board.pads[0].solder_paste_margin_mm is None
    assert board.pads[0].solder_paste_margin_ratio == 0.0
    assert board.footprint_margin_unknown_count == 2
    assert board.footprint_solder_paste_margin_count == 0
    assert board.footprint_solder_paste_margin_ratio_count \
        == 1
    placement = scan["placements"][0]
    assert placement["footprint_solder_mask_margin_mm"] \
        == 0.03
    assert "footprint_solder_paste_margin_ratio" \
        not in placement
    # 未声明：计数全零、scan 无键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.footprint_solder_mask_margin_count == 0
    assert board.footprint_margin_unknown_count == 0
    assert "footprint_margin_unknown_count" not in scan
    assert "footprint_solder_mask_margin_mm" not in \
        scan["placements"][0]
    # 合法同值重复声明计数语义（Round VX，VW
    # 交叉残留）：footprint/pad 两级同值重复
    # 均计 unknown（冗余声明披露、非冲突才
    # 计），首合法值绑定不变。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 20 10) '
        "(solder_mask_margin 0.05) "
        "(solder_mask_margin 0.05) "
        '(pad "1" smd rect (at 20 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(solder_paste_margin 0.01) "
        "(solder_paste_margin 0.01))))")
    board, _scan = _vw_parse(text)
    assert board.footprint_margin_unknown_count == 1
    assert board.pad_margin_unknown_count == 1
    assert board.pads[0].solder_mask_margin_mm == 0.05
    assert board.pads[0].solder_paste_margin_mm == 0.01


def test_vx_board_edge_nonzero_stroke():
    # Round VX：板框 Edge.Cuts 段 stroke width
    # 非零完整性披露。合成证明改前整段忽略零
    # 信号（切割中心/板边口径含糊无从归因）。
    # 现 gr_*/fp_* 逐图元计 nonzero（段数无
    # 关），旧式直挂 width 同账，畸形/重复
    # width 计 board_edge_unknown 首合法胜，
    # 段表中心线判定不变；零宽/未声明不计，
    # 非 Edge.Cuts 图形不计。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts") '
        "(stroke (width 0.1) (type solid))) "
        '(gr_line (start 0 25) (end 20 25) '
        '(layer "Edge.Cuts") (width 0.05)) '
        '(gr_line (start 0 30) (end 20 30) '
        '(layer "Edge.Cuts") (stroke (width 0))) '
        '(gr_line (start 0 35) (end 20 35) '
        '(layer "F.SilkS") (stroke (width 0.2))) '
        '(gr_arc (start 0 40) (mid 10 45) '
        '(end 20 40) (layer "Edge.Cuts") '
        "(stroke (width bogus)) "
        "(stroke (width 0.3))) "
        '(footprint "R" (layer "F.Cu") (at 5 5) '
        '(fp_line (start 0 0) (end 5 0) '
        '(layer "Edge.Cuts") '
        "(stroke (width 0.2)))))")
    board, scan = _vw_parse(text)
    # rect/旧式 line/fp_line 非零各一；arc 首
    # width 畸形计 unknown、次合法 0.3 绑定
    # 非零计一，无 fill 必备性另计一（Round
    # WV），rect 无 fill 另计一（Round WW）、
    # 五图元缺 uuid 五（Round XP）、arc 重复
    # stroke 本体一（Round YI，期望 8→9）；
    # 非零共四、unknown 共九。
    assert board.board_edge_nonzero_stroke_count == 4
    assert board.board_edge_unknown_count == 9
    assert scan["board_edge_nonzero_stroke_count"] == 4
    assert len(board.board_edge_segments) > 4
    # 重复合法 width：首胜非零计一、重复计
    # unknown；负值畸形不绑定不计非零。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts") '
        "(stroke (width 0.1) (width 0.2))) "
        '(gr_line (start 0 5) (end 20 5) '
        '(layer "Edge.Cuts") '
        "(stroke (width -0.1))))")
    board, scan = _vw_parse(text)
    assert board.board_edge_nonzero_stroke_count == 1
    # 重复/负值二 + 两 line 缺 uuid 二（XP）。
    assert board.board_edge_unknown_count == 4
    # 零宽板框：不计、scan 无键。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 20 20) '
        '(layer "Edge.Cuts") (stroke (width 0))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_nonzero_stroke_count == 0
    assert "board_edge_nonzero_stroke_count" not in scan
    # 共线长度归一容差（Round VX，VW 交叉残
    # 留）：斜线十进制端点叉积非零此前漏计，
    # 垂距 <=1e-6mm 判共线重叠；平行偏移
    # 0.001mm 不计。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 30 10) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 10 3.333333) '
        '(end 20 6.666667) (layer "Edge.Cuts")) '
        '(gr_line (start 10 3.334333) '
        '(end 20 6.667667) (layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_collinear_overlap_count == 1
    # 去重键量化归一（Round VX，VW 交叉残
    # 留）：端点微差 4e-7mm 同段判重复计一，
    # 微差 1e-4mm 判异段（共线重叠兜底）。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.0000004 0) (end 20 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.0001 0) (end 20 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_duplicate_segment_count == 1
    assert board.board_edge_collinear_overlap_count == 1


def test_vx_roundrect_ratio_unknown_fallback():
    # Round VX：roundrect_rratio 超 [0, 0.5]
    # 此前整焊盘铜静默消失（假绿），重复/多
    # 余 token/畸形静默首胜或回退。现逐项计
    # pad_roundrect_ratio_unknown_count 首合
    # 法胜，无合法声明回退默认 0.25 照常产铜。
    def board_with(ratio_decl):
        text = _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd roundrect (at 0 0) '
            '(size 2 1) (layers "F.Cu") '
            '(net 1 "GND") ' + ratio_decl + ")))")
        return _vw_parse(text)

    board, scan = board_with("(roundrect_rratio 0.6)")
    assert board.pad_roundrect_ratio_unknown_count == 1
    assert board.pads[0].roundrect_ratio is None
    assert len(board.to_check3_elements()) == 1
    assert scan["pad_roundrect_ratio_unknown_count"] == 1
    board, _scan = board_with(
        "(roundrect_rratio -0.1) "
        "(roundrect_rratio 0.4) "
        "(roundrect_rratio 0.3)")
    assert board.pad_roundrect_ratio_unknown_count == 2
    assert board.pads[0].roundrect_ratio == 0.4
    board, _scan = board_with(
        "(roundrect_rratio 0.4 extra) "
        "(roundrect_rratio bogus)")
    assert board.pad_roundrect_ratio_unknown_count == 2
    assert board.pads[0].roundrect_ratio is None
    assert len(board.to_check3_elements()) == 1
    # 合法边界 0/0.5 与未声明零计数。
    for decl, expect in (
            ("(roundrect_rratio 0)", 0.0),
            ("(roundrect_rratio 0.5)", 0.5),
            ("", None)):
        board, scan = board_with(decl)
        assert board.pad_roundrect_ratio_unknown_count == 0
        assert board.pads[0].roundrect_ratio == expect
        assert "pad_roundrect_ratio_unknown_count" \
            not in scan


def test_vy_footprint_clearance_defaults_override():
    # Round VY：footprint 级 clearance 默认声明
    # 与逐焊盘覆盖仲裁。合成证明改前整段忽略：
    # 默认 0.3mm 封装焊盘边距 0.2mm 只按全局
    # 6mil 判零 finding 假绿、畸形重复零计数、
    # scan 不可见。现默认绑定、无覆盖焊盘继承
    # 入判定阈值、逐焊盘声明（含零）覆盖、畸
    # 形/重复逐项计 unknown 首合法胜，scan 默
    # 认值与有效值分开披露。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        "(clearance 0.3) "
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 1.2 0) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC"))))')
    board, scan = _vw_parse(text)
    assert board.footprints[0].clearance_mm == 0.3
    assert [pad.clearance_mm for pad in board.pads] \
        == [0.3, 0.3]
    assert board.footprint_clearance_count == 1
    assert board.pad_clearance_count == 2
    findings = kicad.check_board(board)
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    assert abs(findings[0].detail["threshold"]
               - 0.3 * kicad.MIL_PER_MM) < 1e-6
    placement = scan["placements"][0]
    assert placement["footprint_clearance_mm"] == 0.3
    assert placement["pad_clearances_mm"] == [0.3]
    # 逐焊盘覆盖（含零声明）胜 footprint 默认：
    # 对侧封装无声明时阈值回落全局/覆盖值，
    # 边距 0.2mm 不报。
    for override in ("(clearance 0.1)", "(clearance 0)"):
        text = _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            "(clearance 0.3) "
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            + override + ")) "
            '(footprint "S" (layer "F.Cu") (at 1.2 0) '
            '(pad "1" smd rect (at 1.2 0) (size 1 1) '
            '(layers "F.Cu") (net 2 "VCC"))))')
        board, _scan = _vw_parse(text)
        assert kicad.check_board(board) == [], override
    # 畸形首声明不阻断后续合法；合法重复计
    # unknown；逐焊盘畸形/负值/多余 token 只
    # 计 unknown 并继承默认（畸形声明继承语义
    # pin，VX 交叉残留：畸形不产生有效值、也
    # 不阻断继承，只有合法声明才覆盖；余量同
    # 口径一并 pin）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        "(clearance bogus) (clearance 0.3) "
        "(clearance 0.3) (solder_mask_margin 0.05) "
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(clearance bogus) "
        "(solder_mask_margin bogus)) "
        '(pad "2" smd rect (at 5 0) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC") '
        "(clearance -0.1)) "
        '(pad "3" smd rect (at 10 0) (size 1 1) '
        '(layers "F.Cu") (net 2 "VCC") '
        "(clearance 0.2 extra))))")
    board, scan = _vw_parse(text)
    assert board.footprints[0].clearance_mm == 0.3
    assert board.footprint_clearance_unknown_count == 2
    assert [pad.clearance_mm for pad in board.pads] \
        == [0.3, 0.3, 0.3]
    assert board.pad_clearance_unknown_count == 3
    assert board.pad_clearance_count == 3
    assert board.pads[0].solder_mask_margin_mm == 0.05
    assert board.pad_margin_unknown_count == 1
    assert scan["footprint_clearance_unknown_count"] == 2
    assert scan["pad_clearance_unknown_count"] == 3
    # 零默认绑定计数在场、放置表显式零过滤不
    # 虚构键（VX 交叉残留：footprint 默认披露
    # 统一 is not None and != 0.0），焊盘继承
    # 零为有效值在场。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        "(clearance 0) (solder_mask_margin 0) "
        "(solder_paste_margin_ratio 0) "
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.footprint_clearance_count == 1
    assert board.pads[0].clearance_mm == 0.0
    assert board.pad_clearance_count == 1
    placement = scan["placements"][0]
    assert "footprint_clearance_mm" not in placement
    assert "footprint_solder_mask_margin_mm" \
        not in placement
    assert "footprint_solder_paste_margin_ratio" \
        not in placement
    assert "pad_clearances_mm" not in placement
    # 未声明：计数全零、scan 无键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.footprint_clearance_count == 0
    assert board.pad_clearance_count == 0
    assert "footprint_clearance_count" not in scan
    assert "footprint_clearance_mm" not in \
        scan["placements"][0]


def test_vy_board_edge_non_none_fill():
    # Round VY：板框 Edge.Cuts 段 fill 非 none
    # 完整性披露。合成证明改前整段忽略零信号
    # （切割轮廓与填充面口径含糊无从归因）。
    # 现 gr_*/fp_* 逐图元计 non_none_fill（段
    # 数无关），畸形/重复 fill 计
    # board_edge_unknown 首合法胜，段表轮廓判
    # 定不变；fill none/未声明不计，非
    # Edge.Cuts 图形不计。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 10 10) '
        '(stroke (width 0) (type default)) '
        '(fill solid) (layer "Edge.Cuts")) '
        '(gr_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10) (xy 20 10)) '
        '(stroke (width 0) (type default)) '
        '(fill solid) (layer "Edge.Cuts")) '
        '(gr_rect (start 40 0) (end 50 10) '
        '(fill none) (layer "Edge.Cuts")) '
        '(gr_rect (start 60 0) (end 70 10) '
        '(fill solid) (layer "F.SilkS")) '
        '(footprint "R" (layer "F.Cu") (at 90 0) '
        '(fp_rect (start -5 -5) (end 5 5) '
        '(stroke (width 0) (type default)) '
        '(fill solid) (layer "Edge.Cuts")) '
        '(pad "1" smd rect (at 90 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_non_none_fill_count == 3
    assert scan["board_edge_non_none_fill_count"] == 3
    assert len(board.board_edge_segments) == 16
    # 畸形 fill 逐项计 unknown 首合法胜：bogus
    # 后 solid 绑定计数；重复 none 首胜不计
    # non_none；缺值/多余 token 整项不绑定；
    # 三 rect 无 stroke 必备性另计三（Round
    # WW）、缺 uuid 另计三（Round XP），
    # unknown 共十。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 10 10) '
        '(fill bogus) (fill solid) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 20 0) (end 30 10) '
        '(fill none) (fill solid) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 40 0) (end 50 10) '
        '(fill) (fill solid extra) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_non_none_fill_count == 1
    assert board.board_edge_unknown_count == 10
    # stroke 跨形态优先级 pin（VX 交叉残留）：
    # stroke 内 width 先收集、直挂 width 后，
    # 与文档书写序无关——直挂在前 stroke 在后
    # 仍 stroke 形态胜、直挂计重复 unknown；
    # 两 rect 无 fill 必备性另计二（Round
    # WW）、缺 uuid 另计二（Round XP），
    # unknown 共六。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 10 10) '
        '(width 0.1) (stroke (width 0)) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 20 0) (end 30 10) '
        '(width 0) (stroke (width 0.1)) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_nonzero_stroke_count == 1
    assert board.board_edge_unknown_count == 6
    # 去重键舍入口径 pin（VX 交叉残留）：
    # round 半偶+浮点表示——端点偏移 5e-7mm
    # 归 0 格判重复，偏移 1.5e-6mm 归 2e-6
    # 格判异段、共线重叠兜底披露。
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.0000005 0) (end 10 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_duplicate_segment_count == 1
    text = _VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")) '
        '(gr_line (start 0.0000015 0) (end 10 0) '
        '(layer "Edge.Cuts")))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_duplicate_segment_count == 0
    assert board.board_edge_collinear_overlap_count == 1


def test_vy_trapezoid_rect_delta_unknown():
    # Round VY：trapezoid rect_delta 畸形计数。
    # 合成证明改前缺分量/非数/多余 token/重
    # 复静默回退矩形或首胜零信号，|dx| 超宽
    # 四边形自交亦静默。现逐项计
    # pad_rect_delta_unknown_count 首合法胜，
    # 超范围数值照常绑定产铜并计数披露，无合
    # 法声明回退矩形照常产铜。
    def board_with(delta_decl):
        text = _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd trapezoid (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND") ' + delta_decl + ")))")
        return _vw_parse(text)

    board, scan = board_with("(rect_delta bogus 0)")
    assert board.pad_rect_delta_unknown_count == 1
    assert board.pads[0].rect_delta is None
    assert len(board.to_check3_elements()) == 1
    assert scan["pad_rect_delta_unknown_count"] == 1
    board, _scan = board_with(
        "(rect_delta 0.2) (rect_delta 0.2 0 extra) "
        "(rect_delta 0.2 0) (rect_delta 0.4 0)")
    assert board.pad_rect_delta_unknown_count == 3
    assert board.pads[0].rect_delta == (0.2, 0.0)
    # 超范围照常绑定产铜（底边外扩舌形保留）
    # 并计数；边界 |dx|=宽合法零计数；负值
    # 合法零计数；未声明零计数。
    board, scan = board_with("(rect_delta 3 0)")
    # 超范围拆独立键（Round VZ，VY 交叉残
    # 留）：绑定成功不计 unknown。
    assert board.pad_rect_delta_unknown_count == 0
    assert board.pad_rect_delta_out_of_range_count == 1
    assert scan["pad_rect_delta_out_of_range_count"] == 1
    assert "pad_rect_delta_unknown_count" not in scan
    assert board.pads[0].rect_delta == (3.0, 0.0)
    points = board.to_check3_elements()[0].points
    assert min(x for x, _y in points) \
        < -19.0
    for decl, expect in (
            ("(rect_delta 1 0)", (1.0, 0.0)),
            ("(rect_delta -1 -1)", (-1.0, -1.0)),
            ("", None)):
        board, scan = board_with(decl)
        assert board.pad_rect_delta_unknown_count == 0
        assert board.pads[0].rect_delta == expect
        assert "pad_rect_delta_unknown_count" not in scan


def test_vz_pad_drill_oval_judgment():
    # Round VZ：pad drill oval 长圆孔尺寸解析
    # 判定披露。合成证明改前 (drill oval w h)
    # 整孔静默消失（drill=None），孔距/孔铜
    # 距/环宽判定全假绿，offset/重复/畸形亦
    # 静默。现胶囊入孔表精确判定、环宽逐轴
    # 判定，计数入披露键。
    head = _VW_HEAD + (
        "(setup (min_hole_to_hole 0.5) "
        "(min_hole_clearance 0.5) "
        "(min_annular_width 0.15)) ")
    text = head + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole oval (at 0 0) '
        '(size 2.0 1.0) (drill oval 1.6 0.6) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole circle (at 1.5 0) '
        '(size 1.0 1.0) (drill 0.6) '
        '(layers "*.Cu") (net 2 "VCC"))) '
        '(footprint "R" (layer "F.Cu") (at 10 0) '
        '(pad "1" thru_hole oval (at 10 0) '
        '(size 2.0 1.0) (drill oval 1.9 0.9) '
        '(layers "*.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pads[0].drill_oval == (1.6, 0.6)
    assert board.pads[0].drill is None
    assert board.pad_oval_drill_count == 2
    assert board.pad_drill_unknown_count == 0
    assert scan["pad_oval_drill_count"] == 2
    findings = kicad.check_board(board)
    kinds = [f.kind for f in findings]
    # oval 尖 x=0.8、圆孔边 1.2，孔边距 0.4mm。
    assert kinds.count("HOLE_TO_HOLE_VIOLATION") == 1
    hole = [f for f in findings
            if f.kind == "HOLE_TO_HOLE_VIOLATION"][0]
    assert abs(hole.detail["gap"]
               - 0.4 * kicad.MIL_PER_MM) < 0.01
    # 环宽逐轴：首 pad min(0.2, 0.2) 合格，
    # 次 pad min(0.05, 0.05) 违规一，detail
    # 带 drill_oval 双维。
    annular = [f for f in findings
               if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    assert len(annular) == 1, kinds
    assert abs(annular[0].detail["annular_width"]
               - 0.05 * kicad.MIL_PER_MM) < 0.01
    assert annular[0].detail["drill_oval"] == [
        round(1.9 * kicad.MIL_PER_MM, 3),
        round(0.9 * kicad.MIL_PER_MM, 3)]
    # 等值不报：oval 尖到圆孔边恰 0.5mm；
    # 纵向 oval（h>w）长轴随 y；旋转 90°
    # 长轴随转。异网铜距 oval 尖恰 0.5 不报。
    text = head + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole oval (at 0 0) '
        '(size 2.0 1.0) (drill oval 1.6 0.6) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole circle (at 1.6 0) '
        '(size 1.0 1.0) (drill 0.6) '
        '(layers "*.Cu") (net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert not [f for f in kicad.check_board(board)
                if f.kind == "HOLE_TO_HOLE_VIOLATION"]
    # offset 孔心偏移入判定：圆孔 offset 0.3
    # 后环宽 (1.0-0.6)/2-0.3=-0.1 违规；oval
    # offset 同账。畸形/重复/多余 token 逐项
    # 计数首合法胜，畸形首声明不阻断后续。
    text = head + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole circle (at 0 0) '
        '(size 1.0 1.0) (drill 0.6 (offset 0.3 0)) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole oval (at 5 0) '
        '(size 2.0 1.0) (drill oval bogus 0.6) '
        '(drill oval 1.6 0.6 (offset 0 0.1)) '
        '(drill 0.5) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "3" thru_hole circle (at 10 0) '
        '(size 1.0 1.0) (drill 0) (drill oval 0 0.6) '
        '(drill 0.6 extra) (drill square 0.6) '
        '(layers "*.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pads[0].drill == 0.6
    assert board.pads[0].drill_offset.x == 0.3
    assert board.pads[1].drill_oval == (1.6, 0.6)
    assert board.pads[1].drill_offset.y == 0.1
    assert board.pads[2].drill is None
    assert board.pads[2].drill_oval is None
    # pad2 畸形首声明 1 + 重复 1；pad3 零/零
    # 维/多余/未知形态 4。
    assert board.pad_drill_unknown_count == 6
    assert scan["pad_drill_unknown_count"] == 6
    annular = [f for f in kicad.check_board(board)
               if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    # pad1 offset 环宽 -0.1；pad2 逐轴
    # min(0.2, 0.2-0.1)=0.1 均违规。
    assert len(annular) == 2, [
        f.message for f in annular]


def test_vz_board_edge_unknown_subnodes():
    # Round VZ：板框 Edge.Cuts 图元未知子节
    # 点完整性披露。合成证明改前 (bogus 1)/
    # 重复 start/裸标量整段静默、unknown 为
    # 零，板框声明与绑定段表偏差无从归因。
    # 现逐项计 board_edge_unknown_count，段
    # 表绑定不变，合法附属零计数。
    rect = (
        '(gr_rect (start -5 -5) (end 20 5) '
        '(stroke (width 0) (type solid)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "u1")) ')
    board, scan = _vw_parse(_VW_HEAD + rect + ")")
    assert board.board_edge_unknown_count == 0
    assert len(board.board_edge_segments) == 4
    assert "board_edge_unknown_count" not in scan
    bad = (
        '(gr_rect (start -5 -5) (end 20 5) '
        '(layer "Edge.Cuts") (bogus 1) '
        '(start -5 -5) stray '
        '(stroke (width 0) (bogus x) (type solid) '
        '(type dashed) loose) '
        '(uuid "u1") (uuid "u2")) ')
    board, scan = _vw_parse(_VW_HEAD + bad + ")")
    # bogus 子节点/重复 start/裸标量/stroke
    # 内 bogus/重复 type/stroke 内裸标量/重复
    # uuid 七项，另 rect 无 fill 必备性一
    # （Round WW），共八，段表照常四段。
    # YF 更新：重复 type dashed 枚举外一
    # 与重复一叠加，期望 8→9。
    assert board.board_edge_unknown_count == 9
    assert scan["board_edge_unknown_count"] == 9
    assert len(board.board_edge_segments) == 4
    # fp_* 同口径；非 Edge.Cuts 图形未知子节
    # 点不计数；layer 多余 token 计数。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts") (bogus 1)) '
        '(fp_line (start 0 1) (end 10 1) '
        '(layer "F.SilkS") (bogus 1))) '
        '(gr_line (start 0 2) (end 10 2) '
        '(layer "Edge.Cuts" extra)))')
    board, _scan = _vw_parse(text)
    # bogus 一 + layer 多余一 + 两 line 无
    # stroke 必备性二（Round WW）、缺 uuid
    # 二（Round XP），共六。
    assert board.board_edge_unknown_count == 6
    assert len(board.board_edge_segments) == 2
    # gr_poly 重复 pts 计数首 pts 绑定；重复
    # layer/fill/width 既有计数不叠加。
    text = _VW_HEAD + (
        '(gr_poly (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10)) (pts (xy 0 0) (xy 1 0) '
        '(xy 1 1)) (layer "Edge.Cuts") '
        '(layer "Edge.Cuts") (fill none) '
        '(fill solid) (width 0) (width 0.1)))')
    board, _scan = _vw_parse(text)
    # 重复 pts 1 + 重复 layer 1 + 重复 fill 1
    # + 重复 width 1 + 缺 uuid 1（XP），非
    # none fill 首合法 none 不计、非零
    # stroke 首合法 0 不计。
    assert board.board_edge_unknown_count == 5
    assert board.board_edge_non_none_fill_count == 0
    assert board.board_edge_nonzero_stroke_count == 0
    assert len(board.board_edge_segments) == 3


def test_vz_vy_cross_residuals():
    # Round VZ（VY 交叉验证窄残留四项）：
    # fill 合法值集扩 hatch/outline/background
    # 入 non-none 披露；rect_delta 超范围拆
    # 独立计数键（见 VY 测试更新断言）；
    # pad_clearance_count 含继承口径 pin；
    # footprint 负 clearance 专项断言。
    # fill 三合法形态逐图元入 non-none；rect
    # 无 stroke 必备性计一（Round WW）、缺
    # uuid 计一（Round XP）；未知值照计
    # unknown 不入。
    for value in ("hatch", "outline", "background",
                  "solid"):
        text = _VW_HEAD + (
            '(gr_rect (start 0 0) (end 10 10) '
            f'(layer "Edge.Cuts") (fill {value})))')
        board, scan = _vw_parse(text)
        assert board.board_edge_non_none_fill_count \
            == 1, value
        assert board.board_edge_unknown_count == 2, \
            value
        assert scan[
            "board_edge_non_none_fill_count"] == 1
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 10 10) '
        '(layer "Edge.Cuts") (fill bogus)))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_non_none_fill_count == 0
    # fill bogus 一 + rect 无 stroke 一 + 缺
    # uuid 一（XP），共三。
    assert board.board_edge_unknown_count == 3
    # pad_clearance_count 含继承：footprint
    # 默认 0.3、两焊盘无逐焊盘声明，计数为
    # 二（有效值在场）非声明数零；一焊盘零
    # 声明覆盖仍计入。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance 0.3) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 5 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(clearance 0))))')
    board, scan = _vw_parse(text)
    assert board.footprint_clearance_count == 1
    assert board.pad_clearance_count == 2
    assert scan["pad_clearance_count"] == 2
    assert board.pads[0].clearance_mm == 0.3
    assert board.pads[1].clearance_mm == 0.0
    # footprint 负 clearance：畸形计 unknown
    # 不绑定、焊盘不继承负值；后续合法默认
    # 照常绑定（畸形首声明不阻断）。逐焊盘
    # 负值同口径计 pad unknown 后继承默认。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance -0.1) (clearance 0.3) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 5 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(clearance -0.2))))')
    board, scan = _vw_parse(text)
    assert board.footprint_clearance_unknown_count == 1
    assert board.footprint_clearance_count == 1
    assert board.pad_clearance_unknown_count == 1
    assert board.pads[0].clearance_mm == 0.3
    assert board.pads[1].clearance_mm == 0.3
    assert scan["footprint_clearance_unknown_count"] \
        == 1
    # 只有负默认无合法：不绑定、计数零、焊
    # 盘有效值缺失不虚构。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance -0.1) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.footprint_clearance_count == 0
    assert board.footprint_clearance_unknown_count == 1
    assert board.pad_clearance_count == 0
    assert board.pads[0].clearance_mm is None
    assert "pad_clearance_count" not in scan


def test_wa_via_drill_arbitration():
    # Round WA：via drill 声明仲裁。合成证明
    # 改前重复异值静默首胜、畸形首声明阻断
    # 后续合法整孔消失（声明环宽/孔距下假
    # 绿）、多余 token/offset/未知子节点整段
    # 忽略。现文档序首合法胜逐项计数，offset
    # 只披露不猜孔位，显式零钻孔合法绑定。
    head = _VW_HEAD + (
        "(setup (min_hole_to_hole 0.5) "
        "(min_annular_width 0.15)) ")
    # 畸形首声明不阻断：drill 0.5 环宽 0.05
    # 违规照报；两 via 孔边距 0.3 孔距违规。
    text = head + (
        '(via (at 0 0) (size 0.6) (drill bogus) '
        '(drill 0.5) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND")) '
        '(via (at 0.8 0) (size 0.6) (drill 0.5) '
        '(layers "F.Cu" "B.Cu") (net 1 "GND")))')
    board, scan = _vw_parse(text)
    assert [v.drill_mm for v in board.vias] == [0.5, 0.5]
    assert board.via_drill_unknown_count == 1
    assert scan["via_drill_unknown_count"] == 1
    kinds = [f.kind for f in kicad.check_board(board)]
    assert kinds.count("HOLE_TO_HOLE_VIOLATION") == 1
    assert kinds.count("ANNULAR_WIDTH_VIOLATION") == 2
    # 重复/多余/offset/未知子节点/oval/缺值/
    # 负值逐项计数；多余 token 声明不绑、后
    # 续合法照绑；offset 计数但值照绑中心。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6) (drill 0.2) '
        '(drill 0.5) (layers "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6) (drill 0.3 extra) '
        '(drill 0.4) (layers "F.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6) '
        '(drill 0.3 (offset 0.1 0)) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 15 0) (size 0.6) '
        '(drill 0.3 (bogus 1)) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 20 0) (size 0.6) (drill oval 0.4 0.2) '
        '(drill) (drill -0.3) (drill 0.35) '
        '(layers "F.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert [v.drill_mm for v in board.vias] == [
        0.2, 0.4, 0.3, 0.3, 0.35]
    # 重复 1 + 多余 token 1 + offset 1 + 未知
    # 子节点 1 + oval 两多余标量 2 + 缺值 1
    # + 负值 1。
    assert board.via_drill_unknown_count == 8
    assert scan["via_drill_unknown_count"] == 8
    # 旧式 (size d d2) 第二值同账：合法绑定
    # 零计数；与 drill 节点并存文档序首胜、
    # 后声明计重复；畸形第二值不阻断 drill
    # 节点；size 多余 token 计数；显式零钻
    # 孔合法绑定 0.0 零计数（UT 口径）。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6 0.3) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6 0.2) (drill 0.5) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6 bogus) (drill 0.3) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 15 0) (size 0.6 0.3 extra) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 20 0) (size 0.8) (drill 0) '
        '(layers "F.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert [v.drill_mm for v in board.vias] == [
        0.3, 0.2, 0.3, 0.3, 0.0]
    assert board.via_drill_unknown_count == 3
    assert scan["via_drill_unknown_count"] == 3
    # 合法单声明零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6) (drill 0.3) '
        '(layers "F.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert board.vias[0].drill_mm == 0.3
    assert board.via_drill_unknown_count == 0
    assert "via_drill_unknown_count" not in scan


def test_wa_board_edge_annotation_unknown_subnodes():
    # Round WA：板框 Edge.Cuts gr_text/fp_text/
    # dimension 未知子节点完整性披露。合成证
    # 明改前只计标注条数、未知子节点/裸标量/
    # 重复附属整段静默 unknown 为零。现逐项
    # 计 board_edge_unknown_count，条数不变，
    # 合法附属（含 effects/format/style 内合
    # 法集）零计数，非 Edge.Cuts 不计数。
    text = _VW_HEAD + (
        '(gr_text "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
        '(justify left) (hide no)) (render_cache "T" 0)) '
        '(dimension (type aligned) '
        '(layer "Edge.Cuts") (uuid "d-wa") '
        '(pts (xy 0 0) (xy 10 0)) (height 2) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text user "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 未知子节点/裸标量/重复 at/layer 逐项
    # 计数；dimension 重复 type/pts 与嵌套
    # gr_text 未知子节点同账；fp_text 同口径。
    text = _VW_HEAD + (
        '(gr_text "EDGE" (uuid "t-xn") (at 0 0) (at 1 1) '
        '(layer "Edge.Cuts") (layer "Edge.Cuts") '
        '(bogus 1) stray '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (bogus x))) '
        '(dimension (type aligned) (height 2) '
        '(type orthogonal) (layer "Edge.Cuts") '
        '(uuid "d-wa") '
        '(pts (xy 0 0)) (pts (xy 1 1)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "Edge.Cuts") (bogus 1) (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(format (units 2) (bogus x)) extra) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text user "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (bogus 1) stray)))')
    board, scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_dimension_count == 1
    # gr_text 重复 at/layer + bogus + 裸标量 +
    # effects 内 bogus 共 5；dimension 重复
    # type/pts + 嵌套 bogus + format 内 bogus
    # + 裸标量共 5，缺 style 另计一（WM），
    # aligned 首 pts 仅一合法点点不足另计一
    # （WP）；fp_text bogus + 裸标量 2、缺
    # effects 另计一（WT 必备性）；format 缺
    # prefix/suffix/suppress_zeroes 另计三
    # （XK 必备性），units_format/
    # precision 另计二（XL 必备性）；顶层
    # gr_text/fp_text 缺 render_cache 另
    # 计二（XQ 必备性）；顶层 gr_text
    # effects 缺 hide 另计一（XU 必备
    # 性，22→23）。
    assert board.board_edge_unknown_count == 23
    assert scan["board_edge_unknown_count"] == 23
    # gr_text 文本缺失计一、缺 effects/
    # render_cache 另计二（WT/XQ 必备
    # 性）；非 Edge.Cuts 标注未知
    # 子节点不计数、条数不计。
    text = _VW_HEAD + (
        '(gr_text (uuid "t-xn") (at 0 0) (layer "Edge.Cuts")) '
        '(gr_text "X" (uuid "t-xn") (at 0 0) (layer "F.SilkS") '
        '(bogus 1)) '
        '(dimension (type aligned) '
        '(layer "F.SilkS") (bogus 1)))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 1
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 3


def test_wa_vz_cross_residuals():
    # Round WA（VZ 交叉验证窄残留三项）：
    # (layer) 空值计 unknown；畸形 offset 连
    # 坐口径明示（整条 drill 不绑定、后续合
    # 法照绑）；oval 环宽 detail 逐轴披露
    # diameter/drill（diameter_oval 与
    # annular_width_axes 可复算）。
    # layer 空值：图形图元与标注同口径，缺
    # 值/空串各计一，段表/条数不变；合法
    # layer 零计数（见 VZ/WA 前测）。
    text = _VW_HEAD + (
        '(gr_rect (start 0 0) (end 10 10) '
        '(layer "Edge.Cuts") (layer) (layer "")) '
        '(gr_text "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (layer "  ")))')
    board, scan = _vw_parse(text)
    assert len(board.board_edge_segments) == 4
    assert board.board_edge_text_count == 1
    # gr_rect 重复 layer 两节点计二 + 空值两
    # 项计二、无 stroke/fill 另计二（WW）、
    # 缺 uuid 另计一（XP）；gr_text 重复
    # layer 计一 + 空白值计一、缺 effects
    # 另计一（WT）、缺 render_cache 另
    # 计一（XQ），共十一。
    assert board.board_edge_unknown_count == 11
    assert scan["board_edge_unknown_count"] == 11
    # 畸形 offset 连坐：尺寸合法亦整条不绑
    # 定（孔位不猜中心），计数披露；后续合
    # 法 drill 照常绑定。重复 offset/未知子
    # 节点同连坐口径。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole circle (at 0 0) '
        '(size 1.0 1.0) (drill 0.6 (offset bogus 0)) '
        '(drill 0.5) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "2" thru_hole circle (at 5 0) '
        '(size 1.0 1.0) '
        '(drill 0.6 (offset 0.1 0) (offset 0 0.1)) '
        '(layers "*.Cu") (net 1 "GND")) '
        '(pad "3" thru_hole circle (at 10 0) '
        '(size 1.0 1.0) (drill 0.6 (bogus 1)) '
        '(layers "*.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pads[0].drill == 0.5
    assert board.pads[0].drill_offset is None
    assert board.pads[1].drill is None
    assert board.pads[2].drill is None
    assert board.pad_drill_unknown_count == 3
    assert scan["pad_drill_unknown_count"] == 3
    # oval detail 逐轴：size 2.0x1.0、oval
    # 1.9x0.9、offset (0.1, 0) 逐轴环宽
    # x (2.0-1.9)/2-0.1=-0.05、y 0.05，detail
    # diameter_oval/drill_oval/axes/offset
    # 逐值可复算 annular_width 为小者。
    head = _VW_HEAD + (
        "(setup (min_annular_width 0.15)) ")
    text = head + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole oval (at 0 0) '
        '(size 2.0 1.0) '
        '(drill oval 1.9 0.9 (offset 0.1 0)) '
        '(layers "*.Cu") (net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    annular = [f for f in kicad.check_board(board)
               if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    assert len(annular) == 1
    detail = annular[0].detail
    mil = kicad.MIL_PER_MM
    assert detail["diameter_oval"] == [
        round(2.0 * mil, 3), round(1.0 * mil, 3)]
    assert detail["drill_oval"] == [
        round(1.9 * mil, 3), round(0.9 * mil, 3)]
    assert detail["annular_width_axes"] == [
        round(-0.05 * mil, 3), round(0.05 * mil, 3)]
    assert detail["annular_width"] == round(
        -0.05 * mil, 3)
    assert detail["drill_offset"] == [
        round(0.1 * mil, 3), 0.0]


def test_wb_via_layers_arbitration():
    # Round WB：via layers 声明仲裁。合成证明
    # 改前只取首节点、空/未知/非铜/畸形 token
    # 全静默回退全铜层判定零信号。现首合法节
    # 点胜逐项计 via_layers_unknown_count，无
    # 合法层名回退全铜口径不变，缺节点旧式通
    # 孔不计数。
    head = _VW_HEAD.replace(
        '(44 "Edge.Cuts" user)',
        '(44 "Edge.Cuts" user) (37 "F.SilkS" user)')
    # 合法双层/通配/缺节点零计数、scan 不虚
    # 构键；层序原样保留。
    text = head + (
        '(via (at 0 0) (size 0.6) (drill 0.3) '
        '(layers "B.Cu" "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6) (drill 0.3) '
        '(layers "*.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6) (drill 0.3) '
        '(net 1)))')
    board, scan = _vw_parse(text)
    assert [v.layer_names for v in board.vias] == [
        ("B.Cu", "F.Cu"), ("*.Cu",), ()]
    assert [v.copper_layer_ids for v in board.vias] \
        == [(31, 0), (0, 31), (0, 31)]
    assert board.via_layers_unknown_count == 0
    assert "via_layers_unknown_count" not in scan
    # 畸形首节点不阻断后续合法；重复节点计一
    # 首合法胜；空节点计一后续合法照绑。
    text = head + (
        '(via (at 0 0) (size 0.6) (drill 0.3) '
        '(layers "X.Cu") (layers "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6) (drill 0.3) '
        '(layers "F.Cu") (layers "B.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6) (drill 0.3) '
        '(layers) (layers "B.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert [v.copper_layer_ids for v in board.vias] \
        == [(0,), (0,), (31,)]
    assert board.via_layers_unknown_count == 3
    assert scan["via_layers_unknown_count"] == 3
    # 无合法层名回退全铜+计数：未知层/非铜层
    # /列表 token/数值 token/空串各计一；部
    # 分合法只绑合法层不扩全铜；重复层名计
    # 一去重；空白层名去空白绑定计一；通配
    # 并具名层具名计冗余只绑通配。
    text = head + (
        '(via (at 0 0) (size 0.6) (drill 0.3) '
        '(layers "X.Cu" "Edge.Cuts" ("F.Cu") 31 "") '
        '(net 1)) '
        '(via (at 5 0) (size 0.6) (drill 0.3) '
        '(layers "F.Cu" "X.Cu" "F.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6) (drill 0.3) '
        '(layers " F.Cu ") (net 1)) '
        '(via (at 15 0) (size 0.6) (drill 0.3) '
        '(layers "*.Cu" "F.Cu" "B.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert [v.layer_names for v in board.vias] == [
        (), ("F.Cu",), ("F.Cu",), ("*.Cu",)]
    assert [v.copper_layer_ids for v in board.vias] \
        == [(0, 31), (0,), (0,), (0, 31)]
    # 首 via 五畸形 token + 次 via 未知/重复
    # 二 + 空白一 + 通配冗余二。
    assert board.via_layers_unknown_count == 10
    assert scan["via_layers_unknown_count"] == 10


def test_wb_board_edge_effects_internal():
    # Round WB：板框标注 effects/font/justify
    # 内部畸形完整性披露。合成证明改前 WA 只
    # 核子节点名，font 内部与 justify token
    # 整段静默零计数。现逐项计
    # board_edge_unknown_count，条数不变，合
    # 法全形态零计数，非 Edge.Cuts 不计数。
    head = _VW_HEAD
    # 合法全形态：face/size/thickness/bold/
    # italic/line_spacing/color + justify 三
    # token + hide yes，dimension 嵌套同口径。
    text = head + (
        '(gr_text "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") '
        '(size 1 1) (thickness 0.15) (bold yes) '
        '(italic no) (line_spacing 1.0) '
        '(color 0 0 0 0)) '
        '(justify left top mirror) (hide yes)) '
        '(render_cache "T" 0)) '
        '(dimension (type aligned) (height 2) '
        '(layer "Edge.Cuts") (uuid "d-wb") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
        '(justify right bottom) (hide no)) (render_cache "T" 0)) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text user "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) '
        '(thickness 0) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # font 内部畸形逐项：未知子节点/数值槽畸
    # 形缺失多余/裸标量/重复声明；justify 未
    # 知/重复/列表 token；hide 畸形值+多余。
    text = head + (
        '(gr_text "EDGE" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (bogus 1) (size x y) stray '
        '(size 1) (thickness -1) (bold maybe)) '
        '(justify bogus left left (top)) '
        '(hide maybe extra))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_text_count == 1
    # font：bogus 一 + size 双畸形槽二 + 裸标
    # 量一 + 重复 size 一 + 缺槽一 + thickness
    # 负一 + bold 畸形一 + 缺 face 一
    # （XR）+ 缺 italic/line_spacing/color
    # 三（XT）共十二；justify 未知/重复/列表
    # 三；hide 畸形+多余二；缺
    # render_cache 一（XQ）。
    assert board.board_edge_unknown_count == 18
    assert scan["board_edge_unknown_count"] == 18
    # 空 effects/font/justify 各计一；justify
    # 对向并存逐项计；size 多余槽计一；重复
    # font/justify 声明计一且内部照核。
    text = head + (
        '(gr_text "A" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (effects)) '
        '(gr_text "B" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font) (justify))) '
        '(gr_text "C" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects stray (font (face "KiCad Font") (size 1 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
        '(justify left right top bottom))) '
        '(gr_text "D" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
        '(font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) '
        '(justify top))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 4
    # A 空 effects 一；B 空 font/justify 二；
    # C 裸标量一 + size 多余一 + 对向二共四；
    # D 重复 font/justify 二；四标注各缺
    # render_cache 计四（XQ）；B/C/D 缺
    # hide 各一（XU，13→16）。
    assert board.board_edge_unknown_count == 16
    # 非 Edge.Cuts 标注 effects 内部畸形不计
    # 数、条数不计。
    text = head + (
        '(gr_text "X" (uuid "t-xn") (at 0 0) (layer "F.SilkS") '
        '(effects (font (bogus 1)) '
        '(justify bogus))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 0
    assert board.board_edge_unknown_count == 0


def test_wb_wa_cross_residuals():
    # Round WB（WA 交叉验证窄残留四项）：重复
    # drill/size 声明内部逐项计数；重复 size
    # 无第二值计一；dimension 内嵌 gr_text 非
    # Edge.Cuts layer 判断；diameter_oval 逐
    # 轴跨层包络口径明示。
    # 重复声明内部：重复计一，内部多余 token/
    # 未知子节点/畸形值同首声明口径另行逐项
    # 计，绑定值不变。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6) (drill 0.2) '
        '(drill bogus extra (bogus 1)) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6) (drill 0.2) '
        '(drill) (layers "F.Cu") (net 1)) '
        '(via (at 10 0) (size 0.6) (drill 0.2) '
        '(drill -0.3) (layers "F.Cu") (net 1)) '
        '(via (at 15 0) (size 0.6 0.2) (size 0.7) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 20 0) (size 0.6 0.2) '
        '(size 0.7 bogus extra (x)) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 25 0) (drill 0.2) '
        '(size 0.6 bogus extra) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 30 0) (size 0.6) (drill 0.2) '
        '(drill 0.5) (layers "F.Cu") (net 1)) '
        '(via (at 35 0) (size 0.6 0.2) '
        '(size 0.7 0.3) (layers "F.Cu") (net 1)))')
    board, scan = _vw_parse(text)
    assert [v.drill_mm for v in board.vias] == \
        [0.2] * 8
    # 逐 via：重复 drill 内部未知子节点+多余
    # 标量共三（含重复一）；空重复 drill 二；
    # 畸形重复 drill 二；重复 size 无第二值
    # 一；重复 size 多余二 token+第二值畸形
    # 共四（含重复一）；首 size 第二值重复与
    # 畸形分账+多余 token 共三；干净重复
    # drill/size 各一。
    assert board.via_drill_unknown_count == 17
    assert scan["via_drill_unknown_count"] == 17
    # dimension 内嵌 gr_text layer 判断：显式
    # 非 Edge.Cuts 整段不入板框账；无 layer
    # 继承照核；空 layer 继承照核且空值计
    # 数；Edge.Cuts 照核。dimension 条数不变。
    text = _VW_HEAD + (
        '(dimension (type aligned) (height 2) '
        '(layer "Edge.Cuts") (uuid "d-wb") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "F.SilkS") (bogus 1) '
        '(effects (font (bogus 1))))) '
        '(dimension (type aligned) (height 2) '
        '(layer "Edge.Cuts") (uuid "d-wb") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) (bogus 1) (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))) '
        '(dimension (type aligned) (height 2) '
        '(layer "Edge.Cuts") (uuid "d-wb") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) (layer) '
        '(bogus 1) (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))) '
        '(dimension (type aligned) (height 2) '
        '(layer "Edge.Cuts") (uuid "d-wb") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "Edge.Cuts") (bogus 1) (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 4
    # 非 Edge.Cuts 嵌套零 + 无 layer bogus 一
    # + 空 layer 与 bogus 二 + Edge.Cuts
    # bogus 一；四 dimension 各缺 format/
    # style 二另计八（WM）。
    assert board.board_edge_unknown_count == 12
    assert scan["board_edge_unknown_count"] == 12
    # diameter_oval 跨层包络：本体 2.0x1.0、
    # F.Cu padstack 1.8x1.2、B.Cu 2.2x0.9，
    # 逐轴最小 1.8/0.9 来自不同层，不对应任
    # 一单层尺寸；逐轴环宽由包络精确复算。
    head = _VW_HEAD + (
        "(setup (min_annular_width 0.15)) ")
    text = head + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" thru_hole oval (at 0 0) '
        '(size 2.0 1.0) (drill oval 1.7 0.8) '
        '(layers "*.Cu") (net 1 "GND") '
        '(padstack (layer "F.Cu" (shape oval) '
        '(size 1.8 1.2)) '
        '(layer "B.Cu" (shape oval) '
        '(size 2.2 0.9))))))')
    board, _scan = _vw_parse(text)
    annular = [f for f in kicad.check_board(board)
               if f.kind == "ANNULAR_WIDTH_VIOLATION"]
    assert len(annular) == 1
    detail = annular[0].detail
    mil = kicad.MIL_PER_MM
    assert detail["diameter_oval"] == [
        round(1.8 * mil, 3), round(0.9 * mil, 3)]
    assert detail["drill_oval"] == [
        round(1.7 * mil, 3), round(0.8 * mil, 3)]
    assert detail["annular_width_axes"] == [
        round(0.05 * mil, 3), round(0.05 * mil, 3)]
    envelope_mm = tuple(
        round(value / mil, 3)
        for value in detail["diameter_oval"])
    assert envelope_mm not in (
        (2.0, 1.0), (1.8, 1.2), (2.2, 0.9))


def test_wc_pad_layers_arbitration():
    # Round WC：pad layers 声明仲裁。合成证明
    # 改前只取首节点，空节点阻断后续合法整焊
    # 盘消失，未知/非铜-only/空白/畸形 token
    # 静默丢铜或回退全铜零信号。现首合法节点
    # 胜逐项计 pad_layers_unknown_count，已知
    # 非铜层为合法声明不计数。
    head = _VW_HEAD.replace(
        '(44 "Edge.Cuts" user)',
        '(35 "F.Mask" user) (39 "F.Paste" user) '
        '(44 "Edge.Cuts" user)')

    def fp(pads):
        return head + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            + pads + '))')

    # 合法 smd 非铜层/th 通配/缺节点 th 零计
    # 数、scan 不虚构键，层名表原样保留。
    text = fp(
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu" "F.Paste" "F.Mask") '
        '(net 1 "GND")) '
        '(pad "2" thru_hole circle (at 5 0) '
        '(size 1 1) (drill 0.4) '
        '(layers "*.Cu" "*.Mask") (net 1 "GND")) '
        '(pad "3" thru_hole circle (at 10 0) '
        '(size 1 1) (drill 0.4) (net 1 "GND"))')
    board, scan = _vw_parse(text)
    assert [p.layer_names for p in board.pads] == [
        ("F.Cu", "F.Paste", "F.Mask"),
        ("*.Cu", "*.Mask"), ()]
    assert [p.copper_layer_ids for p in board.pads] \
        == [(0,), (0, 31), (0, 31)]
    assert board.pad_layers_unknown_count == 0
    assert "pad_layers_unknown_count" not in scan
    # 重复节点计一首合法胜；空/无铜首节点不
    # 阻断后续合法；未知-only/mask-only smd
    # 丢铜计数，mask-only th 回退全铜计数。
    text = fp(
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (layers "B.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at 5 0) (size 1 1) '
        '(layers) (layers "B.Cu") (net 1 "GND")) '
        '(pad "3" smd rect (at 10 0) (size 1 1) '
        '(layers "F.Mask") (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "4" smd rect (at 15 0) (size 1 1) '
        '(layers "X.Cu") (net 1 "GND")) '
        '(pad "5" smd rect (at 20 0) (size 1 1) '
        '(layers "F.Mask") (net 1 "GND")) '
        '(pad "6" thru_hole circle (at 25 0) '
        '(size 1 1) (drill 0.4) '
        '(layers "F.Mask") (net 1 "GND"))')
    board, scan = _vw_parse(text)
    assert [p.copper_layer_ids for p in board.pads] \
        == [(0,), (31,), (0,), (0, 31)]
    assert board.pad_layers_unknown_count == 6
    assert scan["pad_layers_unknown_count"] == 6
    # 部分未知/重复层名逐项计只绑合法；空白
    # 去空白绑定计一；列表/数值/坏通配 token
    # 各计一；通配并具名铜层具名计冗余非铜
    # 保留；非 th 缺节点计一；声明铜层不在
    # 板层表计一丢铜。
    text = fp(
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu" "X.Cu" "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at 5 0) (size 1 1) '
        '(layers " F.Cu ") (net 1 "GND")) '
        '(pad "3" smd rect (at 10 0) (size 1 1) '
        '(layers ("F.Cu") 0 "*.Bogus") '
        '(net 1 "GND")) '
        '(pad "4" thru_hole circle (at 15 0) '
        '(size 1 1) (drill 0.4) '
        '(layers "*.Cu" "F.Cu" "*.Mask") '
        '(net 1 "GND")) '
        '(pad "5" smd rect (at 20 0) (size 1 1) '
        '(net 1 "GND")) '
        '(pad "6" smd rect (at 25 0) (size 1 1) '
        '(layers "In1.Cu") (net 1 "GND"))')
    board, scan = _vw_parse(text)
    assert [p.layer_names for p in board.pads] == [
        ("F.Cu",), ("F.Cu",), ("*.Cu", "*.Mask")]
    # pad1 未知+重复二，pad2 空白一，pad3 三
    # 畸形 token，pad4 冗余一，pad5 缺节点一，
    # pad6 铜层不在表一。
    assert board.pad_layers_unknown_count == 9
    assert scan["pad_layers_unknown_count"] == 9


def test_wc_board_edge_dimension_format_style():
    # Round WC：板框 dimension format/style 内
    # 部畸形披露。合成证明改前只核子节点名，
    # 畸形值/空节点/多余槽静默，合法
    # override_value 反被误计。现逐项计
    # board_edge_unknown_count，条数不变。
    head = _VW_HEAD

    def dim(inner, layer="Edge.Cuts"):
        return head + (
            '(dimension (type aligned) (height 2) '
            f'(layer "{layer}") (uuid "d-wc") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            + inner + ')')

    # 合法全形态含 override_value 零计数。
    text = dim(
        '(format (prefix "P") (suffix "S") '
        '(units 3) (units_format 1) (precision 4) '
        '(override_value "10mm") '
        '(suppress_zeroes yes) '
        '(keep_text_aligned no)) '
        '(style (thickness 0.12) '
        '(arrow_length 1.27) '
        '(text_position_mode 0) '
        '(arrow_direction outward) '
        '(extension_height 0.58) '
        '(extension_offset 0.5) '
        '(keep_text_aligned yes)))')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 畸形值逐项：units 非数/precision 负/
    # suppress_zeroes 非 yes-no/裸标量，style
    # thickness 负/arrow_direction 未知/
    # text_position_mode 非数。
    text = dim(
        '(format (units bogus) (precision -1) '
        '(suppress_zeroes maybe) stray) '
        '(style (thickness -1) '
        '(arrow_direction sideways) '
        '(text_position_mode x)))')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    # XI：style 缺 arrow_length/
    # keep_text_aligned 另计二，7→9；
    # XJ：缺 extension 两槽另计二，
    # 9→11；XK：format 缺 prefix/
    # suffix 另计二，11→13；XL：缺
    # units_format 另计一，13→14。
    assert board.board_edge_unknown_count == 14
    assert scan["board_edge_unknown_count"] == 14
    # 空 format/style 各计一；重复内项计一且
    # 内部照核；多余槽逐个计；缺槽计一；
    # 未知内项计一。
    text = dim('(format) (style))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 2
    text = dim(
        '(format (units 3) (units bogus) '
        '(prefix "a" "b") (suffix) (bogus 1)) '
        '(style (thickness 0.1 0.2) (arrow_direction inward) (text_position_mode 0)))')
    board, _scan = _vw_parse(text)
    # 重复 units 一 + 畸形值一 + prefix 多余
    # 一 + suffix 缺槽一 + 未知一 + thickness
    # 多余一；XI style 缺 arrow_length/
    # keep_text_aligned 另计二，6→8；XJ 缺
    # extension 两槽另计二，8→10；XK
    # format 缺 suppress_zeroes 另计
    # 一，10→11；XL：缺 units_format/
    # precision 另计二，11→13。
    assert board.board_edge_unknown_count == 13
    # 非 Edge.Cuts dimension 内部畸形不计数。
    text = dim(
        '(format (units bogus)) (style))',
        layer="F.SilkS")
    board, _scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wc_wb_cross_residuals():
    # Round WC（WB 交叉验证窄残留四项）：重复
    # layers 节点内部畸形逐项计数（via/pad 同
    # 口径）；dimension 内嵌 gr_text layer 全
    # token 遍历、非字符串计 unknown；font
    # size 零值计 unknown 口径；重复 size 列
    # 表 token 分账。
    # via/pad 重复 layers 内部：节点计一，未
    # 知/重复/空白另行逐项计，绑定不变。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6) (drill 0.3) '
        '(layers "F.Cu") '
        '(layers "X.Cu" "B.Cu" "B.Cu" " F.Cu") '
        '(net 1)) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") '
        '(layers "X.Cu" "F.Mask" "F.Mask") '
        '(net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert board.vias[0].layer_names == ("F.Cu",)
    assert board.via_layers_unknown_count == 4
    assert board.pads[0].layer_names == ("F.Cu",)
    assert board.pad_layers_unknown_count == 3
    # dimension 内嵌 gr_text layer 全 token：
    # 多余 token 里 Edge.Cuts 照核（多余计
    # 一）；非 Edge.Cuts 带非字符串 token 整
    # 段跳过但非字符串计一；只有非字符串
    # token 继承照核计一。
    def dim(gr_text):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            '(layer "Edge.Cuts") (uuid "d-wc") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            + gr_text + '))')

    text = dim(
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "F.SilkS" "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 1
    text = dim(
        '(gr_text "10" (uuid "t-xn") (at 5 2) '
        '(layer "F.SilkS" 44) (bogus 1))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 1
    text = dim('(gr_text "10" (uuid "t-xn") (at 5 2) (layer 44) (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 1
    # font size 零值计 unknown（双正数口径），
    # thickness 零合法不计。
    text = _VW_HEAD + (
        '(gr_text "A" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 0 1) '
        '(thickness 0) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(gr_text "B" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 0) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 2
    # 重复 size 列表 token 分账：占第二值槽
    # 按第二值畸形计一，第二值之后按多余
    # token 计一，重复节点各计一。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.6) (drill 0.2) '
        '(size 0.7 (bogus 1)) '
        '(layers "F.Cu") (net 1)) '
        '(via (at 5 0) (size 0.6 0.2) '
        '(size 0.7 0.3 (bogus 1)) '
        '(layers "F.Cu") (net 1)))')
    board, _scan = _vw_parse(text)
    assert [v.drill_mm for v in board.vias] == [0.2, 0.2]
    assert board.via_drill_unknown_count == 4


def test_wd_footprint_layer_arbitration():
    # Round WD：footprint layer 声明仲裁。合
    # 成证明改前只取首节点原样 str() 绑定：
    # 重复静默、空首节点阻断后续合法、空白
    # " B.Cu " 不判镜像、未知/非铜照绑、数
    # 值强转、多余/缺节点零信号。现首合法
    # 铜层名胜逐项计
    # footprint_layer_unknown_count。
    # 合法 B.Cu/In1.Cu 零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "B.Cu") (at 0 0)) '
        '(footprint "R" (layer "In1.Cu") (at 5 0)))')
    board, scan = _vw_parse(text)
    assert [f.layer for f in board.footprints] == [
        "B.Cu", "In1.Cu"]
    assert [f.mirrored for f in board.footprints] \
        == [True, False]
    assert board.footprint_layer_unknown_count == 0
    assert "footprint_layer_unknown_count" not in scan
    # 重复计一首合法胜、重复内部畸形另行逐
    # 项计；空/未知首节点不阻断后续合法照
    # 判镜像；非铜不绑；空白去空白绑定判镜
    # 像计一；多余 token 计一；缺节点/数值
    # 各计一不猜侧。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(layer "B.Cu") (at 0 0)) '
        '(footprint "R" (layer "F.Cu") '
        '(layer "X.Cu" extra) (at 5 0)) '
        '(footprint "R" (layer) '
        '(layer "B.Cu") (at 10 0)) '
        '(footprint "R" (layer "X.Cu") '
        '(layer "B.Cu") (at 15 0)) '
        '(footprint "R" (layer "F.SilkS") '
        '(at 20 0)) '
        '(footprint "R" (layer " B.Cu ") '
        '(at 25 0)) '
        '(footprint "R" (layer "B.Cu" "F.Cu") '
        '(at 30 0)) '
        '(footprint "R" (at 35 0)) '
        '(footprint "R" (layer 31) (at 40 0)))')
    board, scan = _vw_parse(text)
    assert [f.layer for f in board.footprints] == [
        "F.Cu", "F.Cu", "B.Cu", "B.Cu", "",
        "B.Cu", "B.Cu", "", ""]
    assert [f.mirrored for f in board.footprints] \
        == [False, False, True, True, False,
            True, True, False, False]
    # 重复一 + 重复内部未知/多余二 + 空一 +
    # 未知一 + 非铜一 + 空白一 + 多余一 +
    # 缺节点一 + 数值一。
    assert board.footprint_layer_unknown_count == 11
    assert scan["footprint_layer_unknown_count"] == 11


def test_wd_board_edge_dimension_value_slots():
    # Round WD：板框 dimension type/pts/
    # height/orientation/leader_length 值槽
    # 畸形披露。合成证明改前只核子节点名，
    # 五值槽畸形整段静默 unknown 为零。现逐
    # 项计 board_edge_unknown_count，条数不
    # 变、非 Edge.Cuts 不计数。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(dimension {inner} (uuid "d-wd") '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            f'(layer "{layer}")))')

    # 合法全形态零计数（height 带符号、
    # pts 两点；WR 起 aligned 错挂
    # orientation/leader_length 另计，
    # 合法形态不再带两槽；XA 起 aligned
    # 三点超需求另计一，合法形态改两点）。
    text = dim(
        '(type aligned) '
        '(pts (xy 0 0) (xy 10 0)) '
        '(height -2)')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 畸形逐项：type 未知+多余二、pts 畸形
    # 子项二、height 非数一、orientation
    # 非数+多余二、leader_length 负一。
    text = dim(
        '(type bogus extra) '
        '(pts (xy 0 0) (bogus 1 2) stray) '
        '(height bogus) (orientation x y) '
        '(leader_length -1)')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 8
    assert scan["board_edge_unknown_count"] == 8
    # 空 pts/height/orientation/leader_length
    # 各计一；重复 type 计一且内部空值照核。
    # WL 起 leader 专属槽必备性另计：
    # height/orientation/leader_length 非专
    # 属槽三（空 pts 已计一不叠加）。
    text = dim(
        '(type leader) (pts) (height) '
        '(orientation) (leader_length) (type)')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 9
    # 重复节点内部照核：重复 type/pts/height
    # 各计一、内部畸形各计一；aligned 首
    # pts 仅一合法点点不足另计一（WP）。
    text = dim(
        '(type aligned) (type bogus) '
        '(pts (xy 0 0)) (pts (xy 1)) '
        '(height 1) (height x)')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 7
    # 非 Edge.Cuts dimension 值槽畸形不计数。
    text = dim(
        '(type bogus) (pts (bogus)) (height x)',
        layer="F.SilkS")
    board, _scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_we_footprint_at_arbitration():
    # Round WE：footprint at 声明仲裁。合成证
    # 明改前只取首节点：重复静默、畸形首节
    # 点阻断后续合法致原点回 (0,0)、畸形角
    # 度静默回 0、多余/缺节点零信号。现首合
    # 法坐标胜逐项计
    # footprint_at_unknown_count。
    # 合法带角度零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 10 10 90)) '
        '(footprint "R" (layer "F.Cu") '
        '(at -5 2.5)))')
    board, scan = _vw_parse(text)
    assert [(f.at.x, f.at.y, f.angle)
            for f in board.footprints] == [
        (10.0, 10.0, 90.0), (-5.0, 2.5, 0.0)]
    assert board.footprint_at_unknown_count == 0
    assert "footprint_at_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法；畸形角度计一坐标照绑角度回
    # 0；多余 token 逐个计；缺节点/缺分量
    # 计一；空节点双分量计二；超界坐标+角
    # 度计二不绑定。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 10 10 90) (at 20 20 45)) '
        '(footprint "R" (layer "F.Cu") '
        '(at bogus 10) (at 20 20)) '
        '(footprint "R" (layer "F.Cu") '
        '(at 10 10 bogus)) '
        '(footprint "R" (layer "F.Cu") '
        '(at 10 10 90 extra (bogus 1))) '
        '(footprint "R" (layer "F.Cu")) '
        '(footprint "R" (layer "F.Cu") (at 10)) '
        '(footprint "R" (layer "F.Cu") (at)) '
        '(footprint "R" (layer "F.Cu") '
        '(at 1e999 10 inf)))')
    board, scan = _vw_parse(text)
    assert [(f.at.x, f.at.y, f.angle)
            for f in board.footprints] == [
        (10.0, 10.0, 90.0), (20.0, 20.0, 0.0),
        (10.0, 10.0, 0.0), (10.0, 10.0, 90.0),
        (0.0, 0.0, 0.0), (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    # 重复一 + 畸形首一 + 畸形角度一 + 多余
    # 二 + 缺节点一 + 缺分量一 + 空二 +
    # 超界二。
    assert board.footprint_at_unknown_count == 11
    assert scan["footprint_at_unknown_count"] == 11


def test_we_board_edge_dimension_uuid_nested_at():
    # Round WE：板框 dimension uuid 与嵌套
    # gr_text at 值槽畸形披露。合成证明改前
    # 只核子节点名：(uuid)/(uuid 12345) 与嵌
    # 套 (at bogus 2) 整段静默，重复节点内
    # 部亦跳过。现逐项计
    # board_edge_unknown_count，条数不变、非
    # Edge.Cuts 不计数、at 缺失不虚构必备。
    def dim(inner, layer="Edge.Cuts"):
        # WP 起 aligned pts 必备，helper 补合法
        # 两点 pts 保持本用例原计数口径。
        return _VW_HEAD + (
            f'(dimension {inner} '
            '(height 2) (pts (xy 0 0) (xy 1 1)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            f'(layer "{layer}")))')

    # 合法 uuid+嵌套 at 带角度零计数。
    text = dim(
        '(type aligned) (uuid "abc-123") '
        '(gr_text "1" (uuid "t-xn") (at 1 2 90) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # uuid 空一 + 重复一 + 数值一 + 多余一
    # + 缺 gr_text 一（WN）；纯数值 uuid
    # + 缺 gr_text 计二。
    text = dim('(type aligned) (uuid) '
               '(uuid 42 extra)')
    board, scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 5
    assert scan["board_edge_unknown_count"] == 5
    text = dim('(type aligned) (uuid 12345)')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 2
    # 嵌套 at 畸形坐标/多余 token 各计一；
    # 重复 at 计一且内部双畸形照核；重复嵌
    # 套 gr_text 计一且内部畸形照核；at 缺失
    # 不计数。
    text = dim(
        '(type aligned) (uuid "d-we") (gr_text "1" (uuid "t-xn") '
        '(at bogus 2) (layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 1
    text = dim(
        '(type aligned) (uuid "d-we") (gr_text "1" (uuid "t-xn") '
        '(at 1 2 90 extra) (layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 1
    text = dim(
        '(type aligned) (uuid "d-we") (gr_text "1" (uuid "t-xn") (at 1 2) '
        '(at bogus bogus) (layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 3
    text = dim(
        '(type aligned) (uuid "d-we") '
        '(gr_text "1" (uuid "t-xn") (at bogus 2) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(gr_text "2" (uuid "t-xn") (at bogus 2) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 3
    # 嵌套 gr_text 缺 at 计一（WT 必备性，
    # WE 时缺失不计口径已 supersede）。
    text = dim(
        '(type aligned) (uuid "d-we") (gr_text "1" (uuid "t-xn") '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts dimension uuid/at 畸形不
    # 计数。
    text = dim(
        '(type aligned) (uuid 42) '
        '(gr_text "1" (uuid "t-xn") (at bogus 2) '
        '(layer "Edge.Cuts"))',
        layer="F.SilkS")
    board, _scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wf_pad_at_arbitration():
    # Round WF：pad at 声明仲裁。合成证明改
    # 前只取首节点：重复静默、畸形首节点阻
    # 断后续合法致整焊盘消失、畸形角度静默
    # 回 0、多余/缺节点零信号。现首合法坐标
    # 胜逐项计 pad_at_unknown_count，无合法
    # 坐标仍 malformed 丢弃不猜。
    # 合法带角度零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10 90) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at -5 2.5) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert [(p.at.x, p.at.y, p.pad_angle)
            for p in board.pads] == [
        (10.0, 10.0, 90.0), (-5.0, 2.5, 0.0)]
    assert board.pad_at_unknown_count == 0
    assert "pad_at_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法；畸形角度计一坐标照绑角度回
    # 0；多余 token 逐个计；缺节点/缺分量
    # 计一且整焊盘丢弃；空节点双分量计二；
    # 超界坐标+角度计二不绑定。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10 90) '
        '(at 20 20 45) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at bogus 10) '
        '(at 20 20) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "3" smd rect (at 10 10 bogus) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "4" smd rect '
        '(at 10 10 90 extra (bogus 1)) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "5" smd rect (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "6" smd rect (at 10) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "7" smd rect (at) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "8" smd rect (at 1e999 10 inf) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert [(p.at.x, p.at.y, p.pad_angle)
            for p in board.pads] == [
        (10.0, 10.0, 90.0), (20.0, 20.0, 0.0),
        (10.0, 10.0, 0.0), (10.0, 10.0, 90.0)]
    # 存活/丢弃焊盘编号集合（WL 追加，
    # Discovery Kimi-K2.7-Code 席测试质量
    # 项）：坐标断言之外逐编号核对哪几只存
    # 活、哪几只丢弃，防存活集合错位而坐标
    # 巧合相同。
    assert {p.id for p in board.pads} == {
        "1", "2", "3", "4"}
    assert {str(i) for i in range(1, 9)} - {
        p.id for p in board.pads} == {
        "5", "6", "7", "8"}
    # 重复一 + 畸形首一 + 畸形角度一 + 多余
    # 二 + 缺节点一 + 缺分量一 + 空二 +
    # 超界二；无合法坐标四焊盘 malformed。
    assert board.pad_at_unknown_count == 11
    assert scan["pad_at_unknown_count"] == 11
    assert board.malformed_footprint_pad_count == 4


def test_wf_board_edge_dimension_render_cache():
    # Round WF：板框 dimension 嵌套 gr_text
    # render_cache 内部畸形披露。合成证明改
    # 前只核子节点名：角度/polygon/pts/xy
    # 畸形整段静默，重复节点内部亦跳过。现
    # 逐项计 board_edge_unknown_count，条数
    # 不变、非 Edge.Cuts 不计数、无 polygon
    # （无字形）不虚构必备。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(dimension (type aligned) (height 2) {inner} '
            '(uuid "d-wf") (pts (xy 0 0) (xy 1 1)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            f'(layer "{layer}")))')

    def nested(cache):
        return dim(
            '(gr_text "1" (uuid "t-xn") (at 1 2) '
            '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
            f'{cache})')

    # 合法数值形文本+角度+polygon 零计数；
    # 无 polygon 零计数。
    text = nested(
        '(render_cache "1" 0 (polygon (pts '
        '(xy 0 0) (xy 1 0) (xy 1 1))))')
    board, scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    board, _scan = _vw_parse(nested(
        '(render_cache " " 90)'))
    assert board.board_edge_unknown_count == 0
    # 空节点文本+角度双槽计二；角度畸形一；
    # 文本为列表计一。
    board, _scan = _vw_parse(nested(
        '(render_cache)'))
    assert board.board_edge_unknown_count == 2
    board, scan = _vw_parse(nested(
        '(render_cache "1" bogus)'))
    assert board.board_edge_unknown_count == 1
    assert scan["board_edge_unknown_count"] == 1
    board, _scan = _vw_parse(nested(
        '(render_cache (bogus) 0)'))
    assert board.board_edge_unknown_count == 1
    # polygon 内：xy 缺分量一 + xy 多余一 +
    # 未知子节点一 + 裸标量一；非 polygon
    # 节点与裸标量各一。
    board, _scan = _vw_parse(nested(
        '(render_cache "1" bogus (polygon (pts '
        '(xy 0) (xy 1 1 extra))) (bogus 1) '
        'extra)'))
    assert board.board_edge_unknown_count == 5
    # polygon 缺 pts 一；空 pts 一；重复 pts
    # 计一且内部畸形照核；重复 render_cache
    # 计一且内部照核。
    board, _scan = _vw_parse(nested(
        '(render_cache "1" 0 (polygon))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(nested(
        '(render_cache "1" 0 (polygon (pts)))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(nested(
        '(render_cache "1" 0 (polygon (pts '
        '(xy 0 0)) (pts (xy bogus 0))))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(gr_text "1" (uuid "t-xn") (at 1 2) '
        '(layer "Edge.Cuts") '
        '(render_cache "1" 0) '
        '(render_cache "1" bogus) '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)))'))
    assert board.board_edge_unknown_count == 2
    # dimension 直挂 render_cache 非合法附属
    # （字形缓存只在嵌套 gr_text 内）计一
    # + 缺 gr_text 一（WN）；
    # 非 Edge.Cuts dimension 内部畸形不计数。
    board, _scan = _vw_parse(dim(
        '(render_cache "1" 0 (polygon (pts '
        '(xy 0 0))))'))
    assert board.board_edge_unknown_count == 2
    text = dim(
        '(gr_text "1" (uuid "t-xn") (at 1 2) '
        '(layer "Edge.Cuts") '
        '(render_cache "1" bogus))',
        layer="F.SilkS")
    board, _scan = _vw_parse(text)
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wg_pad_size_arbitration():
    # Round WG：pad size 声明仲裁。合成证明改
    # 前只取首节点：重复静默、畸形首节点阻
    # 断后续合法致整焊盘消失、多余/缺节点零
    # 信号。现首合法双分量胜逐项计
    # pad_size_unknown_count，无合法尺寸仍
    # malformed 丢弃不猜。
    # 合法（含零尺寸非负口径）零计数、scan
    # 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) '
        '(size 1 2) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at 20 10) '
        '(size 0 0) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert [p.size for p in board.pads] == [
        (1.0, 2.0), (0.0, 0.0)]
    assert board.pad_size_unknown_count == 0
    assert "pad_size_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法；多余 token 逐个计；缺分量/缺
    # 节点/负值计一且整焊盘丢弃；空节点双
    # 分量计二；超界+负值计二不绑定。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) '
        '(size 1 2) (size 3 4) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "2" smd rect (at 20 10) '
        '(size bogus 2) (size 1 2) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "3" smd rect (at 30 10) '
        '(size 1 2 extra (bogus 1)) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "4" smd rect (at 40 10) '
        '(size 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "5" smd rect (at 50 10) '
        '(layers "F.Cu") (net 1 "GND")) '
        '(pad "6" smd rect (at 60 10) '
        '(size -1 2) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "7" smd rect (at 70 10) '
        '(size) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "8" smd rect (at 80 10) '
        '(size 1e999 -2) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert [p.size for p in board.pads] == [
        (1.0, 2.0), (1.0, 2.0), (1.0, 2.0)]
    # 重复一 + 畸形首一 + 多余二 + 缺分量一
    # + 缺节点一 + 负值一 + 空二 + 超界二；
    # 无合法尺寸五焊盘 malformed。
    assert board.pad_size_unknown_count == 11
    assert scan["pad_size_unknown_count"] == 11
    assert board.malformed_footprint_pad_count == 5


def test_wg_board_edge_gr_text_box():
    # Round WG：板框 Edge.Cuts gr_text_box 标
    # 注未知子节点与内部畸形披露。合成证明
    # 改前整段静默（条数/未知均零）。现逐条
    # 计 board_edge_text_count、未知逐项计
    # board_edge_unknown_count 同账，段表不
    # 变，非 Edge.Cuts 不计数。
    def box(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_text_box "hi" (start 0 0) '
            '(end 10 5) (layer "' + layer + '") '
            + body + "))")
    # 合法形态零 unknown、条数一、scan 披露。
    board, scan = _vw_parse(box(
        '(uuid "u1") (effects (font (face "KiCad Font") '
        '(size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
        '(render_cache "T" 0)'))
    assert board.board_edge_text_count == 1
    assert board.board_edge_unknown_count == 0
    assert scan["board_edge_text_count"] == 1
    assert "board_edge_unknown_count" not in scan
    # 未知子节点+裸标量逐个计；角点畸形逐
    # 槽计、重复角点计一内部照核；文本缺失
    # 计一；effects 内部畸形同账。
    board, _scan = _vw_parse(box('(bogus 1) extra'))
    assert board.board_edge_text_count == 1
    # 未知一 + 裸标量一 + 缺 effects 一
    # （WS）+ 缺 uuid 一（XO）+ 缺
    # render_cache 一（XQ）。
    assert board.board_edge_unknown_count == 5
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "hi" (start bogus) '
        '(start 0 0 extra) (end 10) '
        '(layer "Edge.Cuts")) )'))
    # start 畸形双槽二 + 重复一 + 多余一 +
    # end 缺分量一 + 缺 effects 一（WS）
    # + 缺 uuid 一（XO）+ 缺 render_
    # cache 一（XQ）。
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box (start 0 0) (end 10 5) '
        '(layer "Edge.Cuts")) )'))
    assert board.board_edge_text_count == 1
    # 文本缺失一 + 缺 effects 一（WS）
    # + 缺 uuid 一（XO）+ 缺 render_
    # cache 一（XQ）。
    assert board.board_edge_unknown_count == 4
    board, _scan = _vw_parse(box(
        '(effects (font (size 0 1)))'))
    # size 畸形一 + 缺 face/thickness 二
    # （XR）+ 缺 bold/italic/line_
    # spacing/color 四（XT）+ 缺 justify
    # 一（XS）+ 缺 uuid 一（XO）+ 缺
    # render_cache 一（XQ）+ 缺 hide
    # 一（XU，10→11）。
    assert board.board_edge_unknown_count == 11
    # 非 Edge.Cuts 文本框内部畸形不计数。
    board, _scan = _vw_parse(box(
        '(bogus 1)', layer="F.SilkS"))
    assert board.board_edge_text_count == 0
    assert board.board_edge_unknown_count == 0


def test_wh_pad_net_arbitration():
    # Round WH：pad net 声明仲裁。合成证明改
    # 前只取首节点：重复静默、畸形首节点阻
    # 断后续合法致网名 None、小数/负 id 截断
    # 改写网归属、未知 id 零信号。现首合法
    # id 胜逐项计 pad_net_unknown_count，缺
    # 节点未连接合法不计数。
    # 合法（含无名回退网表、net 0 空名、缺
    # 节点未连接）零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at 20 10) '
        '(size 1 1) (layers "F.Cu") (net 2)) '
        '(pad "3" smd rect (at 30 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 0 "")) '
        '(pad "4" smd rect (at 40 10) '
        '(size 1 1) (layers "F.Cu"))))')
    board, scan = _vw_parse(text)
    assert [(p.net, p.net_number)
            for p in board.pads] == [
        ("GND", 1), ("VCC", 2), ("", 0),
        (None, None)]
    assert board.pad_net_unknown_count == 0
    assert "pad_net_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法；未知 id 计一内联名照绑；小数/
    # 负/非数/空 id 计一不绑定；重复未知 id
    # 重复与未知分账计二；畸形多余 token 逐
    # 个同计。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND") (net 2 "VCC")) '
        '(pad "2" smd rect (at 20 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net bogus) (net 1 "GND")) '
        '(pad "3" smd rect (at 30 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 99 "FOO")) '
        '(pad "4" smd rect (at 40 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1.9 "GND")) '
        '(pad "5" smd rect (at 50 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net -1 "GND")) '
        '(pad "6" smd rect (at 60 10) '
        '(size 1 1) (layers "F.Cu") (net)) '
        '(pad "7" smd rect (at 70 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND") (net 99 "FOO")) '
        '(pad "8" smd rect (at 80 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net bogus "GND" extra (bogus 1)))))')
    board, scan = _vw_parse(text)
    assert [(p.net, p.net_number)
            for p in board.pads] == [
        ("GND", 1), ("GND", 1), ("FOO", 99),
        (None, None), (None, None), (None, None),
        ("GND", 1), (None, None)]
    # 重复一 + 畸形首一 + 未知一 + 小数一 +
    # 负一 + 空一 + 重复未知二 + 畸形多余三。
    assert board.pad_net_unknown_count == 11
    assert scan["pad_net_unknown_count"] == 11
    # 多余 token/内联名冲突仍计 netclass
    # unknown 同账，不叠加 pad_net 账。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 10 10) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "VCC" extra))))')
    board, _scan = _vw_parse(text)
    assert board.pads[0].net == "VCC"
    assert board.pad_net_unknown_count == 0
    assert board.netclass_unknown_count == 2


def test_wh_board_edge_fp_text_box():
    # Round WH：板框 Edge.Cuts fp_text_box 标
    # 注未知子节点与内部畸形披露。合成证明
    # 改前整段静默（条数/未知均零，WG 只扩
    # 顶层 gr_text_box）。现逐条计
    # board_edge_text_count、未知逐项计
    # board_edge_unknown_count 同账，段表不
    # 变，非 Edge.Cuts 不计数。
    def box(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) (fp_text_box "hi" '
            '(start 0 0) (end 10 5) (layer "'
            + layer + '") ' + body + ")))")
    # 合法形态（含 hide）零 unknown、条数一、
    # scan 披露。
    board, scan = _vw_parse(box(
        '(uuid "u1") (hide yes) (effects '
        '(font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
        '(render_cache "T" 0)'))
    assert board.board_edge_text_count == 1
    assert board.board_edge_unknown_count == 0
    assert scan["board_edge_text_count"] == 1
    assert "board_edge_unknown_count" not in scan
    # 未知子节点+裸标量逐个计；角点畸形逐
    # 槽计、重复角点计一内部照核；文本缺失
    # 计一；effects 内部畸形同账。
    board, _scan = _vw_parse(box('(bogus 1) extra'))
    assert board.board_edge_text_count == 1
    # 未知一 + 裸标量一 + 缺 effects 一
    # （WS）+ 缺 uuid 一（XO）+ 缺
    # render_cache 一（XQ）。
    assert board.board_edge_unknown_count == 5
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text_box "hi" (start bogus) '
        '(start 0 0 extra) (end 10) '
        '(layer "Edge.Cuts"))))'))
    # start 畸形双槽二 + 重复一 + 多余一 +
    # end 缺分量一 + 缺 effects 一（WS）
    # + 缺 uuid 一（XO）+ 缺 render_
    # cache 一（XQ）。
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text_box (start 0 0) (end 10 5) '
        '(layer "Edge.Cuts"))))'))
    assert board.board_edge_text_count == 1
    # 文本缺失一 + 缺 effects 一（WS）
    # + 缺 uuid 一（XO）+ 缺 render_
    # cache 一（XQ）。
    assert board.board_edge_unknown_count == 4
    board, _scan = _vw_parse(box(
        '(effects (font (size 0 1)))'))
    # size 畸形一 + 缺 face/thickness 二
    # （XR）+ 缺 bold/italic/line_
    # spacing/color 四（XT）+ 缺 justify
    # 一（XS）+ 缺 uuid 一（XO）+ 缺
    # render_cache 一（XQ）+ 缺 hide
    # 一（XU，10→11）。
    assert board.board_edge_unknown_count == 11
    # 非 Edge.Cuts 文本框内部畸形不计数。
    board, _scan = _vw_parse(box(
        '(bogus 1)', layer="F.SilkS"))
    assert board.board_edge_text_count == 0
    assert board.board_edge_unknown_count == 0


def test_wi_via_net_arbitration():
    # Round WI：via net 声明仲裁。合成证明改
    # 前只取首节点：重复静默、畸形首节点阻
    # 断后续合法整 via 消失、小数/负 id 截断
    # 改写网归属、未知 id 零信号。现首合法
    # id 胜逐项计 via_net_unknown_count，缺
    # 节点计一（via 须连网），net 0 空名合法
    # 绑定后按空名口径丢弃不计数。
    def via(net, at="10 10"):
        return ('(via (at ' + at + ') (size 0.8) '
                '(drill 0.4) (layers "F.Cu" "B.Cu") '
                + net + ')')
    # 合法（含无名回退网表）零计数、scan 不
    # 虚构键；net 0 空名丢弃零计数。
    board, scan = _vw_parse(_VW_HEAD + (
        via('(net 1 "GND")') + via('(net 2)', "20 10")
        + via('(net 0 "")', "30 10") + ')'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [
        ("GND", 1), ("VCC", 2)]
    assert board.via_net_unknown_count == 0
    assert "via_net_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法整 via 存活；未知 id 计一内联名
    # 照绑、无名未知整条丢弃计数在位；小数/
    # 负/空 id 计一不绑定；缺节点计一；重复
    # 未知 id 重复与未知分账计二；畸形多余
    # token 逐个同计。
    board, scan = _vw_parse(_VW_HEAD + (
        via('(net 1 "GND") (net 2 "VCC")')
        + via('(net bogus) (net 1 "GND")', "20 10")
        + via('(net 99 "FOO")', "30 10")
        + via('(net 99)', "40 10")
        + via('(net 1.9 "GND")', "50 10")
        + via('(net -1 "GND")', "60 10")
        + via('(net)', "70 10")
        + via('', "80 10")
        + via('(net 1 "GND") (net 99 "FOO")',
              "90 10")
        + via('(net bogus "GND" extra (bogus 1))',
              "100 10") + ')'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [
        ("GND", 1), ("GND", 1), ("FOO", 99),
        ("GND", 1)]
    # 重复一 + 畸形首一 + 未知一 + 未知无名
    # 一 + 小数一 + 负一 + 空一 + 缺节点一 +
    # 重复未知二 + 畸形多余三。
    assert board.via_net_unknown_count == 13
    assert scan["via_net_unknown_count"] == 13
    # 多余 token/内联名冲突仍计 netclass
    # unknown 同账，不叠加 via_net 账；整 via
    # 因 at 畸形丢弃时 net 偏差信号仍在位。
    board, _scan = _vw_parse(_VW_HEAD + (
        via('(net 1 "VCC" extra)')
        + via('(net bogus) (net 1 "GND")',
              "bogus 10") + ')'))
    assert [v.net for v in board.vias] == ["VCC"]
    assert board.via_net_unknown_count == 1
    assert board.netclass_unknown_count == 2


def test_wi_board_edge_text_hide_value():
    # Round WI：板框 Edge.Cuts gr_text/fp_text
    # 直挂 hide 值槽畸形披露。合成证明改前
    # fp_text/fp_text_box (hide bogus extra)
    # 值槽整段静默零计数，gr_text/gr_text_box
    # 合法 (hide yes) 反被当未知子节点误计。
    # 现四标注 kind 直挂 hide 同口径：只认裸
    # 声明或 yes/no，多余逐个计，重复计一且
    # 内部照核；effects 内 hide 同 WB 不变，
    # 非 Edge.Cuts 不计数。
    def gr(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "'
            + layer + '") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
            + body + '))')
    def fp(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(fp_text reference "R1" (uuid "t-xn") (at 0 0) '
            '(layer "' + layer + '") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) ' + body
            + ')))')
    # 合法形态（裸/yes/no、gr_text_box/
    # fp_text_box 同）零 unknown、条数一。
    for text in (
            gr('(hide yes)'), gr('(hide)'),
            gr('(hide no)'), fp('(hide yes)'),
            _VW_HEAD + (
                '(gr_text_box "T" (start 0 0) '
                '(end 10 5) (layer "Edge.Cuts") '
                '(uuid "t-xo") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
                '(hide yes)))'),
            _VW_HEAD + (
                '(footprint "R" (layer "F.Cu") '
                '(at 0 0) (fp_text_box "T" '
                '(start 0 0) (end 10 5) '
                '(layer "Edge.Cuts") '
                '(uuid "t-xo") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
                '(hide no))))')):
        board, _scan = _vw_parse(text)
        assert board.board_edge_text_count == 1
        assert board.board_edge_unknown_count == 0
    # 畸形值计一、多余 token 逐个计；重复
    # hide 计一且内部畸形照核；列表 token
    # 畸形计一。
    board, scan = _vw_parse(fp('(hide bogus extra)'))
    assert board.board_edge_unknown_count == 2
    assert scan["board_edge_unknown_count"] == 2
    board, _scan = _vw_parse(gr('(hide bogus)'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        fp('(hide yes) (hide bogus extra)'))
    # 重复一 + 畸形值一 + 多余一。
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(gr('(hide (yes))'))
    assert board.board_edge_unknown_count == 1
    # effects 内 hide 畸形同 WB 口径照计
    # （XM 起 effects 缺 font 另计一、
    # XQ 起缺 render_cache 另计一、XS
    # 起缺 justify 另计一，共四）；非
    # Edge.Cuts 标注 hide 畸
    # 形不计数。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (hide maybe))))'))
    assert board.board_edge_unknown_count == 4
    board, _scan = _vw_parse(
        fp('(hide bogus)', layer="F.SilkS"))
    assert board.board_edge_text_count == 0
    assert board.board_edge_unknown_count == 0


def test_wi_cross_residuals():
    # Round WI 追加（WC-WH 合并交叉验证窄残
    # 留五项）：format/style int_slots 分开
    # 定义、重复 format/style/effects 内部照
    # 核、重复判定「绑定后重复才计」口径
    # pin、text_box layer 全 token 判定、
    # _strict_net_id 先 int 精确解析。
    def dim(body, layer='"Edge.Cuts"'):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) (layer '
            + layer + ') (uuid "d-wi") '
            '(pts (xy 0 0) (xy 1 1)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            + body + '))')
    # int_slots 分开：串槽按未知计一，合法
    # 槽零计数（缺另一节点另计一，WM；缺
    # 内部必备槽 units/thickness 另计一，
    # WU；style 缺 arrow_direction/
    # text_position_mode 另计二，XH）。
    board, _scan = _vw_parse(dim(
        '(format (text_position_mode 1))'))
    # XK：format 必备槽增至四，3→6；
    # XL：增至六，6→8。
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(dim('(style (units 1))'))
    # XI：style 必备槽增至五，5→7；XJ
    # 增至七，7→9。
    assert board.board_edge_unknown_count == 9
    board, _scan = _vw_parse(dim(
        '(format (prefix "") (suffix "") '
        '(units 1) (units_format 1) '
        '(precision 2) '
        '(suppress_zeroes yes)) '
        '(style (text_position_mode 1) '
        '(arrow_direction inward) '
        '(arrow_length 1) '
        '(keep_text_aligned yes) '
        '(extension_height 0.5) '
        '(extension_offset 0.5) '
        '(thickness 0.1))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    # 重复 format/style/effects 计一且内部畸
    # 形照核（重复一 + 内部一；dimension 两
    # 案各缺另一节点另计一，WM）。
    for text, expected in (
            # XK：两 format 各缺三必备槽，
            # 3→9；XL：各缺五槽，9→13。
            (dim('(format (units 1)) '
                 '(format (units bogus))'), 13),
            (dim('(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
                 '(style (thickness bogus) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))'), 3),
            (_VW_HEAD + (
                '(gr_text "T" (uuid "t-xn") (at 0 0) '
                '(layer "Edge.Cuts") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
                '(effects (font (face "KiCad Font") (size 0 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)))))'), 4)):
        board, _scan = _vw_parse(text)
        assert board.board_edge_unknown_count == expected
    # text_box 等标注 layer 全 token 判定：
    # 多余 token 里的 Edge.Cuts 照计条数，
    # 多余 token 本身计 unknown 一。
    for text in (
            _VW_HEAD + (
                '(gr_text_box "T" (start 0 0) '
                '(end 10 5) (layer "F.SilkS" '
                '"Edge.Cuts") (uuid "t-xo") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))'),
            _VW_HEAD + (
                '(gr_text "T" (uuid "t-xn") (at 0 0) '
                '(layer "F.SilkS" "Edge.Cuts") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))'),
            _VW_HEAD + (
                '(footprint "R" (layer "F.Cu") '
                '(at 0 0) (fp_text_box "T" '
                '(start 0 0) (end 10 5) '
                '(layer "F.SilkS" '
                '"Edge.Cuts") (uuid "t-xo") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')):
        board, _scan = _vw_parse(text)
        assert board.board_edge_text_count == 1
        assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '', layer='"F.SilkS" "Edge.Cuts"'))
    assert board.board_edge_dimension_count == 1
    # layer 多余一 + 缺 format/style 二（WM）。
    assert board.board_edge_unknown_count == 3
    # _strict_net_id 先 int 精确解析：超
    # 2^53 整数形态精确绑定（未知 id 计
    # 一），浮点形态超界/下划线形态不猜整
    # 条丢弃计数在位，1.0 整数值照绑。
    def via(net):
        return _VW_HEAD + (
            '(via (at 10 10) (size 0.8) '
            '(drill 0.4) (layers "F.Cu" "B.Cu") '
            + net + '))')
    board, _scan = _vw_parse(via(
        '(net 9007199254740993 "BIG")'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [
        ("BIG", 9007199254740993)]
    assert board.via_net_unknown_count == 1
    for net in ('(net 9007199254740993.0 "BIG")',
                '(net 1_000 "GND")'):
        board, _scan = _vw_parse(via(net))
        assert board.vias == ()
        assert board.via_net_unknown_count == 1
    board, _scan = _vw_parse(via('(net 1.0 "GND")'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 0
    # 重复判定口径 pin（绑定后重复才计）：
    # 畸形首节点不使后续首合法成重复，绑定
    # 后再来合法节点才计重复一。
    board, _scan = _vw_parse(via(
        '(net bogus) (net 1 "GND") '
        '(net 2 "VCC")'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 2


def test_wj_trace_net_arbitration():
    # Round WJ：segment/arc net 声明仲裁。
    # 合成证明改前只取首节点：重复静默、畸
    # 形首节点阻断后续合法整条走线消失、小
    # 数/负 id 截断改写网归属、未知 id/缺节
    # 点零信号。现首合法 id 胜逐项计
    # trace_net_unknown_count，缺节点计一
    # （走线须连网），net 0 空名合法绑定后
    # 按空名口径丢弃不计数。
    def seg(net, y=10):
        return ('(segment (start 0 ' + str(y)
                + ') (end 10 ' + str(y)
                + ') (width 0.25) (layer "F.Cu") '
                + net + ')')
    def arc(net, y=20):
        return ('(arc (start 0 ' + str(y)
                + ') (mid 5 ' + str(y + 5)
                + ') (end 10 ' + str(y)
                + ') (width 0.25) (layer "F.Cu") '
                + net + ')')
    # 合法（含无名回退网表、arc）零计数、
    # scan 不虚构键；net 0 空名丢弃零计数。
    board, scan = _vw_parse(_VW_HEAD + (
        seg('(net 1 "GND")') + seg('(net 2)', 20)
        + seg('(net 0 "")', 30)
        + arc('(net 2 "VCC")') + ')'))
    assert [(t.net, t.net_number)
            for t in board.traces
            if t.identifier.startswith("segment")] == [
        ("GND", 1), ("VCC", 2)]
    assert {t.net for t in board.traces
            if t.identifier.startswith("arc")} == {
        "VCC"}
    assert board.trace_net_unknown_count == 0
    assert "trace_net_unknown_count" not in scan
    # 重复计一首合法胜；畸形首节点不阻断后
    # 续合法整条存活（segment/arc 同）；未
    # 知 id 计一内联名照绑、无名未知整条丢
    # 弃计数在位；小数/负/空 id 计一不绑
    # 定；缺节点计一；重复未知 id 重复与未
    # 知分账计二；畸形多余 token 逐个同计。
    board, scan = _vw_parse(_VW_HEAD + (
        seg('(net 1 "GND") (net 2 "VCC")')
        + seg('(net bogus) (net 1 "GND")', 20)
        + seg('(net 99 "FOO")', 30)
        + seg('(net 99)', 40)
        + seg('(net 1.9 "GND")', 50)
        + seg('(net -1 "GND")', 60)
        + seg('(net)', 70)
        + seg('', 80)
        + seg('(net 1 "GND") (net 99 "FOO")', 90)
        + seg('(net bogus "GND" extra (bogus 1))',
              100)
        + arc('(net bogus) (net 2 "VCC")')
        + arc('(net 2.9 "VCC")', 40) + ')'))
    assert [(t.net, t.net_number)
            for t in board.traces
            if t.identifier.startswith("segment")] == [
        ("GND", 1), ("GND", 1), ("FOO", 99),
        ("GND", 1)]
    assert {t.net for t in board.traces
            if t.identifier.startswith("arc")} == {
        "VCC"}
    # 重复一 + 畸形首一 + 未知一 + 未知无名
    # 一 + 小数一 + 负一 + 空一 + 缺节点一 +
    # 重复未知二 + 畸形多余三 + arc 畸形首一
    # + arc 小数一。
    assert board.trace_net_unknown_count == 15
    assert scan["trace_net_unknown_count"] == 15
    # 多余 token/内联名冲突仍计 netclass
    # unknown 同账，不叠加 trace_net 账；整
    # 条因 start 畸形丢弃时 net 偏差信号仍
    # 在位（仲裁先于几何跳过）。
    board, _scan = _vw_parse(_VW_HEAD + (
        seg('(net 1 "VCC" extra)')
        + '(segment (start bogus 10) (end 10 10) '
          '(width 0.25) (layer "F.Cu") '
          '(net bogus) (net 1 "GND"))' + ')'))
    assert [t.net for t in board.traces] == ["VCC"]
    assert board.trace_net_unknown_count == 1
    assert board.netclass_unknown_count == 2


def test_wj_board_edge_graphic_hide_value():
    # Round WJ：板框 Edge.Cuts 图形图元 hide
    # 值槽畸形披露。合成证明改前 gr_*/fp_*
    # 直挂 (hide ...) 不在合法集：合法
    # (hide yes) 反被当未知子节点误计一，
    # (hide bogus extra) 只计一不逐项。现同
    # WI 标注口径：只认裸声明或 yes/no，多
    # 余逐个计，重复计一且内部照核；段表不
    # 变，非 Edge.Cuts 不计数。
    # gr_line/fp_line 补 stroke 合法节点
    # （Round WW 必备性更新，原裸形态静默）、
    # uuid 合法节点（Round XP 必备性更新）。
    def gr(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_line (start 0 0) (end 10 0) '
            '(stroke (width 0)) (uuid "t-xp") '
            '(layer "' + layer + '") ' + body
            + '))')
    def fp(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(fp_line (start 0 0) (end 10 0) '
            '(stroke (width 0)) (uuid "t-xp") '
            '(layer "' + layer + '") ' + body
            + ')))')
    # 合法形态（裸/yes/no、gr_circle/fp_arc
    # 同）零 unknown、段表在位。gr_circle/
    # fp_arc 补 stroke/fill 合法节点（Round
    # WV 必备性更新，原裸形态静默）。
    for text in (
            gr('(hide yes)'), gr('(hide)'),
            gr('(hide no)'), fp('(hide yes)'),
            _VW_HEAD + (
                '(gr_circle (center 0 0) (end 5 0) '
                '(stroke (width 0)) (fill none) '
                '(layer "Edge.Cuts") (uuid "t-xp") '
                '(hide yes)))'),
            _VW_HEAD + (
                '(footprint "R" (layer "F.Cu") '
                '(at 0 0) (fp_arc (start 0 0) '
                '(mid 5 5) (end 10 0) '
                '(stroke (width 0)) (fill none) '
                '(layer "Edge.Cuts") (uuid "t-xp") '
                '(hide no))))')):
        board, _scan = _vw_parse(text)
        assert board.board_edge_unknown_count == 0
        assert board.board_edge_segments
    # 畸形值计一、多余 token 逐个计；重复
    # hide 计一且内部畸形照核；列表 token
    # 畸形计一。
    board, scan = _vw_parse(gr('(hide bogus extra)'))
    assert board.board_edge_unknown_count == 2
    assert scan["board_edge_unknown_count"] == 2
    board, _scan = _vw_parse(fp('(hide bogus)'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        gr('(hide yes) (hide bogus extra)'))
    # 重复一 + 畸形值一 + 多余一。
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(gr('(hide (yes))'))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 图元 hide 畸形不计数。
    board, _scan = _vw_parse(
        gr('(hide bogus)', layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert not board.board_edge_segments


def test_wj_cross_residuals():
    # Round WJ 追加（WI 交叉验证窄残留）：
    # _strict_net_id 形态收紧、hide 共用校验
    # 三处同账 pin、畸形重复节点计数 pin、
    # via 总账 13 拆分断言。
    def via(net, at="10 10"):
        return _VW_HEAD + (
            '(via (at ' + at + ') (size 0.8) '
            '(drill 0.4) (layers "F.Cu" "B.Cu") '
            + net + '))')
    # 形态收紧：正号/首尾空白/全角数字此前
    # 经 int()/float() 宽容解析静默照绑，现
    # 畸形计一不绑定（via/segment 同账）；
    # ASCII 整数值浮点形态照绑不变。
    for net in ('(net +1 "GND")', '(net " 1" "GND")',
                '(net "1 " "GND")',
                '(net \uff11 "GND")',
                '(net +1.0 "GND")'):
        board, _scan = _vw_parse(via(net))
        assert board.vias == ()
        assert board.via_net_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(segment (start 0 10) (end 10 10) '
        '(width 0.25) (layer "F.Cu") '
        '(net +1 "GND")))'))
    assert board.traces == ()
    assert board.trace_net_unknown_count == 1
    board, _scan = _vw_parse(via('(net 1.0 "GND")'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 0
    # hide 共用校验三处同账：effects 内/标注
    # 直挂/图形直挂 (hide bogus extra) 均计
    # 二，合法 (hide yes) 均零计数。effects
    # 内案期望变更注释（XR，XQ 交叉残留）：
    # hide 畸形+多余二 + 缺 font 一（XM）
    # + 缺 render_cache 一（XQ）+ 缺
    # justify 一（XS）共五，逐轮必备账。
    for text, want in (
            (_VW_HEAD + (
                '(gr_text "T" (uuid "t-xn") (at 0 0) '
                '(layer "Edge.Cuts") '
                '(effects (hide bogus extra))))'), 5),
            (_VW_HEAD + (
                '(gr_text "T" (uuid "t-xn") (at 0 0) '
                '(layer "Edge.Cuts") '
                '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
                '(hide bogus extra)))'), 2),
            (_VW_HEAD + (
                '(gr_line (start 0 0) (end 10 0) '
                '(stroke (width 0)) (uuid "t-xp") '
                '(layer "Edge.Cuts") '
                '(hide bogus extra)))'), 2)):
        board, _scan = _vw_parse(text)
        assert board.board_edge_unknown_count == want
    # 畸形重复节点计数：绑定后畸形节点只计
    # 畸形本身（多余 token 逐个），不另计重
    # 复；连续畸形逐个计、后续合法照绑。
    board, _scan = _vw_parse(via(
        '(net 1 "GND") (net bogus "GND" extra)'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 2
    board, _scan = _vw_parse(via(
        '(net bogus) (net alsobad) '
        '(net 1 "GND")'))
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(segment (start 0 10) (end 10 10) '
        '(width 0.25) (layer "F.Cu") '
        '(net 1 "GND") (net bogus "GND" extra)))'))
    assert [(t.net, t.net_number)
            for t in board.traces] == [("GND", 1)]
    assert board.trace_net_unknown_count == 2
    # via 总账 13 拆分断言（WI 合并板逐案
    # 独立复算）：每案增量逐项 pin，合计与
    # WI 总账 13 一致。
    cases = [
        ('(net 1 "GND") (net 2 "VCC")', 1),
        ('(net bogus) (net 1 "GND")', 1),
        ('(net 99 "FOO")', 1),
        ('(net 99)', 1),
        ('(net 1.9 "GND")', 1),
        ('(net -1 "GND")', 1),
        ('(net)', 1),
        ('', 1),
        ('(net 1 "GND") (net 99 "FOO")', 2),
        ('(net bogus "GND" extra (bogus 1))', 3),
    ]
    total = 0
    for net, expected in cases:
        board, _scan = _vw_parse(via(net))
        assert board.via_net_unknown_count == expected
        total += board.via_net_unknown_count
    assert total == 13


def test_wk_trace_width_layer_arbitration():
    # Round WK：segment/arc width/layer 声明
    # 仲裁。合成证明改前只取首节点：重复静
    # 默、畸形首节点阻断后续合法整条走线消
    # 失、多余/缺节点零信号，layer 空白不
    # 绑、未知整条消失、非铜层反照绑成走
    # 线。现首合法胜逐项计 trace_width/
    # layer_unknown_count，缺节点计一，空白
    # 去空白绑定计一，未知/非铜计一不绑。
    def seg(body, y=10):
        return ('(segment (start 0 ' + str(y)
                + ') (end 10 ' + str(y) + ') '
                + body + ' (net 1 "GND"))')
    def arc(body, y=20):
        return ('(arc (start 0 ' + str(y)
                + ') (mid 5 ' + str(y + 5)
                + ') (end 10 ' + str(y) + ') '
                + body + ' (net 1 "GND"))')
    # 合法（含零宽、arc）零计数、scan 不虚
    # 构键。
    board, scan = _vw_parse(_VW_HEAD + (
        seg('(width 0.25) (layer "F.Cu")')
        + seg('(width 0) (layer "B.Cu")', 20)
        + arc('(width 0.25) (layer "F.Cu")')
        + ')'))
    assert [(t.width_mm, t.layer)
            for t in board.traces
            if t.identifier.startswith("segment")] == [
        (0.25, "F.Cu"), (0.0, "B.Cu")]
    assert {t.layer for t in board.traces
            if t.identifier.startswith("arc")} == {
        "F.Cu"}
    assert board.trace_width_unknown_count == 0
    assert board.trace_layer_unknown_count == 0
    assert "trace_width_unknown_count" not in scan
    assert "trace_layer_unknown_count" not in scan
    # width：重复计一首合法胜；畸形/负首节
    # 点不阻断后续合法；多余 token 计一；缺
    # 节点计一整条丢弃；arc 同口径。
    board, scan = _vw_parse(_VW_HEAD + (
        seg('(width 0.25) (width 0.5) '
            '(layer "F.Cu")')
        + seg('(width bogus) (width 0.25) '
              '(layer "F.Cu")', 20)
        + seg('(width -0.25) (width 0.5) '
              '(layer "B.Cu")', 30)
        + seg('(width 0.25 extra) '
              '(layer "F.Cu")', 40)
        + seg('(layer "F.Cu")', 50)
        + arc('(width bogus) (width 0.25) '
              '(layer "F.Cu")') + ')'))
    assert [(t.width_mm, t.layer)
            for t in board.traces
            if t.identifier.startswith("segment")] == [
        (0.25, "F.Cu"), (0.25, "F.Cu"),
        (0.5, "B.Cu"), (0.25, "F.Cu")]
    assert {t.width_mm for t in board.traces
            if t.identifier.startswith("arc")} == {
        0.25}
    # 重复一 + 畸形首一 + 负首一 + 多余一 +
    # 缺节点一 + arc 畸形首一。
    assert board.trace_width_unknown_count == 6
    assert scan["trace_width_unknown_count"] == 6
    assert board.trace_layer_unknown_count == 0
    # layer：重复计一首合法胜；未知/非铜首
    # 节点不阻断后续合法（非铜不再照绑）；
    # 空白去空白绑定计一；多余 token 计一；
    # 缺节点/纯数值/未知单独计一整条丢弃；
    # arc 同口径。
    board, scan = _vw_parse(_VW_HEAD + (
        seg('(width 0.25) (layer "F.Cu") '
            '(layer "B.Cu")')
        + seg('(width 0.25) (layer "X.Cu") '
              '(layer "F.Cu")', 20)
        + seg('(width 0.25) '
              '(layer "Edge.Cuts") '
              '(layer "B.Cu")', 30)
        + seg('(width 0.25) (layer " F.Cu ")', 40)
        + seg('(width 0.25) '
              '(layer "F.Cu" "B.Cu")', 50)
        + seg('(width 0.25)', 60)
        + seg('(width 0.25) (layer 0)', 70)
        + seg('(width 0.25) (layer "X.Cu")', 80)
        + arc('(width 0.25) (layer "X.Cu") '
              '(layer "B.Cu")') + ')'))
    assert [t.layer for t in board.traces
            if t.identifier.startswith(
                "segment")] == [
        "F.Cu", "F.Cu", "B.Cu", "F.Cu", "F.Cu"]
    assert {t.layer for t in board.traces
            if t.identifier.startswith("arc")} == {
        "B.Cu"}
    # 重复一 + 未知首一 + 非铜首一 + 空白一
    # + 多余一 + 缺节点一 + 数值一 + 未知一
    # + arc 未知首一。
    assert board.trace_layer_unknown_count == 9
    assert scan["trace_layer_unknown_count"] == 9
    assert board.trace_width_unknown_count == 0
    # 整条因 start 畸形丢弃时 width/layer
    # 偏差信号仍在位（仲裁先于几何跳过）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(segment (start bogus 10) (end 10 10) '
        '(width bogus) (width 0.25) '
        '(layer "X.Cu") (layer "F.Cu") '
        '(net 1 "GND")))'))
    assert board.traces == ()
    assert board.trace_width_unknown_count == 1
    assert board.trace_layer_unknown_count == 1


def test_wk_board_edge_dimension_hide_value():
    # Round WK：板框 Edge.Cuts dimension
    # hide 值槽畸形披露。合成证明改前
    # dimension 直挂 (hide ...) 不在合法
    # 集：合法 (hide yes) 反被当未知子节点
    # 误计一，(hide bogus extra) 只计一不
    # 逐项（WI 扩标注、WJ 扩图形图元，
    # dimension 漏扩）。现同口径：只认裸声
    # 明或 yes/no，多余逐个计，重复计一且
    # 内部照核；条数不变，非 Edge.Cuts 不
    # 计数。
    def dim(body, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            '(layer "' + layer + '") (uuid "d-wk") '
            '(pts (xy 0 0) (xy 1 1)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) ' + body
            + '))')
    for text in (dim('(hide yes)'), dim('(hide)'),
                 dim('(hide no)')):
        board, _scan = _vw_parse(text)
        assert board.board_edge_dimension_count == 1
        assert board.board_edge_unknown_count == 0
    board, scan = _vw_parse(dim('(hide bogus extra)'))
    assert board.board_edge_unknown_count == 2
    assert scan["board_edge_unknown_count"] == 2
    board, _scan = _vw_parse(
        dim('(hide yes) (hide bogus extra)'))
    # 重复一 + 畸形值一 + 多余一。
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(dim('(hide (yes))'))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts dimension hide 畸形不计
    # 数、条数不计。
    board, _scan = _vw_parse(
        dim('(hide bogus)', layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wk_cross_residuals():
    # Round WK 追加（WJ 交叉验证窄残留）：重
    # 复计数不对称口径 pin、畸形节点内联名
    # 不入 netclass 账 pin、_strict_net_id
    # 显式正则形态集 pin。
    def seg(body):
        return _VW_HEAD + (
            '(segment (start 0 10) (end 10 10) '
            + body + '))')
    # 重复不对称：已绑定后合法重复计一；绑
    # 定后畸形只计畸形本身不另计重复；首畸
    # 形后合法不计重复（net/width/layer
    # 同）。
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net 1 "GND") (net 2 "VCC")'))
    assert board.trace_net_unknown_count == 1
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net 1 "GND") (net bogus)'))
    assert board.trace_net_unknown_count == 1
    board, _scan = _vw_parse(seg(
        '(width bogus) (width 0.25) '
        '(layer "X.Cu") (layer "F.Cu") '
        '(net bogus) (net 1 "GND")'))
    assert [t.net for t in board.traces] == ["GND"]
    assert board.trace_width_unknown_count == 1
    assert board.trace_layer_unknown_count == 1
    assert board.trace_net_unknown_count == 1
    # 畸形节点内联名不入 netclass 账：冲突
    # 名/多余 token 只计 trace_net（畸形一+
    # 多余一）；合法重复内联名冲突照计
    # netclass。
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net bogus "VCC" extra) '
        '(net 1 "GND")'))
    assert [t.net for t in board.traces] == ["GND"]
    assert board.trace_net_unknown_count == 2
    assert board.netclass_unknown_count == 0
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net 1 "GND") (net 1 "VCC")'))
    assert board.trace_net_unknown_count == 1
    assert board.netclass_unknown_count == 1
    # 正则形态集：整数/整数值浮点照绑（含
    # 前导零、-0、超 2^53 精确 id）；正号/
    # 空白/全角/下划线/十六进制/inf/nan/
    # 小数/负值畸形不绑。
    for net, expected in (
            ('(net 01 "GND")', [("GND", 1)]),
            ('(net 1.0 "GND")', [("GND", 1)]),
            ('(net 1. "GND")', [("GND", 1)]),
            ('(net 1e2 "FOO")', [("FOO", 100)]),
            ('(net 1e+2 "FOO")', [("FOO", 100)]),
            ('(net 9007199254740993 "FOO")',
             [("FOO", 9007199254740993)])):
        board, _scan = _vw_parse(seg(
            '(width 0.25) (layer "F.Cu") ' + net))
        assert [(t.net, t.net_number)
                for t in board.traces] == expected
    for net in ('(net +1 "GND")', '(net " 1" "GND")',
                '(net １ "GND")',
                '(net 1_0 "GND")',
                '(net 0x1 "GND")',
                '(net inf "GND")',
                '(net nan "GND")',
                '(net .5 "GND")',
                '(net 1.5 "GND")',
                '(net -1 "GND")',
                '(net 1e999 "GND")'):
        board, _scan = _vw_parse(seg(
            '(width 0.25) (layer "F.Cu") ' + net))
        assert board.traces == ()
        assert board.trace_net_unknown_count == 1
    # -0 合法绑 net 0 空名丢弃零计数。
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net -0 "")'))
    assert board.traces == ()
    assert board.trace_net_unknown_count == 0
    # WL 追加（WK 交叉残留）：-00 同 -0 合
    # 法绑 net 0 空名丢弃零计数；整数形态
    # 位数上限 32 位（32 位精确照绑、未知
    # id 计一，33 位超限计畸形不绑防超长
    # 数字 DoS）；重复+多余/空白跨账叠加
    # （trace 重复一 + netclass 多余/冲突/
    # 空白逐项，不合并抵销）。
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net -00 "")'))
    assert board.traces == ()
    assert board.trace_net_unknown_count == 0
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net 12345678901234567890123456789012 '
        '"FOO")'))
    assert [(t.net, t.net_number)
            for t in board.traces] == [
        ("FOO", 12345678901234567890123456789012)]
    assert board.trace_net_unknown_count == 1
    board, _scan = _vw_parse(seg(
        '(width 0.25) (layer "F.Cu") '
        '(net 123456789012345678901234567890123 '
        '"FOO")'))
    assert board.traces == ()
    assert board.trace_net_unknown_count == 1
    for net, trace_unk, netclass_unk in (
            ('(net 1 "GND") (net 1 "GND" extra)',
             1, 1),
            ('(net 1 "GND") (net 1 " ")', 1, 1),
            ('(net 1 " ") (net 1 "GND")', 1, 1),
            ('(net 1 "GND") (net 1 "VCC" extra)',
             1, 2)):
        board, _scan = _vw_parse(seg(
            '(width 0.25) (layer "F.Cu") ' + net))
        assert [t.net for t in board.traces] \
            == ["GND"]
        assert board.trace_net_unknown_count \
            == trace_unk
        assert board.netclass_unknown_count \
            == netclass_unk


def test_wl_via_at_size_arbitration():
    # Round WL：via at/size 声明仲裁。合成证
    # 明改前只取首节点：畸形首节点阻断后续
    # 合法整 via 消失、重复/多余/缺节点零
    # 信号。现首合法胜逐项计 via_at/
    # via_size_unknown_count，size 重复/多
    # 余/第二值仍计 via_drill 账分账。
    def via(body):
        return _VW_HEAD + (
            '(via ' + body
            + ' (layers "F.Cu" "B.Cu") '
            '(net 1 "GND")))')
    # 合法（含零直径）零计数、scan 不虚构键。
    board, scan = _vw_parse(via(
        '(at 5 5) (size 0.8) (drill 0.4)'))
    assert [(v.center.x, v.center.y,
             v.diameter_mm) for v in board.vias] \
        == [(5.0, 5.0, 0.8)]
    assert board.via_at_unknown_count == 0
    assert board.via_size_unknown_count == 0
    assert "via_at_unknown_count" not in scan
    assert "via_size_unknown_count" not in scan
    board, _scan = _vw_parse(via(
        '(at 5 5) (size 0) (drill 0)'))
    assert [v.diameter_mm for v in board.vias] \
        == [0.0]
    assert board.via_size_unknown_count == 0
    # at：畸形首节点不阻断后续合法；重复计
    # 一首合法胜；角度+多余 token 逐个计；
    # 缺分量逐槽计后合法照绑；缺节点计一
    # 整条丢弃。
    board, scan = _vw_parse(_VW_HEAD + (
        '(via (at bogus 10) (at 5 5) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 1 1) (at 9 9) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 2 2 90 extra) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 3) (at 3 3) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (size 0.8) (drill 0.4) '
        '(layers "F.Cu" "B.Cu") '
        '(net 1 "GND")))'))
    assert [(v.center.x, v.center.y)
            for v in board.vias] == [
        (5.0, 5.0), (1.0, 1.0), (2.0, 2.0),
        (3.0, 3.0)]
    # 畸形首一 + 重复一 + 角度/多余二 +
    # 缺分量一 + 缺节点一。
    assert board.via_at_unknown_count == 6
    assert scan["via_at_unknown_count"] == 6
    assert board.via_size_unknown_count == 0
    # size：畸形/负值首节点不阻断后续合法
    # （直径槽计 via_size，重复节点计
    # via_drill 分账）；重复合法直径首胜只
    # 计 via_drill；重复畸形直径计 via_size
    # 一 + via_drill 一；空 size 后合法照
    # 绑；缺节点计一整条丢弃。
    board, scan = _vw_parse(_VW_HEAD + (
        '(via (at 5 5) (size bogus) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 6 6) (size -0.8) (size 1.0) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 7 7) (size 0.8) (size 1.2) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 8 8) (size 0.8) (size bogus) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 9 9) (size) (size 0.6) '
        '(drill 0.3) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at 10 10) (drill 0.4) '
        '(layers "F.Cu" "B.Cu") '
        '(net 1 "GND")))'))
    assert [v.diameter_mm for v in board.vias] \
        == [0.8, 1.0, 0.8, 0.8, 0.6]
    # 畸形首一 + 负首一 + 重复畸形直径一 +
    # 空 size 一 + 缺节点一。
    assert board.via_size_unknown_count == 5
    assert scan["via_size_unknown_count"] == 5
    # 五个重复 size 节点各计 via_drill 一。
    assert board.via_drill_unknown_count == 5
    assert board.via_at_unknown_count == 0
    # 整条因 net 空名丢弃时 at/size 偏差信
    # 号仍在位（仲裁先于丢弃）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(via (at bogus 5) (at 5 5) (size bogus) '
        '(size 0.8) (drill 0.4) '
        '(layers "F.Cu" "B.Cu") (net 0 "")))'))
    assert board.vias == ()
    assert board.via_at_unknown_count == 1
    assert board.via_size_unknown_count == 1
    # WL 追加（Discovery DeepSeek 4.1 席残
    # 留 fuzz pin）：_signed_mm/_size_mm 列
    # 表 token 安全性——(at (bogus) 0)/
    # (size (bogus) 2) 类畸形不崩、逐项计
    # 数、后续合法照绑（helper 直测 + via/
    # pad/segment/dimension 四处形态）。
    from geotruth.kicad import _signed_mm, \
        _size_mm
    for bad in (["bogus"], [], [1], [[1]],
                {}, None, True):
        assert _signed_mm(bad) is None
        assert _size_mm(bad) is None
    board, _scan = _vw_parse(_VW_HEAD + (
        '(via (at (bogus) 0) (at 5 5) '
        '(size (bogus) 0.4) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(via (at (((((1))))) 0) (at 6 6) '
        '(size ((0.8))) (size 0.8) '
        '(drill 0.4) (layers "F.Cu" "B.Cu") '
        '(net 1 "GND"))'
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at (bogus) 0) '
        '(at 1 1) (size (bogus) 2) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")))'
        '(segment (start 0 10) (end 10 10) '
        '(width (bogus)) (width 0.25) '
        '(layer "F.Cu") (net 1 "GND"))'
        '(dimension (type radial) '
        '(layer "Edge.Cuts") (uuid "d-wl") '
        '(pts (xy (bogus) 0) (xy 10 0)) '
        '(leader_length (bogus)) '
        '(height (x)) '
        '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))
    assert [(v.center.x, v.diameter_mm)
            for v in board.vias] == [
        (5.0, 0.8), (6.0, 0.8)]
    assert len(board.pads) == 1
    assert len(board.traces) == 1
    assert board.via_at_unknown_count == 2
    assert board.via_size_unknown_count == 2
    assert board.pad_at_unknown_count == 1
    assert board.pad_size_unknown_count == 1
    assert board.trace_width_unknown_count == 1
    # dimension：pts 畸形点一 + 合法点不足
    # 一 + leader_length 列表一 + height
    # 列表一 + height 非专属一 + 缺
    # format/style 二（WM）。
    assert board.board_edge_unknown_count == 7


def test_wl_board_edge_dimension_type_slots():
    # Round WL：板框 dimension leader/
    # center/radial 专属值槽随 type 必备性
    # 披露。合成证明改前只核值槽形态：专属
    # 槽缺失/错挂、pts 缺失或合法点不足整
    # 段静默。现逐项计 board_edge_unknown
    # 同账，aligned/orthogonal 口径不变，
    # 非 Edge.Cuts 不计数。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(dimension {inner} (uuid "d-wl") '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            f'(layer "{layer}")))')

    # 合法三形态零计数：radial 带
    # leader_length 两点、leader 两点、
    # center 一点；aligned 带 height 零
    # （WR 起缺 height 另计）。
    for inner in (
            '(type radial) (pts (xy 0 0) '
            '(xy 10 0)) (leader_length 2)',
            '(type leader) (pts (xy 0 0) '
            '(xy 10 0))',
            '(type center) (pts (xy 0 0))',
            '(type aligned) (height 2) '
            '(pts (xy 0 0) (xy 10 0))'):
        board, scan = _vw_parse(dim(inner))
        assert board.board_edge_dimension_count \
            == 1
        assert board.board_edge_unknown_count == 0
        assert "board_edge_unknown_count" \
            not in scan
    # radial 缺 leader_length 计一；错挂
    # height/orientation 逐个计。
    board, _scan = _vw_parse(dim(
        '(type radial) (pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type radial) (pts (xy 0 0) (xy 10 0)) '
        '(leader_length 2) (height 1) '
        '(orientation 90)'))
    assert board.board_edge_unknown_count == 2
    # leader/center 错挂线性/radial 专属槽
    # 逐个计。
    board, _scan = _vw_parse(dim(
        '(type leader) (pts (xy 0 0) (xy 10 0)) '
        '(height 2) (leader_length 1)'))
    assert board.board_edge_unknown_count == 2
    board, scan = _vw_parse(dim(
        '(type center) (pts (xy 0 0)) '
        '(height 2) (orientation 90) '
        '(leader_length 1)'))
    assert board.board_edge_unknown_count == 3
    assert scan["board_edge_unknown_count"] == 3
    # pts 缺失三类各计一（radial 另缺
    # leader_length 一）；合法点不足计一
    # （leader/radial 一点）；空 pts 已计一
    # 不叠加。
    board, _scan = _vw_parse(dim('(type leader)'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim('(type center)'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim('(type radial)'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(type leader) (pts (xy 0 0))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type radial) (pts (xy 0 0)) '
        '(leader_length 2)'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type center) (pts)'))
    assert board.board_edge_unknown_count == 1
    # 首合法 type 定专属集：畸形首 type 后
    # radial 照核；无合法 type 不猜（只计
    # type 畸形一）。
    board, _scan = _vw_parse(dim(
        '(type bogus) (type radial) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(dim(
        '(type bogus) (pts (xy 0 0))'))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts dimension 专属槽偏差不
    # 计数、条数不计。
    board, _scan = _vw_parse(dim(
        '(type radial)', layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wm_trace_point_arbitration():
    # Round WM：segment/arc start/end/mid 声
    # 明仲裁。合成证明改前只取首节点：重复
    # 静默、畸形首节点阻断后续合法整条走线
    # 消失、多余 token/缺节点零信号。现首合
    # 法胜逐项计 trace_point_unknown_count。
    # 合法 segment/arc 零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(segment (start 0 0) (end 10 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND")) '
        '(arc (start 0 5) (mid 5 10) (end 10 5) '
        '(width 0.2) (layer "F.Cu") '
        '(net 2 "VCC")))')
    board, scan = _vw_parse(text)
    assert board.trace_point_unknown_count == 0
    assert "trace_point_unknown_count" not in scan
    assert len(board.traces) > 1
    # 畸形首 start/mid 不阻断后续合法；重复
    # 计一首合法胜；多余 token 逐个计；缺
    # end/mid 节点计一整条丢弃；缺分量逐槽
    # 计；超界不绑定后续合法照绑。
    text = _VW_HEAD + (
        '(segment (start bogus 0) (start 0 0) '
        '(end 10 0) (width 0.2) (layer "F.Cu") '
        '(net 1 "GND")) '
        '(segment (start 0 2) (start 9 9) '
        '(end 10 2 extra (bogus 1)) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND")) '
        '(arc (start 0 5) (mid bogus 10) '
        '(mid 5 10) (end 10 5) (width 0.2) '
        '(layer "F.Cu") (net 2 "VCC")) '
        '(segment (start 0 20) (width 0.2) '
        '(layer "F.Cu") (net 1 "GND")) '
        '(arc (start 0 25) (end 10 25) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND")) '
        '(segment (start 0) (start 1e999 30) '
        '(start 0 30) (end 10 30) (width 0.2) '
        '(layer "F.Cu") (net 1 "GND")))')
    board, scan = _vw_parse(text)
    seg_starts = [(t.start.x, t.start.y)
                  for t in board.traces
                  if t.identifier.startswith("segment")]
    assert seg_starts == [(0.0, 0.0), (0.0, 2.0),
                          (0.0, 30.0)]
    # 畸形 start 一 + 重复 start 一（WR
    # B2 重复 N-1 独立计）+ 重复 start 一
    # + end 多余二 + 畸形 mid 一 + 重复
    # mid 一 + 缺 end 一 + 缺 mid 一 +
    # start 缺分量一 + 超界一 + 重复
    # start 二。
    assert board.trace_point_unknown_count == 13
    assert scan["trace_point_unknown_count"] == 13
    # pad at/size 双畸形双计（WM 追加，书生
    # -A1.5 席残留）：at 无合法坐标时 size
    # 畸形照计，两账各一、malformed 逐焊盘
    # 计一；at 畸形 size 合法、at 合法 size
    # 畸形对照各计一账。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at bogus 0) '
        '(size bogus 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "2" smd rect (at bogus 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "3" smd rect (at 5 5) '
        '(size bogus 1) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.pads == ()
    assert board.pad_at_unknown_count == 2
    assert board.pad_size_unknown_count == 2
    assert board.malformed_footprint_pad_count == 3
    assert scan["pad_at_unknown_count"] == 2
    assert scan["pad_size_unknown_count"] == 2
    # B4 net 仲裁前移：at/size 丢弃焊盘 net
    # 畸形照计；B6 无铜丢弃专用计数；B7 缺
    # at 原点捏造分离计数；B1 角度负/≥360
    # 照绑不归一、超界计一回 0；重复 at 叠
    # 加（重复一+畸形分量一+多余一）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at bogus 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net bogus "GND")) '
        '(pad "2" smd rect (at 5 5) (size 1 1) '
        '(layers "F.Mask") (net 1 "GND")) '
        '(pad "3" smd rect (at 9 9) (size 1 1) '
        '(net 1 "GND")))'
        '(footprint "R" (layer "F.Cu") '
        '(pad "1" smd rect (at 5 5) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND")))'
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0 -90))'
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0 450))'
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0 1e999))'
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) (at bogus 0 extra)))')
    board, scan = _vw_parse(text)
    assert board.pad_net_unknown_count == 1
    assert board.pad_no_copper_count == 2
    assert scan["pad_no_copper_count"] == 2
    assert board.footprint_at_missing_count == 1
    assert scan["footprint_at_missing_count"] == 1
    assert [f.angle for f in board.footprints] == [
        0.0, 0.0, -90.0, 450.0, 0.0, 0.0]
    # 分项归因（WN 修正，WM 交叉残留）：缺
    # at 一 + 超界角度一 + 重复 at 叠加三
    # （重复一+畸形分量一+多余一）= 五。
    assert board.footprint_at_unknown_count == 5
    # 32 位前导零边界（WL 残留）：32 位含前
    # 导零精确照绑 net 1，33 位超限不绑计
    # 畸形（位数上限按字符数不按数值）。
    text = _VW_HEAD + (
        '(via (at 0 0) (size 0.8) (drill 0.4) '
        '(layers "F.Cu" "B.Cu") '
        '(net ' + "0" * 31 + '1 "GND")) '
        '(via (at 5 5) (size 0.8) (drill 0.4) '
        '(layers "F.Cu" "B.Cu") '
        '(net ' + "0" * 32 + '1 "GND")))')
    board, _scan = _vw_parse(text)
    assert [(v.net, v.net_number)
            for v in board.vias] == [("GND", 1)]
    assert board.via_net_unknown_count == 1
    # B10 net=None 下游判定 pin：未连接焊盘
    # 铜不入 check3 元素，与异网走线重叠不
    # 报 finding（无网归属口径）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 2 2) '
        '(layers "F.Cu")))'
        '(segment (start -5 0) (end 5 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 2 "VCC")))')
    board, _scan = _vw_parse(text)
    assert board.pads[0].net is None
    assert [type(el).__name__
            for el in board.to_check3_elements()] == [
        "Segment"]
    # B10 findings 断言（WN 追加，WM 交叉残
    # 留）：check_board 全判定零 finding，未
    # 连接焊盘不因与 VCC 走线重叠报短路/间距。
    assert kicad.check_board(board) == []


def test_wm_board_edge_dimension_format_style_necessity():
    # Round WM：板框 dimension format/style
    # 节点必备性披露。合成证明改前节点整体
    # 缺失整段静默 unknown 为零。现缺 format
    # 计一、缺 style 计一，空节点已计一不叠
    # 加，非 Edge.Cuts 不计数。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            f'(layer "{layer}") (uuid "d-wm") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            + inner + '))')

    board, scan = _vw_parse(dim(
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    board, _scan = _vw_parse(dim('(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim('(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))'))
    assert board.board_edge_unknown_count == 1
    board, scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 2
    assert scan["board_edge_unknown_count"] == 2
    # 空 format/style 各计一不叠加必备性；
    # 重复 format 内部照核、缺 style 另计。
    board, _scan = _vw_parse(dim('(format) (style)'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) (format (units bogus))'))
    # XK：重复 format 缺三必备槽，3→6；
    # XL：缺五槽，6→8。
    assert board.board_edge_unknown_count == 8
    # 非 Edge.Cuts dimension 缺节点不计数。
    board, _scan = _vw_parse(dim('', layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    # WL 残留空槽双计叠加 pin：leader 空
    # height 值槽空一 + 非专属存在一叠加；
    # radial 空 leader_length 只计值槽空一
    # （节点存在不计缺失）。valid_pts==0
    # 分账：畸形点逐个计、点不足不另计。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(dimension (type leader) '
        '(layer "Edge.Cuts") (uuid "d-wm") '
        '(pts (xy 0 0) (xy 10 0)) (height) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
        '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(dimension (type radial) '
        '(layer "Edge.Cuts") (uuid "d-wm") '
        '(pts (xy 0 0) (xy 10 0)) '
        '(leader_length) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
        '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(dimension (type leader) '
        '(layer "Edge.Cuts") (uuid "d-wm") '
        '(pts (bogus 1) stray) '
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
        '(gr_text "T" (uuid "t-xn") (at 0 0) (layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))
    assert board.board_edge_unknown_count == 2
    # B11 gr_text_box 真实语法：首裸标量文本
    # + margins 四边距合法零计数；(text ..)
    # 子节点形态非 KiCad 语法计未知+文本缺
    # 失二；margins 畸形逐槽计。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 5) (margins 0.5 0.5 0.5 0.5) '
        '(layer "Edge.Cuts") (uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text_box "T" (start 0 0) '
        '(end 10 5) (margins 0 0 0 0) '
        '(layer "Edge.Cuts") (uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box (text "T") (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'
        '(gr_text_box "T" (start 0 0) '
        '(end 10 5) (margins -1 bogus 0) '
        '(layer "Edge.Cuts") (uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))'))
    # text 子节点未知一 + 文本缺失一 +
    # margins 负/畸形/缺槽三。
    assert board.board_edge_unknown_count == 5


def test_wn_trace_unknown_subnodes():
    # Round WN：segment/arc 未知子节点完整
    # 性披露。合成证明改前未知附属/裸标量
    # 整段静默四账全零。现逐项计新键
    # trace_unknown_count，合法 uuid/locked/
    # tstamp 零计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(segment (start 0 0) (end 10 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND") (uuid "u-1") '
        '(locked yes) (tstamp 123)) '
        '(arc (start 0 5) (mid 5 10) (end 10 5) '
        '(width 0.2) (layer "F.Cu") '
        '(net 2 "VCC") (uuid "u-2") (locked)))')
    board, scan = _vw_parse(text)
    assert board.trace_unknown_count == 0
    assert "trace_unknown_count" not in scan
    # arc 采样段标识有序列表断言（WN 追加，
    # DeepSeek 席残留：集合断言改有序）：
    # arc:2:1..N 严格递增无重复无乱序。
    arc_ids = [t.identifier for t in board.traces
               if t.identifier.startswith("arc:")]
    assert arc_ids == [
        f"arc:2:{i + 1}" for i in range(len(arc_ids))]
    assert len(arc_ids) > 1
    # 未知子节点/裸标量逐个计；uuid 数值+
    # 多余、locked 畸形+多余、tstamp 空、
    # 重复 uuid/locked 逐项计，绑定不变。
    text = _VW_HEAD + (
        '(segment (start 0 0) (end 10 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND") (bogus 1) stray '
        '(uuid 42 extra) (locked bogus extra) '
        '(tstamp) (uuid "u-2")) '
        '(arc (start 0 5) (mid 5 10) (end 10 5) '
        '(width 0.2) (layer "F.Cu") '
        '(net 2 "VCC") (bogus) 42 '
        '(locked yes) (locked no)))')
    board, scan = _vw_parse(text)
    # segment: bogus/stray/uuid 数值/uuid 多
    # 余/locked 畸形/locked 多余/tstamp 空/
    # 重复 uuid = 8；arc: bogus/裸标量/重
    # 复 locked = 3。
    assert board.trace_unknown_count == 11
    assert scan["trace_unknown_count"] == 11
    assert len(board.traces) > 1
    # net id 尾随垃圾 token 拒绝 pin（WN 追
    # 加，DeepSeek 席残留）：12abc/1e2x 不
    # 绑整条丢弃计畸形，合法 12/1e2 对照
    # 照绑（未知 id 另计一）。
    text = _VW_HEAD + (
        '(segment (start 0 0) (end 10 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 12abc "GND")) '
        '(arc (start 0 5) (mid 5 10) (end 10 5) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1e2x "VCC")))')
    board, scan = _vw_parse(text)
    assert board.traces == ()
    assert board.trace_net_unknown_count == 2
    # scan 键断言（Round WO，WN 交叉残留）：
    # 尾随垃圾计数须动态入 scan 披露。
    assert scan["trace_net_unknown_count"] == 2
    assert board.trace_unknown_count == 0
    assert "trace_unknown_count" not in scan
    # malformed hide 扩 gr_text_box/fp_text_box
    # 与 graphic kinds pin（WN 追加，DeepSeek
    # 席残留）：各 kind (hide bogus extra)
    # 畸形值一+多余一，合法 (hide yes) 零计。
    for frag in (
            '(gr_text_box "T" (start 0 0) '
            '(end 10 5) (layer "Edge.Cuts") '
            '(uuid "t-xo") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
            '(hide bogus extra))',
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(fp_text_box "T" (start 0 0) '
            '(end 10 5) (layer "Edge.Cuts") '
            '(uuid "t-xo") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
            '(hide bogus extra)))',
            '(gr_line (start 0 0) (end 10 0) '
            '(stroke (width 0)) (uuid "t-xp") '
            '(layer "Edge.Cuts") '
            '(hide bogus extra))',
            '(gr_arc (start 0 0) (mid 5 5) '
            '(end 10 0) (stroke (width 0)) '
            '(fill none) (layer "Edge.Cuts") '
            '(uuid "t-xp") (hide bogus extra))',
            '(gr_circle (center 0 0) (end 5 0) '
            '(stroke (width 0)) (fill none) '
            '(layer "Edge.Cuts") (uuid "t-xp") '
            '(hide bogus extra))',
            '(gr_poly (pts (xy 0 0) (xy 10 0) '
            '(xy 10 5)) (stroke (width 0)) '
            '(fill none) (layer "Edge.Cuts") '
            '(uuid "t-xp") (hide bogus extra))',
            '(gr_rect (start 0 0) (end 10 5) '
            '(stroke (width 0)) (fill none) '
            '(layer "Edge.Cuts") (uuid "t-xp") '
            '(hide bogus extra))'):
        board, _scan = _vw_parse(_VW_HEAD + frag + ')')
        assert board.board_edge_unknown_count == 2, frag
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0) '
        '(hide yes)))'))
    assert board.board_edge_unknown_count == 0


def test_wn_board_edge_dimension_gr_text_necessity():
    # Round WN：板框 dimension gr_text 必备
    # 性披露。合成证明改前嵌套文本整体缺失
    # 整段静默 unknown 为零。现缺 gr_text 计
    # 一（同 WM format/style 口径），在场显
    # 式非 Edge.Cuts 不计缺失，非 Edge.Cuts
    # dimension 不计数。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            f'(layer "{layer}") (uuid "d-wn") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            + inner + '))')

    board, scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    board, scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    assert scan["board_edge_unknown_count"] == 1
    # 五节点全缺逐个计五（WO 含 uuid、WR 含 height）；重复 gr_text 计一
    # 且内部照核；显式非板框层在场不计缺失。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(dimension (type aligned) '
        '(layer "Edge.Cuts") '
        '(pts (xy 0 0) (xy 10 0))))'))
    assert board.board_edge_unknown_count == 5
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(gr_text "U" (uuid "t-xn") (at bogus 0) '
        '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "F.SilkS"))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(
        dim('', layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    # pts 首合法胜仲裁（WN 追加，DeepSeek 席
    # 残留）：畸形首 pts 后合法 pts 照核点不
    # 足；首合法 pts 点不足不被后续合法救回。
    def leader(pts):
        return _VW_HEAD + (
            '(dimension (type leader) '
            '(layer "Edge.Cuts") (uuid "d-wn") '
            + pts + ' '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    # 畸形点一 + 重复 pts 一 + 点不足一。
    board, _scan = _vw_parse(leader(
        '(pts (bogus 1)) (pts (xy 0 0))'))
    assert board.board_edge_unknown_count == 3
    # 畸形点一 + 重复一，合法两点足额。
    board, _scan = _vw_parse(leader(
        '(pts (bogus 1)) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 2
    # 首合法一点不足一 + 重复一。
    board, _scan = _vw_parse(leader(
        '(pts (xy 0 0)) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 2


def test_wo_via_unknown_subnodes():
    # Round WO：via 未知子节点完整性披露。
    # 合成证明改前未知附属/空节点整段静默、
    # uuid/locked 值槽畸形零信号、整 via 丢
    # 弃时未知类型 token 静默。现逐项计新键
    # via_unknown_count，合法附属零计数、
    # scan 不虚构键，裸标量仍计类型账。
    def via(extra="", pre=""):
        return _VW_HEAD + (
            f'(via {pre}(at 5 5) (size 0.8) '
            '(drill 0.4) (layers "F.Cu" "B.Cu") '
            f'(net 1 "GND") {extra}))')

    board, scan = _vw_parse(via(
        '(uuid "v-1") (locked yes) '
        '(tstamp 123) (free)'))
    assert len(board.vias) == 1
    assert board.via_unknown_count == 0
    assert "via_unknown_count" not in scan
    board, _scan = _vw_parse(via(
        '', pre="micro "))
    assert board.vias[0].via_type == "micro"
    assert board.via_unknown_count == 0
    assert board.via_unknown_type_count == 0
    # 未知子节点/空节点逐个计；uuid 数值+
    # 多余、locked 畸形+多余、tstamp 空、
    # free 多余、重复 uuid 逐项计，绑定不变。
    board, scan = _vw_parse(via(
        '(bogus 1) () (uuid 42 extra) '
        '(locked bogus extra) (tstamp) '
        '(free yes) (uuid "v-2")'))
    # bogus/空/uuid 数值/uuid 多余/locked
    # 畸形/locked 多余/tstamp 空/free 多余/
    # 重复 uuid = 9。
    assert board.via_unknown_count == 9
    assert scan["via_unknown_count"] == 9
    assert len(board.vias) == 1
    # 裸标量只计类型账不叠加；整 via 丢弃
    # 时未知子节点与未知类型仍有信号。
    board, _scan = _vw_parse(via('stray'))
    assert board.via_unknown_count == 0
    assert board.via_unknown_type_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(via bogus (at bogus 5) (size 0.8) '
        '(net 1 "GND") (bogus 1))'
        '(via micro (at 6 6) (size 0.8) '
        '(net 1 "GND"))'
        '(via (at 7 7) (size 0.8) '
        '(net 0 ""))'
        '(via stray (at 8 8) (size 0.8) '
        '(net 0 "")))'))
    # 首 via 畸形 at 丢弃、后两 via net 空
    # 名丢弃；未知子节点一、未知类型二
    # （bogus/stray），micro 照绑存活一。
    assert len(board.vias) == 1
    assert board.vias[0].via_type == "micro"
    assert board.via_unknown_count == 1
    assert board.via_unknown_type_count == 2
    assert board.via_at_unknown_count == 1
    # tstamp 空/纯空白串计畸形、uuid 纯数
    # 值串计畸形（WO，WN 交叉残留）：via 与
    # segment 同口径，合法 tstamp/uuid 对照
    # 零计数（上文 clean 形态）。
    board, _scan = _vw_parse(via(
        '(tstamp "") (uuid "42")'))
    assert board.via_unknown_count == 2
    board, _scan = _vw_parse(via(
        '(tstamp " ")'))
    assert board.via_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(segment (start 0 0) (end 10 0) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND") (tstamp "") '
        '(uuid "42"))'
        '(segment (start 0 5) (end 10 5) '
        '(width 0.2) (layer "F.Cu") '
        '(net 1 "GND") (tstamp 123) '
        '(uuid "u-9"))'
        ')'))
    assert board.trace_unknown_count == 2
    assert len(board.traces) == 2


def test_wo_board_edge_dimension_layer_uuid_necessity():
    # Round WO：板框 dimension layer/uuid 必
    # 备性披露。合成证明改前缺 uuid 整段静
    # 默、缺/空/数值 layer 整条不可见与合法
    # 非板框层不可区分。现缺 uuid 计一入同
    # 账，缺/畸形 layer 计一（缺 uuid 另计
    # 一）不计条数，合法非 Edge.Cuts 不计数。
    def dim(layer='(layer "Edge.Cuts") ',
            uuid='(uuid "d-wo") '):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            + layer + uuid
            + '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    board, scan = _vw_parse(dim())
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 缺 uuid 计一；空 uuid 已计一不叠加必
    # 备性；重复 uuid 计一内部照核。
    board, scan = _vw_parse(dim(uuid=""))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 1
    assert scan["board_edge_unknown_count"] == 1
    board, _scan = _vw_parse(
        dim(uuid='(uuid) '))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        uuid='(uuid "a") (uuid 42) '))
    assert board.board_edge_unknown_count == 2
    # 缺 layer 计一不计条数；缺 layer+uuid
    # 计二；空/数值 layer 同缺 layer 口径。
    for layer, uuid, want in (
            ("", '(uuid "d") ', 1),
            ("", "", 2),
            ('(layer) ', '(uuid "d") ', 1),
            ('(layer) ', "", 2),
            ('(layer 44) ', '(uuid "d") ', 1),
            ('(layer (bogus)) ', "", 2)):
        board, _scan = _vw_parse(
            dim(layer=layer, uuid=uuid))
        assert board.board_edge_dimension_count \
            == 0, (layer, uuid)
        assert board.board_edge_unknown_count \
            == want, (layer, uuid)
    # 合法非 Edge.Cuts 层缺 uuid 亦不计数；
    # 多余 token 里 Edge.Cuts 照核、缺 uuid
    # 与多余 token 逐项计二。
    board, _scan = _vw_parse(dim(
        layer='(layer "F.SilkS") ', uuid=""))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        layer='(layer "F.SilkS" "Edge.Cuts") ',
        uuid=""))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 2


def test_wp_pad_unknown_subnodes():
    # Round WP：pad 未知子节点完整性披露。
    # 合成证明改前真洞：layers/net/at/size
    # 仲裁只核已知节点，未知附属 (bogus 1)、
    # 裸标量 stray、空节点 () 与 uuid/locked
    # 值槽畸形整段静默（WN/WO 只扩 segment/
    # arc/via）。现逐项计 pad_unknown_count
    # 入白名单动态入 scan，合法附属零计数，
    # 整焊盘丢弃时仍有信号，绑定口径不变。
    # 合法附属全形态零计数、scan 不虚构键：
    # uuid/locked 裸声明/tstamp/pinfunction/
    # pintype/property/zone_connect/thermal/
    # remove_unused_layers/keep_end_layers。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(uuid "p-wp") (locked) (tstamp 123) '
        '(pinfunction "A") (pintype "passive") '
        '(property pad_prop_heatsink) '
        '(zone_connect 1) (thermal_width 0.5) '
        '(thermal_gap 0.5) '
        '(remove_unused_layers no) '
        '(keep_end_layers yes))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 0
    assert "pad_unknown_count" not in scan
    # 未知子节点/裸标量/空节点逐个计，uuid
    # 数值一、locked 畸形一：共五，焊盘照绑。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(bogus 1) stray () (uuid 123) '
        '(locked bogus))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 5
    assert scan["pad_unknown_count"] == 5
    # 重复 uuid/locked/tstamp 计一且内部照
    # 核：重复 uuid 一+内部数值一、重复
    # locked 一+内部畸形一、tstamp 空串一+
    # 重复一+多余一，共七。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(uuid "a") (uuid 42) (locked yes) '
        '(locked bogus) (tstamp "") '
        '(tstamp 1 extra))))')
    board, _scan = _vw_parse(text)
    assert board.pad_unknown_count == 7
    # 整焊盘丢弃（at 畸形）时未知子节点仍
    # 计数：bogus 一 + 裸标量一，malformed
    # 丢弃计一分账。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at bogus 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND") (bogus 1) stray)))')
    board, _scan = _vw_parse(text)
    assert len(board.pads) == 0
    assert board.pad_unknown_count == 2
    assert board.malformed_footprint_pad_count == 1


def test_wp_board_edge_dimension_type_pts_necessity():
    # Round WP：板框 dimension type/pts 必备
    # 性披露。合成证明改前真洞：type 节点整
    # 体缺失整段静默（bogus type 计一、缺
    # type 零计数），aligned/orthogonal/
    # diameter 的 pts 缺失或合法点不足亦静
    # 默（WL 只扩 leader/center/radial）。
    # 现缺 type 计一入同账，全类型 pts 缺失
    # 计一、首合法 pts 点不足计一（center
    # 须一点、余须两点），无合法 type 不猜
    # pts 必备集，非 Edge.Cuts 不计数。
    # WO 交叉残留：缺/畸形 layer 分支已存在
    # uuid 空/畸形/重复同 WE 口径逐项计。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(dimension {inner} (uuid "d-wp") '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            f'(layer "{layer}")))')

    # 合法 aligned 两点零计数。
    board, scan = _vw_parse(dim(
        '(type aligned) (height 2) (pts (xy 0 0) (xy 1 1))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 缺 type 计一（pts 在场不叠加）；缺
    # type+缺 pts 只计缺 type 一（不猜必备
    # 集）；bogus type 已计一不叠加必备性。
    board, _scan = _vw_parse(dim(
        '(pts (xy 0 0) (xy 1 1))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim('(type bogus)'))
    assert board.board_edge_unknown_count == 1
    # aligned/orthogonal/diameter 缺 pts、
    # 一点点不足各计一（WR 起 aligned 另
    # 缺 height 一、orthogonal 另缺
    # height/orientation 二）；center 一点
    # 合法零计数、缺 pts 计一。
    for dim_type, want in (("aligned", 2),
                           ("orthogonal", 3),
                           ("diameter", 1)):
        board, _scan = _vw_parse(dim(
            f'(type {dim_type})'))
        assert board.board_edge_unknown_count \
            == want, dim_type
        board, _scan = _vw_parse(dim(
            f'(type {dim_type}) (pts (xy 0 0))'))
        assert board.board_edge_unknown_count \
            == want, dim_type
    board, _scan = _vw_parse(dim(
        '(type center) (pts (xy 0 0))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim('(type center)'))
    assert board.board_edge_unknown_count == 1
    # pts 全畸形只计畸形点不叠加点不足；
    # 空 pts 计一不叠加（WL/WN 分账不变）。
    board, _scan = _vw_parse(dim(
        '(type aligned) (height 2) (pts (bogus) stray)'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(type aligned) (height 2) (pts)'))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 缺 type/pts 不计数。
    board, _scan = _vw_parse(dim(
        '', layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    # WO 残留：缺 layer + 空 uuid 计二（layer
    # 一+uuid 空一）；缺 layer + 数值 uuid
    # 计二；缺 layer + 重复 uuid（合法+数值）
    # 计三（layer 一+重复一+数值一）；缺
    # layer + uuid 多余 token 计二。
    def dim_no_layer(uuid):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            f'{uuid} (pts (xy 0 0) (xy 1 1)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    for uuid, want in (("(uuid)", 2),
                       ("(uuid 42)", 2),
                       ('(uuid "a") (uuid 42)', 3),
                       ('(uuid "a" extra)', 2),
                       ('(uuid "a")', 1)):
        board, _scan = _vw_parse(dim_no_layer(uuid))
        assert board.board_edge_dimension_count \
            == 0, uuid
        assert board.board_edge_unknown_count \
            == want, uuid


def test_wq_footprint_unknown_subnodes():
    # Round WQ：footprint 未知子节点完整性
    # 披露。合成证明改前真洞：at/layer/
    # property/attr/pad 仲裁只核已知节点，
    # 未知附属 (bogus 1)、裸标量 stray、空
    # 节点 () 与 uuid/locked/tstamp 值槽
    # 畸形整段静默（WN/WO/WP 只扩
    # segment/arc/via/pad）。现逐项计
    # footprint_unknown_count 入白名单动
    # 态入 scan，合法附属零计数，绑定不变。
    # WP 交叉残留：pad chamfer_ratio/
    # chamfer/die_length 合法入集零计数，
    # pad 直挂 offset 计未知一；短 pad
    # (pad "1")/(pad) 不崩、malformed 计
    # 一；裸标量 type 双计口径（头后裸标量
    # 只入 pad_unknown 一）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(descr "d") (tags "t") (uuid "f-wq") '
        '(locked) (tstamp 123) (path "/a") '
        '(sheetname "S") (sheetfile "s.sch") '
        '(autoplace_cost90 1) '
        '(autoplace_cost180 2) '
        '(model "m.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 1)) '
        # XF：model 补 offset/scale/rotate
        # 全形态保零计数（必备性披露）。
        '(attr smd) '
        # XB：property 补 at/layer/effects
        # 全形态保零计数（必备性披露）。
        '(property "Reference" "R1" (at 0 1) '
        '(layer "F.SilkS") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))) '
        '(fp_text user "U" (at 0 0) '
        '(layer "F.SilkS")) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(chamfer_ratio 0.2) '
        '(chamfer top_left) '
        '(die_length 0.5))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 0
    assert "footprint_unknown_count" not in scan
    assert board.pad_unknown_count == 0
    # 未知子节点/裸标量/空节点逐个计，uuid
    # 数值一、locked 畸形一、tstamp 空一：
    # 共六，焊盘照绑；pad 直挂 offset 一 +
    # 头后裸标量 smd 一入 pad_unknown 二。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(bogus 1) stray () (uuid 123) '
        '(locked bogus) (tstamp) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(offset 0.1 0) smd)))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 6
    assert scan["footprint_unknown_count"] == 6
    assert board.pad_unknown_count == 2
    # 重复 uuid/locked/tstamp 计一且内部照
    # 核：重复 uuid 一+内部数值一、重复
    # locked 一+内部畸形一、tstamp 空串一+
    # 重复一+多余一，共七。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(uuid "a") (uuid 42) (locked yes) '
        '(locked bogus) (tstamp "") '
        '(tstamp 1 extra) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 7
    # 短 pad 不崩：(pad "1")/(pad) 整焊盘
    # 丢弃 malformed 各计一、无焊盘绑定，
    # footprint 未知零计数不虚构。
    for frag in ('(pad "1")', '(pad)'):
        text = _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {frag}))')
        board, _scan = _vw_parse(text)
        assert len(board.pads) == 0, frag
        assert board.malformed_footprint_pad_count \
            == 1, frag
        assert board.footprint_unknown_count == 0


def test_wq_board_edge_dimension_effects_necessity():
    # Round WQ：板框 dimension effects 节点
    # 必备性披露。合成证明改前真洞：嵌套
    # gr_text 的 effects 只核在场时内部偏
    # 差，节点整体缺失整段静默 unknown 为
    # 零（KiCad 规范 dimension 嵌套 gr_text
    # 恒写 effects）。现受核嵌套 gr_text 缺
    # effects 逐个计一入同账，显式非
    # Edge.Cuts 层不计，gr_text 缺失不叠
    # 加，非 Edge.Cuts dimension 不计数。
    def dim(gr_text, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            f'(layer "{layer}") (uuid "d-wq") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            + gr_text + '))')

    # 合法 effects 在场零计数、scan 不虚构。
    board, scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # 缺 effects 计一 + 缺 render_cache
    # 计一（XQ），共二；无 layer 继承照
    # 核同二；空 effects 在场只计内部空
    # 一 + 缺 render_cache 一，共二。
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts"))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (effects))'))
    assert board.board_edge_unknown_count == 2
    # 重复 gr_text 各缺 effects/render_
    # cache 逐个计四 + 重复计一，共五；
    # 显式非板框层缺
    # effects 不计；gr_text 缺失只计一不叠
    # 加 effects；非 Edge.Cuts 不计数。
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts")) '
        '(gr_text "U" (uuid "t-xn") (at 1 1) '
        '(layer "Edge.Cuts"))'))
    assert board.board_edge_unknown_count == 5
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "F.SilkS"))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(gr_text "T" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts"))',
        layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wr_footprint_descr_tags_model():
    # Round WR：footprint descr/tags/model
    # 值槽完整性披露。合成证明改前真洞：
    # WQ 只核子节点名，三节点值槽畸形
    # (descr 123 extra)/(tags)/(model 42
    # (bogus 1) (offset (xyz 1 x)) stray)
    # 整段静默 footprint_unknown 为零。
    # 现逐项计同账：descr/tags 单字符串
    # 槽（空串/纯数值文本合法），model
    # 多节点合法、路径与 offset/scale/
    # rotate/hide/opacity 附属深核。
    # WQ 残留：property 容器内部未知披
    # 露、component_classes 白名单、
    # reference/value 非子节点名、未知
    # 节点整体只计一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(descr "0603 resistor") (tags "r smd") '
        '(component_classes "power" "analog") '
        '(property "Reference" "R1" (at 0 1 0) '
        '(layer "F.SilkS") (hide no) '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
        '(uuid "p-wr") (show_name yes)) '
        '(model "a.step" (hide yes) '
        '(offset (xyz 0 0 1)) '
        '(scale (xyz 1 1 1)) '
        '(rotate (xyz 0 0 90)) (opacity 0.5)) '
        '(model "b.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 1)) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 0
    assert "footprint_unknown_count" not in scan
    # 畸形逐项：descr 多余一、重复 descr
    # 一、tags 缺槽一、model 路径数值一、
    # 未知附属一、offset xyz 畸形 y 一 +
    # 缺 z 一、裸标量一，共八；合法第二
    # model 不计重复，焊盘照绑。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(descr 123 extra) (descr "dup") '
        '(tags) '
        '(model 42 (bogus 1) '
        '(offset (xyz 1 x)) stray) '
        '(model "ok.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 1)) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 8
    assert scan["footprint_unknown_count"] == 8
    # 空串 descr/tags 合法零计数；列表槽
    # descr 一、tags 多余一、空 model 路
    # 径缺一、hide 畸形一、opacity 负一、
    # scale 裸标量一 + 缺 xyz 一、rotate 重复 xyz
    # 一、component_classes 空串一 +
    # 列表槽一、重复 component_classes
    # 一，共十一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(descr "") (tags "")) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(descr (nested)) (tags "t" extra) '
        '(model "" (hide bogus) (opacity -1) '
        '(scale 1) '
        '(rotate (xyz 0 0 0) (xyz 1 1 1))) '
        '(component_classes "" (nested)) '
        '(component_classes "x")))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 11
    # property 容器内部：未知附属一、at
    # 畸形坐标一、layer 数值一、重复
    # hide 一 + 内部畸形一、show_name
    # 畸形一，XB 缺 effects 必备一，共七
    # 入 footprint_unknown；
    # 额外裸标量只入 property 冲突账一
    # 不双计。未知节点整体只计一（内部
    # 嵌套不展开）；reference/value 直挂
    # 非子节点名各计一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(property "Reference" "R1" stray '
        '(bogus 1) (at bogus 0) (layer 123) '
        '(hide yes) (hide bogus) '
        '(show_name maybe)) '
        '(bogus (nested deep) extra) '
        '(reference "R1") (value "10k") '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert len(board.pads) == 1
    # 七 + 未知节点一 + reference/value
    # 各一 = 十（XB 更新）。
    assert board.footprint_unknown_count == 10
    assert board.footprint_property_conflict_count \
        == 1


def test_wr_board_edge_dimension_height_orientation():
    # Round WR：板框 dimension height/
    # orientation 随 type 必备性披露。合
    # 成证明改前真洞：aligned 缺 height、
    # orthogonal 缺 height/orientation、
    # aligned/diameter 错挂专属槽整段静
    # 默 unknown 为零（WL 只判 leader/
    # center/radial）。现缺必备槽逐个计
    # 一、错挂槽逐个计一入同账，空必备
    # 槽只计值槽空一，无合法 type 不猜，
    # 非 Edge.Cuts 不计数。WQ 残留：数
    # 值/空 layer token 与继承分账 pin。
    def dim(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(dimension {inner} '
            f'(layer "{layer}") (uuid "d-wr") '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    # 合法三形态零计数：aligned 带
    # height、orthogonal 带 height+
    # orientation、diameter 三槽皆无。
    for inner in (
            '(type aligned) (height 2) '
            '(pts (xy 0 0) (xy 10 0))',
            '(type orthogonal) (height 2) '
            '(orientation 0) '
            '(pts (xy 0 0) (xy 10 0))',
            '(type diameter) '
            '(pts (xy 0 0) (xy 10 0))'):
        board, scan = _vw_parse(dim(inner))
        assert board.board_edge_dimension_count \
            == 1
        assert board.board_edge_unknown_count == 0
        assert "board_edge_unknown_count" \
            not in scan
    # 缺必备槽：aligned 缺 height 一；
    # orthogonal 缺两槽二、只缺
    # orientation 一；空 height 节点存
    # 在只计值槽空一不叠加缺失。
    board, _scan = _vw_parse(dim(
        '(type aligned) (pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type orthogonal) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(type orthogonal) (height 2) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type aligned) (height) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    # 错挂槽逐个计：aligned 挂
    # orientation/leader_length 二、
    # orthogonal 挂 leader_length 一、
    # diameter 挂三槽三。
    board, _scan = _vw_parse(dim(
        '(type aligned) (height 2) '
        '(orientation 0) (leader_length 1) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(type orthogonal) (height 2) '
        '(orientation 1) (leader_length 1) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    board, scan = _vw_parse(dim(
        '(type diameter) (height 2) '
        '(orientation 0) (leader_length 1) '
        '(pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 3
    assert scan["board_edge_unknown_count"] == 3
    # 无合法 type 不猜必备集（只计 type
    # 畸形一）；非 Edge.Cuts 不计数。
    board, _scan = _vw_parse(dim(
        '(type bogus) (pts (xy 0 0) (xy 10 0))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(type aligned) (pts (xy 0 0) (xy 10 0))',
        layer="F.SilkS"))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    # 数值/空 layer token 分账：嵌套
    # gr_text (layer 123)/(layer "") 无
    # 合法层名继承 Edge.Cuts 照核，layer
    # 畸形各计一；显式非板框层 + 数值/
    # 空多余 token 整段跳过但 token 逐
    # 个计一，内部 bogus 不计。
    def dim_nested(gr_text):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-wr") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            + gr_text + '))')

    for layer in ('(layer 123)', '(layer "")'):
        board, _scan = _vw_parse(dim_nested(
            '(gr_text "T" (uuid "t-xn") (at 0 0) ' + layer +
            ' (effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'))
        assert board.board_edge_unknown_count \
            == 1, layer
    for layer in ('(layer "F.SilkS" 123)',
                  '(layer "F.SilkS" "")'):
        board, _scan = _vw_parse(dim_nested(
            '(gr_text "T" (uuid "t-xn") (at 0 0) ' + layer +
            ' (bogus 1) '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'))
        assert board.board_edge_unknown_count \
            == 1, layer


def test_wr_deepseek_wm_wq_residuals():
    # Round WR 追加（Discovery DeepSeek 席
    # WM-WQ 评审四条真 bug）：B1 margins
    # 共享白名单过宽、B2 _trace_point 重
    # 复计数门控于合法点、B3 无体节点零
    # 披露、B4 pad/footprint 头移位吞节
    # 点。各补 pin，绑定口径不变。
    # B1：非 text_box margins 逐个计未知
    # 一（gr_text/dimension/gr_line/
    # fp_text）；text_box 合法 margins 零
    # 计数、重复 margins 计一且内部照核
    # （第二 margins 四槽畸形逐槽计）。
    for frag in (
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") '
            '(margins 1 2 3 4) '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))',
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d") (pts (xy 0 0) (xy 1 1)) '
            '(margins 1 2 3 4) '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))',
            '(gr_line (start 0 0) (end 1 1) '
            '(layer "Edge.Cuts") (uuid "t-xp") '
            '(margins 1 2 3 4) '
            '(stroke (width 0.1)))'):
        board, _scan = _vw_parse(_VW_HEAD + frag + ')')
        assert board.board_edge_unknown_count \
            == 1, frag[:30]
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") (margins 1 2 3 4) '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'
        ')'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") '
        '(margins 1 2 3 4) (margins x) '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))'
        ')'))
    # 重复一 + 第二 margins 畸形槽一 +
    # 缺三槽三，共五。
    assert board.board_edge_unknown_count == 5
    # B2：重复按 N-1 独立计——双畸形
    # start 畸形二 + 重复一 = 三；畸形+
    # 合法畸形一 + 重复一 = 二且照绑；
    # 三畸形畸形三 + 重复二 = 五。
    for frag, want, traces in (
            ('(segment (start bogus 0) '
             '(start bogus 1) (end 1 1) '
             '(width 0.2) (layer "F.Cu") '
             '(net 1))', 3, 0),
            ('(segment (start bogus 0) '
             '(start 0 0) (end 1 1) '
             '(width 0.2) (layer "F.Cu") '
             '(net 1))', 2, 1),
            ('(segment (start bogus 0) '
             '(start bogus 1) (start bogus 2) '
             '(end 1 1) (width 0.2) '
             '(layer "F.Cu") (net 1))', 5, 0)):
        board, _scan = _vw_parse(
            _VW_HEAD + frag + ')')
        assert board.trace_point_unknown_count \
            == want, frag[:30]
        assert len(board.traces) == traces
    # B3：无体 (segment)/(arc)/(via)/
    # (footprint) 逐个计入各自 unknown
    # 账一，不绑定；scan 动态入键。
    board, scan = _vw_parse(_VW_HEAD + (
        '(segment) (arc) (via) (footprint))'))
    assert board.trace_unknown_count == 2
    assert board.via_unknown_count == 1
    assert board.footprint_unknown_count == 1
    assert scan["trace_unknown_count"] == 2
    assert scan["via_unknown_count"] == 1
    assert scan["footprint_unknown_count"] == 1
    assert len(board.traces) == 0
    assert len(board.vias) == 0
    assert len(board.footprints) == 0
    # B4：footprint 名槽列表节点计
    # footprint_unknown 一（冲突账另计
    # 一）；pad 头槽列表逐个计
    # pad_unknown（shape 槽 at 一、移位
    # rect 标量另计一共二），焊盘照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 1
    assert board.footprint_property_conflict_count \
        == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd (bogus 1) '
        'rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))'))
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 2


def test_ws_footprint_path_sheet_autoplace():
    # Round WS：footprint path/sheetname/
    # sheetfile/autoplace_cost90/180 值槽
    # 完整性披露。合成证明改前真洞：WQ
    # 只核子节点名，五节点值槽畸形
    # (path 123 extra)/(sheetname)/
    # (sheetfile (bogus))/
    # (autoplace_cost90 bogus extra)/
    # (autoplace_cost180 -5) 整段静默
    # footprint_unknown 为零。现逐项计
    # 同账：三字符串槽单槽（空串/纯数
    # 值文本合法），autoplace 两槽单非
    # 负有限数，重复计一且内部照核。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(path "/uuid-a/uuid-b") '
        '(sheetname "Sheet") '
        '(sheetfile "sheet.kicad_sch") '
        '(autoplace_cost90 10) '
        '(autoplace_cost180 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 0
    assert "footprint_unknown_count" not in scan
    # 畸形逐项：path 多余一、sheetname
    # 缺槽一、sheetfile 列表槽一、
    # autoplace90 畸形一 + 多余一、
    # autoplace180 负一、重复 path 一、
    # 重复 sheetname 一，共八；焊盘照绑。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(path 123 extra) (sheetname) '
        '(sheetfile (bogus)) '
        '(autoplace_cost90 bogus extra) '
        '(autoplace_cost180 -5) '
        '(path "/a") (sheetname "S") '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 8
    assert scan["footprint_unknown_count"] == 8
    # 空串/纯数值文本三槽合法零计数；
    # autoplace 缺槽一、列表槽一、重复
    # 一且内部畸形一，共四。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(path "") (sheetname "123") '
        '(sheetfile "")) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(autoplace_cost90) '
        '(autoplace_cost180 (nested)) '
        '(autoplace_cost90 bogus)))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 4


def test_ws_board_edge_text_box_necessity():
    # Round WS：板框 text_box start/end/
    # effects 节点必备性披露。合成证明
    # 改前真洞：WG/WH 只核在场角点值
    # 槽与 effects 内部，节点整体缺失
    # 整段静默——(gr_text_box "hi"
    # (layer "Edge.Cuts")) 条数一、
    # unknown 零。现缺失逐个计一同账，
    # 空节点在场只计值槽畸形，非板框
    # 不计数，margins 可选不虚构。
    text = _VW_HEAD + (
        '(gr_text_box "hi" (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text_box "hi" (start 0 0) '
        '(end 10 5) (layer "Edge.Cuts") '
        '(uuid "t-xo") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 0
    # gr 缺五节点计五、fp 只 start 缺
    # end/effects/uuid/render_cache 计
    # 四，共九（XO uuid、XQ render_
    # cache 必备，WS 时共五）；非板框
    # 缺节点不计数不计条。
    text = _VW_HEAD + (
        '(gr_text_box "hi" (layer "Edge.Cuts")) '
        '(gr_text_box "hi" (layer "F.SilkS")) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text_box "hi" (start 0 0) '
        '(layer "Edge.Cuts"))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 9
    # 空 start/end 在场不计缺失、只计
    # 值槽畸形各二，effects/render_
    # cache 在场合法，缺 uuid 一
    # （XO），共五；重复 start 计一且
    # 内部照核（畸形坐标一）+ 缺 uuid
    # 一，共三。
    text = _VW_HEAD + (
        '(gr_text_box "hi" (start) (end) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(gr_text_box "hi" (start 0 0) '
        '(start bogus 0) (end 10 5) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 8


def test_ws_wr_kimi_residuals():
    # Round WS 追加残留：WR 交叉三项 +
    # Discovery Kimi 席空节点崩溃指控。
    # Kimi 指 dimension 空 (type) 节点
    # IndexError——现行树首合法 type 扫
    # 描自 WL 起带 len 守卫，空必备节点
    # 全形态不崩逐项计数 pin 于此：
    # 合法 dimension 逐一换空节点，
    # type/height/layer/uuid/pts/format/
    # style/effects（嵌套 gr_text 内）各
    # 计一，gr_text 空计四（文本缺失 +
    # at/effects/uuid 必备性，WT/XN
    # 口径）。
    parts = {
        "type": "(type aligned)",
        "height": "(height 2)",
        "layer": '(layer "Edge.Cuts")',
        "uuid": '(uuid "d-ws")',
        "pts": "(pts (xy 0 0) (xy 10 0))",
        "format": '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes))',
        "style": "(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))",
        "gr_text": (
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))')}

    def dim(**kw):
        merged = dict(parts)
        merged.update(kw)
        return _VW_HEAD + (
            "(dimension "
            + " ".join(merged.values()) + "))")

    board, _scan = _vw_parse(dim())
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    for name in ("type", "height", "layer",
                 "uuid", "pts", "format", "style"):
        board, _scan = _vw_parse(
            dim(**{name: f"({name})"}))
        assert board.board_edge_unknown_count == 1, name
    board, _scan = _vw_parse(dim(
        gr_text=(
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") (effects))')))
    assert board.board_edge_unknown_count == 2
    # 空 gr_text 计五：文本缺失 + at/
    # effects/uuid/render_cache 必备性
    # 各一（WT/XN/XQ，WS 时计二）。
    board, _scan = _vw_parse(dim(gr_text="(gr_text)"))
    assert board.board_edge_unknown_count == 5
    # WR 残留一 pad 头三槽畸形标量：shape
    # 未知标量计 pad_unknown 一（整焊盘
    # 无铜不再静默），编号纯空白计一，
    # 空串编号合法零计，type 未知只入
    # VR type 账不双计。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd bogus (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad " " smd rect (at 5 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND")) '
        '(pad "" np_thru_hole circle (at 10 0) '
        '(size 1 1) (drill 0.5) '
        '(layers "*.Cu")) '
        '(pad "2" bogus rect (at 15 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert board.pad_unknown_count == 2
    assert board.footprint_unknown_pad_type_count == 1
    # WR 残留二 opacity 上限收紧 [0,1]：
    # 1 合法零计，超一计一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(model "a.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 1)) '
        '(model "b.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 1.5))))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 1
    # WR 残留三 property 头槽列表占位分
    # 账：名槽被 (at ...) 占位只计冲突
    # 账一，footprint_unknown 不双计、
    # 内部不深核。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(property (at 0 0) "R1")))')
    board, _scan = _vw_parse(text)
    assert board.footprint_property_conflict_count == 1
    assert board.footprint_unknown_count == 0


def test_wt_footprint_zone_thermal_tie_private_slots():
    # Round WT：footprint zone_connect/
    # thermal_width/thermal_gap/net_tie_
    # pad_groups/duplicate_pad_numbers_
    # are_jumpers/private_layers/allow_
    # soldermask_bridges/embedded_fonts
    # 值槽完整性披露。合成证明改前真洞：
    # WQ 只核子节点名，八节点值槽畸形
    # 整段静默 footprint_unknown 为零。
    # 现逐项计同账：zone_connect 单 0-3
    # 整数、thermal 两槽单非负有限数、
    # net_tie 一至多非空字符串组、
    # private_layers 一至多非空非数值层
    # 名、三旗标裸声明或单 yes/no，重复
    # 计一且内部照核。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(zone_connect 1) (thermal_width 0.5) '
        '(thermal_gap 0) '
        '(net_tie_pad_groups "1,2" "3,4") '
        '(duplicate_pad_numbers_are_jumpers yes) '
        '(private_layers "User.1" "User.2") '
        '(allow_soldermask_bridges no) '
        '(embedded_fonts) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 0
    assert "footprint_unknown_count" not in scan
    # 畸形逐项：zone bogus 一 + 多余一、
    # thermal_width 负一、thermal_gap 缺
    # 槽一、net_tie 列表槽一、jumpers
    # maybe 一、private 数值一、bridges
    # maybe 一、embedded maybe 一，共九；
    # 焊盘照绑。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(zone_connect bogus extra) '
        '(thermal_width -1) (thermal_gap) '
        '(net_tie_pad_groups (bogus)) '
        '(duplicate_pad_numbers_are_jumpers maybe) '
        '(private_layers 123) '
        '(allow_soldermask_bridges maybe) '
        '(embedded_fonts maybe) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 9
    assert scan["footprint_unknown_count"] == 9
    # 边界：zone 0/3 合法、4/1.5 畸形各
    # 一；net_tie/private 缺槽各一、空串
    # token 各一且重复各一；重复 zone 一
    # 且内部畸形一、重复 embedded 一，
    # 共十一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(zone_connect 0)) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(zone_connect 3) (zone_connect bogus) '
        '(embedded_fonts yes) '
        '(embedded_fonts yes)) '
        '(footprint "T" (layer "F.Cu") (at 10 0) '
        '(zone_connect 4)) '
        '(footprint "U" (layer "F.Cu") (at 15 0) '
        '(zone_connect 1.5) '
        '(net_tie_pad_groups) '
        '(net_tie_pad_groups "") '
        '(private_layers) '
        '(private_layers "")))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 11


def test_wt_board_edge_text_at_effects_necessity():
    # Round WT：板框 gr_text/fp_text at/
    # effects 节点必备性披露。合成证明改
    # 前真洞：只核在场 at 值槽与 effects
    # 内部，节点整体缺失整段静默——
    # (gr_text "hi" (layer "Edge.Cuts"))
    # 条数一、unknown 零。现缺失逐个计
    # 一同账，空节点在场只计值槽畸形，
    # 非板框不计数。
    text = _VW_HEAD + (
        '(gr_text "hi" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text reference "R1" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 0
    # gr 缺三节点计三、fp 只 at 缺
    # effects/render_cache 计二，共五
    # （XQ render_cache 必备）；非板框
    # 缺节点不计数
    # 不计条。
    text = _VW_HEAD + (
        '(gr_text "hi" (uuid "t-xn") (layer "Edge.Cuts")) '
        '(gr_text "hi" (uuid "t-xn") (layer "F.SilkS")) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_text reference "R1" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts"))))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 2
    assert board.board_edge_unknown_count == 5
    # 空 at 在场不计缺失、只计值槽畸形
    # 二，effects/render_cache 在场合
    # 法；空 effects 在场计一 + 缺
    # render_cache 一、at 在场合法，共
    # 四。重复
    # at 计一且内部照核（畸形坐标一），
    # effects 在场，共二。
    text = _VW_HEAD + (
        '(gr_text "hi" (uuid "t-xn") (at) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
        '(gr_text "hi" (uuid "t-xn") (at 0 0) '
        '(layer "Edge.Cuts") (effects)) '
        '(gr_text "hi" (uuid "t-xn") (at 0 0) (at bogus 0) '
        '(layer "Edge.Cuts") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)))')
    board, _scan = _vw_parse(text)
    assert board.board_edge_text_count == 3
    assert board.board_edge_unknown_count == 6


def test_wt_ws_residuals():
    # Round WT 追加 WS 交叉验证窄残留四
    # 项 pin：path/sheetname/sheetfile 纯
    # 数值文本合法口径明示（WS 注释已
    # 明示、此处逐槽 pin 不收紧）；opacity
    # 负数/多槽逐项计；property 值槽列表
    # /缺失只计冲突账不双计；pad shape
    # 缺失计 malformed 账、shape 槽畸形计
    # pad_unknown 账，两账分工不双计。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(path "123") (sheetname "456") '
        '(sheetfile "789")))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 0
    # opacity 负一、多槽 extra 一，共二
    # （超一已 WS pin、1 合法已 pin）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(model "a.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity -0.5)) '
        '(model "b.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)) (hide no) (opacity 0.5 extra))))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 2
    # property 值槽列表占位/值槽缺失各计
    # 冲突账一，footprint_unknown 不双计
    # （名槽列表已 WS pin）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(property "Reference" (bogus 1))) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(property "Reference")))')
    board, _scan = _vw_parse(text)
    assert board.footprint_property_conflict_count == 2
    assert board.footprint_unknown_count == 0
    # pad shape 缺失（头槽不足四）两焊盘
    # 计 malformed 二不入 pad_unknown；
    # shape 槽列表占位计 pad_unknown 一不
    # 入 malformed，焊盘照绑一。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd) (pad "2") '
        '(pad "3" smd (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, _scan = _vw_parse(text)
    assert board.malformed_footprint_pad_count == 2
    assert board.pad_unknown_count == 1
    assert len(board.pads) == 1


def test_wu_footprint_clearance_margins_margin_slots():
    # Round WU：footprint clearance/margins/
    # solder_mask_margin/solder_paste_margin/
    # solder_paste_margin_ratio 值槽完整性
    # 披露。合成证明改前真洞：margins 不在
    # 白名单合法反计未知一、畸形同计一无槽
    # 级归因；clearance/余量多余 token 整
    # 项只计一、已绑定后重复内部畸形整段跳
    # 过。现 margins 入白名单四槽逐槽核，
    # clearance/余量重复计一且内部照核、多
    # 余逐个计，绑定只认单合法槽首合法胜。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance 0.2) (margins 0 0.1 0.2 0.3) '
        '(solder_mask_margin 0.05) '
        '(solder_paste_margin 0.01) '
        '(solder_paste_margin_ratio -0.1) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert board.footprint_unknown_count == 0
    assert board.footprint_margin_unknown_count == 0
    assert board.footprint_clearance_unknown_count == 0
    assert board.footprints[0].clearance_mm == 0.2
    assert "footprint_unknown_count" not in scan
    # 畸形逐项：clearance 多余二不绑定；
    # margins 负/畸形/缺第四槽三；mask 空
    # 一、paste 畸形一+多余一、ratio 列表
    # 槽一，余量账共四；焊盘照绑。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance 0.2 0.3 0.4) '
        '(margins -1 bogus 0) '
        '(solder_mask_margin) '
        '(solder_paste_margin bogus extra) '
        '(solder_paste_margin_ratio (bogus)) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprints[0].clearance_mm is None
    assert board.footprint_clearance_unknown_count == 2
    assert board.footprint_unknown_count == 3
    assert board.footprint_margin_unknown_count == 4
    assert scan["footprint_unknown_count"] == 3
    # 重复内部照核：clearance 重复一+畸形
    # 一+多余一共三、首合法绑定不变；mask
    # 同三；margins 重复一+畸形槽与缺三槽
    # 四共五。空 margins 四槽全缺计四。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance 0.2) (clearance bogus extra) '
        '(solder_mask_margin 0.05) '
        '(solder_mask_margin bogus extra) '
        '(margins 0 0 0 0) (margins bogus)) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(margins)))')
    board, _scan = _vw_parse(text)
    assert board.footprints[0].clearance_mm == 0.2
    assert board.footprints[0].solder_mask_margin_mm \
        == 0.05
    assert board.footprint_clearance_unknown_count == 3
    assert board.footprint_margin_unknown_count == 3
    assert board.footprint_unknown_count == 9
    # WT 交叉残留 pin：zone_connect 整值
    # 形态 1.0/1e0 合法不收紧（同 dimension
    # 整数槽口径）；net_tie 纯数值 token 为
    # 组名文本合法；旗标首槽畸形+多余组合
    # 逐项计（maybe 一 + extra 一，embedded
    # 与 bridges 两旗标共四）。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(zone_connect 1.0) '
        '(net_tie_pad_groups 123 "4,5")) '
        '(footprint "S" (layer "F.Cu") (at 5 0) '
        '(zone_connect 1e0) '
        '(embedded_fonts maybe extra) '
        '(allow_soldermask_bridges maybe extra)))')
    board, _scan = _vw_parse(text)
    assert board.footprint_unknown_count == 4


def test_wu_board_edge_dimension_format_style_inner_necessity():
    # Round WU：板框 dimension format/style
    # 内部必备槽完整性披露。合成证明改前真
    # 洞：只核在场槽值，format 无 units、
    # style 无 thickness 整段静默。现非空节
    # 点缺必备槽计一（空节点已计一不叠
    # 加），其余槽可选不虚构，非板框不计。
    def dim(fmt, style, layer='"Edge.Cuts"'):
        return _VW_HEAD + (
            '(dimension (type aligned) (height 2) '
            '(layer ' + layer + ') (uuid "d-wu") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(gr_text "T" (uuid "t-xn") (at 0 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0)) '
            + fmt + ' ' + style + '))')
    board, _scan = _vw_parse(dim(
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes))',
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    # format 缺 units 一、style 缺 thickness
    # 一，共二（XJ style 另缺 extension 两
    # 槽，共四；XK format 另缺 suffix/
    # suppress_zeroes 两槽，共六；XL
    # format 另缺 units_format/
    # precision 两槽，共八）；空
    # format/style 各计一不叠加必备性，
    # 共二。
    board, _scan = _vw_parse(dim(
        '(format (prefix "P"))',
        '(style (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes))'))
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(dim('(format)', '(style)'))
    assert board.board_edge_unknown_count == 2
    # 重复 format 逐个判：首合法、重复缺
    # units 计重复一+缺槽一，style 合法，
    # 共二（XK 重复另缺 suffix/
    # suppress_zeroes 两槽，共四；XL
    # 另缺 units_format/precision 两
    # 槽，共六）；非板
    # 框 dimension 缺必备槽不计
    # 条不计数。
    board, _scan = _vw_parse(dim(
        '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) (format (prefix "P"))',
        '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5))'))
    assert board.board_edge_unknown_count == 6
    board, _scan = _vw_parse(dim(
        '(format (prefix "P"))',
        '(style (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes))',
        layer='"F.SilkS"'))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_wv_pad_options_primitives_inner_necessity():
    # Round WV：footprint pad options/
    # primitives 内部必备槽完整性披露。
    # 合成证明改前真洞：options 未知子节
    # 点/裸 token、clearance 值槽畸形/重
    # 复/多余、options 无 anchor、custom
    # 无 primitives/空 primitives、图元无
    # stroke/fill 节点全零计数。现逐项计
    # custom_primitive_unknown 同账，锚
    # 点/图元绑定口径不变。
    def pad(extra):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd custom (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND") ' + extra + ')))')
    line = ('(primitives (gr_line (start -1 0) '
            '(end 1 0) (stroke (width 0.2))))')
    board, scan = _vw_parse(pad(
        '(options (clearance outline) '
        '(anchor rect)) ' + line))
    assert board.custom_primitive_unknown_count == 0
    assert board.pads[0].custom_anchor == "rect"
    assert "custom_primitive_unknown_count" not in scan
    # 未知子节点一 + 裸 token 一 + clearance
    # 畸形值一，共三；图元照绑。
    board, _scan = _vw_parse(pad(
        '(options bogus (bogus 1) '
        '(clearance bogus) (anchor circle)) '
        + line))
    assert board.custom_primitive_unknown_count == 3
    assert board.pads[0].custom_anchor == "circle"
    assert len(board.pads[0].custom_primitives) == 1
    # clearance 重复一 + 多余一共二；无
    # anchor 一、空 options 一。
    board, _scan = _vw_parse(pad(
        '(options (clearance outline) '
        '(clearance convexhull extra) '
        '(anchor rect)) ' + line))
    assert board.custom_primitive_unknown_count == 2
    board, _scan = _vw_parse(pad(
        '(options (clearance convexhull)) ' + line))
    assert board.custom_primitive_unknown_count == 1
    assert board.pads[0].custom_anchor == "rect"
    board, _scan = _vw_parse(pad('(options) ' + line))
    assert board.custom_primitive_unknown_count == 1
    # custom 无 primitives 一、空
    # primitives 一；非 custom 无
    # primitives 不虚构。
    board, _scan = _vw_parse(pad(
        '(options (anchor rect))'))
    assert board.custom_primitive_unknown_count == 1
    board, _scan = _vw_parse(pad(
        '(options (anchor rect)) (primitives)'))
    assert board.custom_primitive_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))'))
    assert board.custom_primitive_unknown_count == 0
    # 图元 stroke/fill 必备性：gr_circle/
    # gr_arc 无两节点各计二、图元照入表；
    # gr_line 无 stroke 只计零宽无铜一不
    # 双计；合法 stroke+fill 零计。
    board, _scan = _vw_parse(pad(
        '(options (anchor rect)) '
        '(primitives (gr_circle (center 0 0) '
        '(end 1 0)) (gr_arc (start -1 0) '
        '(mid 0 1) (end 1 0)))'))
    assert board.custom_primitive_unknown_count == 4
    assert len(board.pads[0].custom_primitives) == 2
    board, _scan = _vw_parse(pad(
        '(options (anchor rect)) '
        '(primitives (gr_line (start -1 0) '
        '(end 1 0)))'))
    assert board.custom_primitive_unknown_count == 1
    board, _scan = _vw_parse(pad(
        '(options (anchor rect)) '
        '(primitives (gr_circle (center 0 0) '
        '(end 1 0) (stroke (width 0.2)) '
        '(fill none)))'))
    assert board.custom_primitive_unknown_count == 0
    # WU 交叉残留 pin：首畸形不占重复位
    # ——clearance/余量首声明畸形未绑定
    # 时后续合法只绑不计重复，绑定后重
    # 复才计一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(clearance bogus) (clearance 0.2) '
        '(solder_mask_margin bogus extra) '
        '(solder_mask_margin 0.05) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))'))
    assert board.footprints[0].clearance_mm == 0.2
    assert board.footprint_clearance_unknown_count == 1
    assert board.footprints[0].solder_mask_margin_mm \
        == 0.05
    assert board.footprint_margin_unknown_count == 2


def test_wv_board_edge_arc_circle_stroke_fill_necessity():
    # Round WV：板框 gr_arc/gr_circle
    # stroke/fill 节点必备性披露。合成证
    # 明改前真洞：两节点整体缺失静默，描
    # 边宽按零、fill 按缺省猜。现无 width
    # 声明计一、无 fill 节点计一入
    # board_edge_unknown 同账，段表不变；
    # gr_line/gr_rect/gr_poly 不虚构，
    # fp_arc/fp_circle 同口径，非板框不计。
    board, scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0) (mid 5 5) '
        '(end 10 0) (stroke (width 0)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "t-xp")) '
        '(gr_circle (center 20 0) (end 25 0) '
        '(stroke (width 0)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_segments
    assert "board_edge_unknown_count" not in scan
    # 裸 arc/circle 各计二 + 缺 uuid 各一
    # （Round XP）共六，段表照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0) (mid 5 5) '
        '(end 10 0) (layer "Edge.Cuts")) '
        '(gr_circle (center 20 0) (end 25 0) '
        '(layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 6
    assert board.board_edge_segments
    # stroke 在场无 width 计一、fill 在场
    # 畸形只计畸形一不叠加必备性、缺 uuid
    # 另计一（Round XP）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0) (mid 5 5) '
        '(end 10 0) (stroke (type solid)) '
        '(fill bogus) (layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 3
    # gr_line 裸计一、gr_rect/gr_poly 裸各
    # 计二（Round WW 扩必备性，原不虚构
    # 口径更新）、三图元缺 uuid 另计三
    # （Round XP）；fp_arc 裸计二 + 缺 uuid
    # 一；非板框 arc 裸不计数。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 0 5) (end 10 15) '
        '(layer "Edge.Cuts")) '
        '(gr_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10)) (layer "Edge.Cuts")) '
        '(gr_arc (start 0 20) (mid 5 25) '
        '(end 10 20) (layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_arc (start 0 0) (mid 5 5) '
        '(end 10 0) (layer "Edge.Cuts"))))'))
    assert board.board_edge_unknown_count == 3
    assert board.board_edge_segments


def test_ww_pad_padstack_inner_necessity():
    # Round WW：pad padstack 内部 layer/
    # shape/size 必备槽完整性披露。合成证
    # 明改前真洞：空 padstack、未知子节
    # 点/裸 token、重复 padstack、layer
    # 缺名/shape/size、shape 空/未知/多
    # 余、size 短/畸形/零/多余、重复
    # shape/size、layer 内未知/裸、同名
    # layer 全部 padstack 零计数静默跳
    # 过。现逐项计 padstack_unknown_
    # count，绑定首 padstack/首合法
    # shape/size 胜，合法零计数。
    def pad(stack):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" thru_hole rect (at 0 0) '
            '(size 2 2) (drill 0.5) '
            '(layers "*.Cu") (net 1 "GND") '
            + stack + ')))')
    board, scan = _vw_parse(pad(
        '(padstack (layer "F.Cu" (shape rect) '
        '(size 1 1)) (layer "B.Cu" '
        '(shape circle) (size 0.5 0.5)))'))
    assert board.padstack_unknown_count == 0
    assert board.pads[0].padstack_layers == (
        ("F.Cu", "rect", (1.0, 1.0)),
        ("B.Cu", "circle", (0.5, 0.5)))
    assert "padstack_unknown_count" not in scan
    cases = [
        # (stack, unknown, bound_layers)
        ('(padstack)', 1, ()),
        ('(padstack (bogus 1) (layer "F.Cu" '
         '(shape rect) (size 1 1)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack bogus (layer "F.Cu" '
         '(shape rect) (size 1 1)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 1 1))) (padstack (layer "B.Cu" '
         '(shape bogus) (size 0.5 0.5)))', 2,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        # 缺名 + 缺 shape + 缺 size 三槽。
        ('(padstack (layer))', 3, ()),
        ('(padstack (layer "F.Cu" (size 1 1)))',
         1, ()),
        ('(padstack (layer "F.Cu" (shape rect)))',
         1, ()),
        ('(padstack (layer "F.Cu" (shape) '
         '(size 1 1)))', 1, ()),
        ('(padstack (layer "F.Cu" (shape bogus) '
         '(size 1 1)))', 1, ()),
        ('(padstack (layer "F.Cu" '
         '(shape rect extra) (size 1 1)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 1)))', 1, ()),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size bogus 1)))', 1, ()),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 0 1)))', 1, ()),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 1 1 9)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(shape circle) (size 1 1) '
         '(size 0.5 0.5)))', 2,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 1 1) (bogus 1) stray))', 2,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer ("F.Cu") '
         '(shape rect) (size 1 1)))', 1, ()),
        ('(padstack (layer "F.Cu" extra '
         '(shape rect) (size 1 1)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),)),
        ('(padstack (layer "F.Cu" (shape rect) '
         '(size 1 1)) (layer "F.Cu" '
         '(shape circle) (size 0.5 0.5)))', 1,
         (("F.Cu", "rect", (1.0, 1.0)),
          ("F.Cu", "circle", (0.5, 0.5)))),
        # 首 shape 畸形不阻断后续合法绑定，
        # 重复一 + 畸形一。
        ('(padstack (layer "F.Cu" (shape bogus) '
         '(shape oval) (size 1 1)))', 2,
         (("F.Cu", "oval", (1.0, 1.0)),)),
    ]
    for stack, unknown, layers in cases:
        board, scan = _vw_parse(pad(stack))
        assert board.padstack_unknown_count == \
            unknown, (stack,
                      board.padstack_unknown_count)
        assert board.pads[0].padstack_layers == \
            layers, stack
        assert scan["padstack_unknown_count"] == \
            unknown, stack
    # 未识别列明层仍入原账不双计 unknown。
    board, _scan = _vw_parse(pad(
        '(padstack (layer "Nope.Cu" '
        '(shape rect) (size 0.5 0.5)))'))
    assert board.padstack_unknown_count == 0
    assert board.padstack_unrecognized_layer_count \
        == 1


def test_ww_board_edge_rect_poly_line_stroke_fill_necessity():
    # Round WW：板框 gr_rect/gr_poly
    # stroke/fill 与 gr_line stroke 节点
    # 必备性披露（WV arc/circle 扩面）。
    # 合成证明改前真洞：裸 line/rect/poly
    # board_edge_unknown 零计数。现 line
    # 无 width 声明计一、rect/poly 无
    # width/fill 各计一，fp_ 同口径，非
    # 板框不计，段表不变；节点在场畸形
    # 不叠加。追加 WV 残留：非首 options
    # anchor 畸形值核查、非 custom 空
    # primitives 口径、fp_arc 非板框零
    # 计数 pin。
    board, scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(stroke (width 0)) (layer "Edge.Cuts") '
        '(uuid "t-xp")) '
        '(gr_rect (start 0 5) (end 10 15) '
        '(stroke (width 0)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")) '
        '(gr_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10)) (stroke (width 0)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_segments
    assert "board_edge_unknown_count" not in scan
    # 裸 line 一 + rect 二 + poly 二 + 三图
    # 元缺 uuid 三（Round XP）共八。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 0 5) (end 10 15) '
        '(layer "Edge.Cuts")) '
        '(gr_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10)) (layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 8
    assert board.board_edge_segments
    # fp_ 裸同八；非板框裸零计数无段。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_line (start 0 0) (end 10 0) '
        '(layer "Edge.Cuts")) '
        '(fp_rect (start 0 5) (end 10 15) '
        '(layer "Edge.Cuts")) '
        '(fp_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10)) (layer "Edge.Cuts"))))'))
    assert board.board_edge_unknown_count == 8
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(layer "F.SilkS")) '
        '(gr_rect (start 0 5) (end 10 15) '
        '(layer "F.SilkS")) '
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_arc (start 0 0) (mid 5 5) '
        '(end 10 0) (layer "F.SilkS"))))'))
    assert board.board_edge_unknown_count == 0
    assert not board.board_edge_segments
    # stroke 在场无 width 计一、fill 畸形
    # 只计畸形一；直挂 width 满足必备性；
    # 三图元缺 uuid 另计三（Round XP）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(stroke (type solid)) '
        '(layer "Edge.Cuts")) '
        '(gr_rect (start 0 5) (end 10 15) '
        '(stroke (type solid)) (fill bogus) '
        '(layer "Edge.Cuts")) '
        '(gr_poly (pts (xy 20 0) (xy 30 0) '
        '(xy 30 10)) (width 0) (fill none) '
        '(layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 6
    # WV 残留一：非首 options anchor 畸形
    # 值另计（重复 options 一 + anchor 节
    # 点一 + 畸形值一 + 多余一共四；合法
    # anchor 只计重复+节点共二）。
    def custom_pad(extra_options):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd custom (at 0 0) '
            '(size 3 1) (layers "F.Cu") '
            '(net 1 "GND") '
            '(options (anchor rect)) '
            + extra_options
            + ' (primitives (gr_line '
            '(start -1 -1) (end 1 -1) '
            '(stroke (width 0.2)))))))')
    board, _scan = _vw_parse(custom_pad(
        '(options (anchor bogus extra))'))
    assert board.custom_primitive_unknown_count == 4
    board, _scan = _vw_parse(custom_pad(
        '(options (anchor circle))'))
    assert board.custom_primitive_unknown_count == 2
    # WV 残留二：非 custom 空 primitives
    # 照计一、缺节点不虚构。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(primitives))))'))
    assert board.custom_primitive_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND"))))'))
    assert board.custom_primitive_unknown_count == 0


def test_wx_pad_zone_thermal_slots():
    # Round WX：pad zone_connect/
    # thermal_width/thermal_gap 值槽完整
    # 性披露。合成证明改前真洞：三节点
    # 只在 pad 白名单、值槽畸形整段静默
    # pad_unknown 为零（footprint 级 WT
    # 已核、pad 级未扩）。现同 WT 口径：
    # zone_connect 单 0-3 整数、thermal
    # 两槽单非负有限数，缺槽/畸形计一、
    # 多余逐个计，重复计一且内部照核。
    def pad_board(extra):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            + extra + ')))'))
    board, scan = pad_board(
        '(zone_connect 1) (thermal_width 0.5) '
        '(thermal_gap 0)')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 0
    assert "pad_unknown_count" not in scan
    # 边界合法：zone 0/3、整值形态 1.0；
    # -0.0 与模式 0 等值合法（WY，WX 交
    # 叉残留口径明示）。
    for extra in ('(zone_connect 0)',
                  '(zone_connect 3)',
                  '(zone_connect 1.0)',
                  '(zone_connect -0.0)'):
        board, _scan = pad_board(extra)
        assert board.pad_unknown_count == 0, extra
    # 畸形逐项：zone bogus 一 + 多余一、
    # thermal_width 负一、thermal_gap 缺
    # 槽一，共四；焊盘照绑。
    board, scan = pad_board(
        '(zone_connect bogus extra) '
        '(thermal_width -1) (thermal_gap)')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 4
    assert scan["pad_unknown_count"] == 4
    # zone 越界一 + thermal_gap 列表槽一
    # 共二（thermal_width 1.5 合法）；重
    # 复 zone 计一且内部畸形一、重复
    # thermal_gap 计一，共三。
    board, _scan = pad_board(
        '(zone_connect 4) (thermal_width 1.5) '
        '(thermal_gap (0.5))')
    assert board.pad_unknown_count == 2
    board, _scan = pad_board(
        '(zone_connect 1) (zone_connect bogus) '
        '(thermal_gap 0.5) (thermal_gap 0.5)')
    assert board.pad_unknown_count == 3


def test_wx_board_edge_curve_stroke_fill_pts_necessity():
    # Round WX：板框 gr_curve/fp_curve
    # stroke/fill 与 pts 节点必备性披
    # 露。合成证明改前真洞：裸 curve 与
    # 合法形态同计几何不猜一，缺 stroke/
    # fill/pts 无从归因。现无 width 计
    # 一、无 fill 计一、pts 缺失或首 pts
    # xy 数非四计一，几何不猜一不变，
    # fp_ 同口径，非板框不计。
    curve = ('(gr_curve (pts (xy 0 0) (xy 1 1) '
             '(xy 2 1) (xy 3 0)) '
             '(stroke (width 0.1)) (fill none) '
             '(layer "Edge.Cuts") (uuid "t-xp"))')
    board, scan = _vw_parse(_VW_HEAD + curve + ')')
    assert board.board_edge_unknown_count == 1
    assert scan["board_edge_unknown_count"] == 1
    assert not board.board_edge_segments
    # 裸 curve：不猜一 + 无 width 一 + 无
    # fill 一 + 缺 uuid 一（Round XP）共
    # 四；无 pts 再加一共五。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1) (xy 3 0)) '
        '(layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 4
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (layer "Edge.Cuts")))'))
    assert board.board_edge_unknown_count == 5
    # 空 pts / 三 xy 各计必备性一（stroke/
    # fill 合法时不猜一 + pts 一共二）；
    # 重复 pts 另计未知一共二。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1)) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1) (xy 3 0)) '
        '(pts (xy 0 0) (xy 1 1) (xy 2 1) '
        '(xy 3 0)) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") '
        '(uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    # fp_ 裸同四（含缺 uuid，XP）；非板框
    # 裸零计数。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1) (xy 3 0)) '
        '(layer "Edge.Cuts"))))'))
    assert board.board_edge_unknown_count == 4
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1) (xy 3 0)) '
        '(layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 0
    # pts 内部完整性（WY，WX 交叉残留）：
    # xy 缺槽/坐标不可解析各计一（不猜一
    # + 内部一共二），xy 多余 token 计
    # 一，pts 内裸 token/非 xy 子节点各
    # 计一；重复 pts 内部照核（重复一 +
    # 第二 pts xy 数非四一 + 坐标畸形一
    # + 不猜一共四）。
    for pts in ('(pts (xy 0) (xy 1 1) '
                '(xy 2 1) (xy 3 0))',
                '(pts (xy bogus 0) (xy 1 1) '
                '(xy 2 1) (xy 3 0))',
                '(pts (xy 0 0 extra) (xy 1 1) '
                '(xy 2 1) (xy 3 0))',
                '(pts (xy 0 0) (xy 1 1) '
                '(xy 2 1) (xy 3 0) stray)',
                '(pts (xy 0 0) (xy 1 1) '
                '(xy 2 1) (xy 3 0) (bogus 1))'):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(gr_curve ' + pts +
            ' (stroke (width 0.1)) (fill none) '
            '(layer "Edge.Cuts") '
            '(uuid "t-xp")))'))
        assert board.board_edge_unknown_count == 2, pts
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0) (xy 1 1) '
        '(xy 2 1) (xy 3 0)) '
        '(pts (xy bogus 0)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 4


def test_wy_pad_layer_flags_pin_slots():
    # Round WY：pad remove_unused_layers/
    # keep_end_layers/pinfunction/pintype
    # 值槽完整性披露。合成证明改前真洞：
    # 四节点只在 pad 白名单、值槽畸形/
    # 重复整段静默 pad_unknown 为零。现
    # 旗标只认裸声明或单 yes/no，pin 两
    # 槽只认单字符串槽（空串/纯数值文本
    # 合法），缺槽/列表槽计一、多余逐个
    # 计，重复计一且内部照核。
    def pad_board(extra):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            + extra + ')))'))
    board, scan = pad_board(
        '(remove_unused_layers no) '
        '(keep_end_layers yes) '
        '(pinfunction "A") (pintype "passive")')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 0
    assert "pad_unknown_count" not in scan
    # 裸旗标/空串/纯数值文本合法。
    board, _scan = pad_board(
        '(remove_unused_layers) '
        '(keep_end_layers no) '
        '(pinfunction "") (pintype "123")')
    assert board.pad_unknown_count == 0
    # 畸形逐项：旗标 bogus 一 + 多余一、
    # pinfunction 缺槽一、pintype 列表槽
    # 一 + 多余一，共五；焊盘照绑。
    board, scan = pad_board(
        '(remove_unused_layers bogus extra) '
        '(keep_end_layers) (pinfunction) '
        '(pintype (x) extra)')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 5
    assert scan["pad_unknown_count"] == 5
    # 重复旗标计一且内部畸形一、重复
    # pinfunction 计一，共三。
    board, _scan = pad_board(
        '(remove_unused_layers yes) '
        '(remove_unused_layers bogus) '
        '(pinfunction "A") (pinfunction "")')
    assert board.pad_unknown_count == 3


def test_wy_board_edge_arc_circle_point_necessity():
    # Round WY：板框 gr_arc/gr_circle 几
    # 何点节点必备性披露复核。合成证明：
    # 点节点整体缺失/首点畸形此前已逐点
    # 计一（pin 锁定），但点内多余 token
    # 与重复点内部畸形整段静默。现多余
    # token 逐个计、重复点坐标畸形再计
    # 一（首点畸形绑定账已计不叠加），
    # fp_ 同账，非板框不计，段表不变。
    arc = ('(gr_arc (start 0 0) (mid 1 1) '
           '(end 2 0) (stroke (width 0.1)) '
           '(fill none) (layer "Edge.Cuts") (uuid "t-xp"))')
    board, scan = _vw_parse(_VW_HEAD + arc + ')')
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    assert board.board_edge_segments
    # 缺 mid 计一、无段；缺 end 同一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0) (end 2 0) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 1
    assert not board.board_edge_segments
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_circle (center 0 0) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 1
    assert not board.board_edge_segments
    # 点内多余 token 逐个计二、段照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0 extra1 extra2) '
        '(mid 1 1) (end 2 0) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    assert board.board_edge_segments
    # 重复 end 合法只计重复一；重复 end
    # 畸形计重复一 + 内部畸形一共二；再
    # 加首 end 多余 token 一共三。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_circle (center 0 0) (end 1 0) '
        '(end 2 0) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_circle (center 0 0) (end 1 0) '
        '(end bogus 0) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    assert board.board_edge_segments
    board, scan = _vw_parse(_VW_HEAD + (
        '(gr_circle (center 0 0) '
        '(end 1 0 extra) (end bogus 0) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 3
    assert scan["board_edge_unknown_count"] == 3
    # 首点畸形绑定账计一 + 多余 token 一
    # 共二，不叠加内部畸形。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_circle (center bogus 0 extra) '
        '(end 1 0) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    assert not board.board_edge_segments
    # fp_ 重复畸形同二；非板框多余零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_circle (center 0 0) (end 1 0) '
        '(end bogus 0) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp"))))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_arc (start 0 0 extra) (mid 1 1) '
        '(end 2 0) (layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 0


def test_wz_pad_chamfer_die_length_slots():
    # Round WZ：pad chamfer_ratio/chamfer/
    # die_length 值槽完整性披露。合成证明
    # 改前真洞：三节点 WQ 只入白名单、值
    # 槽畸形/重复整段静默 pad_unknown 为
    # 零。现 chamfer_ratio 只认单
    # [0,0.5] 有限数、chamfer 只认一至四
    # 个角 token、die_length 只认单非负
    # 有限数，缺槽/畸形计一、多余逐个
    # 计，重复计一且内部照核。
    def pad_board(extra):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") (at 0 0) '
            '(pad "1" smd rect (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            + extra + ')))'))
    board, scan = pad_board(
        '(chamfer_ratio 0.5) '
        '(chamfer top_left top_right '
        'bottom_left bottom_right) '
        '(die_length 0)')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 0
    assert "pad_unknown_count" not in scan
    # 畸形逐项：ratio bogus 一 + 多余一、
    # chamfer 空集一、die_length 缺槽一，
    # 共四；焊盘照绑。
    board, scan = pad_board(
        '(chamfer_ratio bogus extra) '
        '(chamfer) (die_length)')
    assert len(board.pads) == 1
    assert board.pad_unknown_count == 4
    assert scan["pad_unknown_count"] == 4
    # 超界/负数/未知角/重复角逐项：ratio
    # -1 一、chamfer bogus 一 + 重复角一、
    # die_length -2 一 + 多余一，共五；
    # ratio 0.6 超半边同计一。
    board, _scan = pad_board(
        '(chamfer_ratio -1) '
        '(chamfer bogus top_left top_left) '
        '(die_length -2 extra)')
    assert board.pad_unknown_count == 5
    board, _scan = pad_board(
        '(chamfer_ratio 0.6)')
    assert board.pad_unknown_count == 1
    # 重复三节点各计重复一 + 内部畸形一，
    # 共六；列表槽各计一共三。
    board, _scan = pad_board(
        '(chamfer_ratio 0.2) '
        '(chamfer_ratio bogus) '
        '(chamfer top_left) (chamfer bogus) '
        '(die_length 0.5) (die_length bogus)')
    assert board.pad_unknown_count == 6
    board, _scan = pad_board(
        '(chamfer_ratio (0.2)) '
        '(chamfer (top_left)) '
        '(die_length (0.5))')
    assert board.pad_unknown_count == 3


def test_wz_board_edge_poly_pts_xy_integrity():
    # Round WZ：板框 gr_poly/fp_poly pts
    # 内部 xy 完整性披露。合成证明：首 pts
    # 畸形 xy/非 xy/arc 缺点此前已逐项计，
    # 但 xy 多余 token、重复 pts 内部偏差、
    # arc 内未知/重复点/点内多余整段静
    # 默。现逐 pts 审计（首 pts 绑定账已
    # 计不叠加），fp_ 同账，非板框不计，
    # 段表不变。
    poly = ('(gr_poly (pts (xy 0 0) (xy 10 0) '
            '(xy 10 10)) (stroke (width 0.1)) '
            '(fill none) (layer "Edge.Cuts") (uuid "t-xp"))')
    board, scan = _vw_parse(_VW_HEAD + poly + ')')
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    assert len(board.board_edge_segments) == 3
    # xy 多余 token 逐个计二、段照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0 extra1 extra2) '
        '(xy 10 0) (xy 10 10)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    assert len(board.board_edge_segments) == 3
    # 重复 pts：重复一 + 畸形 xy 一 + 多余
    # 一 + 裸 token 一 + 非 xy 一，共五。
    board, scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10)) (pts (xy bogus 0 extra) '
        'stray (bogus 1)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 5
    assert scan["board_edge_unknown_count"] == 5
    assert len(board.board_edge_segments) == 3
    # arc 内点多余一 + 未知一 + 裸一共三；
    # 重复 start 计重复一 + 内部畸形一共
    # 二，段照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0) '
        '(arc (start 10 0 extra) (mid 15 5) '
        '(end 10 10) (bogus 1) stray) '
        '(xy 0 10)) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 3
    assert board.board_edge_segments
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0) '
        '(arc (start 10 0) (start bogus 0) '
        '(mid 15 5) (end 10 10)) '
        '(xy 0 10)) (stroke (width 0.1)) '
        '(fill none) (layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 2
    assert board.board_edge_segments
    # 首 pts 畸形绑定账不叠加：xy 缺槽一 +
    # 畸形一 + 多余一 + 裸一 + 非 xy 一 +
    # 点不足一，共六（改前五）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0) (xy bogus 0) '
        '(xy 10 10 extra) stray (bogus 1)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 6
    assert not board.board_edge_segments
    # fp_ xy 多余同二；非板框多余零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_poly (pts (xy 0 0 extra1 extra2) '
        '(xy 10 0) (xy 10 10)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp"))))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0 extra) '
        '(xy 10 0) (xy 10 10)) '
        '(layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 0
    # WY 交叉残留：fp_curve 非板框 pts 畸
    # 形零计数（板框口径不外溢），gr_curve
    # 非板框同零。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_curve (pts (xy 0 0 extra) '
        '(xy bogus 0)) (layer "F.SilkS"))))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0 extra) '
        '(xy bogus 0)) (layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 0
    # WY 交叉残留：(xy 0 0 extra) 多余与
    # 畸形叠加 pin——curve 多余一 + 畸形
    # xy 一 + 几何不猜一共三，poly 多余一
    # + 畸形 xy 一 + 点不足一共三，不合并。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_curve (pts (xy 0 0 extra) '
        '(xy bogus 0) (xy 2 1) (xy 3 0)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0 extra) '
        '(xy bogus 0) (xy 10 10)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 3
    assert not board.board_edge_segments


def test_xa_pad_clearance_margins_rratio_rect_delta_slots():
    # Round XA：pad clearance/margins（solder
    # 三余量）/roundrect_rratio/rect_delta
    # 值槽完整性。合成证明改前：四仲裁在
    # at/size 丢弃之后（rratio/rect_delta/
    # margins 更在无铜丢弃之后），丢弃焊盘
    # 四账全零；已绑定后重复只计一、内部
    # 畸形/多余跳过；多余 token 整项只计
    # 一。现仲裁前移、重复计一且内部照
    # 核、多余逐个计、rect_delta 双槽逐
    # 槽计；绑定首合法胜、有效值计数只计
    # 入模焊盘不变。pad 直挂 (margins ..)
    # 非 KiCad pad 节点，照计未知一不入白
    # 名单（同 WR B1 非 text_box 口径）。
    def pad(extra, at="(at 0 0)",
            layers='(layers "F.Cu")'):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) (pad "1" smd rect '
            f'{at} (size 1 1) {layers} '
            f'(net 1 "GND") {extra})))'))[0]

    board = pad(
        '(clearance 0.2) (roundrect_rratio 0.25) '
        '(rect_delta 0.1 0.1) '
        '(solder_mask_margin 0.05)')
    assert board.pad_clearance_unknown_count == 0
    assert board.pad_roundrect_ratio_unknown_count == 0
    assert board.pad_rect_delta_unknown_count == 0
    assert board.pad_margin_unknown_count == 0
    assert board.pad_clearance_count == 1
    assert board.pad_solder_mask_margin_count == 1
    # 重复内部照核：重复一 + 畸形一 + 多余
    # 一共三（rect_delta 重复一 + 双槽畸形
    # 二 + 多余一共四）。
    board = pad('(clearance 0.2) '
                '(clearance bogus extra)')
    assert board.pad_clearance_unknown_count == 3
    assert board.pads[0].clearance_mm == 0.2
    board = pad('(roundrect_rratio 0.25) '
                '(roundrect_rratio bogus extra)')
    assert board.pad_roundrect_ratio_unknown_count == 3
    board = pad('(rect_delta 0.1 0.1) '
                '(rect_delta bogus extra more)')
    assert board.pad_rect_delta_unknown_count == 4
    board = pad('(solder_mask_margin 0.05) '
                '(solder_mask_margin bogus extra)')
    assert board.pad_margin_unknown_count == 3
    # 多余 token 逐个计二、整项不绑定。
    board = pad('(clearance 0.2 extra1 extra2)')
    assert board.pad_clearance_unknown_count == 2
    assert board.pad_clearance_count == 0
    board = pad('(rect_delta 0.1 0.1 extra1 extra2)')
    assert board.pad_rect_delta_unknown_count == 2
    # 丢弃焊盘四账照计（at 畸形/无铜同）：
    # clearance 一、rratio 一、rect_delta
    # 双槽二、margin 一；有效值计数零。
    for kwargs in ({"at": "(at bogus 0)"},
                   {"layers": '(layers "F.Paste")'}):
        board = pad(
            '(clearance bogus) '
            '(roundrect_rratio bogus) '
            '(rect_delta bogus bogus) '
            '(solder_mask_margin bogus)', **kwargs)
        assert not board.pads
        assert board.pad_clearance_unknown_count == 1
        assert board.pad_roundrect_ratio_unknown_count == 1
        assert board.pad_rect_delta_unknown_count == 2
        assert board.pad_margin_unknown_count == 1
        assert board.pad_clearance_count == 0
        assert board.pad_solder_mask_margin_count == 0
    # pad (margins ..) 直挂计未知一（合法
    # 四槽与畸形同账，不逐槽核）。
    assert pad('(margins 0 0 0 0)').pad_unknown_count == 1
    assert pad('(margins bogus)').pad_unknown_count == 1


def test_xa_dimension_leader_center_radial_slots():
    # Round XA：板框 dimension leader_length
    # 与 center/radial 专属槽完整性。合成证
    # 明改前：pts 合法点超 type 需求（center
    # 两三点、其余三点）整段静默，错挂槽
    # 重复节点只按存在计一。现超需求点逐
    # 个计（与 WD 超三点分账不双计），错
    # 挂槽逐节点计；radial 缺 leader_length
    # /center/leader 错挂既有口径 pin 锁
    # 定，非板框不计。
    def dim(dtype, extra="",
            pts='(pts (xy 0 0) (xy 10 0))',
            layer="Edge.Cuts"):
        return _vw_parse(_VW_HEAD + (
            f'(dimension (type {dtype}) '
            f'(layer "{layer}") (uuid "u-xa") '
            f'{pts} {extra} '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 0) '
            '(precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(text_position_mode 0) '
            '(arrow_direction inward) '
            '(extension_height 0.5) '
            '(extension_offset 0.5) '
            '(keep_text_aligned yes)) '
            '(gr_text "1" (uuid "t-xn") (at 5 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))[0]

    assert dim("center", pts='(pts (xy 0 0))') \
        .board_edge_unknown_count == 0
    assert dim("radial", "(leader_length 2)") \
        .board_edge_unknown_count == 0
    assert dim("leader").board_edge_unknown_count == 0
    # pts 超需求逐个计：center 二点一、三
    # 点二、四点三（WD 超三一 + 超需求
    # 二）；aligned 三点一、四点二。
    assert dim("center").board_edge_unknown_count == 1
    assert dim("center", pts=(
        '(pts (xy 0 0) (xy 10 0) (xy 5 5))')) \
        .board_edge_unknown_count == 2
    assert dim("center", pts=(
        '(pts (xy 0 0) (xy 10 0) (xy 5 5) '
        '(xy 1 1))')).board_edge_unknown_count == 3
    assert dim("aligned", "(height 2)", pts=(
        '(pts (xy 0 0) (xy 10 0) (xy 5 5))')) \
        .board_edge_unknown_count == 1
    assert dim("aligned", "(height 2)", pts=(
        '(pts (xy 0 0) (xy 10 0) (xy 5 5) '
        '(xy 1 1))')).board_edge_unknown_count == 2
    # 错挂槽逐节点计：leader 双 height 重
    # 复一 + 错挂二共三；aligned 双
    # orientation 同三；center/leader 错挂
    # leader_length 各一。
    assert dim("leader", "(height 1) (height 2)") \
        .board_edge_unknown_count == 3
    assert dim("aligned",
               "(height 2) (orientation 0) "
               "(orientation 1)") \
        .board_edge_unknown_count == 3
    assert dim("center", "(leader_length 2)",
               pts='(pts (xy 0 0))') \
        .board_edge_unknown_count == 1
    assert dim("leader", "(leader_length 2)") \
        .board_edge_unknown_count == 1
    # 非板框超点/错挂零计。
    assert dim("center", "(leader_length 2)",
               layer="F.SilkS") \
        .board_edge_unknown_count == 0


def test_xa_wz_residual_arc_fp_poly_pins():
    # Round XA，WZ 交叉验证窄残留 pin：
    # arc 重复点畸形+多余组合逐项叠加，
    # fp_poly arc/重复 pts 同账（此前只
    # pin fp_poly xy 多余）。
    # arc 重复 start：重复一 + 畸形一 + 多
    # 余二共四，段照绑。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_poly (pts (xy 0 0) '
        '(arc (start 10 0) '
        '(start bogus 0 extra1 extra2) '
        '(mid 15 5) (end 10 10)) (xy 0 10)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp")))'))
    assert board.board_edge_unknown_count == 4
    assert board.board_edge_segments
    # fp_poly arc 重复 start 畸形+多余：重
    # 复一 + 畸形一 + 多余一共三。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_poly (pts (xy 0 0) '
        '(arc (start 10 0) (start bogus 0 extra) '
        '(mid 15 5) (end 10 10)) (xy 0 10)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp"))))'))
    assert board.board_edge_unknown_count == 3
    assert board.board_edge_segments
    # fp_poly 重复 pts：重复一 + 畸形 xy 一
    # + 多余一 + 裸一 + 非 xy 一共五（同
    # gr_poly WZ 口径）；重复 pts 内 arc
    # 缺 mid/end 逐个计：重复一 + 缺点二
    # 共三。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_poly (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10)) (pts (xy bogus 0 extra) '
        'stray (bogus 1)) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp"))))'))
    assert board.board_edge_unknown_count == 5
    assert len(board.board_edge_segments) == 3
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(fp_poly (pts (xy 0 0) (xy 10 0) '
        '(xy 10 10)) (pts (arc (start 1 1))) '
        '(stroke (width 0.1)) (fill none) '
        '(layer "Edge.Cuts") (uuid "t-xp"))))'))
    assert board.board_edge_unknown_count == 3
    assert len(board.board_edge_segments) == 3


def test_xb_property_necessity_pad_property_slots():
    # Round XB：footprint property 内部
    # at/layer/effects 必备性 + pad
    # property 值槽完整性披露。合成证明
    # 改前真洞：裸 property 与全形态同
    # 零计数，pad property bogus/空/多
    # 余/重复/列表槽整段静默。现缺失逐
    # 个计 footprint_unknown，pad 枚举
    # 槽逐项计 pad_unknown，绑定不变。
    # 全形态 property + 合法 pad 枚举零
    # 计数、scan 不虚构键。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(property "Reference" "R1" (at 0 1) '
        '(layer "F.SilkS") '
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(property pad_prop_bga))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 0
    assert board.pad_unknown_count == 0
    assert "footprint_unknown_count" not in scan
    assert "pad_unknown_count" not in scan
    # 裸 property 缺三节点计三；只有 at
    # 缺二；空 effects 在场只计内部空一
    # 不叠加必备性；重复 at 计一。
    for frag, want in (
            ('(property "Reference" "R1")', 3),
            ('(property "Reference" "R1" '
             '(at 0 0))', 2),
            ('(property "Reference" "R1" '
             '(at 0 0) (layer "F.SilkS") '
             '(effects))', 1),
            ('(property "Reference" "R1" '
             '(at 0 0) (at 1 1) '
             '(layer "F.SilkS") '
             '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)))', 1)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {frag}))'))
        assert board.footprint_unknown_count \
            == want, frag
    # 名/值缺失只计冲突账一不叠加必备
    # 性；列表移位同口径。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(property "Reference")))'))
    assert board.footprint_unknown_count == 0
    assert board.footprint_property_conflict_count == 1
    # pad property：未知 token/空/多余/
    # 重复/列表槽逐项计，
    # 焊盘照绑；none 合法零计数。
    text = _VW_HEAD + (
        '(footprint "R" (layer "F.Cu") (at 0 0) '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(property bogus_token) (property) '
        '(property pad_prop_bga extra) '
        '(property (at 0 0)))'
        '(pad "2" smd rect (at 2 0) (size 1 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(property none))))')
    board, scan = _vw_parse(text)
    assert len(board.pads) == 2
    # 未知一 + 重复三（第 2/3/4 个
    # property 各计重复一）+ 空一 + 多
    # 余一 + 列表一 = 七。
    assert board.pad_unknown_count == 7
    assert scan["pad_unknown_count"] == 7


def test_xb_dimension_override_value_slots():
    # Round XB：板框 dimension
    # override_value 值槽完整性披露。合
    # 成证明改前真洞：节点在场却空/纯空
    # 白与合法覆盖同零计数静默。现空值
    # 计一入 board_edge_unknown，
    # prefix/suffix 空串合法不变，纯数
    # 值文本 "10" 合法覆盖不收紧，缺槽/
    # 列表/多余/重复既有口径不变。
    def dim(fmt):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d-xb") '
            '(pts (xy 0 0) (xy 10 0)) (height 5) '
            f'(format {fmt}) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    # 合法覆盖 + 空 prefix/suffix 零计
    # 数、scan 不虚构键；纯数值文本合法。
    for fmt in ('(units 2) (prefix "") '
                '(suffix "") (units_format 1) '
                '(precision 2) '
                '(suppress_zeroes yes) '
                '(override_value "10mm")',
                '(prefix "") (suffix "") (units 2) '
                '(units_format 1) (precision 2) '
                '(suppress_zeroes yes) '
                '(override_value "10")'):
        board, scan = _vw_parse(dim(fmt))
        assert board.board_edge_dimension_count == 1
        assert board.board_edge_unknown_count == 0
        assert "board_edge_unknown_count" not in scan
    # 空/纯空白 override 各计一；缺槽一、
    # 列表一、多余一、重复一既有口径
    # （XK 各案另缺 prefix/suffix/
    # suppress_zeroes 三槽，+3；XL 另
    # 缺 units_format/precision，+5）。
    for fmt, want in (
            ('(units 2) (override_value "")', 6),
            ('(units 2) (override_value "  ")', 6),
            ('(units 2) (override_value)', 6),
            ('(units 2) (override_value (x))', 6),
            ('(units 2) (override_value "a" "b")', 6),
            ('(units 2) (override_value "a") '
             '(override_value "b")', 6),
            ('(units 2) (override_value "") '
             '(override_value "")', 8)):
        board, _scan = _vw_parse(dim(fmt))
        assert board.board_edge_unknown_count \
            == want, fmt
    # 非 Edge.Cuts dimension 空 override
    # 不计数。
    board, _scan = _vw_parse(
        dim('(units 2) (override_value "")')
        .replace('"Edge.Cuts") (uuid',
                 '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0
    # XA 残留：多 pts 节点超需求组合逐
    # 节点分账。aligned 三点+四点：超需
    # 求一+一、WD 超三一、重复 pts 一，
    # 共四；center 二点+三点（无 height
    # 错挂混入）：超需求一+二、重复一，
    # 共四；center 合法单点双节点只计
    # 重复一，超需求不虚构。
    def dim_pts(dtype, pts, extra=""):
        return _vw_parse(_VW_HEAD + (
            f'(dimension (type {dtype}) '
            '(layer "Edge.Cuts") (uuid "u-xb") '
            f'{pts} {extra} '
            '(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "1" (uuid "t-xn") (at 5 0) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))'))[0]

    assert dim_pts(
        "aligned",
        '(pts (xy 0 0) (xy 10 0) (xy 5 5)) '
        '(pts (xy 0 0) (xy 10 0) (xy 5 5) '
        '(xy 6 6))', "(height 5)") \
        .board_edge_unknown_count == 4
    assert dim_pts(
        "center",
        '(pts (xy 0 0) (xy 10 0)) '
        '(pts (xy 0 0) (xy 10 0) (xy 5 5))') \
        .board_edge_unknown_count == 4
    assert dim_pts(
        "center",
        '(pts (xy 0 0)) (pts (xy 1 1))') \
        .board_edge_unknown_count == 1


def test_xc_footprint_attr_value_slots_and_xb_residuals():
    # Round XC：footprint attr 值槽完整性
    # 披露。合成证明改前真洞：空 (attr)
    # 无 token 可核、与合法声明同零计数
    # 静默。现逐空节点计一入
    # footprint_unknown_attr_count，重复
    # 空节点另计重复一；合法 token 绑定、
    # 未知/重复 token/列表项既有口径不
    # 变，scan 动态键非零才入。
    def fp(attr):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 20 10) {attr} '
            '(pad "1" smd rect (at 20 10) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))'))

    board, scan = fp("(attr smd dnp)")
    assert board.footprint_unknown_attr_count == 0
    assert "footprint_unknown_attr_count" not in scan
    assert board.footprints[0].mount_type == "smd"
    assert board.footprints[0].dnp is True
    for attr, want in (
            ("(attr)", 1),
            ("(attr) (attr)", 3),
            ("(attr) (attr smd)", 2),
            ("(attr bogus)", 1),
            ("(attr smd smd)", 1),
            ("(attr (smd))", 1),
            ("(attr smd) (attr smd)", 1)):
        board, scan = fp(attr)
        assert board.footprint_unknown_attr_count \
            == want, attr
        assert scan["footprint_unknown_attr_count"] \
            == want, attr
    # board_only 官方 token 合法零计数，
    # 重复照计一。
    board, _scan = fp("(attr smd board_only)")
    assert board.footprint_unknown_attr_count == 0
    board, _scan = fp(
        "(attr smd board_only board_only)")
    assert board.footprint_unknown_attr_count == 1
    # XB 交叉残留：pad property 枚举按官
    # 方文档核对——fiducial_loc 合法、
    # fiducial_local 误写与 mechanical
    # 非官方枚举各计未知一。
    for tok, want in (
            ("pad_prop_fiducial_loc", 0),
            ("pad_prop_fiducial_glob", 0),
            ("pad_prop_fiducial_local", 1),
            ("pad_prop_mechanical", 1)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) (pad "1" smd rect '
            '(at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            f'(property {tok}))))'))
        assert board.pad_unknown_count == want, tok
    # XB 交叉残留：footprint property 多
    # 余裸标量逐个计冲突账，必备性不叠
    # 加、footprint_unknown 不虚构。
    for extra, want in (("extra", 1),
                        ("extra1 extra2", 2)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) (property "Reference" '
            f'"R1" {extra} (at 0 1) '
            '(layer "F.SilkS") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)))))'))
        assert board.footprint_unknown_count == 0
        assert board.footprint_property_conflict_count \
            == want, extra


def test_xc_dimension_format_enum_ranges():
    # Round XC：板框 dimension format 三
    # 枚举范围完整性披露。合成证明改前
    # 真洞：units/units_format/precision
    # 只认非负整数，越界枚举 (units 99)
    # 等与合法值同零计数静默。现按 KiCad
    # 枚举集核范围 units 0..3、
    # units_format 0..2、precision 0..9，
    # 越界计一入 board_edge_unknown；边
    # 界合法、整值小数形态合法、非板框
    # 不计数。
    def dim(fmt):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d-xc") '
            '(pts (xy 0 0) (xy 10 0)) (height 5) '
            f'(format (prefix "") (suffix "") {fmt} '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    # XL：units_format/precision 必备，
    # 合法形态补全其余两槽保零计数。
    for fmt in ('(units 0) (units_format 1) '
                '(precision 2)',
                '(units 3) (units_format 1) '
                '(precision 2)',
                '(units 2.0) (units_format 1) '
                '(precision 2)',
                '(units 2) (units_format 0) '
                '(precision 2)',
                '(units 2) (units_format 2) '
                '(precision 2)',
                '(units 2) (units_format 1) '
                '(precision 0)',
                '(units 2) (units_format 1) '
                '(precision 9)'):
        board, scan = _vw_parse(dim(fmt))
        assert board.board_edge_unknown_count == 0, fmt
        assert "board_edge_unknown_count" not in scan
    for fmt, want in (
            ('(units 4) (units_format 1) '
             '(precision 2)', 1),
            ('(units 99) (units_format 1) '
             '(precision 2)', 1),
            ('(units 2) (units_format 3) '
             '(precision 2)', 1),
            ('(units 2) (units_format 1) '
             '(precision 10)', 1),
            ('(units 2) (units_format 1) '
             '(precision 99)', 1),
            ('(units 4) (units_format 3) '
             '(precision 10)', 3),
            ('(units 4) (units 2) '
             '(units_format 1) '
             '(precision 2)', 2)):
        board, _scan = _vw_parse(dim(fmt))
        assert board.board_edge_unknown_count \
            == want, fmt
    board, _scan = _vw_parse(
        dim('(units 99) (units_format 1) '
            '(precision 2)')
        .replace('"Edge.Cuts") (uuid',
                 '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xd_footprint_locked_placed_tedit_uuid_slots():
    # Round XD：footprint locked/placed/
    # tedit/uuid 值槽完整性披露。合成证
    # 明改前真洞：官方裸 token locked/
    # placed 反计未知一，placed/tedit 不
    # 在白名单合法/畸形同计一无归因。现
    # 裸旗标首声明合法、重复逐个计（跨
    # 形态共用 seen 账），placed 节点同
    # locked 口径，tedit 只认单十六进制
    # token，uuid 既有口径 pin 锁定。
    def fp(extra):
        return _vw_parse(_VW_HEAD + (
            f'(footprint "R" {extra} '
            '(layer "F.Cu") (at 20 10) '
            '(pad "1" smd rect (at 20 10) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))'))

    for extra in ("", "locked", "placed",
                  "locked placed", "(locked)",
                  "(locked yes)", "(locked no)",
                  "(placed)", "(placed yes)",
                  "(placed no)",
                  "(tedit 5F3A2B1C)",
                  "(tedit deadbeef)",
                  'locked placed (tedit 5F3A) '
                  '(uuid "abc-def")'):
        board, scan = fp(extra)
        assert board.footprint_unknown_count \
            == 0, extra
        assert "footprint_unknown_count" \
            not in scan, extra
    for extra, want in (
            ("locked locked", 1),
            ("placed placed", 1),
            ("locked (locked yes)", 1),
            ("(placed yes) placed", 1),
            ("(locked maybe)", 1),
            ("(placed maybe)", 1),
            ("(locked yes extra)", 1),
            ("(tedit)", 1),
            ("(tedit bogus!)", 1),
            ("(tedit 5F3A2B1C9)", 1),
            ("(tedit (5F3A))", 1),
            ("(tedit 5F3A extra)", 1),
            ("(tedit 5F3A) (tedit 5F3B)", 1),
            ("(tedit 5F3A) (tedit bogus!)", 2),
            ('(uuid 12345)', 1),
            ("stray", 1)):
        board, scan = fp(extra)
        assert board.footprint_unknown_count \
            == want, extra
        assert scan["footprint_unknown_count"] \
            == want, extra


def test_xd_dimension_style_enum_ranges():
    # Round XD：板框 dimension style
    # text_position_mode/arrow_direction
    # 枚举范围完整性披露。合成证明改前
    # 真洞：text_position_mode 只认非负
    # 整数，越界 3/99 与合法值同零计数
    # 静默。现按 KiCad 枚举集核 0..2
    # （outside/inline/manual），越界计
    # 一入 board_edge_unknown；arrow_
    # direction 只认 inward/outward 既有
    # 口径 pin 锁定，边界/整值小数合法、
    # 非板框不计数。
    def dim(text_position_mode="0",
            arrow_direction="inward"):
        # XH 交叉残留：补槽改显式传参，
        # 不再按子串探测补合法槽；XI 必备
        # arrow_length/keep_text_aligned
        # 显式全形态。
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d-xd") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            f'(arrow_direction {arrow_direction}) '
            f'(text_position_mode {text_position_mode}) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    for mode in ("0", "1", "2", "2.0"):
        board, scan = _vw_parse(
            dim(text_position_mode=mode))
        assert board.board_edge_unknown_count \
            == 0, mode
        assert "board_edge_unknown_count" \
            not in scan, mode
    for direction in ("inward", "outward"):
        board, scan = _vw_parse(
            dim(arrow_direction=direction))
        assert board.board_edge_unknown_count \
            == 0, direction
        assert "board_edge_unknown_count" \
            not in scan, direction
    for kwargs, want in (
            ({"text_position_mode": "3"}, 1),
            ({"text_position_mode": "99"}, 1),
            ({"text_position_mode": "-1"}, 1),
            ({"text_position_mode": "3",
              "arrow_direction": "sideways"}, 2),
            ({"arrow_direction": "sideways"}, 1),
            ({"arrow_direction": "1"}, 1)):
        board, _scan = _vw_parse(dim(**kwargs))
        assert board.board_edge_unknown_count \
            == want, kwargs
    # XC 交叉残留：format 三枚举负值
    # pin（负值经 _size_mm 拒、计一，
    # 与越界上界分账不合并）。
    for fmt in ("(units -1) (units_format 1) "
                "(precision 2)",
                "(units 2) (units_format -1) "
                "(precision 2)",
                "(units 2) (units_format 1) "
                "(precision -1)"):
        board, _scan = _vw_parse(
            dim().replace('(format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes))',
                            f'(format (prefix "") '
                            f'(suffix "") {fmt} '
                            '(suppress_zeroes yes))',
                            1))
        assert board.board_edge_unknown_count \
            == 1, fmt
    board, _scan = _vw_parse(
        dim(text_position_mode="99")
        .replace('"Edge.Cuts") (uuid',
                 '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xe_pad_drill_offset_value_slots():
    # Round XE：pad drill offset 值槽完
    # 整性披露。合成证明改前真洞：offset
    # 整项只计一，缺双槽/多余二/双畸形/
    # 重复内部畸形同计一无槽级归因；drill
    # 仲裁在 at/size 丢弃之后，丢弃焊盘
    # offset 偏差整段静默。现逐槽审计（缺
    # 槽/畸形逐槽、多余逐个、重复计一且
    # 内部照核），仲裁前移至丢弃判定之
    # 前，oval 有效计数只计入模焊盘，绑
    # 定/连坐口径不变。
    def pad(drill, at="(at 0 0)",
            size="(size 1 1)"):
        return _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) (pad "1" thru_hole '
            f'circle {at} {size} {drill} '
            '(layers "*.Cu") '
            '(net 1 "GND"))))'))

    board, scan = pad("(drill 0.6 (offset 0.1 0))")
    assert board.pad_drill_unknown_count == 0
    assert "pad_drill_unknown_count" not in scan
    assert board.pads[0].drill == 0.6
    assert board.pads[0].drill_offset.x == 0.1
    board, _scan = pad(
        "(drill oval 0.8 0.6 (offset -0.1 0.2))")
    assert board.pad_drill_unknown_count == 0
    assert board.pad_oval_drill_count == 1
    for drill, want in (
            ("(drill 0.6 (offset))", 2),
            ("(drill 0.6 (offset 0.1))", 1),
            ("(drill 0.6 (offset 0.1 0 extra))", 1),
            ("(drill 0.6 (offset 0.1 0 extra "
             "more))", 2),
            ("(drill 0.6 (offset bogus 0))", 1),
            ("(drill 0.6 (offset bogus also))", 2),
            ("(drill 0.6 (offset (0.1) 0))", 1),
            ("(drill 0.6 (offset 0.1 0) "
             "(offset 0 0.1))", 1),
            ("(drill 0.6 (offset 0.1 0) "
             "(offset bogus 0))", 2),
            ("(drill 0.6 (offset bogus 0) "
             "(offset 0.1 0))", 2),
            ("(drill 0.6 (bogus 1))", 1),
            ("(drill oval 0.8 0.6 (offset))", 2)):
        board, scan = pad(drill)
        assert board.pad_drill_unknown_count \
            == want, drill
        assert scan["pad_drill_unknown_count"] \
            == want, drill
        assert board.pads[0].drill is None, drill
        assert board.pads[0].drill_oval is None, \
            drill
    # 丢弃焊盘（at/size 畸形）drill 偏差
    # 仍计，oval 有效计数不计丢弃焊盘。
    board, _scan = pad(
        "(drill 0.6 (offset bogus 0))",
        at="(at bogus 0)")
    assert board.pad_drill_unknown_count == 1
    assert board.malformed_footprint_pad_count \
        == 1
    assert board.pads == ()
    board, _scan = pad(
        "(drill oval 0.8 0.6 (offset 0.1 0))",
        size="(size bogus 1)")
    assert board.pad_drill_unknown_count == 0
    assert board.pad_oval_drill_count == 0
    assert board.pads == ()


def test_xe_dimension_height_leader_length_ranges():
    # Round XE：板框 dimension height/
    # leader_length 值域完整性披露。合成
    # 证明改前真洞：零值与合法值同零计数
    # 静默，延伸线高/引线长为零时标注几
    # 何退化无从归因。现零值计一入
    # board_edge_unknown（重复零值逐节
    # 点计）；height 负值方向合法、非板
    # 框不计数，leader_length 负值既有
    # 拒计不变。
    def dim(extra, typ="aligned"):
        return _VW_HEAD + (
            f'(dimension (type {typ}) '
            '(layer "Edge.Cuts") (uuid "d-xe") '
            '(pts (xy 0 0) (xy 10 0)) '
            f'{extra} (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            '(style (thickness 0.1) (arrow_length 1) (arrow_direction inward) (text_position_mode 0) (keep_text_aligned yes) (extension_height 0.5) (extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    for extra, typ in (
            ("(height 5)", "aligned"),
            ("(height -5)", "aligned"),
            ("(height 5) (orientation 90)",
             "orthogonal"),
            ("(leader_length 5)", "radial")):
        board, scan = _vw_parse(dim(extra, typ))
        assert board.board_edge_unknown_count \
            == 0, (extra, typ)
        assert "board_edge_unknown_count" \
            not in scan, (extra, typ)
    for extra, typ, want in (
            ("(height 0)", "aligned", 1),
            ("(height 0.0)", "aligned", 1),
            ("(height 0) (height 0)",
             "aligned", 3),
            ("(height 0) (orientation 0)",
             "orthogonal", 1),
            ("(leader_length 0)", "radial", 1),
            ("(leader_length -1)", "radial", 1),
            # XG 残留负值对照：同量级 -5，
            # height 负值合法零计（上表），
            # leader_length 负值计一。
            ("(leader_length -5)", "radial", 1),
            ("(height (5))", "aligned", 1),
            # XF 残留：height 非数值/缺槽与
            # leader_length 非数值形态 pin
            # （解析器差异见源码注释）。
            ("(height bogus)", "aligned", 1),
            ("(height)", "aligned", 1),
            ("(leader_length bogus)",
             "radial", 1),
            ("(leader_length (5))", "radial", 1)):
        board, scan = _vw_parse(dim(extra, typ))
        assert board.board_edge_unknown_count \
            == want, (extra, typ)
        assert scan["board_edge_unknown_count"] \
            == want, (extra, typ)
    board, _scan = _vw_parse(
        dim("(height 0)").replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xf_footprint_model_necessity():
    # Round XF：footprint model offset/
    # scale/rotate 必备性披露。合成证明
    # 改前真洞：路径合法却缺三附属（裸
    # 路径/只挂 hide/只挂 offset）与
    # KiCad 写出全形态同零计数静默。现
    # 缺失逐个计 footprint_unknown；路
    # 径缺失/畸形只计路径一不叠加，
    # hide/opacity 可选不虚构，既有
    # fixture 补全形态保原计数。
    # XI：full 补 hide/opacity 全形态。
    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')

    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    assert "(hide no) (opacity 1)" in full
    for model in (
            f'(model "a.step" {full})',
            f'(model "a.step" '
            f'{full.replace("(hide no) (opacity 1)", "(hide yes) (opacity 0.5)")})',
            f'(model "a.step" {full}) '
            f'(model "b.step" {full})'):
        board, scan = _vw_parse(fp(model))
        assert len(board.pads) == 1, model
        assert board.footprint_unknown_count \
            == 0, model
        assert "footprint_unknown_count" \
            not in scan, model
    for model, want in (
            # XI：必备增 hide/opacity，
            # 裸路径 3→5、只挂 hide 3→4。
            ('(model "a.step")', 5),
            ('(model "a.step" (hide yes))', 4),
            ('(model "a.step" '
             '(offset (xyz 0 0 0)))', 4),
            ('(model "a.step" '
             '(scale (xyz 1 1 1)) '
             '(rotate (xyz 0 0 0)))', 3),
            ('(model)', 1),
            ('(model 42)', 1),
            (f'(model 42 {full})', 1),
            ('(model "" (hide yes))', 1)):
        board, scan = _vw_parse(fp(model))
        assert board.footprint_unknown_count \
            == want, model
        assert scan["footprint_unknown_count"] \
            == want, model


def test_xf_dimension_extension_ranges():
    # Round XF：板框 dimension style
    # extension_height/extension_offset
    # 值域完整性披露。合成证明改前真
    # 洞：零值与合法值同零计数静默，延
    # 伸线高/偏移为零时标注几何退化无
    # 从归因。现零值计一入
    # board_edge_unknown（重复零值逐节
    # 点计、重复账另计）；负值既有拒计
    # 不变，非板框不计数。
    def dim(style):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xf") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            f'(style (thickness 0.1) {style} '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    board, scan = _vw_parse(dim(
        '(extension_height 0.5) '
        '(extension_offset 0.5)'))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # XJ：extension 两槽必备，单槽案另
    # 缺另一槽计一。
    for style, want in (
            ('(extension_height 0)', 2),
            ('(extension_offset 0)', 2),
            ('(extension_height 0.0) '
             '(extension_offset 0)', 2),
            ('(extension_height 0) '
             '(extension_height 0)', 4),
            ('(extension_height -1)', 2),
            ('(extension_offset -1)', 2),
            ('(extension_height (0))', 2)):
        board, scan = _vw_parse(dim(style))
        assert board.board_edge_unknown_count \
            == want, style
        assert scan["board_edge_unknown_count"] \
            == want, style
    board, _scan = _vw_parse(
        dim('(extension_height 0)').replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xg_footprint_model_scale_ranges():
    # Round XG：footprint model scale xyz
    # 零/负值域完整性披露。合成证明改前
    # 真洞：offset/scale/rotate 共用带符
    # 号三槽核，scale 零/负分量与合法缩
    # 放同零计数静默，模型压扁/镜像声明
    # 无从归因。现 scale 分量只认正数、
    # 零/负逐槽计 footprint_unknown（重
    # 复内部照核）；offset/rotate 零/负合
    # 法不变。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    def model(scale, extra=""):
        return (
            '(model "a.step" '
            '(offset (xyz -1 0 2)) '
            f'(scale (xyz {scale})) '
            f'(rotate (xyz -90 0 180)) '
            f'(hide no) (opacity 1) {extra})')

    for scale in ("1 1 1", "0.5 2 1"):
        board, scan = _vw_parse(fp(model(scale)))
        assert len(board.pads) == 1, scale
        assert board.footprint_unknown_count \
            == 0, scale
        assert "footprint_unknown_count" \
            not in scan, scale
    for scale, want in (
            ("0 1 1", 1),
            ("1 -1 1", 1),
            ("0 0 0", 3),
            ("-1 -2 -3", 3),
            ("0 -1 1", 2),
            ("1 1", 1),
            ("bogus 1 1", 1)):
        board, scan = _vw_parse(fp(model(scale)))
        assert board.footprint_unknown_count \
            == want, scale
        assert scan["footprint_unknown_count"] \
            == want, scale
    # 重复 scale 内部照核：重复一 + 零分
    # 量一。路径畸形只计路径一不叠加必备
    # 性，scale 内部零分量照计。
    board, _scan = _vw_parse(fp(model(
        "1 1 1", "(scale (xyz 0 1 1))")))
    assert board.footprint_unknown_count == 2
    board, _scan = _vw_parse(fp(
        '(model 42 (offset (xyz 0 0 0)) '
        '(scale (xyz 0 1 1)) '
        '(rotate (xyz 0 0 0)))'))
    assert board.footprint_unknown_count == 2


def test_xg_dimension_style_thickness_arrow_ranges():
    # Round XG：板框 dimension style
    # thickness/arrow_length 零值域完整性
    # 披露。合成证明改前真洞：XF 只收紧
    # extension 两槽，thickness/
    # arrow_length 零值与合法值同零计数
    # 静默，标注线宽/箭头长为零时标注几
    # 何退化无从归因。现四槽零值同计一
    # 入 board_edge_unknown（重复零值逐
    # 节点计、重复账另计）；负值既有拒计
    # 不变，非板框不计数。font thickness
    # 零合法（WB）与本账分开。XI：
    # arrow_length 必备，缺槽案计数 +1。
    def dim(style):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xg") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            f'(style {style} '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(extension_height 0.5) '
            '(extension_offset 0.5) '
            '(keep_text_aligned yes)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    board, scan = _vw_parse(dim(
        '(thickness 0.1) (arrow_length 1)'))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for style, want in (
            ('(thickness 0)', 2),
            ('(thickness 0.0) '
             '(arrow_length 1)', 1),
            ('(thickness 0.1) '
             '(arrow_length 0)', 1),
            ('(thickness 0) '
             '(arrow_length 0)', 2),
            ('(thickness 0) '
             '(thickness 0)', 4),
            ('(thickness -1)', 2),
            ('(thickness 0.1) '
             '(arrow_length -1)', 1),
            ('(thickness 0.1) '
             '(arrow_length (0))', 1),
            ('(arrow_length 0)', 2)):
        board, scan = _vw_parse(dim(style))
        assert board.board_edge_unknown_count \
            == want, style
        assert scan["board_edge_unknown_count"] \
            == want, style
    board, _scan = _vw_parse(
        dim('(thickness 0)').replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xh_footprint_model_offset_rotate_ranges():
    # Round XH：footprint model offset/
    # rotate xyz 值域界完整性披露。合成
    # 证明改前真洞：rotate 只认有限带符
    # 号三槽，(rotate (xyz 720 0 0))/
    # (xyz 0 -720 0) 超一整圈分量与合法
    # 姿态同零计数静默，模型姿态声明未
    # 归一无从归因。现 rotate 分量只认
    # [-360,360] 度、超界逐槽计
    # footprint_unknown（重复内部照
    # 核）；offset 分量界沿 _signed_mm
    # 1e9 含界合法、超界计一，零/负合
    # 法不变。负 scale 镜像口径明示
    # （XG 交叉残留）：KiCad 模型缩放分
    # 量为正，镜像经 rotate/offset 表达，
    # 负 scale 分量非 KiCad 写出形态，
    # XG 计披露 unknown 非 finding。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    def model(offset, rotate, extra=""):
        return (
            '(model "a.step" '
            f'(offset (xyz {offset})) '
            '(scale (xyz 1 1 1)) '
            f'(rotate (xyz {rotate})) '
            f'(hide no) (opacity 1) {extra})')

    for offset, rotate in (
            ("0 0 0", "0 0 0"),
            ("-1 2 -3", "-90 0 180"),
            ("1000000000 0 0", "360 -360 360"),
            ("-1000000000 0 0", "359.5 0 0")):
        board, scan = _vw_parse(
            fp(model(offset, rotate)))
        assert len(board.pads) == 1, rotate
        assert board.footprint_unknown_count \
            == 0, (offset, rotate)
        assert "footprint_unknown_count" \
            not in scan, (offset, rotate)
    for offset, rotate, want in (
            ("0 0 0", "720 0 0", 1),
            ("0 0 0", "0 -720 0", 1),
            ("0 0 0", "361 -361 720", 3),
            ("0 0 0", "360.5 0 0", 1),
            ("1000000001 0 0", "0 0 0", 1),
            ("0 0 -1000000001", "0 0 0", 1),
            ("bogus 0 0", "720 0 0", 2)):
        board, scan = _vw_parse(
            fp(model(offset, rotate)))
        assert board.footprint_unknown_count \
            == want, (offset, rotate)
        assert scan["footprint_unknown_count"] \
            == want, (offset, rotate)
    # 重复 rotate 内部照核：重复一 + 超
    # 界分量一；路径畸形只计路径一不叠
    # 加必备性，rotate 超界照计。
    board, _scan = _vw_parse(fp(model(
        "0 0 0", "0 0 0",
        "(rotate (xyz 720 0 0))")))
    assert board.footprint_unknown_count == 2
    board, _scan = _vw_parse(fp(
        '(model 42 (offset (xyz 0 0 0)) '
        '(scale (xyz 1 1 1)) '
        '(rotate (xyz 720 0 0)))'))
    assert board.footprint_unknown_count == 2


def test_xh_dimension_style_arrow_text_necessity():
    # Round XH：板框 dimension style
    # arrow_direction/text_position_mode
    # 必备性披露。合成证明改前真洞：WU
    # 只把 thickness 列必备，style 缺箭
    # 头方向/文本位置模式与 KiCad 写出
    # 全形态同零计数静默。现非空 style
    # 缺两槽逐个计 board_edge_unknown
    # （空节点已计一不叠加、畸形在场不
    # 叠加缺失、重复节点逐个判）；
    # arrow_length XI 起、extension 两
    # 槽 XJ 起必备（旧口径同步），非板框
    # 不计数。既有 fixture
    # 补全形态保原计数（WA/WC/WU/XA/
    # XD/XF/XG 等，WI 串槽案计数 3→5）。
    def dim(style):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xh") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            f'(style {style}) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    board, scan = _vw_parse(dim(
        '(thickness 0.1) (arrow_length 1) '
        '(arrow_direction inward) '
        '(text_position_mode 0) '
        '(extension_height 0.5) '
        '(extension_offset 0.5) '
        '(keep_text_aligned yes)'))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for style, want in (
            ('(thickness 0.1)', 6),
            ('(thickness 0.1) '
             '(arrow_direction inward)', 5),
            ('(thickness 0.1) '
             '(text_position_mode 0)', 5),
            ('(arrow_direction inward) '
             '(text_position_mode 0)', 5),
            ('(thickness 0.1) '
             '(arrow_direction sideways) '
             '(text_position_mode 0)', 5),
            ('(thickness 0.1) '
             '(arrow_direction inward) '
             '(text_position_mode 99)', 5),
            ('(thickness 0.1) '
             '(arrow_length 1)', 5),
            ('(thickness 0.1) '
             '(arrow_direction inward) '
             '(text_position_mode 0) '
             '(arrow_direction outward)', 5)):
        board, scan = _vw_parse(dim(style))
        assert board.board_edge_unknown_count \
            == want, style
        assert scan["board_edge_unknown_count"] \
            == want, style
    # 空 style 只计一不叠加必备性；重复
    # style 逐个判：首全形态、重复缺两
    # 槽计重复一+缺槽二，共三。
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim('(thickness 0.1) (arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes)')
        .replace(
            '(gr_text',
            '(style (thickness 0.1)) (gr_text',
            1))
    # XI：重复 style 缺四槽，3→5；XJ
    # 首缺 extension 两槽、重复缺六槽，
    # 5→9。
    assert board.board_edge_unknown_count == 9
    board, _scan = _vw_parse(
        dim('(thickness 0.1)').replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xi_footprint_model_hide_opacity_necessity():
    # Round XI：footprint model hide/
    # opacity 必备性与值域完整性披露。
    # 合成证明改前真洞：XF 只把 offset/
    # scale/rotate 列必备，路径合法却缺
    # hide/opacity 与 KiCad 写出全形态同
    # 零计数静默。现缺失逐个计
    # footprint_unknown（畸形在场不叠加
    # 缺失、路径畸形不叠加必备性）；值
    # 域 pin：hide 裸/yes/no 合法、畸形
    # 计一，opacity [0,1] 合法、界外计
    # 一。XH 交叉残留畸形在场+缺槽组合
    # pin：hide 畸形+缺 opacity 共二、
    # opacity 畸形+缺 hide 共二，不合并。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    def model(extra):
        return (
            '(model "a.step" '
            '(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            f'(rotate (xyz 0 0 0)) {extra})')

    for extra in ("(hide) (opacity 0)",
                  "(hide yes) (opacity 1)",
                  "(hide no) (opacity 0.5)"):
        board, scan = _vw_parse(fp(model(extra)))
        assert len(board.pads) == 1, extra
        assert board.footprint_unknown_count \
            == 0, extra
        assert "footprint_unknown_count" \
            not in scan, extra
    for extra, want in (
            ("", 2),
            ("(hide yes)", 1),
            ("(opacity 1)", 1),
            ("(hide bogus) (opacity 1)", 1),
            ("(hide yes) (opacity 1.5)", 1),
            ("(hide yes) (opacity -0.5)", 1),
            ("(hide bogus)", 2),
            ("(opacity bogus)", 2),
            ("(hide yes) (hide no) "
             "(opacity 1)", 1),
            ("(hide yes) (opacity 1) "
             "(opacity 0.5)", 1)):
        board, scan = _vw_parse(fp(model(extra)))
        assert board.footprint_unknown_count \
            == want, extra
        assert scan["footprint_unknown_count"] \
            == want, extra
    # 路径畸形只计路径一不叠加必备性，
    # hide/opacity 内部畸形照计。
    board, _scan = _vw_parse(fp(
        '(model 42 (hide bogus) '
        '(opacity 2))'))
    assert board.footprint_unknown_count == 3


def test_xi_dimension_style_keep_arrow_necessity():
    # Round XI：板框 dimension style
    # keep_text_aligned/arrow_length 必备
    # 性披露。合成证明改前真洞：XH 只把
    # thickness/arrow_direction/
    # text_position_mode 列必备，style 缺
    # 文本对齐/箭头长度与 KiCad 写出全形
    # 态同零计数静默。现非空 style 缺两
    # 槽逐个计 board_edge_unknown（空节
    # 点已计一不叠加、畸形在场不叠加缺
    # 失、重复 style 逐个判）；extension
    # 两槽 XJ 起必备（旧口径同步），非板
    # 框不计数。XH
    # 交叉残留畸形在场+缺槽组合 pin：
    # keep 畸形+缺 arrow_length 共二、
    # arrow_length 畸形+缺 keep 共二。
    def dim(style):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xi") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            f'(style {style}) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    full = ('(thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(extension_height 0.5) '
            '(extension_offset 0.5) '
            '(keep_text_aligned yes)')
    board, scan = _vw_parse(dim(full))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for style, want in (
            ('(thickness 0.1) '
             '(arrow_direction inward) '
             '(text_position_mode 0)', 4),
            ('(thickness 0.1) '
             '(arrow_length 1) '
             '(arrow_direction inward) '
             '(text_position_mode 0)', 3),
            ('(thickness 0.1) '
             '(arrow_direction inward) '
             '(text_position_mode 0) '
             '(keep_text_aligned no)', 3),
            ('(thickness 0.1) '
             '(arrow_direction inward) '
             '(text_position_mode 0) '
             '(keep_text_aligned maybe)', 4),
            ('(thickness 0.1) '
             '(arrow_length bogus) '
             '(arrow_direction inward) '
             '(text_position_mode 0)', 4),
            ('(thickness 0.1) '
             '(arrow_length 0) '
             '(arrow_direction inward) '
             '(text_position_mode 0) '
             '(keep_text_aligned yes)', 3),
            (full + ' (keep_text_aligned no)', 1)):
        board, scan = _vw_parse(dim(style))
        assert board.board_edge_unknown_count \
            == want, style
        assert scan["board_edge_unknown_count"] \
            == want, style
    # 空 style 只计一不叠加必备性；重复
    # style 逐个判：首全形态、重复缺六
    # 槽计重复一+缺槽六，共七（XJ）。
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim(full).replace(
            '(gr_text',
            '(style (thickness 0.1)) (gr_text',
            1))
    assert board.board_edge_unknown_count == 7
    board, _scan = _vw_parse(
        dim('(thickness 0.1)').replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xj_footprint_model_path_extension_variable():
    # Round XJ：footprint model 路径扩展
    # 名与 ${KICAD*_3DMODEL_DIR} 变量形
    # 态完整性披露。合成证明改前真洞：
    # 路径只认单非空非纯数值串，坏扩展
    # 名/无扩展名/畸形变量与合法形态同
    # 零计数静默。现逐项计
    # footprint_unknown：基名非空主干 +
    # step/stp/wrl/iges/igs（大小写不敏
    # 感），$ 只认 ${NAME} 且 KICAD*
    # 3DMODEL 只认 KICAD<数字>_3DMODEL_
    # DIR（KISYS3DMOD/通用变量合法）；
    # 路径畸形只计路径一不叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for path in (
            '"a.step"', '"a.stp"', '"a.wrl"',
            '"a.iges"', '"a.igs"', '"a.STEP"',
            '"${KICAD6_3DMODEL_DIR}/R.3dshapes/R.step"',
            '"${KICAD10_3DMODEL_DIR}/a.step"',
            '"${KISYS3DMOD}/a.wrl"',
            '"${FOO}/a.step"'):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert len(board.pads) == 1, path
        assert board.footprint_unknown_count \
            == 0, path
        assert "footprint_unknown_count" \
            not in scan, path
    for path, want in (
            ('"a.txt"', 1),
            ('"a"', 1),
            ('"a.obj"', 1),
            ('"a.step.bak"', 1),
            ('".step"', 1),
            ('"dir.with.dots/a"', 1),
            ('"${KICAD_3DMODEL_DIR}/a.step"', 1),
            ('"${KICAD6_3DMODEL}/a.step"', 1),
            ('"${KICAD6_3DMODEL_DIR/a.step"', 1),
            ('"${}/a.step"', 1),
            ('"$KICAD6_3DMODEL_DIR/a.step"', 1),
            ('"${KICAD6_3DMODEL_DIR}"', 1),
            ('"${KICAD_3DMODEL_DIR}/a.txt"', 2)):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert board.footprint_unknown_count \
            == want, path
        assert scan["footprint_unknown_count"] \
            == want, path
    # 路径畸形只计路径一，扩展名/变量不
    # 叠加；重复 model 逐个判。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "b.txt" {full})'))
    assert board.footprint_unknown_count == 1


def test_xj_dimension_style_extension_necessity():
    # Round XJ：板框 dimension style
    # extension_height/extension_offset
    # 必备性披露。合成证明改前真洞：XI
    # 仍把 extension 两槽列可选，style
    # 缺延伸线高/偏移与 KiCad 写出全形
    # 态同零计数静默。现非空 style 缺两
    # 槽逐个计 board_edge_unknown（空节
    # 点已计一不叠加、畸形在场不叠加缺
    # 失、重复 style 逐个判），style 七
    # 槽全必备，非板框不计数。
    def dim(style):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xj") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) (format (prefix "") (suffix "") (units 2) (units_format 1) (precision 2) (suppress_zeroes yes)) '
            f'(style {style}) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    full = ('(thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)')
    board, scan = _vw_parse(dim(full))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    base = ('(thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes)')
    for style, want in (
            (base, 2),
            (base + ' (extension_height 0.5)', 1),
            (base + ' (extension_offset 0.5)', 1),
            (base + ' (extension_height 0) '
             '(extension_offset 0.5)', 1),
            (base + ' (extension_height bogus)', 2),
            (full + ' (extension_height 0.5)', 1)):
        board, scan = _vw_parse(dim(style))
        assert board.board_edge_unknown_count \
            == want, style
        assert scan["board_edge_unknown_count"] \
            == want, style
    # 空 style 只计一；重复 style 逐个判：
    # 首全形态、重复缺六槽计重复一+缺槽
    # 六，共七；非板框不计数。
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim(full).replace(
            '(gr_text',
            '(style (thickness 0.1)) (gr_text',
            1))
    assert board.board_edge_unknown_count == 7
    board, _scan = _vw_parse(
        dim(base).replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xk_footprint_model_path_directory():
    # Round XK：footprint model 路径目录
    # 形态完整性披露。合成证明改前真洞：
    # /home/user/a.step、C:/models/a.step
    # 绝对路径、../a.step 上跳段、
    # dir//a.step 空段与变量相对合法形态
    # 同零计数静默。现逐项计
    # footprint_unknown：绝对（首 /、\
    # 或盘符 X:）计一、每个 .. 段计一、
    # 每个内部空段计一（根部空段不与绝
    # 对双计）；./ 点段与反斜杠相对合
    # 法，路径畸形只计路径一不叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for path in (
            '"a.step"', '"dir/a.step"',
            '"./a.step"', '"dir\\\\a.step"',
            '"..a.step"', '"a..b/b.step"',
            '"${KICAD6_3DMODEL_DIR}/a.step"',
            '"${FOO}/dir/a.step"',
            '"a.vrml"', '"a.x3d"',
            '"${FOO}.step"'):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert len(board.pads) == 1, path
        assert board.footprint_unknown_count \
            == 0, path
        assert "footprint_unknown_count" \
            not in scan, path
    for path, want in (
            ('"/home/user/a.step"', 1),
            ('"C:/models/a.step"', 1),
            ('"C:\\\\models\\\\a.step"', 1),
            # XU：UNC 前缀另计一，1→2。
            ('"//server/a.step"', 2),
            ('"../a.step"', 1),
            ('"dir/../a.step"', 1),
            ('"../../a.step"', 2),
            ('"..\\\\a.step"', 1),
            ('"dir//a.step"', 1),
            ('"a//b//c.step"', 2),
            ('"a/../..//b.step"', 3),
            ('"${KICAD6_3DMODEL_DIR}/../a.step"',
             1),
            ('"/a.txt"', 2),
            ('"a.idf"', 1),
            ('"a.emn"', 1),
            ('"a.glb"', 1),
            ('"a.3ds"', 1),
            ('"a.brep"', 1),
            ('"${KICAD_3DMODEL_DIR}/'
             '${KICAD6_3DMODEL}/a.step"', 2)):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert board.footprint_unknown_count \
            == want, path
        assert scan["footprint_unknown_count"] \
            == want, path
    # 路径畸形只计路径一，目录形态不叠
    # 加；重复 model 逐个判。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "../b.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xk_dimension_format_prefix_suffix_suppress_necessity():
    # Round XK：板框 dimension format
    # prefix/suffix/suppress_zeroes 必备
    # 性披露。合成证明改前真洞：format
    # 只必备 units，缺三槽与 KiCad 写出
    # 全形态同零计数静默。现非空 format
    # 缺三槽逐个计 board_edge_unknown
    # （空节点已计一不叠加、畸形在场不
    # 叠加缺失、重复 format 逐个判），
    # override_value 可选不虚构，非板框
    # 不计数。
    def dim(fmt):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xk") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            f'(format {fmt}) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    # XL：units_format/precision 必备，
    # 全形态补两槽保零计数，下案缺槽
    # 期望按六槽必备更新。
    full = ('(prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)')
    board, scan = _vw_parse(dim(full))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for fmt, want in (
            ('(units 2)', 5),
            ('(prefix "P") (units 2)', 4),
            ('(suffix "S") (units 2) '
             '(suppress_zeroes no)', 3),
            ('(prefix "") (suffix "") '
             '(suppress_zeroes yes)', 3),
            ('(prefix (x)) (suffix "") '
             '(units 2) (units_format 1) '
             '(precision 2) '
             '(suppress_zeroes yes)', 1),
            ('(prefix "") (suffix "") (units 2) '
             '(units_format 1) (precision 2) '
             '(suppress_zeroes maybe)', 1),
            (full + ' (prefix "P")', 1)):
        board, scan = _vw_parse(dim(fmt))
        assert board.board_edge_unknown_count \
            == want, fmt
        assert scan["board_edge_unknown_count"] \
            == want, fmt
    # 空 format 只计一；重复 format 逐个
    # 判：首全形态、重复缺五槽计重复一+
    # 缺槽五，共六（XL）；非板框不计数。
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim(full).replace(
            '(style', '(format (units 2)) (style',
            1))
    assert board.board_edge_unknown_count == 6
    _text = dim('(units 2)')
    assert '"Edge.Cuts") (uuid' in _text
    board, _scan = _vw_parse(
        _text.replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xl_footprint_model_path_url_scheme():
    # Round XL：footprint model 路径 URL/
    # 协议形态完整性披露。合成证明改前
    # 真洞：协议形态只靠目录空段误账——
    # http://host/a.step 空段计一归因
    # 错、file:///home/a.step 空段计二
    # 双计、http:a.step/mailto:a.step
    # 无 // 形态零计数静默。现 scheme
    # 前缀（长度大于一区别盘符）计一，
    # // 权威分隔空段不另计，权威后内
    # 部空段/../坏扩展名逐项叠加。XK
    # 残留：盘符相对 X:rel.step 与
    # a:b.step 明示计一，尾空段只计扩
    # 展名账一。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for path in (
            '"a.step"', '"dir/a.step"',
            '"a+b.step"', '"${FOO}/a.step"',
            '"${KICAD6_3DMODEL_DIR}/a.step"'):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert len(board.pads) == 1, path
        assert board.footprint_unknown_count \
            == 0, path
        assert "footprint_unknown_count" \
            not in scan, path
    for path, want in (
            ('"http://example.com/a.step"', 1),
            ('"https://example.com/dir/a.step"',
             1),
            ('"file:///home/user/a.step"', 1),
            ('"file://server/a.step"', 1),
            ('"ftp://h/a.step"', 1),
            ('"http:a.step"', 1),
            ('"file:a.step"', 1),
            ('"mailto:a.step"', 1),
            ('"HTTP://EXAMPLE.COM/A.STEP"', 1),
            ('"http://example.com/a.txt"', 2),
            ('"http://example.com/../a.step"',
             2),
            ('"http://example.com//a.step"', 2),
            ('"http://example.com/a.step?dl=1"',
             3),
            ('"data:model/step;base64,AAAA"', 2),
            ('"dir:name/a.step"', 1),
            ('"C:/a.step"', 1),
            ('"X:rel.step"', 1),
            ('"a:b.step"', 1),
            ('"dir/"', 1),
            ('"a.step/"', 1)):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert board.footprint_unknown_count \
            == want, path
        assert scan["footprint_unknown_count"] \
            == want, path
    # 反斜杠协议分隔同口径计一；路径畸
    # 形只计路径一，协议形态不叠加；重
    # 复 model 逐个判。
    _bs = chr(92)
    board, _scan = _vw_parse(fp(
        f'(model "http:{_bs}{_bs}example.com'
        f'{_bs}a.step" {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "http://h/b.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xl_dimension_format_units_format_precision_necessity():
    # Round XL：板框 dimension format
    # units_format/precision 必备性披
    # 露。合成证明改前真洞：两槽只核在
    # 场枚举范围（XC），缺失与 KiCad 写
    # 出全形态同零计数静默。现非空
    # format 缺两槽逐个计
    # board_edge_unknown（空节点已计一
    # 不叠加、畸形在场不叠加缺失、重复
    # format 逐个判），format 必备至六
    # 槽，override_value 可选不虚构，
    # 非板框不计数。
    def dim(fmt):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xl") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            f'(format {fmt}) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) (render_cache "T" 0))))')

    full = ('(prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)')
    board, scan = _vw_parse(dim(full))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for fmt, want in (
            ('(prefix "") (suffix "") '
             '(units 2) (precision 2) '
             '(suppress_zeroes yes)', 1),
            ('(prefix "") (suffix "") '
             '(units 2) (units_format 1) '
             '(suppress_zeroes yes)', 1),
            ('(prefix "") (suffix "") '
             '(units 2) '
             '(suppress_zeroes yes)', 2),
            ('(units 2)', 5),
            ('(prefix "") (suffix "") '
             '(units 2) (units_format bogus) '
             '(precision 2) '
             '(suppress_zeroes yes)', 1),
            ('(prefix "") (suffix "") '
             '(units 2) (units_format 1) '
             '(precision 99) '
             '(suppress_zeroes yes)', 1),
            (full + ' (precision 3)', 1)):
        board, scan = _vw_parse(dim(fmt))
        assert board.board_edge_unknown_count \
            == want, fmt
        assert scan["board_edge_unknown_count"] \
            == want, fmt
    # 空 format 只计一；重复 format 逐个
    # 判：首全形态、重复缺两槽计重复一+
    # 缺槽二，共三；非板框不计数（子串
    # 断言防 replace 静默失效）。
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(
        dim(full).replace(
            '(style',
            '(format (prefix "") (suffix "") '
            '(units 2) '
            '(suppress_zeroes yes)) (style',
            1))
    assert board.board_edge_unknown_count == 3
    _text = dim('(units 2)')
    assert '"Edge.Cuts") (uuid' in _text
    board, _scan = _vw_parse(
        _text.replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xm_footprint_model_path_whitespace_percent():
    # Round XM：footprint model 路径空白/
    # 百分号编码形态完整性披露。合成证
    # 明改前真洞：路径先 strip 再核，首
    # 尾空白静默吞掉、内部制表与
    # a%20b.step/%41.step 百分号编码形
    # 态零计数。现首/尾空白各计一、内
    # 部非普通空格空白逐字计、每个
    # %XX 编码序列逐个计；内部普通空
    # 格与裸 % 合法不收紧，逐项叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for path in (
            '"a.step"', '"dir/a.step"',
            '"my model.step"', '"100%.step"',
            '"a%2.step"', '"a%zz.step"',
            '"${KICAD6_3DMODEL_DIR}/a.step"'):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert len(board.pads) == 1, path
        assert board.footprint_unknown_count \
            == 0, path
        assert "footprint_unknown_count" \
            not in scan, path
    for path, want in (
            ('" a.step"', 1),
            ('"a.step "', 1),
            ('" a.step "', 2),
            ('"a%20b.step"', 1),
            ('"%41.step"', 1),
            ('"a%20%20b.step"', 2),
            ('"dir%2Fa.step"', 1),
            ('"a%2Fb.txt"', 2),
            ('" http://h/a.step"', 2)):
        board, scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert board.footprint_unknown_count \
            == want, path
        assert scan["footprint_unknown_count"] \
            == want, path
    # 内部控制空白逐字计、首尾控制空白
    # 只计首/尾一不双计；路径畸形只计
    # 路径一；重复 model 逐个判。
    for raw, want in (
            ("a\tb.step", 1),
            ("a\t\tb.step", 2),
            ("\ta.step", 1),
            ("a.step\n", 1),
            ("a\rb.step", 1)):
        board, _scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, repr(raw)
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "b%20c.step" {full})'))
    assert board.footprint_unknown_count == 1
    # XL 交叉残留：scheme 不设白名单
    # （foo/git+ssh/a.b-c 均计一），单
    # 斜杠与权威双分隔混合只计协议
    # 一（权威后混合 XX 起另计）；查询
    # 串 ? 入 XS 非法字符账与扩展名账
    # 叠加、片段只计扩展名一。
    _bs = chr(92)
    for path, want in (
            ('"foo://h/a.step"', 1),
            ('"git+ssh://h/a.step"', 1),
            ('"a.b-c:h/a.step"', 1),
            ('"http:/h/a.step"', 1),
            (f'"http:{_bs}/h/a.step"', 1),
            (f'"http:/{_bs}h/a.step"', 1),
            # XX 起权威后混合分隔另计一：
            # 协议一与混合一共二。
            (f'"http:{_bs}{_bs}h/a.step"', 2),
            ('"a.step?dl=1"', 2),
            ('"a.step#frag"', 1),
            ('"dir/a.step?x"', 2),
            ('"http://h/a.step?dl=1"', 3)):
        board, _scan = _vw_parse(
            fp(f'(model {path} {full})'))
        assert board.footprint_unknown_count \
            == want, path


def test_xm_dimension_gr_text_effects_font_size_necessity():
    # Round XM：板框 dimension gr_text
    # effects font/size 必备性披露。合
    # 成证明改前真洞：effects 只挂
    # justify/hide 缺 font、font 只挂
    # face/thickness 缺 size 均零计数
    # 静默。现非空 effects 缺 font 计
    # 一、非空 font 缺 size 计一（空节
    # 点已计一不叠加、畸形在场不叠加
    # 缺失、重复逐个判），共享 effects
    # 口径；非板框不计数。既有 fixture
    # 更新注明：WI effects 内 hide 案
    # 1→2、WJ effects 内 hide 案 2→3。
    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xm") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xn") (at 5 5) '
            '(layer "Edge.Cuts") '
            f'{eff} (render_cache "T" 0))))')

    board, scan = _vw_parse(dim(
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))'))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    for eff, want in (
            ('(effects (justify left) (hide no))', 1),
            ('(effects (hide yes))', 2),
            # XU：缺 hide 各另计一。
            ('(effects (font (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)))',
             4),
            ('(effects (font (face "x")))', 8),
            ('(effects (font (bold)))', 8),
            ('(effects (font))', 3),
            ('(effects)', 1),
            ('', 1),
            ('(effects (font (size 0 1)))', 9),
            ('(effects (bogus 1))', 4),
            ('(effects (font (bogus 1)))', 10),
            ('(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) '
             '(font (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)))', 4)):
        board, scan = _vw_parse(dim(eff))
        assert board.board_edge_unknown_count \
            == want, eff
        assert scan["board_edge_unknown_count"] \
            == want, eff
    # 重复 effects 逐个判：首全形态、重
    # 复缺 font 计重复一+缺失一，共二；
    # 非板框不计数（子串断言防 replace
    # 静默失效）。
    board, _scan = _vw_parse(dim(
        '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
        '(effects (justify left) (hide no))'))
    assert board.board_edge_unknown_count == 2
    _text = dim('(effects (justify left) (hide no))')
    assert '"Edge.Cuts") (uuid' in _text
    board, _scan = _vw_parse(
        _text.replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xn_footprint_model_path_control_nonascii():
    # Round XN：footprint model 路径控制/
    # 格式字符与非 ASCII 形态完整性披露。
    # 合成证明改前真洞：XM 只计空白类控
    # 制字符，非空白 C0/DEL/C1 控制字符与
    # 零宽/BOM 格式字符零计数静默。现逐字
    # 计 footprint_unknown_count（Cc/Cf
    # 且非空白，空白类已由 XM 计不双计）；
    # 可打印非 ASCII（中文/café/emoji）为
    # 合法 UTF-8 路径不收紧，逐项叠加。
    # XM 交叉残留：%2520 双重编码只计首
    # 层 %25 一序列 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "dir/a.step",
            chr(0x6a21) + chr(0x578b) + ".step",
            "caf" + chr(0xe9) + ".step",
            "a" + chr(0x1f600) + "b.step",
            "dir/" + chr(0x6a21) + ".step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, repr(raw)
        assert board.footprint_unknown_count \
            == 0, repr(raw)
        assert "footprint_unknown_count" \
            not in scan, repr(raw)
    for raw, want in (
            ("a" + chr(1) + "b.step", 1),
            ("a" + chr(7) + "b.step", 1),
            ("a" + chr(0x7f) + "b.step", 1),
            ("a" + chr(0x9f) + "b.step", 1),
            ("a" + chr(1) + chr(2) + "b.step", 2),
            (chr(1) + "a.step", 1),
            ("a.step" + chr(2), 2),
            ("a" + chr(0x200b) + "b.step", 1),
            ("a" + chr(0xfeff) + "b.step", 1),
            (chr(0xfeff) + "a.step", 1),
            ("a" + chr(0x202e) + "b.step", 1),
            ("a" + chr(0xad) + "b.step", 1),
            ("a\tb.step", 1),
            ("a" + chr(0x85) + "b.step", 1),
            ("a" + chr(0xa0) + "b.step", 1),
            ("a" + chr(0x3000) + "b.step", 1),
            ("a" + chr(1) + "b.txt", 2),
            ("a" + chr(1) + "%20b.step", 2),
            ("a%2520b.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, repr(raw)
        assert scan["footprint_unknown_count"] \
            == want, repr(raw)
    # 路径畸形只计路径一；重复 model 逐
    # 个判（干净一 + 控制字符一共一）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "b{chr(1)}c.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xn_dimension_gr_text_uuid_necessity():
    # Round XN：板框 dimension 嵌套 gr_text
    # uuid 必备性披露。合成证明改前真洞：
    # WE 只核在场 uuid 值槽，嵌套 gr_text
    # 缺 uuid 零计数静默。现缺失计一入
    # board_edge_unknown_count（共享
    # gr_text/fp_text 口径同 WT，空/畸形
    # 在场不叠加缺失、重复逐个判、显式
    # 非 Edge.Cuts 整段不核）。既有 fixture
    # canonical 补 uuid 全形态 101 处保原
    # 计数，空 gr_text 3→4 注明。XM 交叉
    # 残留：hide+完整 font/size 零计数、
    # seen/font_seen 畸形在场不叠加缺失。
    def dim(gr):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d-xn") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            f'{gr}))')

    eff = ('(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
           '(render_cache "T" 0)')
    board, scan = _vw_parse(dim(
        f'(gr_text "10" (at 5 5) '
        f'(layer "Edge.Cuts") (uuid "t-1") '
        f'{eff})'))
    assert board.board_edge_unknown_count == 0
    assert "board_edge_unknown_count" not in scan
    # XM 残留：hide/justify 与完整
    # font/size 并存零计数。
    for eff_full in (
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) '
            '(hide yes)) (render_cache "T" 0)',
            '(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
            '(justify left) (hide no)) (render_cache "T" 0)'):
        board, _scan = _vw_parse(dim(
            f'(gr_text "10" (at 5 5) '
            f'(layer "Edge.Cuts") '
            f'(uuid "t-1") {eff_full})'))
        assert board.board_edge_unknown_count \
            == 0, eff_full
    for gr, want in (
            (f'(gr_text "10" (at 5 5) '
             f'(layer "Edge.Cuts") {eff})', 1),
            (f'(gr_text "10" (at 5 5) {eff})',
             1),
            (f'(gr_text "10" (at 5 5) '
             f'(layer "F.SilkS") {eff})', 0),
            (f'(gr_text "10" (at 5 5) '
             f'(layer "Edge.Cuts") (uuid) '
             f'{eff})', 1),
            (f'(gr_text "10" (at 5 5) '
             f'(layer "Edge.Cuts") '
             f'(uuid 42) {eff})', 1),
            (f'(gr_text "10" (at 5 5) '
             f'(layer "Edge.Cuts") '
             f'(uuid "t-1") (uuid "t-2") '
             f'{eff})', 1),
            ('(gr_text "10" (at 5 5) '
             '(layer "Edge.Cuts"))', 3),
            ('(gr_text "10" '
             '(layer "Edge.Cuts"))', 4),
            (f'(gr_text "10" (at 5 5) '
             f'(layer "Edge.Cuts") {eff}) '
             f'(gr_text "11" (at 6 5) '
             f'(layer "Edge.Cuts") {eff})', 3),
            ('(gr_text "10" (at 5 5) '
             '(layer "Edge.Cuts") (uuid "t-1") '
             '(effects (font (face "x") (size 0 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255))) '
             '(render_cache "T" 0))',
             3)):
        board, scan = _vw_parse(dim(gr))
        assert board.board_edge_unknown_count \
            == want, gr
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, gr
    # 顶层 gr_text/fp_text 共享口径：缺
    # uuid 计一、在场零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "x" (at 5 5) '
        f'(layer "Edge.Cuts") {eff}))'))
    assert board.board_edge_text_count == 1
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "x" (at 5 5) '
        f'(layer "Edge.Cuts") (uuid "t-1") '
        f'{eff}))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        f'(fp_text reference "R1" (at 0 0) '
        f'(layer "Edge.Cuts") {eff}) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_text_count == 1
    assert board.board_edge_unknown_count == 1
    # 非板框 dimension 不计数（子串断言
    # 防 replace 静默失效）。
    _text = dim(
        f'(gr_text "10" (at 5 5) '
        f'(layer "Edge.Cuts") {eff})')
    assert '"Edge.Cuts") (uuid' in _text
    board, _scan = _vw_parse(
        _text.replace(
            '"Edge.Cuts") (uuid',
            '"F.SilkS") (uuid', 1))
    assert board.board_edge_dimension_count == 0
    assert board.board_edge_unknown_count == 0


def test_xo_footprint_model_path_private_unassigned():
    # Round XO：footprint model 路径私有区/
    # 未分配码点形态完整性披露。合成证明改
    # 前真洞：XN 只计 Cc/Cf，私有区（Co）
    # 与未分配/非字符（Cn）零计数静默。现
    # 同账逐字计 footprint_unknown_count；
    # 可打印已分配非 ASCII 合法不收紧，逐
    # 项叠加不合并。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step",
            chr(0x6a21) + chr(0x578b) + ".step",
            "caf" + chr(0xe9) + ".step",
            "a" + chr(0x1f600) + "b.step",
            chr(0x3b1) + chr(0x3b2) + ".step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, repr(raw)
        assert board.footprint_unknown_count \
            == 0, repr(raw)
        assert "footprint_unknown_count" \
            not in scan, repr(raw)
    for raw, want in (
            ("a" + chr(0xe000) + "b.step", 1),
            ("a" + chr(0xf8ff) + "b.step", 1),
            ("a" + chr(0xf0000) + "b.step", 1),
            ("a" + chr(0x10fffd) + "b.step", 1),
            ("a" + chr(0xe000) + chr(0xe001)
             + "b.step", 2),
            (chr(0xe000) + "a.step", 1),
            # 尾私有区污染扩展名（ext 为
            # step+U+E000）与 Co 本体逐项
            # 叠加共二（XO 交叉残留注释）。
            ("a.step" + chr(0xe000), 2),
            # 永 Cn 优先（XO 交叉残留）：
            # 非字符 U+FFFF/U+FDD0/U+1FFFE
            # 永不分配、跨 Unicode 版本恒
            # Cn，为主 pin；U+0378/U+0530
            # 为现行未分配，未来版本若分配
            # 则合法零计（旧运行时仍计披
            # 露，见 kicad.py Cn 口径句），
            # 版本相关 pin 在后。
            ("a" + chr(0xffff) + "b.step", 1),
            ("a" + chr(0xfdd0) + "b.step", 1),
            ("a" + chr(0x1fffe) + "b.step", 1),
            ("a" + chr(0x0378) + "b.step", 1),
            ("a" + chr(0x0530) + "b.step", 1),
            ("a" + chr(0xe000) + "b.txt", 2),
            ("a" + chr(0x0378) + "%20b.step", 2),
            ("a" + chr(1) + chr(0xe000)
             + "b.step", 2),
            # XN 残留：ZWJ emoji 序列不豁
            # 免，连接符 Cf 计一、本体零计。
            (chr(0x1f468) + chr(0x200d)
             + chr(0x1f469) + ".step", 1),
            (chr(0x1f468) + chr(0x200d)
             + chr(0x1f469) + chr(0x200d)
             + chr(0x1f467) + ".step", 2)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, repr(raw)
        assert scan["footprint_unknown_count"] \
            == want, repr(raw)
    # 路径畸形只计路径一；重复 model 逐
    # 个判（干净一 + 私有区一共一）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "b{chr(0xe000)}c.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xo_text_box_uuid_necessity():
    # Round XO：板框 gr_text_box/fp_text_box
    # uuid 必备性披露。合成证明改前真洞：
    # XN 只扩 gr_text/fp_text，text_box 缺
    # uuid 零计数静默。现缺失计一入
    # board_edge_unknown_count（空/畸形在
    # 场不叠加缺失、重复逐个判、非
    # Edge.Cuts/无 layer 不计数）。既有
    # canonical fixture 补 uuid 全形态保
    # 原计数（WI/WM/WN/WR/WS 共 15 处，
    # 占位值 "t-xo" 跨 fixture 复用——
    # uuid 唯一性不在判定口径内，只核
    # 在场与值槽形态）；WG/WH/WS 畸形
    # 计数案期望 +缺 uuid 逐项注明。
    eff = ('(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)) '
           '(render_cache "T" 0)')
    for kind in ("gr_text_box", "fp_text_box"):
        def wrap(node):
            if kind == "gr_text_box":
                return _VW_HEAD + node + ")"
            return _VW_HEAD + (
                '(footprint "R" (layer "F.Cu") '
                '(at 0 0) ' + node + ' '
                '(pad "1" smd rect (at 0 0) '
                '(size 1 1) (layers "F.Cu") '
                '(net 1 "GND"))))')

        board, scan = _vw_parse(wrap(
            f'({kind} "x" (start 0 0) '
            f'(end 10 5) (layer "Edge.Cuts") '
            f'(uuid "t-1") {eff})'))
        assert board.board_edge_text_count == 1
        assert board.board_edge_unknown_count \
            == 0, kind
        assert "board_edge_unknown_count" \
            not in scan, kind
        for node, want in (
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "Edge.Cuts") {eff})', 1),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) {eff})', 0),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "F.SilkS") {eff})', 0),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "Edge.Cuts") (uuid) '
                 f'{eff})', 1),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "Edge.Cuts") '
                 f'(uuid 42) {eff})', 1),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "Edge.Cuts") '
                 f'(uuid "t-1") (uuid "t-2") '
                 f'{eff})', 1),
                (f'({kind} "x" '
                 f'(layer "Edge.Cuts"))', 5),
                (f'({kind} "x" (start 0 0) '
                 f'(end 10 5) '
                 f'(layer "Edge.Cuts") {eff}) '
                 f'({kind} "y" (start 0 6) '
                 f'(end 10 11) '
                 f'(layer "Edge.Cuts") {eff})',
                 None)):
            if want is None:
                # 重复 text_box 逐个判：fp 内
                # 两节点同 footprint，gr 顶层
                # 两节点，缺 uuid 各计一共二。
                board, _scan = _vw_parse(
                    wrap(node))
                assert board \
                    .board_edge_unknown_count \
                    == 2, (kind, node)
                continue
            board, scan = _vw_parse(wrap(node))
            assert board \
                .board_edge_unknown_count \
                == want, (kind, node)
            if want:
                assert scan[
                    "board_edge_unknown_count"] \
                    == want, (kind, node)


def test_xp_footprint_model_path_combining_variation():
    # Round XP：footprint model 路径组合记
    # 号/变体选择符形态完整性披露。合成证
    # 明改前真洞：孤儿组合记号（段首/分隔
    # 后无基字）、VS 挂 ASCII/重叠 VS 全零
    # 计数静默，渲染不可见、规范化后不可
    # 区分。现逐字计 footprint_unknown；
    # 有基字组合序列（分解式 café、天城
    # 文/泰文记号、emoji+VS16、CJK+IVS、
    # 键帽、叠加音符）合法零计不收紧。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "cafe" + chr(0x301) + ".step",
            chr(0x915) + chr(0x93f) + ".step",
            chr(0x0e01) + chr(0x0e34) + ".step",
            chr(0x2764) + chr(0xfe0f) + ".step",
            chr(0x845b) + chr(0xe0100) + ".step",
            "1" + chr(0xfe0f) + chr(0x20e3)
            + ".step",
            "a" + chr(0x301) + chr(0x302)
            + ".step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, repr(raw)
        assert board.footprint_unknown_count \
            == 0, repr(raw)
        assert "footprint_unknown_count" \
            not in scan, repr(raw)
    for raw, want in (
            (chr(0x301) + "a.step", 1),
            ("dir/" + chr(0x301) + "a.step", 1),
            ("a " + chr(0x301) + "b.step", 1),
            # 点后孤儿记号污染扩展名逐项叠
            # 加：孤儿一 + 坏扩展名一共二。
            ("a." + chr(0x301) + "step", 2),
            (chr(0xfe0f) + "a.step", 1),
            (chr(0xe0100) + "a.step", 1),
            ("a" + chr(0xfe0f) + ".step", 1),
            ("a1" + chr(0xfe0f) + ".step", 1),
            ("a" + chr(0xe0100) + ".step", 1),
            (chr(0x2764) + chr(0xfe0f)
             + chr(0xfe0f) + ".step", 1),
            (chr(0x20e3) + "a.step", 1),
            (chr(0x93f) + "a.step", 1),
            # 叠孤儿记号只首字无基字计一，
            # 后续记号以记号为基不叠加。
            (chr(0x301) + chr(0x302)
             + "a.step", 1),
            ("a" + chr(0x301) + chr(0xe000)
             + "b.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, repr(raw)
        assert scan["footprint_unknown_count"] \
            == want, repr(raw)
    # 路径畸形只计路径一；重复 model 逐
    # 个判（干净一 + 孤儿一共一）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "{chr(0x301)}b.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xp_board_edge_graphic_uuid_necessity():
    # Round XP：板框图形图元 uuid 必备性
    # 披露。合成证明改前真洞：gr_*/fp_*
    # 图形图元缺 uuid、空/数值 uuid 值槽
    # 全零计数静默（XN/XO 只扩标注）。现
    # 缺失计一入 board_edge_unknown，值
    # 槽同 WE 标注口径（单非空非数值字
    # 符串、多余逐个计、重复计一且内部
    # 照核），非 Edge.Cuts 不计数，段表
    # 不变；旧版缺 uuid 只计披露。
    line = ('(gr_line (start 0 0) (end 10 0) '
            '(stroke (width 0)) '
            '(layer "Edge.Cuts") {uuid})')
    for uuid, want in (
            ('(uuid "u-xp")', 0),
            ('', 1),
            ('(uuid)', 1),
            ('(uuid 42)', 1),
            ('(uuid "u-xp" extra)', 1),
            ('(uuid "u-xp") (uuid "u-xp2")', 1),
            ('(uuid "u-xp") (uuid 42)', 2)):
        board, scan = _vw_parse(_VW_HEAD + (
            line.format(uuid=uuid) + ')'))
        assert board.board_edge_unknown_count \
            == want, uuid
        assert len(board.board_edge_segments) == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 其余图形 kind 缺 uuid 各计一
    # （gr_curve 另几何不猜一共二），
    # fp_ 同口径；两图元逐个判共二。
    for frag, want in (
            ('(gr_rect (start 0 0) (end 10 5) '
             '(stroke (width 0)) (fill none) '
             '(layer "Edge.Cuts"))', 1),
            ('(gr_arc (start 0 0) (mid 5 5) '
             '(end 10 0) (stroke (width 0)) '
             '(fill none) '
             '(layer "Edge.Cuts"))', 1),
            ('(gr_circle (center 0 0) (end 5 0) '
             '(stroke (width 0)) (fill none) '
             '(layer "Edge.Cuts"))', 1),
            ('(gr_poly (pts (xy 0 0) (xy 10 0) '
             '(xy 10 5)) (stroke (width 0)) '
             '(fill none) '
             '(layer "Edge.Cuts"))', 1),
            ('(gr_curve (pts (xy 0 0) (xy 1 1) '
             '(xy 2 1) (xy 3 0)) '
             '(stroke (width 0)) (fill none) '
             '(layer "Edge.Cuts"))', 2),
            ('(footprint "R" (layer "F.Cu") '
             '(at 0 0) (fp_line (start 0 0) '
             '(end 10 0) (stroke (width 0)) '
             '(layer "Edge.Cuts")))', 1),
            ('(footprint "R" (layer "F.Cu") '
             '(at 0 0) (fp_circle (center 0 0) '
             '(end 5 0) (stroke (width 0)) '
             '(fill none) '
             '(layer "Edge.Cuts"))) ', 1)):
        board, _scan = _vw_parse(
            _VW_HEAD + frag + ')')
        assert board.board_edge_unknown_count \
            == want, frag[:30]
    board, _scan = _vw_parse(_VW_HEAD + (
        line.format(uuid='')
        + line.format(uuid='') + ')'))
    assert board.board_edge_unknown_count == 2
    assert len(board.board_edge_segments) == 2
    # 非 Edge.Cuts 缺 uuid 不计数无段。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(stroke (width 0)) '
        '(layer "F.SilkS")))'))
    assert board.board_edge_unknown_count == 0
    assert not board.board_edge_segments



def test_xq_footprint_model_path_windows_reserved_trailing_dot():
    # Round XQ：footprint model 路径
    # Windows 保留设备名/尾随点形态完
    # 整性披露。合成证明改前真洞：
    # CON.step/NUL.wrl/COM1.step 保留
    # 名主干、dir/CON/a.step 目录段、
    # dir./a.step 段尾随点全零计数静
    # 默，Win32 打开绑设备/剥尾随点、
    # 声明不可复现。现逐段计
    # footprint_unknown；COM10/
    # console 近名、./ 点段合法不收
    # 紧。XP 残留：键帽豁免收窄只认
    # VS16，Mc 须基字口径 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "dir/a.step",
            "./a.step", "COM10.step",
            "console.step", "com10.wrl",
            "auxiliary.step", "a..b.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            # 键帽 VS16 豁免、Mc 有基字
            # 合法（XP 残留口径）；井号键
            # 帽段首 ASCII 井号 YH 起计段
            # 首账一，移入下计数表。
            "1" + chr(0xfe0f) + chr(0x20e3)
            + ".step",
            chr(0x915) + chr(0x93f) + ".step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("CON.step", 1),
            ("con.step", 1),
            ("PRN.wrl", 1),
            ("AUX.step", 1),
            ("NUL.step", 1),
            ("COM1.step", 1),
            ("com9.step", 1),
            ("LPT1.step", 1),
            ("lpt9.step", 1),
            ("dir/CON/a.step", 1),
            ("dir\\nul\\a.step", 1),
            ("CON .step", 1),
            ("com" + chr(0xb9) + ".step", 1),
            ("lpt" + chr(0xb2) + ".step", 1),
            ("dir./a.step", 1),
            ("a./b.step", 1),
            ("dir../a.step", 1),
            # 尾段尾随点与扩展名账叠加；
            # 保留名无扩展名/坏扩展名叠加。
            ("a.step.", 2),
            ("CON", 2),
            ("nul.txt", 2),
            ("CON.", 3),
            # CONIN$ 裸 $ 变量账已计一，
            # 不另设保留账双计。
            ("CONIN$.step", 1),
            # 键帽豁免收窄：VS15/IVS 夹
            # 键帽基字与 U+20E3 间照计一；
            # 井号键帽 VS16 豁免不变、段
            # 首井号账计一（YH 期望更
            # 新：0→1）。
            ("#" + chr(0xfe0f) + chr(0x20e3)
             + ".step", 1),
            ("1" + chr(0xfe0e) + chr(0x20e3)
             + ".step", 1),
            ("1" + chr(0xe0100) + chr(0x20e3)
             + ".step", 1),
            # Mc 孤儿：段首/点后无基字计
            # 一（点后另污染扩展名共二），
            # 叠 Mc 只首字计一。
            (chr(0x93f) + "a.step", 1),
            ("a." + chr(0x93f) + "step", 2),
            (chr(0x93f) + chr(0x940)
             + "a.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（干净一 + 保留名一共一）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "CON.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xq_board_edge_annotation_render_cache_necessity():
    # Round XQ：板框标注 render_cache
    # 必备性披露。合成证明改前真洞：
    # gr_text/fp_text/gr_text_box/
    # fp_text_box 及 dimension 嵌套
    # gr_text 全形态缺 render_cache
    # 零计数静默（WF 只核在场内部）。
    # 现缺失计一入 board_edge_unknown
    # （空/畸形在场不叠加缺失、重复
    # 计一且内部照核），非 Edge.Cuts
    # 不计数，条数不变；旧版缺失只计
    # 披露。XP 残留：图形 uuid 重复
    # 路径逐个深核 pin。
    eff = ('(effects (font (face "KiCad Font") (size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))')
    rc = '(render_cache "T" 0)'
    for frag, want in (
            (f'(gr_text "T" (uuid "u1") '
             f'(at 0 0) (layer "Edge.Cuts") '
             f'{eff} {rc})', 0),
            (f'(gr_text "T" (uuid "u1") '
             f'(at 0 0) (layer "Edge.Cuts") '
             f'{eff})', 1),
            (f'(gr_text "T" (uuid "u1") '
             f'(at 0 0) (layer "Edge.Cuts") '
             f'{eff} (render_cache))', 2),
            (f'(gr_text "T" (uuid "u1") '
             f'(at 0 0) (layer "Edge.Cuts") '
             f'{eff} {rc} '
             f'(render_cache "T" bogus))', 2),
            (f'(gr_text_box "T" (start 0 0) '
             f'(end 10 5) (layer "Edge.Cuts") '
             f'(uuid "u1") {eff} {rc})', 0),
            (f'(gr_text_box "T" (start 0 0) '
             f'(end 10 5) (layer "Edge.Cuts") '
             f'(uuid "u1") {eff})', 1),
            (f'(footprint "R" (layer "F.Cu") '
             f'(at 0 0) (fp_text reference '
             f'"R1" (uuid "u1") (at 0 0) '
             f'(layer "Edge.Cuts") {eff} '
             f'{rc}))', 0),
            (f'(footprint "R" (layer "F.Cu") '
             f'(at 0 0) (fp_text reference '
             f'"R1" (uuid "u1") (at 0 0) '
             f'(layer "Edge.Cuts") {eff}))',
             1),
            (f'(footprint "R" (layer "F.Cu") '
             f'(at 0 0) (fp_text_box "T" '
             f'(start 0 0) (end 10 5) '
             f'(layer "Edge.Cuts") '
             f'(uuid "u1") {eff} {rc}))', 0),
            (f'(footprint "R" (layer "F.Cu") '
             f'(at 0 0) (fp_text_box "T" '
             f'(start 0 0) (end 10 5) '
             f'(layer "Edge.Cuts") '
             f'(uuid "u1") {eff}))', 1),
            # 非 Edge.Cuts 缺 render_cache
            # 不计数。
            (f'(gr_text "T" (uuid "u1") '
             f'(at 0 0) (layer "F.SilkS") '
             f'{eff})', 0)):
        board, scan = _vw_parse(
            _VW_HEAD + frag + ')')
        assert board.board_edge_unknown_count \
            == want, frag[:40]
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # dimension 嵌套 gr_text 缺
    # render_cache 计一、在场零计。
    def dim(cache):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-xq") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xq") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} {cache})))')
    board, _scan = _vw_parse(dim(rc))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(''))
    assert board.board_edge_unknown_count == 1
    # XP 残留：图形 uuid 重复路径逐个
    # 深核——重复一 + 第二 uuid 值槽
    # 畸形一共二，必备性不叠加。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_line (start 0 0) (end 10 0) '
        '(stroke (width 0)) '
        '(layer "Edge.Cuts") '
        '(uuid "u-xq") (uuid 42)))'))
    assert board.board_edge_unknown_count == 2
    assert len(board.board_edge_segments) == 1


def test_xr_footprint_model_path_segment_total_length():
    # Round XR：footprint model 路径段长/
    # 总长上限形态完整性披露。合成证明改
    # 前真洞：单段 256 字节、总长 312 字
    # 路径全零计数静默，常见文件系统单分
    # 量 255 字节/Win32 MAX_PATH 259 字
    # 上限下声明不可落盘。现超长段逐段计
    # 一（UTF-8 字节）、总长超 259 计一，
    # 逐项叠加；界内合法。XQ 残留：上标
    # 只认 ¹²³、纯点段豁免 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step",
            "a" * 250 + ".step",
            "d" * 252 + "/a.step",
            chr(0xe9) * 125 + ".step",
            # 上标 ⁴ 不归一、首段点段豁免
            # （内部点段 a/./b.step YC 起
            # 计披露一，不再列合法）。
            "com" + chr(0x2074) + ".step",
            "./a.step", "a/b.step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("a" * 251 + ".step", 1),
            ("dir/" + "a" * 251 + ".step", 2),
            ("d" * 253 + "/a.step", 1),
            (chr(0xe9) * 126 + ".step", 1),
            ("a" * 256 + "/" + "b" * 256
             + ".step", 3),
            ("com" + chr(0xb3) + ".step", 1),
            ("../a.step", 1),
            ("a/.../b.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, (len(raw), want)
        assert scan["footprint_unknown_count"] \
            == want, (len(raw), want)
    # 路径畸形只计路径一；重复 model
    # 逐个判（干净一 + 超长一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a.step" {full}) '
        f'(model "{"a" * 251}.step" {full})'))
    assert board.footprint_unknown_count == 1


def test_xr_board_edge_annotation_effects_font_face_thickness_necessity():
    # Round XR：板框标注 effects font
    # face/thickness 必备性披露。合成证明
    # 改前真洞：font 只挂 size、face+size、
    # size+thickness 全零计数静默（XM 只
    # 扩 size 必备）。现非空 font 缺失逐个
    # 计一入 board_edge_unknown（空 font
    # 不叠加、畸形在场不叠加缺失、重复
    # 逐个判），非 Edge.Cuts 不计数。XQ
    # 残留：render_cache 官方仅 outline
    # 字体写出、stroke 缺失合法，披露口径
    # 宽于写出条件 pin（缺失照计一）。
    # XS 起 effects 缺 justify 另计一，
    # 本节 canonical 补 justify 保原期望。
    rc = '(render_cache "T" 0)'
    full = ('(effects (font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))')
    for eff, cache, want in (
            (full, rc, 0),
            ('(effects (font (size 1 1)) (justify left) (hide no))',
             rc, 6),
            ('(effects (font (face "x") '
             '(size 1 1)) (justify left) (hide no))', rc, 5),
            ('(effects (font (size 1 1) '
             '(thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))', rc, 1),
            ('(effects (font (face "") '
             '(size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))',
             rc, 1),
            ('(effects (font (face "x") '
             '(size 1 1) (thickness -1)) (justify left) (hide no))',
             rc, 5),
            ('(effects (font) (justify left) (hide no))', rc, 1),
            (full + ' (effects (font '
             '(size 1 1)) (justify left) (hide no))', rc, 7),
            # render_cache 披露口径 pin：
            # stroke/TTF face 缺失均计一。
            (full, '', 1),
            ('(effects (font (face "Arial") '
             '(size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))',
             '', 1)):
        frag = (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{eff} {cache})')
        board, scan = _vw_parse(
            _VW_HEAD + frag + ')')
        assert board.board_edge_unknown_count \
            == want, eff
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, eff
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 缺 face/thickness 不
    # 计数；dimension 嵌套 gr_text 缺
    # face 计一、全形态零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text "T" (uuid "u1") (at 0 0) '
        '(layer "F.SilkS") '
        '(effects (font (size 1 1)))))'))
    assert board.board_edge_unknown_count == 0

    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-xr") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xr") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} {rc})))')
    board, _scan = _vw_parse(dim(full))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        '(effects (font (size 1 1) '
        '(thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))'))
    assert board.board_edge_unknown_count == 1


def test_xs_footprint_model_path_windows_illegal_chars():
    # Round XS：footprint model 路径
    # Windows 非法字符形态完整性披露。
    # 合成证明改前真洞：a<b>.step/
    # a|b.step/a*b.step/a?b.step/含引
    # 号/dir/a:b.step 中段冒号全零计
    # 数静默，Win32 文件名禁用
    # <>:"|?* 下声明不可落盘。现逐字
    # 计一入 footprint_unknown，冒号
    # 扣除协议/盘符账首冒号后逐个计，
    # ? 与扩展名账叠加。XR 残留：总长
    # 改 UTF-16 码元计，星平面字符一
    # 字二码元临界 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "dir/a-b_c.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            "a#b.step", "a+b.step", "a(b).step",
            # a[b].step YJ 起入 glob 字符类
            # 账计一（见 YJ 用例），不在此
            # 合法清单。
            "a'b.step", "a,b.step",
            "a;b.step", "a=b.step", "a@b.step",
            "a!b.step", "a~b.step",
            # 星平面临界合法：259 码元
            # （258 码点，emoji 占二码元）。
            "d" * 200 + "/" + "a" * 51
            + chr(0x1F600) + ".step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("a<b>.step", 2), ("a|b.step", 1),
            ("a*b.step", 1), ("a?b.step", 1),
            ('a\\"b.step', 1),
            ("dir/a:b.step", 1),
            ("./a:b.step", 1),
            ("/a:b.step", 2),
            ("a:b:c.step", 2),
            ("C:/a:b.step", 2),
            ("http://h/a:b.step", 2),
            ("dir:name/a.step", 1),
            ("C:/a.step", 1),
            ("a.step?dl=1", 2),
            ("a.step#frag", 1),
            ("<<a>>.step", 4),
            ("dir*/a?.step", 2),
            # 星平面临界超限：259 码点但
            # 260 码元，总长账计一（段长
            # 字节界内不叠加）。
            ("d" * 200 + "/" + "a" * 52
             + chr(0x1F600) + ".step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两非法各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "a|b.step" {full}) '
        f'(model "c*d.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xs_board_edge_annotation_effects_justify_necessity():
    # Round XS：板框标注 effects justify
    # 必备性披露。合成证明改前真洞：
    # effects 只挂 font/font+hide 缺
    # justify 全零计数静默。现非空
    # effects 缺 justify 计一入
    # board_edge_unknown（空 effects 不
    # 叠加、畸形 justify 在场不叠加缺
    # 失、重复逐个判），非 Edge.Cuts
    # 不计数。写出条件：justify 可选、
    # 默认居中可省略，披露口径宽于写
    # 出条件（同 render_cache 先例）。
    # XR 残留：font 畸形计二分解 pin
    # （size-only 缺 face 一+缺
    # thickness 一，justify 在场隔离）。
    rc = '(render_cache "T" 0)'
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255))')
    for eff, want in (
            (f'(effects {font} (justify left) (hide no))',
             0),
            (f'(effects {font})', 2),
            (f'(effects {font} (hide yes))', 1),
            ('(effects (justify left) (hide no))', 1),
            ('(effects (hide yes))', 2),
            ('(effects)', 1),
            (f'(effects {font} (justify bogus))',
             2),
            (f'(effects {font} (justify))', 2),
            (f'(effects {font} (justify left) (hide no)) '
             f'(effects {font})', 3),
            # font 分解（XT 后）：size-only
            # 缺 face/thickness/bold/italic/
            # line_spacing/color 六；face+
            # size 缺 thickness 与四槽共五；
            # 空 font 只计一不叠加必备；
            # font bogus 一 + 缺 size/face/
            # thickness 与四槽共八。
            ('(effects (font (size 1 1)) '
             '(justify left) (hide no))', 6),
            ('(effects (font (face "x") '
             '(size 1 1)) (justify left) (hide no))', 5),
            ('(effects (font (size 1 1) '
             '(thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) '
             '(justify left) (hide no))', 1),
            ('(effects (font) (justify left) (hide no))',
             1),
            ('(effects (font (bogus 1)) '
             '(justify left) (hide no))', 8)):
        board, scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{eff} {rc}))'))
        assert board.board_edge_unknown_count \
            == want, eff
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, eff
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 缺 justify 不计数；
    # dimension 嵌套 gr_text 缺 justify
    # 计一、全形态零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "T" (uuid "u1") (at 0 0) '
        f'(layer "F.SilkS") (effects {font})))'))
    assert board.board_edge_unknown_count == 0

    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-xs") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xs") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} {rc})))')
    board, _scan = _vw_parse(dim(
        f'(effects {font} (justify left) (hide no))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        f'(effects {font})'))
    # XU：缺 justify+hide 共二。
    assert board.board_edge_unknown_count == 2

def test_xt_footprint_model_path_segment_trailing_space():
    # Round XT：footprint model 路径段尾
    # 随空格形态完整性披露。合成证明改
    # 前真洞：dir /a.step、dir /sub
    # /a.step 段尾随普通空格全零计数静
    # 默，Win32 打开时段尾随空格被剥
    # 离。现逐段计一入 footprint_
    # unknown（多空格仍一、纯空格段照
    # 计）；尾段尾随空格已由 XM 路径尾
    # 空白账计一不双计，段内/段首普通
    # 空格合法不收紧，逐项叠加。XS 残
    # 留：冒号判定收敛后协议/盘符首冒
    # 号仍只计一、余冒号逐个计 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "my model.step",
            # 段首空格 dir/ a.step YD 起
            # 计披露一，不再列合法。
            "dir name/a.step", "dir/a.step",
            "a .step",
            "${KICAD6_3DMODEL_DIR}/a.step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    _bs = chr(92)
    for raw, want in (
            ("dir /a.step", 1),
            ("dir  /a.step", 1),
            ("dir /sub /a.step", 2),
            # 文件文本双反斜杠解为字面单
            # 反斜杠分隔，段尾随空格计一。
            (f"dir {_bs}{_bs}a.step", 1),
            ("dir/ /a.step", 1),
            ("CON /a.step", 2),
            ("a.step ", 1),
            ("dir/a.step ", 1),
            ("http://h /a.step", 2),
            # 冒号收敛 pin：协议/盘符首冒
            # 号计一，余冒号逐个计。
            ("dir:name/a.step", 1),
            ("C:/a.step", 1),
            ("a:b:c.step", 2),
            ("dir/a:b.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段尾随空格各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "dir /a.step" {full}) '
        f'(model "sub /b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xt_board_edge_annotation_effects_font_bold_italic_line_spacing_color_necessity():
    # Round XT：板框标注 effects font
    # bold/italic/line_spacing/color 必
    # 备性披露。合成证明改前真洞：font
    # 只挂 face/size/thickness 缺四槽全
    # 零计数静默。现非空 font 缺失逐个
    # 计一入 board_edge_unknown（空
    # font 不叠加、畸形在场不叠加缺
    # 失、重复逐个判），非 Edge.Cuts
    # 不计数。写出条件明示：四槽为可
    # 选节点、非默认时才写出，披露口
    # 径宽于写出条件（同 justify/
    # render_cache 先例）。XS 残留：
    # justify/font 共享口径适用于
    # footprint property effects pin。
    rc = '(render_cache "T" 0)'
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    bare = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15))')
    for eff, want in (
            (f'(effects {font} (justify left) (hide no))',
             0),
            (f'(effects {bare} (justify left) (hide no))',
             4),
            ('(effects (font (face "x") '
             '(size 1 1) (thickness 0.15) '
             '(bold yes)) (justify left) (hide no))', 3),
            ('(effects (font (face "x") '
             '(size 1 1) (thickness 0.15) '
             '(bold yes) (italic yes)) '
             '(justify left) (hide no))', 2),
            ('(effects (font (face "x") '
             '(size 1 1) (thickness 0.15) '
             '(bold yes) (italic yes) '
             '(line_spacing 1.2)) '
             '(justify left) (hide no))', 1),
            # 畸形在场不叠加缺失：bold 畸
            # 形一 + line_spacing 零一 +
            # color 超界一共三。
            ('(effects (font (face "x") '
             '(size 1 1) (thickness 0.15) '
             '(bold maybe) (italic no) '
             '(line_spacing 0) '
             '(color 0 0 0 999)) '
             '(justify left) (hide no))', 3),
            ('(effects (font) (justify left) (hide no))',
             1),
            (f'(effects {font} (justify left) (hide no)) '
             f'(effects {bare} (justify left) (hide no))',
             5)):
        board, scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{eff} {rc}))'))
        assert board.board_edge_unknown_count \
            == want, eff
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, eff
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 缺四槽不计数；
    # dimension 嵌套 gr_text 缺四槽计
    # 四、全形态零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "T" (uuid "u1") (at 0 0) '
        f'(layer "F.SilkS") '
        f'(effects {bare} (justify left) (hide no))))'))
    assert board.board_edge_unknown_count == 0

    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-xt") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xt") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} {rc})))')
    board, _scan = _vw_parse(dim(
        f'(effects {font} (justify left) (hide no))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        f'(effects {bare} (justify left) (hide no))'))
    assert board.board_edge_unknown_count == 4
    # property effects 共享口径：全形
    # 态零计、缺 justify+hide 计二
    # （XU）、缺四槽
    # 计四，入 footprint 账。
    for eff, want in (
            (f'(effects {font} (justify left) (hide no))',
             0),
            (f'(effects {font})', 2),
            (f'(effects {bare} (justify left) (hide no))',
             4)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            '(property "Reference" "R1" '
            '(at 0 1) (layer "F.SilkS") '
            f'{eff})))'))
        assert board.footprint_unknown_count \
            == want, eff


def test_xu_footprint_model_path_unc_device_prefix():
    # Round XU：footprint model 路径
    # UNC/设备路径前缀形态完整性披露。
    # 合成证明改前真洞：双分隔符网络共
    # 享只按普通绝对计一、与本地绝对不
    # 可区分，设备前缀靠 ? 非法字符误
    # 账。现 UNC 另计一（与绝对叠加共
    # 二，XK //server/a.step 1→2 注
    # 明），设备前缀计一不叠 UNC，?
    # /冒号账逐项叠加；单分隔符本地绝
    # 对、scheme 权威不另计。XT 残留：
    # 盘符前缀剥离后逐段判定 pin。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "dir/a.step",
            "${KICAD6_3DMODEL_DIR}/a.step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    _bs = chr(92)
    for raw, want in (
            # UNC：绝对一 + UNC 一共二，
            # 分隔符任意组合/三个以上同
            # 口径；上跳段逐项叠加。
            (f"{_bs}{_bs}server{_bs}share"
             f"{_bs}a.step", 2),
            ("//server/share/a.step", 2),
            # 混合分隔符首段（XX 起另计
            # 混合一）：绝对+UNC+混合共三。
            (f"{_bs}/server{_bs}share"
             f"{_bs}a.step", 3),
            ("///server/share/a.step", 2),
            (f"//server/share/../a.step", 3),
            # 裸 $ 变量账叠加：绝对+UNC+
            # $ 共三。
            (f"{_bs}{_bs}localhost{_bs}c$"
             f"{_bs}a.step", 3),
            # 设备前缀：绝对一 + 设备一，
            # ? 非法字符/冒号逐项叠加；
            # UNC 关键词不另计。
            (f"{_bs}{_bs}?{_bs}C:{_bs}models"
             f"{_bs}a.step", 4),
            (f"{_bs}{_bs}.{_bs}C:{_bs}models"
             f"{_bs}a.step", 3),
            (f"{_bs}{_bs}?{_bs}UNC{_bs}server"
             f"{_bs}share{_bs}a.step", 3),
            ("//?/C:/a.step", 4),
            ("//./C:/a.step", 3),
            (f"{_bs}{_bs}?{_bs}relative"
             f"{_bs}a.step", 3),
            # 单分隔符本地绝对只计一；
            # scheme 权威只计协议一；
            # .. 首段不计 UNC。
            ("/server/share/a.step", 1),
            (f"{_bs}server{_bs}share"
             f"{_bs}a.step", 1),
            ("file://server/share/a.step", 1),
            ("//../a.step", 2),
            # XT 残留盘符剥离 pin：盘符
            # 一 + 剥离后逐段判定（保留
            # 名照计、点段豁免、上跳照
            # 计）；中段冒号只计冒号一。
            ("C:CON.step", 2),
            ("C:./a.step", 1),
            ("C:../a.step", 2),
            ("C:/CON/a.step", 2),
            ("C:/a.step", 1),
            ("dir/C:/a.step", 1)):
        # 文件文本双反斜杠解为字面单
        # 反斜杠，raw 中 _bs 须双写。
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两 UNC 各二共四）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    unc = (f"{_bs}{_bs}server{_bs}share"
           f"{_bs}a.step").replace(_bs, _bs * 2)
    board, _scan = _vw_parse(fp(
        f'(model "{unc}" {full}) '
        f'(model "{unc}" {full})'))
    assert board.footprint_unknown_count == 4


def test_xu_board_edge_annotation_effects_hide_necessity():
    # Round XU：板框标注 effects hide
    # 必备性披露。合成证明改前真洞：
    # effects 只挂 font+justify 缺 hide
    # 全零计数静默。现非空 effects 缺
    # hide 计一入 board_edge_unknown
    # （空 effects 不叠加、畸形 hide 在
    # 场不叠加缺失、重复逐个判），非
    # Edge.Cuts 不计数。写出条件：hide
    # 可选、默认可见可省略，披露口径宽
    # 于写出条件（同 justify/render_
    # cache 先例）；共享口径适用于
    # footprint property effects。
    # 既有 fixture 更新注明：canonical
    # 全形态补 (hide no) 135 处保原计
    # 数，裸/畸形案期望 +缺 hide 逐项
    # 注明（WA 22→23、WB 13→16、WG/
    # WH 10→11、XM/XS/XT 各案）。
    rc = '(render_cache "T" 0)'
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    for eff, want in (
            (f'(effects {font} (justify left) '
             '(hide no))', 0),
            (f'(effects {font} (justify left) '
             '(hide yes))', 0),
            (f'(effects {font} (justify left))',
             1),
            (f'(effects {font})', 2),
            ('(effects (justify left))', 2),
            ('(effects (hide yes))', 2),
            ('(effects)', 1),
            # 畸形 hide 在场只计值槽畸形
            # 不叠加缺失：畸形一+多余一。
            (f'(effects {font} (justify left) '
             '(hide maybe extra))', 2),
            (f'(effects {font} (justify left) '
             '(hide no)) '
             f'(effects {font} (justify left))',
             2)):
        board, scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{eff} {rc}))'))
        assert board.board_edge_unknown_count \
            == want, eff
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, eff
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 缺 hide 不计数；
    # dimension 嵌套 gr_text 缺 hide 计
    # 一、全形态零计。
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "T" (uuid "u1") (at 0 0) '
        f'(layer "F.SilkS") '
        f'(effects {font} (justify left))))'))
    assert board.board_edge_unknown_count == 0

    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) (layer "Edge.Cuts") '
            '(uuid "d-xu") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t-xu") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} {rc})))')
    board, _scan = _vw_parse(dim(
        f'(effects {font} (justify left) '
        '(hide no))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        f'(effects {font} (justify left))'))
    assert board.board_edge_unknown_count == 1
    # property effects 共享口径：全形
    # 态零计、缺 hide 计一、缺 justify+
    # hide 计二，入 footprint 账。
    for eff, want in (
            (f'(effects {font} (justify left) '
             '(hide no))', 0),
            (f'(effects {font} (justify left))',
             1),
            (f'(effects {font})', 2)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            '(property "Reference" "R1" '
            '(at 0 1) (layer "F.SilkS") '
            f'{eff})))'))
        assert board.footprint_unknown_count \
            == want, eff


def test_xv_footprint_model_path_windows_env_var():
    # Round XV：footprint model 路径
    # Windows 环境变量 %VAR% 形态完整
    # 性披露。合成证明改前真洞：
    # %FOO%/a.step、%KICAD6_3DMODEL_
    # DIR%/a.step、%FOO/a.step 未闭合、
    # %% 空名全零计数静默，KiCad 只展
    # 开 ${NAME}、%VAR% 不展开。现闭
    # 合 %NAME% 逐个计一、未闭合跟分
    # 隔符计一、%% 空名计一入
    # footprint_unknown_count；跨度
    # 内 %XX 不另计编码账，跨度外照
    # 计；裸 % 与 ${NAME} 合法不变。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "dir/a.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            "${FOO}/a.step", "100%.step",
            "%/a.step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("%FOO%/a.step", 1),
            ("%KICAD6_3DMODEL_DIR%/a.step", 1),
            ("%PATH%/a.step", 1),
            ("dir/%FOO%.step", 1),
            ("%FOO%%BAR%/a.step", 3),
            ("%FOO-BAR%/a.step", 1),
            # 未闭合跟分隔符、空名逐个计。
            ("%FOO/a.step", 1),
            ("%%/a.step", 1),
            # 跨度内 %XX 不双计：%AB% 只计
            # 环境变量一；跨度外编码叠加，
            # 共享闭合 %FOO%20b.step 编码
            # 账不双计、YB 后邻接另计一
            # 共二（XV 期望一更新注明）；
            # 相邻双变量 YB 后邻接另计一
            # 共三（XV 期望二更新注明）。
            ("%AB%/a.step", 1),
            ("%A1%/a.step", 1),
            ("%FOO%/a%20b.step", 2),
            ("%FOO%20b.step", 2),
            ("a%20b.step", 1),
            # 无扩展名账叠加不合并。
            ("dir/%FOO%", 2),
            # XU 残留设备前缀 lead>=2：
            # 三分隔符同双分隔符计设备一。
            ("///?/C:/a.step", 4),
            ("///./C:/a.step", 3),
            ("////?/C:/a.step", 4)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两 %FOO% 各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "%FOO%/a.step" {full}) '
        f'(model "%FOO%/a.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xv_board_edge_annotation_effects_font_face_domain():
    # Round XV：板框标注 effects font
    # face 字体名值域完整性披露。合成
    # 证明改前真洞：纯数值名、首尾空
    # 白、内部制表/换行、零宽/私有区/
    # 未分配码点、路径分隔符与合法字
    # 体名同零计数静默。现值域外计一
    # 入 board_edge_unknown_count（单
    # 槽一计、多缺陷不叠加）；内部普
    # 通空格、连字符/数字后缀、可打印
    # 非 ASCII 合法。共享口径适用于
    # footprint property effects。
    rc = '(render_cache "T" 0)'

    def eff(face):
        return (
            f'(effects (font (face "{face}") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255)) '
            '(justify left) (hide no))')

    for face, want in (
            ("KiCad Font", 0),
            ("Arial", 0),
            ("x", 0),
            ("Font-2", 0),
            ("中文", 0),
            ("", 1),
            ("123", 1),
            ("1.5", 1),
            (" Arial", 1),
            ("Arial ", 1),
            ("Ari\tal", 1),
            ("Arial\n", 1),
            ("dir/Arial", 1),
            (chr(0x200b) + "Arial", 1),
            (chr(0xe000) + "Arial", 1),
            (chr(0x0378) + "Arial", 1),
            (chr(0x01) + "Arial", 1),
            (chr(0xa0) + "Arial", 1),
            # 多缺陷单槽只计一。
            (" dir/Arial ", 1)):
        board, scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{eff(face)} {rc}))'))
        assert board.board_edge_unknown_count \
            == want, repr(face)
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want, repr(face)
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 反斜杠分隔符（文件文本双写解为
    # 字面单反斜杠）计一。
    bs = chr(92)
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "T" (uuid "u1") (at 0 0) '
        f'(layer "Edge.Cuts") '
        f'{eff("dir" + bs * 2 + "Arial")} '
        f'{rc}))'))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 不计数；property
    # effects 共享口径：合法零计、纯
    # 数值名计一入 footprint 账。
    board, _scan = _vw_parse(_VW_HEAD + (
        f'(gr_text "T" (uuid "u1") (at 0 0) '
        f'(layer "F.SilkS") {eff("123")} '
        f'{rc}))'))
    assert board.board_edge_unknown_count == 0
    for face, want in (("KiCad Font", 0),
                       ("123", 1)):
        board, _scan = _vw_parse(_VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            '(property "Reference" "R1" '
            '(at 0 1) (layer "F.SilkS") '
            f'{eff(face)})))'))
        assert board.footprint_unknown_count \
            == want, face
    # XU 残留旧版 hide 在 effects 外
    # 口径：直挂 hide 本身合法只核值
    # 槽，但不抵 effects 内 hide 必备
    # 性——直挂在场而 effects 缺 hide
    # 仍计一，畸形直挂另计一共二；
    # effects 全形态时直挂不另计。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    for extra, eff2, want in (
            ("(hide yes)",
             f'(effects {font} '
             '(justify left))', 1),
            ("(hide bogus)",
             f'(effects {font} '
             '(justify left))', 2),
            ("(hide yes)",
             f'(effects {font} '
             '(justify left) (hide no))', 0)):
        board, _scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'{extra} {eff2} {rc}))'))
        assert board.board_edge_unknown_count \
            == want, extra


def test_xw_footprint_model_path_short_name_tilde():
    # Round XW：footprint model 路径
    # 8.3 短文件名波浪号形态完整性披
    # 露。合成证明改前真洞：
    # MODEL~1.step、PROGRA~1/a.step、
    # ABCDE~12.step 全零计数静默，短
    # 名别名跨机/跨目录不稳定。现逐
    # 段计一入 footprint_unknown_
    # count：段主干一至六字符 + ~ +
    # 非零起数字且主干不超八字符；
    # 波浪号非别名形态合法不变，与
    # 扩展名账逐项叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    for raw in (
            "a.step", "backup~.step",
            "~model.step", "model~draft.step",
            "longfilename~1.step",
            "ABCDEF~12.step", "a~1b.step",
            "MODEL~0.step", "my file~1.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            # XV 残留环境变量边界：数字/
            # 连字符起、名内点/空格非变量
            # 形态零计，%9% 编码账亦不入。
            "%-FOO%/a.step", "%FOO.BAR%/a.step",
            "%FOO BAR%/a.step", "%9%/a.step"):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("MODEL~1.step", 1),
            ("a~1.step", 1),
            ("ABCDEF~1.step", 1),
            ("ABCDE~12.step", 1),
            ("PROGRA~1/a.step", 1),
            ("dir/MODEL~2.wrl", 1),
            ("CON~1.step", 1),
            # 目录段与尾段逐段计，扩展名
            # 账叠加不合并：别名二与
            # .STE 扩展名一共三；无扩展
            # 名别名一与扩展名一共二。
            ("LONGDI~1/LONGFI~1.STE", 3),
            ("MODEL~1", 2),
            # XV 残留环境变量名 Unicode
            # 口径：中文/café/下划线起名
            # 同计一（非 ASCII-only）；
            # 数字起只计 %1F 编码一；段
            # 内闭合照计且 YB 前后邻接各
            # 一共三（XW 期望一更新注
            # 明），闭合后余 % 只共一。
            ("%中文%/a.step", 1),
            ("%café%/a.step", 1),
            ("%_FOO%/a.step", 1),
            ("%1FOO%/a.step", 1),
            ("a%FOO%b.step", 3),
            ("%FOO%%/a.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两 MODEL~1 各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "MODEL~1.step" {full}) '
        f'(model "MODEL~1.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xw_board_edge_dimension_format_prefix_suffix_domain():
    # Round XW：板框 dimension format
    # prefix/suffix 文本值域完整性披
    # 露。合成证明改前真洞：制表/换
    # 行、零宽/私有区/未分配码点/控
    # 制字符与合法标注文本同零计数静
    # 默。现值域外计一入
    # board_edge_unknown_count（单
    # 槽一计、两槽各自判）；空串、普
    # 通空格含首尾分隔、可打印非
    # ASCII、纯数值与斜杠文本合法。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def dim(prefix, suffix,
            layer="Edge.Cuts", fmt=None):
        if fmt is None:
            fmt = (
                f'(format (prefix "{prefix}") '
                f'(suffix "{suffix}") '
                '(units 2) (units_format 1) '
                '(precision 2) '
                '(suppress_zeroes yes))')
        return _VW_HEAD + (
            '(dimension (type aligned) '
            f'(layer "{layer}") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            f'(height 5) {fmt} '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            f'(at 5 2) (layer "{layer}") '
            f'(effects {font} '
            '(justify left) (hide no)) '
            '(render_cache "10" 0))))')

    for prefix, suffix, want in (
            ("", "", 0),
            ("R", " mm", 0),
            ("Ø", "±0.1", 0),
            ("2x ", "", 0),
            (" ", " ", 0),
            ("中文", "", 0),
            ("dir/R", "mm/s", 0),
            ("123", "456", 0),
            ("A\tB", "", 1),
            ("", "mm\n", 1),
            (chr(0x200b) + "R", "", 1),
            ("", chr(0xe000), 1),
            (chr(0x0378), "", 1),
            (chr(0x01), "", 1),
            (chr(0xa0), "", 1),
            # 两槽各自判共二；单槽多缺陷
            # 只计一。
            ("A\tB", "mm\n", 2),
            ("A\t" + chr(0x200b), "", 1)):
        board, scan = _vw_parse(
            dim(prefix, suffix))
        assert board.board_edge_dimension_count \
            == 1
        assert board.board_edge_unknown_count \
            == want, (repr(prefix),
                      repr(suffix))
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 不计数；重复
    # prefix 逐个判（重复一与两槽值
    # 域各一共三）。
    board, _scan = _vw_parse(
        dim("A\tB", "", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        "", "", fmt=(
            '(format (prefix "A\tB") '
            '(prefix "A\tB") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes))')))
    assert board.board_edge_unknown_count == 3
    # XV 残留 face 纯数值形态口径：
    # _signed_mm 按 float 有限有界形
    # 态判，指数/正号/小数/下划线/全
    # 角数字计一；inf/nan/溢出指数非
    # 有限不入数值账、合法零计。
    for face, want in (
            ("1e3", 1), ("+1", 1), (".5", 1),
            ("1_000", 1), ("１２３", 1),
            ("inf", 0), ("nan", 0),
            ("1e999", 0)):
        board, _scan = _vw_parse(_VW_HEAD + (
            f'(gr_text "T" (uuid "u1") '
            f'(at 0 0) (layer "Edge.Cuts") '
            f'(effects (font (face "{face}") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255)) '
            '(justify left) (hide no)) '
            '(render_cache "T" 0)))'))
        assert board.board_edge_unknown_count \
            == want, face


def test_xx_footprint_model_path_mixed_separators():
    # Round XX：footprint model 路径
    # 混合分隔符形态完整性披露。合成
    # 证明改前真洞：dir/sub\a.step、
    # dir\sub/a.step 与纯斜杠/纯反斜
    # 杠同零计数静默，反斜杠在 POSIX
    # 非分隔符、混合声明跨平台不可复
    # 现。现剥离 scheme/盘符后的目录
    # 路径同时含 / 与 \ 计一（形态一
    # 计、多次切换不叠加）；纯形态合
    # 法不变，scheme 权威双分隔符不
    # 入判，UNC/盘符/变量混合逐项叠
    # 加。既有 fixture 更新：XU 混合
    # UNC 首段案 2→3。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw in (
            "a.step", "dir/sub/a.step",
            f"dir{_bs}sub{_bs}a.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            f"${{KICAD6_3DMODEL_DIR}}"
            f"{_bs}a.step",
            # XW 残留：隐藏段合法零计；
            # 别名编号只认 ASCII 数字，
            # 非 ASCII 数字尾不认别名。
            ".hidden/a.step",
            "dir/.hidden/a.step", ".a.step",
            "MODEL~١.step",
            "MODEL~1١.step"):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            (f"dir/sub{_bs}a.step", 1),
            (f"dir{_bs}sub/a.step", 1),
            # 多次切换形态只计一。
            (f"dir/sub{_bs}a/b.step", 1),
            (f"${{KICAD6_3DMODEL_DIR}}"
             f"{_bs}sub/a.step", 1),
            (f"${{KICAD6_3DMODEL_DIR}}"
             f"/sub{_bs}a.step", 1),
            # UNC/盘符账逐项叠加。
            (f"//server/share{_bs}a.step", 3),
            (f"{_bs}{_bs}server{_bs}share"
             "/a.step", 3),
            (f"C:{_bs}models/a.step", 2),
            (f"C:/models{_bs}a.step", 2),
            # scheme 权威混合分隔只计协议
            # 一；权威后混合叠加共二。
            (f"http:{_bs}/h/a.step", 1),
            (f"http:/{_bs}h/a.step", 1),
            (f"http://h/a{_bs}b.step", 2),
            # XY 残留显式 pin：单反斜杠
            # 权威分隔不剥离（sexpr 内写
            # http:\\h/a.step），协议一与
            # 混合一共二，同 XM 期望。与
            # 上 http:\/h 差异（XZ，XY 交
            # 叉残留注释）：\/ 为权威双分
            # 隔符对、剥离后无混合只计协
            # 议一；\h 单分隔符非权威对、
            # 不剥离，余路径 \ 与 / 混合
            # 再计一。
            (f"http:{_bs}h/a.step", 2),
            # 保留名账叠加不合并。
            (f"dir/CON{_bs}a/b.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两混合各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    mixed = f"dir/sub{_bs}a.step".replace(
        _bs, _bs * 2)
    board, _scan = _vw_parse(fp(
        f'(model "{mixed}" {full}) '
        f'(model "{mixed}" {full})'))
    assert board.footprint_unknown_count == 2


def test_xx_board_edge_dimension_format_override_value_domain():
    # Round XX：板框 dimension format
    # override_value 文本值域完整性披
    # 露。合成证明改前真洞：XW 只扩
    # prefix/suffix，override 非空后
    # 制表/换行、零宽/私有区/未分配/
    # 控制字符与合法覆盖同零计数静
    # 默。现同值域计一（单槽一计、空
    # 值账不双计）；整段显示文本首尾
    # 普通空格同计一，内部空格/可打
    # 印非 ASCII/纯数值合法。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def dim(override, layer="Edge.Cuts",
            fmt=None):
        if fmt is None:
            fmt = (
                '(format (prefix "") '
                '(suffix "") (units 2) '
                '(units_format 1) '
                '(precision 2) '
                '(suppress_zeroes yes) '
                f'(override_value "{override}"))')
        return _VW_HEAD + (
            '(dimension (type aligned) '
            f'(layer "{layer}") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            f'(height 5) {fmt} '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            f'(at 5 2) (layer "{layer}") '
            f'(effects {font} '
            '(justify left) (hide no)) '
            '(render_cache "10" 0))))')

    for override, want in (
            ("10mm", 0), ("10 mm", 0),
            ("Ø10", 0), ("中文10", 0),
            ("123", 0),
            (" 10mm", 1), ("10mm ", 1),
            (" 10mm ", 1),
            ("10\tmm", 1), ("10\nmm", 1),
            (chr(0x200b) + "10", 1),
            (chr(0xe000), 1),
            (chr(0x0378), 1),
            (chr(0x01) + "0", 1),
            (chr(0xa0) + "10", 1),
            # 空/纯空白只计空值账一，不与
            # 值域账双计；单槽多缺陷一计。
            ("", 1), ("  ", 1), (" \t", 1),
            (" 10\t" + chr(0x200b), 1)):
        board, scan = _vw_parse(dim(override))
        assert board.board_edge_dimension_count \
            == 1
        assert board.board_edge_unknown_count \
            == want, repr(override)
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 不计数；重复
    # override 逐个判（重复一与两槽
    # 值域各一共三）。
    board, _scan = _vw_parse(
        dim("10\tmm", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        "", fmt=(
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes) '
            '(override_value "10\tmm") '
            '(override_value " 10mm"))')))
    assert board.board_edge_unknown_count == 3
    # XW 残留重复 suffix 对称用例：
    # 与 XW 重复 prefix 同口径，重复
    # 一与两槽值域各一共三。
    board, _scan = _vw_parse(dim(
        "", fmt=(
            '(format (prefix "") '
            '(suffix "mm\n") '
            '(suffix "mm\n") (units 2) '
            '(units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes))')))
    assert board.board_edge_unknown_count == 3


def test_xy_footprint_model_path_tilde_home():
    # Round XY：footprint model 路径波
    # 浪号家目录展开形态完整性披露。
    # 合成证明改前真洞：~/a.step、
    # ~user/a.step、~\a.step 与字面相
    # 对路径同零计数静默，KiCad 只认
    # ${NAME} 展开、波浪号不展开。现
    # 首段 ~/~user 后跟分隔符计一；
    # 无分隔符 ~model.step 与中段
    # dir/~/a.step 字面合法，保留名/
    # 混合分隔逐项叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw in (
            "a.step", "~model.step",
            "backup~.step", "dir/~/a.step",
            f"dir{_bs}~{_bs}a.step",
            "${KICAD6_3DMODEL_DIR}/a.step"):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("~/a.step", 1),
            ("~user/a.step", 1),
            (f"~{_bs}a.step", 1),
            (f"~user{_bs}models{_bs}a.step", 1),
            ("~+/a.step", 1),
            ("~-/a.step", 1),
            ("~user name/a.step", 1),
            # 用户名形态口径（XZ，XY 交叉
            # 残留）：~ 后任意非分隔符串
            # 均计一，不核用户名合法性。
            ("~user.name/a.step", 1),
            ("~123/a.step", 1),
            ("~~/a.step", 1),
            # 保留名/混合分隔账逐项叠加。
            ("~/CON/a.step", 2),
            (f"~/sub{_bs}a.step", 2),
            (f"~user/sub{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两家目录形态各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "~/a.step" {full}) '
        f'(model "~user/a.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xy_board_edge_gr_fp_text_domain():
    # Round XY：板框标注 gr_text/fp_text
    # 文本值域完整性披露。合成证明改
    # 前真洞：空/纯空白文本、零宽/私
    # 有区/未分配/控制字符与合法标注
    # 同零计数静默（XW/XX 只扩
    # dimension format 文本槽）。现文
    # 本槽值域外计一（单槽一计）；多
    # 行换行/制表、首尾普通空格、可
    # 打印非 ASCII 合法，dimension 嵌
    # 套 gr_text 递归同口径，非
    # Edge.Cuts 不计数。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    eff = (f'(effects {font} '
           '(justify left) (hide no))')

    def gr(text, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(gr_text "{text}" (uuid "t1") '
            f'(at 5 2) (layer "{layer}") '
            f'{eff} (render_cache "T" 0)))')

    def fpt(text, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            f'(fp_text user "{text}" '
            '(uuid "t1") (at 5 2) '
            f'(layer "{layer}") {eff} '
            '(render_cache "T" 0)) '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    for fn, text, want in (
            (gr, "REV A", 0), (gr, " REV ", 0),
            (gr, "LINE1\\nLINE2", 0),
            (gr, "A\\tB", 0),
            (gr, "Ø10 中文", 0),
            (gr, "123", 0),
            (gr, "", 1), (gr, "  ", 1),
            (gr, "\\n\\t", 1),
            (gr, chr(0x200b) + "REV", 1),
            (gr, "A" + chr(0xe000), 1),
            (gr, "A" + chr(0x0378), 1),
            (gr, "A" + chr(0x01), 1),
            (gr, chr(0xa0) + "REV", 1),
            (gr, "A" + chr(0x3000) + "B", 1),
            # 单槽多缺陷只计一。
            (gr, chr(0x200b) + chr(0xe000), 1),
            (fpt, "BOARD", 0),
            (fpt, "LINE1\\nLINE2", 0),
            (fpt, "", 1), (fpt, "  ", 1),
            (fpt, chr(0x200b), 1),
            (fpt, "A" + chr(0x01), 1)):
        board, scan = _vw_parse(fn(text))
        assert board.board_edge_text_count == 1
        assert board.board_edge_unknown_count \
            == want, repr(text)
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 不计数（gr/fp 同）。
    for fn in (gr, fpt):
        board, _scan = _vw_parse(
            fn("", layer="F.SilkS"))
        assert board.board_edge_unknown_count \
            == 0
    # dimension 嵌套 gr_text 递归同口
    # 径：空文本计一，合法文本零计。
    def dim(text):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            f'(gr_text "{text}" (uuid "t1") '
            '(at 5 2) (layer "Edge.Cuts") '
            f'{eff} (render_cache "T" 0))))')

    board, _scan = _vw_parse(dim(""))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim("10"))
    assert board.board_edge_unknown_count == 0


def test_xz_footprint_model_path_variable_nesting_adjacency():
    # Round XZ：footprint model 路径变
    # 量嵌套/变量后紧跟非分隔符形态
    # 完整性披露。合成证明改前真洞：
    # ${FOO}bar/a.step、
    # ${KICAD6_3DMODEL_DIR}models/
    # a.step、${FOO}${BAR}/a.step 变
    # 量后紧跟非分隔符拼接与段界形
    # 态同零计数静默。现合法变量后紧
    # 跟字符非 / \ . 且非结尾逐个计
    # 一；${FOO}.step 扩展名界与变量
    # 前字面缀合法，嵌套外层畸形与内
    # 层邻接逐项叠加。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw in (
            "${FOO}/a.step",
            f"${{FOO}}{_bs}a.step",
            "${FOO}.step",
            # pre${FOO}/a.step 字面前缀拼
            # 接 YA 起计一（见 YA 用例）。
            "${FOO}/${BAR}/a.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            "a.step"):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("${FOO}bar/a.step", 1),
            ("${FOO}-bar/a.step", 1),
            ("${FOO}_bar/a.step", 1),
            ("${FOO} bar/a.step", 1),
            ("${KICAD6_3DMODEL_DIR}models/a.step",
             1),
            ("dir/${FOO}bar.step", 1),
            # 前后双拼接 YA 起两账共二
            # （XZ 时只计后邻接一）。
            ("a${FOO}b.step", 2),
            # 相邻双变量：首变量后紧跟 $
            # 计一，次变量后分隔符合法。
            ("${FOO}${BAR}/a.step", 1),
            ("${FOO}${BAR}.step", 1),
            # 双拼接逐个计。
            ("${FOO}bar/${BAR}baz/a.step", 2),
            # 嵌套：外层 $ 畸形一 + 内层
            # 变量后紧跟 } 邻接一共二。
            ("${${FOO}}/a.step", 2),
            # YA 起内层变量前字面 FOO 另
            # 计前缀拼接一，共三。
            ("${FOO${BAR}}/a.step", 3),
            # 多余闭合括号邻接一。
            ("${FOO}}/a.step", 1),
            # 坏 KICAD 变量与邻接叠加。
            ("${KICAD_3DMODEL_DIR}models/a.step",
             2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两拼接形态各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "${{FOO}}bar/a.step" {full}) '
        f'(model "${{BAR}}baz/a.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_xz_board_edge_text_box_domain():
    # Round XZ：板框标注 gr_text_box/
    # fp_text_box 文本值域完整性披露。
    # 合成证明改前真洞：XY 只扩
    # gr_text/fp_text，text_box 首标量
    # 空/纯空白/零宽等值域外文本与合
    # 法标注同零计数静默。现同口径计
    # 一（单槽一计）；多行换行/制表、
    # 首尾普通空格、可打印非 ASCII 合
    # 法，非 Edge.Cuts 不计数。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    eff = (f'(effects {font} '
           '(justify left) (hide no))')

    def gr(text, layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(gr_text_box "{text}" '
            '(uuid "t1") (start 0 0) '
            f'(end 10 5) (layer "{layer}") '
            f'{eff} (render_cache "T" 0)))')

    def fpt(text, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            f'(fp_text_box "{text}" '
            '(uuid "t1") (start 0 0) '
            f'(end 10 5) (layer "{layer}") '
            f'{eff} (render_cache "T" 0)) '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    for fn, text, want in (
            (gr, "REV A", 0), (gr, " REV ", 0),
            (gr, "LINE1\\nLINE2", 0),
            (gr, "A\\tB", 0),
            (gr, "Ø10 中文", 0),
            (gr, "123", 0),
            (gr, "", 1), (gr, "  ", 1),
            (gr, "\\n\\t", 1),
            (gr, chr(0x200b) + "REV", 1),
            (gr, "A" + chr(0xe000), 1),
            (gr, "A" + chr(0x0378), 1),
            (gr, "A" + chr(0x01), 1),
            (gr, chr(0xa0) + "REV", 1),
            # 单槽多缺陷只计一。
            (gr, chr(0x200b) + chr(0xe000), 1),
            (fpt, "BOARD", 0),
            (fpt, "LINE1\\nLINE2", 0),
            (fpt, "", 1), (fpt, "  ", 1),
            (fpt, chr(0x200b), 1),
            (fpt, "A" + chr(0x01), 1)):
        board, scan = _vw_parse(fn(text))
        assert board.board_edge_text_count == 1
        assert board.board_edge_unknown_count \
            == want, repr(text)
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 非 Edge.Cuts 不计数（gr/fp 同）。
    for fn in (gr, fpt):
        board, _scan = _vw_parse(
            fn("", layer="F.SilkS"))
        assert board.board_edge_unknown_count \
            == 0
    # fp_text 文本槽必备性（XZ，XY 交
    # 叉残留）：只挂类型/零标量计板框
    # 账一，property 冲突账另计一逐项
    # 叠加；非 Edge.Cuts 板框账不计。
    def fp_text_missing(inner, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            f'(fp_text {inner} '
            '(uuid "t1") (at 5 2) '
            f'(layer "{layer}") {eff} '
            '(render_cache "T" 0)) '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    for inner in ("user", "reference", ""):
        board, scan = _vw_parse(
            fp_text_missing(inner))
        assert board.board_edge_unknown_count \
            == 1, inner
        assert scan[
            "footprint_property_conflict_count"] \
            == 1, inner
    board, _scan = _vw_parse(fp_text_missing(
        "user", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0


def test_ya_footprint_model_path_variable_prefix_adjacency():
    # Round YA：footprint model 路径变
    # 量前紧跟非分隔符（字面前缀拼
    # 接）形态完整性披露。合成证明改
    # 前真洞：pre${FOO}/a.step、
    # dir/pre${FOO}/a.step 字面前缀拼
    # 接与段界形态同零计数静默（XZ
    # 只核变量后邻接）。现合法变量前
    # 紧跟字符非 / \ . 且非路径首逐个
    # 计一；相邻双变量/嵌套不双计，
    # 前后双拼接两账共二。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw in (
            "${FOO}/a.step",
            f"dir{_bs}${{FOO}}{_bs}a.step",
            "dir/${FOO}/a.step",
            ".${FOO}/a.step",
            "${FOO}.step",
            "${KICAD6_3DMODEL_DIR}/a.step",
            "a.step"):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == 0, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("pre${FOO}/a.step", 1),
            ("dir/pre${FOO}/a.step", 1),
            # YE 期望更新：-${FOO} 段首连
            # 字符一与变量前邻接一叠加共
            # 二（原只计前邻接一）。
            ("-${FOO}/a.step", 2),
            ("_${FOO}/a.step", 1),
            ("pre${KICAD6_3DMODEL_DIR}/a.step",
             1),
            # 双前缀拼接逐个计。
            ("pre${FOO}/pre${BAR}/a.step", 2),
            # 前后双拼接两账共二。
            ("a${FOO}b.step", 2),
            ("pre${FOO}bar/a.step", 2),
            # 相邻双变量只计 XZ 后邻接一，
            # 前账不双计（XZ 交叉残留）；
            # 次变量后再拼接 baz 另计后邻
            # 接一，叠加共二。
            ("${FOO}${BAR}/a.step", 1),
            ("${FOO}${BAR}baz/a.step", 2),
            # 嵌套外层畸形+内层后邻接共
            # 二，前账不叠加。
            ("${${FOO}}/a.step", 2),
            # 坏 KICAD 变量与前缀拼接叠加。
            ("pre${KICAD_3DMODEL_DIR}/a.step",
             2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两前缀拼接各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "pre${{FOO}}/a.step" {full}) '
        f'(model "pre${{BAR}}/a.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_ya_board_edge_dimension_render_cache_text_domain():
    # Round YA：板框 dimension 嵌套
    # gr_text render_cache 文本值域完
    # 整性披露。合成证明改前真洞：WF
    # 只核文本槽单标量在场，缓存文本
    # 零宽/私有区/未分配/控制字符与
    # 合法字形缓存同零计数静默。现同
    # XY 值域计一（单槽一计）；空串/
    # 纯普通空格无字形合法不变（WF
    # pin），多行换行/制表合法，非
    # Edge.Cuts 不计数，顶层 gr_text
    # 共享口径同核。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    eff = (f'(effects {font} '
           '(justify left) (hide no))')

    def dim(cache, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(height 2) '
            '(gr_text "10" (uuid "t1") '
            f'(at 1 2) (layer "{layer}") '
            f'{eff} {cache}) '
            '(uuid "d1") (pts (xy 0 0) '
            '(xy 1 1)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            f'(layer "{layer}")))')

    for text, want in (
            ("10", 0), (" ", 0), ("", 0),
            ("Ø10 中文", 0),
            ("1\\n0", 0), ("1\\t0", 0),
            (chr(0x200b) + "10", 1),
            ("1" + chr(0xe000), 1),
            ("1" + chr(0x0378), 1),
            ("1" + chr(0x01), 1),
            (chr(0xa0) + "10", 1),
            # 单槽多缺陷只计一。
            (chr(0x200b) + chr(0xe000), 1)):
        board, scan = _vw_parse(dim(
            f'(render_cache "{text}" 0)'))
        assert board.board_edge_dimension_count \
            == 1
        assert board.board_edge_unknown_count \
            == want, repr(text)
        if want:
            assert scan[
                "board_edge_unknown_count"] \
                == want
        else:
            assert "board_edge_unknown_count" \
                not in scan
    # 值域与角度畸形逐项叠加共二；重
    # 复 render_cache 重复一+值域一
    # 共二，内部照核。
    board, _scan = _vw_parse(dim(
        '(render_cache "' + chr(0x200b)
        + '10" bogus)'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        '(render_cache "10" 0) '
        '(render_cache "' + chr(0x200b)
        + '10" 0)'))
    assert board.board_edge_unknown_count == 2
    # 非 Edge.Cuts 不计数；顶层 gr_text
    # render_cache 共享口径同核。
    board, _scan = _vw_parse(dim(
        '(render_cache "' + chr(0x200b)
        + '10" 0)', layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text "10" (uuid "t1") (at 1 2) '
        '(layer "Edge.Cuts") '
        f'{eff} (render_cache "'
        + chr(0x200b) + '10" 0)))'))
    assert board.board_edge_unknown_count == 1

def test_yb_footprint_model_path_env_var_adjacency():
    # Round YB：footprint model 路径
    # Windows 环境变量 %VAR% 前后邻接
    # 拼接形态完整性披露。合成证明改
    # 前真洞：pre%FOO%/a.step 前缀拼
    # 接、%FOO%bar/a.step 后缀拼接与
    # 段界形态 %FOO%/a.step 同只计本
    # 体一静默（XV 只计本体，XZ/YA
    # 只扩 ${NAME} 邻接）。现闭合
    # %NAME% 前后紧跟非 / \ . 逐个
    # 计一；相邻双变量后邻接计一不
    # 双计，闭合后余 % 不另计，未闭
    # 合/空名只计本体。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    # 段界/扩展名界/隐藏段界只计本体
    # 一；合法字面路径零计。
    for raw, want in (
            ("%FOO%/a.step", 1),
            ("dir/%FOO%/a.step", 1),
            (f"dir{_bs}%FOO%{_bs}a.step", 1),
            (".%FOO%/a.step", 1),
            ("dir/.%FOO%/a.step", 1),
            ("%FOO%.step", 1),
            ("dir/%FOO%.step", 1),
            ("%FOO%%/a.step", 1),
            ("%FOO/a.step", 1),
            ("%%/a.step", 1),
            ("a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        if want:
            assert scan[
                "footprint_unknown_count"] == want
        else:
            assert "footprint_unknown_count" \
                not in scan, raw
    for raw, want in (
            # 前缀/后缀拼接各另计一。
            ("pre%FOO%/a.step", 2),
            ("dir/pre%FOO%/a.step", 2),
            # YE 期望更新：-%FOO% 段首连
            # 字符一与本体/前邻接叠加共三
            # （原本体与前邻接共二）。
            ("-%FOO%/a.step", 3),
            ("%FOO%bar/a.step", 2),
            ("%FOO%-bar/a.step", 2),
            # 前后双拼接三账共三；双前缀
            # 拼接逐个计共四（本体二与前
            # 邻接二）。
            ("pre%FOO%bar/a.step", 3),
            ("a%FOO%b.step", 3),
            ("pre%FOO%/pre%BAR%/a.step", 4),
            # 相邻双变量后邻接计一共三，
            # 次变量后再拼接另计一共四。
            ("%FOO%%BAR%/a.step", 3),
            ("%FOO%%BAR%baz/a.step", 4),
            # 共享闭合后邻接计一、编码账
            # 不双计共二。
            ("%FOO%20b.step", 2),
            # YA 残留前邻接豁免收窄：点
            # 只限段首、字面花括号计一
            # （${NAME} 与 %VAR% 同口
            # 径）；相邻/嵌套豁免不变。
            ("a.${FOO}/a.step", 1),
            # ZC 期望更新：段首右花括号
            # 入段首账、与变量前邻接叠
            # 加共二（原只计前邻接一）。
            ("}${FOO}/a.step", 2),
            ("{${FOO}/a.step", 1),
            ("a.%FOO%/a.step", 2),
            # YA 残留 Cf 连接符口径：
            # ZWNJ/ZWJ 逐个计披露一。
            ("a" + chr(0x200c) + "b.step", 1),
            ("a" + chr(0x200d) + "b.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两前缀拼接各二共四）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "pre%FOO%/a.step" {full}) '
        f'(model "pre%BAR%/a.step" {full})'))
    assert board.footprint_unknown_count == 4


def test_yb_board_edge_annotation_at_angle_bound():
    # Round YB：板框标注 at 角度值域
    # 界完整性披露。合成证明改前真
    # 洞：WE 只认有限带符号数，(at 1
    # 2 720)/(at 1 2 -720) 超一整圈
    # 未归一角度与合法角度同零计数
    # 静默（XH 只扩 model rotate 分
    # 量界）。现超 [-360, 360] 计一
    # 入 board_edge_unknown_count
    # （360 整圈合法、畸形不双计）；
    # dimension 嵌套 gr_text 递归同
    # 口径，非 Edge.Cuts 不计数。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    eff = (f'(effects {font} '
           '(justify left) (hide no))')

    def gt(at, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_text "10" (uuid "t1") '
            f'(at {at}) (layer "{layer}") '
            f'{eff} (render_cache "10" 0)))')

    for at, want in (
            ("1 2", 0), ("1 2 0", 0),
            ("1 2 90", 0), ("1 2 -90", 0),
            ("1 2 360", 0), ("1 2 -360", 0),
            ("1 2 359.5", 0),
            ("1 2 361", 1), ("1 2 -361", 1),
            ("1 2 720", 1), ("1 2 -720", 1),
            # 畸形角度既有计一不双计；坐
            # 标畸形与超界逐项叠加共二；
            # 多余 token 逐个计叠加共二。
            ("1 2 bogus", 1),
            ("bogus 2 720", 2),
            ("1 2 720 extra", 2)):
        board, scan = _vw_parse(gt(at))
        assert board.board_edge_unknown_count \
            == want, at
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, at
    # 重复 at 重复一与超界一叠加共
    # 二，内部照核；非 Edge.Cuts 超
    # 界不计数。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text "10" (uuid "t1") (at 1 2) '
        '(at 1 2 720) (layer "Edge.Cuts") '
        f'{eff} (render_cache "10" 0)))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(
        gt("1 2 720", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    # dimension 嵌套 gr_text at 超界
    # 递归同口径计一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(dimension (type aligned) '
        '(height 2) '
        '(gr_text "10" (uuid "t1") '
        '(at 1 2 720) (layer "Edge.Cuts") '
        f'{eff} (render_cache "10" 0)) '
        '(uuid "d1") (pts (xy 0 0) '
        '(xy 1 1)) '
        '(format (prefix "") (suffix "") '
        '(units 2) (units_format 1) '
        '(precision 2) '
        '(suppress_zeroes yes)) '
        '(style (thickness 0.1) '
        '(arrow_length 1) '
        '(arrow_direction inward) '
        '(text_position_mode 0) '
        '(keep_text_aligned yes) '
        '(extension_height 0.5) '
        '(extension_offset 0.5)) '
        '(layer "Edge.Cuts")))'))
    assert board.board_edge_dimension_count == 1
    assert board.board_edge_unknown_count == 1


def test_yc_footprint_model_path_internal_dot_segment():
    # Round YC：footprint model 路径内部
    # 点段（/./）形态完整性披露。合成证
    # 明改前真洞：dir/./a.step、
    # dir/./sub/./a.step 内部 . 段与规范
    # 相对路径同零计数静默（XK 只计 ..
    # 上跳与内部空段）。现非首段 . 段逐
    # 个计一；首段 ./ 合法、设备前缀点
    # 段不双计、隐藏段合法。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 首段点段/隐藏段合法零计；
            # 盘符相对首段点只计盘符一；
            # 设备前缀点段只入设备账。
            ("./a.step", 0),
            (f".{_bs}a.step", 0),
            (".hidden/a.step", 0),
            ("dir/.hidden/a.step", 0),
            ("a.step", 0),
            ("C:./a.step", 1),
            ("//./C:/a.step", 3),
            ("///./C:/a.step", 3),
            ("http://./a.step", 1),
            ("${FOO}.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        if want:
            assert scan[
                "footprint_unknown_count"] == want
        else:
            assert "footprint_unknown_count" \
                not in scan, raw
    for raw, want in (
            # 内部点段逐个计；次点段/尾
            # 点段照计（尾与扩展名叠加）。
            ("dir/./a.step", 1),
            ("a/./b.step", 1),
            ("dir/./sub/./a.step", 2),
            ("././a.step", 1),
            ("${FOO}/./a.step", 1),
            (f"dir{_bs}.{_bs}a.step", 1),
            ("dir/.", 2),
            ("a.step/.", 2),
            # 与既有各账逐项叠加：混合
            # 分隔/绝对/盘符/协议/UNC/
            # 设备次点段。
            (f"dir/.{_bs}a.step", 2),
            # YC 残留首段口径 pin：/./ 与
            # C:/./ 点段段序一照计（尾随
            # 形态另叠扩展名账共三），唯
            # C:./ 点段段序零豁免（上表
            # 合法列只计盘符一）。
            ("/./a.step", 2),
            ("C:/./a.step", 2),
            ("/./", 3),
            ("C:/./", 3),
            ("./", 1),
            ("http://h/./a.step", 2),
            ("//server/./a.step", 3),
            ("//././a.step", 3),
            ("dir/../a.step", 1),
            # YB 残留：} 豁免与本体同一
            # 变量名字符集（下划线/数字名
            # 相邻只计后邻接一，连字符名
            # 非法本体与邻接共二）；后邻接
            # 点豁免分账（扩展名界合法、
            # 点段尾随点另账不静默）。
            ("${FOO_1}${BAR_2}/a.step", 1),
            ("${9}${FOO}/a.step", 1),
            ("${FOO-BAR}${BAZ}/a.step", 2),
            ("${FOO}./a.step", 1),
            ("%FOO%.step", 1),
            ("%FOO%./a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两内部点段各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "dir/./a.step" {full}) '
        f'(model "sub/./b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yc_board_edge_dimension_orientation_angle_bound():
    # Round YC：板框 dimension
    # orientation 角度值域界完整性披
    # 露。合成证明改前真洞：WD 只认单
    # 有限带符号数，(orientation 720)/
    # (orientation -720) 超一整圈未归
    # 一方向与合法方向同零计数静默
    # （YB 只扩标注 at 角度界）。现超
    # [-360, 360] 计一入
    # board_edge_unknown_count（360
    # 整圈合法、畸形不双计）；错挂
    # type 账另计叠加，非 Edge.Cuts
    # 不计数。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    eff = (f'(effects {font} '
           '(justify left) (hide no))')

    def dim(orient, typ="orthogonal",
            layer="Edge.Cuts", extra=""):
        return _VW_HEAD + (
            f'(dimension (type {typ}) '
            f'(height 2) (orientation {orient}) '
            f'{extra}'
            '(gr_text "10" (uuid "t1") '
            '(at 1 2) (layer "Edge.Cuts") '
            f'{eff} (render_cache "10" 0)) '
            '(uuid "d1") (pts (xy 0 0) '
            '(xy 1 1)) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            f'(layer "{layer}")))')

    for orient, want in (
            ("0", 0), ("90", 0), ("-90", 0),
            ("360", 0), ("-360", 0),
            ("359.5", 0),
            ("361", 1), ("-361", 1),
            ("720", 1), ("-720", 1),
            # 畸形/缺槽既有计一不双计；
            # 多余 token 逐个计叠加共二。
            ("bogus", 1), ("", 1),
            ("720 extra", 2)):
        board, scan = _vw_parse(dim(orient))
        assert board.board_edge_dimension_count == 1
        assert board.board_edge_unknown_count \
            == want, orient
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, orient
    # 重复 orientation 重复一与超界一
    # 叠加共二，内部照核；aligned 错
    # 挂 orientation 账与超界账叠加
    # 共二；非 Edge.Cuts 超界不计数。
    board, _scan = _vw_parse(dim(
        "90", extra="(orientation 720) "))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        "720", typ="aligned"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        "720", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0


def test_yd_footprint_model_path_segment_leading_space():
    # Round YD：footprint model 路径段首
    # 空格形态完整性披露。合成证明改前
    # 真洞：dir/ a.step、dir/ sub/ a.step
    # 段首普通空格与合法段内空格同零计
    # 数静默（XT 只计段尾随并明示段首
    # 合法）。现逐段计一；纯空格段不双
    # 计、段内空格合法、首段首空白只
    # 入 XM 账。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内空格/首段首空白（XM 一）/
            # 纯空格段（XT 尾随一）口径不
            # 变，合法零计不虚构键。
            ("a.step", 0),
            ("my model.step", 0),
            ("dir name/a.step", 0),
            (" a.step", 1),
            ("dir/ /a.step", 1)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        if want:
            assert scan[
                "footprint_unknown_count"] == want
        else:
            assert "footprint_unknown_count" \
                not in scan, raw
    for raw, want in (
            # 段首空格逐段计（多空格仍
            # 一），反斜杠分隔同口径。
            ("dir/ a.step", 1),
            ("dir/  a.step", 1),
            ("dir/ sub/ a.step", 2),
            (f"dir{_bs} a.step", 1),
            ("${FOO}/ a.step", 1),
            # 与既有各账逐项叠加：段尾随
            # 空格/盘符/协议/路径尾空白；
            # 保留名段首空格只计段首一
            # （主干带空格非保留名）。
            ("dir/ sub /a.step", 2),
            ("C:/ a.step", 2),
            ("http://h/ a.step", 2),
            ("dir/ a.step ", 2),
            ("dir/ CON/a.step", 1),
            ("dir/ .hidden/a.step", 1)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首空格各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "dir/ a.step" {full}) '
        f'(model "sub/ b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yd_board_edge_effects_font_color_integer_domain():
    # Round YD：板框标注 effects font
    # color 通道整数值域完整性披露。合
    # 成证明改前真洞：WB 只核四槽数值
    # 0..255，(color 1.5 0 0 255) 非整
    # 数通道/alpha 254.5 与整数形态同
    # 零计数静默。现只认规范整数形态
    # 0..255 逐槽计一（整数值非规范形
    # 态同计）；畸形/超界不双计，非
    # Edge.Cuts 不计数。
    def gr(color, layer="Edge.Cuts",
           extra_color=""):
        font = ('(font (face "KiCad Font") '
                '(size 1 1) (thickness 0.15) '
                '(bold no) (italic no) '
                '(line_spacing 1.0) '
                f'(color {color}){extra_color})')
        eff = (f'(effects {font} '
               '(justify left) (hide no))')
        return _VW_HEAD + (
            f'(gr_text "T" (uuid "t1") '
            f'(at 1 2) (layer "{layer}") '
            f'{eff} (render_cache "T" 0)))')

    for color, want in (
            ("0 0 0 255", 0),
            ("255 255 255 255", 0),
            ("10 20 30 40", 0),
            # 非整数通道逐槽计，alpha 同
            # 口径；双分数通道共二。
            ("1.5 0 0 255", 1),
            ("0 2.5 0 255", 1),
            ("0 0 0 254.5", 1),
            ("1.5 2.5 0 255", 2),
            # 整数值非规范形态同计一。
            ("1.0 0 0 255", 1),
            ("1e2 0 0 255", 1),
            ("+1 0 0 255", 1),
            ("01 0 0 255", 1),
            ("1_0 0 0 255", 1),
            ("-0 0 0 255", 1),
            # 畸形/缺槽/超界既有计一不双
            # 计（256.5 单槽只一）；多余
            # token 逐个计叠加。
            ("256 0 0 255", 1),
            ("256.5 0 0 255", 1),
            ("-1 0 0 255", 1),
            ("bogus 0 0 255", 1),
            ("0 0 0", 1),
            ("0 0 0 255 9", 1)):
        board, scan = _vw_parse(gr(color))
        assert board.board_edge_unknown_count \
            == want, color
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, color
    # 重复 color 重复一与非整数一叠加
    # 共二，内部照核；非 Edge.Cuts 非
    # 整数通道不计数。
    board, _scan = _vw_parse(gr(
        "0 0 0 255",
        extra_color=" (color 1.5 0 0 255)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(gr(
        "1.5 0 0 255", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0


def test_ye_footprint_model_path_segment_leading_hyphen():
    # Round YE：footprint model 路径段首
    # 连字符（选项式段）形态完整性披
    # 露。合成证明改前真洞：-model.step、
    # dir/-model.step、dir/--models/a.step
    # 与合法段内连字符同零计数静默。现
    # 剥离 scheme/盘符后逐段计一；段内
    # 连字符/Unicode 减号合法，裸 -/--
    # 段照计。YD 残留 pin 同入本用例。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内连字符/Unicode 减号与短
            # 横线（非 ASCII 连字符）合法
            # 零计，合法零计不虚构键。
            ("a.step", 0),
            ("my-model.step", 0),
            ("dir-name/a.step", 0),
            ("dir/my-model.step", 0),
            ("−model.step", 0),
            ("–model.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首连字符逐段计（多连字符
            # 仍一，裸 -/-- 段照计），反
            # 斜杠分隔同口径。
            ("-model.step", 1),
            ("dir/-model.step", 1),
            ("dir/--models/a.step", 1),
            ("-dir/-model.step", 2),
            ("dir/-/a.step", 1),
            ("dir/--/a.step", 1),
            ("-1.step", 1),
            ("-.hidden/a.step", 1),
            ("${FOO}/-a.step", 1),
            (f"dir{_bs}-a.step", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/设备/8.3 别
            # 名/尾随点/尾随空格/变量邻
            # 接/混合分隔；保留名段首连
            # 字符只计段首一（主干带连字
            # 符非保留名），段首空格后连
            # 字符只入 YD 段首空格账一。
            ("C:/-a.step", 2),
            ("C:-a.step", 2),
            ("http://h/-a.step", 2),
            ("http://-h/a.step", 2),
            ("../-a.step", 2),
            ("./-a.step", 1),
            ("//-server/share/a.step", 3),
            ("//./-a.step", 3),
            ("dir/-CON/a.step", 1),
            ("dir/-MODEL~1.step", 2),
            # dir/-a.step. 三账分解（YF，
            # YE 交叉残留）：段首连字符
            # 一 + 段尾随点一 + 尾点后空
            # 扩展名一（扩展名白名单账），
            # 共三；对照 dir/a.step. 尾随
            # 点与空扩展名共二。
            ("dir/-a.step.", 3),
            ("dir/-a /b.step", 2),
            ("dir/ -a.step", 1),
            ("-${FOO}/a.step", 2),
            ("%FOO%/-a.step", 2),
            ("-%FOO%/a.step", 3),
            (f"dir/-sub{_bs}a.step", 2),
            # YD 残留：段首空格只认
            # U+0020（段首制表/NBSP 只入
            # XM 空白账一）；dir/ ./a.step
            # 段首空格一与段尾随点一叠加
            # 共二，dir/./ a.step 内部点
            # 段一与段首空格一共二；纯空
            # 格段只入 XT 尾随账一。
            ("dir/\ta.step", 1),
            ("dir/\u00a0a.step", 1),
            ("dir/ ./a.step", 2),
            ("dir/./ a.step", 2),
            ("dir/  /a.step", 1)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首连字符各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "-a.step" {full}) '
        f'(model "dir/-b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_ye_board_edge_graphic_stroke_color_integer_domain():
    # Round YE：板框图形 stroke color 通
    # 道整数值域完整性披露。合成证明改
    # 前真洞：stroke 内 color 只核重复，
    # (color 1.5 0 0 255) 非整数通道/
    # alpha 254.5/超界/畸形/缺槽/多余
    # 与整数形态同零计数静默（YD 只扩
    # effects font color）。现同 YD 口径
    # 只认规范整数形态 0..255 逐槽计一
    # （共用 _edge_color_unknown，原始
    # token 契约见该函数注释）；color
    # 缺失合法缺省，非 Edge.Cuts 不计。
    def gr(color=None, layer="Edge.Cuts",
           extra_color="", extra_stroke=""):
        color_node = "" if color is None \
            else f" (color {color})"
        return _VW_HEAD + (
            '(gr_line (start 0 0) (end 10 0) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            '(stroke (width 0) (type solid)'
            f'{color_node}{extra_color})'
            f'{extra_stroke}))')

    for color, want in (
            # color 缺失合法缺省、规范整
            # 数形态合法零计不虚构键。
            (None, 0),
            ("0 0 0 255", 0),
            ("255 255 255 255", 0),
            ("10 20 30 40", 0),
            # 非整数通道逐槽计，alpha 同
            # 口径；双分数通道共二。
            ("1.5 0 0 255", 1),
            ("0 2.5 0 255", 1),
            ("0 0 0 254.5", 1),
            ("1.5 2.5 0 255", 2),
            # 整数值非规范形态同计一。
            ("1.0 0 0 255", 1),
            ("1e2 0 0 255", 1),
            ("+1 0 0 255", 1),
            ("01 0 0 255", 1),
            ("1_0 0 0 255", 1),
            ("-0 0 0 255", 1),
            # 畸形/缺槽/超界单槽只计一不
            # 双计（256.5 只一，空 color
            # 四槽全缺共四）；多余 token
            # 逐个计叠加。
            ("256 0 0 255", 1),
            ("256.5 0 0 255", 1),
            ("-1 0 0 255", 1),
            ("bogus 0 0 255", 1),
            ("0 0 0", 1),
            ("", 4),
            ("0 0 0 255 9", 1),
            ("0 0 0 255 9 8", 2)):
        board, scan = _vw_parse(gr(color))
        assert board.board_edge_unknown_count \
            == want, color
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, color
    # 重复 color 重复一与非整数一叠加
    # 共二，内部照核；重复 stroke 逐个
    # 照核（YI 更新：stroke 本体重复一
    # 与 width 重复一、color 非整数一
    # 共三，期望 2→3）；非 Edge.Cuts
    # 非整数通道不计数。
    board, _scan = _vw_parse(gr(
        "0 0 0 255",
        extra_color=" (color 1.5 0 0 255)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(gr(
        "0 0 0 255",
        extra_stroke=(
            " (stroke (width 0) "
            "(color 1.5 0 0 255))")))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(gr(
        "1.5 0 0 255", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    # fp_line 同口径（footprint 内板框
    # 图形共享 _edge_unknown_subnodes）。
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_line (start 0 0) (end 10 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(stroke (width 0) (type solid) '
        '(color 1.5 0 0 255))) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 1


def test_yf_footprint_model_path_segment_leading_bang():
    # Round YF：footprint model 路径段首
    # 感叹号（shell 历史展开式段）形态
    # 完整性披露。合成证明改前真洞：
    # !model.step、dir/!model.step、
    # dir/!!models/a.step 与合法段内感叹
    # 号同零计数静默。现剥离 scheme/盘
    # 符后逐段计一；段内感叹号/全角感
    # 叹号合法，裸 !/!! 段照计。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内感叹号/全角感叹号（非
            # ASCII）合法零计，合法零计
            # 不虚构键。
            ("a.step", 0),
            ("my!model.step", 0),
            ("dir-name/a.step", 0),
            ("dir/my!model.step", 0),
            ("！model.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首感叹号逐段计（多感叹号
            # 仍一，裸 !/!! 段照计），反
            # 斜杠分隔同口径。
            ("!model.step", 1),
            ("dir/!model.step", 1),
            ("dir/!!models/a.step", 1),
            ("!dir/!model.step", 2),
            ("dir/!/a.step", 1),
            ("dir/!!/a.step", 1),
            ("!1.step", 1),
            ("!.hidden/a.step", 1),
            ("${FOO}/!a.step", 1),
            (f"dir{_bs}!a.step", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/设备/8.3 别
            # 名/尾随点/尾随空格/变量邻
            # 接/混合分隔；保留名段首感
            # 叹号只计段首一（主干带感叹
            # 号非保留名），段首空格/连字
            # 符后感叹号只入 YD/YE 账一，
            # 段首感叹号后连字符只计段首
            # 感叹号一。
            ("C:/!a.step", 2),
            ("C:!a.step", 2),
            ("http://h/!a.step", 2),
            ("http://!h/a.step", 2),
            ("../!a.step", 2),
            ("./!a.step", 1),
            ("//!server/share/a.step", 3),
            ("//./!a.step", 3),
            ("dir/!CON/a.step", 1),
            ("dir/!MODEL~1.step", 2),
            # dir/!a.step. 三账分解同 YE
            # 案：段首感叹号一 + 段尾随
            # 点一 + 空扩展名一，共三。
            ("dir/!a.step.", 3),
            ("dir/!a /b.step", 2),
            ("dir/ !a.step", 1),
            ("dir/-!a.step", 1),
            ("dir/!-a.step", 1),
            ("!${FOO}/a.step", 2),
            ("%FOO%/!a.step", 2),
            ("!%FOO%/a.step", 3),
            (f"dir/!sub{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首感叹号各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "!a.step" {full}) '
        f'(model "dir/!b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yf_board_edge_graphic_stroke_type_enum_domain():
    # Round YF：板框图形 stroke type 枚
    # 举值域完整性披露。合成证明改前真
    # 洞：stroke 内 type 只核重复，
    # (type dashed) 枚举外值/大小写变
    # 体/缺槽/多余 token 与合法枚举同
    # 零计数静默（pad 自定义图元自 VM
    # 起已核同一枚举）。现同 VM 口径每
    # type 节点计一；type 缺失合法缺
    # 省，非 Edge.Cuts 不计。
    def gr(type_node=None, layer="Edge.Cuts",
           extra_type="", extra_stroke=""):
        node = "" if type_node is None \
            else f" (type {type_node})"
        return _VW_HEAD + (
            '(gr_line (start 0 0) (end 10 0) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            f'(stroke (width 0){node}'
            f'{extra_type})'
            f'{extra_stroke}))')

    for type_node, want in (
            # type 缺失合法缺省、六枚举合
            # 法零计不虚构键。
            (None, 0),
            ("solid", 0),
            ("dash", 0),
            ("dot", 0),
            ("dash_dot", 0),
            ("dash_dot_dot", 0),
            ("default", 0),
            # 枚举外/大小写变体/数值 token
            # 每节点计一；缺槽/多余 token
            # 单节点只计一不双计。
            ("dashed", 1),
            ("SOLID", 1),
            ("Solid", 1),
            ("dash-dot", 1),
            ("42", 1),
            ("", 1),
            ("solid extra", 1),
            ("bogus extra more", 1),
            # 嵌套 token 显式 isinstance
            # 判定计一（YG，YF 交叉残
            # 留），嵌套合法名同计。
            ("(nested)", 1),
            ("(solid)", 1)):
        board, scan = _vw_parse(gr(type_node))
        assert board.board_edge_unknown_count \
            == want, type_node
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, type_node
    # 重复 type 重复一与枚举外一叠加
    # 共二（VZ 既有案 dashed 重复 type
    # 期望 8→9 同此口径），内部照核；
    # 重复 stroke 逐个照核（YI 更新：
    # stroke 本体重复一与 width 重复
    # 一、type 枚举外一共三，期望
    # 2→3）；非 Edge.Cuts 枚举外不
    # 计数。
    board, _scan = _vw_parse(gr(
        "solid", extra_type=" (type dashed)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(gr(
        "dashed", extra_type=" (type solid)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(gr(
        "solid",
        extra_stroke=(
            " (stroke (width 0) "
            "(type dashed))")))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(gr(
        "dashed", layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    # fp_line 同口径（footprint 内板框
    # 图形共享 _edge_unknown_subnodes）。
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_line (start 0 0) (end 10 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(stroke (width 0) (type dashed))) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 1


def test_yg_footprint_model_path_segment_leading_plus():
    # Round YG：footprint model 路径段首
    # 加号（URL 空格编码式段）形态完整
    # 性披露。合成证明改前真洞：
    # +model.step、dir/+model.step、
    # dir/++models/a.step 与合法段内加号
    # 同零计数静默。现剥离 scheme/盘符
    # 后逐段计一；段内加号/全角加号合
    # 法，裸 +/++ 段照计。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内加号/全角加号（非
            # ASCII）合法零计，合法零计
            # 不虚构键。
            ("a.step", 0),
            ("my+model.step", 0),
            ("dir-name/a.step", 0),
            ("dir/my+model.step", 0),
            ("＋model.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首加号逐段计（多加号仍
            # 一，裸 +/++ 段照计），反斜
            # 杠分隔同口径。
            ("+model.step", 1),
            ("dir/+model.step", 1),
            ("dir/++models/a.step", 1),
            ("+dir/+model.step", 2),
            ("dir/+/a.step", 1),
            ("dir/++/a.step", 1),
            ("+1.step", 1),
            ("+.hidden/a.step", 1),
            ("${FOO}/+a.step", 1),
            (f"dir{_bs}+a.step", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/设备/8.3 别
            # 名/尾随点/尾随空格/变量邻
            # 接/混合分隔；保留名段首加
            # 号只计段首一（主干带加号非
            # 保留名），段首空格/连字符/
            # 感叹号后加号只入 YD/YE/YF
            # 账一，段首加号后连字符只计
            # 段首加号一。
            ("C:/+a.step", 2),
            ("C:+a.step", 2),
            ("http://h/+a.step", 2),
            ("http://+h/a.step", 2),
            ("../+a.step", 2),
            ("./+a.step", 1),
            ("//+server/share/a.step", 3),
            ("//./+a.step", 3),
            ("dir/+CON/a.step", 1),
            ("dir/+MODEL~1.step", 2),
            # dir/+a.step. 三账分解同
            # YE/YF 案：段首加号一 + 段
            # 尾随点一 + 空扩展名一，
            # 共三。
            ("dir/+a.step.", 3),
            ("dir/+a /b.step", 2),
            ("dir/ +a.step", 1),
            ("dir/-+a.step", 1),
            ("dir/!+a.step", 1),
            ("dir/+-a.step", 1),
            ("+${FOO}/a.step", 2),
            ("%FOO%/+a.step", 2),
            ("+%FOO%/a.step", 3),
            (f"dir/+sub{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首加号各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "+a.step" {full}) '
        f'(model "dir/+b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yg_board_edge_graphic_fill_enum_domain():
    # Round YG：板框图形 fill 枚举值域
    # 完整性披露。合成证明改前真洞：首
    # 合法绑定后重复 fill 只计重复一，
    # (fill none) (fill bogus) 枚举外
    # 值、(fill none) (fill solid extra)
    # 多余 token 与重复合法值同计一静默
    # （首声明枚举自 VY 起已核、重复内
    # 部未扩，YF stroke type 重复
    # dashed 已叠加共二）。现重复一与内
    # 部畸形一逐项叠加；首畸形后续合法
    # 补位绑定不变，非 Edge.Cuts 不计。
    def gr(fill, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_rect (start 0 0) (end 10 10) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            f'(stroke (width 0)){fill}))')

    for fill, want, non_none in (
            # 五枚举合法零计，none 不入
            # non-none、余四入一；合法零
            # 计不虚构键。
            (" (fill none)", 0, 0),
            (" (fill solid)", 0, 1),
            (" (fill hatch)", 0, 1),
            (" (fill outline)", 0, 1),
            (" (fill background)", 0, 1),
            # 首声明枚举外/大小写变体/缺
            # 槽/多余 token/数值 token 每
            # 节点计一不绑定；fill 节点整
            # 体缺失必备性计一（WW）。
            (" (fill bogus)", 1, 0),
            (" (fill SOLID)", 1, 0),
            (" (fill)", 1, 0),
            (" (fill solid extra)", 1, 0),
            (" (fill 42)", 1, 0),
            ("", 1, 0),
            # 重复 fill：重复一与内部枚
            # 举外/多余一叠加共二，重复
            # 合法只计重复一、绑定首胜
            # 不变；首畸形后续合法补位
            # 绑定（畸形一、补位非重
            # 复），双畸形逐个计共二。
            (" (fill none) (fill bogus)", 2, 0),
            (" (fill none) (fill solid extra)",
             2, 0),
            (" (fill none) (fill)", 2, 0),
            (" (fill none) (fill none)", 1, 0),
            (" (fill none) (fill solid)", 1, 0),
            (" (fill solid) (fill bogus)", 2, 1),
            (" (fill bogus) (fill none)", 1, 0),
            (" (fill bogus) (fill solid)", 1, 1),
            (" (fill bogus) (fill bogus)", 2, 0),
            # 嵌套 token 显式 isinstance
            # 判定计一（YH，YG 交叉残
            # 留），首/重复嵌套合法名同
            # 计。
            (" (fill (solid))", 1, 0),
            (" (fill none) (fill (solid))",
             2, 0),
            # 重复数值 token 同 isinstance
            # 口径（YS，Discovery Qwen
            # YF-YG 批残留核）：重复分支
            # 已显式 isinstance 判定（YH
            # 落地）、不靠 str() 强转后偶
            # 然不匹配，数值重复照叠加
            # 共二 pin 锁定。
            (" (fill none) (fill 42)", 2, 0)):
        board, scan = _vw_parse(gr(fill))
        assert board.board_edge_unknown_count \
            == want, fill
        assert board.board_edge_non_none_fill_count \
            == non_none, fill
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, fill
    # 非 Edge.Cuts 重复枚举外不计数；
    # fp_rect 同口径（footprint 内板框
    # 图形共享 _edge_fill）。
    board, _scan = _vw_parse(gr(
        " (fill none) (fill bogus)",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_rect (start 0 0) (end 10 10) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(stroke (width 0)) '
        '(fill none) (fill bogus)) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 2


def test_yh_footprint_model_path_segment_leading_hash():
    # Round YH：footprint model 路径段首
    # 井号（URL fragment 式段）形态完整
    # 性披露。合成证明改前真洞：
    # #model.step、dir/#model.step、
    # dir/##models/a.step 与合法段内井号
    # 同零计数静默。现剥离 scheme/盘符
    # 后逐段计一；段内井号/全角井号合
    # 法，裸 #/## 段照计。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内井号/全角井号（非
            # ASCII）合法零计，合法零计
            # 不虚构键。
            ("a.step", 0),
            ("my#model.step", 0),
            ("dir-name/a.step", 0),
            ("dir/my#model.step", 0),
            ("＃model.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首井号逐段计（多井号仍
            # 一，裸 #/## 段照计），反斜
            # 杠分隔同口径；尾片段
            # a.step#frag 段非井号起、只
            # 计扩展名一（既有口径）。
            ("#model.step", 1),
            ("dir/#model.step", 1),
            ("dir/##models/a.step", 1),
            ("#dir/#model.step", 2),
            ("dir/#/a.step", 1),
            ("dir/##/a.step", 1),
            ("#1.step", 1),
            ("#.hidden/a.step", 1),
            ("${FOO}/#a.step", 1),
            (f"dir{_bs}#a.step", 1),
            ("a.step#frag", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/设备/8.3 别
            # 名/尾随点/尾随空格/变量邻
            # 接/混合分隔；保留名段首井
            # 号只计段首一（主干带井号非
            # 保留名），段首空格/连字符/
            # 感叹号/加号后井号只入
            # YD/YE/YF/YG 账一，段首井号
            # 后连字符只计段首井号一。
            ("C:/#a.step", 2),
            ("C:#a.step", 2),
            ("http://h/#a.step", 2),
            ("http://#h/a.step", 2),
            ("../#a.step", 2),
            ("./#a.step", 1),
            ("//#server/share/a.step", 3),
            ("//./#a.step", 3),
            ("dir/#CON/a.step", 1),
            ("dir/#MODEL~1.step", 2),
            # dir/#a.step. 三账分解同
            # YE/YF/YG 案：段首井号一 +
            # 段尾随点一 + 空扩展名一，
            # 共三。
            ("dir/#a.step.", 3),
            ("dir/#a /b.step", 2),
            ("dir/ #a.step", 1),
            ("dir/-#a.step", 1),
            ("dir/!#a.step", 1),
            ("dir/+#a.step", 1),
            ("dir/#-a.step", 1),
            ("#${FOO}/a.step", 2),
            ("%FOO%/#a.step", 2),
            ("#%FOO%/a.step", 3),
            (f"dir/#sub{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首井号各一共二）。
    board, scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 1
    assert scan["footprint_unknown_count"] == 1
    board, scan = _vw_parse(fp(
        f'(model "#a.step" {full}) '
        f'(model "dir/#b.step" {full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yh_board_edge_graphic_width_repeat_domain():
    # Round YH：板框图形直挂 width 节点
    # 值域完整性披露。合成证明改前真
    # 洞：首合法绑定后重复 width（含旧
    # 式直挂）只计重复一，
    # (stroke (width 0)) (width abc) 非
    # 数、(width -1) 负值、(width) 缺
    # 槽、(width 0 extra) 多余 token 与
    # 重复合法值同计一静默（首声明值域
    # 自 VX 起已核、重复内部未扩，YG
    # fill 重复内部已叠加共二）。现重复
    # 一与内部畸形一逐项叠加；首畸形后
    # 续合法补位绑定不变，非 Edge.Cuts
    # 不计。
    def gr(extra, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_rect (start 0 0) (end 10 10) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            f'{extra} (fill none)))')

    for extra, want, nonzero in (
            # stroke 内/直挂合法零计，非
            # 零首合法入非零账；合法零计
            # 不虚构键。
            ("(stroke (width 0))", 0, 0),
            ("(width 0)", 0, 0),
            ("(width 0.1)", 0, 1),
            ("(stroke (width 0.1))", 0, 1),
            # 首声明非数/负值/缺槽/多余
            # token 每节点计一不绑定；
            # width 节点整体缺失/空
            # stroke 必备性计一（WW）。
            ("(width abc)", 1, 0),
            ("(width -1)", 1, 0),
            ("(width)", 1, 0),
            ("(width 0 extra)", 1, 0),
            ("", 1, 0),
            ("(stroke)", 1, 0),
            # 重复 width：重复一与内部非
            # 数/负值/缺槽/多余一叠加共
            # 二，重复合法只计重复一、绑
            # 定首胜不变；首畸形后续合法
            # 补位绑定（畸形一、补位非重
            # 复），双畸形逐个计共二。
            ("(stroke (width 0)) (width abc)",
             2, 0),
            ("(stroke (width 0)) (width -1)",
             2, 0),
            ("(stroke (width 0)) (width)",
             2, 0),
            ("(stroke (width 0)) "
             "(width 0 extra)", 2, 0),
            ("(stroke (width 0)) (width 0)",
             1, 0),
            ("(stroke (width 0)) (width 0.1)",
             1, 0),
            ("(stroke (width 0.1)) (width abc)",
             2, 1),
            ("(width 0) (width abc)", 2, 0),
            ("(stroke (width 0) (width abc))",
             2, 0),
            ("(width abc) (width 0)", 1, 0),
            ("(width abc) (width 0.1)", 1, 1),
            ("(width abc) (width bogus)",
             2, 0)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        assert board.board_edge_nonzero_stroke_count \
            == nonzero, extra
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # 非 Edge.Cuts 重复畸形不计数；
    # fp_rect 同口径（footprint 内板框
    # 图形共享 _edge_stroke_width）。
    board, _scan = _vw_parse(gr(
        "(stroke (width 0)) (width abc)",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_rect (start 0 0) (end 10 10) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(stroke (width 0)) (width abc) '
        '(fill none)) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 2




def test_yi_footprint_model_path_segment_leading_at():
    # Round YI：footprint model 路径段首
    # at 符号（提及式段）形态完整性披
    # 露。合成证明改前真洞：@model.step、
    # dir/@model.step、dir/@@models/a.step
    # 与合法段内 at 符号同零计数静默。
    # 现剥离 scheme/盘符后逐段计一；段
    # 内 at 符号/全角 at 符号合法，裸
    # @/@@ 段照计。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 段内 at 符号/全角 at 符号
            # （非 ASCII）合法零计，合法
            # 零计不虚构键。
            ("a.step", 0),
            ("my@model.step", 0),
            ("dir-name/a.step", 0),
            ("dir/my@model.step", 0),
            ("＠model.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首 at 符号逐段计（多 at
            # 符号仍一，裸 @/@@ 段照
            # 计），反斜杠分隔同口径。
            ("@model.step", 1),
            ("dir/@model.step", 1),
            ("dir/@@models/a.step", 1),
            ("@dir/@model.step", 2),
            ("dir/@/a.step", 1),
            ("dir/@@/a.step", 1),
            ("@1.step", 1),
            ("@.hidden/a.step", 1),
            ("${FOO}/@a.step", 1),
            (f"dir{_bs}@a.step", 1),
            # 尾片段 a.step@frag 段非 at
            # 符号起、只计扩展名一（同
            # YH a.step#frag 口径，YP 补
            # pin，Qwen YH-YI 批残留）。
            ("a.step@frag", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/设备/8.3 别
            # 名/尾随点/尾随空格/变量邻
            # 接/混合分隔；保留名段首 at
            # 符号只计段首一（主干带 at
            # 符号非保留名），段首空格/连
            # 字符/感叹号/加号/井号后 at
            # 符号只入 YD/YE/YF/YG/YH 账
            # 一，段首 at 符号后连字符只
            # 计段首 at 符号一。
            ("C:/@a.step", 2),
            ("C:@a.step", 2),
            ("http://h/@a.step", 2),
            ("http://@h/a.step", 2),
            ("../@a.step", 2),
            ("./@a.step", 1),
            ("//@server/share/a.step", 3),
            ("//./@a.step", 3),
            ("dir/@CON/a.step", 1),
            ("dir/@MODEL~1.step", 2),
            # dir/@a.step. 三账分解同
            # YE/YF/YG/YH 案：段首 at 符
            # 号一 + 段尾随点一 + 空扩展
            # 名一，共三。
            ("dir/@a.step.", 3),
            ("dir/@a /b.step", 2),
            ("dir/ @a.step", 1),
            ("dir/-@a.step", 1),
            ("dir/!@a.step", 1),
            ("dir/+@a.step", 1),
            ("dir/#@a.step", 1),
            ("dir/@-a.step", 1),
            ("@${FOO}/a.step", 2),
            ("%FOO%/@a.step", 2),
            ("@%FOO%/a.step", 3),
            (f"dir/@sub{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两段首 at 符号各一共二）。
    board, scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 1
    assert scan["footprint_unknown_count"] == 1
    board, scan = _vw_parse(fp(
        f'(model "@a.step" {full}) '
        f'(model "dir/@b.step" {full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yi_board_edge_graphic_repeat_stroke():
    # Round YI：板框图形重复 stroke 节
    # 点内部完整性披露。合成证明改前真
    # 洞：首 stroke 合法绑定后第二
    # stroke 只挂合法 type/color、空
    # stroke 均零计数静默（width 重复
    # 自 VX/YH、type/color 内部自
    # YF/YE 已核，stroke 本体重复未
    # 计）。现第二起 stroke 逐个计一，
    # 内部逐项照核叠加；首空 stroke 后
    # 合法 stroke 计重复一、绑定照常，
    # 非 Edge.Cuts 不计。YE/YF 既有重
    # 复 stroke 期望 2→3 同此口径。
    def gr(extra, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_rect (start 0 0) (end 10 10) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            f'{extra} (fill none)))')

    for extra, want, nonzero in (
            # 单 stroke/直挂 width 合法零
            # 计，非零首合法入非零账；合
            # 法零计不虚构键。直挂 width
            # 与单 type-only stroke 并存非
            # 重复 stroke（YJ 起并存计一，
            # 期望 0→1）。
            ("(stroke (width 0))", 0, 0),
            ("(width 0)", 0, 0),
            ("(stroke (width 0.1))", 0, 1),
            ("(width 0) (stroke (type dash))",
             1, 0),
            # stroke 整体缺失必备性计一
            # （WW），空单 stroke 同。嵌套
            # token (width (0)) 显式
            # isinstance 判定计一（YH 交
            # 叉残留，首/重复同口径）。
            ("", 1, 0),
            ("(stroke)", 1, 0),
            ("(width (0))", 1, 0),
            ("(stroke (width (0)))", 1, 0),
            # 重复 stroke 本体逐个计一：
            # 空/合法 type/合法 type+color
            # 第二 stroke 各计一，绑定首
            # 胜与非零判定不变；三 stroke
            # 重复二。
            ("(stroke (width 0)) (stroke)",
             1, 0),
            ("(stroke (width 0)) "
             "(stroke (type dash))", 1, 0),
            ("(stroke (width 0) (type solid) "
             "(color 0 0 0 255)) "
             "(stroke (type dash) "
             "(color 1 2 3 4))", 1, 0),
            ("(stroke (width 0.1)) "
             "(stroke (type dash))", 1, 1),
            ("(stroke (width 0)) "
             "(stroke (type dash)) "
             "(stroke (type dot))", 2, 0),
            # 重复 stroke 内部照核叠加：
            # width 重复/畸形、未知子节
            # 点、裸 token、type 枚举外、
            # color 非整数逐项另计不合
            # 并；全畸形第二 stroke 本体
            # 一 + width 重复一 + type 一
            # + color 一 + 未知一 + 裸一
            # 共六。
            ("(stroke (width 0)) "
             "(stroke (width 0))", 2, 0),
            ("(stroke (width 0)) "
             "(stroke (width abc))", 3, 0),
            ("(stroke (width 0)) "
             "(stroke (width (0)))", 3, 0),
            ("(stroke (width 0)) "
             "(stroke (bogus 1))", 2, 0),
            ("(stroke (width 0)) "
             "(stroke bare)", 2, 0),
            ("(stroke (width 0)) "
             "(stroke (type dashed))", 2, 0),
            ("(stroke (width 0)) "
             "(stroke (color 1.5 0 0 255))",
             2, 0),
            ("(stroke (width 0)) "
             "(stroke (width 0) (type dashed) "
             "(color 1.5 0 0 255) (bogus 1) "
             "bare)", 6, 0),
            # 首空 stroke 后合法 stroke 计
            # 重复一、width 绑定照常；首
            # width 畸形一 + 重复 stroke 一
            # 共二、补位绑定不变。
            ("(stroke) (stroke (width 0))",
             1, 0),
            ("(stroke (width abc)) "
             "(stroke (width 0))", 2, 0)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        assert board.board_edge_nonzero_stroke_count \
            == nonzero, extra
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # 非 Edge.Cuts 重复 stroke 不计
    # 数；fp_rect 同口径（footprint 内
    # 板框图形共享 _edge_unknown_subnodes）。
    board, _scan = _vw_parse(gr(
        "(stroke (width 0)) (stroke (type dash))",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_rect (start 0 0) (end 10 10) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(stroke (width 0)) '
        '(stroke (type dash)) '
        '(fill none)) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 1

def test_yj_footprint_model_path_glob_bracket_segment():
    # Round YJ：footprint model 路径 glob
    # 括号段（字符类式段）形态完整性披
    # 露。合成证明改前真洞：
    # model[12].step、dir/[abc]/a.step、
    # [a-z]model.step 与合法字面段同零计
    # 数静默（* ? 已由 XS 非法字符账计，
    # 括号字符类未扩）。现逐个字符类计
    # 一；未闭合/空/孤括号字面合法。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 未闭合/空/孤括号与全角括号
            # （非 ASCII）字面合法零计，合
            # 法零计不虚构键。
            ("a.step", 0),
            ("model[].step", 0),
            ("model[12.step", 0),
            ("model12].step", 0),
            ("［abc］.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 字符类逐个计（否定 !/^、紧
            # 跟 ] 字面成员、类内 [ 均成
            # 类），多类/多段逐项叠加，反
            # 斜杠分隔同口径。
            ("model[12].step", 1),
            ("dir/[abc]/a.step", 1),
            ("[a-z]model.step", 1),
            ("model[!0-9].step", 1),
            ("model[^0-9].step", 1),
            ("[a-z][0-9].step", 2),
            ("dir/[abc]/[de]/a.step", 2),
            ("[]].step", 1),
            ("[!]].step", 1),
            ("[[].step", 1),
            ("dir/[a b].step", 1),
            (f"dir{_bs}[abc]{_bs}a.step", 1),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/扩展名/段首/
            # 变量邻接/混合分隔；保留名带
            # 字符类主干非保留名只计类一。
            ("C:/[abc].step", 2),
            ("http://h/[abc].step", 2),
            ("../[abc].step", 2),
            ("./[abc].step", 1),
            ("//server/[abc].step", 3),
            ("dir/CON[1]/a.step", 1),
            ("model[12].xyz", 2),
            ("-[abc].step", 2),
            ("@[abc].step", 2),
            ("${FOO}[abc].step", 2),
            ("[abc]${FOO}/a.step", 2),
            ("%FOO%/[abc].step", 2),
            ("[abc]%FOO%/a.step", 3),
            (f"dir/[abc]{_bs}a.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        # 非零循环补 pads 精确断言（YL，
        # Discovery DeepSeek 席 minor）。
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两字符类各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "model[12].step" {full}) '
        f'(model "dir/[ab]/b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yj_board_edge_graphic_direct_width_stroke_coexist():
    # Round YJ：板框图形直挂 width 与
    # stroke 并存形态完整性披露。合成证
    # 明改前真洞：直挂 (width 0) 与无
    # width 的 stroke（type-only/空）并
    # 存零计数静默。现并存计一；stroke
    # 内已有 width 时直挂已计重复不另计
    # 并存，绑定/非零判定不变，非
    # Edge.Cuts 不计。YI 直挂+type-only
    # 期望 0→1 同此口径。
    def gr(extra, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_rect (start 0 0) (end 10 10) '
            '(uuid "g1") '
            f'(layer "{layer}") '
            f'{extra} (fill none)))')

    for extra, want, nonzero in (
            # 单形态合法零计；stroke 内
            # width+type 合法零计；合法零
            # 计不虚构键。
            ("(stroke (width 0))", 0, 0),
            ("(width 0)", 0, 0),
            ("(stroke (type dash) (width 0))",
             0, 0),
            ("(width 0.1)", 0, 1),
            # 并存计一（书写序无关，空
            # stroke/color-only 同），直挂
            # 首合法绑定与非零判定不变；内
            # 部畸形/重复逐项叠加不合并。
            ("(width 0) (stroke (type dash))",
             1, 0),
            ("(stroke (type dash)) (width 0)",
             1, 0),
            ("(width 0) (stroke)", 1, 0),
            ("(width 0.1) "
             "(stroke (color 0 0 0 255))", 1, 1),
            ("(width 0) (stroke (type dashed))",
             2, 0),
            ("(width abc) (stroke (type dash))",
             2, 0),
            ("(width 0) (width 0) "
             "(stroke (type dash))", 2, 0),
            ("(width 0) (stroke (type dash)) "
             "(stroke (type dot))", 2, 0),
            # stroke 内已有 width：直挂计
            # 重复一不另计并存；stroke 内
            # width 畸形一、直挂补位绑定不
            # 变（收集序 stroke 在前）。
            ("(stroke (width 0)) (width 0)",
             1, 0),
            ("(width 0) (stroke (width 0))",
             1, 0),
            ("(stroke (width abc)) (width 0)",
             1, 0),
            ("(width 0) (stroke (width abc))",
             1, 0)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        assert board.board_edge_nonzero_stroke_count \
            == nonzero, extra
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # 非 Edge.Cuts 并存不计数；fp_rect
    # 同口径（footprint 内板框图形共享
    # _edge_stroke_width）。
    board, _scan = _vw_parse(gr(
        "(width 0) (stroke (type dash))",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    board, scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_rect (start 0 0) (end 10 10) '
        '(uuid "f1") (layer "Edge.Cuts") '
        '(width 0) (stroke (type dash)) '
        '(fill none)) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    assert scan["board_edge_unknown_count"] == 1


def test_yk_footprint_model_path_brace_expansion_segment():
    # Round YK：footprint model 路径花括
    # 号展开段（{a,b} 式段）形态完整性
    # 披露。合成证明改前真洞：
    # {a,b}.step、model{a,b}.step、
    # dir/{a,b}/x.step、{a..z}.step 与
    # 合法字面段同零计数静默（YJ 只扩
    # glob 字符类）。现逐个展开组计一；
    # 无逗号无范围/未闭合/孤括号字面合
    # 法，${NAME} 变量豁免本账。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 无逗号无范围/未闭合/孤括号与
            # 全角花括号字面合法零计，变量
            # 形态豁免，合法零计不虚构键。
            ("a.step", 0),
            ("model{}.step", 0),
            ("model{a}.step", 0),
            ("model}.step", 0),
            ("model{.step", 0),
            ("{a..}.step", 0),
            ("{..z}.step", 0),
            ("{a...z}.step", 0),
            ("{aa..zz}.step", 0),
            # 字母端点 + 前缀 bash 不展开
            # （YL，YK 交叉残留）；混合端
            # 点收窄不计（YL，Discovery
            # DeepSeek 席 YJ–YK 批 minor）。
            # 字母范围带步长 YL 曾收窄不
            # 计、YM 纠正恢复计数（见下，
            # 期望 0→1，bash 实测展开）。
            ("{+a..z}.step", 0),
            ("{a..5}.step", 0),
            ("{5..a}.step", 0),
            ("｛a,b｝.step", 0),
            ("${FOO}/a.step", 0)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 展开组逐个计（逗号/范围/嵌
            # 套/组内分隔符），多组逐项叠
            # 加，反斜杠分隔同口径。
            ("{a,b}.step", 1),
            ("model{a,b}.step", 1),
            ("dir/{a,b}/x.step", 1),
            ("{a,b}{c,d}.step", 2),
            ("{a..z}.step", 1),
            ("{1..9}.step", 1),
            ("{1..9..2}.step", 1),
            # 字母范围可选带符号步长恢复
            # 计数（YM，YL 交叉残留）：
            # YL 收窄期望 0 纠正为 1，bash
            # 实测 {a..z..2}/{a..z..+2}/
            # {a..z..-2} 均展开。
            ("{a..z..2}.step", 1),
            ("{a..z..+2}.step", 1),
            ("{a..z..-2}.step", 1),
            # 零步长 bash 按 1 展开同计一
            # （YN pin，YM 交叉残留）。
            ("{a..z..0}.step", 1),
            ("{1..9..0}.step", 1),
            ("{a..z..+0}.step", 1),
            ("{a..z..-0}.step", 1),
            ("{-3..3}.step", 1),
            ("{a,{b,c}}.step", 2),
            ("{{a,b}}.step", 1),
            ("{a/b,c/d}.step", 1),
            (f"dir/{{a,b}}{_bs}a.step", 2),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/扩展名/段首/
            # 变量邻接；保留名带展开组主
            # 干非保留名只计展开一，畸形
            # 变量只计一不双计。
            ("C:/{a,b}.step", 2),
            ("http://h/{a,b}.step", 2),
            ("../{a,b}.step", 2),
            ("./{a,b}.step", 1),
            ("//server/{a,b}.step", 3),
            ("dir/CON{a,b}/a.step", 1),
            ("{a,b}.xyz", 2),
            ("-{a,b}.step", 2),
            ("@{a,b}.step", 2),
            ("${FOO}{a,b}.step", 2),
            ("{a,b}${FOO}/a.step", 2),
            ("%FOO%/{a,b}.step", 2),
            ("{a,b}%FOO%/a.step", 3),
            ("${FOO,bar}/a.step", 1),
            # YK 交叉残留（YL 落地）：未闭
            # 合外层逐字继续扫描、内层组
            # 照计一；整数端点/步长 + 前
            # 缀 bash 展开照计；变量体内
            # 展开组与畸形变量账叠加共
            # 二、无内组不双计。
            ("{a,b{c,d}.step", 1),
            ("{{a,b}.step", 1),
            ("{a,{b,c}.step", 1),
            ("{+1..9}.step", 1),
            ("{1..+9}.step", 1),
            ("{-3..+3}.step", 1),
            ("{1..9..+2}.step", 1),
            ("${{a,b}}.step", 2),
            ("${FOO{a,b}}.step", 2),
            ("${FOO{a..z}}.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        # 非零循环补 pads 精确断言（YL，
        # Discovery DeepSeek 席 minor）。
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两展开组各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "{{a,b}}.step" {full}) '
        f'(model "dir/{{c,d}}/b.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yk_board_edge_annotation_repeat_effects():
    # Round YK：板框标注重复 effects 节
    # 点内部完整性披露复核。合成探针证
    # 明现行口径无静默洞：重复 effects
    # 第二起逐个计一、内部畸形/必备性
    # 照核叠加（WI 重复内部照核、XM
    # 重复逐个判既有口径），跨
    # gr_text/fp_text/gr_text_box/
    # dimension 嵌套 gr_text 同账，
    # footprint property 入 footprint
    # 账，非 Edge.Cuts 不计数。本轮为
    # sound pin 锁定全口径，防重复判定
    # 漂移（同 YI stroke 重复面对照：
    # stroke 曾整段静默、effects 已计）。
    full = ('(effects (font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255)) '
            '(justify left) (hide no))')
    bad = full.replace("(size 1 1)",
                       "(size x y)")
    rc = ('(render_cache "T" 0 (polygon '
          '(pts (xy 0 0) (xy 1 0) '
          '(xy 1 1))))')

    def gr(extra, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {extra} {rc}))')

    for extra, want in (
            # 单全形态合法零计不虚构键；
            # 重复逐个计一，空/畸形/缺槽
            # 内部照核叠加不合并。
            (full, 0),
            (full + " " + full, 1),
            (full + " " + full + " " + full, 2),
            (full + " (effects)", 2),
            ("(effects) " + full, 2),
            (bad, 2),
            (full + " " + bad, 3),
            (full + " (effects (justify right))",
             3)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # 非 Edge.Cuts 重复不计数、不计条数。
    board, _scan = _vw_parse(gr(
        full + " " + full, layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box 同口径重复计一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(footprint "R" (layer "F.Cu") '
        '(at 0 0) '
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {full} {rc}) '
        '(pad "1" smd rect (at 0 0) '
        '(size 1 1) (layers "F.Cu") '
        '(net 1 "GND"))))'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {full} {full} '
        f'{rc}))'))
    assert board.board_edge_unknown_count == 1
    # dimension 嵌套 gr_text 同口径。
    def dim(eff):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{eff} (render_cache "T" 0))))')

    for eff, want in ((full, 0),
                      (full + " " + full, 1),
                      (full + " (effects)", 2)):
        board, _scan = _vw_parse(dim(eff))
        assert board.board_edge_unknown_count \
            == want, eff
    # footprint property 重复入
    # footprint 账、内部照核叠加，板框
    # 账不计。
    def prop(extra):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            '(at 0 0) '
            '(property "Reference" "R1" '
            '(at 0 0) (uuid "p1") '
            f'(layer "F.SilkS") {extra}) '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    for extra, want in ((full, 0),
                        (full + " " + full, 1),
                        (full + " " + bad, 3)):
        board, _scan = _vw_parse(prop(extra))
        assert board.footprint_unknown_count \
            == want, extra
        assert board.board_edge_unknown_count == 0


def test_yl_footprint_model_path_command_substitution_segment():
    # Round YL：footprint model 路径命令
    # 替换段（$(...) 式段）形态完整性披
    # 露。合成证明改前真洞：`pwd`/a.step、
    # model`x`.step、dir/`cmd`/a.step 反
    # 引号形态与合法字面段同零计数静默；
    # $(...) 形态改前已由变量扫描裸 $ 账
    # 逐个计一（算术 $((...))/空 $() 同
    # 计），本轮 pin 不双计。现反引号逐
    # 对计一；未闭合/转义/全角字面合法。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            # 未闭合单反引号/全角反引号字
            # 面合法零计，合法零计不虚构
            # 键；转义反引号不成替换界
            # （既有绝对/混合空段账照计，
            # 反引号账不叠加）。
            ("a.step", 0),
            ("`unclosed/a.step", 0),
            ("`x.step", 0),
            ("x`.step", 0),
            ("｀x｀.step", 0),
            ("${FOO}/a.step", 0),
            (f"{_bs}`x{_bs}`.step", 1),
            (f"dir/{_bs}`x{_bs}`.step", 2)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        if want:
            assert scan[
                "footprint_unknown_count"] == want
        else:
            assert "footprint_unknown_count" \
                not in scan, raw
    for raw, want in (
            # $(...) 既有裸 $ 账逐个计一
            # pin（算术/空/未闭合/嵌套逐
            # 个 $ 计），不双计。
            ("$(pwd)/a.step", 1),
            ("model$(x).step", 1),
            ("dir/$(cmd)/a.step", 1),
            ("$(a)$(b).step", 2),
            ("$((1+2)).step", 1),
            ("$().step", 1),
            ("$(unclosed/a.step", 1),
            ("$($(x)).step", 2),
            ("$(a b).step", 1),
            # 反引号逐对计（空对/多对/对
            # 内分隔符照计），顺序配对。
            ("`pwd`/a.step", 1),
            ("model`x`.step", 1),
            ("dir/`cmd`/a.step", 1),
            ("``.step", 1),
            ("`a``b`.step", 2),
            ("`a`b`c`.step", 2),
            ("`x``y``z`.step", 3),
            ("dir/`a/b`.step", 1),
            ("`a b`.step", 1),
            # 两形态嵌套/并列逐项叠加。
            ("$(echo `x`).step", 2),
            ("`echo $(x)`.step", 2),
            ("`a`$(b).step", 2),
            ("$(a)`b`.step", 2),
            # 与既有各账逐项叠加：盘符/
            # 协议/上跳/UNC/扩展名/段首/
            # 变量邻接；保留名带命令替换
            # 主干非保留名只计替换一。
            ("C:/`x`/a.step", 2),
            ("http://h/`x`.step", 2),
            ("../`x`.step", 2),
            ("./`x`.step", 1),
            ("//server/`x`.step", 3),
            ("dir/CON`x`/a.step", 1),
            ("`x`.xyz", 2),
            ("-`x`.step", 2),
            ("@`x`.step", 2),
            ("${FOO}`x`.step", 2),
            ("`x`${FOO}/a.step", 2),
            ("%FOO%`x`.step", 3),
            ("`x`%FOO%/a.step", 3)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 路径畸形只计路径一；重复 model
    # 逐个判（两反引号对各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model 42 {full})'))
    assert board.footprint_unknown_count == 1
    board, _scan = _vw_parse(fp(
        f'(model "`a`.step" {full}) '
        f'(model "dir/`b`/c.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yl_board_edge_annotation_repeat_render_cache():
    # Round YL：板框标注重复 render_cache
    # 节点内部完整性披露复核。合成探针
    # 证明现行口径无静默洞：重复
    # render_cache 第二起逐个计一、内部
    # 畸形/必备性照核叠加（WI 重复内部
    # 照核、XM 重复逐个判、XQ 必备性既
    # 有口径），跨 gr_text/fp_text/
    # gr_text_box/fp_text_box/dimension
    # 嵌套 gr_text 同账，非 Edge.Cuts 不
    # 计数。本轮为 sound pin 锁定全口
    # 径，防重复判定漂移（同 YK effects
    # 重复面对照：effects/render_cache
    # 均已计，YI stroke 曾整段静默）。
    # footprint property 的 render_cache
    # 非合法子节点：单挂计 footprint 账
    # 一、重复共二、内部不深核（坏内部
    # 同计一，口径明示）。
    full = ('(effects (font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255)) '
            '(justify left) (hide no))')
    rc = ('(render_cache "T" 0 (polygon '
          '(pts (xy 0 0) (xy 1 0) '
          '(xy 1 1))))')
    rc_bad = ('(render_cache "T" x (polygon '
              '(pts (xy 0 0) (xy 1 0) '
              '(xy 1 1))))')
    rc_zero = '(render_cache "\u200b" 0)'

    def gr(extra, layer="Edge.Cuts"):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {full} {extra}))')

    for extra, want in (
            # 单全形态合法零计不虚构键；
            # 重复逐个计一，空/畸形/缺槽
            # 内部照核叠加不合并；缺
            # render_cache 必备性计一。
            (rc, 0),
            (rc + " " + rc, 1),
            (rc + " " + rc + " " + rc, 2),
            (rc + " (render_cache)", 3),
            ("(render_cache) " + rc, 3),
            (rc_bad, 1),
            (rc + " " + rc_bad, 2),
            (rc + ' (render_cache "T")', 2),
            (rc_zero, 1),
            (rc + " " + rc_zero, 2),
            ("", 1)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # 非 Edge.Cuts 重复不计数、不计条数。
    board, _scan = _vw_parse(gr(
        rc + " " + rc, layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {rc} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {rc} {rc_bad})'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {full} {rc} '
        f'{rc}))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {full} {rc} '
        f'{rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(extra):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{full} {extra})))')

    for extra, want in (
            ('(render_cache "T" 0)', 0),
            ('(render_cache "T" 0) '
             '(render_cache "T" 0)', 1),
            ('(render_cache "T" 0) '
             '(render_cache)', 3),
            ('(render_cache "T" x)', 1)):
        board, _scan = _vw_parse(dim(extra))
        assert board.board_edge_unknown_count \
            == want, extra
    # footprint property 的 render_cache
    # 入 footprint 账：单挂一、重复二、
    # 坏内部同计一（非合法子节点、内部
    # 不深核），板框账不计。
    def prop(extra):
        return wrap(
            '(property "Reference" "R1" '
            '(at 0 0) (uuid "p1") '
            f'(layer "F.SilkS") {full} {extra})')

    for extra, want in (("", 0),
                        (rc, 1),
                        (rc + " " + rc, 2),
                        (rc_bad, 1)):
        board, _scan = _vw_parse(prop(extra))
        assert board.footprint_unknown_count \
            == want, extra
        assert board.board_edge_unknown_count == 0



def test_ym_footprint_model_path_process_substitution_segment():
    # Round YM：footprint model 路径进程
    # 替换段（<(...) 式段）形态完整性披
    # 露复核。合成探针证明现行口径无静
    # 默洞：< 与 > 此前已由 XS Windows
    # 非法字符账逐字计一，进程替换形态
    # <(cmd)/a.step、>(cmd)/a.step、嵌
    # 套/并列逐个 < > 计，与 YL
    # $(...) 裸 $ 账同理不双计、不另设
    # 形态账（披露计数已覆盖，重复计会
    # 使同一形态双账）。本轮 sound pin
    # 锁定全口径，防非法字符账收窄时进
    # 程替换形态静默漏计。全角 ＜/＞、
    # 裸括号字面合法零计；未闭合 <( 与
    # 普通 < 同计一（非法字符账不认闭
    # 合）；与盘符/协议/段首/扩展名/变
    # 量账逐项叠加。只入披露账、非
    # finding。既有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            ("a.step", 0),
            ("a(b).step", 0),
            ("＜(cmd)/a.step", 0),
            ("＞(cmd)/a.step", 0),
            ("${FOO}/a.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 进程替换两形态逐个计一（空/
            # 未闭合/含空格/含分隔符同计，
            # 非法字符账不认闭合与内容）。
            ("<(cmd)/a.step", 1),
            (">(cmd)/a.step", 1),
            ("model<(x).step", 1),
            ("dir/<(cmd)/a.step", 1),
            ("dir/<(a/b).step", 1),
            ("<().step", 1),
            ("<(unclosed/a.step", 1),
            ("<(a b).step", 1),
            ("3<(cmd)/a.step", 1),
            ("<((cmd)).step", 1),
            # 普通 </> 与进程替换同账一，
            # < 后空格非进程替换照计一。
            ("a<b.step", 1),
            ("a>b.step", 1),
            ("< (cmd)/a.step", 1),
            # 并列/嵌套逐个 < > 计，不合
            # 并、不双计。
            ("<(a)<(b).step", 2),
            ("<(cmd)>(x).step", 2),
            ("<(<(x)).step", 2),
            ("<(a>(b)).step", 2),
            # 与既有各账逐项叠加：盘符/
            # 协议/段首/扩展名/裸 $/变量
            # 体内；转义形态既有空段/混合
            # 账照计、< 账叠加。
            ("C:/<(x)/a.step", 2),
            ("http://h/<(x)/a.step", 2),
            ("-<(x).step", 2),
            ("<(x).xyz", 2),
            ("$<(x).step", 2),
            ("<($(x)).step", 2),
            ("${FOO<(x)}/a.step", 2),
            (f"{_bs}<(cmd)/a.step", 3)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（两进程替换各
    # 一共二）。
    board, _scan = _vw_parse(fp(
        f'(model "<(a).step" {full}) '
        f'(model "dir/>(b)/c.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_ym_board_edge_annotation_repeat_hide():
    # Round YM：板框标注重复 hide 节点
    # 内部完整性披露复核。合成探针证明
    # 现行口径无静默洞：直挂 hide 与
    # effects 内 hide 重复第二起逐个计
    # 一、内部畸形照核叠加（WI/WJ 值槽
    # 共用校验、WB effects 重复内部照
    # 核既有口径），裸 (hide) 为合法裸
    # 声明只计重复一不叠加内部；跨
    # gr_text/fp_text/gr_text_box/
    # fp_text_box/dimension 嵌套 gr_text
    # 同账，property 入 footprint 账，
    # 非 Edge.Cuts 不计数。本轮 sound
    # pin 锁定全口径，防重复判定漂移
    # （同 YK effects/YL render_cache
    # 重复面对照）。既有期望无更新。
    full = ('(effects (font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255)) '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra, layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    for extra, want in (
            ("", 0),
            ("(hide yes)", 0),
            ("(hide)", 0),
            ("(hide yes) (hide no)", 1),
            ("(hide yes) (hide no) "
             "(hide yes)", 2),
            ("(hide bogus)", 1),
            ("(hide yes) (hide bogus)", 2),
            ("(hide yes) (hide)", 1),
            ("(hide yes) (hide yes extra)", 2),
            ("(hide yes) (hide (yes))", 2),
            ('(hide "yes") (hide "no")', 1),
            ("(hide YES)", 1),
            ("hide hide", 2)):
        board, scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, extra
    # effects 内 hide 重复同口径；缺
    # hide 必备性与直挂重复不合并。
    for effects, extra, want in (
            (full[:-1] + " (hide yes))", "", 1),
            (full[:-1] + " (hide bogus))", "", 2),
            (full[:-1] + " (hide))", "", 1),
            (full.replace(" (hide no)", ""), "", 1),
            (full.replace("(hide no)",
                          "(hide bogus)"), "", 1),
            (full.replace(" (hide no)", ""),
             "(hide yes) (hide no)", 2)):
        board, _scan = _vw_parse(
            gr(extra, effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # 非 Edge.Cuts 重复不计数、不计条数。
    board, _scan = _vw_parse(gr(
        "(hide yes) (hide no)",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {rc} (hide yes) '
        '(hide bogus))'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {full} {rc} '
        '(hide yes) (hide bogus)))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {full} {rc} '
        '(hide yes) (hide bogus))'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(extra):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{full} {rc} {extra})))')

    for extra, want in (
            ("", 0),
            ("(hide yes)", 0),
            ("(hide yes) (hide no)", 1),
            ("(hide yes) (hide bogus)", 2)):
        board, _scan = _vw_parse(dim(extra))
        assert board.board_edge_unknown_count \
            == want, extra
    # footprint property 的 hide 入
    # footprint 账：直挂/effects 内重复
    # 同口径，板框账不计。
    def prop(extra, effects=full):
        return wrap(
            '(property "Reference" "R1" '
            '(at 0 0) (uuid "p1") '
            f'(layer "F.SilkS") {effects} '
            f'{extra})')

    for extra, effects, want in (
            ("", full, 0),
            ("(hide yes)", full, 0),
            ("(hide yes) (hide bogus)",
             full, 2),
            ("", full[:-1] + " (hide bogus))",
             2)):
        board, _scan = _vw_parse(
            prop(extra, effects=effects))
        assert board.footprint_unknown_count \
            == want, extra
        assert board.board_edge_unknown_count == 0


def test_yn_footprint_model_path_ansi_c_quote_segment():
    # Round YN：footprint model 路径
    # ANSI-C 引号段（$'...' 式段）形态
    # 完整性披露复核。合成探针证明现行
    # 口径无静默洞：$'...' 的 $ 非
    # ${NAME} 形态、此前已由 XJ 裸 $
    # 账逐个计一，段内单引号本身为合法
    # 文件名字符不另设引号账（a'b.step
    # 字面合法零计；段首单引号 ZB 起入
    # 段首合并账）；闭合引号落在扩展名后
    # 时 step' 非白名单扩展名另计一
    # （$'a.step' 共二 = 裸 $ 一 + 扩展
    # 名一），引号在扩展名前只计裸 $ 一
    # （$'a'.step）。与 YL $(...)/
    # YM <(...) 同理不双计形态账。本轮
    # sound pin 锁定全口径，防裸 $ 账收
    # 窄时 ANSI-C 引号形态静默漏计。未
    # 闭合/空引号/转义序列字面同账，与
    # 盘符/段首/变量邻接/内部空白逐项
    # 叠加。只入披露账、非 finding。既
    # 有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    for raw, want in (
            ("a.step", 0),
            ("a'b.step", 0),
            # 段首单引号 'a.step/''a.step
            # 原零计、ZB 起入段首合并账
            # 计一（见 ZB 测试），此处移
            # 出合法表。
            ("${FOO}/a.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{raw}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # ANSI-C 引号形态逐个计：引号
            # 在扩展名前只计裸 $ 一，在扩
            # 展名后叠加扩展名账共二。
            ("$'a'.step", 1),
            ("$'dir'/a.step", 1),
            ("dir/$'sub'/a.step", 1),
            ("$''a.step", 1),
            ("$'a.step", 1),
            ("a$'b'.step", 1),
            ("$'a.step'", 2),
            ("dir/$'a.step'", 2),
            ("$'a b.step'", 2),
            ("$'a.xyz'", 2),
            ("$''", 2),
            ("$'", 2),
            # 转义序列字面形态：反斜杠为
            # 分隔符、段界与扩展名账照
            # 计，不认 ANSI-C 转义语义。
            (f"$'a{_bs}nb'.step", 1),
            (f"$'a{_bs}tb.step'", 2),
            (f"$'{_bs}x41.step'", 2),
            (f"$'{_bs}u0041.step'", 2),
            (f"{_bs}$'a.step'", 3),
            # 并列/嵌套逐个裸 $ 计，不合
            # 并、不双计。
            ("$'a'$'b'.step", 2),
            ("$'a.step'/$'b.step'", 3),
            ("$'$FOO'.step", 2),
            ("$'${FOO}'.step", 3),
            # 与既有各账逐项叠加：盘符/
            # 段首/变量邻接/内部非普通空
            # 白/首尾空白。
            ("C:/$'a.step'", 3),
            ("-$'a.step'", 3),
            ("$'a'${FOO}.step", 2),
            ("${FOO}$'a.step'", 3),
            ("$'a.step'${FOO}", 3),
            ("$'a\tb.step'", 3),
            ("$'a.step' ", 3),
            (" $'a.step'", 3)):
        esc = raw.replace(_bs, _bs * 2)
        board, scan = _vw_parse(
            fp(f'(model "{esc}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（两 ANSI-C 引
    # 号段各一共二）。
    board, _scan = _vw_parse(fp(
        f'(model "$\'a\'.step" {full}) '
        f'(model "dir/$\'b\'.step" {full})'))
    assert board.footprint_unknown_count == 2


def test_yn_board_edge_annotation_repeat_justify():
    # Round YN：板框标注重复 justify
    # 节点内部完整性披露复核。合成探针
    # 证明现行口径无静默洞：effects 内
    # justify 重复第二起逐个计一、内部
    # token 照核叠加（WB effects 重复
    # 内部照核既有口径），空 justify 重
    # 复叠加必备一、对向 token 跨节点
    # 只计重复一不另计对向（对向判定
    # 限单节点内、重复账已覆盖）；直挂
    # justify 非合法子节点逐个计一（与
    # 直挂 hide 合法声明不同口径）。跨
    # gr_text/fp_text/gr_text_box/
    # fp_text_box/dimension 嵌套 gr_text
    # 同账，property 入 footprint 账，
    # 非 Edge.Cuts 不计数。本轮 sound
    # pin 锁定全口径，防重复判定漂移
    # （同 YK effects/YL render_cache/
    # YM hide 重复面对照）。既有期望无
    # 更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*justify):
        return (f'(effects {font} '
                + " ".join(justify)
                + ' (hide no))')

    for effects, want in (
            (full, 0),
            (eff("(justify left top mirror)"),
             0),
            (eff("(justify left)",
                 "(justify left)"), 1),
            (eff("(justify left)",
                 "(justify right)"), 1),
            (eff("(justify left top)",
                 "(justify right bottom)"), 1),
            (eff("(justify left)",
                 "(justify top)",
                 "(justify bottom)"), 2),
            (eff("(justify)",
                 "(justify left)"), 2),
            (eff("(justify left)",
                 "(justify)"), 2),
            (eff("(justify bogus)",
                 "(justify left)"), 2),
            (eff("(justify left)",
                 "(justify bogus)"), 2),
            (eff("(justify mirror)",
                 "(justify mirror)"), 1),
            (eff("(justify left)",
                 "(justify (left))"), 2),
            # 单节点内重复/对向 token 既
            # 有口径对照（各计一）。
            (eff("(justify left left)"), 1),
            (eff("(justify left right)"), 1),
            (eff("(justify LEFT)"), 1),
            (eff('(justify "left")'), 0),
            # 缺 justify 必备性计一（XS
            # 既有口径对照）。
            (f'(effects {font} (hide no))', 1)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 justify 非合法子节点逐个计
    # 一、内部不深核（bogus 同计一）。
    for extra, want in (
            ("(justify right)", 1),
            ("(justify right) "
             "(justify top)", 2),
            ("(justify bogus)", 1)):
        board, _scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff("(justify left)",
                    "(justify right)"),
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff("(justify left)",
              "(justify bogus)")
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff("(justify left)",
                 "(justify right)"), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 justify 入
    # footprint 账：effects 内重复同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yo_footprint_model_path_localized_quote_segment():
    # Round YO：footprint model 路径本
    # 地化翻译引号段（$"..." 式段）形
    # 态完整性披露复核。合成探针证明现
    # 行口径无静默洞：$"..." 的 $ 非
    # ${NAME} 形态、由 XJ 裸 $ 账计
    # 一，双引号为 Windows 非法字符、由
    # XS 非法字符账逐字计（a"b.step
    # 计一），闭合引号落在扩展名后时
    # step" 非白名单扩展名另计一
    # （$"a.step" 共四 = 裸 $ 一 + 双
    # 引号二 + 扩展名一），引号在扩展
    # 名前共三。与 YL $(...)/YM
    # <(...)/YN $'...' 同理不双计形态
    # 账。本轮 sound pin 锁定全口径，
    # 防裸 $ 或非法字符账收窄时本地化
    # 引号形态静默漏计。未闭合/空引号/
    # 转义序列字面同账，与盘符/段首/
    # 变量邻接/内部空白逐项叠加。只入
    # 披露账、非 finding。既有期望无
    # 更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 双引号字面逐字计（XS 非法
            # 字符账）：单引号一、双引号
            # 二，与 $ 无关。
            ('a"b.step', 1),
            ('"a.step', 1),
            ('""a.step', 2),
            # 本地化引号形态逐个计：引号
            # 在扩展名前共三（裸 $ 一 +
            # 双引号二），在扩展名后叠加
            # 扩展名账共四。
            ('$"a".step', 3),
            ('$"dir"/a.step', 3),
            ('dir/$"sub"/a.step', 3),
            ('$""a.step', 3),
            ('$"a.step', 2),
            ('a$"b".step', 3),
            ('$"a.step"', 4),
            ('dir/$"a.step"', 4),
            ('$"a b.step"', 4),
            ('$"a.xyz"', 4),
            ('$""', 4),
            ('$"', 3),
            ('$"a".xyz', 4),
            ('$"a.step"extra', 4),
            # 转义序列字面形态：反斜杠为
            # 分隔符、段界与扩展名账照
            # 计，不认本地化引号转义语
            # 义；引号内单引号字面合法。
            (f'$"a{_bs}nb".step', 3),
            (f'$"a{_bs}tb.step"', 4),
            (f'$"{_bs}x41.step"', 4),
            (f'{_bs}$"a.step"', 5),
            ('$"a\'b.step"', 4),
            ('$\'a"b.step\'', 3),
            # 全角形态：全角 $ 字面合法、
            # 双引号照计；全角引号字面合
            # 法、只计裸 $ 与扩展名。
            ('＄"a.step"', 3),
            ('$＂a.step＂', 2),
            # 并列/嵌套逐个裸 $ 计，不合
            # 并、不双计。
            ('$"a"$"b".step', 6),
            ('$"a.step"/$"b.step"', 7),
            ('$"$FOO".step', 4),
            ('$"${FOO}".step', 5),
            # 与既有各账逐项叠加：盘符/
            # 段首/变量邻接/内部非普通空
            # 白/首尾空白。
            ('C:/$"a.step"', 5),
            ('-$"a.step"', 5),
            ('$"a"${FOO}.step', 4),
            ('${FOO}$"a.step"', 5),
            ('$"a.step"${FOO}', 5),
            ('$"a\tb.step"', 5),
            ('$"a.step" ', 5),
            (' $"a.step"', 5)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（两本地化引号
    # 段各三共六）。
    board, _scan = _vw_parse(fp(
        f'(model "{esc(chr(36)+_dq+"a"+_dq+".step")}" '
        f'{full}) '
        f'(model "{esc("dir/"+chr(36)+_dq+"b"+_dq+".step")}" '
        f'{full})'))
    assert board.footprint_unknown_count == 6


def test_yo_board_edge_annotation_repeat_font():
    # Round YO：板框标注重复 font 节
    # 点内部完整性披露复核。合成探针证
    # 明现行口径无静默洞：effects 内
    # font 重复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 必备槽/值域照核叠加（WB effects
    # 重复内部照核既有口径）：重复合法
    # 一、三重复二、重复畸形 face 共
    # 二、重复畸形 size 共三（两槽逐
    # 槽计）、空 font 重复叠加必备槽
    # 共二、重复嵌套 face 内部必备槽
    # 全缺共八；直挂 font 非合法子节点
    # 逐个计一、内部不深核；缺 font
    # 必备性计一对照。跨 gr_text/
    # fp_text/gr_text_box/fp_text_box/
    # dimension 嵌套 gr_text 同账，
    # footprint property 入 footprint
    # 账，非 Edge.Cuts 不计数不计条
    # 数。对照 YI 重复 stroke 曾整段静
    # 默真洞，font 面已计、无代码改
    # 动，pin 防重复判定漂移（同 YK
    # effects/YL render_cache/YM
    # hide/YN justify 重复面对照）。既
    # 有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    bad_face = font.replace(
        '"KiCad Font"', '""')
    bad_size = font.replace(
        '(size 1 1)', '(size 0 0)')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    for effects, want in (
            (full, 0),
            (eff(font, font), 1),
            (eff(font, font, font), 2),
            (eff(font, bad_face), 2),
            (eff(bad_face, font), 2),
            (eff(font, bad_size), 3),
            (eff(font, "(font)"), 2),
            (eff("(font)", font), 2),
            (eff(font, "(font (face))"), 8),
            # 缺 font 必备性计一（既有口
            # 径对照）。
            ('(effects (justify left) '
             '(hide no))', 1)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（畸形同计一）。
    for extra, want in (
            (font, 1),
            (font + " " + font, 2),
            (bad_face, 1)):
        board, _scan = _vw_parse(gr(extra))
        assert board.board_edge_unknown_count \
            == want, extra
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(font, font),
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(font, bad_face)
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(font, font), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：effects 内重复同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yp_footprint_model_path_arithmetic_expansion_segment():
    # Round YP：footprint model 路径算
    # 术展开段（$((...)) 式段）形态完
    # 整性披露复核。合成探针证明现行口
    # 径无静默洞：$((...)) 的 $ 非
    # ${NAME} 形态、由 XJ 裸 $ 账逐个
    # 计一，括号字面合法不另设形态账
    # （((1)).step 零计）；段在扩展名
    # 前/后同计一，扩展名非白名单另计
    # 一叠加。与 YL $(...)/YM
    # <(...)/YN $'...'/YO $"..." 同理
    # 不双计形态账。本轮 sound pin 锁
    # 定全口径，防裸 $ 账收窄时算术展
    # 开形态静默漏计。未闭合/空/嵌套/
    # 内含变量逐个裸 $ 计，与盘符/段
    # 首/变量邻接/内部制表/首尾空白逐
    # 项叠加。只入披露账、非 finding。
    # 既有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 全角 $ 字面合法对照：无裸
            # $ 不计数（段首左括号
            # ((1)).step 自 YV 起入段首账
            # 计一，见计数表）。
            ("＄((1)).step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 算术展开形态逐个裸 $ 计一：
            # 段首/中间段/扩展名前同账，
            # 扩展名非白名单另计一。
            ("((1)).step", 1),
            ("$((1+2))/a.step", 1),
            ("$((1+2)).step", 1),
            ("dir/$((x))/a.step", 1),
            ("a$((1)).step", 1),
            ("$((1))a.step", 1),
            ("$(( )).step", 1),
            ("$((1+2).step", 1),
            ("$(((1))).step", 1),
            ("$((1+2)).xyz", 2),
            ("$((1+2))", 2),
            # 并列/嵌套逐个裸 $ 计，不合
            # 并、不双计；内含裸变量另计
            # 一、合法 ${NAME} 不计但邻接
            # 账照计（$(( ${FOO} )) 共三
            # = 裸 $ 一 + 变量邻接二）。
            ("$((1))$((2)).step", 2),
            ("$(( $((1)) )).step", 2),
            ("$(($FOO)).step", 2),
            ("$(( ${FOO} )).step", 3),
            # 与既有各账逐项叠加：盘符/
            # 段首/变量邻接/内部制表/首
            # 尾空白/反斜杠分隔符。
            ("C:/$((1)).step", 2),
            ("-$((1)).step", 2),
            ("$((1))${FOO}.step", 2),
            ("${FOO}$((1)).step", 2),
            ("$((1)).step${FOO}", 3),
            ("$((1\t2)).step", 2),
            ("$((1)).step ", 2),
            (" $((1)).step", 2),
            (f"$((1{_bs}2)).step", 1),
            ("$((a/b)).step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（两算术展开段
    # 各一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("$((1)).step")}" '
        f'{full}) '
        f'(model "{esc("dir/$((2)).step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yp_board_edge_annotation_font_repeat_size():
    # Round YP：板框标注 font 内重复
    # size 节点内部完整性披露复核。合
    # 成探针证明现行口径无静默洞：
    # effects 内 font 的 size 重复第二
    # 起逐个计一入
    # board_edge_unknown_count，内部
    # 两槽值域照核叠加（重复合法一、三
    # 重复二、重复畸形两槽共三、单槽
    # 重复共二、空 size 重复共三）；缺
    # size 必备性计一对照；重复 font
    # 与重复 size 叠加照计。直挂 font
    # 非合法子节点逐个计一、内部不深
    # 核；跨 gr_text/fp_text/
    # gr_text_box/fp_text_box/dimension
    # 嵌套 gr_text 同账，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真洞，
    # font 内 size 面已计、无代码改
    # 动，pin 防重复判定漂移（同 YO
    # 重复 font 面对照）。既有期望无
    # 更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(size_nodes):
        return ('(font (face "KiCad Font") '
                + size_nodes
                + ' (thickness 0.15) '
                '(bold no) (italic no) '
                '(line_spacing 1.0) '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv("(size 1 1) (size 1 1)")
    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (eff(fontv(
                "(size 1 1) (size 2 2) "
                "(size 3 3)")), 2),
            (eff(fontv(
                "(size 1 1) (size 0 0)")), 3),
            (eff(fontv(
                "(size 0 0) (size 1 1)")), 3),
            (eff(fontv(
                "(size 1 1) (size 1)")), 2),
            (eff(fontv(
                "(size 1 1) (size)")), 3),
            (eff(fontv(
                '(size 1 1) '
                '(size "a" "b")')), 3),
            (eff(fontv(
                "(size 1 1) "
                "(size -1 -1)")), 3),
            # 缺 size 必备性计一（既有口
            # 径对照）。
            (eff(fontv("")), 1),
            # 重复 font 与重复 size 叠
            # 加：重复 font 一 + 重复
            # size 一共二；两 font 均重
            # 复 size 共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 size 同计
    # 一）。
    board, _scan = _vw_parse(gr(
        fontv("(size 1 1) (size 0 0)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共三。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv("(size 1 1) (size 0 0)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 3
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 3
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 3)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 size 同口径，
    # 板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 3
    assert board.board_edge_unknown_count == 0


def test_yq_footprint_model_path_legacy_arithmetic_segment():
    # Round YQ：footprint model 路径旧
    # 式算术段（$[...] 式段）形态完整
    # 性披露复核。合成探针证明现行口
    # 径无静默洞：$[...] 的 $ 非
    # ${NAME} 形态、由 XJ 裸 $ 账逐个
    # 计一，闭合 [...] 段内另由 YJ
    # glob 字符类账逐类计一，两账叠
    # 加共二（同 YP $((...)) 括号字
    # 面合法只计裸 $ 一相对照，方括
    # 号另有字符类账不合并）；段在扩
    # 展名前/后同账，扩展名非白名单
    # 另计一叠加。未闭合/空类只计裸
    # $ 一（字符类未成类字面合法，
    # YJ 口径），类内含分隔符跨段不
    # 成类同只计裸 $ 一；并列/嵌套逐
    # 个裸 $ 计、字符类逐类计，内含
    # 裸变量另计一、合法 ${NAME} 不
    # 计但邻接账照计。与盘符/段首/
    # 变量邻接/内部制表/首尾空白/混
    # 合分隔符逐项叠加，重复 model
    # 逐个判。本轮 sound pin 锁定全口
    # 径，防裸 $ 账或字符类账收窄时
    # 旧式算术形态静默漏计。只入披露
    # 账、非 finding。既有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 空类/孤 ] 字面合法对照：无
            # 裸 $、未成字符类不计数。
            ("[]a.step", 0),
            ("a].step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 旧式算术形态裸 $ 一 + 字符
            # 类一共二：段首/中间段/扩展
            # 名前同账，扩展名非白名单另
            # 计一；全角 $ 只计字符类一。
            ("$[1+2]/a.step", 2),
            ("$[1+2].step", 2),
            ("dir/$[x]/a.step", 2),
            ("a$[1].step", 2),
            ("$[1]a.step", 2),
            ("$[ ].step", 2),
            ("$[abc].step", 2),
            ("$[!a].step", 2),
            ("$[^a].step", 2),
            ("$[a-z].step", 2),
            # $[]] 首个 ] 为字面成员约
            # 定（YR，YQ 交叉残留）：glob
            # 字符类紧跟 [ 的 ] 不闭合、
            # 作字面成员，第二个 ] 才闭
            # 合成类（YJ 口径），裸 $ 一
            # 与字符类一共二。
            ("$[]].step", 2),
            ("＄[1].step", 1),
            ("$[1+2].xyz", 3),
            ("$[1+2]", 3),
            # 未闭合/空类/类内分隔符跨段
            # 不成类：只计裸 $ 一，字符类
            # 账不虚构。
            ("$[1+2.step", 1),
            ("$[]a.step", 1),
            ("$[!].step", 1),
            ("$[a/b].step", 1),
            (f"$[1{_bs}2].step", 1),
            # 并列/嵌套逐个裸 $ 计、字符
            # 类逐类计，不合并：并列共
            # 四，嵌套外层类一 + 裸 $ 二
            # 共三；内含裸变量另计一、合
            # 法 ${NAME} 不计但邻接账照
            # 计（$[ ${FOO} ] 共四 = 裸
            # $ 一 + 字符类一 + 变量邻接
            # 二）。
            ("$[1]$[2].step", 4),
            ("$[ $[1] ].step", 3),
            ("$[$FOO].step", 3),
            ("$[ ${FOO} ].step", 4),
            # 与既有各账逐项叠加：盘符/
            # 段首/变量邻接/内部制表/首
            # 尾空白/混合分隔符。
            ("C:/$[1].step", 3),
            ("-$[1].step", 3),
            ("$[1]${FOO}.step", 3),
            ("${FOO}$[1].step", 3),
            ("$[1].step${FOO}", 4),
            ("$[1\t2].step", 3),
            ("$[1].step ", 3),
            (" $[1].step", 3),
            (f"dir/$[1+2]{_bs}a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（两旧式算术
    # 段各二共四）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("$[1].step")}" '
        f'{full}) '
        f'(model "{esc("dir/$[2].step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 4
    assert scan["footprint_unknown_count"] == 4


def test_yq_board_edge_annotation_font_repeat_thickness():
    # Round YQ：板框标注 font 内重复
    # thickness 节点内部完整性披露复
    # 核。合成探针证明现行口径无静默
    # 洞：effects 内 font 的
    # thickness 重复第二起逐个计一
    # 入 board_edge_unknown_count，
    # 单槽值域照核叠加（重复合法一、
    # 三重复二、重复零合法只计重复
    # 一，thickness 非负零合法与
    # size 双正数区分；重复负值/文
    # 本/空/多余 token 共二）；缺
    # thickness 必备性计一对照；重
    # 复 font 与重复 thickness 叠加
    # 照计。直挂 font 非合法子节点逐
    # 个计一、内部不深核；跨
    # gr_text/fp_text/gr_text_box/
    # fp_text_box/dimension 嵌套
    # gr_text 同账，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真
    # 洞，font 内 thickness 面已计、
    # 无代码改动，pin 防重复判定漂移
    # （同 YO 重复 font/YP 重复
    # size 面对照）。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(thickness_nodes):
        return ('(font (face "KiCad Font") '
                '(size 1 1) '
                + thickness_nodes
                + ' (bold no) (italic no) '
                '(line_spacing 1.0) '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv(
        "(thickness 0.15) (thickness 0.15)")
    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (eff(fontv(
                "(thickness 0.1) "
                "(thickness 0.2) "
                "(thickness 0.3)")), 2),
            # 重复零合法：thickness 非负
            # 零合法，只计重复一。
            (eff(fontv(
                "(thickness 0.15) "
                "(thickness 0)")), 1),
            (eff(fontv(
                "(thickness 0.15) "
                "(thickness -1)")), 2),
            (eff(fontv(
                "(thickness -1) "
                "(thickness 0.15)")), 2),
            (eff(fontv(
                '(thickness 0.15) '
                '(thickness "a")')), 2),
            (eff(fontv(
                "(thickness 0.15) "
                "(thickness)")), 2),
            (eff(fontv(
                "(thickness 0.15) "
                "(thickness 0.15 0.2)")), 2),
            # 缺 thickness 必备性计一
            # （既有口径对照）。
            (eff(fontv("")), 1),
            # 重复 font 与重复 thickness
            # 叠加：重复 font 一 + 重复
            # thickness 一共二；两 font
            # 均重复 thickness 共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 thickness
    # 同计一）。
    board, _scan = _vw_parse(gr(
        fontv("(thickness 0.15) "
              "(thickness -1)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv(
        "(thickness 0.15) (thickness -1)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 thickness 同
    # 口径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yr_footprint_model_path_history_expansion_segment():
    # Round YR：footprint model 路径历
    # 史展开段（!!/!$ 式段内形态）完
    # 整性披露复核。合成探针证明真
    # 洞：段内 !!（a!!b.step、dir/
    # a!!b.step、echo!!.step）此前与
    # 合法段内单感叹号同零计数静默
    # （YF 只扩段首感叹号），现段内
    # !! 非重叠逐处计一（a!!!!b 两
    # 处、a!!!b 一处）；段首感叹号
    # 连串只入 YF 段首账不双计
    # （!!!.step 仍一、!!x!! 段首一
    # 与段内一共二），段首连字符后
    # !! 照计段内一。!$ 段内由裸 $
    # 账计一不另设账（a!$.step 一，
    # 同 YL $(...) 口径），段首 !$
    # 段首一与裸 $ 一共二、!$!! 另
    # 叠段内 !! 一共三；段内单感叹
    # 号、全角感叹号合法。与盘符/变
    # 量邻接/扩展名/混合分隔符逐项
    # 叠加，重复 model 逐个判。只入
    # 披露账、非 finding。既有期望无
    # 更新（无既有用例含段内 !!）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_bang = chr(0xFF01)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内单感叹号/全角感叹号字
            # 面合法对照不计数。
            ("a!b.step", 0),
            ("my!model.step", 0),
            (_fw_bang + "!.step", 0),
            ("a" + _fw_bang + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段内 !! 逐处计一：尾段/目
            # 录段/扩展名前同账，非重叠
            # 逐处（四连二处、三连一
            # 处），扩展名非白名单另计
            # 一叠加。
            ("a!!b.step", 1),
            ("echo!!.step", 1),
            ("dir/a!!b.step", 1),
            ("a!!!!b.step", 2),
            ("a!!!b.step", 1),
            ("a!!.xyz", 2),
            ("a!!", 2),
            # 段首连串只入段首账不双
            # 计；段首后段内 !! 另计。
            ("!!.step", 1),
            ("!!!.step", 1),
            ("!!!!.step", 1),
            ("dir/!!/a.step", 1),
            ("!!x!!.step", 2),
            ("!a!!b.step", 2),
            ("-!!.step", 2),
            # 段首空格+!! 组合（YS，YR
            # 交叉残留）：段首空格一与段
            # 内 !! 一叠加共二（空格后 !!
            # 非段首连串、照计段内）；
            # !!!!x 段首连串整串口径：四
            # 连感叹号整串只入段首账一、
            # 不按两处 !! 计（连串长度不
            # 影响段首账、段内扫描自连串
            # 末起）。
            (" !!.step", 2),
            ("!!!!x.step", 1),
            # !$ 段内裸 $ 一、段首段首
            # 一与裸 $ 一共二，!$!! 另叠
            # 段内 !! 一共三。
            ("a!$.step", 1),
            ("!$.step", 2),
            ("dir/!$/a.step", 2),
            ("!$!!.step", 3),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/尾
            # 随空格。
            ("C:/a!!b.step", 2),
            ("${FOO}!!.step", 2),
            ("!!${FOO}.step", 2),
            (f"dir/a!!{_bs}b.step", 2),
            ("a!!b.step ", 2)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段内 !! 一与
    # 段首 !$ 二共三）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("a!!.step")}" '
        f'{full}) '
        f'(model "{esc("dir/!$.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 3
    assert scan["footprint_unknown_count"] == 3


def test_yr_board_edge_annotation_font_repeat_bold():
    # Round YR：板框标注 font 内重复
    # bold 节点内部完整性披露复核。
    # 合成探针证明现行口径无静默
    # 洞：effects 内 font 的 bold 重
    # 复第二起逐个计一入
    # board_edge_unknown_count，值
    # 域照核叠加（重复合法一、三重
    # 复二、重复畸形 token/多余
    # token/数值/嵌套 token 共二）；
    # 裸 (bold)/(italic) 为 KiCad 合
    # 法标志写出（WB fixture 明
    # 示）零计、重复裸标志只计重复
    # 一；缺 bold 必备性计一对照；
    # 重复 font 与重复 bold 叠加照
    # 计。直挂 font 非合法子节点逐
    # 个计一、内部不深核；跨
    # gr_text/fp_text/gr_text_box/
    # fp_text_box/dimension 嵌套
    # gr_text 同账，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真
    # 洞，font 内 bold 面已计、无代
    # 码改动，pin 防重复判定漂移
    # （同 YO 重复 font/YP 重复
    # size/YQ 重复 thickness 面对
    # 照）。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(bold_nodes,
              italic_node="(italic no)"):
        return ('(font (face "KiCad Font") '
                '(size 1 1) (thickness 0.15) '
                + bold_nodes + ' '
                + italic_node + ' '
                '(line_spacing 1.0) '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv("(bold yes) (bold no)")
    for effects, want in (
            (full, 0),
            # 裸标志合法零计（bold/
            # italic 同口径）。
            (eff(fontv("(bold)")), 0),
            (eff(fontv(
                "(bold no)", "(italic)")), 0),
            (eff(dup), 1),
            (eff(fontv(
                "(bold no) (bold no)")), 1),
            (eff(fontv(
                "(bold yes) (bold no) "
                "(bold yes)")), 2),
            # 重复裸标志只计重复一。
            (eff(fontv(
                "(bold no) (bold)")), 1),
            (eff(fontv(
                "(bold) (bold no)")), 1),
            (eff(fontv(
                "(bold no) "
                "(bold maybe)")), 2),
            (eff(fontv(
                "(bold maybe) "
                "(bold no)")), 2),
            (eff(fontv(
                "(bold no) "
                "(bold no yes)")), 2),
            (eff(fontv(
                "(bold no) (bold 1)")), 2),
            (eff(fontv(
                "(bold no) "
                "(bold (yes))")), 2),
            # 缺 bold 必备性计一（既有
            # 口径对照）。
            (eff(fontv("")), 1),
            # 重复 font 与重复 bold 叠
            # 加：重复 font 一 + 重复
            # bold 一共二；两 font 均重
            # 复 bold 共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 bold 同计
    # 一）。
    board, _scan = _vw_parse(gr(
        fontv("(bold yes) (bold maybe)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv(
        "(bold no) (bold maybe)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 bold 同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_ys_footprint_model_path_history_substitution_segment():
    # Round YS：footprint model 路径历
    # 史替换段（!^ 式段内形态）完整
    # 性披露复核。合成探针证明真
    # 洞：段内 !^（a!^b.step、dir/
    # a!^b.step、echo!^.step）此前与
    # 合法段内单 ^/单感叹号同零计数
    # 静默（YR 只扩 !!），现与 !!
    # 同一非重叠扫描逐处计一
    # （a!^!^ 两处、a!^^ 一处，
    # a!!^ 只计 !! 一处不双计）；
    # 段首 !^/!!^ 只入段首账不双
    # 计，段首连字符后 !^ 照计段内
    # 一。与盘符/变量邻接/扩展名/
    # 混合分隔符/尾随空格逐项叠
    # 加，重复 model 逐个判。只入
    # 披露账、非 finding。既有期望
    # 无更新（无既有用例含段内
    # !^）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_bang = chr(0xFF01)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内单 ^/单感叹号/全角感
            # 叹号字面合法对照不计数。
            ("a^b.step", 0),
            ("a!b.step", 0),
            ("my!model.step", 0),
            (_fw_bang + "^.step", 0),
            ("a" + _fw_bang + "^b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段内 !^ 逐处计一：尾段/目
            # 录段/扩展名前同账，非重叠
            # 逐处（两处 !^ 计二、!^^
            # 计一），a!!^ 只计 !! 一处
            # 不双计，扩展名非白名单另
            # 计一叠加。
            ("a!^b.step", 1),
            ("echo!^.step", 1),
            ("dir/a!^b.step", 1),
            ("a!^!^b.step", 2),
            ("a!^^b.step", 1),
            ("a!!^b.step", 1),
            ("a!^.xyz", 2),
            # a!^ 共二：段内 !^ 一与无扩
            # 展名账一（YS 交叉残留明
            # 示，第二项非 !^ 双计）。
            ("a!^", 2),
            # 段首 !^/连串只入段首账不
            # 双计；段首后段内 !^ 另计
            # （!^!^ 段首一与段内一共
            # 二，YS 交叉残留口径明示），
            # 段首连字符后 !^ 照计段内一。
            ("!^.step", 1),
            ("!^!^.step", 2),
            ("!!^.step", 1),
            ("!!!^.step", 1),
            ("dir/!^/a.step", 1),
            ("!a!^b.step", 2),
            ("-!^.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/尾
            # 随空格/全角美元符。
            ("C:/a!^b.step", 2),
            ("${FOO}!^.step", 2),
            ("!^${FOO}.step", 2),
            (f"dir/a!^{_bs}b.step", 2),
            ("a!^b.step ", 2),
            ("＄!^.step", 1)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段内 !^ 一与
    # 段首 !^ 一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("a!^.step")}" '
        f'{full}) '
        f'(model "{esc("dir/!^.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_ys_board_edge_annotation_font_repeat_italic():
    # Round YS：板框标注 font 内重复
    # italic 节点内部完整性披露复
    # 核。合成探针证明现行口径无静
    # 默洞：effects 内 font 的
    # italic 重复第二起逐个计一入
    # board_edge_unknown_count，值
    # 域照核叠加（重复合法一、三重
    # 复二、重复畸形 token/多余
    # token/数值/嵌套 token 共二）；
    # 裸 (italic)/(bold) 为 KiCad
    # 合法标志写出（WB fixture 明
    # 示）零计、重复裸标志只计重复
    # 一；缺 italic 必备性计一对
    # 照；重复 font 与重复 italic
    # 叠加照计（两 font 均重复
    # italic 共三）。直挂 font 非合
    # 法子节点逐个计一、内部不深
    # 核。跨 gr_text/fp_text/
    # gr_text_box/fp_text_box/
    # dimension 嵌套 gr_text 同账，
    # footprint property 入
    # footprint 账，非 Edge.Cuts 不
    # 计数不计条数。对照 YI 重复
    # stroke 曾整段静默真洞，font
    # 内 italic 面已计、无代码改
    # 动，pin 防重复判定漂移（同
    # YO 重复 font/YP 重复 size/YQ
    # 重复 thickness/YR 重复 bold
    # 面对照）。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(italic_nodes,
              bold_node="(bold no)"):
        return ('(font (face "KiCad Font") '
                '(size 1 1) (thickness 0.15) '
                + bold_node + ' '
                + italic_nodes + ' '
                '(line_spacing 1.0) '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv("(italic yes) (italic no)")
    for effects, want in (
            (full, 0),
            # 裸标志合法零计（italic/
            # bold 同口径）。
            (eff(fontv("(italic)")), 0),
            (eff(fontv(
                "(italic no)", "(bold)")), 0),
            (eff(dup), 1),
            (eff(fontv(
                "(italic no) (italic no)")), 1),
            (eff(fontv(
                "(italic yes) (italic no) "
                "(italic yes)")), 2),
            # 重复裸标志只计重复一。
            (eff(fontv(
                "(italic no) (italic)")), 1),
            (eff(fontv(
                "(italic) (italic no)")), 1),
            (eff(fontv(
                "(italic no) "
                "(italic maybe)")), 2),
            (eff(fontv(
                "(italic maybe) "
                "(italic no)")), 2),
            (eff(fontv(
                "(italic no) "
                "(italic no yes)")), 2),
            (eff(fontv(
                "(italic no) (italic 1)")), 2),
            (eff(fontv(
                "(italic no) "
                "(italic (yes))")), 2),
            # 缺 italic 必备性计一（既
            # 有口径对照）。
            (eff(fontv("")), 1),
            # 重复 font 与重复 italic 叠
            # 加：重复 font 一 + 重复
            # italic 一共二；两 font 均
            # 重复 italic 共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 italic 同
    # 计一）。
    board, _scan = _vw_parse(gr(
        fontv("(italic yes) (italic maybe)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv(
        "(italic no) (italic maybe)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 italic 同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yt_footprint_model_path_segment_leading_caret():
    # Round YT：footprint model 路径快
    # 速替换段首形态（^old^new 式段
    # 首）完整性披露复核。合成探针证
    # 明真洞：段首脱字符（^old^new
    # .step、dir/^old^new/a.step、
    # ^model.step）此前与合法段内脱字
    # 符（a^b.step）同零计数静默（YS
    # 只扩段内 !^），现段以 ^ 起逐段
    # 计一（多脱字符仍一、目录段/尾
    # 段同口径）；段内/全角脱字符合
    # 法，段首连字符后脱字符只入段首
    # 账不双计。与盘符/变量邻接/扩展
    # 名/混合分隔符逐项叠加，重复
    # model 逐个判。只入披露账、非
    # finding。既有期望无更新（无既
    # 有用例段首脱字符）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_caret = chr(0xFF3E)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角脱字符字面合法对
            # 照不计数。
            ("a^b.step", 0),
            ("dir/a^b.step", 0),
            ("my^model.step", 0),
            (_fw_caret + "a.step", 0),
            ("a" + _fw_caret + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首脱字符逐段计一：快速
            # 替换式/目录段/多脱字符仍
            # 一，两段段首共二，扩展名
            # 非白名单/无扩展名另计一叠
            # 加。
            ("^old^new.step", 1),
            ("dir/^old^new/a.step", 1),
            ("^model.step", 1),
            ("^^model.step", 1),
            ("^.step", 1),
            ("dir/^a/^b.step", 2),
            ("^a.xyz", 2),
            # ^a 共二：段首脱字符一与
            # 无扩展名账一（YT 交叉残
            # 留明示，第二项非脱字符双
            # 计）。
            ("^a", 2),
            # 段首连字符后脱字符只入段
            # 首账不双计；路径首空白与
            # 段首脱字符两账叠加共二。
            ("-^a.step", 1),
            (" ^a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/^a.step", 2),
            ("^${FOO}.step", 2),
            ("${FOO}^a.step", 1),
            (f"dir/^a{_bs}b.step", 2),
            ("^%FOO%.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首脱字符一
    # 与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("^a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/^b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yt_board_edge_annotation_font_repeat_line_spacing():
    # Round YT：板框标注 font 内重复
    # line_spacing 节点内部完整性披
    # 露复核。合成探针证明现行口径无
    # 静默洞：effects 内 font 的
    # line_spacing 重复第二起逐个计
    # 一入 board_edge_unknown_count，
    # 值域照核叠加（重复合法一、三重
    # 复二、重复零/负值/文本/多余
    # token/空/嵌套 token 共二）；缺
    # line_spacing 必备性计一对照、
    # 单零/单负值计一对照；重复 font
    # 与重复 line_spacing 叠加照计
    # （两 font 均重复共三）。直挂
    # font 非合法子节点逐个计一、内
    # 部不深核。跨 gr_text/fp_text/
    # gr_text_box/fp_text_box/
    # dimension 嵌套 gr_text 同账，
    # footprint property 入
    # footprint 账，非 Edge.Cuts 不
    # 计数不计条数。对照 YI 重复
    # stroke 曾整段静默真洞，font 内
    # line_spacing 面已计、无代码改
    # 动，pin 防重复判定漂移（同 YO
    # 重复 font/YP 重复 size/YQ 重复
    # thickness/YR 重复 bold/YS 重
    # 复 italic 面对照）。既有期望无
    # 更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(ls_nodes):
        return ('(font (face "KiCad Font") '
                '(size 1 1) (thickness 0.15) '
                '(bold no) (italic no) '
                + ls_nodes + ' '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv(
        "(line_spacing 1.0) "
        "(line_spacing 1.2)")
    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing 1.0) "
                "(line_spacing 1.0)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing 0)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing -1)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing abc)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing 1.0 2)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing)")), 2),
            (eff(fontv(
                "(line_spacing 1.0) "
                "(line_spacing (1))")), 2),
            # 缺 line_spacing 必备性计
            # 一、单零/单负值计一（既有
            # 口径对照）。
            (eff(fontv("")), 1),
            (eff(fontv("(line_spacing 0)")), 1),
            (eff(fontv(
                "(line_spacing -1)")), 1),
            # 重复 font 与重复
            # line_spacing 叠加：重复
            # font 一 + 重复
            # line_spacing 一共二；两
            # font 均重复共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形
    # line_spacing 同计一）。
    board, _scan = _vw_parse(gr(fontv(
        "(line_spacing 1.0) "
        "(line_spacing abc)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv(
        "(line_spacing 1.0) "
        "(line_spacing abc)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 line_spacing
    # 同口径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yu_footprint_model_path_segment_leading_equals():
    # Round YU：footprint model 路径等
    # 号展开段首形态（=cmd 式段首）完
    # 整性披露复核。合成探针证明真
    # 洞：段首等号（=cmd.step、dir/
    # =cmd/a.step、=model.step）此前与
    # 合法段内等号（a=b.step）同零计
    # 数静默（YT 只扩段首脱字符），现
    # 段以 = 起逐段计一（多等号仍
    # 一、目录段/尾段同口径）；段内/
    # 全角等号合法，段首连字符后等号
    # 只入段首账不双计。与盘符/变量
    # 邻接/扩展名/混合分隔符逐项叠
    # 加，重复 model 逐个判。只入披
    # 露账、非 finding。既有期望无更
    # 新（无既有用例段首等号）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_eq = chr(0xFF1D)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角等号字面合法对照
            # 不计数。
            ("a=b.step", 0),
            ("dir/a=b.step", 0),
            ("my=model.step", 0),
            (_fw_eq + "a.step", 0),
            ("a" + _fw_eq + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首等号逐段计一：等号展
            # 开式/目录段/多等号仍一，
            # 两段段首共二，扩展名非白
            # 名单/无扩展名另计一叠加。
            ("=cmd.step", 1),
            ("dir/=cmd/a.step", 1),
            ("=model.step", 1),
            ("==model.step", 1),
            ("=.step", 1),
            ("dir/=a/=b.step", 2),
            ("=a.xyz", 2),
            ("=a", 2),
            # 段首连字符后等号只入段首
            # 账不双计；路径首空白与段
            # 首等号两账叠加共二。
            ("-=a.step", 1),
            (" =a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/=a.step", 2),
            ("=${FOO}.step", 2),
            ("${FOO}=a.step", 1),
            (f"dir/=a{_bs}b.step", 2),
            ("=%FOO%.step", 3),
            # scheme/UNC 剥离后段首等号
            # 照计（YU 交叉残留 pin）：
            # scheme 一与段首一共二、UNC
            # 二与段首一共三。
            ("https://=a.step", 2),
            ("//server/share/=a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首等号一与
    # 目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("=a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/=b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yu_board_edge_annotation_font_repeat_color():
    # Round YU：板框标注 font 内重复
    # color 节点内部完整性披露复核。
    # 合成探针证明现行口径无静默洞：
    # effects 内 font 的 color 重复第
    # 二起逐个计一入
    # board_edge_unknown_count，通道
    # 整数值域照核叠加（重复合法一、
    # 三重复二、重复小数/超界/负值/
    # 文本/三槽/五槽/嵌套 token 共
    # 二，重复空 color 四槽全缺与重
    # 复一叠加共五）；缺 color 必备
    # 性计一对照、单小数计一对照；重
    # 复 font 与重复 color 叠加照计
    # （两 font 均重复共三）。直挂
    # font 非合法子节点逐个计一、内
    # 部不深核。跨 gr_text/fp_text/
    # gr_text_box/fp_text_box/
    # dimension 嵌套 gr_text 同账，
    # footprint property 入
    # footprint 账，非 Edge.Cuts 不
    # 计数不计条数。对照 YI 重复
    # stroke 曾整段静默真洞，font 内
    # color 面已计、无代码改动，pin
    # 防重复判定漂移（同 YO 重复
    # font/YP 重复 size/YQ 重复
    # thickness/YR 重复 bold/YS 重
    # 复 italic/YT 重复
    # line_spacing 面对照）。既有期
    # 望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(color_nodes):
        return ('(font (face "KiCad Font") '
                '(size 1 1) (thickness 0.15) '
                '(bold no) (italic no) '
                '(line_spacing 1.0) '
                + color_nodes + ')')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv(
        "(color 0 0 0 255) "
        "(color 1 2 3 255)")
    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color 0 0 0 255) "
                "(color 0 0 0 255)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color 1.5 0 0 255)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color 256 0 0 255)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color -1 0 0 255)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color abc 0 0 255)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color 0 0 0)")), 2),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color 0 0 0 255 9)")), 2),
            # 重复空 color：重复一与四
            # 槽全缺四叠加共五。
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color)")), 5),
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color (0) 0 0 255)")), 2),
            # 整组嵌套 (color (0 0 0
            # 255))：重复一与四槽全非原
            # 始 token 四叠加共五
            # （Discovery Qwen YD-YE 批
            # minor pin）。
            (eff(fontv(
                "(color 0 0 0 255) "
                "(color (0 0 0 255))")), 5),
            # 缺 color 必备性计一、单小
            # 数计一（既有口径对照）。
            (eff(fontv("")), 1),
            (eff(fontv(
                "(color 1.5 0 0 255)")), 1),
            # 重复 font 与重复 color 叠
            # 加：重复 font 一 + 重复
            # color 一共二；两 font 均
            # 重复共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 color 同计
    # 一）。
    board, _scan = _vw_parse(gr(fontv(
        "(color 0 0 0 255) "
        "(color abc 0 0 255)")))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv(
        "(color 0 0 0 255) "
        "(color abc 0 0 255)"))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 color 同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yv_footprint_model_path_segment_leading_paren():
    # Round YV：footprint model 路径段
    # 首左括号形态（子 shell 式段首）
    # 完整性披露复核。合成探针证明真
    # 洞：段首左括号（(a.step、dir/
    # (a/b.step、(model.step）此前与合
    # 法段内左括号（a(b.step）同零计
    # 数静默（YU 只扩段首等号），现段
    # 以 ( 起逐段计一（多左括号仍
    # 一、目录段/尾段同口径）；段内/
    # 全角左括号合法，段首连字符后左
    # 括号只入段首账不双计。与盘符/
    # 变量邻接/扩展名/混合分隔符逐项
    # 叠加，重复 model 逐个判。只入披
    # 露账、非 finding。既有期望一处
    # 更新（YW，YV 交叉残留修正注
    # 释）：YP ((1)).step 原零计、现
    # 段首左括号入账计一。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_lp = chr(0xFF08)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角左括号字面合法对
            # 照不计数。
            ("a(b.step", 0),
            ("dir/a(b.step", 0),
            ("my(model.step", 0),
            (_fw_lp + "a.step", 0),
            ("a" + _fw_lp + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首左括号逐段计一：子
            # shell 式/目录段/多左括号仍
            # 一，两段段首共二，扩展名非
            # 白名单/无扩展名另计一叠
            # 加（第二项为扩展名账）。
            ("(a.step", 1),
            ("dir/(a/b.step", 1),
            ("(model.step", 1),
            ("((model.step", 1),
            ("(.step", 1),
            ("dir/(a/(b.step", 2),
            ("(a.xyz", 2),
            ("(a", 2),
            # 段首连字符后左括号只入段
            # 首账不双计；路径首空白与
            # 段首左括号两账叠加共二。
            ("-(a.step", 1),
            (" (a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/(a.step", 2),
            ("(${FOO}.step", 2),
            ("${FOO}(a.step", 1),
            (f"dir/(a{_bs}b.step", 2),
            ("(%FOO%.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首左括号一
    # 与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("(a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/(b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yv_board_edge_annotation_font_repeat_face():
    # Round YV：板框标注 font 内重复
    # face 节点内部完整性披露复核。
    # 合成探针证明现行口径无静默洞：
    # effects 内 font 的 face 重复第
    # 二起逐个计一入
    # board_edge_unknown_count，值域
    # 照核叠加（重复合法一、三重复
    # 二、重复空串/裸 face/数值/嵌
    # 套 token/多余 token 共二）；缺
    # face 必备性计一对照、单空串计
    # 一对照；重复 font 与重复 face
    # 叠加照计（两 font 均重复共
    # 三）。直挂 font 非合法子节点逐
    # 个计一、内部不深核。跨
    # gr_text/fp_text/gr_text_box/
    # fp_text_box/dimension 嵌套
    # gr_text 同账，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真
    # 洞，font 内 face 面已计、无代码
    # 改动，pin 防重复判定漂移（同
    # YO 重复 font/YP 重复 size/YQ
    # 重复 thickness/YR 重复
    # bold/YS 重复 italic/YT 重复
    # line_spacing/YU 重复 color 面
    # 对照）。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')

    def fontv(face_nodes):
        return ('(font ' + face_nodes + ' '
                '(size 1 1) '
                '(thickness 0.15) '
                '(bold no) (italic no) '
                '(line_spacing 1.0) '
                '(color 0 0 0 255))')

    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(extra="", layer="Edge.Cuts",
           effects=full):
        return _VW_HEAD + (
            '(gr_text "T" (at 0 0) '
            '(uuid "g1") '
            f'(layer "{layer}") {effects} '
            f'{rc} {extra}))')

    def eff(*fonts):
        return ('(effects '
                + " ".join(fonts)
                + ' (justify left) (hide no))')

    dup = fontv('(face "A") (face "B")')
    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (eff(fontv(
                '(face "A") (face "B") '
                '(face "C")')), 2),
            (eff(fontv(
                '(face "A") (face "")')), 2),
            (eff(fontv(
                '(face "A") (face)')), 2),
            (eff(fontv(
                '(face "A") (face 42)')), 2),
            (eff(fontv(
                '(face "A") '
                '(face ("B"))')), 2),
            (eff(fontv(
                '(face "A") '
                '(face "B" "C")')), 2),
            # 缺 face 必备性计一、单空
            # 串计一（既有口径对照）。
            (eff(fontv("")), 1),
            (eff(fontv('(face "")')), 1),
            # 重复 font 与重复 face 叠
            # 加：重复 font 一 + 重复
            # face 一共二；两 font 均重
            # 复共三。
            (eff(font, dup), 2),
            (eff(dup, dup), 3)):
        board, scan = _vw_parse(
            gr(effects=effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 直挂 font 非合法子节点逐个计一、
    # 内部不深核（重复畸形 face 同计
    # 一）。
    board, _scan = _vw_parse(gr(fontv(
        '(face "A") (face "")')))
    assert board.board_edge_unknown_count == 1
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        effects=eff(dup), layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    # fp_text/gr_text_box/fp_text_box 同
    # 口径重复计一、畸形内部叠加共二。
    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    bad = eff(fontv('(face "A") (face "")'))
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        f'(layer "Edge.Cuts") {bad} {rc}))'))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        f'(layer "Edge.Cuts") {bad} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # dimension 嵌套 gr_text 同口径。
    def dim(effects):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            '(at 5 5) (layer "Edge.Cuts") '
            f'{effects} {rc})))')

    for effects, want in (
            (full, 0),
            (eff(dup), 1),
            (bad, 2)):
        board, _scan = _vw_parse(dim(effects))
        assert board.board_edge_unknown_count \
            == want, effects
    # footprint property 的 font 入
    # footprint 账：重复 face 同口
    # 径，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        f'(layer "F.SilkS") {bad})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yw_footprint_model_path_segment_leading_semicolon():
    # Round YW：footprint model 路径段
    # 首分号形态（命令分隔式段首）完
    # 整性披露复核。合成探针证明真
    # 洞：段首分号（;a.step、dir/;a/
    # b.step、;model.step）此前与合法
    # 段内分号（a;b.step）同零计数静
    # 默（YV 只扩段首左括号），现段以
    # ; 起逐段计一（多分号仍一、目
    # 录段/尾段同口径）；段内/全角分
    # 号合法，段首连字符后分号只入段
    # 首账不双计。与盘符/变量邻接/扩
    # 展名/混合分隔符逐项叠加，重复
    # model 逐个判。只入披露账、非
    # finding。既有期望无更新（无既
    # 有用例段首分号）。追加残留
    # （Qwen YB-YC 批）：%VAR% 前邻
    # 接 % 豁免收窄为有效变量闭合
    # %（%%%FOO%/ 空名一与本体一与
    # 前邻接一共三，50%%FOO%/ 空名
    # 扫描优先只计空名一，相邻双变量
    # %FOO%%BAR%/ 前豁免不变共
    # 三）；device_dot_pos 判别
    # fixture（////./ 点段 pos=4=
    # lead 豁免共二、次点段照计共
    # 三）；${9} 数字首名合法零计。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_semi = chr(0xFF1B)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角分号字面合法对照
            # 不计数；${9} 数字首名合法
            # 变量形态零计。
            ("a;b.step", 0),
            ("dir/a;b.step", 0),
            ("my;model.step", 0),
            (_fw_semi + "a.step", 0),
            ("a" + _fw_semi + "b.step", 0),
            ("${9}/a.step", 0),
            ("${9FOO}/a.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首分号逐段计一：命令分
            # 隔式/目录段/多分号仍一，
            # 两段段首共二，扩展名非白
            # 名单/无扩展名另计一叠加
            # （第二项为扩展名账）。
            (";a.step", 1),
            ("dir/;a/b.step", 1),
            (";model.step", 1),
            (";;model.step", 1),
            (";.step", 1),
            ("dir/;a/;b.step", 2),
            (";a.xyz", 2),
            # (";a", 2) 第二项为无扩展名
            # 账（YX，YW 交叉残留明示）。
            (";a", 2),
            # 段首连字符后分号只入段首
            # 账不双计；路径首空白与段
            # 首分号两账叠加共二。
            ("-;a.step", 1),
            (" ;a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/;a.step", 2),
            (";${FOO}.step", 2),
            ("${FOO};a.step", 1),
            (f"dir/;a{_bs}b.step", 2),
            (";%FOO%.step", 3),
            ("https://;a.step", 2),
            ("//server/share/;a.step", 3),
            # Qwen YB-YC 残留：% 前豁
            # 免收窄（%%%FOO%/ 共三、
            # 50%%FOO%/ 空名优先共
            # 一、相邻双变量共三不变）；
            # device_dot_pos 判别
            # （////./ 豁免共二、次点
            # 段照计共三）。
            ("%%%FOO%/a.step", 3),
            ("50%%FOO%/a.step", 1),
            ("%FOO%%BAR%/a.step", 3),
            ("////./a.step", 2),
            ("////././a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首分号一与
    # 目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc(";a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/;b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yw_board_edge_annotation_repeat_at():
    # Round YW：板框标注重复 at 节点
    # 内部完整性披露复核。合成探针证
    # 明现行口径无静默洞：gr_text 的
    # at 重复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 照核叠加（重复合法一、三重复
    # 二、重复畸形坐标共三、重复空
    # at 共三、重复多余 token 共
    # 二、重复合法角度一、重复超界角
    # 度共二）；单畸形计二、缺 at 必
    # 备性计一对照。跨 fp_text/
    # dimension 嵌套 gr_text 同账，
    # gr_text_box/dimension 直挂 at
    # 非合法子节点逐个计一，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真
    # 洞，重复 at 面已计、无代码改
    # 动，pin 防重复判定漂移。既有期
    # 望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(at="(at 0 0)", layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(gr_text "T" {at} '
            '(uuid "g1") '
            f'(layer "{layer}") {full} '
            f'{rc}))')

    for at, want in (
            ("(at 0 0)", 0),
            ("(at 0 0) (at 1 1)", 1),
            ("(at 0 0) (at 1 1) (at 2 2)", 2),
            ("(at 0 0) (at x y)", 3),
            ("(at 0 0) (at)", 3),
            ("(at 0 0) (at 1 1 999)", 2),
            ("(at 0 0) (at 1 1 90)", 1),
            ("(at 0 0) (at 1 1 720)", 2),
            ("(at 0 0) (at (1) 1)", 2),
            # 单畸形计二、缺 at 必备性
            # 计一（既有口径对照）。
            ("(at x y)", 2),
            ("", 1)):
        board, scan = _vw_parse(gr(at=at))
        assert board.board_edge_unknown_count \
            == want, at
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, at
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        at="(at 0 0) (at 1 1)",
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    # fp_text 同口径重复计一、畸形内
    # 部叠加共三。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (at x y) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {rc})'))
    assert board.board_edge_unknown_count == 3
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂 at 非合法子节
    # 点逐个计一（重复共二）。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (at 0 0) (at 1 1) '
        '(uuid "g1") '
        f'(layer "Edge.Cuts") {full} {rc}))'))
    assert board.board_edge_unknown_count == 2
    # dimension 嵌套 gr_text 同口径；
    # dimension 直挂 at 逐个计一。
    def dim(nested_at, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (uuid "t1") '
            f'{nested_at} '
            '(layer "Edge.Cuts") '
            f'{full} {rc})))')

    board, _scan = _vw_parse(
        dim("(at 5 5) (at 6 6)"))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        "(at 5 5)",
        direct="(at 0 0) (at 1 1)"))
    assert board.board_edge_unknown_count == 2
    # footprint property 的 at 入
    # footprint 账：重复畸形共三，板
    # 框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (at x y) '
        '(uuid "p1") '
        f'(layer "F.SilkS") {full})'))
    assert board.footprint_unknown_count == 3
    assert board.board_edge_unknown_count == 0


def test_yx_footprint_model_path_segment_leading_ampersand():
    # Round YX：footprint model 路径段
    # 首 & 形态（后台执行式段首）完整
    # 性披露复核。合成探针证明真洞：
    # 段首 &（&a.step、dir/&a/b.step、
    # &model.step）此前与合法段内 &
    # （a&b.step、a&&b.step）同零计
    # 数静默（YW 只扩段首分号），现段
    # 以 & 起逐段计一（多 & 仍一、目
    # 录段/尾段同口径）；段内/全角 &
    # 合法，段首连字符后 & 只入段首账
    # 不双计。与盘符/变量邻接/扩展名/
    # 混合分隔符逐项叠加，重复 model
    # 逐个判。只入披露账、非
    # finding。既有期望无更新（无既
    # 有用例段首 &）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_amp = chr(0xFF06)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角 & 字面合法对照不
            # 计数（段内 && 同合法）。
            ("a&b.step", 0),
            ("dir/a&b.step", 0),
            ("my&model.step", 0),
            ("a&&b.step", 0),
            (_fw_amp + "a.step", 0),
            ("a" + _fw_amp + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首 & 逐段计一：后台执行
            # 式/目录段/多 & 仍一，两段
            # 段首共二，扩展名非白名单/
            # 无扩展名另计一叠加（第二
            # 项为扩展名账）。
            ("&a.step", 1),
            ("dir/&a/b.step", 1),
            ("&model.step", 1),
            ("&&model.step", 1),
            ("&.step", 1),
            ("dir/&a/&b.step", 2),
            ("&a.xyz", 2),
            ("&a", 2),
            # 段首连字符后 & 只入段首账
            # 不双计；路径首空白与段首
            # & 两账叠加共二。
            ("-&a.step", 1),
            (" &a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/&a.step", 2),
            ("&${FOO}.step", 2),
            ("${FOO}&a.step", 1),
            (f"dir/&a{_bs}b.step", 2),
            ("&%FOO%.step", 3),
            ("https://&a.step", 2),
            ("//server/share/&a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首 & 一与目
    # 录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("&a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/&b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yx_board_edge_annotation_repeat_uuid():
    # Round YX：板框标注重复 uuid 节
    # 点内部完整性披露复核。合成探针
    # 证明现行口径无静默洞：gr_text
    # 的 uuid 重复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 照核叠加（重复合法一、三重复
    # 二、重复空 uuid 共二、重复空串
    # 共二、重复数值 token 共二、重
    # 复多余 token 共二、重复嵌套
    # token 共二）；单畸形计一、缺
    # uuid 必备性计一对照。跨
    # fp_text/dimension 嵌套 gr_text
    # 同账，gr_text_box/dimension 直
    # 挂 uuid 重复逐个计一，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 不计数不计条数。对照
    # YI 重复 stroke 曾整段静默真
    # 洞，重复 uuid 面已计、无代码改
    # 动，pin 防重复判定漂移。既有期
    # 望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(uuid='(uuid "g1")', layer="Edge.Cuts"):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) {uuid} '
            f'(layer "{layer}") {full} '
            f'{rc}))')

    for uuid, want in (
            ('(uuid "g1")', 0),
            ('(uuid "g1") (uuid "g2")', 1),
            ('(uuid "g1") (uuid "g2") '
             '(uuid "g3")', 2),
            ('(uuid "g1") (uuid)', 2),
            ('(uuid "g1") (uuid "")', 2),
            ('(uuid "g1") (uuid 42)', 2),
            ('(uuid "g1") (uuid "g2" "x")', 2),
            ('(uuid "g1") (uuid ("g2"))', 2),
            # 单畸形计一、缺 uuid 必备性
            # 计一（既有口径对照）。
            ('(uuid)', 1),
            ('(uuid "")', 1),
            ('(uuid 42)', 1),
            ("", 1)):
        board, scan = _vw_parse(gr(uuid=uuid))
        assert board.board_edge_unknown_count \
            == want, uuid
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, uuid
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        uuid='(uuid "g1") (uuid "g2")',
        layer="F.SilkS"))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    # fp_text 同口径重复计一、畸形内
    # 部叠加共二。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") (uuid) '
        '(layer "Edge.Cuts") '
        f'{full} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂 uuid 重复第二起
    # 计一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(uuid "g2") '
        f'(layer "Edge.Cuts") {full} {rc}))'))
    assert board.board_edge_unknown_count == 1
    # dimension 嵌套 gr_text 同口径；
    # dimension 直挂 uuid 重复计一、
    # 重复畸形内部叠加共二。
    def dim(nested_uuid, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") (uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            f'{nested_uuid} '
            '(layer "Edge.Cuts") '
            f'{full} {rc})))')

    board, _scan = _vw_parse(
        dim('(uuid "t1") (uuid "t2")'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(uuid "t1")',
        direct='(uuid "d2")'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(uuid "t1")', direct="(uuid)"))
    assert board.board_edge_unknown_count == 2
    # footprint property 的 uuid 入
    # footprint 账：重复畸形共二，板
    # 框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") (uuid) '
        '(layer "F.SilkS") '
        f'{full})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_yy_footprint_model_path_segment_leading_paren_close():
    # Round YY：footprint model 路径段
    # 首右括号形态（子 shell 闭合式段
    # 首）完整性披露复核。合成探针证
    # 明真洞：段首右括号（)a.step、
    # dir/)a/b.step、)model.step）此前
    # 与合法段内右括号（a)b.step）同
    # 零计数静默（YX 只扩段首 &），现
    # 段以 ) 起逐段计一（多右括号仍
    # 一、目录段/尾段同口径）；段内/
    # 全角右括号合法，段首连字符后右
    # 括号只入段首账不双计。与盘符/
    # 变量邻接/扩展名/混合分隔符逐项
    # 叠加，重复 model 逐个判。只入披
    # 露账、非 finding。既有期望无更
    # 新（无既有用例段首右括号）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_rp = chr(0xFF09)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内/全角右括号字面合法对照
            # 不计数。
            ("a)b.step", 0),
            ("dir/a)b.step", 0),
            ("my)model.step", 0),
            (_fw_rp + "a.step", 0),
            ("a" + _fw_rp + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首右括号逐段计一：闭合
            # 式/目录段/多右括号仍一，两
            # 段段首共二，扩展名非白名
            # 单/无扩展名另计一叠加（第
            # 二项为扩展名账）。
            (")a.step", 1),
            ("dir/)a/b.step", 1),
            (")model.step", 1),
            ("))model.step", 1),
            (").step", 1),
            ("dir/)a/)b.step", 2),
            (")a.xyz", 2),
            (")a", 2),
            # 段首连字符后右括号只入段
            # 首账不双计；路径首空白与
            # 段首右括号两账叠加共二。
            ("-)a.step", 1),
            (" )a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/)a.step", 2),
            (")${FOO}.step", 2),
            ("${FOO})a.step", 1),
            (f"dir/)a{_bs}b.step", 2),
            (")%FOO%.step", 3),
            ("https://)a.step", 2),
            ("//server/share/)a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首右括号一
    # 与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc(")a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/)b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yy_board_edge_annotation_repeat_layer():
    # Round YY：板框标注重复 layer 节
    # 点内部完整性披露复核。合成探针
    # 证明现行口径无静默洞：gr_text
    # 的 layer 重复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 照核叠加（重复合法一、三重复
    # 二、重复空 layer 共二、重复空串
    # 共二、重复数值 token 共二、重
    # 复多余 token 共二、重复嵌套
    # token 共二）；单畸形/缺 layer
    # 不入板框账（layer 门未过、不计
    # 条数，既有口径对照），非
    # Edge.Cuts 首层后重复 Edge.Cuts
    # 照计一。跨 fp_text/dimension 嵌
    # 套 gr_text 同账，gr_text_box/
    # dimension 直挂 layer 重复逐个计
    # 一，footprint property 入
    # footprint 账，非 Edge.Cuts 重复
    # 不计数不计条数。对照 YI 重复
    # stroke 曾整段静默真洞，重复
    # layer 面已计、无代码改动，pin
    # 防重复判定漂移。既有期望无更
    # 新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(layer='(layer "Edge.Cuts")'):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) '
            f'(uuid "g1") {layer} {full} '
            f'{rc}))')

    for layer, want, texts in (
            ('(layer "Edge.Cuts")', 0, 1),
            ('(layer "Edge.Cuts") '
             '(layer "Edge.Cuts")', 1, 1),
            ('(layer "Edge.Cuts") '
             '(layer "Edge.Cuts") '
             '(layer "Edge.Cuts")', 2, 1),
            ('(layer "Edge.Cuts") (layer)',
             2, 1),
            ('(layer "Edge.Cuts") '
             '(layer "")', 2, 1),
            ('(layer "Edge.Cuts") '
             '(layer 42)', 2, 1),
            ('(layer "Edge.Cuts") '
             '(layer "Edge.Cuts" "x")', 2, 1),
            ('(layer "Edge.Cuts") '
             '(layer ("Edge.Cuts"))', 2, 1),
            # 非 Edge.Cuts 首层后重复
            # Edge.Cuts 照计一、条数一。
            ('(layer "F.SilkS") '
             '(layer "Edge.Cuts")', 1, 1),
            ('(layer "Edge.Cuts") '
             '(layer "F.SilkS")', 1, 1),
            # 单畸形/缺 layer 不入板框账、
            # 不计条数（layer 门口径）。
            ('(layer)', 0, 0),
            ('(layer "")', 0, 0),
            ('(layer 42)', 0, 0),
            ("", 0, 0)):
        board, scan = _vw_parse(gr(layer))
        assert board.board_edge_unknown_count \
            == want, layer
        assert board.board_edge_text_count \
            == texts, layer
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, layer
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        '(layer "F.SilkS") (layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    # fp_text 同口径重复计一、畸形内
    # 部叠加共二。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") (layer) '
        f'{full} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂 layer 重复第二起
    # 计一。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        '(layer "Edge.Cuts") '
        f'{full} {rc}))'))
    assert board.board_edge_unknown_count == 1
    # dimension 嵌套 gr_text 同口径；
    # dimension 直挂 layer 重复计一、
    # 重复畸形内部叠加共二。
    def dim(nested_layer, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            '(uuid "t1") '
            f'{nested_layer} '
            f'{full} {rc})))')

    board, _scan = _vw_parse(dim(
        '(layer "Edge.Cuts") '
        '(layer "Edge.Cuts")'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(layer "Edge.Cuts")',
        direct='(layer "Edge.Cuts")'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        '(layer "Edge.Cuts")',
        direct="(layer)"))
    assert board.board_edge_unknown_count == 2
    # footprint property 的 layer 入
    # footprint 账：重复畸形共二，板
    # 框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") (layer) '
        f'{full})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0

def test_yz_footprint_model_path_segment_leading_pipe():
    # Round YZ：footprint model 路径段
    # 首竖线形态（管道式段首）完整性
    # 披露复核。合成探针证明无静默
    # 洞：竖线属 XS Windows 非法字符
    # 集 <>:"|?*，段首竖线已由非法字
    # 符账逐字计一（|a.step、
    # dir/|a/b.step、|model.step 均
    # 一），不并入段首字符合并账防双
    # 计；与段首右括号等不同，段内竖
    # 线同计一、多竖线逐字计
    # （||model.step 二、a||b.step
    # 二），全角竖线合法。与段首连字
    # 符/路径首空白/盘符/变量邻接/扩
    # 展名/混合分隔符/%VAR% 逐项叠
    # 加，重复 model 逐个判。只入披
    # 露账、非 finding。无代码改动，
    # pin 防非法字符集漂移致段首竖线
    # 静默。既有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_pipe = chr(0xFF5C)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 全角竖线字面合法对照不计
            # 数；段内多右括号合法（YY
            # 交叉验证窄残留）。
            ("a))b.step", 0),
            (_fw_pipe + "a.step", 0),
            ("a" + _fw_pipe + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首竖线逐字计一：管道
            # 式/目录段/两段段首共二，
            # 多竖线逐字计二（非段首合
            # 并账多字仍一口径），段内
            # 竖线同计，扩展名非白名单/
            # 无扩展名另计一叠加（第二
            # 项为扩展名账）。
            ("|a.step", 1),
            ("dir/|a/b.step", 1),
            ("|model.step", 1),
            ("||model.step", 2),
            ("|.step", 1),
            ("dir/|a/|b.step", 2),
            ("a|b.step", 1),
            ("a||b.step", 2),
            ("|a|b.step", 2),
            ("|a.xyz", 2),
            ("|a", 2),
            # 段首连字符与竖线两账叠加
            # 共二（连字符入段首账、竖
            # 线入非法字符账）；路径首
            # 空白与竖线两账叠加共二。
            ("-|a.step", 2),
            (" |a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/|a.step", 2),
            ("|${FOO}.step", 2),
            ("${FOO}|a.step", 2),
            (f"dir/|a{_bs}b.step", 2),
            ("|%FOO%.step", 3),
            ("https://|a.step", 2),
            ("//server/share/|a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首竖线一
    # 与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("|a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/|b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_yz_board_edge_annotation_repeat_effects():
    # Round YZ：板框标注重复 effects
    # 节点内部完整性披露复核。合成探
    # 针证明现行口径无静默洞：gr_text
    # 的 effects 重复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 照核叠加（重复合法一、三重复
    # 二、重复空 effects 共二、重复
    # 多余 token 共二、重复 justify/
    # hide 畸形共二、重复缺 font 共
    # 二）；单空 effects/缺 effects
    # 必备性一对照。跨 fp_text/
    # fp_text_box/dimension 嵌套
    # gr_text 同账，gr_text_box 直挂
    # 重复逐个计一，dimension 直挂
    # effects 本身计一（无直挂槽口
    # 径）、直挂重复共二，footprint
    # property 入 footprint 账，非
    # Edge.Cuts 重复不计数不计条数。
    # 对照 YI 重复 stroke 曾整段静默
    # 真洞，重复 effects 面已计、无代
    # 码改动，pin 防重复判定漂移。既
    # 有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(effects,
           layer='(layer "Edge.Cuts")'):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) '
            f'(uuid "g1") {layer} {effects} '
            f'{rc}))')

    for effects, want, texts in (
            (full, 0, 1),
            (full + " " + full, 1, 1),
            (full + " " + full + " " + full,
             2, 1),
            (full + " (effects)", 2, 1),
            (full + f' (effects {font} '
             '(justify left) (hide no) 42)',
             2, 1),
            (full + f' (effects {font} '
             '(justify bogus) (hide no))',
             2, 1),
            (full + f' (effects {font} '
             '(justify left) (hide bogus))',
             2, 1),
            (full + ' (effects '
             '(justify left) (hide no))',
             2, 1),
            # 单空 effects/缺 effects 必
            # 备性一对照。
            ("(effects)", 1, 1),
            ("", 1, 1)):
        board, scan = _vw_parse(gr(effects))
        assert board.board_edge_unknown_count \
            == want, effects
        assert board.board_edge_text_count \
            == texts, effects
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, effects
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        full + " " + full,
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    # fp_text 同口径重复计一、重复空
    # effects 内部叠加共二。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{full} (effects) {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # fp_text_box 同口径重复计一。
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{full} {full} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂 effects 重复第
    # 二起计一、重复空内部叠加共二。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} {full} {rc}))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} (effects) {rc}))'))
    assert board.board_edge_unknown_count == 2
    # dimension 嵌套 gr_text 同口径；
    # dimension 直挂 effects 本身计
    # 一（无直挂槽）、直挂重复共二。
    def dim(nested_effects, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            '(uuid "t1") '
            '(layer "Edge.Cuts") '
            f'{nested_effects} {rc})))')

    board, _scan = _vw_parse(dim(
        full + " " + full))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        full + " (effects)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        full, direct=full))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        full, direct=full + " " + full))
    assert board.board_edge_unknown_count == 2
    # footprint property 的 effects 入
    # footprint 账：重复合法一、重复
    # 空共二，板框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{full} {full})'))
    assert board.footprint_unknown_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "Edge.Cuts") '
        f'{full} (effects))'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


def test_za_footprint_model_path_segment_leading_close_bracket():
    # Round ZA：footprint model 路径段
    # 首右方括号形态（字符类闭合式段
    # 首）完整性披露复核。合成探针证
    # 明真洞并修复：段首右方括号
    # （]a.step、dir/]a/b.step、
    # ]model.step）此前零计数静默
    # （YY 只扩段首右括号、YZ 段首竖
    # 线已由 XS 非法字符账逐字计）；
    # 现并入段首字符合并账逐段计一
    # （多右方括号仍一、两段段首共
    # 二），段内/全角右方括号合法，
    # 段首空格/连字符后右方括号只入
    # 既有段首账不双计，段首竖线后
    # 右方括号只入非法字符账、右方
    # 括号后竖线两账叠加共二（防双
    # 计口径同 YZ）。与盘符/变量邻
    # 接/扩展名/混合分隔符/%VAR%/
    # glob 字符类逐项叠加，重复
    # model 逐个判。只入披露账、非
    # finding。既有期望无更新。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_rb = chr(0xFF3D)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内右方括号/全角右方括号
            # 字面合法对照不计数；glob
            # 字符类逐类计不受段首账影
            # 响（[]] 字符类一）。
            ("a]b.step", 0),
            ("a]]b.step", 0),
            (_fw_rb + "a.step", 0),
            ("a" + _fw_rb + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 段首右方括号逐段计一：字
            # 符类闭合式/目录段/两段段
            # 首共二，多右方括号仍一
            # （段首合并账口径），扩展
            # 名非白名单/无扩展名另计一
            # 叠加（第二项为扩展名账）。
            ("]a.step", 1),
            ("dir/]a/b.step", 1),
            ("]model.step", 1),
            ("]]model.step", 1),
            ("].step", 1),
            ("dir/]a/]b.step", 2),
            ("]a]b.step", 1),
            ("]abc].step", 1),
            ("]a.xyz", 2),
            ("]a", 2),
            # 段首空格/连字符后右方括
            # 号只入既有段首账不双计；
            # 路径首空白与 strip 后段首
            # 右方括号两账叠加共二。
            ("dir/ ]a.step", 1),
            ("-]a.step", 1),
            (" ]a.step", 2),
            # 段首竖线防双计：竖线后右
            # 方括号只入 XS 非法字符账
            # 一，右方括号后竖线段首一
            # 与非法字符一共二。
            ("|]a.step", 1),
            ("]|a.step", 2),
            # glob 字符类逐类计：字符类
            # 本身一、段首右方括号后字
            # 符类两账共二、目录段字符
            # 类与段首右方括号共二。
            ("[]].step", 1),
            ("[!]].step", 1),
            ("[abc]]a.step", 1),
            ("]a[bc].step", 2),
            ("dir/[abc]/]a.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/]a.step", 2),
            ("]${FOO}.step", 2),
            ("${FOO}]a.step", 1),
            (f"dir/]a{_bs}b.step", 2),
            ("]%FOO%.step", 3),
            ("https://]a.step", 2),
            ("//server/share/]a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首右方括
    # 号一与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc("]a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/]b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_za_board_edge_annotation_repeat_render_cache():
    # Round ZA：板框标注重复
    # render_cache 节点内部完整性披
    # 露复核。合成探针复核结论：现
    # 行口径无静默洞，本轮为 sound
    # pin 锁定。gr_text 的
    # render_cache 重复第二起逐个计
    # 一入 board_edge_unknown_count，
    # 内部照核叠加（重复合法一、三
    # 重复二、重复空 render_cache
    # 共三、重复缺角度/多余 token/
    # 角度畸形共二、重复数值文本/空
    # 串文本合法只计重复一）；单空
    # render_cache 二（文本/角度槽
    # 各一）、缺 render_cache 必备性
    # 一对照。跨 fp_text/fp_text_box/
    # dimension 嵌套 gr_text 同账，
    # gr_text_box 直挂重复逐个计一，
    # dimension 直挂 render_cache 本
    # 身计一（无直挂槽口径）、直挂
    # 重复共二，footprint property
    # 无 render_cache 槽逐个计一入
    # footprint 账（单/空一、重复
    # 二，内部不深核），非
    # Edge.Cuts 重复不计数不计条
    # 数。对照 YI 重复 stroke 曾整段
    # 静默真洞，重复 render_cache 面
    # 已计、无代码改动，pin 防重复
    # 判定漂移。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    full = (f'(effects {font} '
            '(justify left) (hide no))')
    rc = '(render_cache "T" 0)'

    def gr(rcs,
           layer='(layer "Edge.Cuts")'):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) '
            f'(uuid "g1") {layer} {full} '
            f'{rcs}))')

    for rcs, want, texts in (
            (rc, 0, 1),
            (rc + " " + rc, 1, 1),
            (rc + " " + rc + " " + rc,
             2, 1),
            (rc + " (render_cache)", 3, 1),
            (rc + ' (render_cache "T")',
             2, 1),
            (rc + ' (render_cache "T" 0 42)',
             2, 1),
            (rc + ' (render_cache "T" bogus)',
             2, 1),
            (rc + ' (render_cache 42 0)',
             1, 1),
            (rc + ' (render_cache "" 0)',
             1, 1),
            # 单空 render_cache 文本/角
            # 度槽各一；缺 render_cache
            # 必备性一对照。
            ("(render_cache)", 2, 1),
            ("", 1, 1)):
        board, scan = _vw_parse(gr(rcs))
        assert board.board_edge_unknown_count \
            == want, rcs
        assert board.board_edge_text_count \
            == texts, rcs
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, rcs
    # 非 Edge.Cuts 重复不计数、不计条
    # 数。
    board, _scan = _vw_parse(gr(
        rc + " " + rc,
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    # fp_text 同口径重复空内部叠加共
    # 三；fp_text_box 重复计一。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc} (render_cache))'))
    assert board.board_edge_unknown_count == 3
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂 render_cache 重
    # 复第二起计一、重复空内部叠加
    # 共三。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc} {rc}))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc} (render_cache)))'))
    assert board.board_edge_unknown_count == 3
    # dimension 嵌套 gr_text 同口径；
    # dimension 直挂 render_cache 本
    # 身计一（无直挂槽）、直挂重复
    # 共二。
    def dim(nested_rc, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            '(uuid "t1") '
            '(layer "Edge.Cuts") '
            f'{full} {nested_rc})))')

    board, _scan = _vw_parse(dim(
        rc + " " + rc))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        rc + " (render_cache)"))
    assert board.board_edge_unknown_count == 3
    board, _scan = _vw_parse(dim(
        rc, direct=rc))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        rc, direct=rc + " " + rc))
    assert board.board_edge_unknown_count == 2
    # footprint property 无
    # render_cache 槽：逐个计一入
    # footprint 账、内部不深核（单
    # 合法一、单空一、重复二），板
    # 框账不计；缺 render_cache 零
    # 计对照。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{full})'))
    assert board.footprint_unknown_count == 0
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{full} {rc})'))
    assert board.footprint_unknown_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "Edge.Cuts") '
        f'{full} (render_cache))'))
    assert board.footprint_unknown_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{full} {rc} {rc})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0
    # Discovery DeepSeek 席 XZ-YA 批
    # 三指控现行 HEAD 探针核实均不成
    # 立、固化 pin 防漂移：fp_text 零
    # scalar 只计一不双计（类型/文本
    # 双缺仍一）、一 scalar 同一；
    # gr_text_box 零 scalar（缺文本
    # scalar、无类型槽）已披露计一；
    # 非字符串文本 scalar 不存在
    # 于 sexpr 原子（42 与引号 "42"
    # 同为字符串、纯数值文本合法零
    # 计），值域核照跑（零宽字符计
    # 一）。
    board, _scan = _vw_parse(wrap(
        '(fp_text (at 0 0) (uuid "f1") '
        f'(layer "Edge.Cuts") {full} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text reference (at 0 0) '
        '(uuid "f1") (layer "Edge.Cuts") '
        f'{full} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc}))'))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box 42 (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        f'{full} {rc}))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text "T" (at 0 0) '
        '(uuid "g1") (layer "Edge.Cuts") '
        f'{full} (render_cache 42 0)))'))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "\u200b" '
        '(start 0 0) (end 10 10) '
        '(uuid "g1") (layer "Edge.Cuts") '
        f'{full} {rc}))'))
    assert board.board_edge_unknown_count == 1


def test_zb_footprint_model_path_segment_leading_single_quote():
    # Round ZB：footprint model 路径段
    # 首单引号形态（引号式段首）完整
    # 性披露复核。合成探针证明真洞并
    # 修复：段首单引号（'a.step、
    # dir/'a/b.step、'model.step）此
    # 前零计数静默（YN 只 pin 裸 $ 账
    # 计 $'...'、ZA 只扩段首右方括
    # 号）；现并入段首字符合并账逐段
    # 计一（多单引号仍一、两段段首
    # 共二），段内/全角引号合法，段
    # 首空格/连字符后单引号只入既有
    # 段首账不双计，段首竖线后单引
    # 号只入非法字符账、单引号后竖
    # 线两账叠加共二（防双计口径同
    # YZ/ZA）。与盘符/变量邻接/扩展
    # 名/混合分隔符/%VAR%/glob 字符
    # 类/段内 !! 逐项叠加，ANSI-C 引
    # 号 $'...' 仍只入裸 $ 账，重复
    # model 逐个判。只入披露账、非
    # finding。既有期望二处更新：YN
    # 合法表 'a.step/''a.step 原零
    # 计、现计一移出合法表。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_lq = chr(0x2018)
    _fw_rq = chr(0x2019)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内单引号/全角引号字面合
            # 法对照不计数；ANSI-C 引号
            # 段首为 $、只入裸 $ 账一
            # （YN 口径不变、不双计）。
            ("a'b.step", 0),
            ("a''b.step", 0),
            ("a'.step", 0),
            (_fw_lq + "a.step", 0),
            ("a" + _fw_rq + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            ("$'a'.step", 1),
            ("$'dir'/a.step", 1),
            # 段首单引号逐段计一：引号
            # 式/目录段/两段段首共二，
            # 多单引号仍一（段首合并账
            # 口径），扩展名非白名单/无
            # 扩展名另计一叠加（第二项
            # 为扩展名账）。
            ("'a.step", 1),
            ("dir/'a/b.step", 1),
            ("'model.step", 1),
            ("''model.step", 1),
            ("''a.step", 1),
            ("'.step", 1),
            ("dir/'a/'b.step", 2),
            ("'a'b.step", 1),
            ("'a'.step", 1),
            ("'a.xyz", 2),
            ("'a", 2),
            # 段首空格/连字符后单引号只
            # 入既有段首账不双计；路径
            # 首空白与 strip 后段首单引
            # 号两账叠加共二。
            ("dir/ 'a.step", 1),
            ("-'a.step", 1),
            (" 'a.step", 2),
            # 段首竖线防双计：竖线后单
            # 引号只入 XS 非法字符账
            # 一，单引号后竖线段首一与
            # 非法字符一共二。
            ("|'a.step", 1),
            ("'|a.step", 2),
            # glob 字符类逐类计：段首单
            # 引号后字符类两账共二、字
            # 符类后段内单引号只计字符
            # 类一；段内 !! 与段首单引
            # 号叠加共二，段首 !! 连串
            # 只入段首账一。
            ("'a[bc].step", 2),
            ("[abc]'a.step", 1),
            ("'a!!b.step", 2),
            ("!!'a.step", 1),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/'a.step", 2),
            ("'${FOO}.step", 2),
            ("${FOO}'a.step", 1),
            (f"dir/'a{_bs}b.step", 2),
            ("'%FOO%.step", 3),
            ("https://'a.step", 2),
            ("//server/share/'a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首单引号
    # 一与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "{esc(chr(39) + "a.step")}" '
        f'{full}) '
        f'(model "{esc("dir/" + chr(39) + "b.step")}" '
        f'{full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_zb_board_edge_annotation_repeat_hide():
    # Round ZB：板框标注重复 hide 节
    # 点内部完整性披露复核。合成探针
    # 复核结论：现行口径无静默洞，本
    # 轮为 sound pin 锁定。gr_text
    # effects 内 hide 与直挂 hide 重
    # 复第二起逐个计一入
    # board_edge_unknown_count，内部
    # 照核叠加（重复合法一、三重复
    # 二、重复畸形值/多余 token 共
    # 二、重复裸 hide 合法只计重复
    # 一）；单畸形一、裸 hide 零计、
    # effects 缺 hide 必备性一对照，
    # 直挂 hide 不抵 effects 必备性
    # （直挂一加缺失一共二、直挂重复
    # 共三口径见下探针表）。跨
    # fp_text/fp_text_box/gr_text_box/
    # dimension 嵌套与直挂同账，
    # footprint property effects 内重
    # 复入 footprint 账、直挂重复逐
    # 个计一，非 Edge.Cuts 重复不计
    # 数不计条数。对照 YI 重复
    # stroke 曾整段静默真洞，重复
    # hide 面已计、无代码改动，pin
    # 防重复判定漂移。既有期望无更
    # 新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    rc = '(render_cache "T" 0)'

    def gr(inner, direct="",
           layer='(layer "Edge.Cuts")'):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) '
            f'(uuid "g1") {layer} {direct} '
            f'(effects {font} (justify left) '
            f'{inner}) {rc}))')

    for inner, direct, want in (
            ("(hide no)", "", 0),
            ("(hide)", "", 0),
            ("(hide no) (hide no)", "", 1),
            ("(hide no) (hide no) (hide no)",
             "", 2),
            ("(hide no) (hide bogus)", "", 2),
            ("(hide no) (hide yes extra)",
             "", 2),
            ("(hide no) (hide)", "", 1),
            ("(hide bogus)", "", 1),
            ("(hide yes extra)", "", 1),
            ("", "", 1),
            # 直挂 hide 重复同口径；直挂
            # 在场不抵 effects 缺 hide 必
            # 备性一。
            ("(hide no)", "(hide no)", 0),
            ("(hide no)",
             "(hide no) (hide no)", 1),
            ("(hide no)",
             "(hide no) (hide no) (hide no)",
             2),
            ("(hide no)",
             "(hide no) (hide bogus)", 2),
            ("(hide no)",
             "(hide no) (hide yes extra)", 2),
            ("", "(hide no)", 1),
            ("", "(hide no) (hide no)", 2)):
        board, scan = _vw_parse(
            gr(inner, direct=direct))
        assert board.board_edge_unknown_count \
            == want, (inner, direct)
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, (inner, direct)
    # 非 Edge.Cuts effects 内/直挂重复
    # 不计数、不计条数。
    board, _scan = _vw_parse(gr(
        "(hide no) (hide no)",
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    board, _scan = _vw_parse(gr(
        "(hide no)",
        direct="(hide no) (hide no)",
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    eff_rep = (f'(effects {font} '
               '(justify left) (hide no) '
               '(hide bogus))')
    eff_ok = (f'(effects {font} '
              '(justify left) (hide no))')
    # fp_text effects 内重复畸形叠加
    # 共二、直挂重复畸形共二；
    # fp_text_box 直挂重复计一。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{eff_rep} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        '(hide no) (hide bogus) '
        f'{eff_ok} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        '(layer "Edge.Cuts") '
        '(hide no) (hide no) '
        f'{eff_ok} {rc})'))
    assert board.board_edge_unknown_count == 1
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂重复畸形叠加共
    # 二。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        '(hide no) (hide bogus) '
        f'{eff_ok} {rc}))'))
    assert board.board_edge_unknown_count == 2
    # dimension 嵌套 gr_text effects
    # 内重复同口径；dimension 直挂
    # hide 合法零计、直挂重复计一、
    # 直挂重复畸形共二。
    def dim(nested_eff, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            '(uuid "t1") '
            '(layer "Edge.Cuts") '
            f'{nested_eff} {rc})))')

    board, _scan = _vw_parse(dim(eff_rep))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        eff_ok, direct="(hide no)"))
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(dim(
        eff_ok,
        direct="(hide no) (hide no)"))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        eff_ok,
        direct="(hide no) (hide bogus)"))
    assert board.board_edge_unknown_count == 2
    # footprint property effects 内重
    # 复畸形入 footprint 账共二、直
    # 挂合法零计、直挂重复计一，板
    # 框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{eff_rep})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'(hide no) {eff_ok})'))
    assert board.footprint_unknown_count == 0
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'(hide no) (hide no) {eff_ok})'))
    assert board.footprint_unknown_count == 1
    assert board.board_edge_unknown_count == 0


def test_zc_footprint_model_path_segment_leading_close_brace():
    # Round ZC：footprint model 路径段
    # 首右花括号形态（花括号闭合式段
    # 首）完整性披露复核。合成探针证
    # 明真洞并修复：段首右花括号
    # （}a.step、dir/}a/b.step、
    # }model.step）此前零计数静默
    # （ZB 只扩段首单引号、YK 花括
    # 号展开只逐组计展开组）；现并入
    # 段首字符合并账逐段计一（多右花
    # 括号仍一、两段段首共二），段
    # 内/全角右花括号合法，段首空
    # 格/连字符/单引号后右花括号只
    # 入既有段首账不双计，段首竖线后
    # 右花括号只入非法字符账、右花括
    # 号后竖线两账叠加共二（防双计口
    # 径同 YZ/ZA/ZB）。与盘符/变量邻
    # 接/扩展名/混合分隔符/%VAR%/
    # glob 字符类/段内 !!/花括号展开
    # 组逐项叠加，展开组与 ${FOO} 变
    # 量段首非 } 不入本账，重复
    # model 逐个判。只入披露账、非
    # finding。既有期望一处更新：YB
    # }${FOO}/a.step 原只计变量前邻
    # 接一、现段首账叠加共二（YK 合
    # 法表 model}.step 为段内右花括
    # 号、口径不变）。
    def fp(model):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {model} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    full = ('(offset (xyz 0 0 0)) '
            '(scale (xyz 1 1 1)) '
            '(rotate (xyz 0 0 0)) '
            '(hide no) (opacity 1)')
    _bs = chr(92)
    _dq = chr(34)
    _fw_rb = chr(0xFF5D)

    def esc(raw):
        return raw.replace(
            _bs, _bs * 2).replace(
            _dq, _bs + _dq)

    for raw, want in (
            ("a.step", 0),
            ("${FOO}/a.step", 0),
            # 段内右花括号/全角右花括号
            # 字面合法对照不计数；展开组
            # 后段内右花括号只计展开组
            # 一（见非零表）。
            ("a}b.step", 0),
            ("a}}.step", 0),
            ("model}.step", 0),
            (_fw_rb + "a.step", 0),
            ("a" + _fw_rb + "b.step", 0)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert "footprint_unknown_count" \
            not in scan, raw
    for raw, want in (
            # 展开组段首为 { 只计展开
            # 一；变量闭合花括号段内合
            # 法、变量后邻接只计邻接一。
            ("{a,b}.step", 1),
            ("{a,b}}c.step", 1),
            ("${FOO}}a.step", 1),
            # 段首右花括号逐段计一：闭
            # 合式/目录段/两段段首共
            # 二，多右花括号仍一（段首
            # 合并账口径），扩展名非白
            # 名单/无扩展名另计一叠加
            # （第二项为扩展名账）。
            ("}a.step", 1),
            ("dir/}a/b.step", 1),
            ("}model.step", 1),
            ("}}model.step", 1),
            ("}.step", 1),
            ("dir/}a/}b.step", 2),
            ("}a.xyz", 2),
            ("}a", 2),
            # 段首空格/连字符/单引号后
            # 右花括号只入既有段首账不
            # 双计；路径首空白与 strip
            # 后段首右花括号两账叠加共
            # 二；右花括号后单引号只入
            # 段首账一。
            ("dir/ }a.step", 1),
            ("-}a.step", 1),
            ("'}a.step", 1),
            (" }a.step", 2),
            ("}'a.step", 1),
            # 段首竖线防双计：竖线后右
            # 花括号只入 XS 非法字符账
            # 一，右花括号后竖线段首一
            # 与非法字符一共二。
            ("|}a.step", 1),
            ("}|a.step", 2),
            # glob 字符类逐类计：段首右
            # 花括号后字符类两账共二、
            # 字符类后段内右花括号只计
            # 字符类一；段内 !! 与段首
            # 右花括号叠加共二，段首
            # !! 连串只入段首账一；花括
            # 号展开组与段首右花括号叠
            # 加共二。
            ("}a[bc].step", 2),
            ("[abc]}a.step", 1),
            ("}a!!b.step", 2),
            ("!!}a.step", 1),
            ("}a{b,c}.step", 2),
            # 与既有各账逐项叠加：盘
            # 符/变量邻接/混合分隔符/
            # %VAR% 本体与前邻接。
            ("C:/}a.step", 2),
            ("}${FOO}.step", 2),
            (f"dir/}}a{_bs}b.step", 2),
            ("}%FOO%.step", 3),
            ("https://}a.step", 2),
            ("//server/share/}a.step", 3)):
        board, scan = _vw_parse(
            fp(f'(model "{esc(raw)}" {full})'))
        assert len(board.pads) == 1, raw
        assert board.footprint_unknown_count \
            == want, raw
        assert scan["footprint_unknown_count"] \
            == want, raw
    # 重复 model 逐个判（段首右花括
    # 号一与目录段段首一共二）。
    board, scan = _vw_parse(fp(
        f'(model "}}a.step" {full}) '
        f'(model "dir/}}b.step" {full})'))
    assert len(board.pads) == 1
    assert board.footprint_unknown_count == 2
    assert scan["footprint_unknown_count"] == 2


def test_zc_board_edge_annotation_repeat_justify():
    # Round ZC：板框标注重复 justify
    # 节点内部完整性披露复核。合成探
    # 针复核结论：现行口径无静默洞，
    # 本轮为 sound pin 锁定。gr_text
    # effects 内 justify 重复第二起逐
    # 个计一入 board_edge_unknown_
    # count，内部照核叠加（重复合法
    # 一、三重复二、重复畸形值/多余
    # token/空 justify/嵌套 token 共
    # 二、重复 mirror/双轴合法只计重
    # 复一）；单畸形一、空 justify
    # 一、effects 缺 justify 必备性一
    # 对照。直挂 justify 非 effects
    # 槽位、逐个计一入同账且不深核
    # 内部（直挂合法/畸形同计一、直
    # 挂重复共二），直挂在场不抵
    # effects 缺 justify 必备性（缺失
    # 一加直挂一共二、缺失加直挂重复
    # 共三）。跨 fp_text/fp_text_box/
    # gr_text_box/dimension 嵌套与直
    # 挂同账，footprint property
    # effects 内重复畸形入 footprint
    # 账共二、直挂逐个计一，非
    # Edge.Cuts 重复不计数不计条
    # 数。对照 YI 重复 stroke 曾整段
    # 静默真洞，重复 justify 面已
    # 计、无代码改动，pin 防重复判定
    # 漂移。既有期望无更新。
    font = ('(font (face "KiCad Font") '
            '(size 1 1) (thickness 0.15) '
            '(bold no) (italic no) '
            '(line_spacing 1.0) '
            '(color 0 0 0 255))')
    rc = '(render_cache "T" 0)'

    def gr(inner, direct="",
           layer='(layer "Edge.Cuts")'):
        return _VW_HEAD + (
            f'(gr_text "T" (at 0 0) '
            f'(uuid "g1") {layer} {direct} '
            f'(effects {font} {inner} '
            f'(hide no)) {rc}))')

    for inner, direct, want in (
            ("(justify left)", "", 0),
            ("(justify left) (justify left)",
             "", 1),
            ("(justify left) (justify left) "
             "(justify left)", "", 2),
            ("(justify left) (justify bogus)",
             "", 2),
            ("(justify left) "
             "(justify left left)", "", 2),
            ("(justify left) (justify)",
             "", 2),
            ("(justify left) "
             "(justify (left))", "", 2),
            ("(justify left) (justify mirror)",
             "", 1),
            ("(justify mirror) (justify left)",
             "", 1),
            ("(justify left top) "
             "(justify right bottom)", "", 1),
            ("(justify bogus)", "", 1),
            ("(justify left left)", "", 1),
            ("(justify)", "", 1),
            ("", "", 1),
            # 直挂 justify 逐个计一不深
            # 核内部；直挂在场不抵
            # effects 缺 justify 必备性
            # 一。
            ("(justify left)",
             "(justify left)", 1),
            ("(justify left)",
             "(justify bogus)", 1),
            ("(justify left)",
             "(justify left) (justify left)",
             2),
            ("", "(justify left)", 2),
            ("",
             "(justify left) (justify left)",
             3)):
        board, scan = _vw_parse(
            gr(inner, direct=direct))
        assert board.board_edge_unknown_count \
            == want, (inner, direct)
        assert board.board_edge_text_count == 1
        if want:
            assert scan[
                "board_edge_unknown_count"] == want
        else:
            assert "board_edge_unknown_count" \
                not in scan, (inner, direct)
    # 非 Edge.Cuts effects 内/直挂重复
    # 不计数、不计条数。
    board, _scan = _vw_parse(gr(
        "(justify left) (justify left)",
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0
    board, _scan = _vw_parse(gr(
        "(justify left)",
        direct="(justify left) (justify left)",
        layer='(layer "F.SilkS")'))
    assert board.board_edge_unknown_count == 0
    assert board.board_edge_text_count == 0

    def wrap(inner):
        return _VW_HEAD + (
            '(footprint "R" (layer "F.Cu") '
            f'(at 0 0) {inner} '
            '(pad "1" smd rect (at 0 0) '
            '(size 1 1) (layers "F.Cu") '
            '(net 1 "GND"))))')

    eff_rep = (f'(effects {font} '
               '(justify left) '
               '(justify bogus) (hide no))')
    eff_ok = (f'(effects {font} '
              '(justify left) (hide no))')
    # fp_text effects 内重复畸形叠加
    # 共二、直挂重复畸形共二；
    # fp_text_box 直挂重复共二。
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        f'{eff_rep} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text reference "R1" '
        '(at 0 0) (uuid "f1") '
        '(layer "Edge.Cuts") '
        '(justify left) (justify bogus) '
        f'{eff_ok} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(fp_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "f1") '
        '(layer "Edge.Cuts") '
        '(justify left) (justify left) '
        f'{eff_ok} {rc})'))
    assert board.board_edge_unknown_count == 2
    assert board.footprint_unknown_count == 0
    # gr_text_box 直挂重复畸形共二。
    board, _scan = _vw_parse(_VW_HEAD + (
        '(gr_text_box "T" (start 0 0) '
        '(end 10 10) (uuid "g1") '
        '(layer "Edge.Cuts") '
        '(justify left) (justify bogus) '
        f'{eff_ok} {rc}))'))
    assert board.board_edge_unknown_count == 2
    # dimension 嵌套 gr_text effects
    # 内重复同口径；dimension 直挂
    # justify 逐个计一、直挂重复共
    # 二、直挂重复畸形不深核共二。
    def dim(nested_eff, direct=""):
        return _VW_HEAD + (
            '(dimension (type aligned) '
            '(layer "Edge.Cuts") '
            '(uuid "d1") '
            f'{direct} '
            '(pts (xy 0 0) (xy 10 0)) '
            '(height 5) '
            '(format (prefix "") (suffix "") '
            '(units 2) (units_format 1) '
            '(precision 2) '
            '(suppress_zeroes yes)) '
            '(style (thickness 0.1) '
            '(arrow_length 1) '
            '(arrow_direction inward) '
            '(text_position_mode 0) '
            '(keep_text_aligned yes) '
            '(extension_height 0.5) '
            '(extension_offset 0.5)) '
            '(gr_text "10" (at 5 5) '
            '(uuid "t1") '
            '(layer "Edge.Cuts") '
            f'{nested_eff} {rc})))')

    board, _scan = _vw_parse(dim(eff_rep))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        eff_ok, direct="(justify left)"))
    assert board.board_edge_unknown_count == 1
    board, _scan = _vw_parse(dim(
        eff_ok,
        direct="(justify left) (justify left)"))
    assert board.board_edge_unknown_count == 2
    board, _scan = _vw_parse(dim(
        eff_ok,
        direct="(justify left) "
               "(justify bogus)"))
    assert board.board_edge_unknown_count == 2
    # footprint property effects 内重
    # 复畸形入 footprint 账共二、直
    # 挂逐个计一、直挂重复共二，板
    # 框账不计。
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'{eff_rep})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        f'(justify left) {eff_ok})'))
    assert board.footprint_unknown_count == 1
    assert board.board_edge_unknown_count == 0
    board, _scan = _vw_parse(wrap(
        '(property "Reference" "R1" '
        '(at 0 0) (uuid "p1") '
        '(layer "F.SilkS") '
        '(justify left) (justify left) '
        f'{eff_ok})'))
    assert board.footprint_unknown_count == 2
    assert board.board_edge_unknown_count == 0


if __name__ == "__main__":
    _run_all()
