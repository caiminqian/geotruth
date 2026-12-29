"""检查④（生产包一致性对账）测试。

基线：tests/fixtures/production 是当前 PCB2 经 4.1.126 无头会话重新导出的真实
生产包；对账时应如实得到 BOM/PnP 位号一致、焊盘点一致、孔位置一致（零发现）。
变异：在临时副本中改 BOM 删除一行、挪 PnP 一个氛围位置、加一个假位号；三者
都必须被检出。本文件不修改 fixture 原件。

运行：python -m pytest tests/ -q（需已安装 pytest），或用仓库纯 python runner
逐个调用 test_* 函数。
"""

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check4 import (
    check_production, load_pcb, DEFAULT_TOLERANCE_MM,
    GerberLayer, _float, _is_copper_source_layer, _map_copper_layer,
    _parse_length_mm, _parse_source_pour_ring, _parse_source_arc_pour_probe,
    _is_number, _decode_axis, _pad_center, _pad_size, _pad_hole_size,
    _parse_step_repeat_params, parse_gerber, _layer_id, parse_bom,
    _parse_drill_text, _aperture_size_mm, parse_pick_and_place,
    _gerber_multi_ring_arc_region_metrics,
    _component_position, _line_endpoint, _match_designators,
    _designator_casefold_conflicts, _macro_aperture_bounds_mm,
)
from geotruth import cli
from geotruth.report_html import normalize_level


PRODUCTION = Path(__file__).parent / "fixtures" / "production"
PCB = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"


def _pack_copy() -> Path:
    pack = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "production"
    shutil.copytree(PRODUCTION, pack)
    return pack


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-16")


def _write_text(path: Path, text: str) -> None:
    path.write_bytes((text + "\r\n").encode("utf-16"))


def _mutate_bom_deleting(pack: Path, designator: str) -> None:
    path = pack / "BOM_cli-demo.csv"
    lines = _read_text(path).splitlines()
    new_lines = []
    removed = 0
    for line in lines:
        fields = line.split("\t")
        if len(fields) >= 4 and fields[3] == designator:
            removed += 1
            continue
        new_lines.append(line)
    assert removed == 1, f"应删除 {designator} 一行，实际 {removed}"
    _write_text(path, "\r\n".join(new_lines) + "\r\n")


def _mutate_bom_add_fake(pack: Path, designator: str) -> None:
    path = pack / "BOM_cli-demo.csv"
    lines = _read_text(path).splitlines()
    header = lines[0].split("\t")
    row = [""] * len(header)
    row[0] = "99"
    row[1] = "1"
    row[2] = "FAKE"
    row[3] = designator
    row[4] = "FAKE-FP"
    lines.append("\t".join(row))
    _write_text(path, "\r\n".join(lines) + "\r\n")


def _mutate_pnp_deleting(pack: Path, designator: str) -> str:
    path = pack / "PickAndPlace_cli-demo.csv"
    lines = _read_text(path).splitlines()
    removed = None
    kept = []
    for line in lines:
        if line.lstrip().startswith(f'"{designator}"'):
            assert removed is None, f"{designator} 行数应为 1"
            removed = line
            continue
        kept.append(line)
    assert removed is not None, f"应删除 {designator} 一行"
    _write_text(path, "\r\n".join(kept) + "\r\n")
    return removed


def _mutate_pnp_position(pack: Path, designator: str, new_x: str) -> None:
    path = pack / "PickAndPlace_cli-demo.csv"
    text = _read_text(path)
    lines = text.splitlines()
    header = lines[0].split("\t")
    x_index = header.index("Mid X")
    hit = 0
    changed = False
    for index, line in enumerate(lines):
        if not line.lstrip().startswith(f'"{designator}"'):
            continue
        fields = line.split("\t")
        fields[x_index] = new_x
        lines[index] = "\t".join(fields)
        hit += 1
        changed = True
    assert hit == 1, f"{designator} 行数应为 1，实际 {hit}"
    assert changed
    _write_text(path, "\r\n".join(lines) + "\r\n")


def _mutate_pnp_add_fake(pack: Path, designator: str) -> None:
    path = pack / "PickAndPlace_cli-demo.csv"
    lines = _read_text(path).splitlines()
    header = lines[0].split("\t")
    row = [""] * len(header)
    row[0] = designator
    row[1] = "FAKE-0603"
    row[2] = "FAKE-FP"
    row[3] = "1.0mm"
    row[4] = "-5.828mm"
    lines.append("\t".join(row))
    _write_text(path, "\r\n".join(lines) + "\r\n")


def _kinds(result: dict) -> list[str]:
    return [finding["kind"] for finding in result["findings"]]


def _rewrite_zip_member(pack: Path, member: str, transform) -> None:
    archive_path = pack / "Gerber_cli-demo.zip"
    with zipfile.ZipFile(archive_path) as source:
        entries = [(info, source.read(info.filename)) for info in source.infolist()]
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as target:
        for info, data in entries:
            if info.filename == member:
                data = transform(data.decode("latin-1")).encode("latin-1")
            target.writestr(info, data)


def _expected_baseline_result() -> dict:
    return {'production_dir': str(PRODUCTION),
     'source_pcb': str(PCB),
     'tolerance_mm': 0.01,
     'package': {'gerber': {'archive': str(PRODUCTION / "Gerber_cli-demo.zip"),
                            'top_layer_file': 'Gerber_cli-demo.zip::Gerber_TopLayer.GTL',
                            'copper_files': ['Gerber_TopLayer.GTL',
                                             'Gerber_BottomLayer.GBL']},
                 'bom': {'path': str(PRODUCTION / "BOM_cli-demo.csv"),
                         'encoding': 'utf-16',
                         'delimiter': '\t',
                         'columns': ['No.',
                                     'Quantity',
                                     'Comment',
                                     'Designator',
                                     'Footprint',
                                     'Value',
                                     'Manufacturer Part',
                                     'Manufacturer',
                                     'Supplier Part',
                                     'Supplier'],
                         'row_count': 2,
                         'designators': ['D1', 'R1']},
                 'pick_and_place': {'path': str(PRODUCTION / "PickAndPlace_cli-demo.csv"),
                                    'encoding': 'utf-16',
                                    'delimiter': '\t',
                                    'columns': ['Designator',
                                                'Device',
                                                'Footprint',
                                                'Mid X',
                                                'Mid Y',
                                                'Ref X',
                                                'Ref Y',
                                                'Pad X',
                                                'Pad Y',
                                                'Pins',
                                                'Layer',
                                                'Rotation',
                                                'SMD',
                                                'Comment',
                                                'Value',
                                                'Type',
                                                'Supplier',
                                                'Datasheet'],
                                    'row_count': 2,
                                    'designators': ['D1', 'R1'],
                                    'positions_mm': {'D1': [5.25, -5.828],
                                                     'R1': [1.461, -5.828]}},
                 'drill': {'files': ['Drill_PTH_Through.DRL', 'Drill_PTH_Through_Via.DRL'],
                           'holes': [{'x_mm': 5.08,
                                      'y_mm': -4.699,
                                      'diameter_mm': 0.508}]}},
     'source': {'file': str(PCB),
                'designators': ['D1', 'R1'],
                'components': [{'designator': 'D1',
                                'x_mm': 5.24957,
                                'y_mm': -5.828015,
                                'pad_count': 2},
                               {'designator': 'R1',
                                'x_mm': 1.461287,
                                'y_mm': -5.828015,
                                'pad_count': 2}],
                'pad_count': 4,
                'hole_count': 1},
     'top_layer': {'available': True,
                   'file': 'Gerber_cli-demo.zip::Gerber_TopLayer.GTL',
                   'units': 'mm',
                   'decimal_places': 5,
                   'apertures': {'10': {'shape': 'R', 'raw': '0.8X0.8'},
                                 '11': {'shape': 'R', 'raw': '0.80648X0.86401'},
                                 '12': {'shape': 'C', 'raw': '1.016'},
                                 '13': {'shape': 'C', 'raw': '0.254'},
                                 '14': {'shape': 'C', 'raw': '0.0968'}},
                   'pad_section_present': True,
                   'counts': {'pad_strokes': 2,
                              'pad_endpoints': 4,
                              'via_points': 1,
                              'track_segments': 9},
                   'bbox_mm': [0.254, -6.604, 6.35, -4.699]},
     'copper_layers': [{'file': 'Gerber_cli-demo.zip::Gerber_TopLayer.GTL',
                        'member': 'Gerber_TopLayer.GTL',
                        'gerber_layer_name': 'TopLayer',
                        'mapped': True,
                        'source_layer_id': '1',
                        'source_layer_type': 'TOP',
                        'source_layer_name': 'Top Layer',
                        'mapping_evidence': "gerber G04 Layer 'TopLayer' == source "
                                            "LAYER[1].layerName 'Top Layer'",
                        'unmapped_reason': None,
                        'counts': {'pad_strokes': 2,
                                   'pad_endpoints': 4,
                                   'via_points': 1,
                                   'track_segments': 9},
                        'bbox_mm': [0.254, -6.604, 6.35, -4.699],
                        'pad_comparison': {'method': 'pad-stroke-endpoints',
                                           'layer': 'TOP:Top Layer',
                                           'pad_endpoint_count': 4,
                                           'source_pad_count': 4,
                                           'status': 'matched',
                                           'candidate_count': 4,
                                           'missing_count': 0,
                                           'extra_count': 0,
                                           'note': '未比较 pad 外形：当前导出器把两焊脚 SMD 的 Pad '
                                                   '写成一条开放连线，端点才对应焊盘中心；闭合 pad 外形的其他导出格式不在 '
                                                   'v1 验证范围。'}},
                       {'file': 'Gerber_cli-demo.zip::Gerber_BottomLayer.GBL',
                        'member': 'Gerber_BottomLayer.GBL',
                        'gerber_layer_name': 'BottomLayer',
                        'mapped': True,
                        'source_layer_id': '2',
                        'source_layer_type': 'BOTTOM',
                        'source_layer_name': 'Bottom Layer',
                        'mapping_evidence': "gerber G04 Layer 'BottomLayer' == source "
                                            "LAYER[2].layerName 'Bottom Layer'",
                        'unmapped_reason': None,
                        'counts': {'pad_strokes': 0,
                                   'pad_endpoints': 0,
                                   'via_points': 1,
                                   'track_segments': 0},
                        'bbox_mm': [5.08, -4.699, 5.08, -4.699],
                        'pad_comparison': {'method': 'pad-stroke-endpoints',
                                           'layer': 'BOTTOM:Bottom Layer',
                                           'pad_endpoint_count': 0,
                                           'source_pad_count': 0,
                                           'candidate_count': 0,
                                           'missing_count': 0,
                                           'extra_count': 0,
                                           'status': 'no-source-pads',
                                           'reason': 'no source pads on this copper '
                                                     'layer'}}],
     'pad_comparison': {'method': 'pad-stroke-endpoints',
                        'layer': 'TOP:Top Layer',
                        'pad_endpoint_count': 4,
                        'source_pad_count': 4,
                        'status': 'matched',
                        'candidate_count': 4,
                        'missing_count': 0,
                        'extra_count': 0,
                        'note': '未比较 pad 外形：当前导出器把两焊脚 SMD 的 Pad 写成一条开放连线，端点才对应焊盘中心；闭合 pad '
                                '外形的其他导出格式不在 v1 验证范围。'},
     'coverage': {'bom': 'by Designator set',
                  'pick_and_place': 'by Designator set + Mid X/Mid Y',
                  'gerber_top_copper': 'line primitives',
                  'gerber_copper_layers': '2 copper layer(s) parsed: '
                                          'TopLayer(Gerber_TopLayer.GTL), '
                                          'BottomLayer(Gerber_BottomLayer.GBL)',
                  'gerber_pad_geometry': 'stroke endpoints as pad centres per mapped '
                                         'copper layer',
                  'drill': 'Excellon holes',
                  'tolerance_mm': 0.01},
     'not_covered': ['Gerber 的 G02/G03 圆弧没有按曲线重建',
                     'Gerber 的 FILL/POUR/SOLID_REGION/多环铜网没有折成独立长条',
                     '异形焊盘槽孔、倒角、异形 pad 外形没有按 pad outline 逐轮廓比较',
                     '丝印、钢网、Paste/Mask 开口不参与几何对账',
                     'Gerber 不含网络名；本检查不做 DRC 同网/异网判定',
                     '坐标文件只用 Mid X/Mid Y；Ref/Pad/分飞机位字段不参与位置校核',
                     '钻孔只按坐标匹配，不把某一孔强行映射到具体器件/焊盘'],
     'summary': {'total_findings': 0,
                 'bom_device_missing': 0,
                 'bom_device_extra': 0,
                 'pickplace_device_missing': 0,
                 'pickplace_device_extra': 0,
                 'pickplace_position_deviation': 0,
                 'gerber_pad_missing': 0,
                 'gerber_pad_extra': 0,
                 'drill_hole_missing': 0,
                 'drill_hole_extra': 0},
     'findings': []}


def test_baseline_reports_consistent_package():
    result = check_production(PRODUCTION, PCB)
    assert result == _expected_baseline_result()
    assert result["findings"] == [], result["findings"]
    assert result["summary"] == {
        "total_findings": 0,
        "bom_device_missing": 0,
        "bom_device_extra": 0,
        "pickplace_device_missing": 0,
        "pickplace_device_extra": 0,
        "pickplace_position_deviation": 0,
        "gerber_pad_missing": 0,
        "gerber_pad_extra": 0,
        "drill_hole_missing": 0,
        "drill_hole_extra": 0,
    }
    assert result["summary"]["total_findings"] == 0
    assert result["top_layer"]["counts"]["pad_endpoints"] == 4
    assert result["source"]["pad_count"] == 4
    assert result["top_layer"]["counts"]["via_points"] == 1
    assert result["package"]["drill"]["holes"][0]["diameter_mm"] == 0.508
    assert result["package"]["gerber"]["copper_files"] == [
        "Gerber_TopLayer.GTL",
        "Gerber_BottomLayer.GBL",
    ]
    copper = {layer["member"]: layer for layer in result["copper_layers"]}
    assert result["copper_layers"] == [
        {
            "bbox_mm": [0.254, -6.604, 6.35, -4.699],
            "counts": {
                "pad_endpoints": 4,
                "pad_strokes": 2,
                "track_segments": 9,
                "via_points": 1,
            },
            "file": "Gerber_cli-demo.zip::Gerber_TopLayer.GTL",
            "gerber_layer_name": "TopLayer",
            "mapped": True,
            "mapping_evidence": (
                "gerber G04 Layer 'TopLayer' == source LAYER[1].layerName 'Top Layer'"
            ),
            "member": "Gerber_TopLayer.GTL",
            "pad_comparison": {
                "candidate_count": 4,
                "extra_count": 0,
                "layer": "TOP:Top Layer",
                "method": "pad-stroke-endpoints",
                "missing_count": 0,
                "note": (
                    "未比较 pad 外形：当前导出器把两焊脚 SMD 的 Pad 写成一条开放连线，"
                    "端点才对应焊盘中心；闭合 pad 外形的其他导出格式不在 v1 验证范围。"
                ),
                "pad_endpoint_count": 4,
                "source_pad_count": 4,
                "status": "matched",
            },
            "source_layer_id": "1",
            "source_layer_name": "Top Layer",
            "source_layer_type": "TOP",
            "unmapped_reason": None,
        },
        {
            "bbox_mm": [5.08, -4.699, 5.08, -4.699],
            "counts": {
                "pad_endpoints": 0,
                "pad_strokes": 0,
                "track_segments": 0,
                "via_points": 1,
            },
            "file": "Gerber_cli-demo.zip::Gerber_BottomLayer.GBL",
            "gerber_layer_name": "BottomLayer",
            "mapped": True,
            "mapping_evidence": (
                "gerber G04 Layer 'BottomLayer' == source LAYER[2].layerName 'Bottom Layer'"
            ),
            "member": "Gerber_BottomLayer.GBL",
            "pad_comparison": {
                "candidate_count": 0,
                "extra_count": 0,
                "layer": "BOTTOM:Bottom Layer",
                "method": "pad-stroke-endpoints",
                "missing_count": 0,
                "pad_endpoint_count": 0,
                "reason": "no source pads on this copper layer",
                "source_pad_count": 0,
                "status": "no-source-pads",
            },
            "source_layer_id": "2",
            "source_layer_name": "Bottom Layer",
            "source_layer_type": "BOTTOM",
            "unmapped_reason": None,
        },
    ]
    top_layer = copper["Gerber_TopLayer.GTL"]
    assert top_layer["mapped"] is True
    assert top_layer["source_layer_id"] == "1"
    assert top_layer["source_layer_name"] == "Top Layer"
    assert top_layer["mapping_evidence"] == (
        "gerber G04 Layer 'TopLayer' == source LAYER[1].layerName 'Top Layer'"
    ), top_layer["mapping_evidence"]
    assert top_layer["counts"] == {
        "pad_strokes": 2,
        "pad_endpoints": 4,
        "via_points": 1,
        "track_segments": 9,
    }
    assert top_layer["pad_comparison"]["status"] == "matched"
    assert top_layer["pad_comparison"]["source_pad_count"] == 4
    bottom_layer = copper["Gerber_BottomLayer.GBL"]
    assert bottom_layer["mapped"] is True
    assert bottom_layer["source_layer_id"] == "2"
    assert bottom_layer["source_layer_name"] == "Bottom Layer"
    assert bottom_layer["mapping_evidence"] == (
        "gerber G04 Layer 'BottomLayer' == source LAYER[2].layerName 'Bottom Layer'"
    ), bottom_layer["mapping_evidence"]
    assert bottom_layer["counts"] == {
        "pad_strokes": 0,
        "pad_endpoints": 0,
        "via_points": 1,
        "track_segments": 0,
    }
    assert bottom_layer["pad_comparison"]["status"] == "no-source-pads"
    assert bottom_layer["pad_comparison"]["source_pad_count"] == 0


def test_deleting_bom_line_reports_missing_device():
    pack = _pack_copy()
    try:
        _mutate_bom_deleting(pack, "R1")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "BOM_DEVICE_MISSING"]
        assert len(hits) == 1, result["findings"]
        assert hits[0]["detail"] == {"designator": "R1", "source": "pcb"}
        extras = [f for f in result["findings"] if f["kind"] == "BOM_DEVICE_EXTRA"]
        assert len(extras) == 0, result["findings"]
        expected_hit = {
            "detail": {"designator": "R1", "source": "pcb"},
            "kind": "BOM_DEVICE_MISSING",
            "message": "BOM 中没有源工程器件 R1 的位号",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [expected_hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 1,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_bom_device_missing_detail_exact_kind_and_fields():
    """专用回归：删 BOM 的 R1 行后 BOM_DEVICE_MISSING 的 kind/severity/detail/message 精确。"""
    pack = _pack_copy()
    try:
        _mutate_bom_deleting(pack, "R1")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "BOM_DEVICE_MISSING"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit["kind"] == "BOM_DEVICE_MISSING"
        serialized = hit
        assert "severity" not in serialized  # check4 与 check1 Finding 均无 severity 字段
        assert normalize_level(serialized) == "HARD"  # 默认 HARD 级别
        assert serialized["net"] is None
        assert serialized["x"] is None
        assert serialized["y"] is None
        assert serialized["detail"] == {"designator": "R1", "source": "pcb"}
        assert serialized["message"] == "BOM 中没有源工程器件 R1 的位号"
        assert hit == {
            "detail": {"designator": "R1", "source": "pcb"},
            "kind": "BOM_DEVICE_MISSING",
            "message": "BOM 中没有源工程器件 R1 的位号",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 1,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_bom_device_extra_detail_exact_kind_and_fields():
    """专用回归：BOM 增加假位号 U99 后 BOM_DEVICE_EXTRA 的 kind/severity/detail/message 精确。"""
    pack = _pack_copy()
    try:
        _mutate_bom_add_fake(pack, "U99")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "BOM_DEVICE_EXTRA"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit["kind"] == "BOM_DEVICE_EXTRA"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] is None
        assert hit["y"] is None
        assert hit["detail"] == {"designator": "U99", "source": "bom"}
        assert hit["message"] == "BOM 中有 U99，但源工程 PCB 没有该器件"
        assert hit == {
            "detail": {"designator": "U99", "source": "bom"},
            "kind": "BOM_DEVICE_EXTRA",
            "message": "BOM 中有 U99，但源工程 PCB 没有该器件",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 1,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_small_pick_place_deviation_is_reported():
    pack = _pack_copy()
    try:
        _mutate_pnp_position(pack, "D1", "5.75mm")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "PICKPLACE_POSITION_DEVIATION"]
        assert len(hits) == 1, result["findings"]
        assert hits[0]["detail"] == {
            "designator": "D1",
            "source_mm": [5.24957, -5.828015],
            "file_mm": [5.75, -5.828],
            "delta_x_mm": 0.50043,
            "delta_y_mm": 1.5e-05,
            "deviation_mm": 0.50043,
            "tolerance_mm": DEFAULT_TOLERANCE_MM,
        }
        expected_hit = {
            "detail": {
                "designator": "D1",
                "source_mm": [5.24957, -5.828015],
                "file_mm": [5.75, -5.828],
                "delta_x_mm": 0.50043,
                "delta_y_mm": 1.5e-05,
                "deviation_mm": 0.50043,
                "tolerance_mm": DEFAULT_TOLERANCE_MM,
            },
            "kind": "PICKPLACE_POSITION_DEVIATION",
            "message": (
                "坐标文件中 D1 的位置偏离源工程（5.250,-5.828 mm → 5.750,-5.828 mm）"
            ),
            "net": None,
            "x": 5.2495704,
            "y": -5.828014759999999,
        }
        assert result["findings"] == [expected_hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 1,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_pick_place_position_deviation_detail_exact_kind_and_fields():
    """专用回归：PnP D1 的 X 改为 5.75mm 后 PICKPLACE_POSITION_DEVIATION 的 kind/severity/detail/message 精确。"""
    pack = _pack_copy()
    try:
        _mutate_pnp_position(pack, "D1", "5.75mm")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "PICKPLACE_POSITION_DEVIATION"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit["kind"] == "PICKPLACE_POSITION_DEVIATION"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] == 5.2495704
        assert hit["y"] == -5.828014759999999
        assert hit["detail"] == {
            "designator": "D1",
            "source_mm": [5.24957, -5.828015],
            "file_mm": [5.75, -5.828],
            "delta_x_mm": 0.50043,
            "delta_y_mm": 1.5e-05,
            "deviation_mm": 0.50043,
            "tolerance_mm": DEFAULT_TOLERANCE_MM,
        }
        assert hit["message"] == (
            "坐标文件中 D1 的位置偏离源工程（5.250,-5.828 mm → 5.750,-5.828 mm）"
        )
        assert hit == {
            "detail": {
                "designator": "D1",
                "source_mm": [5.24957, -5.828015],
                "file_mm": [5.75, -5.828],
                "delta_x_mm": 0.50043,
                "delta_y_mm": 1.5e-05,
                "deviation_mm": 0.50043,
                "tolerance_mm": DEFAULT_TOLERANCE_MM,
            },
            "kind": "PICKPLACE_POSITION_DEVIATION",
            "message": (
                "坐标文件中 D1 的位置偏离源工程（5.250,-5.828 mm → 5.750,-5.828 mm）"
            ),
            "net": None,
            "x": 5.2495704,
            "y": -5.828014759999999,
        }
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 1,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_pick_place_device_missing_detail_exact_kind_and_fields():
    """专用回归：删 PnP 的 R1 行后 PICKPLACE_DEVICE_MISSING 的 kind/severity/detail/message 精确。"""
    pack = _pack_copy()
    try:
        _mutate_pnp_deleting(pack, "R1")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "PICKPLACE_DEVICE_MISSING"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit["kind"] == "PICKPLACE_DEVICE_MISSING"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] is None
        assert hit["y"] is None
        assert hit["detail"] == {"designator": "R1", "source": "pcb"}
        assert hit["message"] == "坐标文件中没有源工程器件 R1 的装配位置"
        assert hit == {
            "detail": {"designator": "R1", "source": "pcb"},
            "kind": "PICKPLACE_DEVICE_MISSING",
            "message": "坐标文件中没有源工程器件 R1 的装配位置",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 1,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_extra_pick_place_designator_is_reported():
    pack = _pack_copy()
    try:
        _mutate_pnp_add_fake(pack, "U99")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "PICKPLACE_DEVICE_EXTRA"]
        assert len(hits) == 1, result["findings"]
        assert hits[0]["detail"] == {"designator": "U99", "source": "pick_and_place"}
        missing = [f for f in result["findings"] if f["kind"] == "PICKPLACE_DEVICE_MISSING"]
        assert len(missing) == 0, result["findings"]
        expected_hit = {
            "detail": {"designator": "U99", "source": "pick_and_place"},
            "kind": "PICKPLACE_DEVICE_EXTRA",
            "message": "坐标文件中存在 U99，但源工程 PCB 没有该器件",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [expected_hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 1,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_pick_place_device_extra_detail_exact_kind_and_fields():
    """专用回归：PnP 增加假位号 U99 后 PICKPLACE_DEVICE_EXTRA 的 kind/severity/detail/message 精确。"""
    pack = _pack_copy()
    try:
        _mutate_pnp_add_fake(pack, "U99")
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "PICKPLACE_DEVICE_EXTRA"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit["kind"] == "PICKPLACE_DEVICE_EXTRA"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] is None
        assert hit["y"] is None
        assert hit["detail"] == {"designator": "U99", "source": "pick_and_place"}
        assert hit["message"] == "坐标文件中存在 U99，但源工程 PCB 没有该器件"
        assert hit == {
            "detail": {"designator": "U99", "source": "pick_and_place"},
            "kind": "PICKPLACE_DEVICE_EXTRA",
            "message": "坐标文件中存在 U99，但源工程 PCB 没有该器件",
            "net": None,
            "x": None,
            "y": None,
        }
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 1,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_shifted_top_pad_endpoint_in_copied_zip_is_reported():
    pack = _pack_copy()
    try:
        _rewrite_zip_member(
            pack,
            "Gerber_TopLayer.GTL",
            lambda text: text.replace("X449956Y-582807D03*", "X459956Y-582807D03*", 1),
        )
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "GERBER_PAD_MISSING"]
        extras = [f for f in result["findings"] if f["kind"] == "GERBER_PAD_EXTRA"]
        assert len(hits) == 1, result["findings"]
        assert hits[0]["detail"] == {
            "designator": "D1",
            "layer": "TOP:Top Layer",
            "match_mode": "pad-stroke-endpoints",
            "nearest_distance_mm": 0.100001,
            "nearest_gerber_endpoint_mm": [4.59956, -5.82807],
            "net": "GND",
            "pad": "2",
            "source_center_mm": [4.499559, -5.828066],
        }
        assert hits[0] == {
            "detail": {
                "designator": "D1",
                "layer": "TOP:Top Layer",
                "match_mode": "pad-stroke-endpoints",
                "nearest_distance_mm": 0.100001,
                "nearest_gerber_endpoint_mm": [4.59956, -5.82807],
                "net": "GND",
                "pad": "2",
                "source_center_mm": [4.499559, -5.828066],
            },
            "kind": "GERBER_PAD_MISSING",
            "message": "顶层 Gerber 缺少 D1 2 焊盘（源中心 4.500,-5.828 mm）",
            "net": "GND",
            "x": 4.499559199999999,
            "y": -5.82806556,
        }
        assert len(extras) == 1, result["findings"]
        assert extras[0] == {
            "detail": {
                "layer": "TOP:Top Layer",
                "match_mode": "pad-stroke-endpoints",
                "nearest_source_distance_mm": 0.100001,
                "point_mm": [4.59956, -5.82807],
                "source": "gerber",
            },
            "kind": "GERBER_PAD_EXTRA",
            "message": "顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（4.600,-5.828 mm）",
            "net": None,
            "x": 4.59956,
            "y": -5.82807,
        }
        assert result["summary"]["total_findings"] == 2
        assert result["findings"] == [extras[0], hits[0]]
        assert result["summary"] == {
            "total_findings": 2,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 1,
            "gerber_pad_extra": 1,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_bottom_copper_pad_stroke_is_checked_after_layer_mapping():
    pack = _pack_copy()
    try:
        def inject_bottom_pad(text: str) -> str:
            block = (
                "G04 Pad Start*\n"
                "G54D10*\n"
                "G01X100000Y0D03*\n"
                "G04 Pad End*\n\n"
            )
            marker = "G04 Via Start*"
            assert marker in text
            return text.replace(marker, block + marker, 1)

        _rewrite_zip_member(pack, "Gerber_BottomLayer.GBL", inject_bottom_pad)
        result = check_production(pack, PCB)
        extras = [f for f in result["findings"] if f["kind"] == "GERBER_PAD_EXTRA"]
        assert len(extras) == 1, result["findings"]
        assert extras[0]["detail"]["layer"] == "BOTTOM:Bottom Layer"
        assert extras[0] == {
            "detail": {
                "layer": "BOTTOM:Bottom Layer",
                "match_mode": "pad-stroke-endpoints",
                "nearest_source_distance_mm": float("inf"),
                "point_mm": [1.0, 0.0],
                "source": "gerber",
            },
            "kind": "GERBER_PAD_EXTRA",
            "message": "底层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,0.000 mm）",
            "net": None,
            "x": 1.0,
            "y": 0.0,
        }
        assert result["summary"]["total_findings"] == 1
        assert result["findings"] == [extras[0]]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 1,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def _extract_pack_copy() -> Path:
    pack = _pack_copy()
    archive = pack / "Gerber_cli-demo.zip"
    with zipfile.ZipFile(archive) as source:
        for name in source.namelist():
            if name.endswith("/"):
                continue
            (pack / name).write_bytes(source.read(name))
    archive.unlink()
    return pack


def test_directory_package_includes_bottom_copper_layer():
    pack = _extract_pack_copy()
    try:
        result = check_production(pack, PCB)
        assert result["findings"] == [], result["findings"]
        assert result["summary"] == {
            "total_findings": 0,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
        copper = {layer["member"]: layer for layer in result["copper_layers"]}
        # 目录包按排序后的文件名发现铜层，顺序与 zip 成员顺序相反。
        assert [layer["member"] for layer in result["copper_layers"]] == [
            "Gerber_BottomLayer.GBL",
            "Gerber_TopLayer.GTL",
        ]
        assert copper["Gerber_BottomLayer.GBL"]["mapped"] is True
        assert copper["Gerber_BottomLayer.GBL"]["source_layer_id"] == "2"
        assert result["package"]["gerber"]["copper_files"] == [
            "Gerber_BottomLayer.GBL",
            "Gerber_TopLayer.GTL",
        ]
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_top_pad_findings_are_not_duplicated():
    pack = _pack_copy()
    try:
        _rewrite_zip_member(
            pack,
            "Gerber_TopLayer.GTL",
            lambda text: text.replace("X449956Y-582807D03*", "X459956Y-582807D03*", 1),
        )
        result = check_production(pack, PCB)
        missing = [f for f in result["findings"] if f["kind"] == "GERBER_PAD_MISSING"]
        extras = [f for f in result["findings"] if f["kind"] == "GERBER_PAD_EXTRA"]
        assert len(missing) == 1, result["findings"]
        assert len(extras) == 1, result["findings"]
        assert missing[0] == {
            "detail": {
                "designator": "D1",
                "layer": "TOP:Top Layer",
                "match_mode": "pad-stroke-endpoints",
                "nearest_distance_mm": 0.100001,
                "nearest_gerber_endpoint_mm": [4.59956, -5.82807],
                "net": "GND",
                "pad": "2",
                "source_center_mm": [4.499559, -5.828066],
            },
            "kind": "GERBER_PAD_MISSING",
            "message": "顶层 Gerber 缺少 D1 2 焊盘（源中心 4.500,-5.828 mm）",
            "net": "GND",
            "x": 4.499559199999999,
            "y": -5.82806556,
        }
        assert extras[0] == {
            "detail": {
                "layer": "TOP:Top Layer",
                "match_mode": "pad-stroke-endpoints",
                "nearest_source_distance_mm": 0.100001,
                "point_mm": [4.59956, -5.82807],
                "source": "gerber",
            },
            "kind": "GERBER_PAD_EXTRA",
            "message": "顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（4.600,-5.828 mm）",
            "net": None,
            "x": 4.59956,
            "y": -5.82807,
        }
        assert result["summary"]["total_findings"] == 2
        assert result["findings"] == [extras[0], missing[0]]
        assert result["summary"] == {
            "total_findings": 2,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 1,
            "gerber_pad_extra": 1,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_gerber_pad_extra_exact_kind_severity_detail_and_message():
    """专用回归：顶层新增孤立 Pad stroke 端点后 GERBER_PAD_EXTRA 的字段精确。"""
    pack = _pack_copy()
    try:
        def inject_extra_top_pad(text: str) -> str:
            block = (
                "G04 Pad Start*\n"
                "G54D10*\n"
                "G01X100000Y-582807D03*\n"
                "G04 Pad End*\n\n"
            )
            marker = "G04 Via Start*"
            assert marker in text
            return text.replace(marker, block + marker, 1)

        _rewrite_zip_member(pack, "Gerber_TopLayer.GTL", inject_extra_top_pad)
        result = check_production(pack, PCB)
        extras = [f for f in result["findings"]
                  if f["kind"] == "GERBER_PAD_EXTRA"]
        assert len(extras) == 1, result["findings"]
        assert result["summary"]["total_findings"] == 1
        hit = extras[0]
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 1,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
        assert hit == {
            "detail": {
                "source": "gerber",
                "layer": "TOP:Top Layer",
                "point_mm": [1.0, -5.82807],
                "nearest_source_distance_mm": 0.292077,
                "match_mode": "pad-stroke-endpoints",
            },
            "kind": "GERBER_PAD_EXTRA",
            "message": "顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,-5.828 mm）",
            "net": None,
            "x": 1.0,
            "y": -5.82807,
        }
        assert hit["kind"] == "GERBER_PAD_EXTRA"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] == 1.0
        assert hit["y"] == -5.82807
        assert hit["detail"] == {
            "source": "gerber",
            "layer": "TOP:Top Layer",
            "point_mm": [1.0, -5.82807],
            "nearest_source_distance_mm": 0.292077,
            "match_mode": "pad-stroke-endpoints",
        }
        assert hit["message"] == (
            "顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,-5.828 mm）"
        )
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_zip_non_gerber_binary_members_are_ignored():
    pack = _pack_copy()
    try:
        archive_path = pack / "Gerber_cli-demo.zip"
        with zipfile.ZipFile(archive_path, "a", zipfile.ZIP_DEFLATED) as target:
            target.writestr("assets/logo.png", bytes(range(256)) * 4)
        result = check_production(pack, PCB)
        assert result["findings"] == [], result["findings"]
        assert result["summary"] == {
            "total_findings": 0,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
        assert result["package"]["gerber"]["copper_files"] == [
            "Gerber_TopLayer.GTL",
            "Gerber_BottomLayer.GBL",
        ]
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_deleted_drill_holes_reports_missing():
    pack = _pack_copy()
    try:
        def strip_holes(text: str) -> str:
            assert "X5.08Y-4.699" in text
            return text.replace("X5.08Y-4.699\n", "")

        _rewrite_zip_member(pack, "Drill_PTH_Through.DRL", strip_holes)
        _rewrite_zip_member(pack, "Drill_PTH_Through_Via.DRL", strip_holes)
        result = check_production(pack, PCB)
        missing = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_MISSING"]
        extras = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_EXTRA"]
        assert len(missing) == 1, result["findings"]
        assert result["findings"] == [
            {
                "detail": {
                    "designator": None,
                    "nearest_drill_distance_mm": None,
                    "pad": None,
                    "source_center_mm": [5.08, -4.699],
                },
                "kind": "DRILL_HOLE_MISSING",
                "message": "源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）",
                "net": None,
                "x": 5.08,
                "y": -4.699,
            }
        ], result["findings"]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 1,
            "drill_hole_extra": 0,
        }
        assert missing[0]["detail"]["source_center_mm"] == [5.08, -4.699]
        assert missing[0]["detail"]["nearest_drill_distance_mm"] is None
        assert extras == [], result["findings"]
        assert result["package"]["drill"]["files"] == [
            "Drill_PTH_Through.DRL",
            "Drill_PTH_Through_Via.DRL",
        ]
        assert result["package"]["drill"]["holes"] == []
        assert result["summary"]["drill_hole_missing"] == 1
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_moved_drill_holes_reports_missing_and_extra():
    pack = _pack_copy()
    try:
        _rewrite_zip_member(
            pack,
            "Drill_PTH_Through.DRL",
            lambda text: text.replace("X5.08Y-4.699", "X15.08Y-4.699"),
        )
        _rewrite_zip_member(
            pack,
            "Drill_PTH_Through_Via.DRL",
            lambda text: text.replace("X5.08Y-4.699", "X15.08Y-4.699"),
        )
        result = check_production(pack, PCB)
        kinds = _kinds(result)
        assert kinds == ["DRILL_HOLE_MISSING", "DRILL_HOLE_EXTRA"], result["findings"]
        assert result["findings"] == [
            {
                "detail": {
                    "designator": None,
                    "nearest_drill_distance_mm": 10.0,
                    "pad": None,
                    "source_center_mm": [5.08, -4.699],
                },
                "kind": "DRILL_HOLE_MISSING",
                "message": "源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）",
                "net": None,
                "x": 5.08,
                "y": -4.699,
            },
            {
                "detail": {
                    "center_mm": [15.08, -4.699],
                    "diameter_mm": 0.508,
                    "nearest_source_distance_mm": 10.0,
                    "source": "drill",
                },
                "kind": "DRILL_HOLE_EXTRA",
                "message": "钻孔文件中 (x=15.080, y=-4.699 mm) 在源工程没有对应孔",
                "net": None,
                "x": None,
                "y": None,
            },
        ], result["findings"]
        assert result["summary"] == {
            "total_findings": 2,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 1,
            "drill_hole_extra": 1,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_absent_drill_file_does_not_report_holes():
    pack = _pack_copy()
    try:
        archive_path = pack / "Gerber_cli-demo.zip"
        with zipfile.ZipFile(archive_path) as source:
            entries = [
                (info, source.read(info.filename))
                for info in source.infolist()
                if not info.filename.endswith(".DRL")
            ]
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as target:
            for info, data in entries:
                target.writestr(info, data)
        result = check_production(pack, PCB)
        assert result["findings"] == [], result["findings"]
        assert result["summary"] == {
            "total_findings": 0,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_extra_drill_hole_is_reported():
    pack = _pack_copy()
    try:
        def add_hole(text: str) -> str:
            marker = "M30"
            assert marker in text
            return text.replace(marker, "X1.0Y1.0\n" + marker, 1)

        _rewrite_zip_member(pack, "Drill_PTH_Through.DRL", add_hole)
        result = check_production(pack, PCB)
        extras = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_EXTRA"]
        assert len(extras) == 1, result["findings"]
        assert result["findings"] == [
            {
                "detail": {
                    "center_mm": [1.0, 1.0],
                    "diameter_mm": 0.508,
                    "nearest_source_distance_mm": 7.008923,
                    "source": "drill",
                },
                "kind": "DRILL_HOLE_EXTRA",
                "message": "钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔",
                "net": None,
                "x": None,
                "y": None,
            }
        ], result["findings"]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 1,
        }
        assert extras[0]["detail"]["center_mm"] == [1.0, 1.0]
        missing = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_MISSING"]
        assert len(missing) == 0, result["findings"]
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_extra_drill_hole_exact_kind_severity_detail_and_message():
    pack = _pack_copy()
    try:
        def add_hole(text: str) -> str:
            marker = "M30"
            assert marker in text
            return text.replace(marker, "X1.0Y1.0\n" + marker, 1)

        _rewrite_zip_member(pack, "Drill_PTH_Through.DRL", add_hole)
        result = check_production(pack, PCB)
        extras = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_EXTRA"]
        assert len(extras) == 1, result["findings"]
        hit = extras[0]
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 0,
            "drill_hole_extra": 1,
        }
        assert hit == {
            "kind": "DRILL_HOLE_EXTRA",
            "net": None,
            "x": None,
            "y": None,
            "detail": {
                "source": "drill",
                "center_mm": [1.0, 1.0],
                "diameter_mm": 0.508,
                "nearest_source_distance_mm": 7.008923,
            },
            "message": "钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔",
        }
        assert hit["kind"] == "DRILL_HOLE_EXTRA"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] is None
        assert hit["y"] is None
        assert hit["detail"] == {
            "source": "drill",
            "center_mm": [1.0, 1.0],
            "diameter_mm": 0.508,
            "nearest_source_distance_mm": 7.008923,
        }
        assert hit["message"] == (
            "钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔"
        )
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_gerber_pad_missing_exact_kind_severity_detail_and_message():
    """专用回归：顶层 Gerber 焊盘端点平移后 GERBER_PAD_MISSING 精确 kind/severity/detail/message。"""
    pack = _pack_copy()
    try:
        _rewrite_zip_member(
            pack,
            "Gerber_TopLayer.GTL",
            lambda text: text.replace("X449956Y-582807D03*", "X459956Y-582807D03*", 1),
        )
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"]
                if f["kind"] == "GERBER_PAD_MISSING"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert hit == {
            "detail": {
                "designator": "D1",
                "pad": "2",
                "net": "GND",
                "layer": "TOP:Top Layer",
                "source_center_mm": [4.499559, -5.828066],
                "nearest_gerber_endpoint_mm": [4.59956, -5.82807],
                "nearest_distance_mm": 0.100001,
                "match_mode": "pad-stroke-endpoints",
            },
            "kind": "GERBER_PAD_MISSING",
            "message": "顶层 Gerber 缺少 D1 2 焊盘（源中心 4.500,-5.828 mm）",
            "net": "GND",
            "x": 4.499559199999999,
            "y": -5.82806556,
        }
        assert result["findings"] == [
            {
                "detail": {
                    "layer": "TOP:Top Layer",
                    "match_mode": "pad-stroke-endpoints",
                    "nearest_source_distance_mm": 0.100001,
                    "point_mm": [4.59956, -5.82807],
                    "source": "gerber",
                },
                "kind": "GERBER_PAD_EXTRA",
                "message": "顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（4.600,-5.828 mm）",
                "net": None,
                "x": 4.59956,
                "y": -5.82807,
            },
            hit,
        ]
        assert result["summary"] == {
            "total_findings": 2,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 1,
            "gerber_pad_extra": 1,
            "drill_hole_missing": 0,
            "drill_hole_extra": 0,
        }
        assert hit["kind"] == "GERBER_PAD_MISSING"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] == "GND"
        assert hit["x"] == 4.499559199999999
        assert hit["y"] == -5.82806556
        assert hit["detail"] == {
            "designator": "D1",
            "pad": "2",
            "net": "GND",
            "layer": "TOP:Top Layer",
            "source_center_mm": [4.499559, -5.828066],
            "nearest_gerber_endpoint_mm": [4.59956, -5.82807],
            "nearest_distance_mm": 0.100001,
            "match_mode": "pad-stroke-endpoints",
        }
        assert hit["message"] == "顶层 Gerber 缺少 D1 2 焊盘（源中心 4.500,-5.828 mm）"
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_missing_drill_hole_exact_kind_severity_detail_and_message():
    pack = _pack_copy()
    try:
        def strip_holes(text: str) -> str:
            assert "X5.08Y-4.699\n" in text
            return text.replace("X5.08Y-4.699\n", "")

        _rewrite_zip_member(pack, "Drill_PTH_Through.DRL", strip_holes)
        _rewrite_zip_member(pack, "Drill_PTH_Through_Via.DRL", strip_holes)
        result = check_production(pack, PCB)
        hits = [f for f in result["findings"] if f["kind"] == "DRILL_HOLE_MISSING"]
        assert len(hits) == 1, result["findings"]
        hit = hits[0]
        assert result["findings"] == [hit]
        assert result["summary"] == {
            "total_findings": 1,
            "bom_device_missing": 0,
            "bom_device_extra": 0,
            "pickplace_device_missing": 0,
            "pickplace_device_extra": 0,
            "pickplace_position_deviation": 0,
            "gerber_pad_missing": 0,
            "gerber_pad_extra": 0,
            "drill_hole_missing": 1,
            "drill_hole_extra": 0,
        }
        assert hit == {
            "kind": "DRILL_HOLE_MISSING",
            "net": None,
            "x": 5.08,
            "y": -4.699,
            "detail": {
                "designator": None,
                "pad": None,
                "source_center_mm": [5.08, -4.699],
                "nearest_drill_distance_mm": None,
            },
            "message": "源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）",
        }
        assert hit["kind"] == "DRILL_HOLE_MISSING"
        assert "severity" not in hit
        assert normalize_level(hit) == "HARD"
        assert hit["net"] is None
        assert hit["x"] == 5.08
        assert hit["y"] == -4.699
        assert hit["detail"] == {
            "designator": None,
            "pad": None,
            "source_center_mm": [5.08, -4.699],
            "nearest_drill_distance_mm": None,
        }
        assert hit["message"] == (
            "源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）"
        )
    finally:
        shutil.rmtree(pack.parent, ignore_errors=True)


def test_cli_check4_baseline_and_usage():
    result = cli.check4(str(PRODUCTION), str(PCB))
    assert result["findings"] == []
    assert result["summary"] == {
        "total_findings": 0,
        "bom_device_missing": 0,
        "bom_device_extra": 0,
        "pickplace_device_missing": 0,
        "pickplace_device_extra": 0,
        "pickplace_position_deviation": 0,
        "gerber_pad_missing": 0,
        "gerber_pad_extra": 0,
        "drill_hole_missing": 0,
        "drill_hole_extra": 0,
    }
    assert result["tolerance_mm"] == DEFAULT_TOLERANCE_MM
    assert cli.main(["check4"]) == 2
    assert cli.main(["check4", str(PRODUCTION), str(PCB), "--tolerance", "abc"]) == 2


def test_malformed_check4_pad_fields_counted_not_guessed():
    # Round OM（queue H seed step 6）：check4 load_pcb 的 PAD
    # centerX/centerY、defaultPad width/height、hole width/height
    # 此前走 _float 静默回退，"1000" 被当 1000、True 被当 1、垃圾值
    # 静默变 0，均无披露。现严格判定、计数键带 check4 前缀与
    # check3 分开、按字段逐个计；回退仍为既有默认 0.0，None 视为
    # 未设不计数；合法值几何不变。
    keys = ("malformed_check4_pad_center_inputs",
            "malformed_check4_pad_size_inputs",
            "malformed_check4_pad_hole_inputs")

    def mutate(value, strip_id=False, hole_value=...):
        hits = 0
        out = []
        for line in PCB.read_text(encoding="utf-8").splitlines():
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD":
                    hits += 1
                    body = dict(body)
                    body["centerX"] = value
                    body["centerY"] = value
                    default_pad = dict(body.get("defaultPad") or {})
                    default_pad["width"] = value
                    default_pad["height"] = value
                    body["defaultPad"] = default_pad
                    body["hole"] = ({"width": value, "height": value}
                                    if hole_value is ... else hole_value)
                    if strip_id:
                        head = {k: v for k, v in head.items() if k != "id"}
                        body.pop("id", None)
                    line = json.dumps(head) + "||" + json.dumps(body) + "|"
            out.append(line)
        assert hits == 4, f"fixture 中 PAD 数应为 4，实际 {hits}"
        path = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "mut.epcb2"
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def signature(model):
        return [(p.center_mil, p.width_mm, p.height_mm,
                 p.hole_diameter_mm) for p in model.pads]

    zero = load_pcb(mutate(0))
    assert all(getattr(zero, k) == 0 for k in keys)
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(mutate(bad))
        # Round RU：中心畸形整 pad 定义跳过（非回退器件原点
        # 中心保留）；各字段仍全部求值计数。
        assert model.pads == [], bad
        # 4 个 PAD × 每族两字段 = 8。
        assert [getattr(model, k) for k in keys] == [8, 8, 8], (bad, model)
    # None 视为未设：不计数，几何同合法零值。
    model = load_pcb(mutate(None))
    assert signature(model) == signature(zero)
    assert [getattr(model, k) for k in keys] == [0, 0, 0], model
    # 无 pad_id 的 PAD 不进 pads_raw，不计数；hole 非 dict 时
    # hole 字段不读、不计数（中心/外形仍计）。
    model = load_pcb(mutate("junk", strip_id=True))
    assert [getattr(model, k) for k in keys] == [0, 0, 0], model
    model = load_pcb(mutate("junk", hole_value="junk"))
    assert model.pads == []
    assert [getattr(model, k) for k in keys] == [8, 8, 0], model
    # coverage 非零才出现三键；干净输入无此键。
    clean = check_production(str(PRODUCTION), str(PCB))
    assert all(k not in clean["coverage"] for k in keys), clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate("1000")))
    assert [dirty["coverage"][k] for k in keys] == [8, 8, 8], dirty["coverage"]


def test_malformed_check4_position_inputs_counted_not_guessed():
    # Round ON（queue H seed step 7）：check4 load_pcb 的 COMPONENT
    # x/y 此前走 _float 静默回退，"1000" 被当 1000、True 被当 1、
    # 垃圾值静默变 0，均无披露。现严格判定、按坐标逐个计；回退
    # 仍为既有默认 0.0，None 视为未设不计数；合法值几何不变。
    key = "malformed_check4_position_inputs"

    def mutate(value, strip_id=False):
        hits = 0
        out = []
        for line in PCB.read_text(encoding="utf-8").splitlines():
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "COMPONENT":
                    hits += 1
                    body = dict(body)
                    body["x"] = value
                    body["y"] = value
                    if strip_id:
                        head = {k: v for k, v in head.items() if k != "id"}
                        body.pop("id", None)
                    line = json.dumps(head) + "||" + json.dumps(body) + "|"
            out.append(line)
        assert hits == 2, f"fixture 中 COMPONENT 数应为 2，实际 {hits}"
        path = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "mut.epcb2"
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def signature(model):
        return (sorted(c.center_mil for c in model.components.values()),
                [p.center_mil for p in model.pads])

    zero = load_pcb(mutate(0))
    assert getattr(zero, key) == 0
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(mutate(bad))
        assert signature(model) == signature(zero), bad
        # 2 个 COMPONENT × x/y 两坐标 = 4。
        assert getattr(model, key) == 4, (bad, model)
    # None 视为未设：不计数，几何同合法零值。
    model = load_pcb(mutate(None))
    assert signature(model) == signature(zero)
    assert getattr(model, key) == 0, model
    # 无 component_id 的 COMPONENT 不进模型，不计数。
    model = load_pcb(mutate("junk", strip_id=True))
    assert getattr(model, key) == 0, model
    # coverage 非零才出现该键；干净输入无此键。
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate("1000")))
    assert dirty["coverage"][key] == 4, dirty["coverage"]



def test_malformed_check4_via_fields_counted_not_guessed():
    # Round OO（queue H seed step 8）：check4 load_pcb 的 VIA
    # holeDiameter/centerX/centerY 此前走 _float 静默回退，"1000"
    # 被当 1000、True 被当 1、垃圾值静默变 0，均无披露。现严格
    # 判定、中心/孔径分键计数；回退仍为既有默认 0.0，None 视为
    # 未设不计数。holeDiameter 是入模门控：畸形回退 0 后整条
    # 丢弃但计数；center 仅在记录实际入模时计数。
    keys = ("malformed_check4_via_center_inputs",
            "malformed_check4_via_hole_inputs")

    def mutate(center=..., hole=...):
        hits = 0
        out = []
        for line in PCB.read_text(encoding="utf-8").splitlines():
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "VIA":
                    hits += 1
                    body = dict(body)
                    if center is not ...:
                        body["centerX"] = center
                        body["centerY"] = center
                    if hole is not ...:
                        body["holeDiameter"] = hole
                    line = json.dumps(head) + "||" + json.dumps(body) + "|"
            out.append(line)
        assert hits == 1, f"fixture 中 VIA 数应为 1，实际 {hits}"
        path = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "mut.epcb2"
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def counts(model):
        return [getattr(model, k) for k in keys]

    # 合法零中心：几何锚点（孔径原值 20 mil = 0.508 mm）。
    zero_center = load_pcb(mutate(center=0))
    assert zero_center.vias == [((0.0, 0.0), 0.508)], zero_center.vias
    assert counts(zero_center) == [0, 0]
    # 合法零孔径：既有 <=0 过滤整条丢弃，不计数。
    zero_hole = load_pcb(mutate(hole=0))
    assert zero_hole.vias == [] and counts(zero_hole) == [0, 0]
    for bad in ("1000", True, "junk", float("nan")):
        # 中心畸形（孔径合法）：整 via 跳过（Round RU，非回退
        # 0.0 入模），按坐标计 2。
        model = load_pcb(mutate(center=bad))
        assert model.vias == [], bad
        assert counts(model) == [2, 0], (bad, model)
        # 孔径畸形：回退 0.0 整条丢弃（同合法零孔径），计 1；
        # 中心未读、不计数。
        model = load_pcb(mutate(hole=bad))
        assert model.vias == zero_hole.vias, bad
        assert counts(model) == [0, 1], (bad, model)
        # 全字段畸形：孔径门控先行，中心不计数。
        model = load_pcb(mutate(center=bad, hole=bad))
        assert model.vias == [] and counts(model) == [0, 1], (bad, model)
    # None 视为未设：不计数，几何同合法零值。
    model = load_pcb(mutate(center=None))
    assert model.vias == zero_center.vias and counts(model) == [0, 0]
    model = load_pcb(mutate(hole=None))
    assert model.vias == [] and counts(model) == [0, 0]
    # 合法孔径 <=0 时记录不入模，畸形中心不计数。
    model = load_pcb(mutate(center="junk", hole=0))
    assert model.vias == [] and counts(model) == [0, 0], model
    # coverage 非零才出现两键；干净输入无此键。
    clean = check_production(str(PRODUCTION), str(PCB))
    assert all(k not in clean["coverage"] for k in keys), clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate(center="1000")))
    assert dirty["coverage"][keys[0]] == 2, dirty["coverage"]
    assert keys[1] not in dirty["coverage"], dirty["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate(hole="1000")))
    assert dirty["coverage"][keys[1]] == 1, dirty["coverage"]
    assert keys[0] not in dirty["coverage"], dirty["coverage"]


def test_malformed_check4_line_fields_counted_not_guessed():
    # Round OP（queue H seed step 9）：check4 load_pcb 的 LINE
    # startX/startY/endX/endY/width 此前走 _float 静默回退，
    # "1000" 被当 1000、True 被当 1、垃圾值静默变 0，均无披露。
    # 现严格判定、端点/线宽分键计数；回退仍为既有默认 0.0，
    # None 视为未设不计数。入模门控是键齐全而非字段值：畸形
    # 值回退后记录仍入模，只计实际入模记录（缺键墓碑不计），
    # 无 VIA holeDiameter 式丢弃例外。只变异 fixture 首条 LINE
    # （共 7 条，线宽原值 10 mil = 0.254 mm）。
    keys = ("malformed_check4_line_endpoint_inputs",
            "malformed_check4_line_width_inputs")
    endpoint_fields = ("startX", "startY", "endX", "endY")

    def mutate(endpoints=..., width=..., drop=None):
        done = False
        out = []
        for line in PCB.read_text(encoding="utf-8").splitlines():
            if not done and "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "LINE":
                    done = True
                    body = dict(body)
                    if endpoints is not ...:
                        for field in endpoint_fields:
                            body[field] = endpoints
                    if width is not ...:
                        body["width"] = width
                    if drop is not None:
                        del body[drop]
                    line = json.dumps(head) + "||" + json.dumps(body) + "|"
            out.append(line)
        assert done, "fixture 中应有 LINE 记录"
        path = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "mut.epcb2"
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def counts(model):
        return [getattr(model, k) for k in keys]

    # 合法零端点/零线宽：几何锚点，均不计数、记录仍入模。
    zero_endpoints = load_pcb(mutate(endpoints=0))
    assert len(zero_endpoints.lines) == 7
    assert zero_endpoints.lines[0].start_mm == (0.0, 0.0)
    assert zero_endpoints.lines[0].end_mm == (0.0, 0.0)
    assert zero_endpoints.lines[0].width_mm == 0.254
    assert counts(zero_endpoints) == [0, 0]
    zero_width = load_pcb(mutate(width=0))
    assert len(zero_width.lines) == 7
    assert zero_width.lines[0].width_mm == 0.0
    assert counts(zero_width) == [0, 0]
    for bad in ("1000", True, "junk", float("nan")):
        # 端点畸形：回退 0.0 入模，按坐标计 4。
        model = load_pcb(mutate(endpoints=bad))
        assert model.lines == zero_endpoints.lines, bad
        assert counts(model) == [4, 0], (bad, model)
        # 线宽畸形：回退 0.0 入模（非门控、不丢弃），计 1。
        model = load_pcb(mutate(width=bad))
        assert model.lines == zero_width.lines, bad
        assert counts(model) == [0, 1], (bad, model)
        # 全字段畸形：无门控先后，两键都计。
        model = load_pcb(mutate(endpoints=bad, width=bad))
        assert len(model.lines) == 7 and counts(model) == [4, 1], (bad, model)
    # None 视为未设：不计数，几何同合法零值。
    model = load_pcb(mutate(endpoints=None))
    assert model.lines == zero_endpoints.lines and counts(model) == [0, 0]
    model = load_pcb(mutate(width=None))
    assert model.lines == zero_width.lines and counts(model) == [0, 0]
    # 缺端点键是墓碑：记录不入模，畸形线宽不计数。
    model = load_pcb(mutate(width="junk", drop="startX"))
    assert len(model.lines) == 6 and counts(model) == [0, 0], model
    # 缺 width 键：记录入模、线宽 0.0，不计数。
    model = load_pcb(mutate(drop="width"))
    assert len(model.lines) == 7
    assert model.lines[0].width_mm == 0.0 and counts(model) == [0, 0]
    # coverage 非零才出现两键；干净输入无此键。
    clean = check_production(str(PRODUCTION), str(PCB))
    assert all(k not in clean["coverage"] for k in keys), clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate(endpoints="1000")))
    assert dirty["coverage"][keys[0]] == 4, dirty["coverage"]
    assert keys[1] not in dirty["coverage"], dirty["coverage"]
    dirty = check_production(str(PRODUCTION), str(mutate(width="1000")))
    assert dirty["coverage"][keys[1]] == 1, dirty["coverage"]
    assert keys[0] not in dirty["coverage"], dirty["coverage"]


def test_malformed_check4_layer_id_counted_not_guessed():
    key = "malformed_check4_layer_id_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(changes, synthetic=None):
        out = []
        done = set()
        for line in lines:
            if "||" in line and synthetic is None:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                kind = head.get("type")
                for target, value, drop, match in changes:
                    hit = kind == target and target not in done
                    if hit and match is not None:
                        hit = body.get("layerId") == match
                    if hit:
                        body = dict(body)
                        if drop:
                            body.pop("layerId", None)
                        else:
                            body["layerId"] = value
                        line = (json.dumps(head) + "||"
                                + json.dumps(body) + "|")
                        done.add(target)
                        break
            out.append(line)
        if synthetic is not None:
            out = [
                json.dumps({"type": "DOCHEAD"}) + "||"
                + json.dumps({"docType": "PCB"}) + "|",
                json.dumps({"type": "LAYER"}) + "||"
                + json.dumps({"layerId": 1, "layerType": "TOP",
                              "layerName": "Top"}) + "|",
                json.dumps({"type": "FILL"}) + "||"
                + json.dumps(synthetic) + "|",
            ]
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def mutate(target, value, drop=False, match=None, all_records=False):
        changes = [(target, value, drop, match)]
        if all_records:
            out = []
            for line in lines:
                if "||" in line:
                    head_s, body_s = line.split("||", 1)
                    try:
                        head = json.loads(head_s)
                        body = json.loads(body_s.rstrip("|"))
                    except ValueError:
                        head, body = {}, {}
                    if head.get("type") == target and (
                            match is None or body.get("layerId") == match):
                        body = dict(body)
                        if drop:
                            body.pop("layerId", None)
                        else:
                            body["layerId"] = value
                        line = (json.dumps(head) + "||"
                                + json.dumps(body) + "|")
                out.append(line)
            path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                    / "mut.epcb2")
            path.write_text("\n".join(out), encoding="utf-8")
            return path
        return build(changes)

    base = load_pcb(PCB)
    assert base.malformed_check4_layer_id_inputs == 0

    # LINE: all 7 records malformed -> count 7, fallback unset "" (same
    # as legal None), records still enter. Missing layerId key is a
    # tombstone: dropped, uncounted.
    line_none = load_pcb(mutate("LINE", None, all_records=True))
    assert line_none.malformed_check4_layer_id_inputs == 0
    assert len(line_none.lines) == 7
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(mutate("LINE", bad, all_records=True))
        assert model.lines == line_none.lines, bad
        assert model.malformed_check4_layer_id_inputs == 7, bad
    model = load_pcb(mutate("LINE", None, drop=True))
    assert len(model.lines) == 6
    assert model.malformed_check4_layer_id_inputs == 0

    # PAD: all 4 definitions malformed -> count 4, label "" same as
    # legal None/missing; record still enters pads.
    pad_none = load_pcb(mutate("PAD", None, all_records=True))
    assert pad_none.malformed_check4_layer_id_inputs == 0
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(mutate("PAD", bad, all_records=True))
        assert model.pads == pad_none.pads, bad
        assert model.malformed_check4_layer_id_inputs == 4, bad
    model = load_pcb(mutate("PAD", None, drop=True, all_records=True))
    assert model.pads == pad_none.pads
    assert model.malformed_check4_layer_id_inputs == 0

    # LAYER: malformed body layerId counts 1 and falls back to existing
    # head-id chain (layer 1 unchanged); missing/None and legal integral
    # float 1.0 are uncounted and layer table identical.
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(mutate("LAYER", bad, match=1))
        assert model.layers == base.layers, bad
        assert model.malformed_check4_layer_id_inputs == 1, bad
    for value, drop in ((None, False), (None, True), (1.0, False)):
        model = load_pcb(mutate("LAYER", value, drop=drop, match=1))
        assert model.layers == base.layers, (value, drop)
        assert model.malformed_check4_layer_id_inputs == 0

    # Synthetic PCB FILL: legal 1 enters pours; malformed counts 1 and
    # falls back to unset "" (uncovered, same as None/missing). Missing
    # path means layerId is not consumed -> uncounted.
    ring = [[0, 0, "L", 10, 0, "L", 10, 10, "L", 0, 10, "L", 0, 0]]
    legal = load_pcb(build(None, {"layerId": 1, "netName": "",
                                  "path": ring}))
    assert [p.layer_id for p in legal.pours] == ["1"]
    assert legal.malformed_check4_layer_id_inputs == 0
    unset = load_pcb(build(None, {"layerId": None, "netName": "",
                                  "path": ring}))
    assert not unset.pours and unset.pour_uncovered_count == 1
    assert unset.malformed_check4_layer_id_inputs == 0
    for bad in ("1000", True, "junk", float("nan")):
        model = load_pcb(build(None, {"layerId": bad, "netName": "",
                                      "path": ring}))
        assert not model.pours and model.pour_uncovered_count == 1, bad
        assert model.malformed_check4_layer_id_inputs == 1, bad
    noconsume = load_pcb(build(None, {"layerId": "junk", "netName": ""}))
    assert noconsume.pour_uncovered_count == 1
    assert noconsume.malformed_check4_layer_id_inputs == 0

    # coverage key absent on clean input, nonzero-only on mutations;
    # cli delegates to check_production and carries the same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(
        str(PRODUCTION), str(mutate("LINE", "1000", all_records=True)))
    assert dirty["coverage"][key] == 7, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        mutate("LINE", "1000", all_records=True)))["coverage"][key] == 7



def test_malformed_check4_net_name_counted_not_guessed():
    key = "malformed_check4_net_name_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_line=None, synthetic=None, doc_type="PCB"):
        out = []
        for line in lines:
            if "||" in line and synthetic is None:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "LINE":
                    body = dict(body)
                    mutate_line(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        if synthetic is not None:
            kind, body = synthetic
            out = [
                json.dumps({"type": "DOCHEAD"}) + "||"
                + json.dumps({"docType": doc_type}) + "|",
                json.dumps({"type": "LAYER"}) + "||"
                + json.dumps({"layerId": 1, "layerType": "TOP",
                              "layerName": "Top"}) + "|",
                json.dumps({"type": kind}) + "||"
                + json.dumps(body) + "|",
            ]
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_net(value):
        return build(lambda body: body.__setitem__("netName", value))

    base = load_pcb(PCB)
    assert base.malformed_check4_net_name_inputs == 0
    assert {line.net for line in base.lines} == {"VCC", "$1N1", "GND"}

    # LINE: netName is a label only (finding text), not an entry
    # gate. All 7 records malformed -> count 7, fallback "" same as
    # legal unset, records still enter; falsy non-strings count too
    # (previously silently became ""). None/missing/"" uncounted;
    # legal strings unchanged.
    unset = load_pcb(set_net(None))
    assert unset.malformed_check4_net_name_inputs == 0
    assert {line.net for line in unset.lines} == {""}
    for bad in (123, True, 1.5, ["GND"], {"x": 1}, float("nan"),
                0, False, []):
        model = load_pcb(set_net(bad))
        assert model.lines == unset.lines, bad
        assert model.malformed_check4_net_name_inputs == 7, bad
    for value in ("", "GND"):
        model = load_pcb(set_net(value))
        assert {line.net for line in model.lines} == {value}
        assert model.malformed_check4_net_name_inputs == 0
    model = load_pcb(build(lambda body: body.pop("netName", None)))
    assert model.lines == unset.lines
    assert model.malformed_check4_net_name_inputs == 0
    # Tombstone (missing endpoint key): record dropped before
    # netName is consumed, malformed netName uncounted.
    def tombstone(body):
        body["netName"] = 123
        body.pop("startX", None)
    model = load_pcb(build(tombstone))
    assert not model.lines
    assert model.malformed_check4_net_name_inputs == 0

    # Synthetic PCB POUR/FILL/POLY: netName is a stored label only.
    # Malformed counts 1 and falls back to "" (same as unset);
    # candidate still enters pours. layerId None / path missing /
    # non-PCB doc means netName is not consumed -> uncounted.
    ring = [[0, 0, "L", 10, 0, "L", 10, 10, "L", 0, 10, "L", 0, 0]]
    for kind in ("POUR", "FILL", "POLY"):
        legal = load_pcb(build(synthetic=(
            kind, {"layerId": 1, "netName": "GND", "path": ring})))
        assert [pour.net for pour in legal.pours] == ["GND"], kind
        assert legal.malformed_check4_net_name_inputs == 0
        pour_unset = load_pcb(build(synthetic=(
            kind, {"layerId": 1, "netName": None, "path": ring})))
        assert [pour.net for pour in pour_unset.pours] == [""], kind
        assert pour_unset.malformed_check4_net_name_inputs == 0
        missing = load_pcb(build(synthetic=(
            kind, {"layerId": 1, "path": ring})))
        assert missing.pours == pour_unset.pours, kind
        assert missing.malformed_check4_net_name_inputs == 0
        for bad in (123, True, ["GND"], 0, False):
            model = load_pcb(build(synthetic=(
                kind, {"layerId": 1, "netName": bad, "path": ring})))
            assert model.pours == pour_unset.pours, (kind, bad)
            assert model.malformed_check4_net_name_inputs == 1, (
                kind, bad)
        for body, doc in (
                ({"layerId": None, "netName": 123, "path": ring},
                 "PCB"),
                ({"layerId": 1, "netName": 123}, "PCB"),
                ({"layerId": 1, "netName": 123, "path": ring},
                 "FOOTPRINT")):
            model = load_pcb(build(
                synthetic=(kind, body), doc_type=doc))
            assert model.malformed_check4_net_name_inputs == 0, (
                kind, body, doc)

    # coverage key absent on clean input, nonzero-only on
    # mutations; cli delegates to check_production, same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_net(123)))
    assert dirty["coverage"][key] == 7, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_net(123)))["coverage"][key] == 7


def test_malformed_check4_doc_type_counted_not_guessed():
    # Round OT: DOCHEAD docType is a whole-document value gate
    # (doc_type == "PCB" admits COMPONENT/PAD_NET/VIA/LINE/
    # ARC/CARC/POUR/FILL/POLY; LAYER/ATTR/PAD ungated). A
    # malformed non-string previously str()-coerced silently and
    # disabled every PCB record in that document undisclosed.
    # Now counted once per consumed DOCHEAD record, fallback ""
    # (gate outcome unchanged: no non-string coerces to "PCB").
    key = "malformed_check4_doc_type_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_dochead):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "DOCHEAD":
                    body = dict(body)
                    mutate_dochead(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_pcb_doc(value):
        def mutate(body):
            if body.get("docType") == "PCB":
                if value == "__MISSING__":
                    body.pop("docType", None)
                else:
                    body["docType"] = value
        return build(mutate)

    def gated(model):
        return (model.components, model.pads, model.vias,
                model.lines, model.pours, model.holes)

    # Fixture: 7 DOCHEADs (PCB/FOOTPRINT/SYMBOL/DEVICE, all
    # strings) plus META records whose numeric docType is never
    # read by check4. Base count 0, PCB records admitted.
    base = load_pcb(PCB)
    assert base.malformed_check4_doc_type_inputs == 0
    assert len(base.lines) == 7 and len(base.components) == 2

    # Legal non-PCB string: gate closed, uncounted; this is the
    # reference state every malformed/unset variant must match.
    non_pcb = load_pcb(set_pcb_doc("FOOTPRINT"))
    assert non_pcb.malformed_check4_doc_type_inputs == 0
    assert gated(non_pcb) == ({}, [], [], [], [], [])
    assert non_pcb.layers == base.layers  # LAYER ungated

    # Malformed PCB docType: counted once, gate outcome identical
    # to legal non-PCB (records disabled, now disclosed).
    for bad in (123, True, 1.5, ["PCB"], {"x": 1}, float("nan"),
                0, False, []):
        model = load_pcb(set_pcb_doc(bad))
        assert model.malformed_check4_doc_type_inputs == 1, bad
        assert gated(model) == gated(non_pcb), bad
        assert model.layers == base.layers, bad

    # None/missing/"" are unset, uncounted (missing defaulted ""
    # before, None coerced to "None"; both already non-PCB).
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_pcb_doc(value))
        assert model.malformed_check4_doc_type_inputs == 0, value
        assert gated(model) == gated(non_pcb), value

    # Per-record counting: all 7 DOCHEADs malformed counts 7,
    # even though only one was the PCB document.
    model = load_pcb(build(
        lambda body: body.__setitem__("docType", 123)))
    assert model.malformed_check4_doc_type_inputs == 7
    assert gated(model) == gated(non_pcb)

    # Multi-document synthetic: each DOCHEAD re-gates following
    # records; malformed counts per record and never admits.
    line_rec = ({"type": "LINE"},
                {"layerId": 1, "netName": "GND", "startX": 0,
                 "startY": 0, "endX": 100, "endY": 0, "width": 10})

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def dochead(value):
        return ({"type": "DOCHEAD"}, {"docType": value})

    model = synth([dochead(123), line_rec,
                   dochead("PCB"), line_rec])
    assert model.malformed_check4_doc_type_inputs == 1
    assert len(model.lines) == 1
    model = synth([dochead("PCB"), line_rec,
                   dochead(["PCB"]), line_rec])
    assert model.malformed_check4_doc_type_inputs == 1
    assert len(model.lines) == 1
    model = synth([dochead(123), dochead(True), line_rec])
    assert model.malformed_check4_doc_type_inputs == 2
    assert not model.lines
    model = synth([dochead("FOOTPRINT"), line_rec,
                   dochead("PCB"), line_rec])
    assert model.malformed_check4_doc_type_inputs == 0
    assert len(model.lines) == 1

    # coverage key absent on clean input, nonzero-only on
    # mutations; cli delegates to check_production, same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_pcb_doc(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_pcb_doc(123)))["coverage"][key] == 1


def test_malformed_check4_layer_type_counted_not_guessed():
    # Round OU: LAYER layerType is a classification gate, not a
    # label (casefold top/bottom/signal/inner* decides FILL/POLY
    # pour candidacy and _is_copper_source_layer). A malformed
    # non-string previously str()-coerced silently and
    # reclassified a copper layer as non-copper undisclosed.
    # Now counted once per consumed LAYER record (resolved
    # layer_id non-empty), fallback "" (classification outcome
    # unchanged: no non-string coerces to a copper type).
    key = "malformed_check4_layer_type_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_layer):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "LAYER":
                    body = dict(body)
                    mutate_layer(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_layer1(value):
        def mutate(body):
            if body.get("layerId") == 1:
                if value == "__MISSING__":
                    body.pop("layerType", None)
                else:
                    body["layerType"] = value
        return build(mutate)

    # Fixture: 169 LAYER records, all layerType strings, stored
    # layers 90 (duplicate ids overwrite). Base count 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_layer_type_inputs == 0
    assert len(base.layers) == 90
    assert base.layers["1"]["layerType"] == "TOP"

    # Legal strings verbatim, uncounted: copper and non-copper.
    for legal in ("TOP", "BOTTOM", "SIGNAL", "INNER1", "top",
                  "TOP_SILK", "CUSTOM"):
        model = load_pcb(set_layer1(legal))
        assert model.malformed_check4_layer_type_inputs == 0, legal
        assert model.layers["1"]["layerType"] == legal, legal

    # None/missing/"" are unset, uncounted (missing defaulted ""
    # before, None coerced to "None"; both already non-copper).
    # This is the reference state malformed variants must match.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_layer1(value))
        assert model.malformed_check4_layer_type_inputs == 0, value
        assert model.layers["1"]["layerType"] == "", value
        if unset is None:
            unset = model
        assert model.layers == unset.layers, value

    # Malformed layerType on the TOP layer: counted once,
    # fallback "", every stored layer identical to unset
    # (copper layer reclassified non-copper, now disclosed).
    for bad in (123, True, 1.5, ["TOP"], {"x": 1}, float("nan"),
                0, False, []):
        model = load_pcb(set_layer1(bad))
        assert model.malformed_check4_layer_type_inputs == 1, bad
        assert model.layers == unset.layers, bad

    # Per-record counting: all 169 consumed LAYER records
    # malformed counts 169, even though duplicate ids overwrite
    # down to 90 stored layers.
    model = load_pcb(build(
        lambda body: body.__setitem__("layerType", 123)))
    assert model.malformed_check4_layer_type_inputs == 169
    assert len(model.layers) == 90
    assert all(info["layerType"] == ""
               for info in model.layers.values())

    # Synthetic pour candidacy: legal copper type admits the
    # FILL candidate; malformed matches legal non-copper
    # (candidate skipped) but is counted.
    ring = [[0, 0, "L", 10, 0, "L", 10, 10, "L", 0, 10, "L", 0, 0]]

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def layer_rec(body, head=None):
        return (head or {"type": "LAYER"}, body)

    def fill_model(layer_type):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            layer_rec({"layerId": 1, "layerType": layer_type,
                       "layerName": "Top Layer"}),
            ({"type": "FILL"},
             {"layerId": 1, "netName": "GND", "path": ring}),
        ])

    for legal in ("TOP", "BOTTOM", "SIGNAL", "INNER1"):
        model = fill_model(legal)
        assert len(model.pours) == 1, legal
        assert model.malformed_check4_layer_type_inputs == 0, legal
    non_copper = fill_model("TOP_SILK")
    assert not non_copper.pours
    assert non_copper.pour_uncovered_count == 0
    assert non_copper.malformed_check4_layer_type_inputs == 0
    for bad in (123, ["TOP"], True):
        model = fill_model(bad)
        assert not model.pours, bad
        assert model.pour_uncovered_count == 0, bad
        assert model.malformed_check4_layer_type_inputs == 1, bad

    # Unconsumed LAYER records are uncounted: no resolved
    # layer_id (missing body layerId and head id without a
    # second part, or malformed layerId falling back to "")
    # means layerType is never stored or read.
    model = synth([layer_rec({"layerType": 123,
                              "layerName": "X"})])
    assert model.layers == {}
    assert model.malformed_check4_layer_type_inputs == 0
    model = synth([layer_rec({"layerId": "junk",
                              "layerType": 123})])
    assert model.layers == {}
    assert model.malformed_check4_layer_id_inputs == 1
    assert model.malformed_check4_layer_type_inputs == 0
    # Consumed via head-id fallback despite missing body
    # layerId: malformed layerType counts.
    model = synth([layer_rec(
        {"layerType": 123, "layerName": "X"},
        head={"type": "LAYER", "id": '["LAYER",7]'})])
    assert model.layers["7"]["layerType"] == ""
    assert model.malformed_check4_layer_type_inputs == 1
    # Duplicate layer_id: each consumed record counts, last
    # write wins for the stored value.
    model = synth([
        layer_rec({"layerId": 1, "layerType": 123,
                   "layerName": "Top Layer"}),
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": "Top Layer"}),
    ])
    assert model.malformed_check4_layer_type_inputs == 1
    assert model.layers["1"]["layerType"] == "TOP"
    model = synth([
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": "Top Layer"}),
        layer_rec({"layerId": 1, "layerType": 123,
                   "layerName": "Top Layer"}),
    ])
    assert model.malformed_check4_layer_type_inputs == 1
    assert model.layers["1"]["layerType"] == ""

    # coverage key absent on clean input, nonzero-only on
    # mutations; cli delegates to check_production, same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_layer1(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_layer1(123)))["coverage"][key] == 1


def test_malformed_check4_layer_name_counted_not_guessed():
    # Round OV: LAYER layerName is not a pure label: SIGNAL
    # layers need an inner-prefixed (normalized) layerName to
    # count as copper (_is_copper_source_layer) and
    # _map_copper_layer matches Gerber headers against it. A
    # malformed non-string previously str()-coerced silently
    # and broke copper classification/mapping undisclosed
    # (list/dict wrappers like ["Inner1"] even classified/
    # mapped by accident via normalization stripping
    # punctuation). Now counted once per consumed LAYER
    # record (resolved layer_id non-empty), fallback "".
    key = "malformed_check4_layer_name_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_layer):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "LAYER":
                    body = dict(body)
                    mutate_layer(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_layer1(value):
        def mutate(body):
            if body.get("layerId") == 1:
                if value == "__MISSING__":
                    body.pop("layerName", None)
                else:
                    body["layerName"] = value
        return build(mutate)

    # Fixture: 169 LAYER records, all layerName strings, stored
    # layers 90 (duplicate ids overwrite). Base count 0; layer
    # 15 is SIGNAL/Inner1 and classifies as copper.
    base = load_pcb(PCB)
    assert base.malformed_check4_layer_name_inputs == 0
    assert len(base.layers) == 90
    assert base.layers["1"]["layerName"] == "Top Layer"
    assert base.layers["15"] == {"layerType": "SIGNAL",
                                 "layerName": "Inner1"}
    assert _is_copper_source_layer(base.layers["15"])

    # Legal strings verbatim, uncounted, incl. inner-prefixed
    # SIGNAL names and ordinary custom names.
    for legal in ("Top Layer", "Bottom Layer", "Inner1",
                  "Inner 2", "inner-3", "Custom Name", ""):
        model = load_pcb(set_layer1(legal))
        assert model.malformed_check4_layer_name_inputs == 0, legal
        assert model.layers["1"]["layerName"] == legal, legal

    # None/missing/"" are unset, uncounted (missing defaulted
    # "" before, None coerced to "None"; both already
    # non-copper/unmatched). Reference state for malformed.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_layer1(value))
        assert model.malformed_check4_layer_name_inputs == 0, value
        assert model.layers["1"]["layerName"] == "", value
        if unset is None:
            unset = model
        assert model.layers == unset.layers, value

    # Malformed layerName on the TOP layer: counted once,
    # fallback "", every stored layer identical to unset
    # (Gerber header match lost, now disclosed; the
    # ["Top Layer"] wrapper no longer maps by accident).
    for bad in (123, True, 1.5, ["Top Layer"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_layer1(bad))
        assert model.malformed_check4_layer_name_inputs == 1, bad
        assert model.layers == unset.layers, bad

    # Per-record counting: all 169 consumed LAYER records
    # malformed counts 169, even though duplicate ids
    # overwrite down to 90 stored layers.
    model = load_pcb(build(
        lambda body: body.__setitem__("layerName", 123)))
    assert model.malformed_check4_layer_name_inputs == 169
    assert len(model.layers) == 90
    assert all(info["layerName"] == ""
               for info in model.layers.values())

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def layer_rec(body, head=None):
        return (head or {"type": "LAYER"}, body)

    # Synthetic SIGNAL copper classification: inner-prefixed
    # legal names classify copper uncounted; legal non-inner
    # names and malformed values do not, malformed counted.
    for legal in ("Inner1", "Inner 2", "inner-3", "INNER4"):
        model = synth([layer_rec(
            {"layerId": 5, "layerType": "SIGNAL",
             "layerName": legal})])
        assert _is_copper_source_layer(model.layers["5"]), legal
        assert model.malformed_check4_layer_name_inputs == 0, legal
    for legal in ("Signal1", "Top Layer", ""):
        model = synth([layer_rec(
            {"layerId": 5, "layerType": "SIGNAL",
             "layerName": legal})])
        assert not _is_copper_source_layer(model.layers["5"]), legal
        assert model.malformed_check4_layer_name_inputs == 0, legal
    for bad in (123, ["Inner1"], True, {"Inner1": 1}):
        model = synth([layer_rec(
            {"layerId": 5, "layerType": "SIGNAL",
             "layerName": bad})])
        assert model.layers["5"]["layerName"] == "", bad
        assert not _is_copper_source_layer(model.layers["5"]), bad
        assert model.malformed_check4_layer_name_inputs == 1, bad

    # Synthetic Gerber header mapping: legal "Top Layer"
    # maps; malformed (incl. the ["Top Layer"] wrapper that
    # previously mapped by accident) does not, but counts.
    gerber = GerberLayer(
        path="", display_name="", units="mm", decimal_places=6,
        apertures={}, pad_strokes=(), pad_section_present=False,
        layer_name="Top Layer")
    model = synth([layer_rec(
        {"layerId": 1, "layerType": "TOP",
         "layerName": "Top Layer"})])
    assert _map_copper_layer(model, gerber)[0] == "1"
    assert model.malformed_check4_layer_name_inputs == 0
    for bad in (123, ["Top Layer"], True):
        model = synth([layer_rec(
            {"layerId": 1, "layerType": "TOP",
             "layerName": bad})])
        assert _map_copper_layer(model, gerber)[0] is None, bad
        assert model.malformed_check4_layer_name_inputs == 1, bad

    # Unconsumed LAYER records are uncounted: no resolved
    # layer_id means layerName is never stored or read.
    model = synth([layer_rec({"layerType": "TOP",
                              "layerName": 123})])
    assert model.layers == {}
    assert model.malformed_check4_layer_name_inputs == 0
    model = synth([layer_rec({"layerId": "junk",
                              "layerType": "TOP",
                              "layerName": 123})])
    assert model.layers == {}
    assert model.malformed_check4_layer_id_inputs == 1
    assert model.malformed_check4_layer_name_inputs == 0
    # Consumed via head-id fallback despite missing body
    # layerId: malformed layerName counts.
    model = synth([layer_rec(
        {"layerType": "TOP", "layerName": 123},
        head={"type": "LAYER", "id": '["LAYER",7]'})])
    assert model.layers["7"]["layerName"] == ""
    assert model.malformed_check4_layer_name_inputs == 1
    # Duplicate layer_id: each consumed record counts, last
    # write wins for the stored value.
    model = synth([
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": 123}),
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": "Top Layer"}),
    ])
    assert model.malformed_check4_layer_name_inputs == 1
    assert model.layers["1"]["layerName"] == "Top Layer"
    model = synth([
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": "Top Layer"}),
        layer_rec({"layerId": 1, "layerType": "TOP",
                   "layerName": 123}),
    ])
    assert model.malformed_check4_layer_name_inputs == 1
    assert model.layers["1"]["layerName"] == ""

    # coverage key absent on clean input, nonzero-only on
    # mutations; cli delegates to check_production, same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_layer1(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_layer1(123)))["coverage"][key] == 1


def test_malformed_check4_pad_net_counted_not_guessed():
    # Round OW: PAD_NET padNet is the pad's net label, used
    # for pad finding (missing/size) net attribution. A
    # malformed non-string previously str()-coerced silently
    # into a distinct net label (falsy values silently
    # empty). Now counted once per consumed PAD_NET record
    # (PCB doc, head id >= 4 parts), fallback "".
    key = "malformed_check4_pad_net_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_pad_net):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD_NET":
                    body = dict(body)
                    mutate_pad_net(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_gnd(value):
        def mutate(body):
            if body.get("padNet") == "GND":
                if value == "__MISSING__":
                    body.pop("padNet", None)
                else:
                    body["padNet"] = value
        return build(mutate)

    def nets(model):
        return sorted((pad.designator, pad.number, pad.net)
                      for pad in model.pads)

    # Fixture: 4 PAD_NET records, all padNet strings, 4 pads.
    # Base count 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_net_inputs == 0
    assert len(base.pads) == 4
    assert nets(base) == [("D1", "1", "$1N1"), ("D1", "2", "GND"),
                          ("R1", "1", "VCC"), ("R1", "2", "$1N1")]

    # Legal strings verbatim, uncounted, incl. empty.
    for legal in ("GND", "VCC", "$1N1", "NET-1", "Custom Net", ""):
        model = load_pcb(set_gnd(legal))
        assert model.malformed_check4_pad_net_inputs == 0, legal
        assert ("D1", "2", legal) in nets(model), legal

    # None/missing/"" are unset, uncounted (the old
    # str(... or "") already mapped all three to "").
    # Reference state for malformed.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_gnd(value))
        assert model.malformed_check4_pad_net_inputs == 0, value
        assert ("D1", "2", "") in nets(model), value
        if unset is None:
            unset = model
        assert nets(model) == nets(unset), value

    # Malformed padNet on the GND record: counted once,
    # fallback "", every pad net identical to unset.
    for bad in (123, True, 1.5, ["GND"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_gnd(bad))
        assert model.malformed_check4_pad_net_inputs == 1, bad
        assert nets(model) == nets(unset), bad

    # Per-record counting: all 4 consumed PAD_NET records
    # malformed counts 4, all pad nets "".
    model = load_pcb(build(
        lambda body: body.__setitem__("padNet", 123)))
    assert model.malformed_check4_pad_net_inputs == 4
    assert all(pad.net == "" for pad in model.pads)

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def board(pad_net_records, doc_type="PCB"):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "COMPONENT", "id": "comp1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": "comp1",
              "value": "R1"}),
            ({"type": "PAD", "id": "pad1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
        ] + pad_net_records)

    def pad_net_rec(value, head_id='["PAD_NET","comp1","1","pad1"]'):
        head = {"type": "PAD_NET"}
        if head_id is not None:
            head["id"] = head_id
        body = {} if value == "__MISSING__" else {"padNet": value}
        return (head, body)

    # Synthetic legal/malformed/unset on a linked pad.
    model = board([pad_net_rec("GND")])
    assert nets(model) == [("R1", "1", "GND")]
    assert model.malformed_check4_pad_net_inputs == 0
    for value in (None, "", "__MISSING__"):
        model = board([pad_net_rec(value)])
        assert nets(model) == [("R1", "1", "")], value
        assert model.malformed_check4_pad_net_inputs == 0, value
    for bad in (123, ["GND"], True, 0, False, []):
        model = board([pad_net_rec(bad)])
        assert nets(model) == [("R1", "1", "")], bad
        assert model.malformed_check4_pad_net_inputs == 1, bad

    # Unconsumed PAD_NET records are uncounted: non-PCB doc,
    # head id with < 4 parts, missing/malformed head id.
    model = board([pad_net_rec(123)], doc_type="FOOTPRINT")
    assert model.pads == []
    assert model.malformed_check4_pad_net_inputs == 0
    for head_id in ('["PAD_NET","comp1","1"]', None, "junk",
                    '["PAD_NET"]'):
        model = board([pad_net_rec(123, head_id=head_id)])
        assert model.pads == [], head_id
        assert model.malformed_check4_pad_net_inputs == 0, head_id
    # PAD_NET before any PCB DOCHEAD is likewise unconsumed.
    model = synth([pad_net_rec(123),
                   ({"type": "DOCHEAD"}, {"docType": "PCB"})])
    assert model.malformed_check4_pad_net_inputs == 0

    # Consumed but unlinked (no PAD/component to join): the
    # record was still read and stored, so it counts.
    model = synth([({"type": "DOCHEAD"}, {"docType": "PCB"}),
                   pad_net_rec(123)])
    assert model.pads == []
    assert model.malformed_check4_pad_net_inputs == 1

    # Duplicate pad link: each consumed record counts, last
    # write wins for the stored net.
    model = board([pad_net_rec(123), pad_net_rec("GND")])
    assert model.malformed_check4_pad_net_inputs == 1
    assert nets(model) == [("R1", "1", "GND")]
    model = board([pad_net_rec("GND"), pad_net_rec(123)])
    assert model.malformed_check4_pad_net_inputs == 1
    assert nets(model) == [("R1", "1", "")]

    # coverage key absent on clean input, nonzero-only on
    # mutations; cli delegates to check_production, same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_gnd(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_gnd(123)))["coverage"][key] == 1


def test_malformed_check4_designator_value_counted_not_guessed():
    # Round OX: ATTR Designator value is the component
    # designator joining BOM/PnP reconciliation and pad
    # attribution; empty drops the component entirely
    # (if not designator gate). A malformed non-string
    # previously str()-coerced silently into a distinct
    # designator (falsy values silently empty, dropping
    # the component). Now counted once per consumed ATTR
    # record (parentId non-empty, key == "Designator"; no
    # doc gate), fallback "" -- so a truthy malformed
    # value now drops the component, pinned below.
    key = "malformed_check4_designator_value_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_attr):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "ATTR":
                    body = dict(body)
                    mutate_attr(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_r1(value):
        def mutate(body):
            if (body.get("key") == "Designator"
                    and body.get("value") == "R1"):
                if value == "__MISSING__":
                    body.pop("value", None)
                else:
                    body["value"] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number)
                       for pad in model.pads))

    # Fixture: 29 ATTR records, all string key/parentId/
    # value; 6 Designator values but only 2 consumed
    # (D1/R1, the other 4 have empty parentId). Base 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_designator_value_inputs == 0
    assert state(base) == (["D1", "R1"],
                           [("D1", "1"), ("D1", "2"),
                            ("R1", "1"), ("R1", "2")])

    # Legal strings verbatim, uncounted. Empty is legal
    # unset: R1 component and its pads drop, D1 remains.
    for legal in ("R1", "R2", "R?", "Custom Ref"):
        model = load_pcb(set_r1(legal))
        assert model.malformed_check4_designator_value_inputs == 0, legal
        assert legal in state(model)[0], legal
        assert (legal, "1") in state(model)[1], legal
    model = load_pcb(set_r1(""))
    assert model.malformed_check4_designator_value_inputs == 0
    assert state(model) == (["D1"], [("D1", "1"), ("D1", "2")])

    # None/missing/"" are unset, uncounted (the old
    # str(... or "") already mapped all three to "" and
    # dropped the component). Reference for malformed.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_r1(value))
        assert model.malformed_check4_designator_value_inputs == 0, value
        assert state(model) == (["D1"],
                                [("D1", "1"), ("D1", "2")]), value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value

    # Malformed value on the R1 record: counted once,
    # fallback "", component+pads dropped, state
    # identical to unset (truthy malformed no longer
    # becomes a distinct designator).
    for bad in (123, True, 1.5, ["R1"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_r1(bad))
        assert model.malformed_check4_designator_value_inputs == 1, bad
        assert state(model) == state(unset), bad

    # Per-record counting: all 6 Designator records
    # malformed counts only the 2 consumed (4 empty-
    # parent records unconsumed), no components/pads.
    def all_designator_bad(body):
        if body.get("key") == "Designator":
            body["value"] = 123
    model = load_pcb(build(all_designator_bad))
    assert model.malformed_check4_designator_value_inputs == 2
    assert state(model) == ([], [])

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def attr(value, parent="comp1", attr_key="Designator"):
        body = {"key": attr_key, "parentId": parent}
        if value != "__MISSING__":
            body["value"] = value
        return ({"type": "ATTR"}, body)

    def board(attr_records):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "COMPONENT", "id": "comp1"},
             {"x": 0, "y": 0}),
        ] + attr_records + [
            ({"type": "PAD", "id": "pad1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
            ({"type": "PAD_NET",
              "id": '["PAD_NET","comp1","1","pad1"]'},
             {"padNet": "GND"}),
        ])

    # Synthetic legal/unset/malformed on a linked pad.
    model = board([attr("R1")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_designator_value_inputs == 0
    for value in (None, "", "__MISSING__"):
        model = board([attr(value)])
        assert state(model) == ([], []), value
        assert model.malformed_check4_designator_value_inputs == 0, value
    for bad in (123, ["R1"], True, 0, False, []):
        model = board([attr(bad)])
        assert state(model) == ([], []), bad
        assert model.malformed_check4_designator_value_inputs == 1, bad

    # Duplicates: setdefault, first record per parent
    # wins. A superseded duplicate was still consumed
    # (read), so a malformed duplicate counts even
    # though discarded; a malformed/unset first record
    # stores "" and a later legal record cannot rescue
    # the component.
    model = board([attr("R1"), attr("R2")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_designator_value_inputs == 0
    model = board([attr("R1"), attr(123)])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_designator_value_inputs == 1
    model = board([attr(123), attr("R2")])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 1
    model = board([attr(123), attr(456)])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 2
    for first in ("", None, "__MISSING__"):
        model = board([attr(first), attr("R2")])
        assert state(model) == ([], []), first
        assert model.malformed_check4_designator_value_inputs == 0, first

    # Unconsumed records are uncounted: non-Designator
    # key, non-string key, empty/missing/None/falsy
    # parentId. (No component joins either way.)
    model = board([attr(123, attr_key="Value")])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 0
    model = board([attr(123, attr_key=123)])
    assert model.malformed_check4_designator_value_inputs == 0
    for parent in ("", None, 0, False):
        model = board([attr(123, parent=parent)])
        assert state(model) == ([], []), parent
        assert model.malformed_check4_designator_value_inputs == 0, parent
    model = synth([
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
        ({"type": "ATTR"}, {"key": "Designator", "value": 123}),
    ])
    assert model.malformed_check4_designator_value_inputs == 0

    # Consumed but unlinked (parent never joins a
    # component): record was read and stored, counts.
    model = board([attr(123, parent="ghost")])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 1

    # ATTR has no doc gate: a Designator record under a
    # non-PCB doc, or before any DOCHEAD, is consumed
    # (and joins a later PCB component), so malformed
    # counts there too.
    model = synth([
        ({"type": "DOCHEAD"}, {"docType": "FOOTPRINT"}),
        attr("R9"),
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
    ])
    assert state(model) == (["R9"], [])
    assert model.malformed_check4_designator_value_inputs == 0
    model = synth([
        ({"type": "DOCHEAD"}, {"docType": "FOOTPRINT"}),
        attr(123),
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
    ])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 1
    model = synth([
        attr(123),
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
    ])
    assert state(model) == ([], [])
    assert model.malformed_check4_designator_value_inputs == 1

    # coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION), str(set_r1(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_r1(123)))["coverage"][key] == 1


def test_malformed_check4_pad_num_counted_not_guessed():
    # Round OY: PAD num is the fallback pad number
    # (PadSource.number = link number or raw number),
    # deciding pad attribution only when the PAD_NET
    # link number is empty. A malformed non-string
    # previously str()-coerced silently into a distinct
    # pad number (0 -> "0", None -> "None"; no or ""
    # erasure here). Now counted once per consumed PAD
    # record (pad id non-empty; no doc gate), fallback
    # "". None/missing/"" are unset, uncounted: null is
    # this format's unset marker and "None" was a str()
    # artifact, not a real pad number.
    key = "malformed_check4_pad_num_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_pad):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD":
                    body = dict(body)
                    mutate_pad(head, body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_pad(pad_id, value):
        def mutate(head, body):
            if head.get("id") == pad_id:
                if value == "__MISSING__":
                    body.pop("num", None)
                else:
                    body["num"] = value
        return build(mutate)

    def state(model):
        return sorted((pad.designator, pad.number)
                      for pad in model.pads)

    # Fixture: 4 PAD records, all string num ("1"/"2");
    # every PAD_NET link number is non-empty, so the
    # fallback never surfaces in fixture pad numbers.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_num_inputs == 0
    assert state(base) == [("D1", "1"), ("D1", "2"),
                           ("R1", "1"), ("R1", "2")]

    # One malformed num: counted once, pad numbers
    # unchanged (link number wins, fallback inert).
    model = load_pcb(set_pad("e8", 123))
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == state(base)
    # Legal/unset on the same record: uncounted.
    for value in ("1", "A1", "", None, "__MISSING__"):
        model = load_pcb(set_pad("e8", value))
        assert model.malformed_check4_pad_num_inputs == 0, value
        assert state(model) == state(base), value
    # Per-record counting: all 4 PAD nums malformed.
    model = load_pcb(build(
        lambda head, body: body.__setitem__("num", 123)))
    assert model.malformed_check4_pad_num_inputs == 4
    assert state(model) == state(base)

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def pad(value, pad_id="pad1", body_id=None):
        body = {"centerX": 0, "centerY": 0,
                "defaultPad": {"width": 10, "height": 10},
                "layerId": 1}
        if value != "__MISSING__":
            body["num"] = value
        if body_id is not None:
            body["id"] = body_id
        head = {"type": "PAD"}
        if pad_id is not None:
            head["id"] = pad_id
        return (head, body)

    def board(pad_records, link_number=""):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "COMPONENT", "id": "comp1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": "comp1",
              "value": "R1"}),
        ] + pad_records + [
            ({"type": "PAD_NET",
              "id": json.dumps(
                  ["PAD_NET", "comp1", link_number, "pad1"])},
             {"padNet": "GND"}),
        ])

    # Empty link number: fallback num decides. Legal
    # strings verbatim, uncounted.
    for legal in ("1", "A1", "Custom 9"):
        model = board([pad(legal)])
        assert model.malformed_check4_pad_num_inputs == 0, legal
        assert state(model) == [("R1", legal)], legal
    # None/missing/"" unset, uncounted, identical state
    # (pad present, number ""); reference for malformed.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = board([pad(value)])
        assert model.malformed_check4_pad_num_inputs == 0, value
        assert state(model) == [("R1", "")], value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value
    # Malformed: counted once, fallback "", state
    # identical to unset (falsy values included: they
    # previously became "0"/"False"/"[]").
    for bad in (123, True, 1.5, ["1"], {"x": 1},
                float("nan"), 0, False, []):
        model = board([pad(bad)])
        assert model.malformed_check4_pad_num_inputs == 1, bad
        assert state(model) == state(unset), bad
    # Non-empty link number wins over legal and
    # malformed fallback alike; malformed still counts
    # (record was consumed), attribution unchanged.
    model = board([pad("9")], link_number="7")
    assert model.malformed_check4_pad_num_inputs == 0
    assert state(model) == [("R1", "7")]
    model = board([pad(123)], link_number="7")
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "7")]

    # Duplicates: pads_raw overwrite, last record wins.
    # A superseded record was still consumed (read), so
    # malformed counts even though discarded.
    model = board([pad("9"), pad("8")])
    assert model.malformed_check4_pad_num_inputs == 0
    assert state(model) == [("R1", "8")]
    model = board([pad(123), pad("9")])
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "9")]
    model = board([pad("9"), pad(123)])
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "")]
    model = board([pad(123), pad(456)])
    assert model.malformed_check4_pad_num_inputs == 2
    assert state(model) == [("R1", "")]

    # Unconsumed records are uncounted: empty head id
    # (body id not consulted when head id present) and
    # no id anywhere. Body-id fallback is consumed.
    model = board([pad(123, pad_id="", body_id="pad1")])
    assert model.malformed_check4_pad_num_inputs == 0
    assert state(model) == []
    model = board([pad(123, pad_id=None)])
    assert model.malformed_check4_pad_num_inputs == 0
    assert state(model) == []
    model = board([pad(123, pad_id=None, body_id="pad1")])
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "")]

    # Consumed but unlinked (no PAD_NET, or link to a
    # component that never joins): num was read and
    # stored, counts.
    model = synth([({"type": "DOCHEAD"}, {"docType": "PCB"}),
                   pad(123)])
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == []
    model = synth([
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        pad(123),
        ({"type": "PAD_NET",
          "id": json.dumps(["PAD_NET", "ghost", "", "pad1"])},
         {"padNet": "GND"}),
    ])
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == []

    # PAD has no doc gate: a PAD under a non-PCB doc,
    # or before any DOCHEAD, is consumed (and joins a
    # later PCB component), so malformed counts there.
    tail = [
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
        ({"type": "ATTR"},
         {"key": "Designator", "parentId": "comp1",
          "value": "R1"}),
        ({"type": "PAD_NET",
          "id": json.dumps(["PAD_NET", "comp1", "", "pad1"])},
         {"padNet": "GND"}),
    ]
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}), pad("5")] + tail)
    assert model.malformed_check4_pad_num_inputs == 0
    assert state(model) == [("R1", "5")]
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}), pad(123)] + tail)
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "")]
    model = synth([pad(123)] + tail)
    assert model.malformed_check4_pad_num_inputs == 1
    assert state(model) == [("R1", "")]

    # coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_pad("e8", 123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_pad("e8", 123)))["coverage"][key] == 1



def test_malformed_check4_attr_parent_id_counted_not_guessed():
    # Round OZ: ATTR parentId is the Designator join
    # key deciding which component a designator attaches
    # to. A malformed non-string previously str()-coerced
    # silently into a distinct parent (123 -> "123" could
    # false-join a component with that id; falsy values
    # silently dropped the record). Now counted once per
    # consumed ATTR record (key == "Designator"; no doc
    # gate), fallback "" -- record unconsumed, same as
    # falsy/None/missing today. Non-Designator records
    # never read parentId for joining, so uncounted.
    key = "malformed_check4_attr_parent_id_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_attr):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "ATTR":
                    body = dict(body)
                    mutate_attr(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_r1_parent(value):
        def mutate(body):
            if (body.get("key") == "Designator"
                    and body.get("value") == "R1"):
                if value == "__MISSING__":
                    body.pop("parentId", None)
                else:
                    body["parentId"] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number)
                       for pad in model.pads))

    # Fixture: 29 ATTR records, all string parentId;
    # 6 Designator records (2 joined D1/R1, 4 empty
    # parent). Base 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_attr_parent_id_inputs == 0
    assert state(base) == (["D1", "R1"],
                           [("D1", "1"), ("D1", "2"),
                            ("R1", "1"), ("R1", "2")])

    # Legal strings verbatim, uncounted: a non-matching
    # legal parent simply does not join (R1 drops).
    model = load_pcb(set_r1_parent("ghost"))
    assert model.malformed_check4_attr_parent_id_inputs == 0
    assert state(model) == (["D1"], [("D1", "1"), ("D1", "2")])

    # None/missing/"" are unset, uncounted (the old
    # str(... or "") already mapped all three to "" and
    # dropped the record). Reference for malformed.
    unset = None
    for value in (None, "", "__MISSING__"):
        model = load_pcb(set_r1_parent(value))
        assert model.malformed_check4_attr_parent_id_inputs == 0, value
        assert state(model) == (["D1"],
                                [("D1", "1"), ("D1", "2")]), value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value

    # Malformed parentId on the R1 record: counted
    # once, fallback "", record unconsumed, state
    # identical to unset (no distinct/false parent).
    for bad in (123, True, 1.5, ["comp1"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_r1_parent(bad))
        assert model.malformed_check4_attr_parent_id_inputs == 1, bad
        assert state(model) == state(unset), bad

    # Per-record counting: all 6 Designator records
    # malformed counts 6 (each is consumed: key is
    # Designator, parentId read for joining), while
    # malformed parentId on every non-Designator record
    # counts 0 (never read for joining).
    def all_designator_bad(body):
        if body.get("key") == "Designator":
            body["parentId"] = 123
    model = load_pcb(build(all_designator_bad))
    assert model.malformed_check4_attr_parent_id_inputs == 6
    assert state(model) == ([], [])

    def all_other_bad(body):
        if body.get("key") != "Designator":
            body["parentId"] = 123
    model = load_pcb(build(all_other_bad))
    assert model.malformed_check4_attr_parent_id_inputs == 0
    assert state(model) == state(base)

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def attr(parent, value="R1", attr_key="Designator"):
        body = {"key": attr_key, "value": value}
        if parent != "__MISSING__":
            body["parentId"] = parent
        return ({"type": "ATTR"}, body)

    def board(attr_records, comp_id="comp1"):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
        ] + attr_records + [
            ({"type": "PAD", "id": "pad1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
            ({"type": "PAD_NET",
              "id": json.dumps(
                  ["PAD_NET", comp_id, "1", "pad1"])},
             {"padNet": "GND"}),
        ])

    # Synthetic legal/unset/malformed on a linked pad.
    model = board([attr("comp1")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr("ghost")])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    for value in (None, "", "__MISSING__"):
        model = board([attr(value)])
        assert state(model) == ([], []), value
        assert model.malformed_check4_attr_parent_id_inputs == 0, value
    for bad in (123, ["comp1"], True, 0, False, []):
        model = board([attr(bad)])
        assert state(model) == ([], []), bad
        assert model.malformed_check4_attr_parent_id_inputs == 1, bad

    # False-join pinned: component id "123" joins a
    # legal string parent "123", but an int parent 123
    # no longer coerces into it -- counted, no join.
    model = board([attr("123")], comp_id="123")
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr(123)], comp_id="123")
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1
    model = board([attr(True)], comp_id="True")
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1

    # Duplicates: setdefault, first stored record per
    # parent wins. A malformed record stores nothing
    # (fallback ""), so a later legal record rescues
    # the join -- unlike a malformed Designator value,
    # which stores "". A malformed record after a legal
    # one still counts (read before discard).
    model = board([attr("comp1"), attr("comp1", value="R2")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr("comp1"), attr(123, value="R2")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_attr_parent_id_inputs == 1
    model = board([attr(123), attr("comp1", value="R2")])
    assert state(model) == (["R2"], [("R2", "1")])
    assert model.malformed_check4_attr_parent_id_inputs == 1
    model = board([attr(123), attr(456)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 2
    for first in ("", None, "__MISSING__"):
        model = board([attr(first), attr("comp1", value="R2")])
        assert state(model) == (["R2"], [("R2", "1")]), first
        assert model.malformed_check4_attr_parent_id_inputs == 0, first

    # Unconsumed records are uncounted: non-Designator
    # key and non-string key (key is a pure gate, never
    # equals "Designator") never read parentId.
    model = board([attr(123, attr_key="Value")])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr(123, attr_key=123)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 0

    # Double-malformed record: parentId counted once;
    # the Designator value is never consumed (parent
    # fallback ""), so its counter stays 0.
    model = board([attr(123, value=456)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1
    assert model.malformed_check4_designator_value_inputs == 0

    # Consumed but unlinked (malformed parent matches
    # no component): record was read, counts.
    model = board([attr(999)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1

    # ATTR has no doc gate: a Designator record under a
    # non-PCB doc, or before any DOCHEAD, is consumed
    # (and joins a later PCB component), so malformed
    # counts there too.
    tail = [
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
    ]
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}),
                   attr("comp1", value="R9")] + tail)
    assert state(model) == (["R9"], [])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}),
                   attr(123)] + tail)
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1
    model = synth([attr("comp1", value="R9")] + tail)
    assert state(model) == (["R9"], [])
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = synth([attr(123)] + tail)
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_parent_id_inputs == 1

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_r1_parent(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_r1_parent(123)))["coverage"][key] == 1


def test_malformed_check4_attr_key_counted_not_guessed():
    # Round QQ: ATTR key is the gate keyed to exact
    # "Designator" deciding whether parentId/value are
    # read to attach a designator. A present non-string
    # key previously str()-coerced silently (123 ->
    # "123", None -> "None") with no disclosure. Now
    # legal strings verbatim; None/missing -> "" uncounted;
    # present non-string (incl. 0/False/[]/{}) counted
    # once per ATTR record at this site, fallback "".
    # No JSON non-string coerces to "Designator", so
    # output is unchanged for malformed keys.
    key = "malformed_check4_attr_key_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_attr):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "ATTR":
                    body = dict(body)
                    mutate_attr(body)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_r1_key(value):
        def mutate(body):
            if (body.get("key") == "Designator"
                    and body.get("value") == "R1"):
                if value == "__MISSING__":
                    body.pop("key", None)
                else:
                    body["key"] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number)
                       for pad in model.pads))

    # Fixture: 29 ATTR records, all legal string keys;
    # 6 Designator records. Base 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_attr_key_inputs == 0
    assert state(base) == (["D1", "R1"],
                           [("D1", "1"), ("D1", "2"),
                            ("R1", "1"), ("R1", "2")])

    # Legal key strings verbatim, uncounted: non-Designator
    # key leaves R1 unattached (same as before).
    model = load_pcb(set_r1_key("Value"))
    assert model.malformed_check4_attr_key_inputs == 0
    assert state(model) == (["D1"], [("D1", "1"), ("D1", "2")])
    model = load_pcb(set_r1_key(" Designator "))
    assert model.malformed_check4_attr_key_inputs == 0
    assert state(model) == (["D1"], [("D1", "1"), ("D1", "2")])

    # None/missing are unset, uncounted, same state as a
    # legal non-Designator key (record not consumed).
    unset = None
    for value in (None, "__MISSING__"):
        model = load_pcb(set_r1_key(value))
        assert model.malformed_check4_attr_key_inputs == 0, value
        assert state(model) == (["D1"],
                                [("D1", "1"), ("D1", "2")]), value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value

    # Present non-string keys on the R1 record: counted
    # once, fallback "", record not consumed; state
    # identical to unset (designator handling unchanged).
    for bad in (123, True, 1.5, ["Designator"], {"x": 1},
                float("nan"), 0, False, [], {}):
        model = load_pcb(set_r1_key(bad))
        assert model.malformed_check4_attr_key_inputs == 1, bad
        assert state(model) == state(unset), bad

    # Per-record counting: all ATTR records at this site
    # read key (no doc gate, no prior gate), so all 29
    # malformed keys count 29 and no designator joins.
    def all_attr_bad(body):
        body["key"] = 123
    model = load_pcb(build(all_attr_bad))
    assert model.malformed_check4_attr_key_inputs == 29
    assert state(model) == ([], [])

    # Non-Designator records mutated alone still count,
    # but designator handling unchanged (state == base):
    # 23 non-Designator of the 29 ATTR records.
    def non_designator_bad(body):
        if body.get("key") != "Designator":
            body["key"] = 123
    model = load_pcb(build(non_designator_bad))
    assert model.malformed_check4_attr_key_inputs == 23
    assert state(model) == state(base)

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def attr(parent, value="R1", attr_key="Designator"):
        body = {"value": value, "parentId": parent}
        if attr_key != "__MISSING__":
            body["key"] = attr_key
        return ({"type": "ATTR"}, body)

    def board(attr_records, comp_id="comp1"):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
        ] + attr_records + [
            ({"type": "PAD", "id": "pad1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
            ({"type": "PAD_NET",
              "id": json.dumps(
                  ["PAD_NET", comp_id, "1", "pad1"])},
             {"padNet": "GND"}),
        ])

    # Synthetic legal/unset/malformed on a linked pad.
    model = board([attr("comp1")])
    assert state(model) == (["R1"], [("R1", "1")])
    assert model.malformed_check4_attr_key_inputs == 0
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr("comp1", attr_key="Value")])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 0
    for value in (None, "__MISSING__"):
        model = board([attr("comp1", attr_key=value)])
        assert state(model) == ([], []), value
        assert model.malformed_check4_attr_key_inputs == 0, value
    for bad in (123, ["Designator"], True, 0, False, [], {},
                {"key": "Designator"}):
        model = board([attr("comp1", attr_key=bad)])
        assert state(model) == ([], []), bad
        assert model.malformed_check4_attr_key_inputs == 1, bad

    # Designator handling unchanged for legal records:
    # a legal "Designator" with malformed parentId still
    # reads parentId (parent counter 1, key counter 0);
    # malformed key is a pure gate, so parentId/value are
    # never read (their counters stay 0).
    model = board([attr(123)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 0
    assert model.malformed_check4_attr_parent_id_inputs == 1
    model = board([attr(123, attr_key=123)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 1
    assert model.malformed_check4_attr_parent_id_inputs == 0
    model = board([attr(123, value=456, attr_key=123)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 1
    assert model.malformed_check4_attr_parent_id_inputs == 0
    assert model.malformed_check4_designator_value_inputs == 0

    # Per-record counting on duplicates / multiple records:
    # two malformed keys count 2; a legal Designator after
    # a malformed one still joins, and vice versa; the
    # duplicate stored Designator still counts its own
    # legal key 0.
    model = board([attr(123, attr_key=123),
                   attr(123, attr_key=456)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 2
    model = board([attr("comp1", attr_key=123)])
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 1
    model = board([attr("comp1", attr_key=123),
                   attr("comp1", value="R2")])
    assert state(model) == (["R2"], [("R2", "1")])
    assert model.malformed_check4_attr_key_inputs == 1
    model = board([attr("comp1", value="R2"),
                   attr("comp1", attr_key=123)])
    assert state(model) == (["R2"], [("R2", "1")])
    assert model.malformed_check4_attr_key_inputs == 1

    # ATTR has no doc gate: a malformed-key ATTR under a
    # non-PCB doc or before any DOCHEAD is still read and
    # counted; legal Designator still joins.
    tail = [
        ({"type": "DOCHEAD"}, {"docType": "PCB"}),
        ({"type": "COMPONENT", "id": "comp1"}, {"x": 0, "y": 0}),
    ]
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}),
                   attr("comp1", value="R9", attr_key=123)] + tail)
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 1
    model = synth([attr("comp1", value="R9", attr_key=123)] + tail)
    assert state(model) == ([], [])
    assert model.malformed_check4_attr_key_inputs == 1
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}),
                   attr("comp1", value="R9")] + tail)
    assert state(model) == (["R9"], [])
    assert model.malformed_check4_attr_key_inputs == 0

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count (no cli whitelist on the check4 path).
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_r1_key(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_r1_key(123)))["coverage"][key] == 1


def test_malformed_check4_pad_net_component_id_counted_not_guessed():
    # Round PA: PAD_NET head-id component segment
    # parts[1] is the pad link's component join key. A
    # malformed non-string segment previously str()-
    # coerced silently into a distinct component (123 ->
    # "123", potentially false-joining that component;
    # no or "" here, so 0/False/[]/None became
    # "0"/"False"/"[]"/"None"). Now counted once per
    # consumed PAD_NET record (PCB doc, head id >= 4
    # parts), fallback "" -- link attaches to no
    # component, pad dropped. None segment is unset,
    # uncounted ("None" was a str() artifact).
    key = "malformed_check4_pad_net_component_id_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_parts):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD_NET":
                    parts = json.loads(head["id"])
                    mutate_parts(parts, body)
                    head = dict(head)
                    head["id"] = json.dumps(parts)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_gnd_seg(value):
        # GND record is D1 pad "2" (pad e15).
        def mutate(parts, body):
            if body.get("padNet") == "GND":
                parts[1] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number, pad.net)
                       for pad in model.pads))

    # Fixture: 4 PAD_NET records, all string component
    # segments, 4 pads. Base count 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_net_component_id_inputs == 0
    assert state(base) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("D1", "2", "GND"),
         ("R1", "1", "VCC"), ("R1", "2", "$1N1")])

    # Legal non-matching segment verbatim, uncounted:
    # link joins no component, D1 pad "2" drops.
    model = load_pcb(set_gnd_seg("ghost"))
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    assert state(model) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("R1", "1", "VCC"),
         ("R1", "2", "$1N1")])

    # ""/None are unset, uncounted, identical dropped
    # state. Reference for malformed.
    unset = None
    for value in ("", None):
        model = load_pcb(set_gnd_seg(value))
        assert model.malformed_check4_pad_net_component_id_inputs == 0, value
        assert state(model)[1] == [
            ("D1", "1", "$1N1"), ("R1", "1", "VCC"),
            ("R1", "2", "$1N1")], value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value

    # Malformed segment on the GND record: counted
    # once, fallback "", state identical to unset (no
    # distinct/false component).
    for bad in (123, True, 1.5, ["comp1"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_gnd_seg(bad))
        assert model.malformed_check4_pad_net_component_id_inputs == 1, bad
        assert state(model) == state(unset), bad

    # Per-record counting: all 4 consumed PAD_NET
    # records malformed counts 4, no pads (components
    # themselves still join their designators).
    def all_bad(parts, body):
        parts[1] = 123
    model = load_pcb(build(all_bad))
    assert model.malformed_check4_pad_net_component_id_inputs == 4
    assert state(model) == (["D1", "R1"], [])

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def pad_net_rec(seg, pad_net="GND", head_id=None):
        if head_id is None:
            head_id = json.dumps(["PAD_NET", seg, "1", "pad1"])
        head = {"type": "PAD_NET"}
        if head_id is not False:
            head["id"] = head_id
        return (head, {"padNet": pad_net})

    def board(pad_net_records, comp_id="comp1",
              doc_type="PCB"):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": comp_id,
              "value": "R1"}),
            ({"type": "PAD", "id": "pad1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
        ] + pad_net_records)

    # Synthetic legal/unset/malformed on a linked pad.
    model = board([pad_net_rec("comp1")])
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    for value in ("ghost", "", None):
        model = board([pad_net_rec(value)])
        assert state(model) == (["R1"], []), value
        assert model.malformed_check4_pad_net_component_id_inputs == 0, value
    for bad in (123, ["comp1"], True, 0, False, []):
        model = board([pad_net_rec(bad)])
        assert state(model) == (["R1"], []), bad
        assert model.malformed_check4_pad_net_component_id_inputs == 1, bad

    # False-join pinned: component id "123" joins a
    # legal string segment "123", but an int segment
    # 123 no longer coerces into it -- counted, no pad.
    # True/0 vs "True"/"0" likewise.
    model = board([pad_net_rec("123")], comp_id="123")
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    for comp_id, seg in (("123", 123), ("True", True),
                         ("0", 0), ("None", None)):
        model = board([pad_net_rec(seg)], comp_id=comp_id)
        assert state(model) == (["R1"], []), (comp_id, seg)
        assert model.malformed_check4_pad_net_component_id_inputs == (
            0 if seg is None else 1), (comp_id, seg)

    # Duplicates: last write wins for the stored link.
    # A malformed record still stores (segment ""), so
    # it overwrites an earlier legal link; a later
    # legal record rescues. Each consumed record
    # counts. None stores "" too, uncounted.
    model = board([pad_net_rec("comp1"), pad_net_rec(123)])
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert state(model) == (["R1"], [])
    model = board([pad_net_rec(123), pad_net_rec("comp1")])
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec(123), pad_net_rec(456)])
    assert model.malformed_check4_pad_net_component_id_inputs == 2
    assert state(model) == (["R1"], [])
    model = board([pad_net_rec(None), pad_net_rec("comp1")])
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec("comp1"), pad_net_rec(None)])
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    assert state(model) == (["R1"], [])

    # Unconsumed PAD_NET records are uncounted: non-PCB
    # doc, head id with < 4 parts, missing/malformed
    # head id, before any PCB DOCHEAD.
    model = board([pad_net_rec(123)], doc_type="FOOTPRINT")
    assert model.pads == []
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    for head_id in (json.dumps(["PAD_NET", 123, "1"]),
                    json.dumps(["PAD_NET", 123]),
                    False, "junk", "[not json"):
        model = board([pad_net_rec(123, head_id=head_id)])
        assert model.pads == [], head_id
        assert model.malformed_check4_pad_net_component_id_inputs == 0, head_id
    model = synth([pad_net_rec(123),
                   ({"type": "DOCHEAD"}, {"docType": "PCB"})])
    assert model.malformed_check4_pad_net_component_id_inputs == 0

    # Consumed but unlinked (no PAD/component to join):
    # the record was still read and stored, so it
    # counts. Extra head-id parts (>= 5) still consume.
    model = synth([({"type": "DOCHEAD"}, {"docType": "PCB"}),
                   pad_net_rec(123)])
    assert model.pads == []
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    model = board([pad_net_rec(
        123, head_id=json.dumps(
            ["PAD_NET", 123, "1", "pad1", "extra"]))])
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert state(model) == (["R1"], [])
    model = board([pad_net_rec(
        "comp1", head_id=json.dumps(
            ["PAD_NET", "comp1", "1", "pad1", "extra"]))])
    assert model.malformed_check4_pad_net_component_id_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])

    # Double-malformed record: segment and padNet are
    # read independently on a consumed record, so both
    # counters count once (unlike ATTR parentId, whose
    # fallback leaves the value unconsumed).
    model = board([pad_net_rec(123, pad_net=456)])
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert model.malformed_check4_pad_net_inputs == 1
    assert state(model) == (["R1"], [])

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_gnd_seg(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_gnd_seg(123)))["coverage"][key] == 1


def test_malformed_check4_pad_net_pad_id_counted_not_guessed():
    # Round PB: PAD_NET head-id pad segment parts[3] is
    # the dict join key to PAD geometry (pad_nets[pad_id]
    # is looked up against pads_raw keyed by PAD record
    # id). A malformed non-string segment previously str()-
    # coerced silently into a distinct pad key (123 ->
    # "123", potentially false-joining that PAD's
    # geometry; no or "" here, so 0/False/[]/None became
    # "0"/"False"/"[]"/"None"). Now counted once per
    # consumed PAD_NET record (PCB doc, head id >= 4
    # parts), fallback "" -- stored under the empty key,
    # which no PAD record matches (PAD skips empty ids),
    # so the link attaches to no pad and is dropped. None
    # segment is unset, uncounted ("None" was a str()
    # artifact). Unlike PA component, a malformed pad-id
    # record cannot overwrite a legal link for a real pad.
    key = "malformed_check4_pad_net_pad_id_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_parts):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD_NET":
                    parts = json.loads(head["id"])
                    mutate_parts(parts, body)
                    head = dict(head)
                    head["id"] = json.dumps(parts)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_gnd_pad(value):
        # GND record is D1 pad "2" (pad e15).
        def mutate(parts, body):
            if body.get("padNet") == "GND":
                parts[3] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number, pad.net)
                       for pad in model.pads))

    # Fixture: 4 PAD_NET records, all string pad
    # segments, 4 pads. Base count 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_net_pad_id_inputs == 0
    assert state(base) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("D1", "2", "GND"),
         ("R1", "1", "VCC"), ("R1", "2", "$1N1")])

    # Legal non-matching segment verbatim, uncounted:
    # link maps to no PAD record, D1 pad "2" drops.
    model = load_pcb(set_gnd_pad("ghost"))
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    assert state(model) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("R1", "1", "VCC"),
         ("R1", "2", "$1N1")])

    # ""/None are unset, uncounted, identical dropped
    # state. Reference for malformed.
    unset = None
    for value in ("", None):
        model = load_pcb(set_gnd_pad(value))
        assert model.malformed_check4_pad_net_pad_id_inputs == 0, value
        assert state(model)[1] == [
            ("D1", "1", "$1N1"), ("R1", "1", "VCC"),
            ("R1", "2", "$1N1")], value
        if unset is None:
            unset = model
        assert state(model) == state(unset), value

    # Malformed segment on the GND record: counted
    # once, fallback "", state identical to unset (no
    # distinct/false PAD key).
    for bad in (123, True, 1.5, ["e15"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_gnd_pad(bad))
        assert model.malformed_check4_pad_net_pad_id_inputs == 1, bad
        assert state(model) == state(unset), bad

    # Per-record counting: all 4 consumed PAD_NET
    # records malformed counts 4, no pads (components
    # themselves still join their designators).
    def all_bad(parts, body):
        parts[3] = 123
    model = load_pcb(build(all_bad))
    assert model.malformed_check4_pad_net_pad_id_inputs == 4
    assert state(model) == (["D1", "R1"], [])

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def pad_net_rec(pad_seg, comp_seg="comp1", pad_net="GND",
                    head_id=None):
        if head_id is None:
            head_id = json.dumps(
                ["PAD_NET", comp_seg, "1", pad_seg])
        head = {"type": "PAD_NET"}
        if head_id is not False:
            head["id"] = head_id
        return (head, {"padNet": pad_net})

    def board(pad_net_records, pad_id="pad1", comp_id="comp1",
              doc_type="PCB"):
        return synth([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": comp_id,
              "value": "R1"}),
            ({"type": "PAD", "id": pad_id},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
        ] + pad_net_records)

    # Synthetic legal/unset/malformed on a linked pad.
    model = board([pad_net_rec("pad1")])
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    for value in ("ghost", "", None):
        model = board([pad_net_rec(value)])
        assert state(model) == (["R1"], []), value
        assert model.malformed_check4_pad_net_pad_id_inputs == 0, value
    for bad in (123, ["pad1"], True, 0, False, []):
        model = board([pad_net_rec(bad)])
        assert state(model) == (["R1"], []), bad
        assert model.malformed_check4_pad_net_pad_id_inputs == 1, bad

    # False-join pinned: PAD id "pad1" joins the legal
    # string segment "pad1", while an int/other non-string
    # segment does not coerce into it -- counted, link
    # dropped. Likewise "123"/123, "True"/True, "0"/0,
    # "None"/None, and a list coerced to a PAD id.
    for pad_id, seg in (("pad1", "pad1"), ("123", "123"),
                        ("True", "True"), ("0", "0"),
                        ("None", "None"),
                        ("['pad1']", "['pad1']")):
        model = board([pad_net_rec(seg)], pad_id=pad_id)
        assert state(model) == (
            ["R1"], [("R1", "1", "GND")]), (pad_id, seg)
        assert model.malformed_check4_pad_net_pad_id_inputs == 0, (
            pad_id, seg)
    for pad_id, seg in (("123", 123), ("True", True),
                        ("0", 0), ("1.5", 1.5),
                        ("['pad1']", ["pad1"]),
                        ("{'x': 1}", {"x": 1}),
                        ("None", None)):
        model = board([pad_net_rec(seg)], pad_id=pad_id)
        assert state(model) == (["R1"], []), (pad_id, seg)
        assert model.malformed_check4_pad_net_pad_id_inputs == (
            0 if seg is None else 1), (pad_id, seg)

    # Empty pad id PAD record is skipped (not in pads_raw),
    # so even the "" fallback key cannot attach it.
    model = board([pad_net_rec(123)], pad_id="")
    assert state(model) == (["R1"], [])
    assert model.malformed_check4_pad_net_pad_id_inputs == 1

    # Duplicates: malformed records store under the ""
    # key, so they cannot overwrite a legal link for a
    # real pad. Two malformed records overwrite each
    # other under "" but each consumed record counts.
    # None stores "" too, uncounted, also non-overwriting.
    model = board([pad_net_rec("pad1"), pad_net_rec(123)])
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec(123), pad_net_rec("pad1")])
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec(123), pad_net_rec(456)])
    assert model.malformed_check4_pad_net_pad_id_inputs == 2
    assert state(model) == (["R1"], [])
    model = board([pad_net_rec(None), pad_net_rec("pad1")])
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec("pad1"), pad_net_rec(None)])
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])

    # Unconsumed PAD_NET records are uncounted: non-PCB
    # doc, head id with < 4 parts, missing/malformed
    # head id, before any PCB DOCHEAD.
    model = board([pad_net_rec(123)], doc_type="FOOTPRINT")
    assert model.pads == []
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    for head_id in (json.dumps(["PAD_NET", "comp1", "1"]),
                    json.dumps(["PAD_NET", "comp1"]),
                    False, "junk", "[not json"):
        model = board([pad_net_rec(123, head_id=head_id)])
        assert model.pads == [], head_id
        assert model.malformed_check4_pad_net_pad_id_inputs == 0, head_id
    model = synth([pad_net_rec(123),
                   ({"type": "DOCHEAD"}, {"docType": "PCB"})])
    assert model.malformed_check4_pad_net_pad_id_inputs == 0

    # Consumed but unlinked (no PAD/component to join):
    # the record was still read and stored, so it
    # counts. Extra head-id parts (>= 5) still consume.
    model = synth([({"type": "DOCHEAD"}, {"docType": "PCB"}),
                   pad_net_rec(123)])
    assert model.pads == []
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    model = board([pad_net_rec(
        123, head_id=json.dumps(
            ["PAD_NET", "comp1", "1", 123, "extra"]))])
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    assert state(model) == (["R1"], [])
    model = board([pad_net_rec(
        "pad1", head_id=json.dumps(
            ["PAD_NET", "comp1", "1", "pad1", "extra"]))])
    assert model.malformed_check4_pad_net_pad_id_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])

    # Double-malformed record with parts[1] and padNet:
    # each field is read independently on a consumed
    # record, so all three counters count once.
    model = board([pad_net_rec(123, comp_seg=456, pad_net=789)])
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert model.malformed_check4_pad_net_inputs == 1
    assert state(model) == (["R1"], [])

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_gnd_pad(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_gnd_pad(123)))["coverage"][key] == 1


def test_malformed_check4_pad_net_number_counted_not_guessed():
    # Round PC: PAD_NET head-id number segment parts[2]
    # is the link number: PadSource.number = number or
    # PAD num, so a non-empty link number decides pad
    # discovery/labels and an empty one falls back to
    # the PAD record's num. A malformed non-string
    # segment previously str()-coerced silently into a
    # distinct pad number (123 -> "123"; no or "" here,
    # so 0/False/[]/None became "0"/"False"/"[]"/"None"),
    # and the coerced value is always truthy, so it
    # blocked the PAD num fallback. Now counted once per
    # consumed PAD_NET record (PCB doc, head id >= 4
    # parts), fallback "" -- the empty link number then
    # falls back to PAD num via number or ..., pinned
    # below. None segment is unset, uncounted ("None"
    # was a str() artifact that blocked the fallback).
    # Unlike PB pad-id, a malformed/None record stores
    # under the same pad key, so it overwrites an
    # earlier legal link for that pad (last write wins).
    key = "malformed_check4_pad_net_number_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate_parts):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD_NET":
                    parts = json.loads(head["id"])
                    mutate_parts(parts, body)
                    head = dict(head)
                    head["id"] = json.dumps(parts)
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    def set_gnd_number(value):
        # GND record is D1 pad "2" (pad e15, PAD num "2",
        # link number "2" in the fixture).
        def mutate(parts, body):
            if body.get("padNet") == "GND":
                parts[2] = value
        return build(mutate)

    def state(model):
        return (sorted(c.designator
                       for c in model.components.values()),
                sorted((pad.designator, pad.number, pad.net)
                       for pad in model.pads))

    # Fixture: 4 PAD_NET records, all string number
    # segments, 4 pads. Base count 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_net_number_inputs == 0
    assert state(base) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("D1", "2", "GND"),
         ("R1", "1", "VCC"), ("R1", "2", "$1N1")])

    # Legal distinct number verbatim, uncounted: it
    # wins over the PAD num fallback.
    model = load_pcb(set_gnd_number("9"))
    assert model.malformed_check4_pad_net_number_inputs == 0
    assert state(model) == (
        ["D1", "R1"],
        [("D1", "1", "$1N1"), ("D1", "9", "GND"),
         ("R1", "1", "VCC"), ("R1", "2", "$1N1")])

    # ""/None are unset, uncounted: empty link number
    # falls back to PAD num "2", state identical to
    # base. Reference for malformed.
    for value in ("", None):
        model = load_pcb(set_gnd_number(value))
        assert model.malformed_check4_pad_net_number_inputs == 0, value
        assert state(model) == state(base), value

    # Malformed segment on the GND record: counted
    # once, fallback "" -> PAD num "2", state identical
    # to base/unset (no distinct coerced pad number,
    # fallback no longer blocked).
    for bad in (123, True, 1.5, ["2"], {"x": 1},
                float("nan"), 0, False, []):
        model = load_pcb(set_gnd_number(bad))
        assert model.malformed_check4_pad_net_number_inputs == 1, bad
        assert state(model) == state(base), bad

    # Per-record counting: all 4 consumed PAD_NET
    # records malformed counts 4; every pad falls back
    # to its PAD num, which equals the fixture link
    # number, so state is unchanged.
    def all_bad(parts, body):
        parts[2] = 123
    model = load_pcb(build(all_bad))
    assert model.malformed_check4_pad_net_number_inputs == 4
    assert state(model) == state(base)

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def pad_net_rec(num_seg, comp_seg="comp1", pad_seg="pad1",
                    pad_net="GND", head_id=None):
        if head_id is None:
            head_id = json.dumps(
                ["PAD_NET", comp_seg, num_seg, pad_seg])
        head = {"type": "PAD_NET"}
        if head_id is not False:
            head["id"] = head_id
        return (head, {"padNet": pad_net})

    def board(pad_net_records, pad_num="7", pad_id="pad1",
              comp_id="comp1", doc_type="PCB"):
        # PAD num "7" deliberately differs from the link
        # numbers below so the fallback is observable.
        return synth([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": comp_id,
              "value": "R1"}),
            ({"type": "PAD", "id": pad_id},
             {"num": pad_num, "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
        ] + pad_net_records)

    # Synthetic legal/unset/malformed on a linked pad:
    # legal link number wins, ""/None/malformed fall
    # back to PAD num "7" (malformed counted, None not).
    for value, number, count in (("1", "1", 0), ("9", "9", 0),
                                 ("", "7", 0), (None, "7", 0)):
        model = board([pad_net_rec(value)])
        assert state(model) == (
            ["R1"], [("R1", number, "GND")]), value
        assert model.malformed_check4_pad_net_number_inputs == count, value
    for bad in (123, ["1"], {"x": 1}, True, 1.5, 0, False, []):
        model = board([pad_net_rec(bad)])
        assert state(model) == (["R1"], [("R1", "7", "GND")]), bad
        assert model.malformed_check4_pad_net_number_inputs == 1, bad

    # Fallback target itself empty/malformed: empty PAD
    # num leaves number "" (pad still joins); malformed
    # PAD num counts on its own counter (Round OY) and
    # likewise leaves "" -- neither is guessed back.
    model = board([pad_net_rec(123)], pad_num="")
    assert state(model) == (["R1"], [("R1", "", "GND")])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert model.malformed_check4_pad_num_inputs == 0
    model = board([pad_net_rec(None)], pad_num="")
    assert state(model) == (["R1"], [("R1", "", "GND")])
    assert model.malformed_check4_pad_net_number_inputs == 0
    model = board([pad_net_rec(123)], pad_num=8)
    assert state(model) == (["R1"], [("R1", "", "GND")])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert model.malformed_check4_pad_num_inputs == 1
    # Legal link number still wins over a malformed PAD
    # num; the num was consumed, so it still counts.
    model = board([pad_net_rec("1")], pad_num=8)
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    assert model.malformed_check4_pad_net_number_inputs == 0
    assert model.malformed_check4_pad_num_inputs == 1

    # Duplicates (overwrite, same pad key, last write
    # wins): a malformed/None record overwrites an
    # earlier legal link with the "" fallback, unlike
    # PB pad-id. Each consumed record counts.
    model = board([pad_net_rec("1"), pad_net_rec(123)])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert state(model) == (["R1"], [("R1", "7", "GND")])
    model = board([pad_net_rec(123), pad_net_rec("1")])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec(123), pad_net_rec(456)])
    assert model.malformed_check4_pad_net_number_inputs == 2
    assert state(model) == (["R1"], [("R1", "7", "GND")])
    model = board([pad_net_rec(None), pad_net_rec("1")])
    assert model.malformed_check4_pad_net_number_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])
    model = board([pad_net_rec("1"), pad_net_rec(None)])
    assert model.malformed_check4_pad_net_number_inputs == 0
    assert state(model) == (["R1"], [("R1", "7", "GND")])

    # Unconsumed PAD_NET records are uncounted: non-PCB
    # doc, head id with < 4 parts, missing/malformed
    # head id, before any PCB DOCHEAD.
    model = board([pad_net_rec(123)], doc_type="FOOTPRINT")
    assert model.pads == []
    assert model.malformed_check4_pad_net_number_inputs == 0
    for head_id in (json.dumps(["PAD_NET", "comp1", 123]),
                    json.dumps(["PAD_NET", "comp1"]),
                    False, "junk", "[not json"):
        model = board([pad_net_rec(123, head_id=head_id)])
        assert model.pads == [], head_id
        assert model.malformed_check4_pad_net_number_inputs == 0, head_id
    model = synth([pad_net_rec(123),
                   ({"type": "DOCHEAD"}, {"docType": "PCB"})])
    assert model.malformed_check4_pad_net_number_inputs == 0

    # Consumed but unlinked (no PAD/component to join):
    # the record was still read and stored, so it
    # counts. Extra head-id parts (>= 5) still consume.
    model = synth([({"type": "DOCHEAD"}, {"docType": "PCB"}),
                   pad_net_rec(123)])
    assert model.pads == []
    assert model.malformed_check4_pad_net_number_inputs == 1
    model = board([pad_net_rec(
        123, head_id=json.dumps(
            ["PAD_NET", "comp1", 123, "pad1", "extra"]))])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert state(model) == (["R1"], [("R1", "7", "GND")])
    model = board([pad_net_rec(
        "1", head_id=json.dumps(
            ["PAD_NET", "comp1", "1", "pad1", "extra"]))])
    assert model.malformed_check4_pad_net_number_inputs == 0
    assert state(model) == (["R1"], [("R1", "1", "GND")])

    # Double-malformed records: parts[1], parts[2],
    # parts[3] and padNet are read independently on a
    # consumed record, so each counter counts once.
    model = board([pad_net_rec(123, comp_seg=456,
                               pad_seg=789, pad_net=101112)])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert model.malformed_check4_pad_net_component_id_inputs == 1
    assert model.malformed_check4_pad_net_pad_id_inputs == 1
    assert model.malformed_check4_pad_net_inputs == 1
    assert state(model) == (["R1"], [])
    # Number + padNet malformed only: pad still joins,
    # number falls back to PAD num, net falls back "".
    model = board([pad_net_rec(123, pad_net=789)])
    assert model.malformed_check4_pad_net_number_inputs == 1
    assert model.malformed_check4_pad_net_inputs == 1
    assert state(model) == (["R1"], [("R1", "7", "")])

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(set_gnd_number(123)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        set_gnd_number(123)))["coverage"][key] == 1


def test_malformed_check4_layer_head_id_counted_not_guessed():
    # Round PD: LAYER head-id layer part parts[1] is the
    # fallback layer id (unset/fallback into _layer_id
    # for body layerId), i.e. the layers dict key feeding
    # copper classification/Gerber mapping. Legal values
    # are integers, so the legal rule follows _layer_id
    # (non-bool int/integral finite float, str(int(...))),
    # not the PA/PB/PC string rule. A malformed part
    # previously str()-coerced silently ("1" -> "1"
    # false-joined layer 1 and overwrote its definition;
    # True/1.5/["1"]/None became distinct keys; legal
    # float 1.0 became distinct key "1.0"). Now counted
    # once per actually-consumed record -- only when
    # body layerId is unset/malformed; a legal body
    # layerId leaves the head part unused and uncounted
    # -- fallback "" (layer not stored, never overwrites
    # a real definition). None/missing part is unset,
    # uncounted. The LAYER branch has no doc_type gate
    # (pre-existing semantics), so non-PCB/pre-DOCHEAD
    # records are consumed and counted the same way.
    key = "malformed_check4_layer_head_id_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def build(mutate):
        # mutate(parts, body, doc_type) -> bool changed
        out = []
        doc_type = ""
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "DOCHEAD":
                    doc_type = body.get("docType", "")
                if head.get("type") == "LAYER":
                    parts = json.loads(head["id"])
                    if mutate(parts, body, doc_type):
                        head = dict(head)
                        head["id"] = json.dumps(parts)
                        line = (json.dumps(head) + "||"
                                + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    # Fixture census: 169 LAYER records, all int head
    # parts; 109 in FOOTPRINT docs have no body layerId
    # (head part is the sole source, consumed), 60 in
    # the PCB doc have a legal body layerId agreeing
    # with the head part (head part unused). Base 0.
    base = load_pcb(PCB)
    assert base.malformed_check4_layer_head_id_inputs == 0
    assert base.layers["1"] == {"layerType": "TOP",
                                "layerName": "Top Layer"}

    # Every head part stringified: only the 109 consumed
    # (body-unset) records count; the 60 body-legal
    # records still define their layers, incl. "1".
    def stringify_all(parts, body, doc_type):
        parts[1] = str(parts[1])
        return True
    model = load_pcb(build(stringify_all))
    assert model.malformed_check4_layer_head_id_inputs == 109
    assert model.layers["1"] == base.layers["1"]

    # Head part junked only where body layerId is legal:
    # never consumed, uncounted, layers byte-identical
    # to base.
    def junk_unconsumed(parts, body, doc_type):
        if body.get("layerId") is None:
            return False
        parts[1] = "junk"
        return True
    model = load_pcb(build(junk_unconsumed))
    assert model.malformed_check4_layer_head_id_inputs == 0
    assert model.layers == base.layers

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def layer_rec(part, body_extra=None, head_id=None,
                  layer_name="Top Layer"):
        body = {"layerType": "TOP", "layerName": layer_name}
        if body_extra:
            body.update(body_extra)
        if head_id is None:
            head_id = json.dumps(["LAYER", part])
        head = {"type": "LAYER"}
        if head_id is not False:
            head["id"] = head_id
        return (head, body)

    # Legal head parts (body unset): stored under the
    # normalized integer string, uncounted. 1.0 -> "1"
    # (was distinct key "1.0" before); 0/-1/huge int
    # are legal layer ids as in _layer_id.
    for part, layer_key in ((1, "1"), (1.0, "1"), (0, "0"),
                            (-1, "-1"), (10 ** 30, str(10 ** 30))):
        model = synth([layer_rec(part)])
        assert list(model.layers) == [layer_key], part
        assert model.malformed_check4_layer_head_id_inputs == 0, part

    # None/missing part, short/missing/unparseable head
    # id (body unset): unset, uncounted, layer not
    # stored ("None" was a str() artifact).
    for head_id in (json.dumps(["LAYER", None]),
                    json.dumps(["LAYER"]), False, "junk",
                    "[not json"):
        model = synth([layer_rec(None, head_id=head_id)])
        assert model.layers == {}, head_id
        assert model.malformed_check4_layer_head_id_inputs == 0, head_id

    # Malformed head part (body unset): counted once,
    # fallback "" -- layer not stored, no coerced key.
    for bad in ("1", "junk", True, False, 1.5, ["1"],
                {"x": 1}, float("nan"), float("inf")):
        model = synth([layer_rec(bad)])
        assert model.layers == {}, bad
        assert model.malformed_check4_layer_head_id_inputs == 1, bad

    # False-join blocked: a malformed "1" record no
    # longer overwrites the real layer 1 definition
    # (either order); it counts and stores nothing.
    model = synth([layer_rec(1),
                   layer_rec("1", layer_name="Fake")])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.layers["1"]["layerName"] == "Top Layer"
    model = synth([layer_rec("1", layer_name="Fake"),
                   layer_rec(1)])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.layers["1"]["layerName"] == "Top Layer"

    # Consumption rule: legal body layerId (int or
    # integral float) leaves a malformed head part
    # unused and uncounted; stored under the body id.
    for body_id in (5, 5.0):
        model = synth([layer_rec("junk",
                                 {"layerId": body_id})])
        assert list(model.layers) == ["5"], body_id
        assert model.malformed_check4_layer_head_id_inputs == 0
        assert model.malformed_check4_layer_id_inputs == 0

    # Body layerId malformed: head part is the fallback
    # and is consumed. Legal head stores the layer
    # (body counts on its own counter); malformed head
    # counts too and the layer is not stored.
    model = synth([layer_rec(7, {"layerId": "junk"})])
    assert list(model.layers) == ["7"]
    assert model.malformed_check4_layer_head_id_inputs == 0
    assert model.malformed_check4_layer_id_inputs == 1
    model = synth([layer_rec("1", {"layerId": "junk"})])
    assert model.layers == {}
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.malformed_check4_layer_id_inputs == 1
    # Explicit body None is unset: head consumed, body
    # uncounted.
    model = synth([layer_rec("1", {"layerId": None})])
    assert model.layers == {}
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.malformed_check4_layer_id_inputs == 0

    # Duplicates: each consumed malformed record counts;
    # a body-legal twin of a malformed record does not.
    model = synth([layer_rec("1"), layer_rec("1")])
    assert model.malformed_check4_layer_head_id_inputs == 2
    assert model.layers == {}
    model = synth([layer_rec("1"),
                   layer_rec("1", {"layerId": 1})])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert list(model.layers) == ["1"]

    # Extra head-id parts still consume parts[1].
    model = synth([layer_rec(
        None, head_id=json.dumps(["LAYER", "1", "extra"]))])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.layers == {}
    model = synth([layer_rec(
        None, head_id=json.dumps(["LAYER", 1, "extra"]))])
    assert model.malformed_check4_layer_head_id_inputs == 0
    assert list(model.layers) == ["1"]

    # No doc_type gate on the LAYER branch (pre-existing
    # semantics, unchanged): non-PCB doc and pre-DOCHEAD
    # records are consumed and counted.
    model = synth([({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT"}),
                   layer_rec("1")])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.layers == {}
    model = synth([layer_rec("1"),
                   ({"type": "DOCHEAD"}, {"docType": "PCB"})])
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.layers == {}

    # Double-malformed with layerType/layerName: they
    # are read only when the layer is stored. Head
    # malformed (not stored): type/name uncounted.
    # Stored via legal head or legal body: type/name
    # each count once, head counts only if consumed.
    bad_type_name = {"layerType": 123, "layerName": 456}
    model = synth([layer_rec("junk", bad_type_name)])
    assert model.layers == {}
    assert model.malformed_check4_layer_head_id_inputs == 1
    assert model.malformed_check4_layer_type_inputs == 0
    assert model.malformed_check4_layer_name_inputs == 0
    model = synth([layer_rec(7, dict(bad_type_name,
                                     layerId="junk"))])
    assert list(model.layers) == ["7"]
    assert model.malformed_check4_layer_head_id_inputs == 0
    assert model.malformed_check4_layer_id_inputs == 1
    assert model.malformed_check4_layer_type_inputs == 1
    assert model.malformed_check4_layer_name_inputs == 1
    model = synth([layer_rec("junk", dict(bad_type_name,
                                          layerId=5))])
    assert list(model.layers) == ["5"]
    assert model.malformed_check4_layer_head_id_inputs == 0
    assert model.malformed_check4_layer_type_inputs == 1
    assert model.malformed_check4_layer_name_inputs == 1

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty = check_production(str(PRODUCTION),
                             str(build(stringify_all)))
    assert dirty["coverage"][key] == 109, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        build(stringify_all)))["coverage"][key] == 109


def test_malformed_check4_pad_id_counted_not_guessed():
    # Round PE: PAD record id (head id with body id
    # fallback) is the pads_raw dict key joined against
    # PAD_NET pad segments (string-only since PB). The
    # old str(rec.head.get("id", body.get("id", "")))
    # coerced non-strings silently (int 123 -> "123"
    # false-joined a PAD_NET link for "123") and a None
    # head id became "None", blocking the body fallback
    # (.get only falls through on a missing key). Now:
    # legal = string verbatim; missing/None head id is
    # unset and falls through to the body id (itself
    # string-judged: missing/None unset/uncounted,
    # present-malformed counted); present-but-malformed
    # head id counts once per consumed PAD record on
    # malformed_check4_pad_id_inputs and falls back ""
    # (record skipped, as empty id already is), never
    # guessing identity from the different-namespace body
    # id. A malformed head id skips the record, so PAD
    # num/layerId stay uncounted (not consumed).
    key = "malformed_check4_pad_id_inputs"

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def state(model):
        return sorted((p.designator, p.number, p.net, p.pad_id)
                      for p in model.pads)

    def pad_rec(head_id=..., body_id=..., body_extra=None):
        head = {"type": "PAD"}
        if head_id is not ...:
            head["id"] = head_id
        body = {"num": "1", "centerX": 0, "centerY": 0,
                "defaultPad": {"width": 10, "height": 10},
                "layerId": 1}
        if body_id is not ...:
            body["id"] = body_id
        if body_extra:
            body.update(body_extra)
        return (head, body)

    def board(pad_records, pad_net_id="e15", doc_type="PCB",
              pre_doc_pad=None):
        records = []
        if pre_doc_pad is not None:
            records.append(pre_doc_pad)
        records.extend([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": "c1",
              "value": "R1"}),
        ])
        records.extend(pad_records)
        records.append((
            {"type": "PAD_NET",
             "id": json.dumps(["PAD_NET", "c1", "1",
                               pad_net_id])},
            {"padNet": "GND"}))
        return synth(records)

    # Fixture: 4 PAD records, all string head ids
    # (e7/e8/e15/e16); base count 0 and pads intact.
    base = load_pcb(PCB)
    assert base.malformed_check4_pad_id_inputs == 0
    assert len(base.pads) == 4
    assert sorted(p.pad_id for p in base.pads) == [
        "e15", "e16", "e7", "e8"]

    # Fixture mutation: head ids turned into ints -> all
    # 4 consumed PAD records count, no PAD geometry
    # remains to join (pads drop). Head ids set to None:
    # body ids are missing in the fixture, so unset,
    # uncounted, pads drop.
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def mutate_fixture(value):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "PAD":
                    head = dict(head)
                    head["id"] = value
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    model = load_pcb(mutate_fixture(123))
    assert model.malformed_check4_pad_id_inputs == 4
    assert model.pads == []
    model = load_pcb(mutate_fixture(None))
    assert model.malformed_check4_pad_id_inputs == 0
    assert model.pads == []

    # Legal head string verbatim, joins PAD_NET.
    model = board([pad_rec("e15")])
    assert state(model) == [("R1", "1", "GND", "e15")]
    assert model.malformed_check4_pad_id_inputs == 0

    # Missing/None head id falls through to a legal
    # body string id (None no longer becomes "None").
    for head_id in (..., None):
        model = board([pad_rec(head_id, "e15")])
        assert state(model) == [("R1", "1", "GND", "e15")], head_id
        assert model.malformed_check4_pad_id_inputs == 0, head_id

    # Missing/None head AND missing/None body: unset,
    # uncounted, record skipped.
    for head_id, body_id in ((..., ...), (..., None),
                             (None, ...), (None, None)):
        model = board([pad_rec(head_id, body_id)])
        assert state(model) == [], (head_id, body_id)
        assert model.malformed_check4_pad_id_inputs == 0, (
            head_id, body_id)

    # Present empty head string is legal verbatim: the
    # record is skipped and the body id is NOT consulted.
    model = board([pad_rec("", "e15")])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 0

    # Present-but-malformed head id: counted once, fall
    # back "", skipped; a legal body id is not guessed.
    for bad in (123, True, False, 1.5, ["e15"], {"x": 1},
                0, []):
        model = board([pad_rec(bad, "e15")])
        assert state(model) == [], bad
        assert model.malformed_check4_pad_id_inputs == 1, bad

    # Malformed body id is judged on its own when the
    # head is missing/None: counted once, skipped.
    for head_id in (..., None):
        for bad in (123, True, ["e15"], {"x": 1}, 0, []):
            model = board([pad_rec(head_id, bad)])
            assert state(model) == [], (head_id, bad)
            assert model.malformed_check4_pad_id_inputs == 1, (
                head_id, bad)

    # Head malformed + body malformed: head is consumed
    # and counts once; body is not read (no double count).
    model = board([pad_rec(123, 456)])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 1
    # Head None + body malformed: body counts once.
    model = board([pad_rec(None, 456)])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 1

    # False-join blocked: int head 123 no longer joins a
    # PAD_NET link for pad "123"; legal string head
    # "123" still joins. Same for True, 0, 1.5, list,
    # dict coerced ids.
    for pad_id, head_id, count in (
            ("123", "123", 0), ("123", 123, 1),
            ("True", "True", 0), ("True", True, 1),
            ("0", "0", 0), ("0", 0, 1),
            ("1.5", "1.5", 0), ("1.5", 1.5, 1),
            ("['e15']", "['e15']", 0),
            ("['e15']", ["e15"], 1),
            ("{'x': 1}", "{'x': 1}", 0),
            ("{'x': 1}", {"x": 1}, 1),
            ("None", "None", 0)):
        model = board([pad_rec(head_id)], pad_net_id=pad_id)
        expected = [] if count else [
            ("R1", "1", "GND", pad_id)]
        assert state(model) == expected, (pad_id, head_id)
        assert model.malformed_check4_pad_id_inputs == count, (
            pad_id, head_id)

    # None head id no longer joins "None" or blocks body.
    model = board([pad_rec(None)], pad_net_id="None")
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 0

    # Duplicates: malformed records are skipped and
    # cannot overwrite a legal pad record (either
    # order); each consumed malformed record counts.
    model = board([pad_rec("e15"), pad_rec(123)])
    assert state(model) == [("R1", "1", "GND", "e15")]
    assert model.malformed_check4_pad_id_inputs == 1
    model = board([pad_rec(123), pad_rec("e15")])
    assert state(model) == [("R1", "1", "GND", "e15")]
    assert model.malformed_check4_pad_id_inputs == 1
    model = board([pad_rec(123), pad_rec(456)])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 2
    # Legal duplicate head id: last write wins, no count.
    model = board([pad_rec("ghost"), pad_rec("e15")])
    assert state(model) == [("R1", "1", "GND", "e15")]
    assert model.malformed_check4_pad_id_inputs == 0

    # Double-malformed with PAD num/layerId: a skipped
    # record's body fields are not consumed, so neither
    # malformed num nor malformed layerId counts. With a
    # legal id they are consumed and each counts once.
    bad_body = {"num": 123, "layerId": "junk"}
    model = board([pad_rec(123, body_extra=bad_body)])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 1
    assert model.malformed_check4_pad_num_inputs == 0
    assert model.malformed_check4_layer_id_inputs == 0
    model = board([pad_rec(None, 456, body_extra=bad_body)])
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 1
    assert model.malformed_check4_pad_num_inputs == 0
    assert model.malformed_check4_layer_id_inputs == 0
    model = board([pad_rec("e15", body_extra=bad_body)])
    assert model.malformed_check4_pad_id_inputs == 0
    assert model.malformed_check4_pad_num_inputs == 1
    assert model.malformed_check4_layer_id_inputs == 1
    # Layers key from malformed PAD layerId is "" (no
    # separate layer definition), pad still joins.
    assert state(model) == [("R1", "1", "GND", "e15")]

    # No doc_type gate on the PAD branch (pre-existing
    # semantics, unchanged): non-PCB doc and pre-DOCHEAD
    # records are consumed and counted.
    model = board([pad_rec(123)], doc_type="FOOTPRINT")
    assert state(model) == []
    assert model.malformed_check4_pad_id_inputs == 1
    model = board([pad_rec("e15")],
                  pre_doc_pad=pad_rec(123))
    assert model.malformed_check4_pad_id_inputs == 1
    assert state(model) == [("R1", "1", "GND", "e15")]

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty_path = mutate_fixture(123)
    dirty = check_production(str(PRODUCTION), str(dirty_path))
    assert dirty["coverage"][key] == 4, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        dirty_path))["coverage"][key] == 4


def test_malformed_check4_component_id_counted_not_guessed():
    # Round PF: COMPONENT record id (head id with body id
    # fallback) is the components_raw dict key joined
    # against ATTR parentId (Designator attribution,
    # string-only since OZ) and the PAD_NET component
    # segment parts[1] (string-only since PA). The old
    # str(rec.head.get("id", body.get("id", "")))
    # coerced non-strings silently (int 123 -> "123"
    # false-joined ATTR/PAD_NET links for "123") and a
    # None head id became "None", blocking the body
    # fallback (.get only falls through on a missing key).
    # Now: legal = string verbatim; missing/None head id
    # is unset and falls through to the body id (itself
    # string-judged: missing/None unset/uncounted,
    # present-malformed counted); present-but-malformed
    # head id counts once per consumed PCB COMPONENT
    # record on malformed_check4_component_id_inputs and
    # falls back "" (record skipped, as empty id already
    # is), never guessing identity from the
    # different-namespace body id. A malformed head id
    # skips the record, so COMPONENT x/y/angle/mirror stay
    # uncounted (not consumed). COMPONENT is PCB-doc
    # gated: non-PCB/pre-DOCHEAD records are unconsumed
    # and stay uncounted.
    key = "malformed_check4_component_id_inputs"

    def synth(records):
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "synth.epcb2")
        path.write_text("\n".join(
            json.dumps(head) + "||" + json.dumps(body) + "|"
            for head, body in records), encoding="utf-8")
        return load_pcb(path)

    def state(model):
        return sorted((p.designator, p.number, p.net, p.pad_id)
                      for p in model.pads)

    def comp_rec(head_id=..., body_id=..., body_extra=None):
        head = {"type": "COMPONENT"}
        if head_id is not ...:
            head["id"] = head_id
        body = {"x": 0, "y": 0}
        if body_id is not ...:
            body["id"] = body_id
        if body_extra:
            body.update(body_extra)
        return (head, body)

    def board(comp_records, attr_parent="c1",
              padnet_comp="c1", doc_type="PCB",
              pre_doc_comp=None):
        records = []
        if pre_doc_comp is not None:
            records.append(pre_doc_comp)
        records.extend([
            ({"type": "DOCHEAD"}, {"docType": doc_type}),
            ({"type": "ATTR"},
             {"key": "Designator", "parentId": attr_parent,
              "value": "R1"}),
            ({"type": "PAD", "id": "p1"},
             {"num": "1", "centerX": 0, "centerY": 0,
              "defaultPad": {"width": 10, "height": 10},
              "layerId": 1}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", padnet_comp, "1", "p1"])},
             {"padNet": "GND"}),
        ])
        records.extend(comp_records)
        return synth(records)

    # Fixture: 2 COMPONENT records, all string head ids
    # (hashes); base count 0 and components intact.
    base = load_pcb(PCB)
    assert base.malformed_check4_component_id_inputs == 0
    assert sorted(base.components) == [
        "8052bcab54d49116", "da46aaf6401a214b"]

    # Fixture mutation: head ids turned into ints -> both
    # consumed COMPONENT records count, components drop
    # (no legal id left to join ATTR parentId). Head ids
    # set to None: body ids missing in the fixture, so
    # unset, uncounted, components drop.
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def mutate_fixture(value):
        out = []
        for line in lines:
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == "COMPONENT":
                    head = dict(head)
                    head["id"] = value
                    line = (json.dumps(head) + "||"
                            + json.dumps(body) + "|")
            out.append(line)
        path = (Path(tempfile.mkdtemp(prefix="geotruth-check4-"))
                / "mut.epcb2")
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    model = load_pcb(mutate_fixture(123))
    assert model.malformed_check4_component_id_inputs == 2
    assert model.components == {}
    model = load_pcb(mutate_fixture(None))
    assert model.malformed_check4_component_id_inputs == 0
    assert model.components == {}

    # Legal head string verbatim, joins ATTR parentId and
    # PAD_NET component segment.
    model = board([comp_rec("c1")])
    assert sorted(model.components) == ["c1"]
    assert state(model) == [("R1", "1", "GND", "p1")]
    assert model.malformed_check4_component_id_inputs == 0

    # Missing/None head id falls through to a legal body
    # string id (None no longer becomes "None").
    for head_id in (..., None):
        model = board([comp_rec(head_id, "c1")])
        assert sorted(model.components) == ["c1"], head_id
        assert state(model) == [("R1", "1", "GND", "p1")], head_id
        assert model.malformed_check4_component_id_inputs == 0, head_id

    # Missing/None head AND missing/None body: unset,
    # uncounted, record skipped.
    for head_id, body_id in ((..., ...), (..., None),
                             (None, ...), (None, None)):
        model = board([comp_rec(head_id, body_id)])
        assert model.components == {}, (head_id, body_id)
        assert state(model) == [], (head_id, body_id)
        assert model.malformed_check4_component_id_inputs == 0, (
            head_id, body_id)

    # Present empty head string is legal verbatim: the
    # record is skipped and the body id is NOT consulted.
    model = board([comp_rec("", "c1")])
    assert model.components == {}
    assert state(model) == []
    assert model.malformed_check4_component_id_inputs == 0

    # Present-but-malformed head id: counted once, fall
    # back "", skipped; a legal body id is not guessed.
    for bad in (123, True, False, 1.5, ["c1"], {"x": 1},
                0, []):
        model = board([comp_rec(bad, "c1")])
        assert model.components == {}, bad
        assert state(model) == [], bad
        assert model.malformed_check4_component_id_inputs == 1, bad

    # Malformed body id is judged on its own when the
    # head is missing/None: counted once, skipped.
    for head_id in (..., None):
        for bad in (123, True, ["c1"], {"x": 1}, 0, []):
            model = board([comp_rec(head_id, bad)])
            assert model.components == {}, (head_id, bad)
            assert model.malformed_check4_component_id_inputs == 1, (
                head_id, bad)

    # Head malformed + body malformed: head is consumed
    # and counts once; body is not read (no double count).
    model = board([comp_rec(123, 456)])
    assert model.components == {}
    assert model.malformed_check4_component_id_inputs == 1
    # Head None + body malformed: body counts once.
    model = board([comp_rec(None, 456)])
    assert model.components == {}
    assert model.malformed_check4_component_id_inputs == 1

    # False-join blocked: int head 123 no longer joins
    # ATTR parentId or PAD_NET component segment "123";
    # legal string head "123" still joins. Same for True,
    # 0, 1.5, list, dict coerced ids.
    for comp_id, head_id, count in (
            ("123", "123", 0), ("123", 123, 1),
            ("True", "True", 0), ("True", True, 1),
            ("0", "0", 0), ("0", 0, 1),
            ("1.5", "1.5", 0), ("1.5", 1.5, 1),
            ("['c1']", "['c1']", 0),
            ("['c1']", ["c1"], 1),
            ("{'x': 1}", "{'x': 1}", 0),
            ("{'x': 1}", {"x": 1}, 1),
            ("None", "None", 0)):
        model = board([comp_rec(head_id)], attr_parent=comp_id,
                      padnet_comp=comp_id)
        expected = [] if count else [
            ("R1", "1", "GND", "p1")]
        assert sorted(model.components) == (
            [] if count else [comp_id]), (comp_id, head_id)
        assert state(model) == expected, (comp_id, head_id)
        assert model.malformed_check4_component_id_inputs == count, (
            comp_id, head_id)

    # None head id no longer joins "None" or blocks body.
    model = board([comp_rec(None)], attr_parent="None",
                  padnet_comp="None")
    assert model.components == {}
    assert state(model) == []
    assert model.malformed_check4_component_id_inputs == 0

    # Duplicates: malformed records are skipped and
    # cannot overwrite a legal component record (either
    # order); each consumed malformed record counts.
    model = board([comp_rec("c1"), comp_rec(123)])
    assert sorted(model.components) == ["c1"]
    assert state(model) == [("R1", "1", "GND", "p1")]
    assert model.malformed_check4_component_id_inputs == 1
    model = board([comp_rec(123), comp_rec("c1")])
    assert sorted(model.components) == ["c1"]
    assert state(model) == [("R1", "1", "GND", "p1")]
    assert model.malformed_check4_component_id_inputs == 1
    model = board([comp_rec(123), comp_rec(456)])
    assert model.components == {}
    assert state(model) == []
    assert model.malformed_check4_component_id_inputs == 2
    # Legal duplicate head id: last write wins, no count.
    model = board([comp_rec("c1", body_extra={"x": 5}),
                   comp_rec("c1", body_extra={"x": 7})])
    assert sorted(model.components) == ["c1"]
    assert model.components["c1"].center_mil == (7.0, 0.0)
    assert model.malformed_check4_component_id_inputs == 0

    # Double-malformed with COMPONENT x/y: a skipped
    # record's body fields are not consumed, so neither
    # malformed x nor malformed y counts. With a legal id
    # they are consumed and each counts once.
    bad_body = {"x": "junk", "y": "junk"}
    model = board([comp_rec(123, body_extra=bad_body)])
    assert model.components == {}
    assert model.malformed_check4_component_id_inputs == 1
    assert model.malformed_check4_position_inputs == 0
    model = board([comp_rec(None, 456, body_extra=bad_body)])
    assert model.components == {}
    assert model.malformed_check4_component_id_inputs == 1
    assert model.malformed_check4_position_inputs == 0
    model = board([comp_rec("c1", body_extra=bad_body)])
    assert model.malformed_check4_component_id_inputs == 0
    assert model.malformed_check4_position_inputs == 2
    assert sorted(model.components) == ["c1"]
    assert state(model) == [("R1", "1", "GND", "p1")]

    # PCB-doc gate: non-PCB doc and pre-DOCHEAD COMPONENT
    # records are unconsumed and stay uncounted; legal PCB
    # record still counts only its own consumption.
    model = board([comp_rec(123)], doc_type="FOOTPRINT")
    assert model.components == {}
    assert model.malformed_check4_component_id_inputs == 0
    model = board([comp_rec("c1")],
                  pre_doc_comp=comp_rec(123))
    assert model.malformed_check4_component_id_inputs == 0
    assert sorted(model.components) == ["c1"]
    model = board([comp_rec("c1")],
                  pre_doc_comp=comp_rec("c1"))
    assert model.malformed_check4_component_id_inputs == 0
    assert sorted(model.components) == ["c1"]

    # Coverage key absent on clean input, nonzero-only
    # on mutations; cli delegates to check_production,
    # same count.
    clean = check_production(str(PRODUCTION), str(PCB))
    assert key not in clean["coverage"], clean["coverage"]
    dirty_path = mutate_fixture(123)
    dirty = check_production(str(PRODUCTION), str(dirty_path))
    assert dirty["coverage"][key] == 2, dirty["coverage"]
    assert cli.check4(str(PRODUCTION), str(
        dirty_path))["coverage"][key] == 2


def test_float_rejects_bool_and_overflow():
    assert _float(True) == 0.0
    assert _float(False) == 0.0
    assert _float(10 ** 400) == 0.0
    assert _float("inf") == 0.0
    assert _float(float("nan")) == 0.0
    assert _float("2.5") == 2.5
    assert _float(None) == 0.0
    assert _float(True, 1.5) == 1.5


def test_gerber_numeric_sites_reject_non_finite_and_overflow():
    assert _parse_length_mm("9" * 400) is None
    assert _parse_length_mm("1.5mil") == 1.5 * 0.0254
    assert _is_number(10 ** 400) is False
    assert _is_number(float("nan")) is False
    assert _is_number(float("inf")) is False
    assert _is_number(True) is False
    assert _is_number(1.5) is True
    good = [[0, 0, "L", 1, 0, "L", 1, 1, "L", 0, 1, "L", 0, 0]]
    assert _parse_source_pour_ring(good) is not None
    for bad in (float("inf"), float("nan"), 10 ** 400):
        ring = [[0, 0, "L", bad, 0, "L", 1, 1, "L", 0, 1, "L", 0, 0]]
        assert _parse_source_pour_ring(ring) is None
    arc_good = [[0, 0, "L", 2, 0, "ARC", 90, 0, 2, "L", 0, 2, "L", 0, 0]]
    assert _parse_source_arc_pour_probe(arc_good) is not None
    for bad in (float("inf"), float("nan"), 10 ** 400):
        arc = [[0, 0, "L", 2, 0, "ARC", bad, 0, 2, "L", 0, 2, "L", 0, 0]]
        assert _parse_source_arc_pour_probe(arc) is None
        arc_pt = [[0, 0, "L", bad, 0, "ARC", 90, 0, 2, "L", 0, 2, "L", 0, 0]]
        assert _parse_source_arc_pour_probe(arc_pt) is None


def test_pad_and_string_numeric_sites_reject_non_finite_and_overflow():
    # Round RF（queue H step 77）：PAD local/width/height/hole 直调
    # float() 的入参已由 _pad_center/_pad_size/_pad_hole_size 严格
    # 守卫（inf/nan/bool/数值字符串计数回退 0.0），唯超大 int 在
    # 守卫内 math.isfinite 处未捕获 OverflowError；字符串数值
    # _decode_axis 对超长数字串静默得 inf 并进入 Gerber 几何。
    for helper, key in (
        (_pad_center, "malformed_check4_pad_center_inputs"),
        (_pad_size, "malformed_check4_pad_size_inputs"),
        (_pad_hole_size, "malformed_check4_pad_hole_inputs"),
    ):
        for bad in (float("inf"), float("nan"), True, "1000", 10 ** 400):
            stats = {}
            # Round RU：中心畸形返回 None 整 pad 跳过；尺寸/孔径
            # 仍回退 0.0。
            expected = None if helper is _pad_center else 0.0
            assert helper(bad, stats) == expected, (helper, bad)
            assert stats == {key: 1}, (helper, bad, stats)
        stats = {}
        assert helper(1.5, stats) == 1.5 and stats == {}
        assert helper(None, stats) == 0.0 and stats == {}
    # _decode_axis：带/不带小数点的超长数字串均拒，正常值不变。
    assert _decode_axis("9" * 400 + ".0", 5) is None
    assert _decode_axis("9" * 400, 5) is None
    assert _decode_axis("-" + "9" * 400 + ".0", 5) is None
    assert _decode_axis("123456", 5) == 1.23456
    assert _decode_axis("1.5", 5) == 1.5
    assert _decode_axis("-2.5", 5) == -2.5
    # step-repeat 沿用既有畸形降级 None；正常参数不变。
    huge = "9" * 400 + ".0"
    assert _parse_step_repeat_params(
        f"%SRX2Y2I{huge}J100000*%", 5, "mm") is None
    assert _parse_step_repeat_params(
        "%SRX2Y2I100000J100000*%", 5, "mm") == (2, 2, 1.0, 1.0)
    # 非有限坐标行不进 pad 几何、也不拿 modal 旧轴拼点；
    # 后续正常行照常记录。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOMM*%\nG04 Pad Start*\n"
        "X100000Y100000D03*\n"
        f"X{huge}Y200000D03*\n"
        "X300000Y300000D03*\nM02*\n",
        "t.gbr",
    )
    points = [p for stroke in layer.pad_strokes for p in stroke.points]
    assert points == [1.0, 1.0, 3.0, 3.0], points


def test_drill_and_aperture_numeric_sites_reject_non_finite_and_overflow():
    # Round RG（queue H step 78）：钻孔工具表直径与坐标的超长
    # 数字串 float() 静默得 inf 并进入 DrillPoint；超长工具/光圈
    # 编号 int() 未捕获 ValueError 中断整批；aperture 必需参数
    # 已有 isfinite 守卫，但 inch 缩放后溢出 inf 漏网。
    huge = "9" * 400 + ".0"
    # 工具直径 inf 不入表：点照常记录、diameter=None 既有回退；
    # 正常工具不受影响。
    points = _parse_drill_text(
        f"METRIC\nT1C{huge}\nT2C0.8\nT1\nX1.0Y2.0\nT2\nX3.0Y4.0\n",
        "t.drl",
    )
    assert [(p.x, p.y, p.diameter) for p in points] == [
        (1.0, 2.0, None), (3.0, 4.0, 0.8)], points
    # 坐标 inf（metric/inch、X/Y 任一轴）整点不记录，后续正常点照常。
    points = _parse_drill_text(
        f"METRIC\nT1C0.8\nT1\nX{huge}Y2.0\nX1.0Y-{huge}\nX1.0Y2.0\n",
        "t.drl",
    )
    assert [(p.x, p.y, p.diameter) for p in points] == [
        (1.0, 2.0, 0.8)], points
    points = _parse_drill_text(
        f"T1C0.8\nT1\nX{huge}Y2.0\nX25.4Y50.8\n", "t.drl")
    assert [(p.x, p.y) for p in points] == [(1.0, 2.0)], points
    # 超长工具编号（定义与选用）不中断解析，diameter 回退 None。
    big_id = "9" * 5000
    points = _parse_drill_text(
        f"METRIC\nT{big_id}C0.8\nT1C0.6\nT{big_id}\nX1.0Y2.0\n"
        "T1\nX3.0Y4.0\n",
        "t.drl",
    )
    assert [(p.x, p.y, p.diameter) for p in points] == [
        (1.0, 2.0, None), (3.0, 4.0, 0.6)], points
    # aperture：必需参数 inf/nan/超长串已有守卫（pin 不改）；
    # 孔径位 inf 自 Round UF 起降级（此前忽略照常判，
    # 旧 pin 随真洞修复更新），合法位外多余参数 inf
    # 仍 extra 披露忽略；inch 缩放溢出降级；正常
    # mm/inch 值不变。
    def _size(raw, shape="C", units="MM"):
        layer = parse_gerber(
            f"%MO{units}*%\n%ADD10{shape},{raw}*%\n", "t.gbr")
        return _aperture_size_mm(layer, 10)

    for raw in ("inf", "nan", huge, "-1", "True"):
        assert _size(raw) == (None, "unparsable_aperture_params"), raw
    assert _size("0.5Xinf", "R") == (None, "unparsable_aperture_params")
    assert _size("0.5X0.5Xinf", "R") == (
        None, "unparsable_aperture_params")
    assert _size("0.5X0.5X0.25Xinf", "R") == ((0.5, 0.5), "")
    assert _size("1e308", "C", "IN") == (
        None, "unparsable_aperture_params")
    assert _size("1e308X0.5", "R", "IN") == (
        None, "unparsable_aperture_params")
    assert _size("0.5") == ((0.5, 0.5), "")
    assert _size("1.0", "C", "IN") == ((25.4, 25.4), "")
    # 超长光圈编号定义跳过、不中断，后续正常定义照常。
    layer = parse_gerber(
        f"%MOMM*%\n%ADD{big_id}C,0.5*%\n%ADD10C,0.5*%\n", "t.gbr")
    assert _aperture_size_mm(layer, 10) == ((0.5, 0.5), "")


def test_candidate_point_tolerance_pnp_numeric_sites_reject_non_finite():
    # Round RH（queue H step 79）：candidate/point 本身恒为 float
    # （基点经 _decode_axis 有限守卫），真洞在 step-repeat 展开
    # 算术溢出 inf 进 pad_endpoints/via_points；tolerance 超大
    # int 裸抛 OverflowError；PnP 生产方已守卫、入账守卫不严。
    big = "1" + "0" * 308 + ".0"  # 有限 1e308，展开相加溢出 inf
    for section, attr in (("Pad", "pad_endpoints"), ("Via", "via_points")):
        layer = parse_gerber(
            "%FSLAX25Y25*%\n%MOMM*%\n"
            f"G04 {section} Start*\n"
            f"%SRX2Y1I{big}J0*%\n"
            f"X{big}Y100000D03*\n"
            "%SR*%\nM02*\n",
            "t.gbr",
        )
        points = list(getattr(layer, attr))
        # Round RR：基点/SR 步距 1e308 入口钳制，整行不记录
        # （此前基点保留、仅展开 inf 被滤）。
        assert points == [], (section, points)
        assert not any(
            key.startswith("step_repeat_expanded")
            for key in layer.unreconciled_counts
        ), (section, layer.unreconciled_counts)
    # 正常展开不受影响（端点/via 各展开 1 个）。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOMM*%\nG04 Pad Start*\n"
        "%SRX2Y1I100000J0*%\nX100000Y100000D03*\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert layer.pad_endpoints == [(1.0, 1.0), (2.0, 1.0)], (
        layer.pad_endpoints)
    # 超长重复数 int() ValueError 畸形降级、不中断；空块超大
    # 重复数（未超 int 上限）不空转死循环。
    assert _parse_step_repeat_params(
        f"%SRX{'9' * 5000}Y1I1J0*%", 5, "mm") is None
    layer = parse_gerber(
        "%MOMM*%\n%SRX99999999999999999999Y1I1J0*%\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert layer.step_repeat_instance_count == 99999999999999999999
    # tolerance：inf/nan/超长数字串/负/None/超大 int 统一
    # ValueError（既有口径）；bool/数值字符串的 float() 强转
    # 为既有 API 口径，pin 不改。
    for bad in (float("inf"), float("nan"), "9" * 400, -1, None,
                10 ** 400):
        try:
            check_production(PRODUCTION, PCB, tolerance_mm=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"tolerance {bad!r} 未拒")
    assert check_production(
        PRODUCTION, PCB, tolerance_mm=True)["tolerance_mm"] == 1.0
    assert check_production(
        PRODUCTION, PCB, tolerance_mm="0.01")["tolerance_mm"] == 0.01
    # PnP 生产方守卫 pin：inf/nan/True/超长数字串不入 positions，
    # 正常 mm/mil 值不变（mil 缩放只缩小、有限恒有限）。
    huge = "9" * 400
    for bad in ("inf", "nan", "True", huge):
        assert _parse_length_mm(bad) is None, bad
    assert _parse_length_mm("10 mil") == 0.254
    with tempfile.TemporaryDirectory() as tmp:
        pnp_path = Path(tmp) / "PickAndPlace_t.csv"
        pnp_path.write_text(
            "Designator\tMid X\tMid Y\n"
            f"D1\t{huge}\t1.0\n"
            "R1\tinf\tnan\n"
            "U1\t1.5\t2.5\n",
            encoding="utf-8",
        )
        info = parse_pick_and_place(pnp_path)
    assert info["positions_mm"] == {"U1": [1.5, 2.5]}, info
    # PnP 入账守卫：bool/inf/nan/超大 int/数值字符串不入账，
    # 沿用既有 DEVICE_MISSING 降级、不中断、不掩盖缺失；
    # 正常位置照常对账（与源中心重合无 deviation/missing）。
    from geotruth import check4 as check4_module

    center = load_pcb(PCB).components
    d1_center = next(
        c.center_mm for c in center.values() if c.designator == "D1")
    original = check4_module.parse_pick_and_place
    try:
        for bad in (True, float("inf"), float("nan"), 10 ** 400, "1.0"):
            check4_module.parse_pick_and_place = (
                lambda path, bad=bad: {
                    "designators": ["D1"],
                    "positions_mm": {"D1": [bad, 0.0]},
                }
            )
            result = check_production(PRODUCTION, PCB)
            kinds = [
                f["kind"] for f in result["findings"]
                if f["detail"].get("designator") == "D1"
            ]
            assert kinds == ["PICKPLACE_DEVICE_MISSING"], (bad, kinds)
        check4_module.parse_pick_and_place = lambda path: {
            "designators": ["D1"],
            "positions_mm": {"D1": list(d1_center)},
        }
        result = check_production(PRODUCTION, PCB)
        kinds = [
            f["kind"] for f in result["findings"]
            if f["detail"].get("designator") == "D1"
        ]
        assert kinds == [], kinds
    finally:
        check4_module.parse_pick_and_place = original


def test_step_repeat_drawn_region_expansion_reject_non_finite():
    # Round RI（queue H step 80，RH §4 候选 (a)）：RH 只修了
    # candidate/point 两路；drawn 段/region 环展开溢出 inf
    # 原样进 drawn_track_segments/regions，污染 track 匹配
    # （EXTRA finding x=inf）、bbox（inf）与 pour 计数。
    # 口径同 RH：非有限整段/整 region 不记录、不猜坐标，
    # 展开计数随实际入账数，实例数入账不变。
    from geotruth.check4 import (
        PcbModel, PourSource, TrackSource, _match_pour_regions,
        _match_track_segments, _top_layer_summary,
    )

    big = "1" + "0" * 308 + ".0"  # 有限 1e308
    head = "%FSLAX25Y25*%\n%MOMM*%\n"
    track_body = (
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\nG01X200000Y0D01*\n"
        "G04 Track End*\n"
    )
    # Round RR：SR 步距 1e308 入口钳制为畸形块，不展开、
    # 基段保留、实例数不入账（此前第 2 实例 1e308 入账、
    # 第 3 实例 inf 整段不记录）；RI inf 守卫退为纵深防御。
    layer = parse_gerber(
        head + f"%SRX3Y1I{big}J0*%\n" + track_body + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert [(seg.start, seg.end) for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (2.0, 0.0)),
    ], layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 0
    assert layer.step_repeat_instance_count == 0
    assert layer.unreconciled_counts["step_repeat_malformed_blocks"] == 1
    assert _top_layer_summary(layer)["bbox_mm"] == [0.0, 0.0, 2.0, 0.0]
    model = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        lines=[TrackSource("1", "N1", (0.0, 0.0), (2.0, 0.0), 0.254)],
    )
    findings, notes = _match_track_segments(
        model, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    assert findings == [], findings
    assert notes["extra_count"] == 0, notes
    # 单端点超界（start 1e308）整行不记录、段不成立。
    layer = parse_gerber(
        head + f"%SRX2Y1I{big}J0*%\n"
        "G04 Track Start*\nG54D13*\n"
        f"G01X{big}Y100000D02*\nG01X100000Y100000D01*\n"
        "G04 Track End*\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert list(layer.drawn_track_segments) == [], layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 0
    assert "step_repeat_expanded_track_segments" not in (
        layer.unreconciled_counts)
    # 同实例混合：有限段保留、超界段丢弃，逐段判。
    layer = parse_gerber(
        head + f"%SRX2Y1I{big}J0*%\n"
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\nG01X200000Y0D01*\n"
        f"G01X{big}Y0D02*\nG01X{big}Y100000D01*\n"
        "G04 Track End*\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert [(seg.start, seg.end) for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (2.0, 0.0)),
    ], layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 0
    # 弧段同口径；center_offset 为相对圆心、原样保留 pin。
    layer = parse_gerber(
        head + f"%SRX3Y1I{big}J0*%\n"
        "G04 Track Start*\nG54D13*\nG01X0Y0D02*\n"
        "G03X200000Y0I100000J0D01*\nG04 Track End*\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.drawn_track_segments) == 1
    assert all(
        seg.arc and seg.center_offset == (1.0, 0.0)
        for seg in layer.drawn_track_segments
    ), layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 0
    # 正常 drawn 展开不受影响。
    layer = parse_gerber(
        head + "%SRX2Y1I300000J0*%\n" + track_body + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert [(seg.start, seg.end) for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (2.0, 0.0)),
        ((3.0, 0.0), (5.0, 0.0)),
    ], layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 1

    ring = (
        "G36*\nG01X0Y0D02*\nG01X500000Y0D01*\nG01X500000Y500000D01*\n"
        "G01X0Y500000D01*\nG01X0Y0D01*\nG37*\n"
    )
    # region SR 步距超界：畸形块不展开，基环保留入账 1。
    layer = parse_gerber(
        head + f"%SRX3Y1I{big}J0*%\n" + ring + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.regions) == 1, layer.regions
    assert layer.region_count == 1
    assert layer.step_repeat_expanded_region_count == 0
    assert layer.step_repeat_instance_count == 0
    pour = PcbModel(
        path="probe.epcb2", components={}, pads=[], holes=[],
        pours=[PourSource(
            "1", "GND", "POUR", ((0, 0), (5, 0), (5, 5), (0, 5)))],
    )
    notes = _match_pour_regions(
        pour, [(layer, "1", "TOP:Top Layer")], 0.01
    )
    # 基环与源浇铜精确匹配、零差零披露，notes 为 None。
    assert notes is None, notes
    # 环点部分超界：超界行整行不记录，有效轴 modal 照常
    # 更新（RF 口径），残环按 modal 点入账 1（既有口径）。
    big_ring = (
        f"G36*\nG01X{big}Y0D02*\nG01X{big}Y500000D01*\n"
        "G01X0Y500000D01*\nG01X0Y0D01*\n"
        f"G01X{big}Y0D01*\nG37*\n"
    )
    layer = parse_gerber(
        head + f"%SRX2Y1I{big}J0*%\n" + big_ring + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.regions) == 1, layer.regions
    assert layer.region_count == 1
    assert layer.step_repeat_expanded_region_count == 0
    # 同实例混合 region：有限环与残环各入账 1，不展开。
    layer = parse_gerber(
        head + f"%SRX2Y1I{big}J0*%\n" + ring + big_ring + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.regions) == 2, layer.regions
    assert layer.region_count == 2
    assert layer.step_repeat_expanded_region_count == 0
    # 正常 region 展开不受影响；clear region 不展开 pin
    # （超界步距畸形块下 clear 环保留、未展开计数不增）。
    layer = parse_gerber(
        head + "%SRX2Y2I1000000J1000000*%\n" + ring + "%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.regions) == 4
    assert layer.region_count == 4
    assert layer.step_repeat_expanded_region_count == 3
    layer = parse_gerber(
        head + f"%SRX3Y1I{big}J0*%\n%LPC*%\n" + ring
        + "%LPD*%\n%SR*%\nM02*\n",
        "t.gbr",
    )
    assert len(layer.clear_regions) == 1
    assert layer.region_count == 1
    assert layer.step_repeat_unexpanded_clear_primitive_count == 0
    # RH 两路对超界步距同口径：基点保留、不展开。
    for section, attr in (("Pad", "pad_endpoints"), ("Via", "via_points")):
        layer = parse_gerber(
            head + f"G04 {section} Start*\n%SRX3Y1I{big}J0*%\n"
            "X0Y100000D03*\n%SR*%\nM02*\n",
            "t.gbr",
        )
        assert list(getattr(layer, attr)) == [(0.0, 1.0)], (
            section, getattr(layer, attr))


def test_gerber_d_code_and_int_sites_reject_overlong():
    # Round RJ（queue H step 81）：check4 全部 int() 站点审计。
    # 真洞一：D 码选用 int(match.group(1)) 超长编号未捕获
    # ValueError 中断整批；仿钻孔超长工具选用（RG）置 None
    # 走 missing_aperture，不保留旧光圈误归因。
    big = "9" * 5000
    head = ("%FSLAX25Y25*%\n%MOMM*%\n%ADD10C,0.5*%\n"
            "G04 Pad Start*\n")
    layer = parse_gerber(
        head + "D10*\nX100000Y100000D03*\n"
        + f"D{big}*\nX200000Y100000D03*\nM02*\n", "t.gbr")
    assert [s.aperture for s in layer.pad_strokes] == [10, None], (
        layer.pad_strokes)
    assert _aperture_size_mm(
        layer, layer.pad_strokes[1].aperture) == (
            None, "missing_aperture")
    assert layer.pad_endpoints == [(1.0, 1.0), (2.0, 1.0)], (
        layer.pad_endpoints)
    # 坐标行内超长 D 码同样降级、点照常记录，后续正常选用恢复。
    layer = parse_gerber(
        head + f"X100000Y100000D{big}*\n"
        "D10*\nX200000Y100000D03*\nM02*\n", "t.gbr")
    assert [s.aperture for s in layer.pad_strokes] == [None, 10], (
        layer.pad_strokes)
    assert layer.pad_endpoints == [(1.0, 1.0), (2.0, 1.0)], (
        layer.pad_endpoints)
    # 前导零超长串同属 int 上限类（值虽为 10 仍抛），同降级 pin。
    layer = parse_gerber(
        head + "D" + "0" * 5000 + "10*\nX100000Y100000D03*\nM02*\n",
        "t.gbr")
    assert [s.aperture for s in layer.pad_strokes] == [None], (
        layer.pad_strokes)
    # 真洞二：FS 小数位 0（%FSLAX40Y40*%）时 _decode_axis
    # text[:-0] 为空串 float("") 裸抛；零小数位即整数单位，
    # 超长串溢出 inf 降级 None、该坐标行不记录、后续照常。
    assert _decode_axis("12", 0) == 12.0
    assert _decode_axis("-3", 0) == -3.0
    assert _decode_axis("1.5", 0) == 1.5
    assert _decode_axis(big, 0) is None
    layer = parse_gerber(
        "%FSLAX40Y40*%\n%MOMM*%\n%ADD10C,0.5*%\n"
        "G04 Pad Start*\nD10*\nX12Y3D03*\nM02*\n", "t.gbr")
    assert layer.pad_endpoints == [(12.0, 3.0)], layer.pad_endpoints
    layer = parse_gerber(
        "%FSLAX40Y40*%\n%MOMM*%\nG04 Pad Start*\n"
        + f"X{big}Y3D03*\nX12Y3D03*\nM02*\n", "t.gbr")
    assert layer.pad_endpoints == [(12.0, 3.0)], layer.pad_endpoints
    # 已守卫/有界站点 pin：FS decimals 单数字（X29Y29 为 9 位
    # 小数）、G 插补码正则单字符有界（超长 G 行不崩、不改
    # 选用）、_layer_id 的 int(float) 先经有限判定、超大 int
    # 层号原样规范化。光圈定义/工具定义与选用/SR 重复数超长
    # 已有 RG/RH pin（见 drill/aperture 与 candidate 两测）。
    layer = parse_gerber(
        "%FSLAX29Y29*%\n%MOMM*%\nG04 Pad Start*\n"
        "X1000000000Y2000000000D03*\nM02*\n", "t.gbr")
    assert layer.pad_endpoints == [(1.0, 2.0)], layer.pad_endpoints
    layer = parse_gerber(
        head + f"G{big}*\nD10*\nX100000Y100000D03*\nM02*\n", "t.gbr")
    assert [s.aperture for s in layer.pad_strokes] == [10], (
        layer.pad_strokes)
    assert _layer_id(float("inf")) == ""
    assert _layer_id(float("nan")) == ""
    assert _layer_id(1.0) == "1"
    assert _layer_id(10 ** 400) == "1" + "0" * 400


def test_cli_numeric_options_reject_nonfinite_and_negative():
    # Round RK（队列 H step 82，RH §4 候选 (c)）：CLI 全部数值
    # 参数站点审计。修复前实测：--tolerance inf/nan/-1/1e999/
    # 超长数字串放行后 check_production ValueError 裸抛
    # traceback（rc=1）；--min-spacing inf/1e999 在网格分桶
    # 裸抛、nan 静默变 0 阈值且 JSON 输出 NaN；--pour-clearance
    # nan 静默变 0 keepout（HARD 可误降 WARN）、inf 静默放行。
    # 现统一归 rc=2 用法错误（既有 usage 文案）；负值 check3
    # 此前已 rc=2，一并 pin。report 经 _parse_check3_options
    # 同口径，且 rc=2 时不写输出文件。
    bad = ("inf", "-inf", "nan", "-1", "1e999", "9" * 5000, "abc")
    for value in bad:
        assert cli.main(["check4", str(PRODUCTION), str(PCB),
                         "--tolerance", value]) == 2, value
        assert cli.main(["check4", str(PRODUCTION), str(PCB),
                         f"--tolerance={value}"]) == 2, value
        assert cli.main(["check3", str(PCB),
                         "--min-spacing", value]) == 2, value
        assert cli.main(["check3", str(PCB),
                         f"--min-spacing={value}"]) == 2, value
        assert cli.main(["check3", str(PCB),
                         "--pour-clearance", value]) == 2, value
        assert cli.main(["check3", str(PCB),
                         f"--pour-clearance={value}"]) == 2, value
    assert cli.main(["check4", str(PRODUCTION), str(PCB),
                     "-t", "inf"]) == 2
    assert cli.main(["check3", str(PCB), "-s", "nan"]) == 2
    assert cli.main(["check3", str(PCB), "-p", "inf"]) == 2
    with tempfile.TemporaryDirectory() as tmpdir:
        out = Path(tmpdir) / "r.html"
        assert cli.main(["report", str(PCB), "-o", str(out),
                         "--min-spacing", "nan"]) == 2
        assert cli.main(["report", str(PCB), "-o", str(out),
                         "--pour-clearance=inf"]) == 2
        assert not out.exists()
    # 合法值不变：0/-0.0 与超大有限值（用户显式阈值）放行；
    # _parse_min_spacing 无调用方（死代码）同守卫 pin。
    assert cli._parse_tolerance(["--tolerance", "0"]) == 0.0
    assert cli._parse_tolerance(["--tolerance=-0.0"]) == 0.0
    assert cli._parse_tolerance(["--tolerance", "1e308"]) == 1e308
    assert cli._parse_check3_options(
        ["--min-spacing", "0", "--pour-clearance=1e308"]) == (0.0, 1e308)
    assert cli._parse_min_spacing(["--min-spacing", "inf"]) is None
    assert cli._parse_min_spacing(["--min-spacing=-1"]) is None
    assert cli._parse_min_spacing(["-s", "6"]) == 6.0
    # 超大有限 tolerance 平方：乘法溢出 inf 比较恒真，不再
    # ** 2 的 OverflowError 裸抛（多环弧边 region 面积门）。
    layer = parse_gerber(
        "%FSLAX45Y45*%\n%MOMM*%\nG75*\nG36*\n"
        "G01X200000Y0D02*\nG03X200000Y0I-200000J0D01*\n"
        "G01X150000Y0D02*\nG02X150000Y0I-100000J0D01*\n"
        "G37*\nM02*\n", "probe.gtl")
    assert _gerber_multi_ring_arc_region_metrics(
        layer.regions[0], 0.01) is not None
    assert _gerber_multi_ring_arc_region_metrics(
        layer.regions[0], 1e308) is None


def test_ro_check4_exponent_tokens_strict_finite():
    # Round RO (step 86): exponent segment captured whole.
    # Previously "1e999" truncated to mantissa 1.0 into geometry;
    # now inf degrades None/skip, finite exponent parses true.
    assert _parse_length_mm("1e999") is None
    assert _parse_length_mm("-1e999") is None
    assert _parse_length_mm("1e5") == 100000.0
    assert _parse_length_mm("1.5e-2 mm") == 0.015
    assert _decode_axis("1e999", 5) is None
    assert _decode_axis("1e5", 5) == 100000.0
    assert _decode_axis("15e4", 5) == 150000.0
    pts = _parse_drill_text(
        "METRIC\nT1C1e999\nT2C0.5\nT1\nX1e999Y2\nX1Y2\n"
        "T2\nX3e0Y4\n", "d")
    assert [(p.x, p.y, p.diameter) for p in pts] == \
        [(1.0, 2.0, None), (3.0, 4.0, 0.5)], pts
    layer = parse_gerber(
        "%FSLAX45Y45*%\n%MOMM*%\n%SRX2Y1I1e999J0*%\n"
        "X100000Y0D03*\n%SR*%\nM02*\n", "p.gtl")
    assert layer.step_repeat_malformed_block_count == 1
    assert layer.step_repeat_pitches_mm == ()
    layer = parse_gerber(
        "%FSLAX45Y45*%\n%MOMM*%\n%SRX2Y1I1e1J0*%\n"
        "X100000Y0D03*\n%SR*%\nM02*\n", "p.gtl")
    assert layer.step_repeat_malformed_block_count == 0
    assert layer.step_repeat_pitches_mm == ((10.0, 0.0),)
    layer = parse_gerber(
        "%FSLAX45Y45*%\n%MOMM*%\nG01X1e999Y0D02*\n"
        "G01X100000Y0D01*\nM02*\n", "p.gtl")
    assert layer.track_segments == ()


def test_rq_repeated_axis_and_incomplete_exponent_degrade_whole():
    # Round RQ (step 88): RF/RO cross-validation residuals.
    # Repeated axis: valid pair followed by oversized axis on the
    # same line previously recorded the valid point before the
    # invalid axis was seen; whole line now records nothing,
    # while valid-axis modal state still updates (RF caliber).
    huge = "9" * 400

    def pad(*lines):
        layer = parse_gerber(
            "%FSLAX45Y45*%\n%MOMM*%\nG04 Pad Start*\n"
            + "\n".join(lines) + "\nM02*\n", "t.gbr")
        return layer.pad_endpoints

    assert pad("X200000Y200000D03*") == [(2.0, 2.0)]
    assert pad(f"X200000Y200000X{huge}D03*") == []
    assert pad(f"X{huge}Y200000D03*") == []
    assert pad(
        "X100000Y100000D03*",
        f"X200000Y200000X{huge}D03*",
        "Y300000D03*",
    ) == [(1.0, 1.0), (2.0, 3.0)]
    # Incomplete exponent tokens degrade whole, never truncate
    # to the mantissa (previously "1e" parsed as 1.0 / 1e-5).
    assert pad("X1eY200000D03*") == []
    assert pad("X1e+Y200000D03*") == []
    assert _parse_length_mm("1e") is None
    assert _parse_length_mm("1e+") is None
    assert _parse_length_mm("2.5e") is None
    assert _parse_length_mm("1e5") == 100000.0
    assert _parse_length_mm("1.5mm") == 1.5
    pts = _parse_drill_text(
        "METRIC\nT1C1e\nT2C0.5\nT1\nX1Y2\nX1eY3\n"
        "T2\nX4Y5\n", "d")
    assert [(p.x, p.y, p.diameter) for p in pts] == \
        [(1.0, 2.0, None), (4.0, 5.0, 0.5)], pts
    assert _parse_step_repeat_params(
        "%SRX2Y2I1eJ100000*%", 5, "mm") is None
    assert _parse_step_repeat_params(
        "%SRX2Y2I100000J100000*%", 5, "mm") == (2, 2, 1.0, 1.0)
    layer = parse_gerber(
        "%FSLAX45Y45*%\n%MOMM*%\nG04 Track Start*\n"
        "X0Y0D02*\nG02X100000Y0I1eJ0D01*\nM02*\n", "t.gbr")
    assert [seg.center_offset for seg in layer.drawn_track_segments] \
        == [None]


def test_rr_check4_huge_finite_coordinate_bound_clamp():
    # Round RR（step 89）：check4 源几何 wrapper 与文本坐标
    # 站点同阈值 1e9 钳制；改前 1e308 原样进几何。含界合法，
    # 超界计数回退/沿用既有降级，不猜坐标。
    stats = {}
    assert _pad_center(1e9, stats) == 1e9
    assert _pad_center(1e308, stats) is None  # Round RU 整 pad 跳过
    assert _component_position(-1e308, stats) == 0.0
    assert _line_endpoint(1e308, stats) == 0.0
    assert stats == {"malformed_check4_pad_center_inputs": 1,
                     "malformed_check4_position_inputs": 1,
                     "malformed_check4_line_endpoint_inputs": 1}, stats
    assert _decode_axis("1000000000.0", 6) == 1e9
    assert _decode_axis("1e308", 6) is None
    assert _parse_length_mm("5mm") == 5.0
    assert _parse_length_mm("1e308mm") is None
    points = _parse_drill_text(
        "METRIC\nT1C1e308\nT1\nX1e308Y2\nX3Y4\n", "x")
    assert [(p.x, p.y, p.diameter) for p in points] == [(3.0, 4.0, None)]


def test_rt_inch_drill_aperture_bound_after_conversion():
    # Round RT（step 91，RR 交叉验证残留）：钻孔/aperture 英制
    # 原始单位判界统一为换算后 mm 判界。改前钻孔英制 X2e9
    # （换算 7.87e7mm、界内）被原始判界误拒；直径原样入表
    # 却标 diameter_mm。现坐标/直径先 /25.4 换算后判界
    # （含界 1e9mm 合法），aperture 只判缩放后尺寸。
    points = _parse_drill_text(
        "T1C25.4\nT1\nX2000000000Y25.4\n"
        "X25400000000Y0\nX26000000000Y0\n", "t.drl")
    assert [(round(p.x, 2), p.y, p.diameter) for p in points] == [
        (78740157.48, 1.0, 1.0), (1e9, 0.0, 1.0)], points
    # 英制直径换算后判界：2.54e10/25.4=1e9 含界入表，
    # 2.6e10 换算超界不入表（diameter=None 既有回退）。
    points = _parse_drill_text(
        "T1C25400000000\nT2C26000000000\nT1\nX25.4Y25.4\n"
        "T2\nX50.8Y50.8\n", "t.drl")
    assert [(p.x, p.diameter) for p in points] == [
        (1.0, 1e9), (2.0, None)], points
    # 公制口径不变：含界合法、超界整点跳过/直径不入表。
    points = _parse_drill_text(
        "METRIC\nT1C1000000000\nT1\nX1000000000Y0\n"
        "X1000000001Y0\n", "t.drl")
    assert [(p.x, p.diameter) for p in points] == [(1e9, 1e9)], points
    # aperture 英制边界：原始 1e9/25.4 inch 缩放后 ≈1e9mm
    # 含界合法；4e7 inch 缩放 1.016e9mm 超界降级；公制含界
    # 合法、超界降级。判界只在缩放后 mm 口径。
    def _size(raw, units):
        layer = parse_gerber(
            f"%MO{units}*%\n%ADD10C,{raw}*%\n", "t.gbr")
        return _aperture_size_mm(layer, 10)

    size, reason = _size("39370078.74015748", "IN")
    assert reason == "" and abs(size[0] - 1e9) < 1e-3, (size, reason)
    assert _size("40000000", "IN") == (None, "unparsable_aperture_params")
    assert _size("1000000000", "MM") == ((1e9, 1e9), "")
    assert _size("1000000001", "MM") == (None, "unparsable_aperture_params")


def test_ru_check4_pad_via_center_skip_and_sr_pitch_bound():
    # Round RU（step 92）：check4 PAD/VIA 中心同族收口 + SR
    # 步距缩放后判界。改前 fixture 全 pad 中心畸形四焊盘重合
    # 于器件原点 x（计数 8）、VIA 中心畸形源过孔搬 (0,0)mm
    # （计数 2）；英制 SR I=1e9 原始界内、缩放后 2.54e10mm
    # 步距无界。现中心畸形/超界整条跳过、计数不变，SR 步距
    # 缩放后 mm 判界（含界 1e9mm 合法），超界畸形降级 None。
    def mutate(kind, **changes):
        out = []
        for line in PCB.read_text(encoding="utf-8").splitlines():
            if "||" in line:
                head_s, body_s = line.split("||", 1)
                try:
                    head = json.loads(head_s)
                    body = json.loads(body_s.rstrip("|"))
                except ValueError:
                    head, body = {}, {}
                if head.get("type") == kind and body:
                    body = dict(body); body.update(changes)
                    line = json.dumps(head) + "||" + json.dumps(body) + "|"
            out.append(line)
        path = Path(tempfile.mkdtemp(prefix="geotruth-check4-")) / "mut.epcb2"
        path.write_text("\n".join(out), encoding="utf-8")
        return path

    clean = load_pcb(PCB)
    assert len(clean.pads) == 4 and len(clean.vias) == 1
    model = load_pcb(mutate("PAD", centerX="junk", centerY=1e308))
    assert model.pads == []
    assert model.malformed_check4_pad_center_inputs == 8
    model = load_pcb(mutate("VIA", centerX="junk", centerY=1e308))
    assert model.vias == []
    assert model.malformed_check4_via_center_inputs == 2
    # None 未设：回退 0.0 不计数，记录保留（既有口径）。
    model = load_pcb(mutate("PAD", centerX=None, centerY=None))
    assert len(model.pads) == 4
    assert model.malformed_check4_pad_center_inputs == 0
    model = load_pcb(mutate("VIA", centerX=None, centerY=None))
    assert model.vias == [((0.0, 0.0), 0.508)]
    assert model.malformed_check4_via_center_inputs == 0
    # SR 步距缩放后判界：英制原始 1e9 缩放 2.54e10mm 超界
    # 畸形；39370078.74 inch 缩放 ≈1e9mm 含界合法；公制含界
    # 合法、超界畸形。
    assert _parse_step_repeat_params(
        "%SRX2Y2I1000000000.0J1.0*%", 5, "inch") is None
    params = _parse_step_repeat_params(
        "%SRX2Y2I39370078.74J1.0*%", 5, "inch")
    assert params is not None and abs(params[2] - 1e9) < 0.01, params
    assert _parse_step_repeat_params(
        "%SRX2Y2I1000000000.0J1.0*%", 5, "mm") == (2, 2, 1e9, 1.0)
    assert _parse_step_repeat_params(
        "%SRX2Y2I1000000001.0J1.0*%", 5, "mm") is None


def test_rv_gerber_inch_full_geometry_scale():
    # Round RV（step 93）：Gerber 英制全几何缩放。改前坐标/IJ
    # 原始值进 mm 几何（小 25.4 倍），aperture/SR 步距已缩放，
    # SR 展开 via 为未缩放基点+已缩放步距的混合值 (26.4, 3.0)；
    # 坐标判界原始单位，5e7 inch（真值 1.27e9mm）放行。现坐标/
    # IJ/SR 基点（即块内坐标）统一 ×25.4，判界换算后 mm 口径。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\n%ADD10C,0.04*%\n"
        "G04 Pad Start*\nD10*\n"
        "X100000Y200000D02*\nX200000Y200000D01*\nG04 Pad End*\n"
        "G04 Via Start*\nX300000Y100000D03*\nG04 Via End*\n"
        "G04 Track Start*\nX0Y0D02*\n"
        "G02X100000Y100000I100000J0D01*\nG04 Track End*\n"
        "%SRX2Y1I1.0J0*%\n"
        "G04 Via Start*\nX100000Y300000D03*\nG04 Via End*\n"
        "%SR*%\nM02*\n",
        "probe.gtl",
    )
    assert layer.units == "inch"
    assert layer.pad_endpoints == [(25.4, 50.8), (50.8, 50.8)]
    # via：基础 (76.2, 25.4)；SR 基点 (25.4, 76.2) + 步距
    # 25.4mm 展开 (50.8, 76.2)，计数对账 expanded=1。
    assert [(round(x, 6), round(y, 6)) for x, y in layer.via_points] == [
        (76.2, 25.4), (25.4, 76.2), (50.8, 76.2)]
    assert layer.step_repeat_expanded_via_point_count == 1
    assert layer.step_repeat_pitches_mm == ((25.4, 0.0),)
    assert layer.track_segments == (((0.0, 0.0), (25.4, 25.4)),)
    drawn = layer.drawn_track_segments
    assert len(drawn) == 1 and drawn[0].center_offset == (25.4, 0.0)
    # 弧 bbox 采样随 IJ/坐标缩放（半径 25.4mm，隆起至 y≈25.4）。
    assert layer.arc_bbox_points
    assert abs(max(y for _, y in layer.arc_bbox_points) - 25.4) < 0.1
    # aperture 既有缩放不变：0.04 inch = 1.016mm。
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    # modal 单轴继承 mm 值：X 省略继承 25.4，Y=1 inch=25.4。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\nG04 Via Start*\n"
        "X100000Y200000D03*\nY100000D03*\nG04 Via End*\nM02*\n",
        "modal.gtl",
    )
    assert layer.via_points == ((25.4, 50.8), (25.4, 25.4))
    # 判界换算后 mm：5e7 inch=1.27e9mm 与 4e7 inch=1.016e9mm
    # 整行不记录，39370078.74015 inch≈1e9mm 含界保留。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\nG04 Via Start*\n"
        "X5000000000000Y0D03*\nX3937007874015Y0D03*\n"
        "X4000000000000Y0D03*\nG04 Via End*\nM02*\n",
        "big.gtl",
    )
    assert len(layer.via_points) == 1
    assert abs(layer.via_points[0][0] - 1e9) < 0.01
    # IJ 超界（5e7 inch）缺失退弦：center_offset None 不猜。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\nG04 Track Start*\nX0Y0D02*\n"
        "G02X100000Y100000I5000000000000J0D01*\nG04 Track End*\nM02*\n",
        "arc.gtl",
    )
    assert layer.drawn_track_segments[0].center_offset is None
    # 公制口径不变：坐标原样、含界 1e9 合法、超界不记录。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOMM*%\nG04 Via Start*\n"
        "X100000Y200000D03*\nX100000000000000Y0D03*\n"
        "X100000000100000Y0D03*\nG04 Via End*\nM02*\n",
        "mm.gtl",
    )
    assert layer.via_points == ((1.0, 2.0), (1e9, 0.0))
    # _decode_axis scale 直调：默认 1.0 不变，英制缩放后判界。
    assert _decode_axis("100000", 5) == 1.0
    assert _decode_axis("100000", 5, 25.4) == 25.4
    assert _decode_axis("5000000000000", 5, 25.4) is None


def test_rw_aperture_defined_units_pinned():
    # Round RW（step 94）：aperture 定义时单位钉住。改前
    # _aperture_size_mm 按 layer 最终 units 缩放全部光圈，
    # %ADD 后中途 %MO 切换把先定义光圈误缩放 25.4 倍：
    # mm 定义 C1.016 后切 inch 得 25.8064、R2X1 得
    # (50.8, 25.4)；inch 定义 C0.04 后切 mm 得 0.04。
    # 判界亦双向翻转（见下）。现定义时单位入平行表
    # aperture_units（apertures 字典/schema 不变），判界
    # 仍缩放后 mm 口径。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOMM*%\n%ADD10C,1.016*%\n"
        "%ADD11R,2X1*%\n%MOIN*%\n%ADD12C,0.04*%\nM02*\n",
        "mm-in.gtl")
    assert layer.units == "inch"
    assert layer.aperture_units == {10: "mm", 11: "mm", 12: "inch"}
    # schema 不变：apertures 仍只有 shape/raw（直出 summary）。
    assert layer.apertures[10] == {"shape": "C", "raw": "1.016"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    assert _aperture_size_mm(layer, 11) == ((2.0, 1.0), "")
    assert _aperture_size_mm(layer, 12) == ((1.016, 1.016), "")
    # 反向：inch 先定义、切 mm 后定义，同真值。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\n%ADD10C,0.04*%\n"
        "%ADD11R,0.1X0.05*%\n%MOMM*%\n%ADD12C,1.016*%\nM02*\n",
        "in-mm.gtl")
    assert layer.units == "mm"
    assert layer.aperture_units == {10: "inch", 11: "inch", 12: "mm"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    assert _aperture_size_mm(layer, 11) == ((2.54, 1.27), "")
    assert _aperture_size_mm(layer, 12) == ((1.016, 1.016), "")
    # 同号重定义覆盖单位表：后定义口径为准。
    layer = parse_gerber(
        "%MOMM*%\n%ADD10C,25.4*%\n%MOIN*%\n%ADD10C,0.04*%\nM02*\n",
        "redef.gtl")
    assert layer.aperture_units == {10: "inch"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    layer = parse_gerber(
        "%MOIN*%\n%ADD10C,1*%\n%MOMM*%\n%ADD10C,1.016*%\nM02*\n",
        "redef2.gtl")
    assert layer.aperture_units == {10: "mm"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    # %ADD 前无 %MO：按初始 mm 钉住，后切 inch 不回溯。
    layer = parse_gerber("%ADD10C,1.016*%\n%MOIN*%\nM02*\n", "nomo.gtl")
    assert layer.aperture_units == {10: "mm"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    # 判界换算后 mm、按定义时单位：改前 mm 定义 5e7 切
    # inch 被误拒、inch 定义 5e7（真值 1.27e9mm）切 mm
    # 被误放行 5e7；现两向均按真值判。
    layer = parse_gerber(
        "%MOMM*%\n%ADD10C,50000000*%\n%MOIN*%\nM02*\n", "b1.gtl")
    assert _aperture_size_mm(layer, 10) == ((50000000.0, 50000000.0), "")
    layer = parse_gerber(
        "%MOIN*%\n%ADD10C,50000000*%\n%MOMM*%\nM02*\n", "b2.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unparsable_aperture_params")
    # 手工构造未填 aperture_units：回退 layer.units 既有口径。
    manual = GerberLayer(
        path="", display_name="", units="inch", decimal_places=5,
        apertures={10: {"shape": "C", "raw": "0.04"}},
        pad_strokes=(), pad_section_present=False)
    assert manual.aperture_units == {}
    assert _aperture_size_mm(manual, 10) == ((1.016, 1.016), "")


def test_rx_drill_unit_header_anchor_and_same_line_mo():
    # Round RX（step 95）之一：钻孔单位判定头行锚定。改前
    # 全文子串 "METRIC" 判公制，英制钻孔带 "; METRIC note"
    # 注释即整表误判，坐标/直径 (25.4, 50.8, 25.4) 大
    # 25.4 倍。现首个行首 METRIC/INCH 头声明为准，注释行
    # 与行尾 ";" 注释不参与；无头声明回退非注释代码段子串，
    # 皆无则英制（既有默认）。计数对账：每例恰 1 点。
    def drill(text):
        points = _parse_drill_text(text, "rx.drl")
        assert len(points) == 1, points
        point = points[0]
        return (point.x, point.y, point.diameter)

    # INCH 头 + METRIC 注释（含 fixture 式孔径注释）：英制。
    assert drill(
        "M48\nINCH,LZ,2:4\n; METRIC note\n"
        ";Hole size 1 = 25.4 METRIC\nT1C25.4\n%\nT1\nX25.4Y50.8\n"
    ) == (1.0, 2.0, 1.0)
    # METRIC 头 + INCH 注释：公制不变。
    assert drill(
        "M48\nMETRIC,LZ,0000.00000\n; INCH note\n"
        "T1C1.0\n%\nT1\nX1.0Y2.0\n"
    ) == (1.0, 2.0, 1.0)
    # 双声明以首个为准（改前两序皆误判/判公制）。
    assert drill(
        "INCH\nMETRIC\nT1C25.4\nT1\nX25.4Y50.8\n") == (1.0, 2.0, 1.0)
    assert drill(
        "METRIC\nINCH\nT1C1.0\nT1\nX1.0Y2.0\n") == (1.0, 2.0, 1.0)
    # 无头：仅注释含 METRIC（整行/行尾）不判公制。
    assert drill(
        "; METRIC note\nT1C25.4\nT1\nX25.4Y50.8\n") == (1.0, 2.0, 1.0)
    assert drill(
        "G90 ; METRIC\nT1C25.4\nT1\nX25.4Y50.8\n") == (1.0, 2.0, 1.0)
    # 无头回退：非注释代码段嵌 METRIC 子串仍判公制（既有
    # 非标准形态口径保留）；皆无声明英制默认不变。
    assert drill(
        "G90METRIC\nT1C1.0\nT1\nX1.0Y2.0\n") == (1.0, 2.0, 1.0)
    assert drill("T1C25.4\nT1\nX25.4Y50.8\n") == (1.0, 2.0, 1.0)
    # 头声明大小写/行首空白不敏感。
    assert drill(
        "  metric,lz,0000.00000\nT1C1.0\nT1\nX1.0Y2.0\n"
    ) == (1.0, 2.0, 1.0)

    # 之二：同物理行 %MO+余段。改前整行进 % 分支 continue，
    # units 不切换且同行坐标/IJ/%ADD 全吞（via 空、units
    # 停在 mm；切 mm 失败后后续坐标仍按 inch 缩放）。
    # 现先切换 units 再解析余段。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%MOIN*%X100000Y100000D03*\nY200000D03*\n"
        "G04 Via End*\nM02*\n", "rx-sameline-in.gtl")
    assert layer.units == "inch"
    assert layer.via_points == ((25.4, 25.4), (25.4, 50.8))
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\nG04 Via Start*\n"
        "X100000Y100000D03*\n%MOMM*%Y200000D03*\nY300000D03*\n"
        "G04 Via End*\nM02*\n", "rx-sameline-mm.gtl")
    assert layer.units == "mm"
    assert layer.via_points == ((25.4, 25.4), (25.4, 2.0), (25.4, 3.0))
    # 同行 %MO+弧 IJ：终点与 center_offset 按新单位缩放。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Track Start*\nX0Y0D02*\n"
        "%MOIN*%G02X100000Y100000I100000J0D01*\n"
        "G04 Track End*\nM02*\n", "rx-sameline-ij.gtl")
    assert layer.units == "inch"
    assert [(seg.start, seg.end, seg.center_offset)
            for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (25.4, 25.4), (25.4, 0.0))]
    # 同行 %MO+%ADD：光圈入表且定义时单位为新单位（RW 衔接）。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%%ADD10C,0.04*%\nM02*\n",
        "rx-sameline-add.gtl")
    assert layer.units == "inch"
    assert layer.aperture_units == {10: "inch"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")
    # 连续 %MO 前缀逐个剥，后者为准。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%MOIN*%%MOMM*%X100000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "rx-sameline-double.gtl")
    assert layer.units == "mm"
    assert layer.via_points == ((1.0, 2.0),)

    # 跨单位 modal 单轴继承补 pin（RV 残留）：last_x/last_y
    # 存 mm，切换后单轴行新轴按新单位、继承轴保持 mm 真值，
    # 双向皆然（改前实测已正确，本轮钉住防回归）。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOIN*%\nG04 Via Start*\n"
        "X100000Y200000D03*\n%MOMM*%\nY200000D03*\nX300000D03*\n"
        "G04 Via End*\nM02*\n", "rx-modal-in-mm.gtl")
    assert layer.via_points == ((25.4, 50.8), (25.4, 2.0), (3.0, 2.0))
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%MOMM*%\nG04 Via Start*\n"
        "X100000Y200000D03*\n%MOIN*%\nY100000D03*\nX200000D03*\n"
        "G04 Via End*\nM02*\n", "rx-modal-mm-in.gtl")
    assert layer.via_points == ((1.0, 2.0), (1.0, 25.4), (50.8, 25.4))


def test_ry_same_line_prefix_remainder_and_drill_comment_tools():
    # Round RY（step 96）之一：RX 同行余段口径推广到
    # %FS/%ADD/%LP/%SR 前缀。改前整行进 % 分支 continue：
    # FS 小数位与余段全吞（via 空）、ADD 光圈与坐标全吞、
    # ADD+ADD 时 10 号 raw 被污染为 "1.0*%%ADD11R,2.0X3.0"
    # 且 11 号丢失、LP clear 图元计数丢（0 vs 分行 1）、
    # SR 开块参数因余段解析失败计 malformed 且实例 0、
    # %SR*% 闭块+坐标被当新开块（块 2/malformed 2）。
    # 现已知前缀与余段拆两条逻辑行，同行与分行等价。
    layer = parse_gerber(
        "%FSLAX22Y22*%G04 Via Start*\nX100Y200D03*\n"
        "G04 Via End*\nM02*\n", "ry-sameline-fs.gtl")
    assert layer.via_points == ((1.0, 2.0),)
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%ADD10C,1.0*%X100000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "ry-sameline-add.gtl")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.aperture_units == {10: "mm"}
    assert layer.via_points == ((1.0, 2.0),)
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%ADD10C,1.0*%%ADD11R,2.0X3.0*%\nM02*\n",
        "ry-sameline-add-add.gtl")
    assert layer.apertures == {
        10: {"shape": "C", "raw": "1.0"},
        11: {"shape": "R", "raw": "2.0X3.0"},
    }
    # 链式 FS+ADD+G04：小数位与光圈先行、余段节名生效。
    layer = parse_gerber(
        "%FSLAX22Y22*%%ADD10C,1.0*%G04 Via Start*\n"
        "X100Y200D03*\nG04 Via End*\nM02*\n",
        "ry-sameline-chain.gtl")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    # ADD 在 MO 之前：定义时单位为旧单位（顺序语义不变）。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%ADD10C,1.0*%%MOIN*%G04 Via Start*\n"
        "X100000Y100000D03*\nG04 Via End*\nM02*\n",
        "ry-sameline-add-mo.gtl")
    assert layer.units == "inch"
    assert layer.aperture_units == {10: "mm"}
    assert layer.via_points == ((25.4, 25.4),)
    # LP 同行：极性边界先行，clear 图元计数与分行一致（1），
    # clear 点不入 via、后续 dark 点入 via。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%LPC*%X100000Y200000D03*\n%LPD*%\nX300000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "ry-sameline-lp.gtl")
    assert layer.clear_primitive_count == 1
    assert layer.via_points == ((3.0, 2.0),)
    # SR 开块同行：块内点展开（实例 2、malformed 0）；
    # SR 闭块同行：闭块先行、余段点在块外不展开。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%SRX2Y1I100000J0*%X100000Y200000D03*\n%SR*%\n"
        "G04 Via End*\nM02*\n", "ry-sameline-sr-open.gtl")
    assert layer.step_repeat_block_count == 1
    assert layer.step_repeat_instance_count == 2
    assert layer.step_repeat_malformed_block_count == 0
    assert layer.via_points == ((1.0, 2.0), (2.0, 2.0))
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%SRX2Y1I100000J0*%\nX100000Y200000D03*\n"
        "%SR*%X300000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "ry-sameline-sr-close.gtl")
    assert layer.step_repeat_block_count == 1
    assert layer.step_repeat_instance_count == 2
    assert layer.step_repeat_malformed_block_count == 0
    assert layer.via_points == ((1.0, 2.0), (2.0, 2.0), (3.0, 2.0))
    # 未知 % 前缀（%TF）RY 时不拆、整行吞；RZ 已窄修
    # 拆行（见 test_rz），此处断言随之更新为余段入账。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*\n"
        "%TF.FileFunction,Copper*%X100000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "ry-sameline-tf.gtl")
    assert layer.via_points == ((1.0, 2.0),)

    # 之二：钻孔注释不参与工具表/工具选择。改前 tool_re
    # 全文 finditer，注释行/行尾 ";T1C9.9" 覆盖真直径 1.0、
    # 仅注释定义时直径凭空 9.9；坐标行尾 ";T2" 还切换当前
    # 工具、本点直径先错。现逐行只取 ";" 前代码段。
    # 计数对账：每例点数与直径逐一钉住。
    def drill(text):
        return [(p.x, p.y, p.diameter)
                for p in _parse_drill_text(text, "ry.drl")]

    assert drill(
        "METRIC\nT1C1.0\n;T1C9.9\n%\nT1\nX1.0Y2.0\n"
    ) == [(1.0, 2.0, 1.0)]
    assert drill(
        "METRIC\nT1C1.0 ;T1C9.9\n%\nT1\nX1.0Y2.0\n"
    ) == [(1.0, 2.0, 1.0)]
    assert drill(
        "METRIC\n;T1C9.9\n%\nT1\nX1.0Y2.0\n"
    ) == [(1.0, 2.0, None)]
    assert drill(
        "METRIC\nT1C1.0 ; T2C9.9\nT2C2.0\n%\n"
        "T1\nX1.0Y2.0\nT2\nX3.0Y4.0\n"
    ) == [(1.0, 2.0, 1.0), (3.0, 4.0, 2.0)]
    assert drill(
        "METRIC\nT1C1.0\nT2C2.0\n%\nT1\n"
        "X1.0Y2.0 ;T2\nX3.0Y4.0\n"
    ) == [(1.0, 2.0, 1.0), (3.0, 4.0, 1.0)]


def test_rz_unknown_prefix_g04_and_add_macro_same_line():
    # Round RZ（step 97）之一：%TF/%TA/%TD/%AM 前缀+余段。
    # 改前整行吞（via 空）。终结符是 "*%" 对：%AM 宏体
    # "*" 分隔图元、属性值含 "*" 皆不截断；体内含 "%"
    # 或余段数字开头时终结/续文歧义，不拆披露；其余
    # 未知 % 前缀（%IR）RZ 时不拆、SA 已泛化（见
    # test_sa）。计数对账：每例 via 逐一。
    def via(body):
        layer = parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "rz.gtl")
        return layer

    for body in (
        "%TF.FileFunction,Copper,L1,Top*%X100000Y200000D03*\n",
        "%TA.AperFunction,SMDPad,CuDef*%X100000Y200000D03*\n",
        "%TD.AperFunction*%X100000Y200000D03*\n",
        "%TD*%X100000Y200000D03*\n",
        "%AMDonut*1,1,2.0,0,0,0*1,0,1.0,0,0,0*%"
        "X100000Y200000D03*\n",
        # 属性值含 "*": 按 "*%" 拆不截断。
        "%TF.Note,2*3*%X100000Y200000D03*\n",
    ):
        assert via(body).via_points == ((1.0, 2.0),), body
    # AM+ADD 链式：宏前缀拆后 ADD 入表、坐标入账。
    layer = via(
        "%AMDonut*1,1,2.0,0,0,0*%%ADD10Donut,1.0*%"
        "X100000Y200000D03*\n")
    assert layer.apertures == {10: {"shape": "Donut", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    # 歧义不拆披露：余段数字开头整行吞既有口径（%IR
    # 已随 SA 泛化拆行；单行 %AM 宏注释含 "%" 已于
    # Round SB 扫描拆行；属性值含 "%" 已于 Round SC
    # 同法扫描拆行，见 SC pin，此处不再 pin 旧口径）。
    assert via(
        "%TF.Note,a*%3 note*X100000Y200000D03*\n"
    ).via_points == ()

    # 之二：G04 注释+余段。改前整行 continue 吞坐标。
    # 按首个 "*" 拆、余段块首门同上；节名先切区段。
    layer = parse_gerber(
        "%FSLAX25Y25*%\nG04 Via Start*X100000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "rz-g04-section.gtl")
    assert layer.via_points == ((1.0, 2.0),)
    assert via("G04 hello*X100000Y200000D03*\n").via_points == (
        (1.0, 2.0),)
    assert via("G04*X100000Y200000D03*\n").via_points == (
        (1.0, 2.0),)
    # 链式 TF+G04+坐标、G04+TF+坐标逐个拆。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%TF.FileFunction,Copper*%"
        "G04 Via Start*X100000Y200000D03*\n"
        "G04 Via End*\nM02*\n", "rz-chain-tf-g04.gtl")
    assert layer.via_points == ((1.0, 2.0),)
    assert via(
        "G04 hello*%TF.FileFunction,Copper*%"
        "X100000Y200000D03*\n").via_points == ((1.0, 2.0),)
    # 注释含 "*" 后数字续文、无 "*" 注释带坐标文本：
    # 歧义不拆披露，整行吞。
    assert via(
        "G04 2*3 note*X100000Y200000D03*\n").via_points == ()
    assert via(
        "G04 hello X100000Y200000D03*\n").via_points == ()

    # 之三：双坐标/D 代码+坐标同行改前已正确，补 pin。
    assert via(
        "X100000Y200000D03*X300000Y200000D03*\n"
    ).via_points == ((1.0, 2.0), (3.0, 2.0))
    assert via(
        "X100000Y200000D03*Y300000D03*\n"
    ).via_points == ((1.0, 2.0), (1.0, 3.0))
    for select in ("D10*X100000Y200000D03*\n",
                   "G54D10*X100000Y200000D03*\n"):
        layer = parse_gerber(
            "%FSLAX25Y25*%\n%ADD10C,1.0*%\nG04 Pad Start*\n"
            + select + "G04 Pad End*\nM02*\n", "rz-dcode.gtl")
        assert [(s.points, s.aperture)
                for s in layer.pad_strokes] == [((1.0, 2.0), 10)]

    # 之四：ADD 宏形态前缀泛化拆行（RY 交叉残留）。改前
    # 无参宏/宏名含数字符号时正则不匹配、余段整吞而分行
    # 正常。RZ 只拆行、宏形态不入表；SA 入表泛化后宏
    # 形态入表（见 test_sa），此处断言随之更新。无形状
    # %ADD10*% RZ 不拆，SA 未知前缀泛化后余段入账、
    # 仍不入表。
    for body, shape, raw in (
        ("%ADD10MyMacro*%X100000Y200000D03*\n", "MyMacro", ""),
        ("%ADD10Rect1,2.0X3.0*%X100000Y200000D03*\n",
         "Rect1", "2.0X3.0"),
        ("%ADD10My_Macro-1,2.0*%X100000Y200000D03*\n",
         "My_Macro-1", "2.0"),
        ("%ADD10C*%X100000Y200000D03*\n", "C", ""),
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert layer.apertures == {
            10: {"shape": shape, "raw": raw}}, body
    layer = via(
        "%ADD10MyMacro*%%ADD11C,1.0*%X100000Y200000D03*\n")
    assert layer.apertures == {
        10: {"shape": "MyMacro", "raw": ""},
        11: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    layer = via("%ADD10*%X100000Y200000D03*\n")
    assert layer.via_points == ((1.0, 2.0),)
    assert layer.apertures == {}


def test_sa_multiline_macro_unknown_prefix_and_macro_add():
    # Round SA（step 98）之一：多行 %AM 宏体。改前无状态
    # 机：注释图元含坐标字样造幻影 via ((3,4),(1,2))、
    # 变量赋值含 X/Y 数字同然、注释 G36 使 region_count
    # =1、注释 D11 劫持 pad 光圈 10->11、注释单 X 污染
    # modal 使 Y 单轴行得 (3,2)。现开行后吞至首个 "*%"，
    # 闭合余段过块首门插回。计数对账：每例 via 逐一。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sa.gtl")

    for body in (
        # 正常多行宏：改前已正确，补 pin。
        "%AMDonut*\n1,1,2.0,0,0,0*\n1,0,1.0,0,0,0*%\n"
        "X100000Y200000D03*\n",
        # 注释/变量/G36 字样全吞，只剩真坐标 1 点。
        "%AMDonut*\n0 note X300000Y400000D03*\n"
        "1,1,2.0,0,0,0*%\nX100000Y200000D03*\n",
        "%AMBox*\n$1=X300000Y400000*\n21,1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n",
        "%AMBox*\n0 G36*\n21,1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n",
        # 开行同带图元、注释含 "%"（多行口径可判终结）。
        "%AMDonut*1,1,2.0,0,0,0*\n0 X300000Y400000D03*\n"
        "1,0,1.0,0,0,0*%\nX100000Y200000D03*\n",
        "%AMDonut*\n0 50% coverage X300000Y400000D03*\n"
        "1,1,2.0,0,0,0*%\nX100000Y200000D03*\n",
        # 闭合行余段：坐标/ADD 链式救回；闭合前注释坐标
        # 字样不入账。
        "%AMDonut*\n1,1,2.0,0,0,0*\n1,0,1.0,0,0,0*%"
        "X100000Y200000D03*\n",
        "%AMM*\n0 X300000Y400000D03*%X100000Y200000D03*\n",
        # 双宏连续：两段注释幻影皆吞。
        "%AMA*\n0 X300000Y400000D03*\n1,1,1,0,0,0*%\n"
        "%AMB*\n0 X500000Y600000D03*\n1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert layer.region_count == 0, body
    layer = via(
        "%AMM*\n1,1,1,0,0,0*%%ADD10C,1.0*%"
        "X100000Y200000D03*\n")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    # 闭合余段 G04 节名先切区段再解析。
    layer = via(
        "%AMM*\n0 x*\n1,1,1,0,0,0*%G04 Pad Start*\n"
        "D10*\nX100000Y200000D03*\nG04 Pad End*\n")
    assert layer.via_points == ()
    assert [(s.points, s.aperture)
            for s in layer.pad_strokes] == [((1.0, 2.0), 10)]
    # D 码劫持消除：pad 光圈保持 D10。
    layer = parse_gerber(
        "%FSLAX25Y25*%\n%ADD10C,1.0*%\n%ADD11C,2.0*%\n"
        "G04 Pad Start*\nD10*\n%AMBox*\n0 D11*\n"
        "21,1,1,1,0,0,0*%\nX100000Y200000D03*\n"
        "G04 Pad End*\nM02*\n", "sa-pad.gtl")
    assert [(s.points, s.aperture)
            for s in layer.pad_strokes] == [((1.0, 2.0), 10)]
    # modal 污染消除：宏内单 X 不继承，Y 单轴行无真
    # last_x 时丢弃；有真前点时继承真值 (1,1)->(1,2)。
    assert via(
        "%AMDonut*\n0 X300000*\n1,1,2.0,0,0,0*%\n"
        "Y200000D03*\n").via_points == ()
    assert via(
        "X100000Y100000D03*\n%AMM*\n0 X300000*\n"
        "1,1,1,0,0,0*%\nY200000D03*\n"
    ).via_points == ((1.0, 1.0), (1.0, 2.0))
    # 闭合余段数字开头歧义不插回披露，后续真坐标入账。
    assert via(
        "%AMM*\n1,1,1,0,0,0*%3X100000Y200000D03*\n"
        "X300000Y200000D03*\n").via_points == ((3.0, 2.0),)
    # 无闭合 "*%" 不进状态：维持旧逐行口径，真坐标不
    # 整段吞（畸形披露）。
    assert via(
        "%AMDonut*\n1,1,2.0,0,0,0*\n"
        "X100000Y200000D03*\n").via_points == ((1.0, 2.0),)

    # 之二：%AB 光圈块。改前块内模板几何计入 via
    # ((3,4),(1,2))；现吞至 %AB*%、块光圈入表判
    # unknown，闭合余段救回。同行开闭/开行余段为块
    # 内容同吞；无闭合维持旧口径披露。
    for body in (
        "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
        "X100000Y200000D03*\n",
        "%ABD10*%X300000Y400000D03*%AB*%"
        "X100000Y200000D03*\n",
        "%ABD10*%X300000Y400000D03*\n"
        "X500000Y600000D03*\n%AB*%X100000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert layer.apertures == {
            10: {"shape": "AB", "raw": ""}}, body
        assert _aperture_size_mm(layer, 10) == (
            None, "unknown_aperture_shape"), body
    assert via(
        "%ABD10*%\nX300000Y400000D03*\n"
    ).via_points == ((3.0, 4.0),)

    # 之三：未知/弃用 % 前缀+余段泛化拆行。改前同行
    # 整吞 via 空、分行 (1,2)；现同行与分行等价。语义
    # （IR 旋转/IP 极性/OF 偏移/MI 镜像）仍不应用，
    # 与分行同口径。链式/G04 余段逐个拆。
    for prefix in (
        "%IR90*%", "%IPPOS*%", "%IPNEG*%", "%OFX0Y0*%",
        "%INLayer1*%", "%LNTop*%", "%MIX0Y0*%", "%PD*%",
        "%ZZfoo*%",
    ):
        assert via(
            prefix + "X100000Y200000D03*\n"
        ).via_points == ((1.0, 2.0),), prefix
        assert via(
            prefix + "\nX100000Y200000D03*\n"
        ).via_points == ((1.0, 2.0),), prefix
    assert via(
        "%IR90*%%IPPOS*%X100000Y200000D03*\n"
    ).via_points == ((1.0, 2.0),)
    layer = via(
        "%IR90*%G04 Pad Start*\nX100000Y200000D03*\n"
        "G04 Pad End*\n")
    assert layer.via_points == ()
    assert [s.points for s in layer.pad_strokes] == [(1.0, 2.0)]
    # 歧义不拆披露：余段数字开头、体内含 "%"、空代码。
    # 单行 %AM 体内含 "%" 已于 Round SB、%TF 属性值含
    # "%" 已于 Round SC 扫描拆行修复（见 SB/SC pin），
    # 此处不再 pin 旧口径。
    for body in (
        "%IR90*%3X100000Y200000D03*\n",
        "%ZZ50%*%X100000Y200000D03*\n",
        "%*%X100000Y200000D03*\n",
    ):
        assert via(body).via_points == (), body

    # 之四：宏 ADD 入表与下游口径。改前纯字母宏名入表
    # 判 unknown_aperture_shape，宏无参/名含数字符号/
    # 标准无参不入表与真未定义同判 undefined_aperture
    # ——已定义报未定义、同物异判。现一律入表如实降级，
    # 真未定义/未选光圈口径不变。计数对账：每例 via 1。
    for add, shape, raw, reason in (
        ("%ADD10Donut,1.0*%", "Donut", "1.0",
         "unknown_aperture_shape"),
        ("%ADD10MyMacro*%", "MyMacro", "",
         "unknown_aperture_shape"),
        ("%ADD10Rect1,2.0X3.0*%", "Rect1", "2.0X3.0",
         "unknown_aperture_shape"),
        ("%ADD10My_Macro-1,2.0*%", "My_Macro-1", "2.0",
         "unknown_aperture_shape"),
        ("%ADD10My.Macro,1*%", "My.Macro", "1",
         "unknown_aperture_shape"),
        ("%ADD10C*%", "C", "", "unparsable_aperture_params"),
        ("%ADD10C,*%", "C", "", "unparsable_aperture_params"),
        ("%ADD10R,1.0*%", "R", "1.0",
         "unparsable_aperture_params"),
    ):
        layer = via(add + "\nX100000Y200000D03*\n")
        assert layer.via_points == ((1.0, 2.0),), add
        assert layer.apertures == {
            10: {"shape": shape, "raw": raw}}, add
        assert layer.aperture_units == {10: "mm"}, add
        assert _aperture_size_mm(layer, 10) == (None, reason), add
    # O/P 标准光圈展开判尺寸（Round TP，旧期望为
    # unknown_aperture_shape 降级，行为已变同步更新）。
    layer = via("%ADD10O,1.0X2.0*%\nX100000Y200000D03*\n")
    assert _aperture_size_mm(layer, 10) == ((1.0, 2.0), "")
    layer = via("%ADD10P,1.0X6*%\nX100000Y200000D03*\n")
    size, reason = _aperture_size_mm(layer, 10)
    assert reason == "" and size[0] == 1.0, (size, reason)
    layer = via("X100000Y200000D03*\n")
    assert _aperture_size_mm(layer, 99) == (
        None, "undefined_aperture")
    assert _aperture_size_mm(layer, None) == (
        None, "missing_aperture")
    # 标准形状入表/尺寸口径不变；宏重定义为 C 后单位
    # 表同步覆盖。
    layer = via("%ADD10C,1.0X0.5*%\nX100000Y200000D03*\n")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    layer = parse_gerber(
        "%MOMM*%\n%ADD10MyMacro*%\n%MOIN*%\n"
        "%ADD10C,0.04*%\nM02*\n", "sa-redef.gtl")
    assert layer.apertures == {10: {"shape": "C", "raw": "0.04"}}
    assert layer.aperture_units == {10: "inch"}
    assert _aperture_size_mm(layer, 10) == ((1.016, 1.016), "")


def test_sb_deprecated_ab_nested_am_single_and_drill_nonpositive():
    # Round SB（step 99）之一：弃用扩展命令语义。改前
    # 非恒等形态静默不应用且零披露：IR90 点 (1,2) 不
    # 旋转（真值 (-2,1)）、IPNEG 极性不反、OFA1B2
    # 不偏移、MIA1 不镜像，对账偏差无从归因。现语义
    # 仍不应用（变换交互面大、不猜），逐条计数进
    # unreconciled_counts 动态披露；恒等形态与 %IN/%LN
    # 命名不计数，零案例 schema 不变。计数对账逐例。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sb.gtl")

    for prefix, count in (
        ("%IR90*%", 1), ("%IR-90*%", 1), ("%IR180*%", 1),
        ("%IRabc*%", 1), ("%IPNEG*%", 1),
        ("%OFA1.0B2.0*%", 1), ("%OFX1Y0*%", 1),
        ("%IOA0B1*%", 1), ("%MIA1B0*%", 1),
        ("%MIA0B1*%", 1), ("%MIfoo*%", 1),
        ("%IR0*%", 0), ("%IR360*%", 0), ("%IPPOS*%", 0),
        ("%OFA0B0*%", 0), ("%OFX0Y0*%", 0),
        ("%MIA0B0*%", 0), ("%INLayer1*%", 0),
        ("%LNTop*%", 0),
    ):
        for body in (prefix + "\n", prefix):
            layer = via(body + "X100000Y200000D03*\n")
            assert layer.via_points == ((1.0, 2.0),), body
            assert layer.unapplied_deprecated_command_count == count, body
            assert layer.unreconciled_counts == (
                {"unapplied_deprecated_commands": count}
                if count else {}), body
    layer = via("%IR90*%%IPNEG*%\nX100000Y200000D03*\n")
    assert layer.unapplied_deprecated_command_count == 2
    assert layer.via_points == ((1.0, 2.0),)

    # 之二：%AB flash 几何边界。块内模板几何不入板上
    # 图元（SR/region/%LP 同吞，不进状态）；flash 引用
    # 块光圈点位入账、尺寸判 unknown 披露。嵌套 %AB
    # 改前首个闭合误闭外层、内层后几何泄漏幻影 via
    # (5,6) 且内层光圈不入表；现深度计数。内层
    # 定义只属外层模板体、不入全局表（Round UK
    # 口径更新：此前内外皆入表，模板内定义同号
    # 覆盖外层既有定义泄漏）；嵌套缺闭合维持旧
    # 口径不整段吞真几何（内层按顶层重处理入
    # 表，未闭合计数披露）。
    for body in (
        "%ABD10*%\n%SRX2Y1I1.0J0*%\nX300000Y400000D03*\n"
        "%SR*%\n%AB*%\nX100000Y200000D03*\n",
        "%ABD10*%\nG36*\nX300000Y400000D02*\n"
        "X500000Y400000D01*\nG37*\n%AB*%\n"
        "X100000Y200000D03*\n",
        "%ABD10*%\n%LPC*%\nX300000Y400000D03*\n%AB*%\n"
        "X100000Y200000D03*\nX300000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == (
            ((1.0, 2.0), (3.0, 2.0))
            if "%LPC" in body else ((1.0, 2.0),)), body
        assert layer.region_count == 0, body
        assert layer.unreconciled_counts == {}, body
    layer = via(
        "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
        "D10*\nX100000Y200000D03*\n")
    assert layer.via_points == ((1.0, 2.0),)
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    for body in (
        "%ABD10*%\n%ABD11*%\nX300000Y400000D03*\n%AB*%\n"
        "X500000Y600000D03*\n%AB*%\nX100000Y200000D03*\n",
        "%ABD10*%%ABD11*%X300000Y400000D03*%AB*%"
        "X500000Y600000D03*%AB*%X100000Y200000D03*\n",
        "%ABD10*%\n%ABD11*%\nX300000Y400000D03*\n%AB*%\n"
        "X100000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert sorted(layer.apertures) == (
            [10, 11] if body.count("%AB*%") == 1
            else [10]), body

    # 之三：单行 %AM 歧义。改前体内含 "%"（注释百分
    # 号）同行余段整吞 via 空、分行正常；现逐个扫描
    # "*%"、首个余段过块首门者为终结，注释内 "*%" 后
    # 续文不误拆，余段链式（ADD）救回。%TF 属性值含
    # "%" 已于 Round SC 同法修复（见 SC pin）；余段
    # 数字开头不拆披露不变。
    for body in (
        "%AMDonut*0 50% coverage*1,1,2.0,0,0,0*%"
        "X100000Y200000D03*\n",
        "%AMM*0 note *% still comment*1,1,1,0,0,0*%"
        "X100000Y200000D03*\n",
        "%AMMy.Macro-1*1,1,2.0,0,0,0*%"
        "X100000Y200000D03*\n",
    ):
        assert via(body).via_points == ((1.0, 2.0),), body
    layer = via(
        "%AMM*0 50%*1,1,1,0,0,0*%%ADD10C,1.0*%"
        "X100000Y200000D03*\n")
    assert layer.via_points == ((1.0, 2.0),)
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert via(
        "%AMM*1,1,1*%3X100000Y200000D03*\n"
        "X300000Y200000D03*\n").via_points == ((3.0, 2.0),)

    # 之四：钻孔直径非正降级。改前 T1C0/T1C-0.5 原样
    # 入表、点直径 0/-0.5 进对账；现不入表 diameter
    # =None 既有降级，重定义为非正移除旧条目不沿用，
    # 其后正直径重定义恢复。英制同口径。
    for text, diameter in (
        ("METRIC\nT1C0\nT1\nX1Y2\n", None),
        ("METRIC\nT1C-0.5\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C0\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0\nT1C0.5\nT1\nX1Y2\n", 0.5),
        ("INCH\nT1C0\nT1\nX25.4Y50.8\n", None),
        ("METRIC\nT1C0.5\nT1\nX1Y2\n", 0.5),
    ):
        points = _parse_drill_text(text, "sb.drl")
        assert len(points) == 1, text
        assert points[0].diameter == diameter, text


def test_sc_attribute_percent_am_lookahead_ab_inner_and_drill_malformed():
    # Round SC（step 100）之一：%TF/%TA/%TD/%TO 属性值
    # 含 "%" 同行余段。改前整吞 via 空（SB 只修 %AM）；
    # 现同法逐个扫描 "*%"、首个余段过块首门者为终结，
    # 值内 "*%" 后续文非块首不误拆、真终结救回。%TO
    # 与其余属性同口径（排除正则 T[AFDO] 一致）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sc.gtl")

    for body in (
        "%TF.Note,50%*%X100000Y200000D03*\n",
        "%TA.Note,50%*%X100000Y200000D03*\n",
        "%TD.Note,50%*%X100000Y200000D03*\n",
        "%TO.CmpRef,U1*%X100000Y200000D03*\n",
        "%TO.Note,50%*%X100000Y200000D03*\n",
        # 值内 "*%" 后续文、真终结在后：不误拆。
        "%TF.Note,a*%3 note*%X100000Y200000D03*\n",
        "%TF.Note,50% coverage*%X100000Y200000D03*\n",
    ):
        assert via(body).via_points == ((1.0, 2.0),), body
    # 余段数字开头无真终结：歧义不拆披露不变。
    assert via(
        "%TF.Note,a*%3 note*X100000Y200000D03*\n"
    ).via_points == ()

    # 之二：未闭合 %AM 全局前瞻误吞（SA 交叉残留）。
    # 改前 any() 扫全部后续行，后文 %ADD 的 "*%" 即进
    # 吞噬、ADD 不入表/坐标整吞。现前瞻限定到下一块
    # 首门行之前：真命令先于 "*%" 出现判无闭合不进
    # 状态；正常多行宏（体行数字/$ 起）吞噬不变。
    layer = via(
        "%AMFOO*\n0 note*\n%ADD10C,1.0*%\n"
        "X100000Y200000D03*\n")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    layer = via(
        "%AMFOO*\nX100000Y200000D03*\n%ADD10C,1.0*%\n")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    assert via(
        "%AMDonut*\n0 note X300000Y400000D03*\n"
        "1,1,1,0,0,0*%\nX100000Y200000D03*\n"
    ).via_points == ((1.0, 2.0),)

    # 之三：%AB 块内定义入表边界。块内 %ADD/%AM 是
    # 模板作用域定义，不入块外光圈表（改前已然，补
    # pin）：块光圈本身入表判 unknown，块内编号块外
    # flash 判 undefined 如实披露，不泄漏模板定义。
    for body in (
        "%ABD20*%\n%ADD21C,1.0*%\nX300000Y400000D03*\n"
        "%AB*%\nD21*\nX100000Y200000D03*\n",
        "%ABD20*%%ADD21C,1.0*%\n%AB*%\n"
        "X100000Y200000D03*\n",
        "%ABD20*%\n%AMInner*1,1,1,0,0,0*%\n"
        "%ADD21Inner*%\n%AB*%\nX100000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert layer.apertures == {
            20: {"shape": "AB", "raw": ""}}, body
        assert _aperture_size_mm(layer, 21) == (
            None, "undefined_aperture"), body

    # 之四：钻孔重定义为畸形移除旧条目。改前 inf/
    # 超界/不完整指数重定义沿用旧直径 0.5，与 SB
    # 非正移除口径不一致；现统一移除 diameter=None
    # 降级，其后正直径重定义恢复。首定义畸形同降级。
    for text, diameter in (
        ("METRIC\nT1C0.5\nT1C1e999\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C1e\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C1e308\nT1\nX1Y2\n", None),
        ("METRIC\nT1C1e999\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C1e999\nT1C0.8\nT1\nX1Y2\n", 0.8),
        ("METRIC\nT1C0.5\nT1\nX1Y2\n", 0.5),
    ):
        points = _parse_drill_text(text, "sc.drl")
        assert len(points) == 1, text
        assert points[0].diameter == diameter, text


def test_sd_drill_nonnumeric_ab_unclosed_and_am_gate():
    # Round SD（step 101）之一：钻孔非数值重定义一致性。
    # 改前 T1Cabc/T1C/T1C. 不匹配工具正则、沿用旧直径
    # 0.5，与 SC 畸形移除口径不一致；现 C 后非数值起
    # 统一移除 diameter=None，其后正直径恢复。合法形态
    # 不误伤：选择行 T1 无 C、注释内 T1Cabc、T1C.5、
    # T1C0.5F00S00 均保持。首定义非数值同降级，同行
    # 多定义按顺序处理。
    for text, diameter in (
        ("METRIC\nT1C0.5\nT1Cabc\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C.\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1C+abc\nT1\nX1Y2\n", None),
        ("METRIC\nT1Cabc\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5\nT1Cabc\nT1C0.8\nT1\nX1Y2\n", 0.8),
        ("METRIC\nT1C0.5 T1Cabc T1C0.8\nT1\nX1Y2\n", 0.8),
        ("METRIC\nT1C0.5\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5\n;T1Cabc\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C.5\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5F00S00\nT1\nX1Y2\n", 0.5),
    ):
        points = _parse_drill_text(text, "sd.drl")
        assert len(points) == 1, text
        assert points[0].diameter == diameter, text

    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sd.gtl")

    # 之二：%AB 无闭合块光圈 flash 边界。定义成立保留
    # 入表（flash 判 unknown、via 入账），块内几何按
    # 旧口径进板上几何；改前零披露，现逐块计数进
    # unreconciled_counts。闭合块不计数；嵌套缺闭合
    # 按净未闭合块数计（同行多开拆行重处理不重复计）。
    layer = via(
        "%ABD20*%\nX300000Y400000D03*\n"
        "D20*\nX100000Y200000D03*\n")
    assert layer.via_points == ((3.0, 4.0), (1.0, 2.0))
    assert layer.apertures == {20: {"shape": "AB", "raw": ""}}
    assert _aperture_size_mm(layer, 20) == (
        None, "unknown_aperture_shape")
    assert layer.unreconciled_counts == {
        "unclosed_aperture_blocks": 1}
    layer = via(
        "%ABD20*%\nX300000Y400000D03*\n%AB*%\n"
        "D20*\nX100000Y200000D03*\n")
    assert layer.via_points == ((1.0, 2.0),)
    assert layer.unreconciled_counts == {}
    for body, count in (
        ("%ABD20*%%ABD21*%\nX300000Y400000D03*\n", 2),
        ("%ABD20*%\n%ABD21*%\nX300000Y400000D03*\n", 2),
        ("%ABD20*%\n%ABD21*%\nX300000Y400000D03*\n"
         "%AB*%\nD20*\nX100000Y200000D03*\n", 1),
        ("%ABD20*%%ABD21*%\nX300000Y400000D03*\n"
         "%AB*%\nD20*\nX100000Y200000D03*\n", 1),
    ):
        assert via(body).unreconciled_counts == {
            "unclosed_aperture_blocks": count}, body

    # 之三：%AM 前瞻门字行误判量化。改前 Xnote/Dnote/
    # Gnote 单字母即触发门判无闭合，后续注释几何字样
    # 泄漏幻影 via (3,4)；现门字须成真命令形态，非
    # 规范宏体行不触发、吞噬至真终结。G04/X 数值类
    # 真命令形态与未闭合后真命令不可区分，仍触发门
    # （量化边界 pin 住）；未闭合 %AM 后真命令救援不变。
    for gate_line in ("Xnote*\n", "Dnote*\n", "Gnote*\n",
                      "Inote*\n", "Jnote*\n", "Mnote*\n"):
        assert via(
            "%AMFOO*\n0 comment*\n" + gate_line
            + "0 X300000Y400000D03*\n1,1,1,0,0,0*%\n"
            "X100000Y200000D03*\n"
        ).via_points == ((1.0, 2.0),), gate_line
    # SJ 语义更新：0 注释不消耗豁免，G04 成首体行
    # 豁免、宏闭合吞噬，不再泄漏 (3,4) 计未闭合。
    assert via(
        "%AMFOO*\n0 comment*\nG04 note*\n"
        "0 X300000Y400000D03*\n1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n"
    ).via_points == ((1.0, 2.0),)
    layer = via(
        "%AMFOO*\n0 comment*\n%ADD10C,1.0*%\n"
        "X100000Y200000D03*\n")
    assert layer.apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert layer.via_points == ((1.0, 2.0),)
    # 追加强 pin（SC 交叉验证）：闭合宏首个体行即坐标
    # 行，体内 X..Y..D03 不入账、块后坐标正常。前瞻
    # 首个体行豁免门判定；未闭合后首行真坐标+次行
    # %ADD 救援、首行注释闭合+余段口径不变。
    assert via(
        "%AMDonut*\nX300000Y400000D03*\n"
        "1,1,1,0,0,0*%\nX100000Y200000D03*\n"
    ).via_points == ((1.0, 2.0),)
    assert via(
        "%AMDonut*\n0 X300000Y400000D03*\n"
        "1,1,1,0,0,0*%\nX100000Y200000D03*\n"
    ).via_points == ((1.0, 2.0),)


def test_se_am_unclosed_drill_params_and_blank_first_line():
    # Round SE（step 102）之一：%AM 未闭合披露计数。
    # 改前判无闭合零披露；现与 %AB 同口径逐块计数进
    # unreconciled_counts 动态键 unclosed_macro_blocks，
    # 闭合/单行闭合不计，两未闭合计 2，真命令救援
    # 口径不变（%ADD 入表、坐标入账）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "se.gtl")

    for body, vias, count in (
        ("%AMFOO*\n0 comment*\n", (), 1),
        ("%AMFOO*\n0 comment*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 1),
        ("%AMFOO*\n0 a*\n%AMBAR*\n0 b*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 2),
        ("%AMFOO*\n0 comment*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*0 comment*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        # 之三：次行起真命令形态宏体行泄漏披露评估。
        # G04 真命令形态触发门、注释几何泄漏幻影 via
        # (3,4) 口径不变（不可区分不猜），但计数 1 使
        # 泄漏可归因；首行真坐标+次行真命令同计。
        # SJ 语义更新：0 注释不消耗豁免，G04 首体行
        # 豁免宏闭合，不再泄漏/计未闭合（见 SD 注）。
        ("%AMFOO*\n0 comment*\nG04 note*\n"
         "0 X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\nX300000Y400000D03*\n"
         "X100000Y200000D03*\n", ((3.0, 4.0), (1.0, 2.0)), 1),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body
    assert via(
        "%AMFOO*\n0 comment*\n%ADD10C,1.0*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {10: {"shape": "C", "raw": "1.0"}}

    # 追加（SD 交叉验证）：%AM 后空行/纯空白行不消耗
    # 首行豁免。改前 offset==0 被空行消耗，闭合宏首行
    # 坐标触发门、泄漏幻影 via (3,4)；现首个非空体行
    # 豁免，体内坐标吞噬、计数 0。空行后 %ADD 救援
    # 与计数不变。
    for blank in ("\n", "   \n\t\n"):
        layer = via(
            "%AMFOO*\n" + blank
            + "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
            "X100000Y200000D03*\n")
        assert layer.via_points == ((1.0, 2.0),), blank
        assert layer.unreconciled_counts == {}, blank
    layer = via(
        "%AMFOO*\n\n%ADD10C,1.0*%\nX100000Y200000D03*\n")
    assert layer.via_points == ((1.0, 2.0),)
    assert layer.unreconciled_counts == {
        "unclosed_macro_blocks": 1}

    # 之二：钻孔工具其余参数畸形边界。改前尾随垃圾/
    # F/S 畸形全忽略直径入表，C 前参数序不入表、畸形
    # 前参重定义沿用旧条目；现 C 前/后参数须字母+有限
    # 数值，畸形与畸形直径同口径移除 diameter=None。
    for text, diameter in (
        ("METRIC\nT1C0.5F00S00\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5 F00 S00\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1F00S00C0.5\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5H2\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5Z-0.1\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5S-1\nT1\nX1Y2\n", 0.5),
        ("METRIC\nT1C0.5Fabc\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5F\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5F1e\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5F1e999\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5XYZ\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5.5\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5F00S00GARBAGE\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.5 GARBAGE\nT1\nX1Y2\n", None),
        ("METRIC\nT1FabcC0.5\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.9\nT1C0.5XYZ\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.9\nT1FabcC0.5\nT1\nX1Y2\n", None),
        ("METRIC\nT1C0.9\nT1F00S00C0.5\nT1\nX1Y2\n", 0.5),
    ):
        points = _parse_drill_text(text, "se.drl")
        assert len(points) == 1, text
        assert points[0].diameter == diameter, text
    # 同行多定义空格/连写逐个处理。
    for text in ("METRIC\nT1C0.5F00S00 T2C0.6\n",
                 "METRIC\nT1C0.5T2C0.6\n"):
        points = _parse_drill_text(
            text + "T1\nX1Y2\nT2\nX3Y4\n", "se.drl")
        assert [p.diameter for p in points] == [0.5, 0.6], text


def test_sf_am_variants_drill_selection_and_block_comments():
    # Round SF（step 103）之一：%AM 开行形态变体。
    # 改前空格/空名/无 * 开行不进前瞻，闭合宏首行
    # 坐标泄漏幻影 via (3,4)、未闭合零计数，单行
    # 空格名 % 注释余段整吞；现名段放宽、无 * 整行
    # 同走前瞻+计数，符号名口径不变。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sf.gtl")

    for body, vias, count in (
        ("%AMFOO BAR*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AM*\nX300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO%\nX300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO\nX300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO-BAR*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO BAR*0 100% note*%X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO%\n0 c*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 1),
        ("%AMFOO BAR*\n0 c*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 1),
        ("%AM*\n0 c*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 1),
        ("%AMFOO%X100000Y200000D03*\n",
         ((1.0, 2.0),), 1),
        # 之三：%AB/%AM 块内空行与注释行。空行不扰
        # 深度/终结；%AB 注释内开/闭 token 不计深度
        # （改前误闭泄漏 (3,4)/误开计未闭合），注释后
        # 真闭合同行照常；仅注释闭合者判未闭合计 1、
        # 几何旧口径。%AM G04 次行门与计数口径不变
        # （SD/SE 不可区分不猜），首行注释豁免不变。
        ("%ABD10*%\n\nG04 note*\nX300000Y400000D03*\n"
         "\n%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%\nG04 %AB*% note*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\nG04 %ABD11*% note*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\nX300000Y400000D03*\nG04 note*%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\n0 c*\n\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\nG04 note*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        # SJ 语义更新：0 注释不消耗豁免（见 SD 注）。
        ("%AMFOO*\n0 c*\nG04 note*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body
    layer = via(
        "%ABD10*%\nX300000Y400000D03*\nG04 %AB*%\n"
        "X100000Y200000D03*\n")
    assert layer.via_points == ((3.0, 4.0), (1.0, 2.0))
    assert layer.unreconciled_counts == {
        "unclosed_aperture_blocks": 1}
    assert via(
        "%ABD10*%\nG04 %ABD11*% note*\n"
        "X300000Y400000D03*\n%AB*%\nX100000Y200000D03*\n"
    ).apertures == {10: {"shape": "AB", "raw": ""}}

    # 之二：钻孔选择行参数畸形与定义行同行坐标。
    # 改前连写选择不切换沿用旧直径、T1.5 误切换、
    # 坐标后 T 提前生效；现合法参数/连写坐标切换，
    # 畸形选择降级 None，定义+坐标分行等价（点沿
    # 用当前工具、定义照常入表），坐标后选择延后。
    for text, diameters in (
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1F00S00\nX3Y4\n", [0.6, 0.5]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1XYZ\nX3Y4\n", [0.6, None]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1Fabc\nX3Y4\n", [0.6, None]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1.5\nX3Y4\n", [0.6, None]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1 GARBAGE\nX3Y4\n", [0.6, None]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "T1X3Y4\n", [0.6, 0.5]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1\nX1Y2 T2\n"
         "X3Y4\n", [0.5, 0.6]),
        ("METRIC\nT2C0.6\nT2\nX1Y2\nT1C0.5X3Y4\n"
         "T1\nX5Y6\n", [0.6, 0.6, 0.5]),
        ("METRIC\nT2C0.6\nT2\nX1Y2\nT1C0.5 X3Y4\n"
         "T1\nX5Y6\n", [0.6, 0.6, 0.5]),
        # 追加（SE 交叉验证）：C 后参数含 C、空格
        # 数字/点号垃圾、畸形重定义沿用旧条目三窄
        # 残留，同畸形移除口径；合法选择参数/坐标与
        # 空格下一定义不误伤。
        ("METRIC\nT1C0.9\nT1C0.5C0.6\nT1\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.9\nT1C0.5 .5\nT1\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.9\nT1C0.5 123\nT1\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.9\nT1C0.5.5\nT1\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.9\nT1GARBAGE\nT1\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.5 T2C0.6\nT1\nX1Y2\n"
         "T2\nX3Y4\n", [0.5, 0.6]),
        ("METRIC\nT1C0.5\nT1F00S00\nX1Y2\n", [0.5]),
    ):
        points = _parse_drill_text(text, "sf.drl")
        assert [p.diameter for p in points] == diameters, text


def test_sg_am_percent_name_drill_sequence_and_comment_bounds():
    # Round SG（step 104）之一：%AM 名段含 "%" 与开行
    # 同行体首行豁免。改前 %AMFOO%BAR* 不进前瞻，
    # 闭合首行坐标泄漏 (3,4)、未闭合零计数、单行
    # 余段整吞；现名段任意非 "*" 字符。开行同行体段
    # 消耗首行豁免：图元段后次行坐标与分行同口径
    # 触发门计未闭合，开行无体段豁免不变。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sg.gtl")

    for body, vias, count in (
        ("%AMFOO%BAR*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO%BAR\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO%BAR*0 100% note*%X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO%BAR*\n0 c*\n%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 1),
        ("%AMFOO%BAR%X100000Y200000D03*\n",
         ((1.0, 2.0),), 1),
        ("%AMFOO*1,1,1,0,0,0*\nX300000Y400000D03*\n"
         "2,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((3.0, 4.0), (1.0, 2.0)), 1),
        ("%AMFOO*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        # 之三：%AB 开行同行注释后几何与双 G04 注释
        # （SF 交叉验证追加：strip 只剥首段时第二段
        # 假闭误闭泄漏 (3,4)、假开计未闭合光圈入表；
        # 现循环剥离至段尾）。注释后模板几何同行/
        # 次行皆吞、真闭合后几何照常。
        ("%ABD10*%G04 note*X300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%G04 note*X300000Y400000D03*"
         "%AB*%X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%G04 a*G04 %AB*% b*"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%G04 a*G04 %ABD11*% b*"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\nG04 a*G04 %AB*% b*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\nG04 a*G04 %ABD11*% b*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        # 之三续：%AM 吞噬内 G04/0 注释含 "*%" 不误
        # 终结（改前次行 G04 计未闭合、首行误终结后
        # 体行泄漏），注释后真终结同行判闭合；注释
        # 后坐标行仍触发门（豁免已消耗、不可区分）。
        ("%AMFOO*\nG04 note *% more*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*\n0 c*\nG04 note *% more*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*\n0 note *% more*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*G04 note *% more*1,1,1,0,0,0*%"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\n0 c*\nG04 note*1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        # SK 语义更新：G04 注释行不消耗豁免（豁免链
        # 定版），注释后坐标行成首体行豁免、宏闭合
        # 吞噬，不再泄漏 (3,4) 计未闭合。
        ("%AMFOO*\nG04 note *% more*\n"
         "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body
    assert via(
        "%ABD10*%G04 a*G04 %ABD11*% b*"
        "X300000Y400000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {10: {"shape": "AB", "raw": ""}}

    # 之二：钻孔多工具连写与 G 码前缀选择。改前
    # T1T2/T1 T2 降级 None（T1T2 更移除 T1 条目）、
    # G90T1/G05T1 不切换沿用旧直径；现序列末个为
    # 准、G 前缀可连写，畸形段整行降级，坐标后
    # 序列 pending 延至下一点。
    for text, diameters in (
        ("METRIC\nT1C0.5\nT2C0.6\nT1T2\nX1Y2\n", [0.6]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1 T2\nX1Y2\n", [0.6]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1T2X3Y4\n", [0.6]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1F00T2\nX1Y2\n"
         "T1\nX3Y4\n", [0.6, 0.5]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1XYZ T2\nX1Y2\n",
         [None]),
        ("METRIC\nT1C0.5\nT2C0.6\nT2\nX1Y2\n"
         "G90T1\nX3Y4\n", [0.6, 0.5]),
        ("METRIC\nT1C0.5\nG05T1\nX1Y2\n", [0.5]),
        ("METRIC\nT1C0.5\nG90G05 T1 X3Y4\n", [0.5]),
        ("METRIC\nT1C0.5\nT2C0.6\nG90T1T2\nX1Y2\n",
         [0.6]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1\nX1Y2G90T2\n"
         "X3Y4\n", [0.5, 0.6]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1\nX1Y2 T2T1\n"
         "X3Y4\n", [0.5, 0.5]),
    ):
        points = _parse_drill_text(text, "sg.drl")
        assert [p.diameter for p in points] == diameters, text


def test_sh_drill_zero_definition_concat_and_comment_bounds():
    # Round SH（step 105）之一：钻孔 G93 零点/G90 坐标
    # 行选择与定义段连写。改前 G93X10Y10 幻影点入账
    # 且后续不偏移、T1T2C0.6/T1C0.9T2 整行降级
    # None；现 G93 只设零点后续减偏移、尾随选择延至
    # 下一点，G90 坐标行入点不变，定义段连写以末个
    # 选择段为准、纯定义不切换（SF 口径）。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nG93X10Y10\nX11Y12\n",
         [(1.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nG93X10Y10T1\nX11Y12\n",
         [(1.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nG90X11Y12\n",
         [(11.0, 12.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1T2C0.6\nX1Y2\nT2\nX3Y4\n",
         [(1.0, 2.0, 0.5), (3.0, 4.0, 0.6)]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1C0.9T2\nX1Y2\n",
         [(1.0, 2.0, 0.6)]),
        ("METRIC\nT1C0.5\nT2C0.6\nT1T2C0.9X1Y2\n",
         [(1.0, 2.0, 0.5)]),
        ("METRIC\nT2C0.6\nT2\nX1Y2\nT1C0.5X3Y4\n"
         "T1\nX5Y6\n",
         [(1.0, 2.0, 0.6), (3.0, 4.0, 0.6),
          (5.0, 6.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sh.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 同行 G04 体段豁免与无 "*" 注释吞噬。
    # 改前同行 G04 段消耗首行豁免、次行坐标泄漏计
    # 未闭合；无 "*" G04 次行触发门计未闭合。现同行
    # 全 G04 段不消耗豁免（含图元段照常消耗），无
    # "*" G04 不触发门不消耗豁免；带 "*" G04 次行门
    # 不变（SF pin）。
    # 之三：%AB 三段注释与嵌套块注释深度（改前已
    # 正确、pin 住）：三段注释内假开/闭 token 不计
    # 深度、嵌套块内注释假闭不误闭外层、真闭合后
    # 几何照常、内外光圈皆入表。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sh.gtl")

    for body, vias, count in (
        ("%AMFOO*G04 note*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*G04 note*1,1,1,0,0,0*\n"
         "X300000Y400000D03*\n2,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n",
         ((3.0, 4.0), (1.0, 2.0)), 1),
        ("%AMFOO*\n0 c*\nG04 note\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*\nG04 note\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        # SJ 语义更新：0 注释不消耗豁免（见 SD 注）。
        ("%AMFOO*\n0 c*\nG04 note*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%G04 a*G04 b*G04 %AB*% c*"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\n%ABD11*%\n"
         "G04 a*G04 b*G04 %AB*% c*\n"
         "X300000Y400000D03*\n%AB*%\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\n%ABD11*%\n"
         "G04 a*G04 %ABD12*% b*G04 c*\n"
         "X300000Y400000D03*\n%AB*%\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body
    # 嵌套 ABD11 只属外层模板体、不入全局表
    # （Round UK 口径更新，此前内外皆入表）。
    assert via(
        "%ABD10*%\n%ABD11*%\nG04 a*G04 %ABD12*% b*"
        "G04 c*\nX300000Y400000D03*\n%AB*%\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""}}


def test_si_drill_incremental_zero_and_comment_bounds():
    # Round SI（step 106）之一：钻孔 G91 增量与 G93
    # 无坐标行。改前 G91 坐标当绝对点、后续不累加，
    # G93 裸行不设零点。现 G90/G91 modal（行首末个
    # 为准、裸行/带选择切换、坐标后尾段延至下一点），
    # 增量以当前点累加后再减零点、累加超界整点跳过
    # 当前点不更新；G93 无坐标行以当前点为零点，
    # 单轴残坐标不设零（SJ 已更新，见下）。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG91X1Y2\nX1Y1\n"
         "G90X20Y20\nX21Y21\n",
         [(10.0, 10.0, 0.5), (11.0, 12.0, 0.5),
          (12.0, 13.0, 0.5), (20.0, 20.0, 0.5),
          (21.0, 21.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG91\nX1Y2\nG90\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (11.0, 12.0, 0.5),
          (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX1Y2G91\nX1Y1\n",
         [(10.0, 10.0, 0.5), (1.0, 2.0, 0.5),
          (2.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93\nX11Y12\n",
         [(10.0, 10.0, 0.5), (1.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nG93\nX11Y12\n",
         [(11.0, 12.0, 0.5)]),
        # SJ 语义更新：单轴 modal 继承后 G93X11 以
        # (11, 继承 10) 设零，次点 (0,2)；SI 单轴
        # 不设零口径作废。
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93X11\nX11Y12\n",
         [(10.0, 10.0, 0.5), (0.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nG93X10Y10\nG91X1Y1\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1000000000Y0\nG91X1Y0\n"
         "G90X1Y1\n",
         [(1000000000.0, 0.0, 0.5), (1.0, 1.0, 0.5)]),
        # G93 设零后 G90 仍减零点（SH 交叉验证口径
        # 缺口，SI 定版）：G90/G91 坐标模式与 G93
        # 零点正交，G90 只切回绝对坐标、不清除偏移；
        # 增量累加同减零点（上方 G91 组合例）。
        ("METRIC\nT1C0.5\nT1\nG93X10Y10\nG90X11Y12\n"
         "X12Y13\n",
         [(1.0, 2.0, 0.5), (2.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93\nG90X11Y12\n",
         [(10.0, 10.0, 0.5), (1.0, 2.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "si.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 同行 0 注释体段豁免。改前同行 0 段
    # 消耗首行豁免、次行坐标泄漏计未闭合；现同行全
    # G04/0 注释段不消耗豁免（含图元段照常消耗）。
    # 之三：%AB 未闭合 G04 注释段边界（改前已正确、
    # pin 住）：无 "*" 注释行/同行未闭合段内假开/
    # 假闭 token 不计深度，嵌套块内同，块外三段注释
    # 后开块照常，真闭合后几何照常。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "si.gtl")

    for body, vias, count in (
        ("%AMFOO*0 note*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*0 note*G04 x*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*0 note\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*0 note*1,1,1,0,0,0*\n"
         "X300000Y400000D03*\n2,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n",
         ((3.0, 4.0), (1.0, 2.0)), 1),
        ("%ABD10*%\nG04 note\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%G04 %AB*%\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%\n%ABD11*%\nG04 note\n"
         "X300000Y400000D03*\n%AB*%\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("G04 a*G04 b*G04 c*\n%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body



def test_sj_drill_single_axis_repeat_slot_and_comment_bounds():
    # Round SJ（step 107）之一：钻孔单轴 modal 继承
    # 与 R 重复/G85 槽孔。改前单轴整点丢失、R 偏移
    # 当坐标点、G85 第二端点丢失。现单轴绝对继承
    # 另一轴（初始原点）/增量另一轴零、YX 序同认；
    # R<count>X<dx>Y<dy> 步距累加（超 10000 跳过、
    # 超界止于界内）；G85 两端点入账、任一端畸形
    # 整槽跳过。SI 交叉三残留：G93 裸轴不设零、
    # 尾段 T/G 任意序 pending、G04 注释尾不丢。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX20\nY30\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5),
          (20.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX20\nY30\n",
         [(20.0, 0.0, 0.5), (20.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nY30X20\n",
         [(20.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG91X5\nY5\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (15.0, 15.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nR3X5Y0\n"
         "X100Y100\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (25.0, 10.0, 0.5),
          (100.0, 100.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2Y5\n",
         [(10.0, 10.0, 0.5), (10.0, 15.0, 0.5),
          (10.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nR10001X5\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX999999990Y0\nR3X5\n",
         [(999999990.0, 0.0, 0.5),
          (999999995.0, 0.0, 0.5),
          (1000000000.0, 0.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G85X20Y10\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5),
          (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G85X20\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G85X1e999Y10\n"
         "X30Y30\n",
         [(30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93X\nX11Y12\n",
         [(10.0, 10.0, 0.5), (11.0, 12.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93Y-\nX11Y12\n",
         [(10.0, 10.0, 0.5), (11.0, 12.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX1Y2T2G91\n"
         "X1Y1\n",
         [(1.0, 2.0, 0.5), (2.0, 3.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX1Y2G91T2\n"
         "X1Y1\n",
         [(1.0, 2.0, 0.5), (2.0, 3.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX1Y2G91G04note\nX1Y1\n",
         [(1.0, 2.0, 0.5), (2.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y2T2G91G04 note\nX1Y1\n",
         [(1.0, 2.0, 0.5), (2.0, 3.0, 0.9)]),
    ):
        parsed = _parse_drill_text(text, "sj.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 同行/次行 0 注释含图元字样边界。
    # 改前次行 0 注释消耗豁免泄漏计未闭合；现 0
    # 注释不消耗豁免（含图元字样同），真终结判闭合。
    # 之三：%AB G04 注释段后真闭合余段几何（改前
    # 已正确 pin）与块内 0 注释段（改前假闭泄漏，
    # 现同 G04 剥离，闭合余段 0 注释不吞几何）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sj.gtl")

    for body in (
        "%AMFOO*0 X300000Y400000D03 note*\n"
        "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n",
        "%AMFOO*\n0 note*\nX300000Y400000D03*\n"
        "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
        "%AMFOO*\n0 X300000Y400000D03 note*\n"
        "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
        "X100000Y200000D03*\n",
        "%AMFOO*\n0 note*%\nX100000Y200000D03*\n",
        "%ABD10*%\nG04 note*%AB*%X100000Y200000D03*\n",
        "%ABD10*%G04 note*%AB*%X100000Y200000D03*\n",
        "%ABD10*%\n0 note %AB*% fake*\n"
        "X300000Y400000D03*\n%AB*%\n"
        "X100000Y200000D03*\n",
        "%ABD10*%\nX300000Y400000D03*\n"
        "%AB*%0 note*X100000Y200000D03*\n",
    ):
        layer = via(body)
        assert layer.via_points == ((1.0, 2.0),), body
        assert layer.unreconciled_counts == {}, body


def test_sk_drill_repeat_slot_tail_and_comment_chains():
    # Round SK（step 108）之一：钻孔 R/G85 组合与
    # 单轴尾段 pending。改前 R 段后带 T/G 尾段整段
    # 不认（偏移当坐标/并入单轴点、尾随丢），R+G85
    # 只以第二端点为基累加丢重复槽首端点。现 R 段
    # 后 T/G04/G90/G91/G93 尾段 pending 延至下一点，
    # 槽孔两端点整组逐轮同偏移（任一超界整组止），
    # G91 基点增量解析+步距恒增量组合 pin 住；单轴
    # 尾段 T/G91 改前已正确 pin 住。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX1Y1G85X3Y1R2X0Y2\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (1.0, 3.0, 0.5), (3.0, 3.0, 0.5),
          (1.0, 5.0, 0.5), (3.0, 5.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX1Y1R2X2Y0T2\n"
         "X9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5), (9.0, 9.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1R2X2Y0G91\nX1Y1\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5), (6.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX1Y1\n"
         "R2X2Y0T2\nX9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5), (9.0, 9.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX10Y10\n"
         "X20R2Y5T2\nX30Y30\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5),
          (20.0, 15.0, 0.5), (20.0, 20.0, 0.5),
          (30.0, 30.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "G91X1Y1G85X2Y0R1X0Y2\n",
         [(10.0, 10.0, 0.5), (11.0, 11.0, 0.5),
          (13.0, 11.0, 0.5), (11.0, 13.0, 0.5),
          (13.0, 13.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\n"
         "X999999995Y0G85X1000000000Y0R2X3Y0\n",
         [(999999995.0, 0.0, 0.5),
          (1000000000.0, 0.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX10Y10\n"
         "X20T2\nY30\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5),
          (20.0, 30.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX20G91\nX5\n",
         [(10.0, 10.0, 0.5), (20.0, 10.0, 0.5),
          (25.0, 10.0, 0.5)]),
        # SJ 交叉验证追加：行内 G04 注释扫描前先剥
        # （注释内 G85/轴 token 幻影入账），R 无偏移/
        # 重复轴畸形降级但尾随 pending 不丢，坐标与
        # R 段之间 G/T 中段 pending 合并。
        ("METRIC\nT1C0.5\nT1\nX10Y10G04 G85 X20Y10\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX1G04 note Y2\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (1.0, 10.0, 0.5),
          (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX10Y10R2T2\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G91R2X5Y0\nX1Y0\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 10.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX10Y10T2R2X5Y0\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5X6\nX30Y30\n",
         [(10.0, 10.0, 0.5), (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX10Y10R2X5Y0X6T2\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (30.0, 30.0, 0.9)]),
    ):
        parsed = _parse_drill_text(text, "sk.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 0/G04 豁免链与未闭合救援。改前带
    # "*" G04 次行消耗首行豁免，0/G04 任意序注释链
    # 后坐标字样触发门计未闭合泄漏幻影 via。现 G04
    # 注释行同 0 注释不触发门不消耗豁免，链后图元/
    # 坐标行仍享豁免；未闭合后 %ADD 救援计数不变，
    # 图元行后 G04+坐标仍触发门（豁免只给首体行）。
    # 之三：%AB 块内 0 注释嵌套与闭合余段混合注释。
    # 改前 "*"/"%" 后空格 0 注释不剥，假闭误闭泄漏
    # 模板几何、闭合余段 G04/0 混合注释几何整吞；
    # 现空格 0 注释同剥，嵌套块内假闭不误闭、内外
    # 光圈入表，混合注释余段几何照常。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sk.gtl")

    for body, vias, count in (
        ("%AMFOO*\n0 note*\nG04 note*\n"
         "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\nG04 note*\n0 note*\n"
         "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%AMFOO*\nG04 note*\nX300000Y400000D03*\n"
         "1,1,1,0,0,0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%AMFOO*\nG04 note*\n0 note*\n"
         "%ADD10C,1.0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), 1),
        ("%AMFOO*\n1,1,1,0,0,0*\nG04 note*\n"
         "X300000Y400000D03*\n*%\n"
         "X100000Y200000D03*\n",
         ((3.0, 4.0), (1.0, 2.0)), 1),
        ("%ABD10*% 0 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\n% 0 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*% 0 note*G04 note*X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note* 0 note*X100000Y200000D03*\n",
         ((1.0, 2.0),), 0),
        ("%ABD10*%\n%ABD11*%\n"
         " 0 note %AB*% fake*\nX300000Y400000D03*\n"
         "%AB*%\nX500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), 0),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == (
            {"unclosed_macro_blocks": count} if count else {}
        ), body
    # 嵌套 ABD11 不入全局表（Round UK 口径）。
    assert via(
        "%ABD10*%\n%ABD11*%\n 0 note %AB*% fake*\n"
        "X300000Y400000D03*\n%AB*%\n"
        "X500000Y600000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""}}
    assert via(
        "%AMFOO*\nG04 note*\n0 note*\n%ADD10C,1.0*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {10: {"shape": "C", "raw": "1.0"}}


def test_sl_drill_g04_tool_repeat_and_comment_chain_rescue():
    # Round SL（step 109）之一：钻孔 G04 注释与工具
    # 定义/选择行组合、R 中段畸形与 G93 中段口径，
    # 加 SK 交叉验证三窄残留。改前注释内 T1C9.9 入表
    # 覆盖真直径、定义行尾 G04 重定义、空格 G04 尾段
    # 移除条目、G04 METRIC 触发公制回退、T2G04note
    # 连写选择移除 T2 条目致下一点直径 None；T 后
    # G90/G91/G93 被当工具参数吞；R 中段垃圾空格形态
    # 重复照常执行与无空格不一致；R 后 G85 整段不认
    # 重复点丢失。现 G04 注释先剥（单位/工具表/坐标
    # 同口径），T 后 G 码单独认，R 中段畸形重复不猜，
    # R+G85 两端点整组逐轮同偏移与 G85+R 等价。
    # G040/G04X 边界 pin：G04 后随数字非注释（其后
    # 定义照常入表），G04X 为注释至行尾。
    for text, points in (
        ("METRIC\nG04 note T1C9.9\nT1\nX1Y1\n",
         [(1.0, 1.0, None)]),
        ("METRIC\nT1C0.5G04 note T1C9.9\nT1\nX1Y1\n",
         [(1.0, 1.0, 0.5)]),
        ("METRIC\nT1C0.5 G04 note\nT1\nX1Y1\n",
         [(1.0, 1.0, 0.5)]),
        ("METRIC\nT1C0.5F00G04 note T1C9.9\nT1\nX1Y1\n",
         [(1.0, 1.0, 0.5)]),
        ("G04 METRIC\nT1C0.5\nT1\nX1Y1\n",
         [(1.0 / 25.4, 1.0 / 25.4, 0.5 / 25.4)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX1Y1\n"
         "T2G04note\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1T2G04note\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1G93X10Y10\nX30Y30\n",
         [(20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nX10Y10\nT1G91X1Y1\nX1Y1\n",
         [(10.0, 10.0, None), (11.0, 11.0, 0.5),
          (12.0, 12.0, 0.5)]),
        ("METRIC\nT1C0.5\nG91X10Y10\nT1G90X30Y30\n",
         [(10.0, 10.0, None), (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nX10Y10\nT1G93\nX30Y30\n",
         [(10.0, 10.0, None), (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10 ZZ R2X5Y0\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (30.0, 30.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G93R2X5Y0\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (10.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG93R2X5Y0\n"
         "X30Y30\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1R2X2Y0G85X3Y3\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 0.5),
          (3.0, 1.0, 0.5), (5.0, 3.0, 0.5),
          (5.0, 1.0, 0.5), (7.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G85X3Y3R2X2Y0\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 0.5),
          (3.0, 1.0, 0.5), (5.0, 3.0, 0.5),
          (5.0, 1.0, 0.5), (7.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1R2X2Y0G85X3Y3T2\nX9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 0.5),
          (3.0, 1.0, 0.5), (5.0, 3.0, 0.5),
          (5.0, 1.0, 0.5), (7.0, 3.0, 0.5),
          (9.0, 9.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1R2X2Y0G85X3X4\n"
         "X9Y9\n",
         [(9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nG040 note T1C9.9\n"
         "X1Y1\n",
         [(1.0, 1.0, 9.9)]),
        ("METRIC\nT1C0.5\nT1\nG04X9Y9\nX1Y1\n",
         [(1.0, 1.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G04X9Y9\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sl.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 注释链后 % 救援与同行注释链豁免。
    # 改前注释链同行 %ADD/%LP 被当宏终结吞、未闭合
    # 零计数（开行同行注释链+% 命令同）。现注释链
    # 余段为 % 扩展命令者判未闭合救援入表/生效，
    # 同行注释链后坐标行豁免不变，真终结余段坐标
    # 不误计。之三：%AB 闭合余段注释链后 % 命令与
    # 嵌套空格注释深度。改前嵌套块前导空格 0 注释
    # 在深度前瞻不剥、假开 token 计深度致误判未
    # 闭合泄漏模板几何；现段首空白 0 注释同剥，
    # 余段注释链后 %ADD/%LP/%AM 照常救援。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sl.gtl")

    for body, vias, counts in (
        ("%AMFOO*\nG04 note*0 note*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\n0 note*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*G04 note*0 note*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\nG04 note*0 note*%LPC*%\n"
         "X100000Y200000D03*\n%LPD*%\n"
         "X300000Y400000D03*\n",
         ((3.0, 4.0),),
         {"clear_primitives": 1,
          "unclosed_macro_blocks": 1}),
        ("%AMFOO*G04 note*0 note*\n"
         "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*0 note*G04 note*\n"
         "X300000Y400000D03*\n1,1,1,0,0,0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*G04 note*0 note*1,1,1,0,0,0*%"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%ADD11C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*% 0 note*G04 note*%ADD11C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         " 0 note %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         " 0 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body
    assert via(
        "%AMFOO*\nG04 note*0 note*%ADD10C,1.0*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert via(
        "%ABD10*%\nX300000Y400000D03*\n"
        "%AB*%G04 note*0 note*%ADD11C,1.0*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""},
        11: {"shape": "C", "raw": "1.0"}}
    assert via(
        "%ABD10*%\n%ABD11*%\n"
        " 0 note %ABD12*% fake*\n"
        "X300000Y400000D03*\n%AB*%\n"
        "X500000Y600000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""}}


def test_sm_drill_g04_repeat_slot_and_comment_chain_sr_fs():
    # Round SM（step 110）之一：钻孔 G04 注释与 R/G85
    # 段组合、T 后 G 码与定义段连写边界。改前尾段
    # X1Y1T2G91C1.1 的 G91 后 C 定义段无段可归、整尾
    # 不匹配，选择/增量 pending 一并静默丢弃（R/G85
    # 尾段同），与行首 T1G91C0.6（SL）不一致；现尾段
    # 工具段内 G90/G91/G93 抽出 pending、参数/C 定义
    # 续段并回校验，定义段不切换。G04 与 R/G85 组合
    # 此前已正确，pin 住：注释内 R/G85/T 不生效，注释
    # 前 R/G85 照常，段中 G04 后坐标属注释不补全。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX1Y1R2X2Y0G04 note\n"
         "X9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G04 R2X5Y0\nX9Y9\n",
         [(1.0, 1.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1R2X2G04Y0\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G85X3Y3G04 note\n"
         "X9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 0.5),
          (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G04 G85X3Y3\nX9Y9\n",
         [(1.0, 1.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX1Y1G85X3G04Y3\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1R2X2Y0G04 T2\nX9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 1.0, 0.5),
          (5.0, 1.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1T2G91C1.1\nX1Y1\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.5),
          (3.0, 3.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1T2G93C1.1\nX5Y5\n",
         [(1.0, 1.0, 0.5), (4.0, 4.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\n"
         "X1Y1R2X2Y0T1G91C0.6\nX1Y1\n",
         [(1.0, 1.0, 0.6), (3.0, 1.0, 0.6),
          (5.0, 1.0, 0.6), (6.0, 2.0, 0.6)]),
        ("METRIC\nT1C0.5\nT1\n"
         "X1Y1G85X3Y3T1G91C0.6\nX1Y1\n",
         [(1.0, 1.0, 0.6), (3.0, 3.0, 0.6),
          (4.0, 4.0, 0.6)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1T2G91F00\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "T1G91C0.6X1Y1\nX1Y1\n",
         [(10.0, 10.0, 0.6), (11.0, 11.0, 0.6),
          (12.0, 12.0, 0.6)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "T1C0.6G91X1Y1\nX1Y1\n",
         [(10.0, 10.0, 0.6), (11.0, 11.0, 0.6),
          (12.0, 12.0, 0.6)]),
        # SL 交叉验证窄残留：R 中段畸形+G85 槽端点
        # 幻影入账，整段不猜基点照常。
        ("METRIC\nT1C0.5\nT1\n"
         "X10Y10 ZZ R2X5Y0G85X3Y3\nX30Y30\n",
         [(10.0, 10.0, 0.5), (30.0, 30.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sm.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 注释链后 %SR/%FS 救援与吞噬内注释链
    # % 命令。改前同行图元+注释链+%ADD/%FS/%SR 未闭合
    # 零计数，分行图元+注释链+% 命令计一；现体段尾随
    # 注释链同计一，%FS 小数位/%SR 展开照常生效，无
    # 注释链真终结不计。之三：%AB 余段注释链后嵌套
    # 开块与空格 G04 注释深度，此前已正确 pin 住：
    # 余段链后 %ABD 嵌套块模板不泄漏、未闭合计一，
    # 空格/Tab G04 注释内假开/假闭不计深度。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sm.gtl")

    for body, vias, counts in (
        ("%AMFOO*\nG04 note*0 note*%FSLAX24Y24*%\n"
         "X10000Y20000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\n1,1,1,0,0,0*\n"
         "G04 note*0 note*%FSLAX24Y24*%\n"
         "X10000Y20000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%FSLAX24Y24*%\nX10000Y20000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%ADD10C,1.0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*\nG04 note*0 note*%SRX2Y1I1.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (2.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1,
          "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%SRX2Y1I1.0J0*%\nX100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (2.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1,
          "unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%ABD11*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*% G04 note*0 note*%ABD11*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%ABD11*%\n"
         "X500000Y600000D03*\nX100000Y200000D03*\n",
         ((5.0, 6.0), (1.0, 2.0)),
         {"unclosed_aperture_blocks": 1}),
        ("%ABD10*%\n%ABD11*%\n"
         " G04 note %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         " G04 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*% G04 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body
    assert via(
        "%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
        "%ADD10C,1.0*%\nX100000Y200000D03*\n"
    ).apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert via(
        "%ABD10*%\nX300000Y400000D03*\n"
        "%AB*%G04 note*0 note*%ABD11*%\n"
        "X500000Y600000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""},
        11: {"shape": "AB", "raw": ""}}


def test_sn_drill_multi_tool_g_interleave_and_comment_chain_mo_lp():
    # Round SN（step 111）之一：钻孔尾段多工具段 G 码
    # 交错与 R 中段 T/G 组合 pending 边界。改前多工具
    # 段 G 码交错定义段（X1Y1T2G91T3C1.1、行首
    # T2G91T3C1.1、R 中段同）被 tool_re 作畸形垃圾
    # 移除选择段 T2 条目、次点直径 None，与分行等价
    # （选 T2+增量、定义 T3 不切换）不一致；现工具表
    # 扫描前剥独立 G 码，定义入表、选择不误移除。
    # R 尾段非模式 G 码（X10Y10R2X5Y0G05T2）改前
    # repeat_match 整式不匹配，重复点与尾随选择一并
    # 丢失，与 R 中段 G05/坐标尾段 G05T2 不一致；现
    # 尾段任意 G 码，模式 pending、其余忽略，无端点
    # G85 尾只降级槽段重复照常，垃圾尾仍整段不认。
    for text, points in (
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "X1Y1T2G91T3C1.1\nX1Y1\nT3\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9),
          (3.0, 3.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "T2G91T3C1.1\nX1Y1\n",
         [(1.0, 1.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "X1Y1T2G05T3C1.1\nX1Y1\n",
         [(1.0, 1.0, 0.5), (1.0, 1.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "X1Y1T2F00G91T3C1.1\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "X10Y10T2G91T3C1.1R2X5Y0\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
         "X10Y10T2G91R2X5Y0T3G90\nX5Y5\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (5.0, 5.0, 1.3)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X10Y10R2X5Y0G05T2\nX9Y9\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (9.0, 9.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5Y0G05\nX9Y9\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X1Y1R2X2Y0G85X3Y3G05T2\nX9Y9\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 0.5),
          (3.0, 1.0, 0.5), (5.0, 3.0, 0.5),
          (5.0, 1.0, 0.5), (7.0, 3.0, 0.5),
          (9.0, 9.0, 0.9)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5Y0G85\nX9Y9\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5Y0ZZ\nX9Y9\n",
         [(10.0, 10.0, 0.5), (9.0, 9.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5Y0GXYZ\nX9Y9\n",
         [(10.0, 10.0, 0.5), (9.0, 9.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sn.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之二：%AM 注释链后 %MO/%LP 救援与同行图元注释
    # 链 % 命令计数同族审计，此前已正确 pin 住：%MO
    # 单位/%LP 极性分行与同行图元链均救援生效计一，
    # %TF/%IR/%ABD/%AM 同行图元链计数同族一致。SM
    # 交叉验证窄残留：同行纯 "0" 尾段（..*0*%ADD..）
    # 此前计未闭合一，分行等价（0*%ADD.. 行）*% 真
    # 终结零计数；现对齐分行零计数，0 note/G04 尾
    # 段计一不变。之三：%AB 余段注释链后 %SR/%FS
    # 与嵌套块空格 0/G04 混合注释深度，此前已正确
    # pin 住：余段链后 %FS 小数位/%SR 展开/%MO/%LP
    # 照常生效，嵌套块内空格/Tab 0/G04 混合注释假
    # 开/假闭不计深度、模板几何不泄漏。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sn.gtl")

    for body, vias, counts in (
        ("%AMFOO*\nG04 note*0 note*%MOIN*%\n"
         "X100000Y200000D03*\n",
         ((25.4, 50.8),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%MOIN*%\nX100000Y200000D03*\n",
         ((25.4, 50.8),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%LPC*%\nX100000Y200000D03*\n%LPD*%\n"
         "X300000Y400000D03*\n",
         ((3.0, 4.0),),
         {"clear_primitives": 1,
          "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%TF.FileFunction,Copper*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%IR90*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),),
         {"unapplied_deprecated_commands": 1,
          "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0 note*"
         "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*\n0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        # G04+纯 "0" 链计一（Round SO 语义更新）：
        # SN 纯 "0" 豁免含注释链在前，与分行/逆序
        # 不一致，现链内含 G04 段计未闭合一。
        ("%AMFOO*G04 note*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*0 note*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%FSLAX24Y24*%\n"
         "X10000Y20000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%SRX2Y1I1.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (2.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*% 0 note* G04 note*%MOIN*%\n"
         "X100000Y200000D03*\n", ((25.4, 50.8),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         " 0 note* G04 note %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         " G04 note* 0 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "\t0 note %AB*% fake*\n"
         "\tG04 note %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*% 0 note* G04 note %ABD11*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body
    assert via(
        "%AMFOO*0*%ADD10C,1.0*%\nX100000Y200000D03*\n"
    ).apertures == {10: {"shape": "C", "raw": "1.0"}}
    assert via(
        "%ABD10*%\n%ABD11*%\n"
        " 0 note* G04 note %ABD12*% fake*\n"
        "X300000Y400000D03*\n%AB*%\n"
        "X500000Y600000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""}}


def test_so_drill_g_strip_am_pure_tail_and_ab_pure_zero():
    # Round SO（step 112）之一：钻孔工具表 G 码剥离
    # 与定义参数边界。改前非模式 G 码定义/选择行
    # （T2G05C1.1/T2G85C1.1/T2G05）工具表入表、序
    # 列校验却不过、当前工具降级 None 次点直径丢
    # 失；字母后 G 码（T2CG91 1.1）不剥定义不入
    # 表；G 后垃圾（T2G91XYZC1.1）空格占位使垃圾
    # 不相邻、畸形重定义沿用旧直径，空格垃圾
    # T2 XYZC1.1 同。现 G 码剥离统一（数值粘连保
    # 护 T2C1G91.1 不拼 1.1、垃圾移除不变），定义
    # 入表不切换、选择切换、畸形移除同口径。
    # 之二：R 尾段多 G 码交错 T 段 pending。改前
    # T2G05G91C1.1/T2G91G05C1.1 非模式 G 码使 C
    # 续段无段可归、整尾不匹配、G91 pending 静默
    # 丢失；现工具段内任意 G 码交错，模式 pending、
    # 其余忽略，定义不切换。其余多 G 序此前已正
    # 确 pin 住。
    for text, points in (
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2G05C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2G85F00C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2G05\nX1Y1\n",
         [(1.0, 1.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nX5Y5\n"
         "T2G05X3Y3\nX6Y6\n",
         [(5.0, 5.0, 0.5), (3.0, 3.0, 0.9),
          (6.0, 6.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2CG91 1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (3.0, 3.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2G91XYZC1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2 XYZC1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C1G91.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X10Y10R2X5Y0T2G05G91C1.1\nX1Y1\nT2\nX2Y2\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.5),
          (23.0, 13.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X10Y10R2X5Y0T2G91G05C1.1\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X10Y10R2X5Y0G05G91T2\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\n"
         "X10Y10R2X5Y0T2G91G05\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.9)]),
    ):
        parsed = _parse_drill_text(text, "so.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 G04/0 尾段计数同族与注释链后
    # %AB/%AM 嵌套救援。改前 G04 note*0*%ADD 同行
    # 纯 "0" 豁免零计数，分行等价与逆序 0*G04
    # note*%ADD 均计一，序不对称；现尾随链全为纯
    # "0" 段才豁免（0*0* 同行/分行零计数不变），
    # 链内含 G04/0 note 计一。注释链后 %AB 嵌套/
    # %AM 救援此前已正确 pin 住。之四：%AB 余段
    # 注释链后 %LP/%MO 与嵌套块纯 "0" 段深度。
    # 改前纯 "0" 段不剥，余段 0*%LPC*%/G04 note*
    # 0*%MOIN*%/0*G04 note*%MOIN*% 极性/单位静默
    # 丢失；现纯 "0" 段同剥余段照常生效，嵌套块
    # 内纯 "0" 段后注释内假开/假闭不计深度。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "so.gtl")

    for body, vias, counts in (
        ("%AMFOO*G04 note*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\nG04 note*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*0*G04 note*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0*"
         "%ADD10C,1.0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*0*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*\n0*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*G04*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\nG04 note*0 note*%ABD10*%\n"
         "%ABD11*%\nX300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*\nG04 note*0 note*%AMBAR*"
         "1,1,1,0,0,0*%\n%ADD10BAR*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*%LPC*%\nX100000Y200000D03*\n"
         "%LPD*%\nX300000Y400000D03*\n",
         ((3.0, 4.0),), {"clear_primitives": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0*%MOIN*%\n"
         "X100000Y200000D03*\n", ((25.4, 50.8),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*G04 note*%MOIN*%\n"
         "X100000Y200000D03*\n", ((25.4, 50.8),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0 note*%LPC*%\n"
         "X100000Y200000D03*\n%LPD*%\n"
         "X300000Y400000D03*\n",
         ((3.0, 4.0),), {"clear_primitives": 1}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*G04 note %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "G04 note*0 %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body
    assert via(
        "%AMFOO*\nG04 note*0 note*%AMBAR*"
        "1,1,1,0,0,0*%\n%ADD10BAR*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {10: {"shape": "BAR", "raw": ""}}
    assert via(
        "%ABD10*%\n%ABD11*%\n"
        "0*G04 note %AB*% fake*\n"
        "X300000Y400000D03*\n%AB*%\n"
        "X500000Y600000D03*\n%AB*%\n"
        "X100000Y200000D03*\n"
    ).apertures == {
        10: {"shape": "AB", "raw": ""}}


def test_sp_drill_segment_g_param_space_and_pure_chain_rescue():
    # Round SP（step 113）之一：钻孔 G 码剥离与坐
    # 标段/槽孔段组合。改前轴间模式码 X1G91Y1/
    # Y1G91X1/X1G90Y1/X5G93Y5 与槽孔基点/端点轴
    # 间 G91 被轴 token 扫描静默丢弃，本点次点模
    # 式均不切换；R 偏移轴间 R2X5G91Y0 偏移段截
    # 断 Y 丢失，R..G85X3G91Y3 槽端点 Y 同丢。现
    # 轴间/偏移/端点段模式码同尾段口径 pending 至
    # 本点之后（本点原模式入账，G93 零点为本
    # 点），非模式 G 码忽略。之二：定义参数空格序
    # 与多定义 G 交错。改前参数字母后空格
    # T2F 00C1.1/T2C1.1S 100/选择 T2F 00 整段垃
    # 圾移除，与 C 值空格/参数间空格入表不一致；
    # 现字母后可带空白接数值，字母后无数值仍垃
    # 圾移除。多定义 G 交错此前已正确 pin 住。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX1G91Y1\nX1Y1\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (2.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nY1G91X1\nX1Y1\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (2.0, 2.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nG91X1Y1\n"
         "X1G90Y1\nX20Y20\n",
         [(10.0, 10.0, 0.5), (11.0, 11.0, 0.5),
          (12.0, 12.0, 0.5), (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX5G93Y5\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (5.0, 5.0, 0.5),
          (15.0, 15.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "X1G91Y1G85X5Y5\nX1Y1\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (5.0, 5.0, 0.5), (6.0, 6.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "X1Y1G85X5G91Y5\nX1Y1\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (5.0, 5.0, 0.5), (6.0, 6.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5G91Y0\n"
         "X1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\n"
         "X10Y10R2X5Y0G85X3G91Y3\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (14.0, 4.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F 00C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C1.1S 100\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F 00\nX1Y1\n",
         [(1.0, 1.0, 0.9)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F XYZC1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT1\nT2C0.9G05T3C1.1\n"
         "T2\nX1Y1\nT3\nX2Y2\n",
         [(1.0, 1.0, 0.9), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "T2C0.9G91T3C1.1\nX1Y1\nX1Y1\n",
         [(10.0, 10.0, 0.5), (11.0, 11.0, 0.5),
          (12.0, 12.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sp.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %AB/%AM 嵌套救援计数
    # 同族，此前已正确 pin 住（纯链真终结零计数、
    # 嵌套模板不泄漏、宏救援入表；链内含 G04 计
    # 未闭合一）。之四：%AB 余段纯 G04/0 链后
    # %SR/%FS 与嵌套块纯段混合深度，此前已正确
    # pin 住（余段链后 SR 展开/FS 生效，嵌套纯段
    # 混合注释假开/假闭不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sp.gtl")

    for body, vias, counts in (
        ("%AMFOO*0*0*%ABD10*%\n%ABD11*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*0*0*%AMBAR*1,1,1,0,0,0*%\n"
         "%ADD10BAR*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*\n0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*%AMBAR*"
         "1,1,1,0,0,0*%\n%ADD10BAR*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*G04 note*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*%SRX2Y1I3.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (4.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%G04 note*0*%SRX2Y1I3.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (4.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*G04 note*%FSLAX24Y24*%\n"
         "X100000Y200000D03*\n", ((10.0, 20.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*G04 note %AB*% fake*\n"
         "0 note*G04 %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body
    assert via(
        "%AMFOO*0*0*%AMBAR*1,1,1,0,0,0*%\n"
        "%ADD10BAR*%\nX100000Y200000D03*\n"
    ).apertures == {10: {"shape": "BAR", "raw": ""}}


def test_sq_drill_multi_mode_param_exponent_and_pure_chain():
    # Round SQ（step 114）之一：钻孔轴间多模式码序
    # 与 G93 轴间槽孔/R 组合。坐标段多码末个为准、
    # G93 与模式正交、槽孔基点/端点轴间 G93 此前
    # 已正确 pin 住；改前 R 偏移/槽端点轴 token
    # 只许单个 G 前缀，R2X5G93G90Y0/
    # R..G85X3G93G90Y3 多码使偏移/端点段截断落
    # 入尾段，Y 丢失且零点/模式 pending 静默丢
    # 失。现轴 token 前可连写多个 G 码。追加（SP
    # 交叉验证）：中段 G90 与 R 段 G91 文本序此前
    # 倒置（segment 整组排中段前），次点走绝对；
    # 现坐标段/中段/R 段/尾段按文本位置合并。
    # 之二：定义参数空格负值指数边界。负值/正号/
    # 完整指数空格形态此前已正确，符号空格与不完
    # 整指数移除；改前指数符号空格 S 1e -2 被拆
    # 成 S=1+E=-2 入表，与直径 C 1e -1 移除不一
    # 致，现整段畸形移除，空格分隔 E 参数仍合法。
    for text, points in (
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX1G91G90Y1\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\nX5G91G93G90Y5\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (5.0, 5.0, 0.5),
          (15.0, 15.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10\n"
         "X1G93Y1G85X5Y5\nX20Y20\n",
         [(10.0, 10.0, 0.5), (1.0, 1.0, 0.5),
          (5.0, 5.0, 0.5), (15.0, 15.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10R2X5G93G90Y0\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (0.0, 10.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\n"
         "X10Y10R2X5Y0G85X3G93G90Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (7.0, 17.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G90R2X5G91Y0\n"
         "X1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.5)]),
        ("METRIC\nT1C0.5\nT1\nX10Y10G91R2X5G90Y0\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F -1C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C1.1S 1e2\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C 1e-1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C1.1S 1e -2\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F 1e -2C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2C1.1S 1 E-2\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        ("METRIC\nT1C0.5\nT2C0.9\nT1\nT2F - 1C1.1\n"
         "X1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
    ):
        parsed = _parse_drill_text(text, "sq.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %SR/%FS 救援与同行纯
    # 链图元计数，此前已正确 pin 住（纯链真终结
    # 零计数、SR 展开/FS 生效，链内含 G04 计未
    # 闭合一）。之四：%AB 余段纯链后 %AM/%AB 嵌
    # 套与嵌套块纯链假终结深度，此前已正确 pin
    # 住（嵌套模板不泄漏、假开/假闭不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sq.gtl")

    for body, vias, counts in (
        ("%AMFOO*0*0*%SRX2Y1I3.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (4.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
        ("%AMFOO*0*0*%FSLAX24Y24*%\n"
         "X100000Y200000D03*\n", ((10.0, 20.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD10C,1.0*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*G04 note*0*"
         "%ADD10C,1.0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%AMFOO*1,1,1,0,0,0*%\n"
         "%ADD11FOO*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0 %AB*% fake*\n"
         "0*G04 %AB*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0 %ABD12*% fake*\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_sr_drill_mid_tail_tool_order_and_pure_chain():
    # Round SR（step 115，轮次字母与 Gerber %SR 无
    # 关）之一：钻孔中段/尾段工具段与 G 码文本序，
    # 此前已正确 pin 住（中段工具+G 与 R 段码按文
    # 本序、尾段多工具段末个选择为准、G93 pending
    # 零点为本行末点）。之二：R 槽孔多 G 尾段
    # pending，此前已正确（多 G 末个模式为准、非
    # 模式忽略、G93 零点为重复末端点，第二 G85
    # 畸形尾不降级不猜）。之三：定义参数指数边界
    # 尾段/R 尾段同族与 E 参数序。E 参数序此前已
    # 正确（E 在 C 前/空格分隔 E 为参数、C 值粘连
    # E 为直径指数）；改前尾段/中段畸形工具段
    # （X1Y1T2S 1e -2 指数符号空格、X1Y1T2XYZ）
    # 整尾不匹配，pending 选择静默丢弃、次点沿用
    # 旧工具直径，与独立成行整行降级 None 不一
    # 致。现畸形工具段 pending 降级 None，畸形段
    # 前模式码按文本序 pending、段后不猜。追加
    # （SQ 交叉验证）：T2C1.1S1E 2 大写 E 参数
    # 字母后空格接无符号值被 SQ 负前瞻过拒，
    # 现放行作 E 参数（选择/尾段/直径粘连同口
    # 径），小写 e+空格与 e/E+空格+符号仍拒。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    for text, points in (
        (base + "X10Y10T2G90R2X5G91Y0\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, 0.9)]),
        (base + "X10Y10G91T2R2X5Y0G90T3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, 1.3)]),
        (base + "X10Y10T2G91T3\nX1Y1\n",
         [(10.0, 10.0, 0.5), (11.0, 11.0, 1.3)]),
        (base + "X10Y10T2G93R2X5Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (0.0, 10.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85X3Y3G90G91T2\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (14.0, 4.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85X3Y3G05G93G91T2\n"
         "X1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (1.0, 1.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85X3Y3G91G85X4Y4\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (20.0, 20.0, 0.5)]),
        (base + "T2E-2S 1C1.1\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1 E-2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1E-2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.011)]),
        (base + "X1Y1T2S 1e -2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, None)]),
        (base + "X1Y1G91T2XYZ\nX1Y1\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, None)]),
        (base + "X1Y1T2S 1e -2G91\nX1Y1\n",
         [(1.0, 1.0, 0.5), (1.0, 1.0, None)]),
        (base + "X10Y10R2X5Y0G91T2S 1e -2\nX1Y1\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (21.0, 11.0, None)]),
        (base + "X10Y10T2S 1e -2R2X5Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10T3R2X5Y0T2C1.1S 1e -2\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "T2C1.1S1E 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S1e 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1S1E -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "X1Y1T2S1E 2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        (base + "T2C1.1E 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        # SU 语义更新：直径紧跟 E+空白+符号畸形
        # 指数续段当前工具同降级 None（见 SU pin）。
        (base + "T2C1.1E -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
    ):
        parsed = _parse_drill_text(text, "sr.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %LP/%MO 救援与同行纯
    # 链 %SR 计数，此前已正确 pin 住（LPC 清除极
    # 性计数、LPD 照常、MO 单位生效，同行纯链真
    # 终结零未闭合计数、SR 展开计数对账）。之五：
    # %AB 余段纯链后 %ADD 与嵌套块纯链 %SR 深
    # 度，此前已正确 pin 住（余段 ADD 入表可选、
    # 嵌套内 SR/ADD 不泄漏不计深度、余段 SR 展
    # 开计数对账）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sr.gtl")

    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%LPC*%\n"
         "X100000Y200000D03*\n", (),
         {"clear_primitives": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%LPD*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%MOIN*%\n"
         "X100000Y200000D03*\n", ((25.4, 50.8),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y1I3.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (4.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD11C,1.0*%\nD11*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0*%SRX2Y1I3.0J0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y1I3.0J0*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0), (4.0, 2.0)),
         {"step_repeat_blocks": 1,
          "step_repeat_instances": 2,
          "step_repeat_expanded_via_points": 1}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_ss_drill_slot_boundary_e_chain_and_pure_chain():
    # Round SS（step 116）之一：钻孔畸形尾段工具
    # 降级与第二槽孔/G85 组合边界。改前两洞：
    # 槽孔分隔前工具段被坐标扫描吞没——合法选择
    # X10Y10T2G85X3Y3 的 T2 pending 静默丢失次点
    # 沿用旧直径，畸形段 X10Y10T2XYZG85X3Y3 槽
    # 端点照常执行且不降级（带 R 整组重复同）；
    # 第二 G85 落尾段后轴 token 使整尾不匹配，
    # 其后合法工具/G 码触发 SR 畸形降级
    # （..G85X4Y4T2 次点 None、G91 丢失），与
    # 第二槽单独出现不降级不一致。现分隔前合法段
    # pending、畸形段清槽与重复整组降级 None；
    # 第二槽段整段跳过不入账，其后合法段照常
    # pending、畸形工具段仍降级。之二：E 参数空
    # 格小数/负值序与定义参数 E 链，此前已正确
    # pin 住（E 空格小数/点号值合法、E 空格符号
    # 仍畸形移除、E 链重复参数同 S/F 重复口径
    # 忽略、直径指数后 E/S 负值参数合法）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    for text, points in (
        (base + "X10Y10T2G85X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (20.0, 20.0, 0.9)]),
        (base + "X10Y10T2XYZG85X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10T2XYZG85X3Y3R2X5Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4T2\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4G91T2\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4T2XYZ\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2XYZG85X4Y4\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4T2\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 3.0, 0.5),
          (20.0, 20.0, 0.9)]),
        (base + "T2C1.1S1E 0.5\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S1E .5\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S1E -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1E2E3\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 110.0)]),
        (base + "T2C1.1E2E -3\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 110.0)]),
        (base + "T2C1.1 E2 E3\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "X1Y1T2S1E 0.5\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
        # 追加（SR 交叉验证）：垃圾尾内嵌 T+数字
        # X1Y1ABT2 此前误触发畸形降级 None，现降级
        # 判定加词界 (?<![A-Za-z])T\d 不降级；第二
        # 槽前 G91 维持 SR 口径不 pending。
        (base + "X1Y1ABT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.5)]),
        (base + "X10Y10G85X3Y3G91G85X4Y4\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (1.0, 1.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "ss.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计
    # 数，此前已正确 pin 住（纯链真终结后 ADD 入
    # 表可选、AB 模板不泄漏，未闭合纯链救援计
    # unclosed_macro_blocks 一）。之四：%AB 余段
    # 纯链后 %LP/%MO 与嵌套块纯链 ADD 深度，此
    # 前已正确 pin 住（余段 LP/MO 生效、嵌套内
    # ADD/LP 不泄漏不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "ss.gtl")

    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),),
         {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%LPC*%\nX100000Y200000D03*\n",
         (), {"clear_primitives": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%MOIN*%\nX100000Y200000D03*\n",
         ((25.4, 50.8),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%LPC*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_st_drill_slot_order_e_repeat_and_pure_chain():
    # Round ST（step 117）之一：钻孔槽孔分隔前
    # G 码/工具序与第二槽单轴端点尾段边界。改前
    # 一洞：R 偏移与 G85 之间段（T2/G91/G05/定义
    # 段）使槽组不匹配落入尾段被当第二槽跳过，
    # X10Y10R2X5Y0T2G85X3Y3 槽端点整组丢失、
    # G91 pending 一并丢，与无 R 同形态（SS）及
    # R 后直连 G85（SL）不一致；畸形段
    # R..T2XYZG85.. 重复点却照常入账。现分隔前
    # 段合法 pending（序在偏移码后、槽端点码
    # 前）、畸形清槽与重复整组降级 None，单轴
    # 端点同。无 R 分隔前 G/工具序、第二槽单轴
    # 尾段此前已正确 pin 住（G93 零点为本行末
    # 点，同尾段口径）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10G91G85X3Y3\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (4.0, 4.0, 0.5)]),
        (base + "X10Y10G93T2G85X3Y3\nX13Y13\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (10.0, 10.0, 0.9)]),
        (base + "X10Y10R2X5Y0T2G85X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0G91G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.5)]),
        (base + "X10Y10R2X5Y0G05G85X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0T2C1.1G85X3Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5), (21.0, 21.0, 1.1)]),
        (base + "X10Y10R2X5Y0T2XYZG85X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2G85X3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0G90G85X3G91Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4G93T2\nX13Y13\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (10.0, 10.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85Y4T2XYZ\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (20.0, 20.0, None)]),
        # 追加（SS 交叉验证）：第二槽前 T2G91/
        # G91T2 组合 G91 此前绕过清码生效、单独
        # G91 不 pending，口径不对称。统一 SS 口
        # 径：第二槽前模式码不 pending、工具段照
        # 常 pending（槽后 G91 照常生效）。
        (base + "X10Y10G85X3Y3G91G85X4Y4\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (1.0, 1.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2G91G85X4Y4\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (1.0, 1.0, 0.9)]),
        (base + "X10Y10G85X3Y3G91T2G85X4Y4\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (1.0, 1.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4G91\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
          (4.0, 4.0, 0.5)]),
        # 之二：E 参数空格指数值与定义参数重复链
        # 同族，此前已正确 pin 住（E 空格完整指数
        # 值合法、指数符号空格/空格符号仍整段畸形
        # 移除，S/F/H/Z/E 重复参数同重复口径忽
        # 略、重复 C 与重复段畸形整段移除）。
        (base + "T2C1.1S1E 1e2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S1E 1e -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1E 2E 3\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S1S2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1C2.2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1E2EXYZ\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "X1Y1T2S1E 1e2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 0.9)]),
    ):
        parsed = _parse_drill_text(text, "st.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %SR/%FS 嵌套救援计
    # 数，此前已正确 pin 住（纯链真终结后 SR 展
    # 开/FS 格式生效，未闭合纯链救援计
    # unclosed_macro_blocks 一）。之四：%AB 余段
    # 纯链后 %ADD/%AB 嵌套与嵌套块纯链 LP/MO
    # 深度，此前已正确 pin 住（余段 ADD 入表、
    # 嵌套 AB 模板不泄漏，嵌套内 LP/MO 不生效
    # 不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "st.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, {**sr_counts,
                   "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD10C,1.0*%\nD10*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%LPC*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%MOIN*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_su_drill_slot_multi_e_chain_and_pure_chain():
    # Round SU（step 118）之一：钻孔 R 槽分隔前多
    # 段交错与第二槽前定义段/G93 组合边界，此前
    # 已正确 pin 住（多段末个选择/模式为准、定义
    # 段不切换、第二槽前模式码不 pending 而工具/
    # 定义段照常，G93 零点为本行末点）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10R2X5Y0T2G91G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.9)]),
        (base + "X10Y10R2X5Y0G91T2G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.9)]),
        (base + "X10Y10R2X5Y0T2T3G85X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G91G90G85X3Y3\nX1Y1\n",
         slot_r + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10R2X5Y0G90G91G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.5)]),
        (base + "X10Y10R2X5Y0T2C1.1G91G85X3Y3\n"
         "X1Y1\nT2\nX2Y2\n",
         slot_r + [(14.0, 4.0, 0.5), (16.0, 6.0, 1.1)]),
        (base + "X10Y10R2X5Y0T2T3XYZG85X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G93G85X3Y3\nX13Y13\n",
         slot_r + [(0.0, 10.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2C1.1G85X4Y4\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5), (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3G93G85X4Y4\nX13Y13\n",
         slot_1 + [(13.0, 13.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2G93G85X4Y4\nX13Y13\n",
         slot_1 + [(13.0, 13.0, 0.9)]),
        (base + "X10Y10G85X3Y3G93T2G85X4Y4\nX13Y13\n",
         slot_1 + [(13.0, 13.0, 0.9)]),
        (base + "X10Y10G85X3Y3T2C1.1G91G85X4Y4\n"
         "X1Y1\nT2\nX2Y2\n",
         slot_1 + [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        # 之二：E 参数空格指数链与重复参数空格序
        # 同族。改前一洞：直径数字紧跟 e/E+空白
        # （C1.1E -2/C1.1E +2/C1.1e 2）被段解析当
        # E 参数判合法定义段，tool_re 已整段畸形
        # 移除条目、当前工具却不降级，与其余畸形
        # 定义（T2XYZ/S1E 1e -2）降级 None 不一
        # 致；尾段同形态次点不降级，R 分隔前同形
        # 态槽组照常执行不清槽，第二槽前同形态不
        # 降级。现直径紧跟小写 e+空白或大写
        # E+空白+符号判无效段（定义行/尾段/分隔
        # 前/第二槽前同口径）；E+空白+无符号
        # （C1.1E 2，SR 口径）与空格分隔 E 参数
        # （C1.1 E -2）仍合法。其余链/重复空格序
        # 此前已正确 pin 住。
        (base + "T2C1.1E -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1E +2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1e 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1E 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1 E -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "X1Y1T2C1.1E -2\nX20Y20\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2C1.1E -2G85X3Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2C1.1E -2G85X4Y4\n"
         "X20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "T2C1.1E 1e2E 3e2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1E 1e2E 3e -2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2C1.1S 1S 2\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        (base + "T2C1.1S 1S XYZ\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, None), (2.0, 2.0, None)]),
        (base + "T2E 1e2C1.1\nX1Y1\nT2\nX2Y2\n",
         [(1.0, 1.0, 0.5), (2.0, 2.0, 1.1)]),
        # 追加（ST 交叉验证两窄残留）：axis_seg
        # 空指数 X3e/X3e+ 此前指数 \d* 认轴段、槽
        # token 值 float 失败整组丢基点，与无轴段
        # 口径不一致；现指数 \d+，空指数落单轴段
        # 救援、余段畸形尾降级，基点不丢。G085
        # 前导零此前外层 G85(?!\d) 不认槽、内层
        # int 判定认第二槽不一致；现统一
        # G0*85(?!\d) 槽分隔（G850/G0850 非槽）。
        (base + "X10Y10R2X5Y0T2G85X3eY3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2G85X3e+Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (20.0, 20.0, None)]),
        (base + "X10Y10G085X3Y3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0T2G085X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3T2G91G085X4Y4\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.9)]),
        (base + "X10Y10G850X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "su.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链后
    # ADD 入表/AB 模板不泄漏零计数，未闭合纯链
    # 救援计 unclosed_macro_blocks 一）。之四：
    # %AB 余段纯链后 %SR/%FS 与嵌套块纯链 ADD
    # 深度，此前已正确 pin 住（余段 SR 展开/FS
    # 格式生效，嵌套内 ADD/SR 不生效不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "su.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n", ((1.0, 2.0),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),),
         {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_sv_drill_exponent_slot_g085_and_pure_chain():
    # Round SV（step 119）之一：钻孔直径指数空格与
    # 槽孔分隔前定义段交错、G085 与第二槽/G93 组
    # 合边界，合成探针改前已正确 pin 住（畸形指
    # 数空格定义段在分隔前/第二槽前同口径清槽降
    # 级、段前模式码按文本序 pending，G085 第二
    # 槽整段跳过、G93 零点为本行末点，G0085 同
    # G085、G850 非槽）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10R2X5Y0T2C1.1E -2T3G85X3Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T3T2C1.1E -2G85X3Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2C1.1E -2G085X3Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G91T2C1.1E -2G85X3Y3\n"
         "X1Y1\n",
         [(10.0, 10.0, 0.5), (11.0, 11.0, None)]),
        (base + "X10Y10T2C1.1E -2G085X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2C1.1E -2T3G85X4Y4\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G085X3Y3T2C1.1E -2G85X4Y4\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2C1.1E 2G085X3Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5), (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3G085X4Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10G085X3Y3G085X4Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3Y3G085X4Y4\n"
         "X20Y20\n", slot_r + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10G93G085X3Y3\nX13Y13\n",
         slot_1 + [(10.0, 10.0, 0.5)]),
        (base + "X10Y10G085X3Y3G93\nX13Y13\n",
         slot_1 + [(10.0, 10.0, 0.5)]),
        (base + "X10Y10R2X5Y0G93G085X3Y3\nX13Y13\n",
         slot_r + [(0.0, 10.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2G93G085X4Y4\n"
         "X13Y13\n", slot_1 + [(13.0, 13.0, 0.9)]),
        (base + "X10Y10G85X3Y3G93G085X4Y4\nX13Y13\n",
         slot_1 + [(13.0, 13.0, 0.5)]),
        (base + "X10Y10G0085X3Y3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10G085X3G91Y3\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        # 之二：E 参数空格指数链尾段同族，此前已
        # 正确 pin 住（链中畸形指数空格尾段/分隔
        # 前/第二槽前同口径降级清槽，完整指数后
        # E 参数与空格分隔 E 参数仍合法入表）。
        (base + "X1Y1T2C1.1E 1e2E 3e -2\nX20Y20\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, None)]),
        (base + "X1Y1T2C1.1E 1e -2\nX20Y20\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2C1.1E 1e -2G085X3Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2C1.1E 1e -2G85X4Y4\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        (base + "X1Y1T2E 1e2C1.1\nX20Y20\nT2\nX21Y21\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, 0.5),
          (21.0, 21.0, 1.1)]),
        (base + "X1Y1T2C1.1E2 E 3\nX20Y20\nT2\n"
         "X21Y21\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, 0.5),
          (21.0, 21.0, 110.0)]),
        (base + "X1Y1T2C1.1 E2E -3\nX20Y20\n",
         [(1.0, 1.0, 0.5), (20.0, 20.0, None)]),
        # 追加（SU 交叉验证窄残留）：无分隔前段
        # 空指数槽 X10Y10R2X5Y0G85X3eY3 与裸槽
        # X10Y10G85X3eY3 此前外层 repeat/轴扫描
        # 指数 \d* 认槽 token 值 "3e"、float 失败
        # 整组丢基点。现指数统一 \d+、尾段救援分
        # 隔前段可空，R 槽落 SU 单轴端点整组逐轮
        # 偏移（无工具段畸形尾不降级同 SR），裸
        # 槽端点 (3,3) 同 ZZ 垃圾口径，基点不丢。
        (base + "X10Y10R2X5Y0G85X3eY3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3e+Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (20.0, 20.0, 0.5)]),
        (base + "X10Y10G85X3eY3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10G85X3e+Y3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.5)]),
    ):
        parsed = _parse_drill_text(text, "sv.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %SR/%FS 嵌套救援计
    # 数复核，此前已正确 pin 住（闭合纯链 SR 展
    # 开/FS 格式生效零计数，未闭合纯链救援计
    # unclosed_macro_blocks 一，SR 内嵌 AB 模板
    # 不泄漏）。之四：%AB 余段纯链后 %ADD/%AB
    # 嵌套与嵌套块纯链 SR 深度，此前已正确 pin
    # 住（余段 ADD 入表/AB 嵌套模板不泄漏，嵌
    # 套内 SR 不生效、尾随 unmatched 关闭计
    # step_repeat_malformed_blocks 一）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sv.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, {**sr_counts,
                   "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD12C,1.0*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         ((1.0, 2.0),),
         {"step_repeat_malformed_blocks": 1}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_sw_drill_offset_empty_exponent_g085_and_pure_chain():
    # Round SW（step 120）之一：钻孔 R 偏移空指
    # 数与槽端点空指数降级口径统一。此前偏移
    # X5eY0/X5e+Y0 指数 \d+ 使 repeat 整式不匹
    # 配，重复点整组丢失、尾段 G91 一并丢、尾
    # 随合法 T2 降级 None，与槽端点空指数截尾
    # 数保几何（SV）不一致。现偏移组指数可空、
    # token 截尾数同槽端点，重复照常、尾段合
    # 法 pending；槽端点空指数仍落 SV 单轴/截
    # 尾口径（畸形尾 G91 不 pending），R 次数
    # 空指数 R2e 仍畸形重复整段跳过、基点不丢，
    # 完整指数与首组空指数 RQ 口径不变。G085
    # 轴间交错与第二槽定义段组合此前已正确。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    rep = [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
           (20.0, 10.0, 0.5)]
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10R2X5eY0\nX20Y20\n",
         rep + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5e+Y0\nX20Y20\n",
         rep + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0e\nX20Y20\n",
         rep + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0e+\nX20Y20\n",
         rep + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5e\nX20Y20\n",
         rep + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2Y5e\nX20Y20\n",
         [(10.0, 10.0, 0.5), (10.0, 15.0, 0.5),
          (10.0, 20.0, 0.5), (20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5eY0G85X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5eY0T2\nX20Y20\n",
         rep + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5eY0G91\nX1Y1\n",
         rep + [(21.0, 11.0, 0.5)]),
        (base + "X10Y10R2X5eY0T2XYZ\nX20Y20\n",
         rep + [(20.0, 20.0, None)]),
        (base + "X10Y10R2eX5Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5e-1Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (10.5, 10.0, 0.5),
          (11.0, 10.0, 0.5), (20.0, 20.0, 0.5)]),
        (base + "X10eY10\nX20Y20\n",
         [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3eY3G91\nX1Y1\n",
         [(10.0, 10.0, 0.5), (3.0, 10.0, 0.5),
          (15.0, 10.0, 0.5), (8.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (13.0, 10.0, 0.5),
          (1.0, 1.0, 0.5)]),
        (base + "X10Y10G085X3G91Y3\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G085X3G93Y3\nX13Y13\n",
         slot_1 + [(10.0, 10.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2C1.1G085X4Y4\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3T2C1.1E -2G085X4Y4\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        # 之二：E 参数空格指数链分隔前同族复核，
        # 此前已正确 pin 住（链中畸形指数空格分
        # 隔前/第二槽前同口径降级清槽，完整指数
        # 后 E 参数与空格分隔 E 参数仍合法入表）。
        (base + "X10Y10R2X5Y0T2C1.1E 1e2E 3e -2"
         "G85X3Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2C1.1E 1e2E 3e -2"
         "G85X4Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0T2E 1e2C1.1G85X3Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10R2X5Y0T2C1.1E2 E 3G85X3Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 110.0)]),
    ):
        parsed = _parse_drill_text(text, "sw.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链
    # ADD 入表/AB 嵌套模板不泄漏零计数，未闭
    # 合纯链救援计 unclosed_macro_blocks 一）。
    # 之四：%AB 余段纯链后 %SR/%FS 与嵌套块纯
    # 链 ADD 深度，此前已正确 pin 住（余段 SR
    # 展开/FS 格式生效，嵌套内 ADD 不入外表）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sw.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "%ABD11*%\nX300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body



def test_sx_drill_axis_tool_segment_and_pure_chain():
    # Round SX（step 121）之一：钻孔 R 偏移空指数
    # 与槽孔分隔前段交错此前已正确（合法/定义/
    # E 链段 pending、畸形/E 链畸形段清槽降级、
    # 多段序末个为准）；一洞为坐标段轴间工具段
    # 只认 G 码（SP），合法选择 X3T2Y3/槽端点
    # X3T2Y3/R 基点轴间 T2 的 pending 静默丢失，
    # 畸形段 X3T2XYZY3/端点 E 链畸形段不降级，
    # 与分隔前段（SS）及 R 偏移轴间段不一致。
    # 现同组轴间段合并尾段解析：合法 pending、
    # 定义段入表不切换、畸形降级 None（端点组
    # 畸形清第二端点，基点/重复照常），无 T 段
    # 垃圾维持旧口径忽略。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10R2X5eY0T2G85X3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5eY0G91G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 0.5)]),
        (base + "X10Y10R2X5eY0T2C1.1E -2G85X3Y3\n"
         "X20Y20\n", [(10.0, 10.0, 0.5),
                      (20.0, 20.0, None)]),
        (base + "X10Y10R2X5eY0T2G91T3G85X3Y3\nX1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + "X3T2Y3\nX20Y20\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, 0.9)]),
        (base + "X3T2XYZY3\nX20Y20\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G085X3T2Y3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G085X3T2XYZY3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10G85X3T2C1.1E -2Y3\nX20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10T2Y10R2X5eY0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, 0.9)]),
        (base + "X10T2XYZY10R2X5Y0\nX20Y20\n",
         [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
          (20.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X3T2C1.1Y3\nX20Y20\nT2\nX21Y21\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, 0.5),
          (21.0, 21.0, 1.1)]),
        (base + "X3ZZY3\nX20Y20\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, 0.5)]),
        # 之二：G085 轴间多模式码序与第二槽 E 链
        # 组合此前已正确 pin 住（多码末个为准、
        # G93 正交，第二槽前 E 链合法入表/畸形
        # 降级同分隔前口径）。
        (base + "X10Y10G085X3G91G90Y3\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10G085X3G90G91Y3\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G085X3G93G91Y3\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10G85X3Y3T2C1.1E 2G085X4Y4\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3T2C1.1E 1e2E 3e -2"
         "G085X4Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5eY0G85X3Y3T2C1.1E -2"
         "G85X4Y4\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
    ):
        parsed = _parse_drill_text(text, "sx.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %SR/%FS 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链
    # SR 展开/FS 生效零计数，未闭合纯链救援计
    # unclosed_macro_blocks 一，AB 嵌套内 SR
    # 不泄漏）。之四：%AB 余段纯链后 %ADD/%AB
    # 嵌套与嵌套块纯链 SR 深度，此前已正确
    # pin 住（余段 ADD 入表/嵌套模板不泄漏，
    # 嵌套纯链 SR 不展开外层点）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sx.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "%SRX2Y2I1J1*%\nX300000Y400000D03*\n%SR*%\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD12C,1.0*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X300000Y400000D03*\n%SR*%\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X500000Y600000D03*\n%SR*%\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_sy_drill_axis_order_and_pure_chain():
    # Round SY（step 122）之一：轴间工具段与 R 偏移/
    # 槽端点轴间段序此前已正确（文本序末个为准、
    # 模式码序同）；一洞为 R+槽端点轴间段第二轴
    # 落尾段丢失（SX 交叉验证窄残留）——合法段
    # X10Y10R2X5Y0G085X3T2Y3 端点 (3,10) 应
    # (3,3)，定义/E 链/ZZ 段同，畸形段
    # T2XYZY3 保留单轴端点与无 R 清第二端点不
    # 一致。现端点首轴后段+第二轴延伸救援（不跨
    # 第二 G85，纯空指数碎片 e/e+ 维持 SV 单轴
    # 口径），合法 pending/定义入表/畸形清槽降级
    # None 同 SX；无分隔前段与分隔前段两形态同。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    rep = [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
           (20.0, 10.0, 0.5)]
    for text, points in (
        (base + "X10T2Y10R2X5T3Y0\nX20Y20\n",
         rep + [(20.0, 20.0, 1.3)]),
        (base + "X10T3Y10R2X5T2Y0\nX20Y20\n",
         rep + [(20.0, 20.0, 0.9)]),
        (base + "X10T2Y10G85X3T3Y3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5T2Y0G85X3T3Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5T3Y0G85X3T2Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10G91Y10R2X5G90Y0\nX1Y1\n",
         rep + [(1.0, 1.0, 0.5)]),
        (base + "X10G90Y10R2X5G91Y0\nX1Y1\n",
         rep + [(21.0, 11.0, 0.5)]),
        (base + "X10Y10R2X5Y0G085X3T2Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85Y3T2X3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0T3G85X3T2Y3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85X3ZZY3\nX20Y20\n",
         slot_r + [(20.0, 20.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3T2XYZY3\nX20Y20\n",
         rep + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3T2C1.1E -2Y3\n"
         "X20Y20\n", rep + [(20.0, 20.0, None)]),
        # 之二：G085 轴间定义段 E 链与第二槽轴间段
        # 组合此前已正确（定义入表不切换、第二槽
        # 轴间合法 pending/畸形降级）；R 槽同形态
        # 端点几何现同裸槽。
        (base + "X10Y10G085X3T2C1.1E 2Y3\nX20Y20\n"
         "T2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10R2X5Y0G85X3T2C1.1E 2Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3G85X4T2Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4T2XYZY4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3T2G85X4T3Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        # 之三：E 参数空格指数链轴间同族复核此前
        # 已正确（合法链入表、链中畸形降级，基点/
        # R 偏移/槽端点三处同口径）。
        (base + "X3T2C1.1E 1e2E 3Y3\nX20Y20\nT2\n"
         "X21Y21\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, 0.5),
          (21.0, 21.0, 1.1)]),
        (base + "X3T2C1.1E 1e2E 3e -2Y3\nX20Y20\n",
         [(3.0, 3.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5T2C1.1E 2Y0\nX20Y20\nT2\n"
         "X21Y21\n",
         rep + [(20.0, 20.0, 0.5), (21.0, 21.0, 1.1)]),
        (base + "X10Y10R2X5Y0G85X3T2C1.1E 1e2E 3Y3\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "sy.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链零
    # 计数，未闭合纯链救援计 unclosed_macro_
    # blocks 一，AB 模板不泄漏）。之五：%AB 余段
    # 纯链后 %SR/%FS 与嵌套块纯链 ADD 深度，此前
    # 已正确 pin 住（余段 SR 展开/FS 生效，嵌套
    # 内 ADD 不生效不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sy.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n", ((1.0002, 2.0004),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X500000Y600000D03*\n%AB*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body



def test_sz_drill_second_slot_axis_and_pure_chain():
    # Round SZ（step 123）之一：R 槽端点轴间段与
    # 第二槽端点轴间段组合此前工具/定义/E 链段
    # 已正确；一洞为第二槽跳段只认轴 token，端点
    # X4G91Y4/G93/ZZG91 轴间段使整尾不匹配——
    # 无 T 段模式码静默丢弃（与第一端点轴间及
    # 第二槽尾 G91 pending 不一致、序倒置），前
    # 有合法 T 段误触发畸形降级 None。现首轴后
    # 段+第二轴延伸跳段，合法 pending/定义入表/
    # 模式 pending 同第一端点，畸形段仍降级。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    rep = [(10.0, 10.0, 0.5), (15.0, 10.0, 0.5),
           (20.0, 10.0, 0.5)]
    for text, points in (
        (base + "X10Y10R2X5Y0G85X3T2Y3G85X4T3Y4\n"
         "X20Y20\n", slot_r + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3T3Y3G85X4T2Y4\n"
         "X20Y20\n", slot_r + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10R2X5Y0G85X3T2XYZY3G85X4T3Y4\n"
         "X20Y20\n", rep + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3T2Y3G85X4T3XYZY4\n"
         "X20Y20\n", slot_r + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3G91Y3G85X4G90Y4\n"
         "X1Y1\n", slot_r + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3G90Y3G85X4G91Y4\n"
         "X1Y1\n", slot_r + [(14.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4G91Y4\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4G93Y4\nX20Y20\n",
         slot_1 + [(17.0, 17.0, 0.5)]),
        (base + "X10Y10G85X3T2Y3G85X4G91Y4\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3T2Y3G85X4G93Y4\nX20Y20\n",
         slot_1 + [(17.0, 17.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4ZZG91Y4\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4G05G91Y4\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85Y4G91X4\n"
         "X1Y1\n", slot_r + [(14.0, 4.0, 0.5)]),
        # 之二：G085 端点定义段 E 链 R 槽同族与
        # E 参数空格指数链端点同族复核此前已正确
        # （合法链入表不切换、链中畸形清槽降级，
        # 裸槽/R 槽/第二槽三处同口径）。
        (base + "X10Y10R2X5Y0G85X3T2C1.1E 2Y3"
         "G85X4T3Y4\nX20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 1.3),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10R2X5Y0G85X3T2Y3"
         "G85X4T3C1.1E 2Y4\nX20Y20\nT3\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.9),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3T2C1.1E 1e2E 3e -2Y3\n"
         "X20Y20\n",
         [(10.0, 10.0, 0.5), (20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3T2C1.1E 1e2E 3e -2"
         "Y3\nX20Y20\n", rep + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4T2C1.1E 1e2E 3Y4\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G85X3Y3"
         "G85X4T2C1.1E 1e2E 3e -2Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
    ):
        parsed = _parse_drill_text(text, "sz.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之三：%AM 纯 "0" 链后 %SR/%FS 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链
    # SR 展开/FS 生效零计数，未闭合纯链救援计
    # unclosed_macro_blocks 一，AB 嵌套内 SR/FS
    # 不泄漏）。之四：%AB 余段纯链后 %ADD/%AB
    # 嵌套与嵌套块纯链 SR 深度，此前已正确
    # pin 住（余段 ADD 入表/嵌套模板不泄漏，
    # 嵌套纯链 SR 不展开外层点）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "sz.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "%SRX2Y2I1J1*%\nX300000Y400000D03*\n%SR*%\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%FSLAX24Y24*%\n"
         "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD12C,1.0*%\nD12*\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X300000Y400000D03*\n%SR*%\n%AB*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X500000Y600000D03*\n%SR*%\n%AB*%\n"
         "X100000Y200000D03*\n", ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body

def test_ta_drill_third_slot_axis_and_pure_chain():
    # Round TA（step 124）之一：第二槽端点轴间段
    # 与第三槽/尾段工具序组合一洞——改前第三槽
    # codes.clear() 把第二槽轴间 G91/G93 一并清
    # 掉（X4G91Y4G85X5T3Y5 次点走绝对，与无第
    # 三槽 SZ pending、第一端点轴间后接第二槽
    # 均不一致；R 槽同）。现轴间段码受保护、清
    # 码只清槽前普通码（SS 口径不变），序末个
    # 为准，畸形段仍降级，尾段工具序照常。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10G85X3Y3G85X4G91Y4G85X5T3Y5\n"
         "X1Y1\n", slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4G91Y4T2G85X5Y5\n"
         "X1Y1\n", slot_1 + [(4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4T2G91Y4G85X5T3Y5\n"
         "X1Y1\n", slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4G93Y4T2G85X5T3Y5\n"
         "X20Y20\n", slot_1 + [(17.0, 17.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3Y3"
         "G85X4G91Y4T2G85X5T3Y5\nX1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4G91Y4G85X5G90Y5\n"
         "X1Y1\n", slot_1 + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4G90Y4G85X5G91Y5\n"
         "X1Y1\n", slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4T2Y4G85X5T3Y5\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4T3Y4G85X5T2Y5\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4T2XYZY4G85X5T3Y5\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5T2XYZY5\n"
         "X20Y20\n", slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4G91Y4T2\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4T2Y4T3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        # 之二：G085 第二槽定义段 E 链 R 槽同族
        # 与之三 E 参数空格指数链第二槽端点同族
        # 复核此前已正确（合法链入表不切换、链中
        # 畸形降级，裸槽/R 槽/Y 首三处同口径）。
        (base + "X10Y10R2X5Y0G085X3Y3"
         "G085X4T2C1.1E 2Y4\nX20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G085X3Y3"
         "G085X4T2C1.1E 1e2E 3e -2Y4\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3"
         "G85X4T2C1.1E 1e2E 3e -2Y4\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85Y4T2C1.1E 2X4\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "ta.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援
    # 计数复核，此前已正确 pin 住（闭合纯链零
    # 计数，未闭合纯链救援计 unclosed_macro_
    # blocks 一，AB 内 ADD 不入表）。之五：%AB
    # 余段纯链后 %SR/%FS 与嵌套块纯链 ADD 深
    # 度，此前已正确 pin 住（余段 SR 展开/FS
    # 生效，嵌套内 ADD 不生效不计深度）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "ta.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "%ADD12C,1.0*%\nX300000Y400000D03*\n%AB*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%ABD10*%\n"
         "%ADD12C,1.0*%\nX300000Y400000D03*\n%AB*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD12C,1.0*%\n"
         "%ABD10*%\nX300000Y400000D03*\n%AB*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y2I1J1*%\n%ABD11*%\n"
         "%ADD12C,1.0*%\nX500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%FSLAX24Y24*%\n%ABD11*%\n"
         "0*0*%ADD12C,1.0*%\nX500000Y600000D03*\n"
         "%AB*%\nX10002Y20004D03*\n",
         ((1.0002, 2.0004),), {}),
        ("%ABD10*%\n%ABD11*%\n0*0*%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "0*0*%SRX2Y2I1J1*%\nX100000Y200000D03*\n"
         "%SR*%\n%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_tb_drill_fourth_slot_axis_and_pure_chain():
    # Round TB（step 125）之一：第三槽端点轴间段
    # 与第四槽/尾段工具序组合此前已正确（TA 受保
    # 护码口径泛化：第三槽轴间 G91/G93 不被第四
    # 槽清掉，序末个为准，畸形段仍降级，尾段工
    # 具序照常），pin 住。之二 G085 第三槽定义段
    # E 链 R 槽同族与之三 E 参数空格指数链第三槽
    # 端点同族复核此前已正确（合法链入表不切换、
    # 链中畸形降级，裸槽/R 槽/Y 首同口径）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5G91Y5G85X6T3Y6\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5T2G91Y5G85X6T3Y6\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5G93Y5T2G85X6T3Y6\nX20Y20\n",
         slot_1 + [(17.0, 17.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4"
         "G85X5G91Y5T2G85X6T3Y6\nX1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5G91Y5G85X6G90Y6\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5G90Y5G85X6G91Y6\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5T2Y5G85X6T3Y6\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5T3Y5G85X6T2Y6\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5T2XYZY5G85X6T3Y6\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5Y5G85X6T2XYZY6\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5G91Y5T2\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85X5T2Y5T3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G085X3Y3G085X4Y4"
         "G085X5T2C1.1E 2Y5\nX20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G085X3Y3G085X4Y4"
         "G085X5T2C1.1E 1e2E 3e -2Y5\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4"
         "G85X5T2C1.1E 1e2E 3e -2Y5\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4"
         "G85Y5T2C1.1E 2X5\nX20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "tb.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %SR/%FS 嵌套救援计
    # 数复核一洞——纯链未闭合同行 %SR/%FS 无
    # "*%" 分隔（..*0*0%SR..*%）此前 % 命令自身
    # "*%" 被当宏终结整吞，SR 不展开计 malformed、
    # FS 不生效、未闭合零计数，与纯链后分行救援
    # +计数、注释链同行救援（SL）均不一致。现纯
    # "0" 段后 % 扩展命令作救援点计未闭合一并插
    # 回（开行同行/体行/空格变体同，ADD/AB 同
    # 族）；纯链真终结 *%SR 零计数不变。之五：%AB
    # 余段纯链后 %ADD/%AB 嵌套与嵌套块纯链 SR
    # 深度此前已正确 pin 住。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "tb.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    unclosed_sr = dict(sr_counts, unclosed_macro_blocks=1)
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, unclosed_sr),
        ("%AMFOO*1,1,1,0,0,0*\n0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, unclosed_sr),
        ("%AMFOO*1,1,1,0,0,0*0 %SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, unclosed_sr),
        ("%AMFOO*1,1,1,0,0,0*0*0%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*\n0%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0\n%SRX2Y2I1J1*%\n"
         "%ABD10*%\n%ADD12C,1.0*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, unclosed_sr),
        ("%AMFOO*1,1,1,0,0,0*0*0%ABD10*%\n"
         "%ADD12C,1.0*%\nX300000Y400000D03*\n%AB*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ABD11*%\n0*0*%SRX2Y2I1J1*%\n"
         "X500000Y600000D03*\n%SR*%\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0*%SRX2Y2I1J1*%\nX300000Y400000D03*\n"
         "%SR*%\n%AB*%\n0*0*%ADD12C,1.0*%\n"
         "X100000Y200000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_tc_drill_fifth_slot_axis_and_pure_chain():
    # Round TC（step 126）之一：第四槽端点轴间段
    # 与第五槽/尾段工具序组合此前已正确（TA 受保
    # 护码口径泛化：第四槽轴间 G91/G93 不被第五
    # 槽清掉，序末个为准，畸形段仍降级，尾段工
    # 具序照常），pin 住。之二 G085 第四槽定义段
    # E 链 R 槽同族与之三 E 参数空格指数链第四槽
    # 端点同族复核此前已正确（合法链入表不切换、
    # 链中畸形降级，裸槽/R 槽/Y 首同口径）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    for text, points in (
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G91Y6G85X7T3Y7\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T2G91Y6G85X7T3Y7\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G93Y6T2G85X7T3Y7\nX20Y20\n",
         slot_1 + [(17.0, 17.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G91Y6T2G85X7T3Y7\nX1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G91Y6G85X7G90Y7\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G90Y6G85X7G91Y7\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T2Y6G85X7T3Y7\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T3Y6G85X7T2Y7\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T2XYZY6G85X7T3Y7\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6Y6G85X7T2XYZY7\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6G91Y6T2\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T2Y6T3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G085X3Y3G085X4Y4G085X5Y5"
         "G085X6T2C1.1E 2Y6\nX20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G085X3Y3G085X4Y4G085X5Y5"
         "G085X6T2C1.1E 1e2E 3e -2Y6\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6T2C1.1E 1e2E 3e -2Y6\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
        (base + "X10Y10G85X3Y3G85X4Y4G85X5Y5"
         "G85Y6T2C1.1E 2X6\nX20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "tc.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %LP/%MO 嵌套救援计
    # 数复核此前已正确（TB 纯链救援口径泛化：同
    # 行/体行/空格变体均计未闭合一并救援，LP 极
    # 性/MO 单位生效，真终结零计数），pin 住。之
    # 五：%AB 余段纯链后 %SR/%FS 与嵌套块纯链
    # ADD 深度一洞——余段纯链无 "*" 分隔
    # （%AB*%0*0%SR../%FS../%LPC*%/%MOIN*%/
    # %ABD11*%）此前末个纯 "0" 不剥，余段
    # "0%SR.." 链救援不认：SR 计 malformed 不展
    # 开、FS 不生效坐标错位十倍、LP/MO 静默丢
    # 失、嵌套 AB 模板几何泄漏、直跟坐标整吞，
    # 与纯链带 "*" 分隔余段（SO）及 %AM 纯链同
    # 行救援（TB）均不一致。现纯 "0" 直跟 % 扩
    # 展命令/真命令只剥 "0" 本身救援；"0 %AB*%
    # fake" 空格形态维持注释口径。嵌套内纯链
    # ADD 不生效不计深度此前已正确 pin 住。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "tc.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%LPD*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0%LPD*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0%LPC*%\n"
         "X100000Y200000D03*\n",
         (), {"clear_primitives": 1,
              "unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0%MOIN*%\n"
         "X100000Y200000D03*\n",
         ((25.4, 50.8),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*\n0*0%LPD*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0 %MOMM*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%LPC*%\nX100000Y200000D03*\n",
         (), {"clear_primitives": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%MOIN*%\nX100000Y200000D03*\n",
         ((25.4, 50.8),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0%ADD12C,1.0*%\nX300000Y400000D03*\n"
         "%AB*%\n0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\n0*0%ADD12C,1.0*%\n"
         "X500000Y600000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_td_drill_sixth_slot_axis_and_pure_chain():
    # Round TD（step 127）五项合成证明改前均已正
    # 确，pin 住：之一钻孔第五槽端点轴间段与第
    # 六槽/尾段工具序组合（TA 受保护码口径泛
    # 化：第五槽轴间 G91/G93 不被第六槽清掉，序
    # 末个为准，畸形段仍降级，尾段工具序照
    # 常）。之二 G085 第五槽定义段 E 链 R 槽同族
    # 与之三 E 参数空格指数链第五槽端点同族复核
    # （合法链入表不切换、链中畸形降级，裸槽/R
    # 槽/Y 首同口径，定义段后接第六槽同）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    pre = "X10Y10G85X3Y3G85X4Y4G85X5Y5G85X6Y6"
    for text, points in (
        (base + pre + "G85X7G91Y7G85X8T3Y8\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + pre + "G85X7T2G91Y7G85X8T3Y8\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + pre + "G85X7G93Y7T2G85X8T3Y8\n"
         "X20Y20\n",
         slot_1 + [(17.0, 17.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6Y6G85X7G91Y7T2G85X8T3Y8\nX1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + pre + "G85X7G91Y7G85X8G90Y8\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + pre + "G85X7G90Y7G85X8G91Y8\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + pre + "G85X7T2Y7G85X8T3Y8\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + pre + "G85X7T3Y7G85X8T2Y8\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + pre + "G85X7T2XYZY7G85X8T3Y8\n"
         "X20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + pre + "G85X7Y7G85X8T2XYZY8\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + pre + "G85X7G91Y7T2\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + pre + "G85X7T2Y7T3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G085X3Y3G085X4Y4"
         "G085X5Y5G085X6Y6G085X7T2C1.1E 2Y7\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + pre + "G85X7T2C1.1E 2Y7G85X8T3Y8\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 1.3),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G085X3Y3G085X4Y4G085X5Y5"
         "G085X6Y6G085X7T2C1.1E 1e2E 3e -2Y7\n"
         "X20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6Y6G85X7T2C1.1E 1e2E 3e -2Y7\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
        (base + pre + "G85Y7T2C1.1E 2X7\nX20Y20\n"
         "T2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "td.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计
    # 数复核此前已正确（TB 纯链救援口径泛化：同
    # 行/体行/空格/单 "0" 变体均计未闭合一并救
    # 援，ADD 入表、AB 模板不泄漏，真终结零计
    # 数）。之五：%AB 余段纯链后 %LP/%MO 与嵌套
    # 块纯链 SR 深度此前已正确（TC 余段纯链救援
    # 口径：LP 极性/MO 单位生效，嵌套内纯链 SR
    # 不展开不计深度，余段纯链后嵌套 SR 同）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "td.gtl")

    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*\n0*0%ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0 %ADD10C,1.0*%\n"
         "D10*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0*%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0%ABD10*%\n"
         "X300000Y400000D03*\n%AB*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0%ABD10*%\n"
         "0*0%SRX2Y2I1J1*%\nX300000Y400000D03*\n"
         "%SR*%\n%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%LPC*%\nX100000Y200000D03*\n",
         (), {"clear_primitives": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0%LPC*%\nX100000Y200000D03*\n",
         (), {"clear_primitives": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%MOIN*%\nX100000Y200000D03*\n",
         ((25.4, 50.8),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0%SRX2Y2I1J1*%\nX300000Y400000D03*\n"
         "%SR*%\n%AB*%\nX100000Y200000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\n"
         "0*0%SRX2Y2I1J1*%\nX500000Y600000D03*\n"
         "%SR*%\n%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0%LPC*%\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_te_drill_seventh_slot_axis_and_pure_chain():
    # Round TE（step 128）五项合成证明改前均已正
    # 确，pin 住：之一钻孔第六槽端点轴间段与第
    # 七槽/尾段工具序组合（TA 受保护码口径泛
    # 化：第六槽轴间 G91/G93 不被第七槽清掉，序
    # 末个为准，畸形段仍降级，尾段工具序照
    # 常）。之二 G085 第六槽定义段 E 链 R 槽同族
    # 与之三 E 参数空格指数链第六槽端点同族复核
    # （合法链入表不切换、链中畸形降级，裸槽/R
    # 槽/Y 首同口径，定义段后接第七槽同）。
    base = "METRIC\nT1C0.5\nT2C0.9\nT3C1.3\nT1\n"
    slot_r = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5),
              (15.0, 10.0, 0.5), (8.0, 3.0, 0.5),
              (20.0, 10.0, 0.5), (13.0, 3.0, 0.5)]
    slot_1 = [(10.0, 10.0, 0.5), (3.0, 3.0, 0.5)]
    pre = "X10Y10G85X3Y3G85X4Y4G85X5Y5G85X6Y6G85X7Y7"
    for text, points in (
        (base + pre + "G85X8G91Y8G85X9T3Y9\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + pre + "G85X8T2G91Y8G85X9T3Y9\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 1.3)]),
        (base + pre + "G85X8G93Y8T2G85X9T3Y9\n"
         "X20Y20\n",
         slot_1 + [(17.0, 17.0, 1.3)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6Y6G85X7Y7G85X8G91Y8T2G85X9T3Y9\n"
         "X1Y1\n",
         slot_r + [(14.0, 4.0, 1.3)]),
        (base + pre + "G85X8G91Y8G85X9G90Y9\nX1Y1\n",
         slot_1 + [(1.0, 1.0, 0.5)]),
        (base + pre + "G85X8G90Y8G85X9G91Y9\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.5)]),
        (base + pre + "G85X8T2Y8G85X9T3Y9\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + pre + "G85X8T3Y8G85X9T2Y9\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 0.9)]),
        (base + pre + "G85X8T2XYZY8G85X9T3Y9\n"
         "X20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + pre + "G85X8Y8G85X9T2XYZY9\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + pre + "G85X8G91Y8T2\nX1Y1\n",
         slot_1 + [(4.0, 4.0, 0.9)]),
        (base + pre + "G85X8T2Y8T3\nX20Y20\n",
         slot_1 + [(20.0, 20.0, 1.3)]),
        (base + "X10Y10R2X5Y0G085X3Y3G085X4Y4"
         "G085X5Y5G085X6Y6G085X7Y7"
         "G085X8T2C1.1E 2Y8\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_r + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
        (base + pre + "G85X8T2C1.1E 2Y8G85X9T3Y9\n"
         "X20Y20\nT2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 1.3),
                   (21.0, 21.0, 1.1)]),
        (base + "X10Y10G085X3Y3G085X4Y4G085X5Y5"
         "G085X6Y6G085X7Y7"
         "G085X8T2C1.1E 1e2E 3e -2Y8\nX20Y20\n",
         slot_1 + [(20.0, 20.0, None)]),
        (base + "X10Y10R2X5Y0G85X3Y3G85X4Y4G85X5Y5"
         "G85X6Y6G85X7Y7"
         "G85X8T2C1.1E 1e2E 3e -2Y8\nX20Y20\n",
         slot_r + [(20.0, 20.0, None)]),
        (base + pre + "G85Y8T2C1.1E 2X8\nX20Y20\n"
         "T2\nX21Y21\n",
         slot_1 + [(20.0, 20.0, 0.5),
                   (21.0, 21.0, 1.1)]),
    ):
        parsed = _parse_drill_text(text, "te.drl")
        assert [(p.x, p.y, p.diameter) for p in parsed] \
            == points, text

    # 之四：%AM 纯 "0" 链后 %SR/%FS 嵌套救援计
    # 数复核此前已正确（TB 纯链救援口径泛化：同
    # 行/体行/空格/单 "0" 变体均计未闭合一并救
    # 援，SR 展开、FS 生效，嵌套内纯链 SR 不展
    # 开，真终结零计数）。之五：%AB 余段纯链后
    # %ADD/%AB 与嵌套块纯链 LP/MO 深度此前已正
    # 确（TC 余段纯链救援口径：ADD 入表、嵌套
    # AB 模板不泄漏，嵌套内纯链 LP/MO 不生效不
    # 计深度，余段纯链后嵌套 LP/MO 同）。
    def via(body):
        return parse_gerber(
            "%FSLAX25Y25*%\nG04 Via Start*\n" + body
            + "G04 Via End*\nM02*\n", "te.gtl")

    sr_counts = {"step_repeat_blocks": 1,
                 "step_repeat_instances": 4,
                 "step_repeat_expanded_via_points": 3}
    sr_vias = ((1.0, 2.0), (1.0, 2.00001),
               (1.00001, 2.0), (1.00001, 2.00001))
    for body, vias, counts in (
        ("%AMFOO*1,1,1,0,0,0*0*0*%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, sr_counts),
        ("%AMFOO*1,1,1,0,0,0*0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*\n0*0%SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*0 %SRX2Y2I1J1*%\n"
         "X100000Y200000D03*\n%SR*%\n",
         sr_vias, dict(sr_counts,
                       unclosed_macro_blocks=1)),
        ("%AMFOO*1,1,1,0,0,0*0*0*%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),), {}),
        ("%AMFOO*1,1,1,0,0,0*0*0%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0%FSLAX24Y24*%\n"
         "X10002Y20004D03*\n",
         ((1.0002, 2.0004),),
         {"unclosed_macro_blocks": 1}),
        ("%AMFOO*1,1,1,0,0,0*0*0%ABD10*%\n"
         "0*0%SRX2Y2I1J1*%\nX300000Y400000D03*\n"
         "%SR*%\n%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {"unclosed_macro_blocks": 1}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ADD12C,1.0*%\n"
         "D12*\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0%ADD12C,1.0*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0*%ADD12C,1.0*%\n"
         "X100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0%LPC*%\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\n%ABD11*%\n"
         "0*0%MOIN*%\nX300000Y400000D03*\n"
         "%AB*%\nX100000Y200000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\n"
         "0*0%LPC*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
        ("%ABD10*%\nX300000Y400000D03*\n"
         "%AB*%0*0%ABD11*%\n"
         "0*0%MOIN*%\nX500000Y600000D03*\n"
         "%AB*%\nX100000Y200000D03*\n",
         ((1.0, 2.0),), {}),
    ):
        layer = via(body)
        assert layer.via_points == vias, body
        assert layer.unreconciled_counts == counts, body


def test_tf_inch_full_geometry_equivalence():
    # Round TF inch 评估：坐标/IJ（RV）、光圈（RW/RT）、
    # SR 步距（RU/RV）、钻孔（RT）均已缩放进 mm；同板
    # mm/inch 两版 region 环、光圈尺寸、SR 步距应等价，
    # 残留未应用面仅弃用命令（SB 计数披露）与宏光圈
    # unknown shape 降级，不再有未缩放几何混口径。
    def board(units, scale):
        def c(mm):
            return f"{mm / scale:.10f}"
        return f"""%FSLAX46Y46*%
%MO{units}*%
%ADD10C,{1.0 / scale:.10f}*%
%ADD11R,{2.0 / scale:.10f}X{1.0 / scale:.10f}*%
D10*
G36*
G01X{c(0)}Y{c(0)}D02*
G01X{c(25.4)}Y{c(0)}D01*
G01X{c(25.4)}Y{c(25.4)}D01*
G37*
%SRX2Y1I{c(25.4)}J0*%
G01X{c(0)}Y{c(50.8)}D02*
G01X{c(25.4)}Y{c(50.8)}D01*
%SR*%
M02*
"""
    from geotruth.check4 import _aperture_size_mm
    layers = {}
    for name, units, scale in (("mm", "MM", 1.0),
                               ("inch", "IN", 25.4)):
        layer = parse_gerber(board(units, scale), "x.gbr")
        layers[name] = layer
        assert [r.rings for r in layer.regions] == [
            (((0.0, 0.0), (25.4, 0.0), (25.4, 25.4)),)], name
        assert layer.step_repeat_pitches_mm == ((25.4, 0.0),), name
        for code, want in ((10, (1.0, 1.0)), (11, (2.0, 1.0))):
            size, reason = _aperture_size_mm(layer, code)
            assert reason == "" and size is not None, (name, code)
            assert all(abs(a - b) < 1e-6
                       for a, b in zip(size, want)), (name, code, size)
    assert layers["mm"].units == "mm"
    assert layers["inch"].units == "inch"



def test_tg_csv_malformed_sweep_and_cli_oserror():
    """Round TG：BOM/PnP CSV 畸形横扫 + CLI 缺文件 rc。"""
    def write(name, data):
        path = Path(tempfile.mkdtemp()) / name
        path.write_bytes(data if isinstance(data, bytes)
                         else data.encode())
        return path

    # 分号分隔 / 小写表头 / UTF-16 无 BOM：此前静默当无 BOM。
    for data in ("Designator;Quantity\nR1;1\n",
                 "designator,quantity\nR1,1\n",
                 "Designator,Quantity\nR1,1\n".encode("utf-16-le")):
        info = parse_bom(write("BOM.csv", data))
        assert info["designators"] == ["R1"], info
    # 重复表头首列为准；重复位号/数量垃圾/数量不一致计数披露。
    info = parse_bom(write("BOM.csv", "Designator,Designator\nR1,R2\n"))
    assert info["designators"] == ["R1"], info
    info = parse_bom(write(
        "BOM.csv", 'Designator,Quantity\n"R1,R2",5\nR1,abc\n'))
    assert info["duplicate_designator_count"] == 1, info
    assert info["quantity_mismatch_rows"] == 1, info
    assert info["malformed_quantity_rows"] == 1, info
    # 超大字段 csv.Error 转 ValueError，不裸崩。
    try:
        parse_bom(write("BOM.csv",
                        "Designator,Quantity\n" + "R" * 200000 + ",1\n"))
    except ValueError:
        pass
    else:
        raise AssertionError("huge field must raise ValueError")
    # 长度整段锚定：垃圾前缀/千分位/符号空格/多点拒绝。
    for bad in ("abc5", "1,000.5", "- 5", "1.2.3", "--5", "5mmjunk"):
        assert _parse_length_mm(bad) is None, bad
    assert _parse_length_mm("1,5") == 1.5
    assert _parse_length_mm("1inch") == 25.4
    assert _parse_length_mm("10 mil") == 0.254
    # PnP 重复位号首行为准+计数；有位号无坐标计数披露。
    info = parse_pick_and_place(write(
        "PickAndPlace.csv",
        "Designator,Mid X,Mid Y\nR1,1,2\nR1,9,9\nR2,,2\n"))
    assert info["positions_mm"] == {"R1": [1.0, 2.0]}, info
    assert info["duplicate_designator_count"] == 1, info
    assert info["malformed_position_rows"] == 1, info
    # CLI 缺文件 rc=1 不裸抛。
    assert cli.main(["scan", "/nonexistent-tg"]) == 1
    assert cli.main(["check1", "/nonexistent-tg"]) == 1

def test_th_zip_package_layer_mapping_and_tg_residuals():
    """Round TH：zip 包面/层名映射横扫 + TG 交叉残留四项。"""
    import io
    import warnings

    from geotruth.check4 import (
        _delimited_table, _is_copper_layer_file, _read_gerber_package,
        _top_gerber_rank)

    def gerber(layer="TopLayer"):
        return (f"G04 Layer: {layer}*\n%FSLAX45Y45*%\n%MOMM*%\n"
                "%ADD10C,1.0*%\nD10*\nX100000Y200000D03*\nM02*\n")

    drill = "M48\nMETRIC,TZ\nT1C0.8\n%\nG90\nT1\nX1.0Y2.0\nM30\n"

    def mkzip(path, members):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in members:
                    z.writestr(name, data)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # 损坏 zip 不陪葬散装 Gerber；无 Gerber 的 zip 不压过散装。
        d = root / "c1"; d.mkdir()
        (d / "board.gtl").write_text(gerber())
        (d / "bad.zip").write_bytes(b"PK\x03\x04garbagegarbage")
        assert _read_gerber_package(d)["top"] is not None
        d = root / "c2"; d.mkdir()
        (d / "board.gtl").write_text(gerber())
        mkzip(d / "readme.zip", [("readme.txt", "hi")])
        assert _read_gerber_package(d)["top"] is not None
        # 重复成员只入账一次并计数；嵌套 zip 计数披露。
        d = root / "c3"; d.mkdir()
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("board.gtl", gerber())
        mkzip(d / "p.zip", [("board.gtl", gerber()), ("board.gtl", gerber()),
                            ("drill.drl", drill), ("drill.drl", drill),
                            ("inner.zip", inner.getvalue())])
        pkg = _read_gerber_package(d)
        assert len(pkg["copper_layers"]) == 1, pkg["copper_layers"]
        assert pkg["drill_files"] == ["drill.drl"], pkg["drill_files"]
        assert pkg["package_notes"]["duplicate_zip_member_count"] == 2
        assert pkg["package_notes"]["nested_zip_member_count"] == 1
        # CRC 损坏顶层/钻孔成员降级计数，不裸崩。
        for label, members, flip in (
                ("top", [("board.gtl", gerber())], b"TopLayer"),
                ("drill", [("board.gtl", gerber()), ("drill.drl", drill)],
                 b"METRIC")):
            d = root / f"crc-{label}"; d.mkdir()
            path = d / "p.zip"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
                for name, data in members:
                    z.writestr(name, data)
            raw = bytearray(path.read_bytes())
            raw[raw.find(flip)] ^= 0xFF
            path.write_bytes(bytes(raw))
            pkg = _read_gerber_package(d)
            assert pkg["package_notes"]["unreadable_package_member_count"] == 1
            if label == "top":
                assert pkg["top"] is None
            else:
                assert pkg["drill_points"] == []
        # 钻孔扩展名 .nc 与 .txt 内容嗅探；普通 txt 不误认。
        d = root / "c4"; d.mkdir()
        mkzip(d / "p.zip", [("board.gtl", gerber()), ("drill.nc", drill),
                            ("drill.txt", drill), ("readme.txt", "hello\n")])
        pkg = _read_gerber_package(d)
        assert pkg["drill_files"] == ["drill.nc", "drill.txt"], pkg["drill_files"]
        # 非铜皮候选计数（无 Layer 头的 .gbr 此前静默丢弃）。
        d = root / "c5"; d.mkdir()
        mkzip(d / "p.zip", [("board.gtl", gerber()),
                            ("mystery.gbr", gerber(layer=""))])
        pkg = _read_gerber_package(d)
        assert pkg["package_notes"]["non_copper_gerber_candidate_count"] == 1

    # 层名映射：basename 判定、扩展名优先、底/内层不冒充顶层。
    assert _top_gerber_rank("maskless.gtl") == 0
    assert _top_gerber_rank("silkscreen/board.gtl") == 0
    assert _top_gerber_rank("top_layer/bottom.gbr") is None
    assert _top_gerber_rank("TopLayer.gbl") is None
    assert _top_gerber_rank("inner_top_layer.g2") is None
    assert _top_gerber_rank("Gerber_TopLayer.GTL") == 0
    assert _is_copper_layer_file("board.g2", "") is True
    assert _is_copper_layer_file("board.g2", "TopSilkscreenLayer") is False
    assert _is_copper_layer_file("board.gbr", "") is False
    # Round TI（TH 交叉残留）：敏感子串先于 .g<数字>，Layer 头
    # 明确铜皮仍优先；千分位首段位数不限。
    assert _is_copper_layer_file("silk_g1.g2", "") is False
    assert _is_copper_layer_file("mask_g2.g2", "Inner1") is True
    assert _parse_length_mm("1000,000") is None
    assert _parse_length_mm("1000,500") is None
    # 只含底铜/钻孔 zip 与散装顶层并存：散装胜出但丢弃计数。
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "board.gtl").write_text(gerber())
        mkzip(d / "bottom.zip", [("board.gbl", gerber(layer="BottomLayer")),
                                 ("drill.drl", drill)])
        pkg = _read_gerber_package(d)
        assert pkg["top"] is not None
        assert pkg["package_notes"]["discarded_package_zip_count"] == 1
        # 无内容 zip 丢弃不计数（零案例 notes 不变）。
        (d / "bottom.zip").unlink()
        mkzip(d / "readme.zip", [("readme.txt", "hi")])
        pkg = _read_gerber_package(d)
        assert "discarded_package_zip_count" not in pkg["package_notes"]

    # TG 残留：英寸引号/″、千分位二义拒绝、分隔符引号感知回退、
    # BOM/PnP 重复计数同口径。
    assert _parse_length_mm('1"') == 25.4
    assert _parse_length_mm("1\u2033") == 25.4
    assert _parse_length_mm('"1"') == 1.0
    assert _parse_length_mm('"1mm"') == 1.0
    assert _parse_length_mm("1,000") is None
    assert _parse_length_mm("1,000mm") is None
    assert _parse_length_mm("12,345") is None
    assert _parse_length_mm("1,5") == 1.5
    assert _parse_length_mm("1000,5") == 1000.5
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = root / "a.csv"
        p.write_text('"a;b;c",Designator,Quantity\n"x;y;z",R1,1\n',
                     encoding="utf-8")
        table = _delimited_table(p)
        assert table["delimiter"] == "," and "Designator" in table["header"]
        p.write_text("Designator,Comment;Note;More\nR1,a;b;c\n",
                     encoding="utf-8")
        table = _delimited_table(p)
        assert table["delimiter"] == "," and "Designator" in table["header"]
        p.write_text("Designator;Quantity\nR1;1\n", encoding="utf-8")
        assert _delimited_table(p)["delimiter"] == ";"
        p.write_text("Designator,Mid X,Mid Y\nR1,,2\nR1,1,2\nR1,3,4\n",
                     encoding="utf-8")
        info = parse_pick_and_place(p)
        assert info["duplicate_designator_count"] == 2, info
        assert info["positions_mm"] == {"R1": [1.0, 2.0]}, info



def test_tl_designator_case_space_and_duplicate_layer():
    # Round TL：BOM/PnP 位号大小写变体配对、空格分隔列表、
    # 重复铜层成员披露、范围形态不猜。
    def kinds(result):
        return [f["kind"] for f in result["findings"]]

    # BOM r1 / PnP r1 与源 R1 配对，零 finding（此前双假）。
    for filename in ("BOM_cli-demo.csv", "PickAndPlace_cli-demo.csv"):
        pack = _pack_copy()
        path = pack / filename
        _write_text(path, _read_text(path).replace("R1", "r1"))
        result = check_production(str(pack), str(PCB))
        assert result["findings"] == [], (filename, result["findings"])
    # 空格分隔列表 "R1 R9"：R1 配对、R9 额外（此前整段当
    # 一个位号双假）；范围 "R1-R3" 不展开猜测。
    pack = _pack_copy()
    path = pack / "BOM_cli-demo.csv"
    _write_text(path, _read_text(path).replace("R1", "R1 R9"))
    assert kinds(check_production(str(pack), str(PCB))) == \
        ["BOM_DEVICE_EXTRA"]
    pack = _pack_copy()
    path = pack / "BOM_cli-demo.csv"
    _write_text(path, _read_text(path).replace("R1", "R1-R3"))
    assert sorted(kinds(check_production(str(pack), str(PCB)))) == \
        ["BOM_DEVICE_EXTRA", "BOM_DEVICE_MISSING"]
    # 大小写变体重复计数：BOM 同时 R1+r1。
    pack = _pack_copy()
    path = pack / "BOM_cli-demo.csv"
    text = _read_text(path)
    _write_text(path, text + text.splitlines()[-1].replace("R1", "r1"))
    info = parse_bom(path)
    assert info["duplicate_designator_count"] == 1, info
    # 重复顶层成员：coverage 披露 duplicate_copper_layer_count。
    pack = _pack_copy()
    archive = pack / "Gerber_cli-demo.zip"
    with zipfile.ZipFile(archive) as loaded:
        items = {name: loaded.read(name) for name in loaded.namelist()}
    items["copy_Gerber_TopLayer.GTL"] = items["Gerber_TopLayer.GTL"]
    with zipfile.ZipFile(archive, "w") as loaded:
        for name, data in items.items():
            loaded.writestr(name, data)
    result = check_production(str(pack), str(PCB))
    assert result["coverage"]["duplicate_copper_layer_count"] == 1, \
        result["coverage"]


def test_tm_source_designator_casefold_conflict_not_guessed():
    # Round TM（TL 交叉残留）：源位号 AB1/ab1 并存时外部
    # Ab1 此前静默命中排序首个；现冲突组 fold 不猜（EXTRA+
    # 双 MISSING 披露），精确命中不变，冲突计数语义为每组
    # 超出首个的变体数。
    matched, extra, missing = _match_designators(
        ["Ab1"], {"AB1", "ab1"})
    assert matched == {} and extra == ["Ab1"], (matched, extra)
    assert missing == ["AB1", "ab1"], missing
    matched, extra, missing = _match_designators(
        ["AB1", "ab1"], {"AB1", "ab1"})
    assert matched == {"AB1": "AB1", "ab1": "ab1"}, matched
    assert extra == [] and missing == [], (extra, missing)
    assert _designator_casefold_conflicts({"AB1", "ab1", "Ab1"}) == 2
    assert _designator_casefold_conflicts({"AB1", "ab1", "CD2", "cd2"}) == 2
    assert _designator_casefold_conflicts({"AB1", "CD2"}) == 0


def test_tn_macro_aperture_primitive_expansion():
    # Round TN：宏光圈此前一律 unknown_aperture_shape 降级，
    # 宏定义矩形焊盘尺寸错配不可检。现展开图元包围盒：
    # 变量代入/赋值/表达式、90 度倍数旋转、多图元并集；
    # 未定义宏、曝光关闭、非 90 度倍数旋转、后定义不回溯
    # 仍降级。单行与多行宏定义同口径。
    base = "%FSLAX46Y46*%\n%MOMM*%\n"

    def size(text):
        layer = parse_gerber(base + text, "top.gtl")
        return _aperture_size_mm(layer, 10)

    assert size("%AMRECT*21,1,2.0,1.0,0,0,0*%\n"
                "%ADD10RECT*%\n") == ((2.0, 1.0), "")
    assert size("%AMRECT*21,1,$1,$2,0,0,$3*%\n"
                "%ADD10RECT,2.0X1.0X90*%\n") == ((1.0, 2.0), "")
    assert size("%AMRECT*$3=$1x2*21,1,$3,$2+0.5,0,0,0*%\n"
                "%ADD10RECT,1.0X0.5*%\n") == ((2.0, 1.0), "")
    assert size("%AMCIRC*1,1,1.5,0,0,0*%\n"
                "%ADD10CIRC*%\n") == ((1.5, 1.5), "")
    assert size("%AMDUAL*21,1,1.0,1.0,-1,0,0*"
                "21,1,1.0,1.0,1,0,0*%\n"
                "%ADD10DUAL*%\n") == ((3.0, 1.0), "")
    assert size("%AMOUT*4,1,4,-1,-0.5,1,-0.5,1,0.5,-1,0.5,"
                "-1,-0.5,0*%\n%ADD10OUT*%\n") == ((2.0, 1.0), "")
    assert size("%AMRECT*\n21,1,2.0,1.0,0,0,0*%\n"
                "%ADD10RECT*%\n") == ((2.0, 1.0), "")
    # %ADD 前向引用宏、其后 %AM 定义：Round UA
    # 起 flash 回退宏表展开，Round UL 起尺寸判
    # 定同回退宏终表，不再降级（旧降级期望同
    # 步更新，见 test_ul_* pin）。
    assert size("%ADD10RECT*%\n"
                "%AMRECT*21,1,2.0,1.0,0,0,0*%\n") == (
        (2.0, 1.0), "")
    for downgraded in (
            "%ADD10NOPE,2.0X1.0*%\n",
            "%AMRECT*21,1,2.0,1.0,0,0,45*%\n%ADD10RECT*%\n",
            "%AMRECT*21,1,2.0,1.0,0,0,0*1,0,0.5,0,0,0*%\n"
            "%ADD10RECT*%\n",
            "%AMRECT*21,1,$9,1.0,0,0,0*%\n%ADD10RECT,2.0*%\n"):
        # 图元 5 正多边形 Round TP 起展开，不再降级
        # （旧降级期望同步更新，见 test_tp_* pin）。
        assert size(downgraded) == (
            None, "unknown_aperture_shape"), downgraded


def test_to_macro_block_flash_geometry_and_tn_residuals():
    # Round TO：宏图元偏移铜皮与 %AB 块光圈几何展开进
    # flash bbox 与尺寸判定；TN 残留：图元 2/20 斜线
    # 法向精确 AABB、rotation 省略缺省 0、多余 ADD
    # 参数计数披露。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"

    def summary(text):
        layer = parse_gerber(base + text, "top.gtl")
        return layer, _top_layer_summary(layer)

    layer, got = summary(
        "%AMOFF*21,1,2,2,10,0*%\n%ADD10OFF*%\n"
        "D10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [0.0, -1.0, 11.0, 1.0], got
    assert got["counts"]["expanded_aperture_geometry_flashes"] == 1
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")

    layer, got = summary(
        "%ABD10*%\n%ADD11R,2X2*%\nD11*\nX10000000Y0D03*\n"
        "%AB*%\nD10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [0.0, -1.0, 11.0, 1.0], got
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")

    layer, got = summary(
        "%ADD11C,1*%\n%ABD10*%\nD11*\nX0Y0D02*\n"
        "X10000000Y0D01*\n%AB*%\nD10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [-0.5, -0.5, 10.5, 0.5], got
    assert _aperture_size_mm(layer, 10) == ((11.0, 1.0), "")

    layer, got = summary(
        "%ABD11*%\n%ADD12R,2X2*%\nD12*\nX0Y0D03*\n%AB*%\n"
        "%ABD10*%\nD11*\nX5000000Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [0.0, -1.0, 6.0, 1.0], got

    layer, got = summary(
        "%AMOFF*21,1,2,2,10,0,0*%\n%ADD10OFF*%\n"
        "%SRX2Y1I20000000J0*%\nD10*\nX0Y0D03*\n%SR*%\n")
    assert got["bbox_mm"] == [0.0, -1.0, 31.0, 1.0], got

    # 斜线 (0,0)-(3,4) 宽 2：法向 (-0.8,0.6)，
    # AABB x[-0.8,3.8] y[-0.6,4.6]；rotation 省略；
    # ADD 两参数均多余（宏无 $n 引用）计数 2。
    layer, got = summary(
        "%AMLINE*20,1,2,0,0,3,4*%\n%ADD10LINE,9X9*%\n"
        "D10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [-0.8, -0.6, 3.8, 4.6], got
    size, _ = _aperture_size_mm(layer, 10)
    assert abs(size[0] - 4.6) < 1e-9
    assert abs(size[1] - 5.2) < 1e-9
    assert got["unreconciled_counts"][
        "extra_aperture_parameters"] == 2, got

    # R 多余参数（宽/高/孔后）计数；自引用 %AB 与
    # clear 模板降级不猜。
    layer, got = summary("%ADD10R,2X2X0.5X9*%\n")
    assert got["unreconciled_counts"][
        "extra_aperture_parameters"] == 1, got
    for downgraded in (
            "%ABD10*%\nD10*\nX0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n",
            "%ABD10*%\n%ADD11R,2X2*%\n%LPC*%\nD11*\n"
            "X0Y0D03*\n%LPD*%\n%AB*%\nD10*\nX0Y0D03*\n",
            "%ABD10*%\n%ADD11R,2X2*%\nD11*\nX0Y0D03*\n"):
        layer, got = summary(downgraded)
        assert _aperture_size_mm(layer, 10) == (
            None, "unknown_aperture_shape"), downgraded
        assert "expanded_aperture_geometry_flashes" not in \
            got["counts"], got


def test_tp_standard_op_and_macro_567_expansion():
    # Round TP：O/P 标准光圈与宏图元 5/6/7 展开判尺寸，
    # 畸形形态仍降级，O/P flash 展开 bounds 进 bbox。
    import math as _math
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\n"
        "%ADD10O,2X1*%\n%ADD11P,2X6*%\n%ADD12P,2X6X30*%\n"
        "%ADD13P,2X2*%\n%ADD14O,2*%\n"
        "D10*\nX0Y0D03*\nM02*\n", "tp-op.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 1.0), "")
    size, reason = _aperture_size_mm(layer, 11)
    assert reason == "" and size[0] == 2.0
    assert abs(size[1] - _math.sqrt(3)) < 1e-9, size
    size, reason = _aperture_size_mm(layer, 12)
    assert reason == "" and abs(size[0] - _math.sqrt(3)) < 1e-9
    assert size[1] == 2.0, size
    for code in (13, 14):
        assert _aperture_size_mm(layer, code) == (
            None, "unparsable_aperture_params"), code
    assert layer.expanded_aperture_flash_count == 1
    assert (-1.0, -0.5) in layer.aperture_geometry_bbox_points
    assert (1.0, 0.5) in layer.aperture_geometry_bbox_points

    bounds = _macro_aperture_bounds_mm("5,1,6,0,0,2,0", "", 1.0)
    assert bounds is not None
    assert abs(bounds[2] - bounds[0] - 2.0) < 1e-9
    assert abs(bounds[3] - bounds[1] - _math.sqrt(3)) < 1e-9
    # 莫尔：十字线长于外径时包围盒由十字线决定。
    bounds = _macro_aperture_bounds_mm(
        "6,0,0,1,0.1,0.1,3,0.2,3,0", "", 1.0)
    assert bounds == (-1.5, -1.5, 1.5, 1.5), bounds
    # 热焊盘：外径包围盒；内径不小于外径降级。
    assert _macro_aperture_bounds_mm(
        "7,0,0,2,1,0.2,0", "", 1.0) == (-1.0, -1.0, 1.0, 1.0)
    assert _macro_aperture_bounds_mm(
        "7,0,0,1,2,0.2,0", "", 1.0) is None
    # 曝光关闭的正多边形仍降级。
    assert _macro_aperture_bounds_mm(
        "5,0,6,0,0,2,0", "", 1.0) is None


def test_tq_slot_route_segment_and_to_residuals():
    # Round TQ：G85 槽/route 铣段按段几何对账（源孔
    # 中心落段上匹配，此前双假 MISSING+EXTRA）；TO
    # 残留：超长 %ABD 不吞后续、%AB 重定义重展开、
    # 前向 flash 中心进 bbox、extra 空段不计。
    from geotruth.check4 import _top_layer_summary
    points = _parse_drill_text(
        "M48\nMETRIC,TZ,000.000\nT1C0.800\n%\nG90\nG05\nT1\n"
        "X10Y10G85X13Y10\nG00X20Y20\nG01X23Y20\nG05\nX30Y30\nM30\n",
        "t.drl")
    assert [(p.x, p.y, p.segment_to) for p in points] == [
        (10.0, 10.0, (13.0, 10.0)), (13.0, 10.0, (10.0, 10.0)),
        (20.0, 20.0, (23.0, 20.0)), (23.0, 20.0, (20.0, 20.0)),
        (30.0, 30.0, None)], points
    for replacement in (
            "X3.58Y-4.699G85X6.58Y-4.699",
            "G00X3.58Y-4.699\nG01X6.58Y-4.699"):
        pack = _pack_copy()
        try:
            for member in ("Drill_PTH_Through.DRL",
                           "Drill_PTH_Through_Via.DRL"):
                _rewrite_zip_member(
                    pack, member,
                    lambda text, r=replacement: text.replace(
                        "X5.08Y-4.699", r))
            result = check_production(pack, PCB)
            assert result["findings"] == [], result["findings"]
        finally:
            shutil.rmtree(pack.parent, ignore_errors=True)
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    big = "9" * 5000
    layer = parse_gerber(
        base + f"%ABD{big}*%\n%ADD11R,2X2*%\n%AB*%\n"
        "D11*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    layer = parse_gerber(
        base + "%ABD10*%\n%ADD11R,2X2*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n%ABD10*%\n%ADD11R,4X4*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((4.0, 4.0), "")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -2.0, -2.0, 2.0, 2.0]
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\nD10*\nX5000000Y5000000D03*\n"
        "%ADD10R,2X2*%\n", "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        5.0, 5.0, 5.0, 5.0]
    layer = parse_gerber(base + "%ADD10R,2X2X0.5X*%\n", "top.gtl")
    assert "extra_aperture_parameters" not in \
        layer.unreconciled_counts, layer.unreconciled_counts
    # TP 残留：P 光圈合法参数上限 4（孔径不误披露），
    # 第 5 参才计 extra；莫尔 6 参无十字线按外径。
    layer = parse_gerber(base + "%ADD10P,2X6X0X0.5*%\n", "top.gtl")
    assert "extra_aperture_parameters" not in \
        layer.unreconciled_counts, layer.unreconciled_counts
    layer = parse_gerber(
        base + "%ADD10P,2X6X0X0.5X9*%\n", "top.gtl")
    assert layer.unreconciled_counts[
        "extra_aperture_parameters"] == 1
    assert _macro_aperture_bounds_mm(
        "6,0,0,2,0.2,0.2,3", "", 1.0) == (-1.0, -1.0, 1.0, 1.0)


def test_tr_sr_polarity_restore_and_malformed_lp():
    # Round TR：%SR 块内 %LPC 未配 %LPD 此前极性
    # 泄漏、块后 dark flash 全被当 clear 吞；畸形
    # %LP 形态（空格/小写）此前静默忽略零披露。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n"
            "G04 Pad Start*\n")
    layer = parse_gerber(
        base + "%SRX2Y1I10000000J0*%\n%LPC*%\nD10*\n"
        "X0Y0D03*\n%SR*%\nX20000000Y0D03*\nM02*\n",
        "top.gtl")
    assert layer.pad_endpoints == [(20.0, 0.0)], \
        layer.pad_endpoints
    assert layer.unreconciled_counts[
        "clear_primitives"] == 1, layer.unreconciled_counts
    # 开块前 clear、块内 dark：闭块恢复 clear。
    layer = parse_gerber(
        base + "%LPC*%\n%SRX2Y1I10000000J0*%\n%LPD*%\n"
        "D10*\nX0Y0D03*\n%SR*%\nX20000000Y0D03*\nM02*\n",
        "top.gtl")
    assert layer.pad_endpoints == [
        (0.0, 0.0), (10.0, 0.0)], layer.pad_endpoints
    for variant in ("%LP C*%", "%lpc*%", "%LPX*%"):
        layer = parse_gerber(
            base + "D10*\nX0Y0D03*\n" + variant
            + "\nX10000000Y0D03*\nM02*\n", "top.gtl")
        assert layer.unreconciled_counts == {
            "malformed_polarity_commands": 1}, \
            (variant, layer.unreconciled_counts)
    # 规范形态不计数；SR 畸形参数披露口径不变。
    layer = parse_gerber(
        base + "%SRX0Y1I10000000J0*%\nD10*\nX0Y0D03*\n"
        "%SR*%\nM02*\n", "top.gtl")
    assert layer.unreconciled_counts[
        "step_repeat_malformed_blocks"] == 1


def test_tr_tq_residuals_arc_clear_bbox_extra_middle():
    # Round TR（TQ 交叉残留）：G02/G03 route 弧段
    # 采样对账（此前按弦：源孔落弧上双假、落弦上
    # 假匹配）；clear flash 中心不进 bbox；extra
    # 参数只剥尾部空段、中间空段计数。
    from geotruth.check4 import _top_layer_summary
    for replacement, clean in (
            ("G00X2.58Y-7.199\nG02X7.58Y-7.199I2.5J0", True),
            ("G00X2.58Y-4.699\nG02X7.58Y-4.699I2.5J0", False)):
        pack = _pack_copy()
        try:
            for member in ("Drill_PTH_Through.DRL",
                           "Drill_PTH_Through_Via.DRL"):
                _rewrite_zip_member(
                    pack, member,
                    lambda text, r=replacement: text.replace(
                        "X5.08Y-4.699", r))
            result = check_production(pack, PCB)
            kinds = {f["kind"] for f in result["findings"]}
            if clean:
                assert result["findings"] == [], \
                    result["findings"]
            else:
                assert "DRILL_HOLE_MISSING" in kinds, kinds
                assert "DRILL_HOLE_EXTRA" in kinds, kinds
        finally:
            shutil.rmtree(pack.parent, ignore_errors=True)
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n"
            "G04 Pad Start*\n")
    layer = parse_gerber(
        base + "D10*\nX0Y0D03*\n%LPC*%\n"
        "X100000000Y0D03*\nM02*\n", "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0], _top_layer_summary(layer)
    layer = parse_gerber(base + "%ADD11R,2XX2X9*%\n", "top.gtl")
    assert layer.unreconciled_counts[
        "extra_aperture_parameters"] == 1, \
        layer.unreconciled_counts
    layer = parse_gerber(base + "%ADD11R,2X2X9X*%\n", "top.gtl")
    assert "extra_aperture_parameters" not in \
        layer.unreconciled_counts, layer.unreconciled_counts


def test_ts_sr_ab_aperture_selection_scope():
    # Round TS：%SR 内 Dnn 选光圈此前泄漏块后，
    # 未重选 flash 按块内光圈判（与 TR 极性泄漏
    # 同族）；%AB 模板内选择本不泄漏，一并 pin
    # 作用域组合。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n"
            "%ADD11C,2.0*%\n%ADD12C,3.0*%\n")
    layer = parse_gerber(
        base + "D10*\nX0Y0D03*\n%SRX2Y1I10.0J0*%\n"
        "D11*\nX5000000Y0D03*\n%SR*%\n"
        "X20000000Y0D03*\nM02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        10, 11, 10], layer.flash_operations
    # 嵌套 SR：内层闭合恢复外层块内选择，外层
    # 闭合恢复块前选择；畸形块同一 pop 路径恢复；
    # 孤立闭块不恢复任何状态。
    layer = parse_gerber(
        base + "D10*\n%SRX1Y1I0J0*%\nD11*\nX0Y0D03*\n"
        "%SRX1Y1I0J0*%\nD12*\nX5000000Y0D03*\n%SR*%\n"
        "X10000000Y0D03*\n%SR*%\nX20000000Y0D03*\n"
        "M02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        11, 12, 11, 10], layer.flash_operations
    layer = parse_gerber(
        base + "D10*\n%SRX0Y1I0J0*%\nD11*\nX0Y0D03*\n"
        "%SR*%\nX20000000Y0D03*\nM02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        11, 10], layer.flash_operations
    layer = parse_gerber(
        base + "D10*\n%SR*%\nX0Y0D03*\nM02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        10], layer.flash_operations
    # %AB 模板内选择不泄漏主层；AB 定义在 SR 内
    # 时块后 flash 用恢复的块前光圈，模板随后
    # 显式 D20 flash 展开几何不变。
    layer = parse_gerber(
        base + "%ABD20*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\nD20*\nX10000000Y0D03*\n"
        "X20000000Y0D03*\nM02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        10, 20, 20], layer.flash_operations
    layer = parse_gerber(
        base + "D10*\n%SRX1Y1I0J0*%\n%ABD20*%\n"
        "D11*\nX0Y0D03*\n%AB*%\n%SR*%\nX0Y0D03*\n"
        "D20*\nX10000000Y0D03*\nM02*\n", "top.gtl")
    assert [op[1] for op in layer.flash_operations] == [
        10, 20], layer.flash_operations
    assert layer.aperture_geometry_bbox_points == (
        (9.0, -1.0), (9.0, 1.0), (11.0, -1.0),
        (11.0, 1.0)), layer.aperture_geometry_bbox_points
    # SR 在 %AB 模板内：模板内 SR 闭合恢复模板
    # 块前选择（x=10 处 D10 半径 0.5，bbox 右界
    # 10.5 而非泄漏 D11 的 11.5）。
    layer = parse_gerber(
        base + "%ABD20*%\nD10*\nX0Y0D03*\n"
        "%SRX1Y1I0J0*%\nD11*\nX5000000Y0D03*\n%SR*%\n"
        "X10000000Y0D03*\n%AB*%\nD20*\nX0Y0D03*\n"
        "M02*\n", "top.gtl")
    assert layer.aperture_geometry_bbox_points == (
        (-0.5, -1.0), (-0.5, 1.0), (10.5, -1.0),
        (10.5, 1.0)), layer.aperture_geometry_bbox_points


def test_tt_sr_modal_scope_and_segment_via_clear():
    # Round TT：%SR 内 G02/G03 插补与 G74/G75 象限
    # 此前泄漏出块（块后直线变弧/块前弧被吞/象限
    # 污染）；%AB 模板内 modal 本不泄漏，同 pin。
    # TR 残留：segment_to 覆写时清 segment_via，
    # 弧后直段不再挂旧弧采样。
    base = "%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n"
    layer = parse_gerber(
        base + "D10*\nG01*\nX0Y0D02*\nX10000000Y0D01*\n"
        "%SRX1Y1I0J0*%\nG02*\nX20000000Y0D02*\n"
        "X30000000Y0I5000000J0D01*\n%SR*%\n"
        "X40000000Y0D02*\nX50000000Y0D01*\nM02*\n", "top.gtl")
    assert [op[4] for op in layer.draw_operations] == \
        [False, True, False], layer.draw_operations
    layer = parse_gerber(
        base + "D10*\nG02*\n%SRX1Y1I0J0*%\nG01*\n"
        "X0Y0D02*\nX10000000Y0D01*\n%SR*%\n"
        "X20000000Y0D02*\nX30000000Y0I5000000J0D01*\nM02*\n",
        "top.gtl")
    assert [op[4] for op in layer.draw_operations] == \
        [False, True], layer.draw_operations
    layer = parse_gerber(
        base + "D10*\nG75*\n%SRX1Y1I0J0*%\nG74*\n"
        "X0Y0D02*\nX10000000Y0I5000000J0D01*\n%SR*%\n"
        "G02*\nX20000000Y0D02*\nX20000000Y0I5000000J0D01*\n"
        "M02*\n", "top.gtl")
    assert [(op[4], op[7]) for op in layer.draw_operations] == \
        [(False, None), (True, False)], layer.draw_operations
    layer = parse_gerber(
        base + "G01*\n%ABD20*%\nD10*\nG02*\nX0Y0D02*\n"
        "X10000000Y0I5000000J0D01*\n%AB*%\n"
        "X20000000Y0D02*\nX30000000Y0D01*\nM02*\n", "top.gtl")
    assert [op[4] for op in layer.draw_operations] == [False], \
        layer.draw_operations
    points = _parse_drill_text(
        "M48\nMETRIC,TZ,000.000\nT1C0.800\n%\nG90\nG05\nT1\n"
        "G00X0Y0\nG02X5Y0I2.5J0\nG01X10Y0\nM30\n", "t.drl")
    by_xy = {(p.x, p.y): p for p in points}
    assert by_xy[(5.0, 0.0)].segment_to == (10.0, 0.0)
    assert by_xy[(5.0, 0.0)].segment_via == (), points
    assert by_xy[(0.0, 0.0)].segment_via, points

def test_tu_region_modal_polarity_scope():
    # Round TU：region 语句内 %LP/Dnn 此前照常生效
    # ——dark region 内 %LPC 截断环集且极性泄漏
    # region 后 flash、Dnn 选择泄漏判尺寸；嵌套
    # G36 静默放弃旧环、孤立 G37 静默、同行多块
    # G36*..*G37* 环点成单点环且永不收尾。现
    # region 内 LP/Dnn 计数不应用（极性以 G36 时
    # 为准）、嵌套旧环按 unclosed 入列、孤立
    # G37 计数、同行块拆行与分行等价。插补 modal
    # 在 region 内合法且跨 region 保持（modal 语
    # 义），pin 锁定不误伤。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n"
            "%ADD11C,2.0*%\n")
    square = ("X0Y0D02*\nX10000000Y0D01*\n"
              "X10000000Y10000000D01*\nX0Y10000000D01*\n"
              "X0Y0D01*\n")
    layer = parse_gerber(
        base + "G36*\n" + square + "%LPC*%\n"
        "X20000000Y0D02*\nX30000000Y0D01*\nG37*\n"
        "D10*\nX40000000Y0D03*\nM02*\n", "top.gtl")
    assert len(layer.regions) == 1
    assert len(layer.regions[0].rings) == 2, layer.regions
    assert layer.flash_operations == (
        ((40.0, 0.0), 10, False),), layer.flash_operations
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # clear region 内 %LPD 同样不应用，region 后
    # 极性仍为 clear（G36 时口径）。
    layer = parse_gerber(
        base + "%LPC*%\nG36*\n" + square + "%LPD*%\n"
        "G37*\nD10*\nX40000000Y0D03*\nM02*\n", "top.gtl")
    assert len(layer.clear_regions) == 1
    assert layer.flash_operations[0][2] is True
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # region 内 Dnn 选择不泄漏。
    layer = parse_gerber(
        base + "D10*\nG36*\n" + square + "D11*\nG37*\n"
        "X40000000Y0D03*\nM02*\n", "top.gtl")
    assert layer.flash_operations == (
        ((40.0, 0.0), 10, False),), layer.flash_operations
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # 嵌套 G36：旧环 unclosed 入列不消失。
    layer = parse_gerber(
        base + "G36*\n" + square + "G36*\n"
        "X20000000Y0D02*\nX30000000Y0D01*\n"
        "X30000000Y10000000D01*\nX20000000Y0D01*\n"
        "G37*\nM02*\n", "top.gtl")
    assert layer.region_count == 2
    assert [region.unclosed for region in layer.regions] == \
        [True, False], layer.regions
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # 孤立 G37 计数披露。
    layer = parse_gerber(
        base + "G37*\nD10*\nX0Y0D03*\nM02*\n", "top.gtl")
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # 同行多块与分行等价。
    layer = parse_gerber(
        base + "G36*X0Y0D02*X10000000Y0D01*"
        "X10000000Y10000000D01*X0Y0D01*G37*\n"
        "D10*\nX40000000Y0D03*\nM02*\n", "top.gtl")
    assert len(layer.regions) == 1
    assert layer.regions[0].unclosed is False
    assert layer.regions[0].rings == (
        ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0),
         (0.0, 0.0)),), layer.regions
    assert "malformed_region_commands" not in \
        layer.unreconciled_counts
    # 插补 modal 合法跨 region 保持。
    layer = parse_gerber(
        base + "D10*\nG01*\nG36*\nX0Y0D02*\n"
        "G02X10000000Y0I5000000J0D01*\nX0Y0D01*\nG37*\n"
        "X20000000Y0D02*\nX30000000Y0D01*\nM02*\n",
        "top.gtl")
    assert [op[4] for op in layer.draw_operations] == [True]
    assert layer.regions[0].arc is True



def test_tv_sr_region_crossing_derived_objects():
    # Round TV：%SR 与 G36/G37 交叉作用域。跨边界
    # region 环集此前计未展开，但环点仍经 via 点/
    # drawn 段/pad 端点三通道随 SR 复制成幻影实例
    # （可假绿匹配源 via/焊盘）；完全位于块内的
    # region 派生对象照常展开。region 内 D03 flash
    # 此前照常入 flash 对账，现与 LP/Dnn 同口径
    # 计数不入账。嵌套 G36 放弃的跨界旧 region
    # 不牵连块内新 region 展开。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1.0*%\n")
    square = ("X0Y0D02*\nX10000000Y0D01*\n"
              "X10000000Y10000000D01*\nX0Y10000000D01*\n"
              "X0Y0D01*\n")
    sr_open = "%SRX2Y1I20000000J0*%\n"
    # track 区段：开在块内、闭在块外与开在块外、
    # 闭在块内，drawn region 段均不复制。
    for text in (
            sr_open + "G36*\n" + square + "%SR*%\nG37*\n",
            "G36*\n" + square + sr_open + "G37*\n%SR*%\n"):
        layer = parse_gerber(
            base + "G04 Track Start*\nD10*\n" + text
            + "M02*\n", "top.gtl")
        assert layer.step_repeat_unexpanded_region_count == 1
        assert layer.step_repeat_expanded_region_count == 0
        assert layer.step_repeat_expanded_track_segment_count == 0
        assert len(layer.drawn_track_segments) == 4, \
            layer.drawn_track_segments
    # via 区段跨界：环点不复制成幻影 via。
    layer = parse_gerber(
        base + "G04 Via Start*\nD10*\n" + sr_open
        + "G36*\n" + square + "%SR*%\nG37*\nM02*\n",
        "top.gtl")
    assert layer.step_repeat_expanded_via_point_count == 0
    assert len(layer.via_points) == 5, layer.via_points
    # pad 区段 SR 在 region 内、环点分居块内外：
    # 块内环点 stroke 端点不复制。
    half1 = "X0Y0D02*\nX10000000Y0D01*\nX10000000Y10000000D01*\n"
    half2 = "X0Y10000000D01*\nX0Y0D01*\n"
    layer = parse_gerber(
        base + "G04 Pad Start*\nD10*\nG36*\n" + half1
        + sr_open + half2 + "%SR*%\nG37*\nM02*\n",
        "top.gtl")
    assert layer.step_repeat_unexpanded_region_count == 1
    assert layer.step_repeat_expanded_endpoints == (), \
        layer.step_repeat_expanded_endpoints
    # 完全位于块内的 region：环集与 drawn 段照常
    # 展开，口径不变。
    layer = parse_gerber(
        base + "G04 Track Start*\nD10*\n" + sr_open
        + "G36*\n" + square + "G37*\n%SR*%\nM02*\n",
        "top.gtl")
    assert layer.step_repeat_expanded_region_count == 1
    assert layer.step_repeat_expanded_track_segment_count == 4
    assert len(layer.regions) == 2
    # 嵌套 G36 在块内放弃跨界旧 region：旧环计
    # 未展开，新 region 照常展开不牵连。
    layer = parse_gerber(
        base + "G04 Track Start*\nD10*\nG36*\n" + square
        + sr_open + "G36*\n" + square + "G37*\n%SR*%\n"
        "M02*\n", "top.gtl")
    assert layer.step_repeat_unexpanded_region_count == 1
    assert layer.step_repeat_expanded_region_count == 1
    assert layer.step_repeat_expanded_track_segment_count == 4
    # region 内 D03 flash 计数不入账；region 后
    # flash 照常。
    layer = parse_gerber(
        base + "D10*\nG36*\n" + square
        + "X5000000Y5000000D03*\nG37*\n"
        "X40000000Y0D03*\nM02*\n", "top.gtl")
    assert layer.flash_operations == (
        ((40.0, 0.0), 10, False),), layer.flash_operations
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 1
    # SR 内 region 内 LP/Dnn 计数口径不变，极性/
    # 光圈不泄漏块后（TR/TS/TU 组合 pin）。
    layer = parse_gerber(
        base + "%ADD11C,2.0*%\nD10*\n" + sr_open
        + "G36*\n" + square + "%LPC*%\nD11*\nG37*\n"
        "%SR*%\nX40000000Y0D03*\nM02*\n", "top.gtl")
    assert layer.flash_operations == (
        ((40.0, 0.0), 10, False),), layer.flash_operations
    assert layer.unreconciled_counts[
        "malformed_region_commands"] == 2
    assert layer.step_repeat_expanded_region_count == 1


def test_tw_ab_sr_nested_modal_scope_and_tv_residual():
    # Round TW：%AB 块光圈 × %SR 嵌套实例 modal
    # 作用域。模板内 SR 多实例此前整块降级
    # unknown（flash/draw/region 几何全丢），现
    # 模板体解析展开 flash/draw 操作、region 环
    # 集照常展开，bounds 含全部实例；块外操作不
    # 幻影复制。SR 内 Dnn/G02 modal 不泄漏到块
    # 后模板操作。主层 SR 内 FS/MO 此前泄漏块
    # 后（坐标 10 倍/25.4 倍错位），现闭块恢复。
    # TV 交叉残留：SR 内嵌套 G36 放弃旧 region、
    # 闭块新 region 仍跨界时，旧 region 派生段/
    # 环此前幻影展开，现按块内放弃 id 集合过滤。
    from geotruth.check4 import _top_layer_summary
    base = ("%FSLAX46Y46*%\n%MOMM*%\n"
            "G04 Pad Start*\n")

    def summary(text):
        layer = parse_gerber(base + text, "top.gtl")
        return layer, _top_layer_summary(layer)

    # 模板内 SR flash/draw/region 多实例展开。
    layer, got = summary(
        "%ABD10*%\n%ADD11R,2X2*%\n"
        "%SRX2Y1I20000000J0*%\nD11*\nX0Y0D03*\n%SR*%\n"
        "%AB*%\nD10*\nX0Y0D03*\n")
    assert _aperture_size_mm(layer, 10) == ((22.0, 2.0), "")
    assert got["bbox_mm"] == [-1.0, -1.0, 21.0, 1.0], got
    layer, got = summary(
        "%ADD11C,1*%\n%ABD10*%\n"
        "%SRX2Y1I20000000J0*%\nD11*\nX0Y0D02*\n"
        "X10000000Y0D01*\n%SR*%\n%AB*%\nD10*\nX0Y0D03*\n")
    assert _aperture_size_mm(layer, 10) == ((31.0, 1.0), "")
    layer, got = summary(
        "%ABD10*%\n%SRX2Y1I20000000J0*%\nG36*\n"
        "X0Y0D02*\nX10000000Y0D01*\nX10000000Y10000000D01*\n"
        "X0Y10000000D01*\nG37*\n%SR*%\n%AB*%\n"
        "D10*\nX0Y0D03*\n")
    assert _aperture_size_mm(layer, 10) == ((30.0, 10.0), "")
    # SR 外模板操作不复制：块外 x=0、块内 x=10
    # 两实例至 x=30，bounds 宽 32 非 52。
    layer, got = summary(
        "%ABD10*%\n%ADD11R,2X2*%\nD11*\nX0Y0D03*\n"
        "%SRX2Y1I20000000J0*%\nX10000000Y0D03*\n%SR*%\n"
        "%AB*%\nD10*\nX0Y0D03*\n")
    assert _aperture_size_mm(layer, 10) == ((32.0, 2.0), "")
    # SR 内 D12 选择不泄漏：块后 flash 按块前
    # D11（2x2）判，右界 41 非 42。
    layer, got = summary(
        "%ABD10*%\n%ADD11R,2X2*%\n%ADD12R,4X4*%\nD11*\n"
        "%SRX2Y1I20000000J0*%\nD12*\nX0Y0D03*\n%SR*%\n"
        "X40000000Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n")
    assert got["bbox_mm"] == [-2.0, -2.0, 41.0, 2.0], got
    # SR 内 G02 不泄漏：块后直线段按直线入
    # bounds（弧采样不冒充）。
    layer, got = summary(
        "%ADD11C,1*%\n%ABD10*%\nD11*\n"
        "%SRX1Y1I0J0*%\nG02*\nX0Y0D02*\n"
        "X10000000Y0I5000000J0D01*\n%SR*%\n"
        "X10000000Y0D02*\nX20000000Y10000000D01*\n"
        "%AB*%\nD10*\nX0Y0D03*\n")
    assert _aperture_size_mm(layer, 10) == ((21.0, 11.0), "")
    # 主层 SR 内 FS/MO 闭块恢复：块后坐标按开
    # 块时 6 位小数/mm 解码（0.1/1.0），块内
    # 定义光圈单位快照不变。
    layer, got = summary(
        "%SRX2Y1I20000000J0*%\n%FSLAX25Y25*%\n"
        "%ADD10R,2X2*%\nD10*\nX100000Y0D03*\n%SR*%\n"
        "X100000Y0D03*\n")
    assert got["bbox_mm"][0] == 0.1, got
    layer, got = summary(
        "%SRX2Y1I20000000J0*%\n%MOIN*%\n"
        "%ADD10R,2X2*%\nD10*\nX1000000Y0D03*\n%SR*%\n"
        "X1000000Y0D03*\n")
    assert got["bbox_mm"][0] == 1.0, got
    assert _aperture_size_mm(layer, 10) == ((50.8, 50.8), "")
    # TV 残留组合：SR 内 G36#1 被嵌套 G36#2 放
    # 弃、闭块 #2 仍跨界——#1 派生段与环集均
    # 不展开；#2 在块内闭合时照常展开、#1 仍
    # 过滤。
    track_base = ("%FSLAX46Y46*%\n%MOMM*%\n"
                  "%ADD10C,1.0*%\nG04 Track Start*\nD10*\n")
    square = ("X0Y0D02*\nX10000000Y0D01*\n"
              "X10000000Y10000000D01*\nX0Y10000000D01*\n"
              "X0Y0D01*\n")
    sr_open = "%SRX2Y1I20000000J0*%\n"
    layer = parse_gerber(
        track_base + sr_open + "G36*\n" + square
        + "G36*\n" + square + "%SR*%\nG37*\nM02*\n",
        "top.gtl")
    assert len(layer.drawn_track_segments) == 8, \
        layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 0
    assert layer.step_repeat_expanded_region_count == 0
    assert layer.step_repeat_unexpanded_region_count == 2
    layer = parse_gerber(
        track_base + sr_open + "G36*\n" + square
        + "G36*\n" + square + "G37*\n%SR*%\nM02*\n",
        "top.gtl")
    assert len(layer.drawn_track_segments) == 12, \
        layer.drawn_track_segments
    assert layer.step_repeat_expanded_track_segment_count == 4
    assert layer.step_repeat_expanded_region_count == 1
    assert layer.step_repeat_unexpanded_region_count == 1



def test_tx_ab_sr_region_crossing_and_boundary_draw():
    # Round TX：%AB 模板内 %SR x G36/G37 跨界组合
    # bounds 降级复核 + 跨 SR 边界 draw。region 跨
    # 界（开在块外闭在块内/反之/横跨整块/嵌套放
    # 弃）模板 bounds 一律降级 unknown 不猜实例几
    # 何，完全块内照常展开（TW pin 不变），单实例
    # 跨界基础几何即全集照常判。跨界 draw 此前随
    # 边界重置 modal 点整段静默消失（主层无段无披
    # 露、模板无几何降级），现基础段记录、实例不
    # 展开计 step_repeat_unexpanded_draws，模板
    # bounds 见未展开降级、单实例照常判。
    from geotruth.check4 import _top_layer_summary
    base = ("%FSLAX46Y46*%\n%MOMM*%\n"
            "G04 Pad Start*\n")
    square = ("X0Y0D02*\nX10000000Y0D01*\n"
              "X10000000Y10000000D01*\n"
              "X0Y10000000D01*\nX0Y0D01*\n")
    sr = "%SRX2Y1I20000000J0*%\n"

    def template(body):
        layer = parse_gerber(
            base + "%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        return layer, _aperture_size_mm(layer, 10)

    # region 跨界四形态降级，块内展开不变。
    for body in (
            "G36*\n" + square + sr + "G37*\n%SR*%\n",
            sr + "G36*\n" + square + "%SR*%\nG37*\n",
            "G36*\n" + square + sr + "%SR*%\nG37*\n",
            sr + "G36*\n" + square + "G36*\n" + square
            + "G37*\n%SR*%\n"):
        _layer, size = template(body)
        assert size == (None, "unknown_aperture_shape"), size
    _layer, size = template(
        sr + "G36*\n" + square + "G37*\n%SR*%\n")
    assert size == ((30.0, 10.0), ""), size
    _layer, size = template(
        "%SRX1Y1I0J0*%\nG36*\n" + square
        + "%SR*%\nG37*\n")
    assert size == ((10.0, 10.0), ""), size
    # 跨界 draw 模板：多实例降级且计数披露，单
    # 实例照常判 bounds。
    draw_body = ("%ADD11C,1*%\nD11*\nX0Y0D02*\n"
                 + sr + "X10000000Y0D01*\n%SR*%\n"
                 "X10000000Y10000000D01*\n")
    layer, size = template(draw_body)
    assert size == (None, "unknown_aperture_shape"), size
    _layer, size = template(draw_body.replace(
        "%SRX2Y1I20000000J0*%", "%SRX1Y1I0J0*%"))
    assert size == ((11.0, 11.0), ""), size
    # 主层跨界 draw：基础段记录不展开、计数披露；
    # 块内完整 draw 照常展开不计。
    track_base = ("%FSLAX46Y46*%\n%MOMM*%\n"
                  "%ADD11C,1*%\nG04 Track Start*\nD11*\n")
    layer = parse_gerber(
        track_base + "X0Y0D02*\n" + sr
        + "X10000000Y0D01*\n%SR*%\n"
        "X10000000Y10000000D01*\n", "top.gtl")
    assert [(seg.start, seg.end)
            for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (10.0, 0.0)),
        ((10.0, 0.0), (10.0, 10.0))], \
        layer.drawn_track_segments
    assert layer.step_repeat_unexpanded_draw_count == 2
    assert _top_layer_summary(layer)[
        "unreconciled_counts"][
            "step_repeat_unexpanded_draws"] == 2
    layer = parse_gerber(
        track_base + sr + "X0Y0D02*\n%SR*%\n"
        "X10000000Y0D01*\n", "top.gtl")
    assert [(seg.start, seg.end)
            for seg in layer.drawn_track_segments] == [
        ((0.0, 0.0), (10.0, 0.0))]
    assert layer.step_repeat_unexpanded_draw_count == 1
    layer = parse_gerber(
        track_base + sr + "X0Y0D02*\n"
        "X10000000Y0D01*\n%SR*%\n", "top.gtl")
    assert len(layer.drawn_track_segments) == 2
    assert layer.step_repeat_unexpanded_draw_count == 0
    # 模板 SR clear 操作展开复核（TW 交叉残留）：
    # clear flash/draw 在 SR 内或块外均使模板
    # bounds 降级不猜挖空几何，dark 对照照常展开；
    # 主层 SR 内 clear 计未展开披露。
    for body in (
            "%ADD11R,2X2*%\nD11*\n" + sr
            + "X0Y0D03*\n%LPC*%\nX5000000Y0D03*\n"
              "%LPD*%\n%SR*%\n",
            "%ADD11C,1*%\nD11*\n" + sr
            + "X0Y0D02*\nX10000000Y0D01*\n%LPC*%\n"
              "X0Y5000000D02*\nX10000000Y5000000D01*\n"
              "%LPD*%\n%SR*%\n",
            "%ADD11R,2X2*%\nD11*\n" + sr
            + "X0Y0D03*\n%SR*%\n%LPC*%\n"
              "X5000000Y0D03*\n%LPD*%\n"):
        _layer, size = template(body)
        assert size == (None, "unknown_aperture_shape"), size
    _layer, size = template(
        "%ADD11R,2X2*%\nD11*\n" + sr
        + "X0Y0D03*\n%SR*%\n")
    assert size == ((22.0, 2.0), ""), size
    layer = parse_gerber(
        base + "%ADD11R,2X2*%\nD11*\n" + sr
        + "X0Y0D03*\n%LPC*%\nX5000000Y0D03*\n"
          "%LPD*%\n%SR*%\n", "top.gtl")
    assert layer.step_repeat_unexpanded_clear_primitive_count == 1

def test_ty_sr_boundary_pad_via_stroke_crossing():
    # Round TY：%SR 边界 pad/via stroke 跨界展开。
    # 跨界 draw 段 TX 已不展开，但 stroke 被边界
    # flush 切分后块内部分端点/via 点此前仍展开
    # 成幻影实例（假绿匹配源焊盘/过孔）。现跨入
    # 子段下标过滤、块内子段跨出撤回已展开实例，
    # 基础点照常入账、未展开缺口计
    # step_repeat_unexpanded_draws；完整子段与
    # D03 flash 照常展开，单实例基础集即全集。
    sr = "%SRX2Y1I20000000J0*%\n"
    for section in ("Pad", "Via"):
        base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
                f"G04 {section} Start*\nD11*\n")
        # 跨入 + 跨出：无幻影实例，基础点齐全。
        layer = parse_gerber(
            base + "X0Y0D02*\n" + sr
            + "X10000000Y0D01*\n%SR*%\n"
              "X10000000Y10000000D01*\n", "top.gtl")
        assert layer.step_repeat_expanded_endpoints == ()
        assert layer.step_repeat_expanded_via_point_count == 0
        assert layer.step_repeat_unexpanded_draw_count == 2
        if section == "Pad":
            assert layer.pad_endpoints == [
                (0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        else:
            assert layer.via_points == (
                (0.0, 0.0), (10.0, 0.0), (10.0, 10.0))
        # 块内 stroke 跨出：展开撤回。
        layer = parse_gerber(
            base + sr + "X0Y0D02*\nX10000000Y0D01*\n"
            "%SR*%\nX10000000Y10000000D01*\n", "top.gtl")
        assert layer.step_repeat_expanded_endpoints == ()
        assert layer.step_repeat_expanded_via_point_count == 0
        assert layer.step_repeat_unexpanded_draw_count == 1
        # D02 在块内、D01 在块外：同撤回。
        layer = parse_gerber(
            base + sr + "X0Y0D02*\n%SR*%\n"
            "X10000000Y0D01*\n", "top.gtl")
        assert layer.step_repeat_expanded_endpoints == ()
        assert layer.step_repeat_expanded_via_point_count == 0
        # 完整块内 stroke 照常展开；闭块后 D02 新
        # stroke 不撤回。
        layer = parse_gerber(
            base + sr + "X0Y0D02*\nX10000000Y0D01*\n"
            "%SR*%\nX0Y10000000D02*\n"
            "X10000000Y10000000D01*\n", "top.gtl")
        assert layer.step_repeat_unexpanded_draw_count == 0
        if section == "Pad":
            assert layer.step_repeat_expanded_endpoints == (
                (20.0, 0.0), (30.0, 0.0))
        else:
            assert layer.step_repeat_expanded_via_point_count == 2
        # 单实例跨界：基础集即全集、不计数。
        layer = parse_gerber(
            base + "X0Y0D02*\n%SRX1Y1I0J0*%\n"
            "X10000000Y0D01*\n%SR*%\n"
            "X10000000Y10000000D01*\n", "top.gtl")
        assert layer.step_repeat_unexpanded_draw_count == 0
        if section == "Pad":
            assert layer.pad_endpoints == [
                (0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
    # via 子段独立：跨入子段后完整子段照常展开；
    # 两完整子段第二段跨出只撤第二段。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
            "G04 Via Start*\nD11*\n")
    layer = parse_gerber(
        base + "X0Y0D02*\n" + sr + "X10000000Y0D01*\n"
        "X0Y5000000D02*\nX10000000Y5000000D01*\n%SR*%\n",
        "top.gtl")
    assert layer.via_points == (
        (0.0, 0.0), (10.0, 0.0), (0.0, 5.0), (10.0, 5.0),
        (20.0, 5.0), (30.0, 5.0)), layer.via_points
    layer = parse_gerber(
        base + sr + "X0Y0D02*\nX5000000Y0D01*\n"
        "X0Y5000000D02*\nX10000000Y5000000D01*\n%SR*%\n"
        "X10000000Y10000000D01*\n", "top.gtl")
    assert layer.via_points == (
        (0.0, 0.0), (5.0, 0.0), (0.0, 5.0), (10.0, 5.0),
        (20.0, 0.0), (25.0, 0.0), (10.0, 10.0)), \
        layer.via_points
    assert layer.step_repeat_expanded_via_point_count == 2
    # 连续边界（闭块紧接开块）续画仍跨界判。
    base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
            "G04 Pad Start*\nD11*\n")
    layer = parse_gerber(
        base + sr + "X0Y0D02*\nX10000000Y0D01*\n%SR*%\n"
        + sr + "X10000000Y10000000D01*\n%SR*%\n", "top.gtl")
    assert layer.step_repeat_expanded_endpoints == ()
    assert layer.pad_endpoints == [
        (0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
    # D03 flash 完整图元照常展开。
    layer = parse_gerber(
        base + sr + "X5000000Y5000000D03*\n%SR*%\n",
        "top.gtl")
    assert layer.step_repeat_expanded_endpoints == (
        (25.0, 5.0),)


def test_tz_ab_sr_region_stroke_bounds_malformed():
    # Round TZ：%SR 边界 region/pad stroke 与 %AB
    # 模板 bounds 跨界组合。模板内畸形极性/region
    # 命令此前只计数不应用，bounds 却照常判尺寸：
    # SR 块内 region 内 D03 flash 被丢弃时 bounds
    # 系统性偏小、畸形 %LP 后 flash 按 dark 入
    # bounds，极性/图元去向不可判。现两计数同入
    # bounds 降级清单整块 unknown；干净 SR 模板
    # 与跨界 region/draw 既有口径不变（TX/TY）。
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I10000000J0*%\n"
    square = ("X0Y0D02*\nX5000000Y0D01*\n"
              "X5000000Y5000000D01*\n"
              "X0Y5000000D01*\nX0Y0D01*\n")

    def template(body):
        layer = parse_gerber(
            base + "%ADD11C,1*%\n%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        return _aperture_size_mm(layer, 10)

    for body in (
            # SR 内 region 内 D03：flash 丢弃不猜。
            "D11*\n" + sr + "G36*\n" + square
            + "X20000000Y20000000D03*\nG37*\n%SR*%\n",
            # SR 内 region 内 %LP：极性不应用不猜。
            "D11*\n" + sr + "G36*\n" + square
            + "%LPC*%\nG37*\n%SR*%\n",
            # SR 内畸形 %LP：flash 极性不可判。
            "D11*\n" + sr + "%LP C*%\nX0Y0D03*\n%SR*%\n",
            # SR 外畸形 %LP 同降级。
            "D11*\n%LP C*%\n" + sr + "X0Y0D03*\n%SR*%\n"):
        size = template(body)
        assert size == (None, "unknown_aperture_shape"), size
    # 干净对照：SR 内 region/flash 照常展开判尺寸。
    size = template(
        "D11*\n" + sr + "G36*\n" + square + "G37*\n%SR*%\n")
    assert size == ((15.0, 5.0), ""), size
    size = template("D11*\n" + sr + "X0Y0D03*\n%SR*%\n")
    assert size == ((11.0, 1.0), ""), size
    # TY 交叉残留：展开 via 点入账同步 region
    # id。此前展开点只入 via_points、region id
    # 序列失同步，第二 SR 块 via 点整段不展开；
    # 撤回删除同同步。双块展开与撤回后第二块
    # 展开均齐全。
    via_base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
                "G04 Via Start*\nD11*\n")
    sr20 = "%SRX2Y1I20000000J0*%\n"
    layer = parse_gerber(
        via_base + sr20 + "X0Y0D02*\nX10000000Y0D01*\n"
        "%SR*%\n" + sr20
        + "X0Y10000000D02*\nX10000000Y10000000D01*\n"
          "%SR*%\n", "top.gtl")
    assert layer.via_points == (
        (0.0, 0.0), (10.0, 0.0), (20.0, 0.0), (30.0, 0.0),
        (0.0, 10.0), (10.0, 10.0), (20.0, 10.0),
        (30.0, 10.0)), layer.via_points
    assert layer.step_repeat_expanded_via_point_count == 4
    layer = parse_gerber(
        via_base + sr20 + "X0Y0D02*\nX10000000Y0D01*\n"
        "%SR*%\nX10000000Y10000000D01*\n"
        + sr20 + "X0Y20000000D02*\n"
          "X10000000Y20000000D01*\n%SR*%\n", "top.gtl")
    assert (20.0, 20.0) in layer.via_points, layer.via_points
    assert (30.0, 20.0) in layer.via_points, layer.via_points
    assert layer.step_repeat_expanded_via_point_count == 2


def test_ua_add_redefinition_bounds_cache_scope():
    # Round UA：%ADD 重定义 × %SR/%AB 作用域
    # bounds 缓存失效。此前缓存只按自身编号失效：
    # %AB 模板引用父层光圈，flash 模板后重定义被
    # 引用光圈、再 flash 仍按旧尺寸判 bbox/尺寸；
    # 引用未定义宏先 flash 缓存降级、其后 %AM 定
    # 义再 flash 仍降级。现任一 ADD/ABD/AM 定义
    # 注册全清缓存。定义本身全局作用域（SR 内
    # ADD 闭块后保留，与 TS ABD 内 SR 口径一致），
    # modal 选择恢复不变，一并 pin。
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    layer = parse_gerber(
        base + "%ADD11R,2X2*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n"
        "%ADD11R,10X10*%\nD10*\nX100000000Y0D03*\n",
        "top.gtl")
    assert layer.aperture_geometry_bbox_points == (
        (-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0),
        (1.0, 1.0), (95.0, -5.0), (95.0, 5.0),
        (105.0, -5.0), (105.0, 5.0)), \
        layer.aperture_geometry_bbox_points
    assert _aperture_size_mm(layer, 10) == ((10.0, 10.0), "")
    # SR 内重定义被引用光圈：块内第二次 flash 与
    # 闭块后 flash 均按新定义展开。
    layer = parse_gerber(
        base + "%ADD11R,2X2*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n"
        "%SRX1Y1I0J0*%\n%ADD11R,10X10*%\n"
        "X50000000Y0D03*\n%SR*%\nX100000000Y0D03*\n",
        "top.gtl")
    xs = sorted({p[0] for p in
                 layer.aperture_geometry_bbox_points})
    assert xs == [-1.0, 1.0, 45.0, 55.0, 95.0, 105.0], xs
    # 未定义宏先 flash，%AM 定义后同光圈 flash
    # 展开（单行与多行 AM 两形态）；首 flash 角
    # 点现按首定义回填（Round UN，此前整段缺失
    # 只剩第二 flash 角点，期望随口径更新）。
    for macro in ("%AMM1*1,1,2,0,0,0*%\n",
                  "%AMM1*\n1,1,2,0,0,0*%\n"):
        layer = parse_gerber(
            base + "%ADD11M1*%\nD11*\nX0Y0D03*\n"
            + macro + "X10000000Y0D03*\n", "top.gtl")
        assert layer.aperture_geometry_bbox_points == (
            (9.0, -1.0), (9.0, 1.0), (11.0, -1.0),
            (11.0, 1.0), (-1.0, -1.0), (-1.0, 1.0),
            (1.0, -1.0), (1.0, 1.0)), \
            layer.aperture_geometry_bbox_points
    # 宏重定义不回溯已快照光圈（TN 口径不变）。
    layer = parse_gerber(
        base + "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
        "%AMM1*1,1,10,0,0,0*%\nD11*\nX0Y0D03*\n",
        "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    # TZ 交叉残留：via region id 同步断言。双 SR
    # 块 via 展开在断言下照常齐全（TZ pin 形态
    # 复跑不触发断言）。
    via_base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
                "G04 Via Start*\nD11*\n")
    sr20 = "%SRX2Y1I20000000J0*%\n"
    layer = parse_gerber(
        via_base + sr20 + "X0Y0D02*\nX10000000Y0D01*\n"
        "%SR*%\n" + sr20
        + "X0Y10000000D02*\nX10000000Y10000000D01*\n"
          "%SR*%\n", "top.gtl")
    assert layer.step_repeat_expanded_via_point_count == 4
    assert len(layer.via_points) == 8, layer.via_points

def test_ub_macro_exposure_rotation_ab_bounds():
    # Round UB：宏图元曝光/旋转与 %AB bounds 组合。
    # 圆图元任意角旋转此前同矩形降级（%AB 模板引用
    # 整块 unknown）；零宽向量线、无环无十字莫尔、
    # 热焊盘间隙吞全铜的无铜图元此前幻影撑大
    # bounds。曝光关闭与矩形任意角仍降级不猜。
    import math as _math
    bounds = _macro_aperture_bounds_mm(
        "1,1,2,1,0,45", "", 1.0)
    assert bounds is not None
    center = _math.sqrt(0.5)
    assert all(abs(got - want) < 1e-9 for got, want in zip(
        bounds, (center - 1, center - 1,
                 center + 1, center + 1))), bounds
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\n"
        "%AMCirc*1,1,2,1,0,45*%\n%ABD10*%\n"
        "%ADD11Circ*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\nM02*\n", "ub.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")
    # 无铜图元不入 bounds；只有无铜图元则降级。
    assert _macro_aperture_bounds_mm(
        "21,1,2,2,0,0,0*2,1,0,-10,0,10,0,0",
        "", 1.0) == (-1.0, -1.0, 1.0, 1.0)
    assert _macro_aperture_bounds_mm(
        "6,0,0,2,0,0.1,0,0,0,0", "", 1.0) is None
    assert _macro_aperture_bounds_mm(
        "6,0,0,2,0,0.1,0,0.2,3,0",
        "", 1.0) == (-1.5, -1.5, 1.5, 1.5)
    assert _macro_aperture_bounds_mm(
        "7,0,0,2,1,5,0", "", 1.0) is None
    # 曝光关闭/畸形曝光、矩形任意角仍降级。
    assert _macro_aperture_bounds_mm(
        "1,0,2,0,0,45", "", 1.0) is None
    assert _macro_aperture_bounds_mm(
        "1,2,2,0,0,45", "", 1.0) is None
    assert _macro_aperture_bounds_mm(
        "21,1,2,1,0,0,45", "", 1.0) is None
    # UA 交叉残留：via 两序列同步检查改显式
    # raise（-O 不消失）；双 SR 块 via 展开 pin
    # 复跑不触发、展开计数不变。
    via_base = ("%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
                "G04 Via Start*\nD11*\n")
    sr20 = "%SRX2Y1I20000000J0*%\n"
    layer = parse_gerber(
        via_base + sr20 + "X0Y0D02*\nX10000000Y0D01*\n"
        "%SR*%\n" + sr20
        + "X0Y10000000D02*\nX10000000Y10000000D01*\n"
          "%SR*%\n", "ub.gtl")
    assert layer.step_repeat_expanded_via_point_count == 4
    assert len(layer.via_points) == 8, layer.via_points


def test_uc_macro_outline_degenerate_self_intersecting_ab():
    # Round UC：%AM 轮廓图元退化/自交与 %AB bounds
    # 组合。退化轮廓（共线/distinct 点 <3）无铜面
    # 积，此前与真图元混合幻影撑大 bounds（共线
    # ±5 + 2x1 矩形判 10x1）、%AB 模板引用线形
    # bounds 入 bbox；未闭合轮廓此前照常判尺寸。
    # 现退化跳过不入 bounds、未闭合整宏降级；自
    # 交 bowtie 两叶有铜包围盒精确、重复点/三角
    # 形照常判。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\n"

    def size(text):
        layer = parse_gerber(base + text, "top.gtl")
        return _aperture_size_mm(layer, 10)

    # 退化单独出现整宏无铜降级；混合只取真图元。
    assert size("%AMOUT*4,1,2,-1,0,1,0,-1,0,0*%\n"
                "%ADD10OUT*%\n") == (
        None, "unknown_aperture_shape")
    assert size("%AMMIX*4,1,2,-5,0,5,0,-5,0,0*"
                "21,1,2,1,0,0,0*%\n%ADD10MIX*%\n") == (
        (2.0, 1.0), "")
    # 未闭合（首尾不重合）整宏降级，混合亦然。
    assert size("%AMOUT*4,1,4,-1,-0.5,1,-0.5,1,0.5,"
                "-1,0.5,0,0,0*%\n%ADD10OUT*%\n") == (
        None, "unknown_aperture_shape")
    assert size("%AMMIX*4,1,4,-1,-0.5,1,-0.5,1,0.5,"
                "-1,0.5,0,0,0*21,1,2,1,0,0,0*%\n"
                "%ADD10MIX*%\n") == (
        None, "unknown_aperture_shape")
    # bowtie 自交/重复点/三角形包围盒精确照常判。
    assert size("%AMOUT*4,1,4,-1,-1,1,1,1,-1,-1,1,"
                "-1,-1,0*%\n%ADD10OUT*%\n") == (
        (2.0, 2.0), "")
    assert size("%AMOUT*4,1,5,-1,-0.5,1,-0.5,1,-0.5,"
                "1,0.5,-1,0.5,-1,-0.5,0*%\n"
                "%ADD10OUT*%\n") == ((2.0, 1.0), "")
    assert size("%AMOUT*4,1,3,-1,0,1,0,0,1,-1,0,0*%\n"
                "%ADD10OUT*%\n") == ((2.0, 1.0), "")
    # %AB 模板引用退化轮廓宏：整块 unknown、bbox
    # 只剩 flash 中心点，不再线形幻影。
    layer = parse_gerber(
        base + "%AMOUT*4,1,2,-1,0,1,0,-1,0,0*%\n"
        "%ADD11OUT*%\n%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    # %AB 模板引用 bowtie 宏照常展开判尺寸。
    layer = parse_gerber(
        base + "%AMOUT*4,1,4,-1,-1,1,1,1,-1,-1,1,"
        "-1,-1,0*%\n%ADD11OUT*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")


def test_ud_macro_expression_degenerate_ab_bounds():
    # Round UD：%AM 宏变量表达式退化（除零/溢
    # 出/自引用赋值）与 %AB bounds 组合。除零/
    # 溢出/未定义自引用此前已降级，pin 锁定；
    # 真洞为超长数字变量号/图元码 int() 裸崩整
    # 层解析、$0 变量与下划线参数被当合法尺寸
    # 判。现一律降级 unknown；已定义变量自引用
    # 赋值按旧值求值照常判，%AB 模板引用退化
    # 表达式宏整块 unknown。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\n"

    def size(text):
        layer = parse_gerber(base + text, "top.gtl")
        return _aperture_size_mm(layer, 10)

    unknown = (None, "unknown_aperture_shape")
    # 除零/溢出/未定义自引用/未用赋值除零降级。
    assert size("%AMM*$1=1/0*1,1,$1,0,0,0*%\n"
                "%ADD10M*%\n") == unknown
    assert size("%AMM*$1=1e308x10*1,1,2,0,0,0*%\n"
                "%ADD10M*%\n") == unknown
    assert size("%AMM*$1=$1+1*1,1,$1,0,0,0*%\n"
                "%ADD10M*%\n") == unknown
    assert size("%AMM*$9=1/0*1,1,2,0,0,0*%\n"
                "%ADD10M*%\n") == unknown
    # 已定义参数自引用赋值按旧值求值：$1=2+1=3。
    assert size("%AMM*$1=$1+1*1,1,$1,0,0,0*%\n"
                "%ADD10M,2*%\n") == ((3.0, 3.0), "")
    # 超长数字变量号/图元码不裸崩、降级。
    assert size("%AMM*$" + "9" * 5000
                + "=1*1,1,2,0,0,0*%\n%ADD10M*%\n") == unknown
    assert size("%AMM*" + "9" * 5000
                + ",1,2,0,0*%\n%ADD10M*%\n") == unknown
    # $0 变量与下划线参数非法降级。
    assert size("%AMM*$0=5*1,1,$0,0,0,0*%\n"
                "%ADD10M*%\n") == unknown
    assert size("%AMM*1,1,$1,0,0,0*%\n"
                "%ADD10M,1_0*%\n") == unknown
    # %AB 模板引用除零宏整块 unknown、bbox 只剩
    # flash 中心；引用正常宏照常展开。
    layer = parse_gerber(
        base + "%AMM*$1=1/0*1,1,$1,0,0,0*%\n"
        "%ADD11M*%\n%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == unknown
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    layer = parse_gerber(
        base + "%AMM*$1=$1+1*1,1,$1,0,0,0*%\n"
        "%ADD11M,2*%\n%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((3.0, 3.0), "")


def test_ue_macro_primitive_param_count_exposure_ab():
    # Round UE：%AM 宏图元参数个数退化（多参/
    # 少参/曝光位错位）与 %AB bounds 组合复核。
    # 合成探针全口径正确，pin 锁定：各图元参数
    # 个数严格（可选旋转/莫尔十字缺省除外），多
    # 一参少一参整宏降级、与真图元混合亦然；曝
    # 光位错位（省略曝光使尺寸落曝光位、给无曝
    # 光字段的 6/7 插入曝光）计数或曝光值不符
    # 降级；%AB 模板引用参数退化宏整块 unknown、
    # bbox 只剩 flash 中心，引用合法宏照常展开。
    from geotruth.check4 import _top_layer_summary
    bounds = _macro_aperture_bounds_mm
    # 合法个数（含可选旋转省略）照常判。
    assert bounds("1,1,2,0,0", "", 1.0) == (
        -1.0, -1.0, 1.0, 1.0)
    assert bounds("2,1,0.5,-1,0,1,0", "", 1.0) == (
        -1.0, -0.25, 1.0, 0.25)
    assert bounds("21,1,2,1,0,0", "", 1.0) == (
        -1.0, -0.5, 1.0, 0.5)
    assert bounds("22,1,2,1,-1,-0.5", "", 1.0) == (
        -1.0, -0.5, 1.0, 0.5)
    assert bounds("5,1,4,0,0,2", "", 1.0) == (
        -1.0, -1.0, 1.0, 1.0)
    assert bounds("6,0,0,2,0.2,0.1,3", "", 1.0) == (
        -1.0, -1.0, 1.0, 1.0)
    assert bounds("7,0,0,2,1,0.2", "", 1.0) == (
        -1.0, -1.0, 1.0, 1.0)
    assert bounds(
        "4,1,4,-1,-0.5,1,-0.5,1,0.5,-1,0.5,-1,-0.5",
        "", 1.0) == (-1.0, -0.5, 1.0, 0.5)
    # 多参/少参一律降级，混合真图元亦然。
    for body in (
            "1,1,2,0,0,45,9", "1,1,2,0",
            "2,1,0.5,-1,0,1,0,9", "2,1,0.5,-1,0",
            "21,1,2,1,0,0,0,9", "21,1,2,1,0",
            "22,1,2,1,-1,-0.5,0,9", "22,1,2,1,-1",
            "5,1,4,0,0,2,0,9", "5,1,4,0,0",
            "6,0,0,2,0.2,0.1,3,0.2",
            "6,0,0,2,0.2,0.1,3,0.2,3,45,9",
            "6,0,0,2,0.2,0.1",
            "7,0,0,2,1,0.2,45,9", "7,0,0,2,1",
            "4,1,4,-1,-0.5,1,-0.5,1,0.5,-1,0.5,"
            "-1,-0.5,0,9",
            "4,1,5,-1,-0.5,1,-0.5,1,0.5,-1,0.5,"
            "-1,-0.5,0",
            "21,1,,1,0,0,0", "21,1,2,1,0,0,0,",
            "21,1,2,1,0,0,0,9*1,1,2,0,0,0",
            "21,1,2,1,0*1,1,2,0,0,0"):
        assert bounds(body, "", 1.0) is None, body
    # 曝光位错位：省略曝光尺寸落曝光位、给 6/7
    # 插入曝光，一律降级不猜。
    for body in (
            "1,2,0,0,0", "21,2,1,0,0,0",
            "5,4,0,0,2,0", "4,4,-1,-0.5,1,-0.5,1,0.5,"
            "-1,0.5,-1,-0.5,0",
            "6,1,0,0,2,0.2,0.1,3,0.2,3",
            "7,1,0,0,2,1,0.2"):
        assert bounds(body, "", 1.0) is None, body
    # %AB 模板引用多参宏整块 unknown、bbox 只剩
    # flash 中心；引用合法宏照常展开。
    base = "%FSLAX46Y46*%\n%MOMM*%\n"
    layer = parse_gerber(
        base + "%AMM*21,1,2,1,0,0,0,9*%\n"
        "%ADD11M*%\n%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    layer = parse_gerber(
        base + "%AMM*21,1,2,1,0,0*%\n"
        "%ADD11M*%\n%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 1.0), "")


def test_uf_standard_aperture_param_hole_degenerate_ab():
    # Round UF：标准光圈 R/C/O/P 参数个数/孔径退化
    # 与 %AB bounds 组合复核。真洞：此前只解析到首
    # 个畸形段即截断——孔径位/旋转位畸形被静默忽
    # 略（P 旋转按缺省 0 猜几何）、孔径吞全铜照常
    # 判外尺寸，%AB 模板引用时 bounds 幻影展开。现
    # 合法位严格十进制校验、孔径非负且不吞全铜，
    # 畸形整光圈降级；多余参数维持 extra 披露照常
    # 判、尾部空段维持 TR 口径。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\n"

    def layer_of(add):
        return parse_gerber(
            base + add + "\nD10*\nX0Y0D03*\n", "top.gtl")

    for add in (
            "%ADD10C,1X2*%", "%ADD10C,1X1*%",
            "%ADD10C,1Xabc*%", "%ADD10C,1X-0.5*%",
            "%ADD10C,1Xinf*%", "%ADD10C,1_0*%",
            "%ADD10R,2X1X5*%", "%ADD10R,2X1Xabc*%",
            "%ADD10O,2X1X2*%", "%ADD10O,2X1Xabc*%",
            "%ADD10P,2X6Xabc*%", "%ADD10P,2X6X30X5*%",
            "%ADD10P,2X6X30Xabc*%", "%ADD10P,2X6XX0.5*%"):
        layer = layer_of(add)
        assert _aperture_size_mm(layer, 10) == (
            None, "unparsable_aperture_params"), add
    # 合法孔径/旋转、孔径等于短边（铜瓣仍在）、
    # 孔径 0、尾部空段照常判外尺寸。
    for add, size in (
            ("%ADD10C,1X0.5*%", (1.0, 1.0)),
            ("%ADD10C,1X0*%", (1.0, 1.0)),
            ("%ADD10C,1X*%", (1.0, 1.0)),
            ("%ADD10R,2X1X1*%", (2.0, 1.0)),
            ("%ADD10O,2X1X1*%", (2.0, 1.0)),
            ("%ADD10P,2X6X30X0.5*%",
             (1.7320508075688774, 2.0))):
        assert _aperture_size_mm(layer_of(add), 10) == (
            size, ""), add
    # 合法位外多余参数维持 extra 披露、尺寸照常判。
    layer = layer_of("%ADD10R,2X1X0.5X0.25*%")
    assert _aperture_size_mm(layer, 10) == ((2.0, 1.0), "")
    assert layer.extra_aperture_parameter_count == 1
    # %AB 模板引用吞铜孔径光圈整块 unknown、bbox
    # 只剩 flash 中心；引用合法孔径照常展开。
    layer = parse_gerber(
        base + "%ADD11C,1X2*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    layer = parse_gerber(
        base + "%ADD11R,2X1X0.5*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 1.0), "")


def test_ug_unit_switch_hole_scaling_ab_bounds():
    # Round UG：标准光圈单位切换×孔径缩放与 %AB
    # bounds 组合复核。英制定义孔径光圈切回毫米
    # 后按定义时单位判尺寸、孔径吞铜边界同口径；
    # 真洞：畸形 %MO 此前静默忽略、光圈按旧单位
    # 判小 25.4 倍零披露，region 内 %MO 照常生效
    # 使环点混缩放。现畸形 %MO 计数不应用、%AB
    # 模板内畸形 %MO 整块降级，region 内 %MO 按
    # 畸形 region 命令计数不应用。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n"
    layer = parse_gerber(
        base + "%MOIN*%\n%ADD10C,0.1X0.05*%\n%MOMM*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.54, 2.54), "")
    assert "malformed_unit_commands" not in \
        layer.unreconciled_counts
    layer = parse_gerber(
        base + "%MOIN*%\n%ADD10C,0.1X0.1*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unparsable_aperture_params")
    for mo in ("%MOINX*%", "%MO IN*%", "%moin*%",
               "%MO*%", "%MOCM*%"):
        layer = parse_gerber(
            base + mo + "\n%ADD10C,0.1X0.05*%\n"
            "D10*\nX0Y0D03*\n", "top.gtl")
        assert layer.units == "mm", mo
        assert layer.unreconciled_counts.get(
            "malformed_unit_commands") == 1, mo
    # %AB 模板内规范 %MO 照常展开、畸形整块降级。
    layer = parse_gerber(
        base + "%MOMM*%\n%ABD10*%\n%MOIN*%\n"
        "%ADD11C,0.1X0.05*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.54, 2.54), "")
    layer = parse_gerber(
        base + "%MOMM*%\n%ABD10*%\n%MOINX*%\n"
        "%ADD11C,0.1X0.05*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    # region 内 %MO 不应用：环点维持毫米口径、
    # 其后 flash 同口径，计数披露。
    layer = parse_gerber(
        base + "%MOMM*%\nG36*\nX0Y0D02*\n%MOIN*%\n"
        "X1000000Y0D01*\nX1000000Y1000000D01*\n"
        "X0Y1000000D01*\nX0Y0D01*\nG37*\n", "top.gtl")
    assert layer.units == "mm"
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert layer.regions[0].rings[0][1] == (1.0, 0.0)
    # UF 交叉残留：多重尾部空段口径 pin——尾部
    # 空段全剥不计 extra、尺寸照常判；空段前多
    # 余参数仍计 extra 一项。
    for add in ("%ADD10C,1X0.5XXX*%", "%ADD10C,1XXX*%",
                "%ADD10R,2X1X0.5XX*%",
                "%ADD10P,2X6X30X0.5XX*%"):
        layer = parse_gerber(
            base + "%MOMM*%\n" + add + "\nD10*\n"
            "X0Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 10)[1] == "", add
        assert layer.extra_aperture_parameter_count == 0, add
    layer = parse_gerber(
        base + "%MOMM*%\n%ADD10C,1X0.5X9XX*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    assert layer.extra_aperture_parameter_count == 1


def test_uh_format_command_zero_omission_scope():
    # Round UH：Gerber %FS 格式命令畸形/零省略
    # 模式与坐标小数位作用域复核。真洞：任意两
    # 大写字母模式（%FSZZ/%FSLI 增量）照常生效
    # 只取 X 小数位，尾零省略 %FSTA 按首零省略
    # 解码（1.0 误判 1e-6），畸形形态静默忽略
    # 坐标按默认 5 位错位十倍，X/Y 小数位不同
    # 时 Y 按 X 位解码，region 内 %FS 照常生效
    # 混缩放且泄漏。现规范 %FSLA/%FSTA 按 X/Y
    # 各自整数/小数位与零省略模式解码，其余逐
    # 条计 malformed_format_commands 不应用，
    # region 内 %FS 按畸形 region 命令计数。
    from geotruth.check4 import _top_layer_summary
    base = "%MOMM*%\n%ADD10C,1*%\nD10*\n"
    layer = parse_gerber(
        "%FSLAX46Y46*%\n" + base
        + "X1000000Y2000000D03*\n", "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        1.0, 2.0, 1.0, 2.0]
    assert "malformed_format_commands" not in \
        layer.unreconciled_counts
    # 尾零省略：X0001/Y0002 右补零至 10 位为
    # 1.0/2.0；负坐标同口径。
    layer = parse_gerber(
        "%FSTAX46Y46*%\n" + base
        + "X0001Y0002D03*\nX-0001Y-0002D03*\n",
        "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -1.0, -2.0, 1.0, 2.0]
    # X/Y 小数位不同各自解码（Y45 的 Y100000
    # 为 1.0，此前按 X46 判 0.1）。
    layer = parse_gerber(
        "%FSLAX46Y45*%\n" + base
        + "X1000000Y100000D03*\n", "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        1.0, 1.0, 1.0, 1.0]
    # 增量记法/任意字母/畸形形态计数不应用，
    # 坐标维持默认 5 位口径（X1000000 判 10）。
    for fs in ("%FSLIX46Y46*%", "%FSZZX46Y46*%",
               "%FSDAX46Y46*%", "%FSLAX46Y4*%",
               "%fsLAX46Y46*%", "%FS LAX46Y46*%",
               "%FSLAX46*%", "%FSX46Y46*%", "%FS*%",
               "%FSLAX46Y46X*%"):
        layer = parse_gerber(
            fs + "\n" + base + "X1000000Y0D03*\n",
            "top.gtl")
        assert layer.unreconciled_counts.get(
            "malformed_format_commands") == 1, fs
        assert _top_layer_summary(layer)["bbox_mm"] == [
            10.0, 0.0, 10.0, 0.0], fs
    # region 内 %FS 不应用：环点维持 6 位口径、
    # 其后 flash 同口径，计数披露不泄漏。
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\nG36*\nX0Y0D02*\n"
        "%FSLAX45Y45*%\nX1000000Y0D01*\n"
        "X1000000Y1000000D01*\nX0Y1000000D01*\n"
        "X0Y0D01*\nG37*\n%ADD10C,1*%\nD10*\n"
        "X2000000Y0D03*\n", "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert layer.regions[0].rings[0][1] == (1.0, 0.0)
    assert _top_layer_summary(layer)["bbox_mm"][2] \
        == 2.0
    # %SR 内尾零省略闭块恢复首零口径；%AB 模板
    # 内畸形 %FS 整块 bounds 降级、规范尾零模板
    # 照常展开。
    layer = parse_gerber(
        "%FSLAX46Y46*%\n" + base
        + "%SRX2Y1I2000000J0*%\n%FSTAX46Y46*%\n"
        "X0001Y0D03*\n%SR*%\nX1000000Y0D03*\n",
        "top.gtl")
    # 块内 X0001 按尾零判 1.0、块后 X1000000
    # 按恢复的首零判 1.0（未恢复则判 1000）。
    assert _top_layer_summary(layer)["bbox_mm"] == [
        1.0, 0.0, 1.0, 0.0]
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\n%ABD10*%\n"
        "%FSLIX46Y46*%\n%ADD11C,1*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n",
        "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    layer = parse_gerber(
        "%FSTAX46Y46*%\n%MOMM*%\n%ABD10*%\n"
        "%ADD11C,1*%\nD11*\nX0001Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")


def test_ui_add_fs_unit_scope_and_region_definitions():
    # Round UI：%ADD 光圈定义与 %FS 尾零省略/单
    # 位切换作用域 bounds 组合复核。真洞：region
    # 语句内 %ADD/%AM/%ABD 定义命令此前照常注册
    # 泄漏 region 后（其后 flash 按区域内定义判
    # 尺寸）零披露，与 region 内 %MO/%FS/%LP 计
    # 畸形 region 命令不应用口径不一致。现三类
    # 定义在 region 内逐条计 malformed_region_
    # commands、不注册，宏/块体仍吞噬不污染环
    # 点。%AB 模板定义时 %FS 尾零/%MO 单位快照
    # 在其后切换格式/单位时 bounds 不漂移，pin
    # 锁定。
    from geotruth.check4 import _top_layer_summary
    region = ("%FSLAX46Y46*%\n%MOMM*%\nG36*\n"
              "X0Y0D02*\n{defn}"
              "X1000000Y0D01*\nX1000000Y1000000D01*\n"
              "X0Y0D01*\nG37*\n")
    layer = parse_gerber(
        region.format(defn="%ADD10C,5*%\n")
        + "D10*\nX2000000Y0D03*\n", "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert 10 not in layer.apertures
    assert layer.regions[0].rings[0][1] == (1.0, 0.0)
    layer = parse_gerber(
        region.format(defn="%AMM1*1,1,2,0,0,0*%\n")
        + "%ADD10M1*%\nD10*\nX2000000Y0D03*\n",
        "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    # 多行 %AM 在 region 内同口径，宏体不污染环。
    layer = parse_gerber(
        region.format(
            defn="%AMM1*\n1,1,2,0,0,0*%\n")
        + "%ADD10M1*%\nD10*\nX2000000Y0D03*\n",
        "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    assert layer.regions[0].rings[0][1] == (1.0, 0.0)
    layer = parse_gerber(
        region.format(
            defn="%ABD10*%\n%ADD11C,1*%\nD11*\n"
                 "X0Y0D03*\n%AB*%\n")
        + "D10*\nX2000000Y0D03*\n", "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert 10 not in layer.apertures
    assert layer.regions[0].rings[0][1] == (1.0, 0.0)
    # %AB 定义时尾零快照：其后切首零 flash，模板
    # 内 X0001 仍按尾零判 1.0 入 bounds。
    layer = parse_gerber(
        "%FSTAX46Y46*%\n%MOMM*%\n%ABD10*%\n"
        "%ADD11C,1*%\nD11*\nX0001Y0D03*\n%AB*%\n"
        "%FSLAX46Y46*%\nD10*\nX0Y0D03*\n",
        "top.gtl")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, -0.5, 1.5, 0.5]
    assert "malformed_region_commands" not in \
        layer.unreconciled_counts
    # %AB 定义时英制快照：其后切毫米 flash，模板
    # 尺寸/坐标仍按英制判（0.1in=2.54mm）。
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOIN*%\n%ABD10*%\n"
        "%ADD11C,0.1*%\nD11*\nX1000000Y0D03*\n"
        "%AB*%\n%MOMM*%\nD10*\nX0Y0D03*\n",
        "top.gtl")
    assert abs(_aperture_size_mm(layer, 10)[0][0]
               - 2.54) < 1e-9
    assert abs(_top_layer_summary(layer)["bbox_mm"][2]
               - 26.67) < 1e-9
    # %SR 内英制定义光圈单位快照不随闭块单位恢
    # 复漂移，块后毫米 flash 按 2.54mm 判。
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,1*%\n"
        "D10*\n%SRX2Y1I2000000J0*%\n%MOIN*%\n"
        "%ADD11C,0.1*%\nD11*\nX0Y0D03*\n%SR*%\n"
        "D11*\nX1000000Y0D03*\n", "top.gtl")
    assert layer.units == "mm"
    assert abs(_aperture_size_mm(layer, 11)[0][0]
               - 2.54) < 1e-9
    # UH 交叉残留：无终止符 %FS 行计数不应用，
    # 坐标维持默认 5 位口径。
    for fs in ("%FSLAX46Y46", "%FSLAX46Y46*",
               "%FSLAX46Y46%", "%FS"):
        layer = parse_gerber(
            fs + "\n%MOMM*%\n%ADD10C,1*%\nD10*\n"
            "X1000000Y0D03*\n", "top.gtl")
        assert layer.unreconciled_counts.get(
            "malformed_format_commands") == 1, fs
        assert _top_layer_summary(layer)["bbox_mm"] == [
            10.0, 0.0, 10.0, 0.0], fs
    # decimal_places 仅 X 位字段语义：X46Y45 时
    # 字段为 6，Y 仍按 5 位解码判 1.0。
    layer = parse_gerber(
        "%FSLAX46Y45*%\n%MOMM*%\n%ADD10C,1*%\n"
        "D10*\nX1000000Y100000D03*\n", "top.gtl")
    assert layer.decimal_places == 6
    assert _top_layer_summary(layer)[
        "decimal_places"] == 6
    assert _top_layer_summary(layer)["bbox_mm"] == [
        1.0, 1.0, 1.0, 1.0]


def test_uj_sr_definition_scope_ab_bounds():
    # Round UJ：%SR 内 %ADD/%AM 定义作用域与
    # %AB bounds 组合复核。真洞：嵌套 %AB 模板
    # 内层引用只在最外层定义的光圈时，bounds
    # 回退链在中间层断裂、整块 unknown 降级
    # （含 %SR 内嵌套 %ABD 形态）；现逐层回退
    # 祖父层。%SR 内 ADD/AM 定义全局注册、块内
    # flash 展开与闭块后引用口径不变（UA/UI），
    # 内层同号定义遮蔽外层、自引用仍降级。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    # 嵌套 ABD 内层引用最外层 D11：此前 unknown。
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\n%ABD12*%\n"
        "D11*\nX0Y0D03*\n%AB*%\nD12*\nX0Y0D03*\n"
        "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -0.5, -0.5, 0.5, 0.5]
    # %AB 模板 %SR 内嵌套 %ABD 同理，SR 实例展开
    # 判宽 21（步距 20 + 内层模板宽 1）。
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\n" + sr
        + "%ABD12*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D12*\nX0Y0D03*\n%SR*%\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((21.0, 1.0), "")
    # 三层嵌套逐层回退最外层定义。
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\n%ABD12*%\n"
        "%ABD13*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D13*\nX0Y0D03*\n%AB*%\nD12*\nX0Y0D03*\n"
        "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    # %SR 内 ADD/AM 定义块内 flash 展开、%AB 模板
    # %SR 内定义后引用判宽 22，口径不变 pin。
    for body in (
            sr + "%ADD11C,2*%\nD11*\nX0Y0D03*\n%SR*%\n",
            sr + "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
                 "D11*\nX0Y0D03*\n%SR*%\n"):
        layer = parse_gerber(
            base + "%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 10) == (
            (22.0, 2.0), ""), body
    # 内层同号定义遮蔽外层；自引用仍降级不猜。
    layer = parse_gerber(
        base + "%ADD11C,10*%\n%ABD10*%\n"
        "%ADD11C,2*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\n"
        "D10*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    # UI 交叉残留：region 内 %ABD 同号重定义仅
    # 跳过注册、不销毁既有定义（与 %ADD 统一）。
    region = ("G36*\nX0Y0D02*\n{defn}"
              "X1000000Y0D01*\nX1000000Y1000000D01*\n"
              "X0Y0D01*\nG37*\n")
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\nD11*\n"
        "X0Y0D03*\n%AB*%\n"
        + region.format(
            defn="%ABD10*%\n%ADD11C,9*%\nD11*\n"
                 "X0Y0D03*\n%AB*%\n")
        + "D10*\nX2000000Y0D03*\n", "top.gtl")
    assert layer.unreconciled_counts.get(
        "malformed_region_commands") == 1
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    layer = parse_gerber(
        base + "%ADD11C,1*%\n"
        + region.format(
            defn="%ABD11*%\n%ADD12C,9*%\nD12*\n"
                 "X0Y0D03*\n%AB*%\n")
        + "D11*\nX2000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((1.0, 1.0), "")
    assert 12 not in layer.apertures
    # UI 交叉残留：文件末尾无换行无终止符 %FS
    # 计数（分行与坐标块同行尾随两形态），不
    # 应用、坐标维持默认 5 位口径。
    for text in (
            "%MOMM*%\n%ADD10C,1*%\nD10*\n"
            "X1000000Y0D03*\n%FSLAX46Y46",
            "%MOMM*%\n%ADD10C,1*%\nD10*\n"
            "X1000000Y0D03*%FSLAX46Y46"):
        layer = parse_gerber(text, "top.gtl")
        assert layer.unreconciled_counts.get(
            "malformed_format_commands") == 1, text
        assert layer.decimal_places == 5


def test_uk_sr_abd_definition_scope_ab_bounds():
    # Round UK：%SR 内 %ABD 定义作用域与 %AB
    # bounds 组合复核。真洞：%AB 模板内嵌套
    # %ABD 此前照常全局注册——同号覆盖模板外
    # 既有定义、闭块后 flash 按模板内几何判，
    # 与模板内 %ADD/%AM 不泄漏口径分裂（含
    # %AB 模板 %SR 内定义形态）。现嵌套定义只
    # 属外层模板体（展开子解析注册），不入全
    # 局表、不销毁既有；%SR 内顶层 %ABD 全局
    # 注册、块内 flash 展开、闭块后引用口径不
    # 变（同 %ADD/%AM，UJ）。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    # %SR 内顶层 ABD：块内 flash 展开判宽 21，
    # 闭块后引用照常判。
    layer = parse_gerber(
        base + sr + "%ABD10*%\n%ADD11C,1*%\nD11*\n"
        "X0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n%SR*%\n"
        "D10*\nX5000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -0.5, -0.5, 20.5, 0.5]
    # %SR 内 ABD 同号覆盖外层定义（全局注册口
    # 径，同 ADD）；body 含 %SR 判宽 21。
    layer = parse_gerber(
        base + "%ADD10C,1*%\n" + sr + "%ABD10*%\n"
        "%ADD11C,9*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n%SR*%\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((9.0, 9.0), "")
    layer = parse_gerber(
        base + sr + "%ABD10*%\n%ADD11C,1*%\n" + sr
        + "D11*\nX0Y0D03*\n%SR*%\n%AB*%\n%SR*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((21.0, 1.0), "")
    # 模板内嵌套 ABD 不泄漏：外层 D12=9 不被
    # 模板内 D12 模板覆盖，模板内引用照常判。
    layer = parse_gerber(
        base + "%ADD12C,9*%\n%ABD10*%\n%ABD12*%\n"
        "%ADD11C,1*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D12*\nX0Y0D03*\n%AB*%\n"
        "D12*\nX5000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    assert _aperture_size_mm(layer, 12) == ((9.0, 9.0), "")
    # %AB 模板 %SR 内 ABD：SR 内引用展开判宽
    # 21、SR 后模板内引用判 1，内层编号不入
    # 全局表；同号遮蔽外层 D12=9 不泄漏。
    for body, want in (
            ("%ABD12*%\n%ADD11C,1*%\nD11*\nX0Y0D03*\n"
             "%AB*%\nD12*\nX0Y0D03*\n", (21.0, 1.0)),
            ("%ABD12*%\n%ADD11C,1*%\nD11*\nX0Y0D03*\n"
             "%AB*%\n%SR*%\nD12*\nX0Y0D03*\n",
             (1.0, 1.0))):
        text = base + "%ADD12C,9*%\n%ABD10*%\n" + sr + body
        if "%SR*%" not in body:
            text += "%SR*%\n"
        text += "%AB*%\nD10*\nX0Y0D03*\n"
        layer = parse_gerber(text, "top.gtl")
        assert _aperture_size_mm(layer, 10) == (
            want, ""), body
        assert _aperture_size_mm(layer, 12) == (
            (9.0, 9.0), ""), body
    # %SR 内 %AB 模板内嵌套 ABD 同不泄漏，块
    # 内 flash 展开、闭块后内层编号未定义。
    layer = parse_gerber(
        base + sr + "%ABD10*%\n%ABD12*%\n"
        "%ADD11C,1*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D12*\nX0Y0D03*\n%AB*%\nD10*\nX0Y0D03*\n"
        "%SR*%\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((1.0, 1.0), "")
    assert 12 not in layer.apertures
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -0.5, -0.5, 20.5, 0.5]


    # UJ 交叉残留：尾随 %FS 拆行 G04 判定按末
    # 段命令——坐标段前/后有注释段时尾随 %FS
    # 不漏拆（无终止符计数、规范形态应用）；
    # 注释内字样（G04 与 %FS 间无 * 分隔）不
    # 拆不计数。注释链 %FS 计数口径：链后规
    # 范 %FS 救援应用、无终止符计 malformed。
    for tail, count, dec in (
            ("X1000000Y0D03*G04 note*%FSLAX46Y46", 1, 5),
            ("G04 a*0 b*X1000000Y0D03*%FSLAX46Y46",
             1, 5),
            ("X1000000Y0D03*G04 note*%FSLAX46Y46*%",
             0, 6),
            ("G04 note %FSLAX46Y46", 0, 5),
            ("X1000000Y0D03*G04 note %FSLAX46Y46",
             0, 5),
            ("G04 note*%FSLAX46Y46*%\nX1000000Y0D03*",
             0, 6),
            ("G04 note*%FSLAX46Y46\nX1000000Y0D03*",
             1, 5),
            ("0 note*%FSLAX46Y46*%\nX1000000Y0D03*",
             0, 6)):
        layer = parse_gerber(
            "%MOMM*%\n%ADD10C,1*%\nD10*\n" + tail,
            "top.gtl")
        assert layer.unreconciled_counts.get(
            "malformed_format_commands", 0) == count, tail
        assert layer.decimal_places == dec, tail

def test_ul_ab_template_sr_definition_scope_bounds_cache():
    # Round UL：%AB 模板内 %SR 定义作用域与
    # bounds 缓存失效组合复核。真洞一：模板体
    # 子解析操作只记编号、展开按终表解析——
    # 模板内（含 %SR 内）同号缩小重定义后先行
    # flash 按新尺寸判，bounds 宽 21 对真 25.5
    # 偏小假绿；引用父层光圈后模板内同号定义
    # 遮蔽、先行引用后定义同理。现时序歧义整
    # 块降级 unknown 不猜几何。真洞二：模板内
    # %ADD 前向引用宏、其后 %AM 定义（含 %SR
    # 内）此前回退只认父层快照整块降级，与主
    # 层 UA 回退宏表分裂；现回退子解析宏终表。
    # %SR 内顶层重定义缓存失效、模板内单次定
    # 义后引用、宏快照不回溯口径不变 pin。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    unknown = (None, "unknown_aperture_shape")
    # 缩小重定义：%SR 内/模板内平直/draw 三形态
    # 此前判宽 21，现整块降级。
    for body in (
            "%ADD11C,10*%\nD11*\nX0Y0D03*\n" + sr
            + "%ADD11C,1*%\nD11*\nX0Y0D03*\n%SR*%\n",
            "%ADD11C,10*%\nD11*\nX0Y0D03*\n"
            "%ADD11C,1*%\nD11*\nX20000000Y0D03*\n",
            "%ADD11C,10*%\nD11*\nX0Y0D02*\n"
            "X10000000Y0D01*\n" + sr
            + "%ADD11C,1*%\nD11*\nX0Y0D03*\n%SR*%\n"):
        layer = parse_gerber(
            base + "%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 10) == unknown, body
    # 父层 D11=9 先引用、%SR 内同号定义遮蔽：
    # 先行 flash 时序不可判，整块降级；外层
    # D11 本身不受影响。
    layer = parse_gerber(
        base + "%ADD11C,9*%\n%ABD10*%\nD11*\nX0Y0D03*\n"
        + sr + "%ADD11C,1*%\nD11*\nX0Y0D03*\n%SR*%\n"
        "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == unknown
    assert _aperture_size_mm(layer, 11) == ((9.0, 9.0), "")
    # 无父层先引用后定义同降级，不按后定义猜。
    layer = parse_gerber(
        base + "%ABD10*%\nD11*\nX0Y0D03*\n%ADD11C,1*%\n"
        "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == unknown
    # 宏前向定义：%SR 内/平直两形态现展开判
    # 宽 22/2，与主层 UA 口径一致。
    for body, want in (
            ("%ADD11M1*%\n" + sr
             + "%AMM1*1,1,2,0,0,0*%\nD11*\nX0Y0D03*\n"
             "%SR*%\n", (22.0, 2.0)),
            ("%ADD11M1*%\n%AMM1*1,1,2,0,0,0*%\n"
             "D11*\nX0Y0D03*\n", (2.0, 2.0))):
        layer = parse_gerber(
            base + "%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 10) == (
            want, ""), body
    # 主层宏前向无 flash 先行：尺寸判定同回退
    # 宏终表，不依赖 bounds 缓存填充先后。
    layer = parse_gerber(
        base + "%ADD11M1*%\n%AMM1*1,1,2,0,0,0*%\n",
        "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    # %SR 内顶层重定义被引用光圈/模板本身：
    # bounds 缓存失效、其后 flash 按新几何判
    # bbox，口径不变 pin。
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%ABD10*%\nD11*\nX0Y0D03*\n"
        "%AB*%\nD10*\nX0Y0D03*\n" + sr
        + "%ADD11C,9*%\nD11*\nX100000000Y0D03*\n%SR*%\n"
        "D10*\nX50000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((9.0, 9.0), "")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -0.5, -4.5, 120.0, 4.5]
    # 模板内单次定义后引用、宏重定义快照不回
    # 溯、%SR 内定义后块外模板内引用：口径不
    # 变 pin。
    layer = parse_gerber(
        base + "%ABD10*%\n%AMM1*1,1,2,0,0,0*%\n"
        "%ADD11M1*%\nD11*\nX0Y0D03*\n"
        "%AMM1*1,1,8,0,0,0*%\n%ADD12M1*%\n"
        "D12*\nX20000000Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((25.0, 8.0), "")
    layer = parse_gerber(
        base + "%ABD10*%\n" + sr
        + "%ADD11C,2*%\nD11*\nX0Y0D03*\n%SR*%\n"
        "D11*\nX40000000Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((42.0, 2.0), "")


def test_um_sr_new_definition_persistence_temporal_boundary():
    # Round UM：Gerber %SR 内新定义光圈/模板块
    # 外持久作用域与时序降级边界复核。合成探
    # 针全口径正确 pin 锁定：SR 内新定义
    # ADD/AM/ABD 闭块后持久可引用（UK 口径延
    # 伸），选择 modal 闭块恢复不随定义持久；
    # SR 内先 flash 后同号缩小重定义，展开实例
    # bounds 按 flash 时几何（pitch 200 展开端
    # 达 205 对终表 200.5），与 UL 模板内时序
    # 降级分界——主层 flash bounds 逐时入账、
    # 不降级；嵌套/畸形/未闭合 SR 内定义同持
    # 久、展开降级计数不变。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    srbig = "%SRX2Y1I200000000J0*%\n"
    # SR 内新定义 ADD/AM/ABD 块外引用照常判。
    layer = parse_gerber(
        base + sr + "%ADD11C,2*%\nD11*\nX0Y0D03*\n"
        "%SR*%\nD11*\nX50000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    assert layer.step_repeat_expanded_endpoints == (
        (20.0, 0.0),)
    layer = parse_gerber(
        base + sr + "%AMM1*1,1,2,0,0,0*%\n%SR*%\n"
        "%ADD11M1*%\nD11*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    layer = parse_gerber(
        base + "%ADD11C,2*%\n" + sr
        + "%ABD10*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "D10*\nX0Y0D03*\n%SR*%\n"
        "D10*\nX100000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        -1.0, -1.0, 101.0, 1.0]
    # 时序边界：SR 内 AB/macro flash 后同号缩
    # 小重定义，展开实例 bounds 按 flash 时几
    # 何入账（205），尺寸判定按终表（1.0）。
    for body in (
            "%ADD11C,10*%\n%ABD10*%\nD11*\nX0Y0D03*\n"
            "%AB*%\n" + srbig
            + "D10*\nX0Y0D03*\n%ADD11C,1*%\n%SR*%\n",
            "%AMM1*1,1,10,0,0,0*%\n%ADD11M1*%\n"
            + srbig
            + "D11*\nX0Y0D03*\n%AMM1*1,1,1,0,0,0*%\n"
            "%ADD11M1*%\n%SR*%\n"):
        layer = parse_gerber(base + body, "top.gtl")
        assert _top_layer_summary(layer)["bbox_mm"] == [
            -5.0, -5.0, 205.0, 5.0], body
    # 先引用未定义后定义：端点照常展开、尺寸
    # 按终表（主层容忍口径，与 UL 模板降级分
    # 界 pin）。
    layer = parse_gerber(
        base + sr + "D11*\nX0Y0D03*\n%ADD11C,2*%\n"
        "D11*\nX10000000Y0D03*\n%SR*%\n"
        "D11*\nX50000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    assert layer.step_repeat_expanded_endpoints == (
        (20.0, 0.0), (30.0, 0.0))
    # 定义持久但选择不持久：SR 内新定义并选择
    # D11，闭块后裸坐标仍按块前 D10。
    layer = parse_gerber(
        base + "%ADD10C,2*%\nD10*\n" + sr
        + "%ADD11C,10*%\nD11*\nX0Y0D03*\n%SR*%\n"
        "X100000000Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((10.0, 10.0), "")
    assert layer.step_repeat_expanded_endpoints == (
        (20.0, 0.0),)
    # 嵌套/畸形/未闭合 SR 内定义持久，展开降
    # 级计数不变。
    for body, malformed in (
            (sr + "%SRX2Y1I10000000J0*%\n"
             "%ADD11C,2*%\nD11*\nX0Y0D03*\n"
             "%SR*%\n%SR*%\n", 2),
            ("%SRX0Y1I20000000J0*%\n"
             "%ADD11C,2*%\nD11*\nX0Y0D03*\n%SR*%\n", 1),
            (sr + "%ADD11C,2*%\nD11*\nX0Y0D03*\n", 1)):
        layer = parse_gerber(
            base + body
            + "D11*\nX50000000Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 11) == (
            (2.0, 2.0), ""), body
        counts = _top_layer_summary(layer)[
            "unreconciled_counts"]
        assert counts["step_repeat_malformed_blocks"] \
            == malformed, counts
    # UL 交叉残留：宏前向定义后又重定义——首
    # 定义快照优先（模板/主层同口径），先行
    # flash 不按终表改判；新 %ADD 快照当时宏
    # 体口径不变。
    for body, want in (
            ("%ADD11M1*%\n%AMM1*1,1,2,0,0,0*%\n"
             "%AMM1*1,1,8,0,0,0*%\nD11*\nX0Y0D03*\n",
             (2.0, 2.0)),
            ("%ADD11M1*%\n%AMM1*1,1,8,0,0,0*%\n"
             "D11*\nX0Y0D03*\n%AMM1*1,1,2,0,0,0*%\n"
             "D11*\nX20000000Y0D03*\n",
             (28.0, 8.0))):
        layer = parse_gerber(
            base + "%ABD10*%\n" + body
            + "%AB*%\nD10*\nX0Y0D03*\n", "top.gtl")
        assert _aperture_size_mm(layer, 10) == (
            want, ""), body
    layer = parse_gerber(
        base + "%ADD11M1*%\n%AMM1*1,1,2,0,0,0*%\n"
        "%AMM1*1,1,8,0,0,0*%\nD11*\nX0Y0D03*\n"
        "%ADD12M1*%\nD12*\nX20000000Y0D03*\n",
        "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")
    assert _aperture_size_mm(layer, 12) == ((8.0, 8.0), "")


def test_un_ab_template_macro_forward_snapshot_sr_expansion_timing():
    # Round UN：Gerber %AB 模板内宏前向首定义
    # 快照与 %SR 实例展开时序组合复核。模板内
    # 前向/首定义/重定义/SR 内外时序全口径正
    # 确 pin；真洞在主层：前向宏 flash 在宏定
    # 义前入 SR 展开时几何角点整段缺失（bbox
    # xmin 0 对真 -1）、宏首定义后尺寸判定按
    # 快照而 bbox 系统性偏小零披露。现待回填
    # 登记 + 首定义记宏体 + 解析末回填基础与
    # 实例角点。UM 交叉残留：畸形 %AM 不注册、
    # 不失效 bounds 缓存/快照，首个合法定义为
    # 首定义；register_macro 待补集合索引化后
    # 重定义改形状摘等待者口径不变。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    # 模板内组合：前向后首定义 2、重定义 8，
    # SR 内/外 flash 与主层 SR flash D10 皆按
    # 首定义快照判宽 22（pitch 20 + 2）。
    for body in (
            "%ABD10*%\n%ADD11M1*%\n"
            "%AMM1*1,1,2,0,0,0*%\n%AMM1*1,1,8,0,0,0*%\n"
            + sr + "D11*\nX0Y0D03*\n%SR*%\n%AB*%\n"
            "D10*\nX0Y0D03*\n",
            "%ABD10*%\n%ADD11M1*%\n" + sr
            + "D11*\nX0Y0D03*\n%SR*%\n"
            "%AMM1*1,1,2,0,0,0*%\n%AMM1*1,1,8,0,0,0*%\n"
            "%AB*%\nD10*\nX0Y0D03*\n",
            "%ABD10*%\n%ADD11M1*%\n"
            "%AMM1*1,1,2,0,0,0*%\nD11*\nX0Y0D03*\n%AB*%\n"
            "%AMM1*1,1,8,0,0,0*%\n" + sr
            + "D10*\nX0Y0D03*\n%SR*%\n"):
        layer = parse_gerber(base + body, "top.gtl")
        assert _top_layer_summary(layer)["bbox_mm"] == [
            -1.0, -1.0, 21.0, 1.0], body
    layer = parse_gerber(
        base + "%ABD10*%\n%ADD11M1*%\n"
        "%AMM1*1,1,2,0,0,0*%\nD11*\nX0Y0D03*\n%AB*%\n"
        "%AMM1*1,1,8,0,0,0*%\n" + sr
        + "D10*\nX0Y0D03*\n%SR*%\n", "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((2.0, 2.0), "")
    # 主层真洞修复：前向 flash 入 SR、宏后首
    # 定义 2 再重定义 8，基础与实例角点按首
    # 定义回填（bbox -1..21），其后 flash 同
    # 快照；宏在 SR 内定义、SR 后定义同回填。
    for body in (
            "%ADD11M1*%\n" + sr + "D11*\nX0Y0D03*\n%SR*%\n"
            "%AMM1*1,1,2,0,0,0*%\n%AMM1*1,1,8,0,0,0*%\n"
            "D11*\nX50000000Y0D03*\n",
            "%ADD11M1*%\n" + sr + "D11*\nX0Y0D03*\n"
            "%AMM1*1,1,2,0,0,0*%\n%SR*%\n"
            "%AMM1*1,1,8,0,0,0*%\n"
            "D11*\nX50000000Y0D03*\n",
            "%ADD11M1*%\nD11*\nX0Y0D03*\n"
            "%AMM1*1,1,2,0,0,0*%\n"
            "D11*\nX50000000Y0D03*\n"):
        layer = parse_gerber(base + body, "top.gtl")
        assert _aperture_size_mm(layer, 11) == (
            (2.0, 2.0), ""), body
        assert _top_layer_summary(layer)["bbox_mm"] == [
            -1.0, -1.0, 51.0, 1.0], body
    # 宏始终未定义：不猜几何，尺寸 unknown
    # 降级口径不变，bbox 只剩中心点。
    layer = parse_gerber(
        base + "%ADD11M1*%\n" + sr
        + "D11*\nX0Y0D03*\n%SR*%\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == (
        None, "unknown_aperture_shape")
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 20.0, 0.0]
    # 畸形 %AM 缓存失效口径（UM 交叉残留）：
    # 未闭合 %AM 不注册、不失效已缓存 bounds
    # 与快照，首个合法定义为首定义。
    for body in (
            "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
            "D11*\nX0Y0D03*\n%AMM1*1,1,8,0,0,0\n"
            "D11*\nX20000000Y0D03*\n",
            "%ADD11M1*%\nD11*\nX0Y0D03*\n"
            "%AMM1*1,1,8,0,0,0\n"
            "%AMM1*1,1,2,0,0,0*%\n"
            "D11*\nX20000000Y0D03*\n",
            "%AMM1*1,1,8,0,0,0\n"
            "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
            "D11*\nX0Y0D03*\n"
            "D11*\nX20000000Y0D03*\n"):
        layer = parse_gerber(base + body, "top.gtl")
        assert _aperture_size_mm(layer, 11) == (
            (2.0, 2.0), ""), body
        assert _top_layer_summary(layer)["bbox_mm"] == [
            -1.0, -1.0, 21.0, 1.0], body
        assert layer.unclosed_macro_block_count == 1
    # 索引化口径：前向等待者重定义改标准形状
    # 后宏定义不回填快照；改另一前向宏后按新
    # 形状首定义补快照。
    layer = parse_gerber(
        base + "%ADD11M1*%\n%ADD11C,3*%\n"
        "%AMM1*1,1,8,0,0,0*%\nD11*\nX0Y0D03*\n",
        "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((3.0, 3.0), "")
    layer = parse_gerber(
        base + "%ADD11M1*%\n%ADD11M2*%\n"
        "%AMM1*1,1,8,0,0,0*%\n%AMM2*1,1,2,0,0,0*%\n"
        "D11*\nX0Y0D03*\n", "top.gtl")
    assert _aperture_size_mm(layer, 11) == ((2.0, 2.0), "")


def test_uo_forward_macro_draw_region_sr_expansion_timing():
    # Round UO：Gerber 前向宏 draw/region 几何
    # 与 %SR 实例展开时序组合复核。模板内
    # draw/region 前向/首定义/重定义/SR 内外
    # 全口径正确 pin（draw 按首定义快照判宽，
    # region 轮廓与光圈无关）；真洞在 SR 展开
    # 上限——region 整环只计 1 个对象，2 万点
    # 环 x 256 实例展开 512 万环点绕过 8192
    # 上限。现 region 按环点数计入展开上限，
    # 超限整块降级披露不展开。
    from geotruth.check4 import _top_layer_summary
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX2Y1I20000000J0*%\n"
    draw = "D11*\nX0Y0D02*\nX10000000Y0D01*\n"
    region = ("D11*\nG36*\nX0Y0D02*\nX10000000Y0D01*\n"
              "X10000000Y10000000D01*\nX0Y10000000D01*\n"
              "X0Y0D01*\nG37*\n")

    def tpl(inner):
        return ("%ABD10*%\n" + inner
                + "%AB*%\nD10*\nX0Y0D03*\n")

    for op, want, want_sr in (
            (draw, (12.0, 2.0), (32.0, 2.0)),
            (region, (10.0, 10.0), (30.0, 10.0))):
        for wrapped, size in ((op, want),
                              (sr + op + "%SR*%\n", want_sr)):
            for inner in (
                    "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
                    + wrapped,
                    "%ADD11M1*%\n" + wrapped
                    + "%AMM1*1,1,2,0,0,0*%\n",
                    "%ADD11M1*%\n" + wrapped
                    + "%AMM1*1,1,2,0,0,0*%\n"
                    "%AMM1*1,1,8,0,0,0*%\n"):
                layer = parse_gerber(
                    base + tpl(inner), "top.gtl")
                assert _aperture_size_mm(layer, 10) == (
                    size, ""), inner
    # draw 先于 %ADD 定义：时序歧义整块降级；
    # region 先于定义轮廓照常判（光圈不参与）。
    layer = parse_gerber(
        base + tpl(draw + "%ADD11M1*%\n"
                   "%AMM1*1,1,2,0,0,0*%\n"), "top.gtl")
    assert _aperture_size_mm(layer, 10) == (
        None, "unknown_aperture_shape")
    layer = parse_gerber(
        base + tpl(region + "%ADD11M1*%\n"
                   "%AMM1*1,1,2,0,0,0*%\n"), "top.gtl")
    assert _aperture_size_mm(layer, 10) == ((10.0, 10.0), "")
    # 主层 region SR 展开与前向宏选择时序无关，
    # 环集平移复制；嵌套 SR 畸形计数不展开。
    layer = parse_gerber(
        base + "%ADD11M1*%\n" + sr + region + "%SR*%\n"
        "%AMM1*1,1,2,0,0,0*%\n", "top.gtl")
    assert len(layer.regions) == 2
    assert layer.regions[1].rings[0][1] == (30.0, 0.0)
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%SRX1Y2I0J20000000*%\n"
        "%SRX2Y1I20000000J0*%\nD11*\nX0Y0D03*\n"
        "%SR*%\n%SR*%\n", "top.gtl")
    assert layer.unreconciled_counts[
        "step_repeat_malformed_blocks"] == 2
    assert _top_layer_summary(layer)["bbox_mm"] == [
        0.0, 0.0, 0.0, 0.0]
    # SR 展开上限按环点计：大环超限降级披露，
    # 基础 region 保留、实例不展开；小环同实例
    # 数照常展开。
    points = "".join(
        f"X{i * 1000}Y{(i % 2) * 1000000}D01*\n"
        for i in range(5000))
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%SRX256Y1I20000000J0*%\n"
        "D11*\nG36*\nX0Y0D02*\n" + points
        + "G37*\n%SR*%\n", "top.gtl")
    assert len(layer.regions) == 1
    assert layer.step_repeat_expanded_region_count == 0
    assert layer.step_repeat_expansion_downgraded_block_count == 1
    layer = parse_gerber(
        base + "%ADD11C,1*%\n%SRX2Y1I20000000J0*%\n"
        + region + "%SR*%\n",
        "top.gtl")
    assert len(layer.regions) == 2
    assert layer.step_repeat_expansion_downgraded_block_count == 0
    # UN 交叉残留：宏已定义但 bounds 不可判
    # （曝光关/未知图元）不登记待回填，后续
    # 重定义不回填，unknown 降级与中心点
    # bbox 口径不变。
    for body in (
            "%AMM1*1,0,2,0,0,0*%\n%ADD11M1*%\n"
            "D11*\nX0Y0D03*\n"
            "%AMM1*1,1,8,0,0,0*%\n"
            "D11*\nX20000000Y0D03*\n",
            "%AMM1*99,1,2*%\n%ADD11M1*%\n"
            "D11*\nX0Y0D03*\n"
            "%AMM1*1,1,8,0,0,0*%\n"
            "D11*\nX20000000Y0D03*\n"):
        layer = parse_gerber(base + body, "top.gtl")
        assert _aperture_size_mm(layer, 11) == (
            None, "unknown_aperture_shape"), body
        assert _top_layer_summary(layer)["bbox_mm"] == [
            0.0, 0.0, 20.0, 0.0], body
        assert layer.expanded_aperture_flash_count == 0


def test_up_sr_expansion_mixed_object_count_boundary():
    # Round UP：Gerber %SR 展开上限与 draw/flash/
    # region 混合对象计数边界复核。真洞：前向宏
    # 待回填 flash 此前每 flash 只计 1 个对象，
    # 16 flash x 256 实例首定义后回填 16384 角
    # 点绕过 8192 上限，与已定义宏 flash 逐角点
    # 计数分裂。现待回填按 4 角点计，两时序同
    # 边界；region 环点与 pending 混合计数同界。
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX256Y1I20000000J0*%\n"

    def flashes(n):
        return "".join(
            f"X{i * 1000000}Y0D03*\n" for i in range(n))

    # 8 pending x 4 角点 x 256 = 8192 恰界展开，
    # 16 pending 超限降级、只剩基础角点。
    layer = parse_gerber(
        base + "%ADD11M1*%\n" + sr + "D11*\n"
        + flashes(8) + "%SR*%\n"
        "%AMM1*1,1,2,0,0,0*%\n", "top.gtl")
    assert layer.step_repeat_expansion_downgraded_block_count == 0
    assert len(layer.aperture_geometry_bbox_points) == 8192
    layer = parse_gerber(
        base + "%ADD11M1*%\n" + sr + "D11*\n"
        + flashes(16) + "%SR*%\n"
        "%AMM1*1,1,2,0,0,0*%\n", "top.gtl")
    assert layer.step_repeat_expansion_downgraded_block_count == 1
    assert len(layer.aperture_geometry_bbox_points) == 64
    # 已定义宏同边界：8 展开、16 降级。
    for n, down, geom in ((8, 0, 8192), (16, 1, 64)):
        layer = parse_gerber(
            base + "%AMM1*1,1,2,0,0,0*%\n%ADD11M1*%\n"
            + sr + "D11*\n" + flashes(n) + "%SR*%\n",
            "top.gtl")
        assert layer.step_repeat_expansion_downgraded_block_count == down
        assert len(layer.aperture_geometry_bbox_points) == geom
    # 混合计数：4 pending(16 角点) + 16 环点
    # region = 32 x 256 = 8192 恰界展开；5
    # pending 超限整块降级、基础 region 保留。
    ring = [(0, 0), (2, 0), (4, 0), (6, 0), (8, 0),
            (10, 0), (10, 2), (10, 4), (10, 6),
            (10, 8), (10, 10), (8, 10), (6, 10),
            (4, 10), (2, 10), (0, 10)]
    region = ("G36*\nX0Y0D02*\n" + "".join(
        f"X{x * 1000000}Y{y * 1000000}D01*\n"
        for x, y in ring[1:]) + "G37*\n")
    for n, down, regions in ((4, 0, 256), (5, 1, 1)):
        layer = parse_gerber(
            base + "%ADD11M1*%\n" + sr + "D11*\n"
            + "".join(
                f"X{i * 1000000}Y20000000D03*\n"
                for i in range(n))
            + region + "%SR*%\n"
            "%AMM1*1,1,2,0,0,0*%\n", "top.gtl")
        assert layer.step_repeat_expansion_downgraded_block_count == down
        assert len(layer.regions) == regions
    # draw/via 对象计数边界不变：32 段/点 x 256
    # 恰界展开、33 超限降级。
    draws = "".join(
        f"X{i * 1000000}Y0D02*\n"
        f"X{i * 1000000 + 500000}Y0D01*\n"
        for i in range(33))
    layer = parse_gerber(
        "%FSLAX46Y46*%\n%MOMM*%\n%ADD11C,1*%\n"
        "G04 Track Start*\n" + sr + "D11*\n"
        + draws + "%SR*%\n", "top.gtl")
    assert layer.step_repeat_expansion_downgraded_block_count == 1
    assert layer.step_repeat_expanded_track_segment_count == 0
    # 多环 region 累计恰界（UO 交叉残留）：两环
    # 16+16 点累计 32 x 256 = 8192 恰界展开，
    # 16+17 超限降级、基础 region 保留。
    def ring(n, x0):
        pts = [(x0 + i, (i % 2) * 2) for i in range(n)]
        return (f"X{pts[0][0] * 1000000}"
                f"Y{pts[0][1] * 1000000}D02*\n"
                + "".join(
                    f"X{x * 1000000}Y{y * 1000000}D01*\n"
                    for x, y in pts[1:]))

    for second, down, regions in ((16, 0, 256), (17, 1, 1)):
        layer = parse_gerber(
            base + "%ADD11C,1*%\n" + sr + "D11*\nG36*\n"
            + ring(16, 0) + ring(second, 100)
            + "G37*\n%SR*%\n", "top.gtl")
        assert layer.step_repeat_expansion_downgraded_block_count == down
        assert len(layer.regions) == regions
        assert [len(r) for r in layer.regions[0].rings] == [
            16, second]


def test_uq_sr_expansion_ab_template_mixed_object_count_boundary():
    # Round UQ：Gerber %SR 展开上限与 %AB 模板
    # 内混合对象计数边界复核。真洞：模板内
    # flash/draw 操作此前每操作只计 1，bounds
    # 每 flash 实例物化 4 角点、每 draw 实例
    # 物化路径点 x4 角点（弧含采样点）——32
    # flash x 256 物化 32768 角点、32 弧 draw
    # 物化逾百万角点绕过 8192 上限。现按物化
    # 角点计，超限整块降级、模板 bounds 降级
    # unknown；region 环点边界不变。
    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    sr = "%SRX256Y1I20000000J0*%\n"

    def tpl(inner):
        return ("%ABD10*%\n" + inner
                + "%AB*%\nD10*\nX0Y0D03*\n")

    def size(inner):
        layer = parse_gerber(base + tpl(inner), "top.gtl")
        return _aperture_size_mm(layer, 10)

    # flash 8 x 4 角点 x 256 = 8192 恰界展开，
    # 16 超限降级 unknown。
    for n, want in ((8, ((5109.0, 2.0), "")),
                    (16, (None, "unknown_aperture_shape"))):
        inner = ("%ADD11C,2*%\n" + sr + "D11*\n"
                 + "".join(f"X{i * 1000000}Y0D03*\n"
                           for i in range(n)) + "%SR*%\n")
        assert size(inner) == want, n
    # draw 4 x 8 角点 x 256 = 8192 恰界，8 超限。
    for n, want in ((4, ((5105.5, 2.0), "")),
                    (8, (None, "unknown_aperture_shape"))):
        inner = ("%ADD11C,2*%\n" + sr + "D11*\n"
                 + "".join(
                     f"X{i * 1000000}Y0D02*\n"
                     f"X{i * 1000000 + 500000}Y0D01*\n"
                     for i in range(n)) + "%SR*%\n")
        assert size(inner) == want, n
    # 弧 draw 路径点含采样点：单弧 152 角点，
    # X32 展开、X64 超限降级。
    for reps, want in ((32, ((632.0, 7.0), "")),
                       (64, (None, "unknown_aperture_shape"))):
        inner = ("%ADD11C,2*%\n"
                 f"%SRX{reps}Y1I20000000J0*%\n"
                 "D11*\nG75*\nG02*\nX0Y0D02*\n"
                 "X10000000Y0I5000000J0D01*\nG01*\n%SR*%\n")
        assert size(inner) == want, reps
    # 混合计数：4 flash(16 角点) + 16 环点
    # region = 32 x 256 恰界展开；5 flash 超限。
    ring = "".join(
        f"X{i * 1000000}Y{(i % 2) * 2000000}D01*\n"
        for i in range(1, 16))
    for n, want in ((4, ((5116.0, 21.0), "")),
                    (5, (None, "unknown_aperture_shape"))):
        inner = ("%ADD11C,2*%\n" + sr + "D11*\n"
                 + "".join(
                     f"X{i * 1000000}Y20000000D03*\n"
                     for i in range(n))
                 + "G36*\nX0Y0D02*\n" + ring
                 + "G37*\n%SR*%\n")
        assert size(inner) == want, n
    # region 单独环点边界不变：32 恰界、33 超限。
    for n, want in ((32, ((5131.0, 2.0), "")),
                    (33, (None, "unknown_aperture_shape"))):
        pts = "".join(
            f"X{i * 1000000}Y{(i % 2) * 2000000}D01*\n"
            for i in range(1, n))
        inner = ("%ADD11C,2*%\n" + sr + "D11*\n"
                 "G36*\nX0Y0D02*\n" + pts + "G37*\n%SR*%\n")
        assert size(inner) == want, n


def test_ur_nested_ab_flash_draw_bounds_materialization_count():
    # Round UR：%AB 模板内嵌套 %AB flash/draw
    # bounds 物化计数与 %SR 展开上限组合复核。
    # 真洞：嵌套 flash/draw 每操作重解析内层
    # 模板并重物化全部角点——外层 SR256 实例
    # flash 内层（内层 8 flash x SR256 恰界
    # 8192 角点）物化逾 200 万角点、解析逾
    # 6 秒，各层单独均未超上限、组合绕过。现
    # 操作 bounds 按编号记忆，同编号只算一次，
    # 几何口径不变。
    from geotruth import check4 as check4_module

    base = "%FSLAX46Y46*%\n%MOMM*%\nG04 Pad Start*\n"
    inner = ("%ADD12C,2*%\n%SRX256Y1I20000000J0*%\n"
             "D12*\n"
             + "".join(f"X{i * 1000000}Y0D03*\n"
                       for i in range(8)) + "%SR*%\n")

    def make(operation):
        outer = ("%ABD11*%\n" + inner + "%AB*%\n"
                 "%SRX256Y1I30000000J0*%\nD11*\n"
                 + operation + "%SR*%\n")
        return (base + "%ABD10*%\n" + outer
                + "%AB*%\nD10*\nX0Y0D03*\n")

    original = check4_module.parse_gerber
    for operation, want, want_calls in (
            ("X0Y0D03*\n", ((12759.0, 2.0), ""), 3),
            ("X0Y0D02*\nX1000000Y0D01*\n",
             ((12760.0, 2.0), ""), 2)):
        calls = []

        def counting(text, path, **kwargs):
            if path == "aperture-block":
                calls.append(path)
            return original(text, path, **kwargs)

        check4_module.parse_gerber = counting
        try:
            layer = original(make(operation), "top.gtl")
            assert _aperture_size_mm(layer, 10) == want
        finally:
            check4_module.parse_gerber = original
        # 外层模板解析 1 次 + 内层模板解析 1-2 次
        # （flash 另有外层子解析几何展开 1 次）；
        # 此前内层随 256 实例逐次重解析。
        assert len(calls) == want_calls, calls


def test_us_nested_ab_redefinition_bounds_memo_timing():
    # Round US：%AB 模板内嵌套 %AB 重定义与 bounds
    # 记忆失效时序组合复核。探针全口径正确 pin：
    # 模板内嵌套同号重定义（flash 前后）走 UL 时序
    # 降级 unknown 不猜；主层重定义 ABD/父层标准/
    # 嵌套所引父层光圈后再次 flash，bbox 角点按
    # flash 时几何（缓存失效重算），尺寸按终表；
    # 主层同号 ABD 定义不污染模板内嵌套定义；
    # 宏重定义不回溯快照。
    head = "%FSLAX46Y46*%\n%MOMM*%\n"

    def run(text):
        layer = parse_gerber(head + text, "t.gbr")
        return layer, _aperture_size_mm(layer, 11)

    nested = ("%ABD11*%\n%ABD12*%\n%ADD10C,2*%\nD10*\n"
              "X0Y0D03*\n%AB*%\nD12*\nX0Y0D03*\n%AB*%\n")
    main12 = ("%ABD12*%\n%ADD10C,8*%\nD10*\nX0Y0D03*\n%AB*%\n")
    # 模板内嵌套重定义：时序歧义整块降级。
    _layer, size = run(
        "%ABD11*%\n%ABD12*%\n%ADD10C,2*%\nD10*\nX0Y0D03*\n"
        "%AB*%\nD12*\nX10000000Y0D03*\n"
        "%ABD12*%\n%ADD10C,8*%\nD10*\nX0Y0D03*\n%AB*%\n"
        "D12*\nX20000000Y0D03*\n%AB*%\nD11*\nX0Y0D03*\nM02*\n")
    assert size == (None, "unknown_aperture_shape"), size
    # 主层重定义 ABD11：两 flash 角点各按当时几何。
    layer, size = run(
        "%ABD11*%\n%ADD10C,2*%\nD10*\nX0Y0D03*\n%AB*%\n"
        "D11*\nX0Y0D03*\n"
        "%ABD11*%\n%ADD10C,8*%\nD10*\nX0Y0D03*\n%AB*%\n"
        "D11*\nX20000000Y0D03*\nM02*\n")
    assert size == ((8.0, 8.0), "")
    assert layer.aperture_geometry_bbox_points == (
        (-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0),
        (16.0, -4.0), (16.0, 4.0), (24.0, -4.0), (24.0, 4.0))
    # 父层标准光圈重定义：模板 flash 角点随之更新。
    layer, size = run(
        "%ADD12C,2*%\n%ABD11*%\nD12*\nX0Y0D03*\n%AB*%\n"
        "D11*\nX0Y0D03*\n%ADD12C,8*%\n"
        "D11*\nX20000000Y0D03*\nM02*\n")
    assert size == ((8.0, 8.0), "")
    assert layer.aperture_geometry_bbox_points[-1] == (24.0, 4.0)
    # 主层同号 ABD12 不污染嵌套定义（flash 前后同）。
    for text in (nested + main12 + "D11*\nX0Y0D03*\nM02*\n",
                 nested + "D11*\nX0Y0D03*\n" + main12
                 + "D11*\nX20000000Y0D03*\nM02*\n"):
        layer, size = run(text)
        assert size == ((2.0, 2.0), ""), size
        assert max(p[0] for p in
                   layer.aperture_geometry_bbox_points) <= 21.0
    # 宏重定义不回溯：模板尺寸恒首定义快照。
    _layer, size = run(
        "%AMM1*1,1,2,0,0,0*%\n%ADD12M1*%\n"
        "%ABD11*%\nD12*\nX0Y0D03*\n%AB*%\n"
        "D11*\nX0Y0D03*\n%AMM1*1,1,8,0,0,0*%\n"
        "D11*\nX20000000Y0D03*\nM02*\n")
    assert size == ((2.0, 2.0), "")


def test_ut_check4_kicad_source_routing():
    # Round UT：check4 对 .kicad_pcb 此前落入记录
    # 解析，源器件/焊盘/孔静默为零、BOM/PnP/钻孔
    # 全报 EXTRA。现走 kicad 直解建 PcbModel：位号
    # U1/C1/J1、孔 4、铜层按类型映射 Top/Bottom。
    accident = (Path(__file__).parent / "fixtures"
                / "kicad" / "sht40-bare-accident.kicad_pcb")
    model = load_pcb(accident)
    assert sorted(c.designator
                  for c in model.components.values()) == [
        "C1", "J1", "U1"]
    assert len(model.holes) == 4
    assert {info["layerType"]
            for info in model.layers.values()} == {
        "top", "bottom"}
    out = cli.check4(str(PRODUCTION), str(accident))
    assert out["source"]["designators"] == ["C1", "J1", "U1"]
    assert out["source"]["hole_count"] == 4
    assert all(c["mapped"] for c in out["copper_layers"])
    kinds = [f["kind"] for f in out["findings"]]
    # 源器件在场：BOM 缺源器件与多源器件双向报，
    # 不再是源零器件的单向全 EXTRA。
    assert "BOM_DEVICE_MISSING" in kinds
    assert "BOM_DEVICE_EXTRA" in kinds


def test_vq_dnp_exclude_bom_pickplace_reconciliation():
    # Round VQ：KiCad dnp/in_bom 标志与 check4
    # BOM 对账披露。合成证明改前：footprint
    # (attr smd dnp) 与 (attr smd
    # exclude_from_bom exclude_from_pos_files)
    # 整段忽略，BOM/坐标文件合法缺席照报
    # BOM_DEVICE_MISSING/PICKPLACE_DEVICE_
    # MISSING 假 HARD。现 attr 绑定入模：合法
    # 缺席不报、位号入 excluded_designators
    # 动态披露；exclude_from_bom 器件出现在
    # BOM 报 BOM_DEVICE_EXCLUDED、
    # exclude_from_pos_files 出现在坐标文件报
    # PICKPLACE_DEVICE_EXCLUDED；dnp 出现在
    # BOM/坐标文件只披露不报（BOM 标注 DNP
    # 合法）。未知/重复 attr token 计数披露。
    def footprint(ref, x, attr):
        return (
            f'(footprint "R_0603" (layer "F.Cu") '
            f'(at {x} 0) (attr {attr}) '
            f'(fp_text reference "{ref}" (at 0 0) '
            f'(layer "F.SilkS")) '
            f'(pad "1" smd rect (at 0 0) (size 1 1) '
            f'(layers "F.Cu") (net 1 "GND"))) ')

    pcb = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") '
        + footprint("R1", 0, "smd dnp")
        + footprint("R2", 5, "smd exclude_from_bom "
                    "exclude_from_pos_files")
        + footprint("R3", 10, "smd")
        + footprint("R4", 15, "smd bogus dnp dnp")
        + ")")

    def run(bom_rows, pnp_rows):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.kicad_pcb"
            path.write_text(pcb, encoding="utf-8")
            prod = Path(tmp) / "prod"
            prod.mkdir()
            (prod / "BOM_x.csv").write_text(
                "Designator,Quantity\n" + bom_rows,
                encoding="utf-8")
            (prod / "PickAndPlace_x.csv").write_text(
                "Designator,Mid X,Mid Y\n" + pnp_rows,
                encoding="utf-8")
            return cli.check4(str(prod), str(path)), \
                cli.scan(str(path))

    # 合法缺席：零 finding，排除位号动态披露；
    # scan 放置表带标志，未知/重复 attr 计数。
    result, scan = run("R3,1\n", "R3,10,0\n")
    assert result["findings"] == [], result["findings"]
    assert result["excluded_designators"] == {
        "bom_missing_excluded": ["R1", "R2", "R4"],
        "pickplace_missing_excluded": ["R1", "R2", "R4"],
    }, result.get("excluded_designators")
    assert "bom_device_excluded" not in result["summary"]
    placements = {p["reference"]: p
                  for p in scan["placements"]}
    assert placements["R1"]["dnp"] is True
    assert placements["R2"]["exclude_from_bom"] is True
    assert placements["R2"][
        "exclude_from_pos_files"] is True
    assert "dnp" not in placements["R3"]
    assert scan["footprint_unknown_attr_count"] == 2
    # 排除器件出现在生产包：报 EXCLUDED；
    # dnp 出现在 BOM/坐标文件只披露不报。
    result, _scan = run(
        "R1,1\nR2,1\nR3,1\n", "R1,0,0\nR2,5,0\nR3,10,0\n")
    kinds = sorted(f["kind"] for f in result["findings"])
    assert kinds == ["BOM_DEVICE_EXCLUDED",
                     "PICKPLACE_DEVICE_EXCLUDED"], kinds
    assert result["summary"]["bom_device_excluded"] == 1
    assert result["summary"][
        "pickplace_device_excluded"] == 1
    assert result["excluded_designators"] == {
        "bom_missing_excluded": ["R4"],
        "pickplace_missing_excluded": ["R4"],
        "dnp_in_bom": ["R1"],
        "dnp_in_pickplace": ["R1"],
    }, result.get("excluded_designators")


if __name__ == "__main__":
    _tests = [
        fn for name, fn in sorted(globals().items())
        if name.startswith("test_") and callable(fn)
    ]
    for _test in _tests:
        _test()
    print(f"{len(_tests)} check4 tests passed")
