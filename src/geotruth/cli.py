"""命令行入口：geotruth scan|check1|check2|check3|check4 <源文件/生产包>

scan：记录类型清单 + 器件放置表（JSON）。
check1：检查①（网络名与几何连通一致性），输出 Finding 列表（JSON）。
check2：检查②（符号引脚 ↔ 封装焊盘 ↔ 参照表引脚定义三方映射），
         JSON 输出；参数为 <file.esch2> <file.epcb2>。
check3：检查③（PCB 异网几何间距 / 短路扫描），输出 Finding 列表（JSON）；
        可用 ``--min-spacing N`` 覆盖默认最小间距阈值（mil），可用
        ``--pour-clearance N`` 覆盖 POUR anti-pad 假设宽度（mil）。
check4：检查④（生产包一致性对账），输出 Finding 列表与覆盖范围（JSON）；
        可用 ``--tolerance MM`` 覆盖默认线性容差。
report：对 PCB 源文件内部跑 check3 并渲染自包含单文件 HTML 报告
        （内嵌 CSS/JS/SVG，零外部资源）；``-o out.html`` 指定输出路径，
        阈值参数与 check3 相同。
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from pathlib import Path

from .check1 import check_connectivity
from .check2 import check_pin_mapping
from .check3 import (
    DEFAULT_MIN_SPACING,
    DEFAULT_POUR_CLEARANCE,
    check_spacing,
    disclose_foreign_lt4_clusters,
    load_elements,
    summarize_dispositions,
    summarize_elements,
    summarize_spacing_bands,
)
from .check4 import DEFAULT_TOLERANCE_MM, check_production
from .extract import placements
from .parse import inventory
from .report_html import build_report, count_levels


def _add_malformed_transform_keys(result: dict,
                                  stats: dict[str, int]) -> dict:
    # 畸形变换输入只计数披露、不猜几何：非零才带动态键，
    # 零畸形输出与严格化前逐字节一致。
    for key in ("malformed_rotation_inputs", "malformed_mirror_inputs",
                "malformed_placement_part_id_inputs",
                "malformed_placement_coordinate_inputs",
                "malformed_check1_attr_parent_id_inputs",
                "malformed_check1_attr_key_inputs",
                "malformed_check1_pin_part_id_inputs",
                "malformed_check1_component_head_id_inputs",
                "malformed_check1_component_part_id_inputs",
                "malformed_check1_line_group_inputs",
                "malformed_check1_line_endpoint_inputs",
                "malformed_check1_pin_coordinate_inputs",
                "malformed_check1_component_coordinate_inputs",
                "malformed_check1_designator_inputs",
                "malformed_check1_global_net_name_inputs",
                "malformed_check1_degenerate_line_inputs",
                "duplicate_check1_component_head_id_inputs",
                "duplicate_check1_attr_inputs",
                "check1_instances_without_pin_template",
                "unhandled_y_axis_direction_inputs",
                "malformed_pad_angle_inputs",
                "malformed_position_inputs",
                "malformed_pad_center_inputs",
                "malformed_pad_size_inputs",
                "malformed_pad_hole_inputs",
                "malformed_via_center_inputs",
                "malformed_via_diameter_inputs",
                "malformed_line_endpoint_inputs",
                "malformed_line_width_inputs",
                "malformed_path_token_inputs",
                "malformed_layer_id_inputs",
                "malformed_check3_pad_num_inputs",
                "malformed_check3_padnet_number_inputs",
                "malformed_check3_padnet_pad_id_inputs",
                "malformed_check3_padnet_component_id_inputs",
                "malformed_check3_padnet_pad_net_inputs",
                "malformed_check3_net_name_inputs",
                "malformed_check3_layer_type_inputs",
                "malformed_check3_doc_type_inputs",
                "malformed_check3_pad_type_inputs",
                "malformed_check3_attr_key_inputs",
                "malformed_check3_attr_parent_id_inputs",
                "malformed_check3_attr_value_inputs",
                "malformed_check3_pad_plated_inputs",
                "malformed_check3_doc_uuid_inputs",
                "malformed_check3_component_id_inputs",
                "malformed_check3_component_inputs",
                "malformed_check3_pad_id_inputs",
                "malformed_check3_line_id_inputs",
                "malformed_check3_via_id_inputs",
                "malformed_check3_poly_id_inputs",
                "malformed_record_lines",
                "malformed_record_duplicate_keys",
                "malformed_record_nonfinite_constants",
                "duplicate_placement_inputs",
                "placement_label_conflicts",
                "symbol_template_conflicts",
                "symbol_model_conflicts",
                "malformed_degenerate_polygon_inputs",
                "intersecting_polygon_ring_inputs",
                "kicad_sch_bus_segments",
                "kicad_sch_sheet_instances",
                "kicad_sch_malformed_wire_points",
                "kicad_sch_duplicate_properties",
                "kicad_sch_power_without_net_name",
                "kicad_sch_malformed_mirror_inputs"):
        if stats.get(key):
            result[key] = stats[key]
    return result


def scan(path: str) -> dict:
    p = Path(path)
    if p.suffix.lower() == ".kicad_pcb":
        # KiCad 路由（Round UT）：scan 此前落入记录
        # 解析，inventory 空、placements 空（只带
        # malformed_record_lines），与 check3 同类
        # 静默零元素。现走 kicad 直解：inventory
        # 为板级计数、placements 为 footprint 放置
        # （part_id 为位号、缺失回退封装名，坐标
        # mm 明示 units），zone 披露计数非零动态
        # 入结果，零计数不虚构键。
        from .kicad import ZONE_DISCLOSURE_KEYS, \
            parse_kicad_pcb, summarize_board
        board = parse_kicad_pcb(p)
        summary = summarize_board(board)
        result = {
            "file": str(p),
            "units": "mm",
            "inventory": {
                "footprints": len(board.footprints),
                "pads": summary["pads"],
                "traces": summary["traces"],
                "vias": summary["vias"],
                "zones": len(board.zones),
                "nets": summary["nets"],
                "copper_layers": summary["copper_layers"],
            },
            "placements": [
                {
                    "part_id": fp.reference or fp.name,
                    "footprint": fp.name,
                    "reference": fp.reference,
                    "x": fp.at.x,
                    "y": fp.at.y,
                    "rotation": fp.angle,
                    "mirror": fp.mirrored,
                    "layer": fp.layer,
                }
                for fp in board.footprints
            ],
        }
        for key in ZONE_DISCLOSURE_KEYS:
            if key in summary:
                result[key] = summary[key]
        return result
    stats = {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0,
             "malformed_placement_part_id_inputs": 0,
             "malformed_placement_coordinate_inputs": 0}
    result = {
        "file": str(p),
        "inventory": inventory(p),
        "placements": [vars(x) for x in placements(p, stats)],
    }
    return _add_malformed_transform_keys(result, stats)


def check1(path: str) -> dict:
    p = Path(path)
    stats = {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0,
             "malformed_check1_attr_parent_id_inputs": 0,
             "malformed_check1_attr_key_inputs": 0,
             "malformed_check1_pin_part_id_inputs": 0,
             "malformed_check1_component_head_id_inputs": 0,
             "malformed_check1_component_part_id_inputs": 0,
             "malformed_check1_line_group_inputs": 0,
             "malformed_check1_line_endpoint_inputs": 0,
             "malformed_check1_pin_coordinate_inputs": 0,
             "malformed_check1_component_coordinate_inputs": 0,
             "malformed_check1_designator_inputs": 0,
             "malformed_check1_global_net_name_inputs": 0}
    result = {
        "file": str(p),
        "findings": [f.to_dict() for f in check_connectivity(p, stats)],
    }
    return _add_malformed_transform_keys(result, stats)


def check2(schematic_path: str, pcb_path: str) -> dict:
    return check_pin_mapping(schematic_path, pcb_path)


def check3(path: str, min_spacing: float = DEFAULT_MIN_SPACING,
           pour_clearance: float = DEFAULT_POUR_CLEARANCE) -> dict:
    p = Path(path)
    stats = {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0,
             "malformed_pad_angle_inputs": 0,
             "malformed_position_inputs": 0,
             "malformed_pad_center_inputs": 0,
             "malformed_pad_size_inputs": 0,
             "malformed_pad_hole_inputs": 0,
             "malformed_via_center_inputs": 0,
             "malformed_via_diameter_inputs": 0,
             "malformed_line_endpoint_inputs": 0,
             "malformed_line_width_inputs": 0,
             "malformed_path_token_inputs": 0,
             "malformed_layer_id_inputs": 0,
             "malformed_check3_pad_num_inputs": 0,
             "malformed_check3_padnet_number_inputs": 0,
             "malformed_check3_padnet_pad_id_inputs": 0,
             "malformed_check3_padnet_component_id_inputs": 0,
             "malformed_check3_padnet_pad_net_inputs": 0,
             "malformed_check3_net_name_inputs": 0,
             "malformed_check3_layer_type_inputs": 0,
             "malformed_check3_doc_type_inputs": 0,
             "malformed_check3_pad_type_inputs": 0,
             "malformed_check3_attr_key_inputs": 0,
             "malformed_check3_attr_parent_id_inputs": 0,
             "malformed_check3_attr_value_inputs": 0,
             "malformed_check3_pad_plated_inputs": 0,
             "malformed_check3_doc_uuid_inputs": 0,
             "malformed_check3_component_id_inputs": 0,
             "malformed_check3_component_inputs": 0,
             "malformed_check3_pad_id_inputs": 0,
             "malformed_check3_line_id_inputs": 0,
             "malformed_check3_via_id_inputs": 0,
             "malformed_check3_poly_id_inputs": 0}
    if p.suffix.lower() == ".kicad_pcb":
        # KiCad 路由（Round US）：.kicad_pcb 此前落入
        # .epcb2 记录解析，整板静默零元素零 finding
        # （README 验收用例 1 实测 elements=0 对期望
        # 2 条 HARD）。现按后缀走 kicad 直解进同一
        # check3 判定，输出 schema 不变；zone 披露
        # 计数非零时动态入结果（同 summarize_board
        # 口径），零计数不虚构键。
        from .kicad import ZONE_DISCLOSURE_KEYS, \
            check_board, parse_kicad_pcb, summarize_board
        board = parse_kicad_pcb(p)
        elements = board.to_check3_elements()
        findings = check_board(board, min_spacing, pour_clearance)
        disposition = summarize_dispositions(findings)
        result = {
            "file": str(p),
            "min_spacing": min_spacing,
            "pour_clearance": pour_clearance,
            "elements": len(elements),
            "element_counts": summarize_elements(elements),
            "raw_hard": disposition["raw_hard"],
            "dispositioned_hard": disposition["dispositioned_hard"],
            "hard_downgrades": disposition["hard_downgrades"],
            "disposition_counts": disposition["dispositions"],
            "spacing_bands": summarize_spacing_bands(findings),
            "findings": [f.to_dict() for f in findings],
        }
        disclose_foreign_lt4_clusters(result, findings)
        board_summary = summarize_board(board)
        for key in ZONE_DISCLOSURE_KEYS:
            if key in board_summary:
                result[key] = board_summary[key]
        return result
    elements = load_elements(p)
    # stats 只传 check_spacing 一处：本函数对同一文件加载两次，
    # 两处都传会把同一畸形值双计。
    findings = check_spacing(p, min_spacing, pour_clearance, stats=stats)
    disposition = summarize_dispositions(findings)
    result = {
        "file": str(p),
        "min_spacing": min_spacing,
        "pour_clearance": pour_clearance,
        "elements": len(elements),
        "element_counts": summarize_elements(elements),
        "raw_hard": disposition["raw_hard"],
        "dispositioned_hard": disposition["dispositioned_hard"],
        "hard_downgrades": disposition["hard_downgrades"],
        "disposition_counts": disposition["dispositions"],
        "spacing_bands": summarize_spacing_bands(findings),
        "findings": [f.to_dict() for f in findings],
    }
    disclose_foreign_lt4_clusters(result, findings)
    return _add_malformed_transform_keys(result, stats)


def check4(production_dir: str, pcb_path: str,
           tolerance_mm: float = DEFAULT_TOLERANCE_MM) -> dict:
    return check_production(production_dir, pcb_path,
                            tolerance_mm=tolerance_mm)


def _parse_nonnegative_finite(text: str) -> float | None:
    """解析 CLI 数值参数：须为非负有限数，否则 None（用法错误）。

    ``float()`` 本身放行 inf/nan 与溢出串（``1e999``、超长数字串
    均得 inf）：此前 tolerance 放行后 check_production 的
    ValueError 裸抛 traceback、min-spacing inf 在网格分桶裸抛、
    nan 则静默变 0 阈值且 JSON 输出 NaN（Round RK 实测）。
    负值同归用法错误，与 check3 既有 ``value < 0`` 口径一致；
    超大有限值（如 1e308）是用户显式阈值，照常放行。
    """
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0.0:
        return None
    return value


def _parse_tolerance(rest: list[str]) -> float | None:
    """解析 check4 的可选 --tolerance（mm）；语法不合法返回 None。"""
    if not rest:
        return DEFAULT_TOLERANCE_MM
    if len(rest) == 2 and rest[0] in ("--tolerance", "-t"):
        return _parse_nonnegative_finite(rest[1])
    if len(rest) == 1 and rest[0].startswith("--tolerance="):
        return _parse_nonnegative_finite(rest[0].split("=", 1)[1])
    return None


def _parse_check3_options(rest: list[str]) -> tuple[float | None, float | None]:
    """Parse check3's optional spacing / pour-keepout thresholds."""
    min_spacing = DEFAULT_MIN_SPACING
    pour_clearance = DEFAULT_POUR_CLEARANCE
    i = 0
    while i < len(rest):
        token = rest[i]
        if token in ("--min-spacing", "-s", "--pour-clearance",
                     "--pour-clear", "-p"):
            if i + 1 >= len(rest) or rest[i + 1].startswith("--"):
                return None, None
            value = _parse_nonnegative_finite(rest[i + 1])
            if value is None:
                return None, None
            if token in ("--min-spacing", "-s"):
                min_spacing = value
            else:
                pour_clearance = value
            i += 2
            continue
        if token.startswith("--min-spacing="):
            value = _parse_nonnegative_finite(token.split("=", 1)[1])
            if value is None:
                return None, None
            min_spacing = value
            i += 1
            continue
        if token.startswith("--pour-clearance="):
            value = _parse_nonnegative_finite(token.split("=", 1)[1])
            if value is None:
                return None, None
            pour_clearance = value
            i += 1
            continue
        return None, None
    return min_spacing, pour_clearance


