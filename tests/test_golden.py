"""Demo 语料回归基线（golden counts）。

本文件冻结现有 Demo/PCB 语料上四项检查的关键计数，而不是逐字固化输出：
路径、JSON 字段顺序、浮点内部序列化等实现细节不应造成失败；但凡是会改变
几何/声明计数的实现，例如线段、过孔、焊盘、合法器件、报错条数，都必须让这些
断言失败。后续几何改造的差异应通过这组计数暴露；若确实要改基线，单独提交并
说明原因，不能为了让测试通过而放宽断言。

运行：python -m pytest tests/ -q，或逐个调用 test_*（仓库当前也兼容无 pytest
的纯 Python runner）。
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import cli


DEMO_SCHEMATIC = Path(__file__).parent / "fixtures" / "demo" / "P1.esch2"
WIRED_PCB = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"
PRODUCTION_PACK = Path(__file__).parent / "fixtures" / "production"


def test_golden_check1_clean_demo_zero_findings():
    result = cli.check1(str(DEMO_SCHEMATIC))
    assert len(result["findings"]) == 0, result["findings"]
    assert result["findings"] == [], result["findings"]


def test_golden_check2_baseline_component_and_summary_counts():
    result = cli.check2(str(DEMO_SCHEMATIC), str(WIRED_PCB))
    assert result["matched"] == 2
    assert len(result["components"]) == 2
    assert Counter(component["designator"]
                   for component in result["components"]) == Counter({"D1": 1, "R1": 1})
    assert len(result["findings"]) == 0
    assert result["summary"]["error_findings"] == 0
    assert result["summary"]["info_findings"] == 0
    assert result["summary"]["no_reference"] == 0
    assert result["coverage"]["schematic_instances"] == 5
    assert result["coverage"]["physical_components_matched"] == 2
    assert result["coverage"]["schematic_instances_without_pcb"] == 3
    assert result["coverage"]["pcb_components_without_schematic"] == 0
    assert result["coverage"]["reference_entries"] == 4
    assert result["coverage"]["matched_components_with_reference"] == 2
    pin_counts = {
        component["designator"]: (len(component["symbol_pins"]),
                                  len(component["pcb_pads"]))
        for component in result["components"]
    }
    assert pin_counts == {"D1": (2, 2), "R1": (2, 2)}


def test_golden_check3_element_and_finding_counts():
    result = cli.check3(str(WIRED_PCB))
    assert result["min_spacing"] == 6.0
    assert result["elements"] == 12
    assert result["element_counts"] == {"LINE": 7, "VIA": 1, "PAD": 4}
    assert len(result["findings"]) == 0, result["findings"]

    # 临时抬高阈值：只应暴露这块真实语料里已知的一处 9.569 mil 接近项。
    near = cli.check3(str(WIRED_PCB), min_spacing=10.0)
    assert near["min_spacing"] == 10.0
    assert Counter(finding["kind"] for finding in near["findings"]) == Counter({
        "SPACING_VIOLATION": 1,
    }), near["findings"]
    assert abs(near["findings"][0]["detail"]["clearance"] - 9.569) < 1e-3


def test_golden_check4_production_package_counts():
    result = cli.check4(str(PRODUCTION_PACK), str(WIRED_PCB))
    assert len(result["findings"]) == 0, result["findings"]
    assert result["summary"]["total_findings"] == 0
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
    }, result["summary"]

    assert result["source"]["pad_count"] == 4
    assert result["source"]["hole_count"] == 1
    assert result["top_layer"]["counts"] == {
        "pad_strokes": 2,
        "pad_endpoints": 4,
        "via_points": 1,
        "track_segments": 9,
    }
    pad_comparison = result["pad_comparison"]
    assert pad_comparison["pad_endpoint_count"] == 4
    assert pad_comparison["source_pad_count"] == 4
    assert pad_comparison["candidate_count"] == 4
    assert pad_comparison["missing_count"] == 0
    assert pad_comparison["extra_count"] == 0

    assert result["package"]["bom"]["row_count"] == 2
    assert result["package"]["pick_and_place"]["row_count"] == 2
    drill_holes = result["package"]["drill"]["holes"]
    assert len(drill_holes) == 1, drill_holes
    assert drill_holes[0]["diameter_mm"] == 0.508
