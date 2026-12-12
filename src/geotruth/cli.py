"""命令行入口：geotruth scan|check1|check2|check3|check4 <源文件/生产包>

scan：记录类型清单 + 器件放置表（JSON）。
check1：检查①（网络名与几何连通一致性），输出 Finding 列表（JSON）。
check2：检查②（符号引脚 ↔ 封装焊盘 ↔ 参照表引脚定义三方映射），
         JSON 输出；参数为 <file.esch2> <file.epcb2>。
check3：检查③（PCB 异网几何间距 / 短路扫描），输出 Finding 列表（JSON）；
        可用 ``--min-spacing N`` 覆盖默认最小间距阈值（mil）。
check4：检查④（生产包一致性对账），输出 Finding 列表与覆盖范围（JSON）；
        可用 ``--tolerance MM`` 覆盖默认线性容差。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .check1 import check_connectivity
from .check2 import check_pin_mapping
from .check3 import DEFAULT_MIN_SPACING, check_spacing, load_elements, summarize_elements
from .check4 import DEFAULT_TOLERANCE_MM, check_production
from .extract import placements
from .parse import inventory


def scan(path: str) -> dict:
    p = Path(path)
    return {
        "file": str(p),
        "inventory": inventory(p),
        "placements": [vars(x) for x in placements(p)],
    }


def check1(path: str) -> dict:
    p = Path(path)
    return {
        "file": str(p),
        "findings": [f.to_dict() for f in check_connectivity(p)],
    }


def check2(schematic_path: str, pcb_path: str) -> dict:
    return check_pin_mapping(schematic_path, pcb_path)


def check3(path: str, min_spacing: float = DEFAULT_MIN_SPACING) -> dict:
    p = Path(path)
    elements = load_elements(p)
    findings = check_spacing(p, min_spacing)
    return {
        "file": str(p),
        "min_spacing": min_spacing,
        "elements": len(elements),
        "element_counts": summarize_elements(elements),
        "findings": [f.to_dict() for f in findings],
    }


def check4(production_dir: str, pcb_path: str,
           tolerance_mm: float = DEFAULT_TOLERANCE_MM) -> dict:
    return check_production(production_dir, pcb_path,
                            tolerance_mm=tolerance_mm)


def _parse_tolerance(rest: list[str]) -> float | None:
    """解析 check4 的可选 --tolerance（mm）；语法不合法返回 None。"""
    if not rest:
        return DEFAULT_TOLERANCE_MM
    if len(rest) == 2 and rest[0] in ("--tolerance", "-t"):
        try:
            return float(rest[1])
        except ValueError:
            return None
    if len(rest) == 1 and rest[0].startswith("--tolerance="):
        try:
            return float(rest[0].split("=", 1)[1])
        except ValueError:
            return None
    return None


def _parse_min_spacing(rest: list[str]) -> float | None:
    """解析 check3 的可选 --min-spacing 参数；语法不合法返回 None。"""
    if not rest:
        return DEFAULT_MIN_SPACING
    if len(rest) == 2 and rest[0] in ("--min-spacing", "-s"):
        try:
            return float(rest[1])
        except ValueError:
            return None
    if len(rest) == 1 and rest[0].startswith("--min-spacing="):
        try:
            return float(rest[0].split("=", 1)[1])
        except ValueError:
            return None
    return None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "scan":
        if len(argv) != 2:
            print("usage: geotruth scan <file.esch2|file.epcb2>", file=sys.stderr)
            return 2
        print(json.dumps(scan(argv[1]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check1":
        if len(argv) != 2:
            print("usage: geotruth check1 <file.esch2>", file=sys.stderr)
            return 2
        print(json.dumps(check1(argv[1]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check2":
        if len(argv) != 3:
            print("usage: geotruth check2 <file.esch2> <file.epcb2>",
                  file=sys.stderr)
            return 2
        print(json.dumps(check2(argv[1], argv[2]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check3":
        if len(argv) < 2:
            print("usage: geotruth check3 <file.epcb2> [--min-spacing N]",
                  file=sys.stderr)
            return 2
        min_spacing = _parse_min_spacing(argv[2:])
        if min_spacing is None:
            print("usage: geotruth check3 <file.epcb2> [--min-spacing N]",
                  file=sys.stderr)
            return 2
        print(json.dumps(check3(argv[1], min_spacing), ensure_ascii=False,
                         indent=2))
        return 0
    if argv and argv[0] == "check4":
        if len(argv) < 3:
            print("usage: geotruth check4 <production_dir> <file.epcb2> "
                  "[--tolerance MM]", file=sys.stderr)
            return 2
        tolerance = _parse_tolerance(argv[3:])
        if tolerance is None:
            print("usage: geotruth check4 <production_dir> <file.epcb2> "
                  "[--tolerance MM]", file=sys.stderr)
            return 2
        print(json.dumps(check4(argv[1], argv[2], tolerance), ensure_ascii=False,
                         indent=2))
        return 0
    print("usage: geotruth scan <file.esch2|file.epcb2>\n"
          "       geotruth check1 <file.esch2>\n"
          "       geotruth check2 <file.esch2> <file.epcb2>\n"
          "       geotruth check3 <file.epcb2> [--min-spacing N]\n"
          "       geotruth check4 <production_dir> <file.epcb2> [--tolerance MM]",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