def _parse_min_spacing(rest: list[str]) -> float | None:
    """解析 check3 的可选 --min-spacing 参数；语法不合法返回 None。"""
    if not rest:
        return DEFAULT_MIN_SPACING
    if len(rest) == 2 and rest[0] in ("--min-spacing", "-s"):
        return _parse_nonnegative_finite(rest[1])
    if len(rest) == 1 and rest[0].startswith("--min-spacing="):
        return _parse_nonnegative_finite(rest[0].split("=", 1)[1])
    return None


def _parse_report_options(rest: list[str]) -> tuple[str | None, float | None, float | None]:
    """解析 report 的 -o/--output 与 check3 同款阈值参数。"""
    output: str | None = None
    threshold_rest: list[str] = []
    i = 0
    while i < len(rest):
        token = rest[i]
        if token in ("-o", "--output"):
            # 重复 -o 此前静默后写胜、"-" 静默建名为 "-"
            # 的文件（Round TK）：均归用法错误。
            if i + 1 >= len(rest) or output is not None \
                    or rest[i + 1] == "-":
                return None, None, None
            output = rest[i + 1]
            i += 2
            continue
        if token.startswith("--output="):
            if output is not None or token == "--output=-":
                return None, None, None
            output = token.split("=", 1)[1]
            i += 1
            continue
        threshold_rest.append(token)
        i += 1
    if not output:
        return None, None, None
    min_spacing, pour_clearance = _parse_check3_options(threshold_rest)
    return output, min_spacing, pour_clearance


def report(path: str, output: str,
           min_spacing: float = DEFAULT_MIN_SPACING,
           pour_clearance: float = DEFAULT_POUR_CLEARANCE) -> dict:
    """跑 check3 并写单文件 HTML 报告，返回摘要（供 CLI 打印）。"""
    out = Path(output)
    # 输出与输入同文件此前 rc=0 直接覆盖源工程（Round TK
    # 合成证明：-o 指向 .epcb2 本身源文件被 HTML 冲掉）；
    # 符号链接/相对路径变体经 resolve 与 samefile 双判。
    src = Path(path)
    if out.resolve() == src.resolve() or (
            out.exists() and src.exists() and out.samefile(src)):
        raise OSError(f"report output would overwrite input: {output}")
    result, text = build_report(path, min_spacing, pour_clearance)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    # 原子写：同目录临时文件 + replace，中途失败不截断
    # 既有报告；编码恒 UTF-8（与 report_html 声明一致）。
    # 临时名 mkstemp 唯一（Round TL，TK 交叉残留）：固定
    # "<out>.tmp" 此前可被预置符号链接劫持、写穿目标文件，
    # 并发同输出亦互相截断。
    fd, tmp_name = tempfile.mkstemp(
        dir=str(out.parent), prefix=out.name + ".", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        # mkstemp 恒 0600（Round TM，TL 交叉残留）：replace 后
        # 报告权限被收紧，与普通新建文件（0666 & ~umask）
        # 不一致。按当前 umask 恢复；fd 所有权移交 fdopen
        # 前失败须显式关闭，不泄漏描述符。
        # os.fchmod 无 Windows 实现（Round TN，TM 交叉
        # 残留）：平台无此函数时跳过权限恢复，报告内容
        # 与原子写口径不变，不因权限细节整份失败。
        if callable(getattr(os, "fchmod", None)):
            current_umask = os.umask(0)
            os.umask(current_umask)
            os.fchmod(fd, 0o666 & ~current_umask)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            fd = None
            stream.write(text)
        tmp.replace(out)
    except BaseException:
        if fd is not None:
            os.close(fd)
        tmp.unlink(missing_ok=True)
        raise
    counts = count_levels(result["findings"])
    return {
        "file": str(path),
        "output": str(out),
        "bytes": out.stat().st_size,
        "findings": len(result["findings"]),
        "hard": counts["HARD"],
        "warn": counts["WARN"],
        "info": counts["INFO"],
    }


def main(argv: list[str] | None = None) -> int:
    # 输入文件缺失/不可读统一 rc=1 + stderr（Round TG）：
    # 此前 scan/check1-4 裸抛 FileNotFoundError traceback，
    # 只有 report 捕获且误标"写入失败"。
    try:
        return _main(argv)
    except (OSError, ValueError, RecursionError) as exc:
        # 畸形 .kicad_pcb（括号不平衡/非 KiCad 记录/
        # 非 UTF-8/深嵌套）此前 ValueError 裸抛
        # traceback（Round UT，US 交叉残留）；与文件
        # 缺失同口径 rc=1 + stderr 一行，不裸崩。
        print(f"geotruth: {exc}", file=sys.stderr)
        return 1


def _main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "scan":
        if len(argv) != 2:
            print("usage: geotruth scan <file.esch2|file.epcb2>", file=sys.stderr)
            return 2
        print(json.dumps(scan(argv[1]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check1":
        if len(argv) != 2:
            print("usage: geotruth check1 <file.esch2|file.kicad_sch>", file=sys.stderr)
            return 2
        print(json.dumps(check1(argv[1]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check2":
        if len(argv) != 3:
            print("usage: geotruth check2 <file.esch2|file.kicad_sch> "
                  "<file.epcb2|file.kicad_pcb>",
                  file=sys.stderr)
            return 2
        print(json.dumps(check2(argv[1], argv[2]), ensure_ascii=False, indent=2))
        return 0
    if argv and argv[0] == "check3":
        if len(argv) < 2:
            print("usage: geotruth check3 <file.epcb2> [--min-spacing N] "
                  "[--pour-clearance N]", file=sys.stderr)
            return 2
        min_spacing, pour_clearance = _parse_check3_options(argv[2:])
        if min_spacing is None or pour_clearance is None:
            print("usage: geotruth check3 <file.epcb2> [--min-spacing N] "
                  "[--pour-clearance N]", file=sys.stderr)
            return 2
        print(json.dumps(check3(argv[1], min_spacing, pour_clearance),
                         ensure_ascii=False, indent=2))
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
    if argv and argv[0] == "report":
        if len(argv) < 2:
            print("usage: geotruth report <file.epcb2> -o out.html "
                  "[--min-spacing N] [--pour-clearance N]", file=sys.stderr)
            return 2
        output, min_spacing, pour_clearance = _parse_report_options(argv[2:])
        if output is None or min_spacing is None or pour_clearance is None:
            print("usage: geotruth report <file.epcb2> -o out.html "
                  "[--min-spacing N] [--pour-clearance N]", file=sys.stderr)
            return 2
        try:
            summary = report(argv[1], output, min_spacing, pour_clearance)
        except OSError as exc:
            print(f"report: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    print("usage: geotruth scan <file.esch2|file.epcb2>\n"
          "       geotruth check1 <file.esch2|file.kicad_sch>\n"
          "       geotruth check2 <file.esch2|file.kicad_sch> "
          "<file.epcb2|file.kicad_pcb>\n"
          "       geotruth check3 <file.epcb2> [--min-spacing N] [--pour-clearance N]\n"
          "       geotruth check4 <production_dir> <file.epcb2> [--tolerance MM]\n"
          "       geotruth report <file.epcb2> -o out.html "
          "[--min-spacing N] [--pour-clearance N]",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
