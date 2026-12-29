"""T4 确定性故障注入器。

本模块只负责把“已知干净”的 fixture 复制到临时目录，并按 manifest 记录的方式
写入一类可复核的故障；它不运行任何检查器，也不把注入产物写回仓库。每一次调用都
只产生临时文件，调用方拿到 :class:`InjectionCase` 记录后自行打开产物。

故障类别与检测器一一对应，注入目标的选择必须能在 manifest 的 ``target`` /
``magnitude`` 字段里复核；检查器是否检出由 ``tools/run_t4.py`` 负责，不在本模块
做“为了过门而挑样本”的判断。

fixed file format: ``.esch2`` / ``.epcb2`` 使用单行 ``head||body|`` 记录，本模块
只改写被注入的那一行，其它行保持原样。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

# 五类故障的稳定标识。与 docs/metrics.md 的 T4 口径和 tools/run_t4.py 一致。
FAILURE_OPEN_CIRCUIT = "open_circuit"
FAILURE_FOREIGN_SHORT = "foreign_short"
FAILURE_PIN_SWAP = "pin_swap"
FAILURE_VIA = "via_failure"
FAILURE_PACKAGE_DRIFT = "package_drift"

FAILURE_CLASSES: tuple[str, ...] = (
    FAILURE_OPEN_CIRCUIT,
    FAILURE_FOREIGN_SHORT,
    FAILURE_PIN_SWAP,
    FAILURE_VIA,
    FAILURE_PACKAGE_DRIFT,
)

FAILURE_LABELS: dict[str, str] = {
    FAILURE_OPEN_CIRCUIT: "开路（删/移走线段）",
    FAILURE_FOREIGN_SHORT: "异网短路",
    FAILURE_PIN_SWAP: "引脚对调（交换 PAD_NET / 网络名）",
    FAILURE_VIA: "过孔失效（删 VIA / 位置漂移）",
    FAILURE_PACKAGE_DRIFT: "生产包漂移",
}

# 单类与总体的预设阈值只来自 docs/metrics.md §4；注入器自身不评价检出结果。
DEFAULT_SEED = 8675309


@dataclass
class InjectionCase:
    """一条确定性注入样本。``artifacts`` 是临时目录内的相对路径。"""

    case_id: str
    failure_class: str
    mechanism: str
    seed: int
    target: dict[str, Any]
    magnitude: dict[str, Any]
    check: str
    detection: dict[str, Any]
    artifacts: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class FixtureSet:
    """T4 使用的四类现有 fixture；修改任何 fixture 都必须另立一轮测试。"""

    schematic: Path
    pcb: Path
    sixlayer: Path
    production: Path

    @classmethod
    def from_repo(cls, repo_root: Path) -> "FixtureSet":
        base = repo_root / "tests" / "fixtures"
        return cls(
            schematic=base / "demo" / "P1.esch2",
            pcb=base / "pcb_wired" / "PCB2.epcb2",
            sixlayer=base / "sixlayer" / "fixed-node-6l.epru",
            production=base / "production",
        )


# ---------------------------------------------------------------------------
# 小型文件工具
# ---------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_path(workspace: Path, relative: str) -> Path:
    """防止注入目标路径逃出临时工作区（manifest 中的路径只允许相对路径）。"""

    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"非法注入产物路径: {relative}")
    return workspace / rel


def _write_text_artifact(workspace: Path, relative: str, text: str) -> str:
    path = _artifact_path(workspace, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path.relative_to(workspace).as_posix()


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _finite_number(value: object, field: str) -> float:
    """严格有限数值判定（Round QZ，与 check1/check2/report_html QS-QY 同口径）。

    合法：有限 JSON 数字（int/float，排除 bool）与可 ``float()`` 解析为
    有限数的数字字符串（数字字符串为既有合法接受行为）。缺失/``None``/
    bool/容器/非数字串/NaN/inf（含字符串形态）/溢出大整数一律抛出带字段名
    的 ``ValueError``，不静默回退或跳过。
    """
    if isinstance(value, bool):
        raise ValueError(f"{field} 须为有限数值（不接受 bool），实际 {value!r}")
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            raise ValueError(
                f"{field} 须为有限数值（溢出），实际 {value!r}") from None
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            raise ValueError(
                f"{field} 须为有限数值，实际 {value!r}") from None
    else:
        raise ValueError(f"{field} 须为有限数值，实际 {value!r}")
    if not math.isfinite(number):
        raise ValueError(f"{field} 须为有限数值，实际 {value!r}")
    return number


def _require_finite(body: Mapping, field: str) -> float:
    if field not in body:
        raise ValueError(f"{field} 缺失或非有限数值")
    return _finite_number(body[field], field)


def _split_record_line(line: str) -> tuple[dict, dict] | None:
    if "||" not in line:
        return None
    head_s, body_s = line.split("||", 1)
    body_s = body_s[:-1] if body_s.endswith("|") else body_s
    try:
        head = json.loads(head_s)
        body = json.loads(body_s) if body_s else {}
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(head, dict) or not isinstance(body, dict):
        return None
    return head, body


def _join_record_line(head: Mapping, body: Mapping) -> str:
    return json.dumps(head, ensure_ascii=False, separators=(",", ":")) + \
        "||" + json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "|"


def _write_modified_lines(workspace: Path, relative: str,
                          lines: Sequence[str]) -> str:
    return _write_text_artifact(workspace, relative, "\n".join(lines) + "\n")


def _artifact_files(path: Path) -> list[str]:
    return sorted(item.relative_to(path).as_posix()
                  for item in path.rglob("*") if item.is_file())


def _sha_record(workspace: Path, relative: str) -> dict[str, Any]:
    path = _artifact_path(workspace, relative)
    return {
        "path": relative,
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
    }


# ---------------------------------------------------------------------------
# 真实 fixture 的结构锚点
# ---------------------------------------------------------------------------

# Demo 原理图三条有效 LINE 的 head id（与 tests/test_check1.py 保持一致）。
DEMO_LINE_IDS = {
    "vcc_stub": "fa4da7def2e1dcee",
    "main_wire": "c864037b41fab945",
    "gnd_stub": "2581fcb147c905ca",
}


def _find_lines(lines: Sequence[str], line_ids: Iterable[str]
                ) -> dict[str, tuple[int, dict, dict]]:
    wanted = set(line_ids)
    found: dict[str, tuple[int, dict, dict]] = {}
    for index, line in enumerate(lines):
        parts = _split_record_line(line)
        if parts is None:
            continue
        head, body = parts
        record_id = head.get("id")
        if head.get("type") == "LINE" and record_id in wanted:
            found[str(record_id)] = (index, head, body)
    missing = wanted - set(found)
    if missing:
        raise RuntimeError(f"Demo 源文件缺少 LINE 记录: {sorted(missing)}")
    return found


# ---------------------------------------------------------------------------
# 1. 开路：删掉原理图线段或把端点移出引脚/网络标号点
# ---------------------------------------------------------------------------


def _inject_open_circuit(workspace: Path, lines: Sequence[str]) -> list[InjectionCase]:
    records = _find_lines(lines, DEMO_LINE_IDS.values())
    cases: list[InjectionCase] = []

    def endpoints(body: Mapping) -> list[list[float]]:
        return [[_require_finite(body, "startX"),
                 _require_finite(body, "startY")],
                [_require_finite(body, "endX"),
                 _require_finite(body, "endY")]]

    def make_case(case_id: str, mechanism: str, target_id: str,
                  target: dict[str, Any], magnitude: dict[str, Any],
                  modify) -> InjectionCase:
        index, head, body = records[target_id]
        if mechanism.startswith("delete"):
            new_lines = list(lines)
            del new_lines[index]
            rel = f"open_circuit/{case_id}.esch2"
            _write_modified_lines(workspace, rel, new_lines)
        else:
            new_body = dict(body)
            modify(new_body)
            new_lines = list(lines)
            new_lines[index] = _join_record_line(head, new_body)
            rel = f"open_circuit/{relative_case_name(case_id)}.esch2"
            _write_modified_lines(workspace, rel, new_lines)
        return InjectionCase(
            case_id=case_id,
            failure_class=FAILURE_OPEN_CIRCUIT,
            mechanism=mechanism,
            seed=DEFAULT_SEED + int(case_id[-2:]) - 1,
            target={"kind": "schematic-line", "line_id": target_id,
                    **target},
            magnitude=magnitude,
            check="check1",
            detection={"kinds": ["NET_FLAG_UNATTACHED", "PIN_UNCONNECTED",
                                 "WIRE_ENDPOINT_NEAR_MISS"],
                       "near_coordinates": target.get("coordinates", []),
                       "near_tol": 20.0},
            artifacts=(rel,),
            note="原理图删除或平移有效 LINE；不改 WIRE 分组壳。",
        )

    # 三条线分别删除：覆盖网络标号脱落、R1—D1 主连断、GND 标号脱落。
    for case_no, (name, line_id) in enumerate(
            (("vcc_stub", DEMO_LINE_IDS["vcc_stub"]),
             ("main_wire", DEMO_LINE_IDS["main_wire"]),
             ("gnd_stub", DEMO_LINE_IDS["gnd_stub"])),
            start=1):
        index, _head, body = records[line_id]
        coords = endpoints(body)
        cases.append(make_case(
            f"open_circuit-{case_no:02d}",
            "delete_line",
            line_id,
            {"line_id": line_id,
             "coordinates": coords,
             "line_bbox": [min(p[0] for p in coords),
                           min(p[1] for p in coords),
                           max(p[0] for p in coords),
                           max(p[1] for p in coords)]},
            {"action": "delete"},
            lambda _body: None,
        ))

    # 主连线起点 +6：R1 的 2 号引脚不再落在线上，端点距引脚 6 单位。
    cases.append(make_case(
        "open_circuit-04",
        "translate_line_endpoint",
        DEMO_LINE_IDS["main_wire"],
        {"line_id": DEMO_LINE_IDS["main_wire"],
         "coordinates": [[326.0, 300.0], [320.0, 300.0]],
         "pins_affected": [[320.0, 300.0]]},
        {
            "field": "startX",
            "from": 320.0,
            "to": 326.0,
            "delta_canvas_units": 6.0,
        },
        lambda body: body.__setitem__("startX", 326.0),
    ))

    # GND 短线桩起点 +6：把 GND 标号点移出线段，同样留下 6 单位的 near-miss。
    cases.append(make_case(
        "open_circuit-05",
        "translate_line_endpoint",
        DEMO_LINE_IDS["gnd_stub"],
        {"line_id": DEMO_LINE_IDS["gnd_stub"],
         "coordinates": [[526.0, 300.0], [520.0, 300.0]],
         "pins_affected": [[520.0, 300.0]]},
        {
            "field": "startX",
            "from": 520.0,
            "to": 526.0,
            "delta_canvas_units": 6.0,
        },
        lambda body: body.__setitem__("startX", 526.0),
    ))
    return cases


def relative_case_name(case_id: str) -> str:
    return case_id.replace("/", "_")


# ---------------------------------------------------------------------------
# 2. 异网短路：把一条 LINE 整段移到另一网的线段上
# ---------------------------------------------------------------------------


def _line_record_objects(lines: Sequence[str]) -> list[dict]:
    records: list[dict] = []
    for index, line in enumerate(lines):
        parts = _split_record_line(line)
        if parts is None:
            continue
        head, body = parts
        if head.get("type") != "LINE" or not body:
            continue
        if not body.get("netName"):
            continue
        start = [_require_finite(body, "startX"),
                 _require_finite(body, "startY")]
        end = [_require_finite(body, "endX"),
               _require_finite(body, "endY")]
        if start == end:
            continue
        layer = int(_require_finite(body, "layerId"))
        records.append({
            "index": index,
            "id": str(head.get("id", "")),
            "net": str(body.get("netName", "")),
            "start": start,
            "end": end,
            "layer": layer,
            "head": head,
            "body": body,
        })
    if len(records) < 2:
        raise RuntimeError("PCB fixture 至少需要两条可比较的 LINE")
    return records


def _select_line(records: Sequence[dict], net: str, occurrence: int = 0
                 ) -> dict:
    hits = [record for record in records if record["net"] == net]
    if not hits:
        raise RuntimeError(f"PCB fixture 里没有网名 {net!r} 的 LINE")
    if occurrence >= len(hits):
        raise RuntimeError(f"网名 {net!r} 的第 {occurrence + 1} 条 LINE 不存在")
    return hits[occurrence]


def _inject_foreign_short(workspace: Path, lines: Sequence[str]) -> list[InjectionCase]:
    records = _line_record_objects(lines)
    if len(records) < 3:
        raise RuntimeError("异网短路注入需要至少三条有效 LINE")
    cases: list[InjectionCase] = []
    # 每一例都用不同源线/目标线；源线整体改写为目标线几何，保留源网名。
    combos = [
        (1, "GND", 0, 1, "$1N1"),
        (2, "GND", 0, 0, "VCC"),
        (3, "VCC", 0, 0, "$1N1"),
        (4, "$1N1", 0, 0, "GND"),
        (5, "$1N1", 1, 0, "VCC"),
    ]
    for case_no, src_net, src_occ, tgt_occ, tgt_net in combos:
        src = _select_line(records, src_net, src_occ)
        tgt = _select_line(records, tgt_net, tgt_occ)
        if src["id"] == tgt["id"]:
            raise RuntimeError("注入源线与目标线是同一记录")
        case_id = f"foreign_short-{case_no:02d}"
        target = {
            "kind": "line-relocated",
            "source_line_id": src["id"],
            "target_line_id": tgt["id"],
            "source_net": src_net,
            "target_net": tgt_net,
            "target_segment": [tgt["start"], tgt["end"]],
        }
        target_body = dict(src["body"])
        target_body["startX"] = tgt["start"][0]
        target_body["startY"] = tgt["start"][1]
        target_body["endX"] = tgt["end"][0]
        target_body["endY"] = tgt["end"][1]
        lines_out = list(lines)
        lines_out[src["index"]] = _join_record_line(src["head"], target_body)
        rel = f"foreign_short/{case_id}.epcb2"
        _write_modified_lines(workspace, rel, lines_out)
        cases.append(InjectionCase(
            case_id=case_id,
            failure_class=FAILURE_FOREIGN_SHORT,
            mechanism="relocate_line_onto_foreign_net",
            seed=DEFAULT_SEED + 4,
            target=target,
            magnitude={"action": "full_segment_overlap",
                       "target_segment": [tgt["start"], tgt["end"]]},
            check="check3",
            detection={"kinds": ["FOREIGN_NET_SHORT"],
                       "source_line_id": src["id"],
                       "target_line_id": tgt["id"],
                       "source_net": src_net,
                       "target_net": tgt_net},
            artifacts=(rel,),
        ))
    return cases


# ---------------------------------------------------------------------------
# 3. 引脚对调：交换不可交换的两端 / PAD_NET 网络名
# ---------------------------------------------------------------------------


def _pcb_pad_nets(lines: Sequence[str]) -> list[dict]:
    designators: dict[str, str] = {}
    for line in lines:
        parts = _split_record_line(line)
        if parts is None:
            continue
        head, body = parts
        if (head.get("type") == "ATTR" and body.get("key") == "Designator"
                and body.get("parentId") is not None):
            designators[str(body.get("parentId", ""))] = str(
                body.get("value", ""))
    links: list[dict] = []
    for index, line in enumerate(lines):
        parts = _split_record_line(line)
        if parts is None:
            continue
        head, body = parts
        if head.get("type") != "PAD_NET":
            continue
        raw_id = head.get("id")
        if not isinstance(raw_id, str) or not raw_id.startswith("["):
            continue
        try:
            parts_of_net = json.loads(raw_id)
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(parts_of_net, list) or len(parts_of_net) < 4:
            continue
        component_id = str(parts_of_net[1])
        number = str(parts_of_net[2]) if parts_of_net[2] is not None else ""
        pad_id = str(parts_of_net[3]) if parts_of_net[3] is not None else ""
        net = str(body.get("padNet") or "")
        links.append({
            "index": index,
            "component_id": component_id,
            "designator": designators.get(component_id, ""),
            "pad_number": number,
            "pad_id": pad_id,
            "net": net,
            "head": head,
            "body": body,
        })
    if not links:
        raise RuntimeError("PCB fixture 没有 PAD_NET 记录")
    return links


def _find_pad_net(links: Sequence[dict], designator: str,
                  pad_number: str) -> dict:
    hits = [link for link in links
            if link.get("designator") == designator
            and str(link.get("pad_number")) == str(pad_number)
            and link.get("net")]
    if not hits:
        raise RuntimeError(f"PCB fixture 缺少 {designator} 的 {pad_number} 焊盘网络")
    return hits[0]


def _exchange_symbol_pin_numbers(lines: Sequence[str], part_id: str) -> list[str]:
    """交换某个非对称符号的 Pin Number 属性；几何与 PCB 侧保持原样。"""
    hits: list[str] = []
    out: list[str] = []
    for line in lines:
        parts = _split_record_line(line)
        if parts is None:
            out.append(line)
            continue
        head, body = parts
        if (head.get("type") == "ATTR"
                and body.get("key") == "Pin Number"
                and str(body.get("partId")) == str(part_id)
                and str(body.get("value")) in {"1", "2"}):
            before = str(body.get("value"))
            body = dict(body, value={"1": "2", "2": "1"}[before])
            line = _join_record_line(head, body)
            hits.append(before)
        out.append(line)
    if sorted(hits) != ["1", "2"]:
        raise RuntimeError(
            f"{part_id} 的 Pin Number 属性应恰好命中 1、2，实际 {sorted(hits)}")
    return out


def _inject_pin_swap(workspace: Path, schematic_lines: Sequence[str],
                     pcb_lines: Sequence[str]) -> list[InjectionCase]:
    links = _pcb_pad_nets(pcb_lines)
    # 四组 PAD_NET 交换覆盖：D1 自身极性对调、D1 与 R1 交叉、两个不同端点。
    # 不再包含 R1 1↔2：R1 是对称两端、非极性零件，该交换在电气上等价，
    # 不构成可判定的引脚映射错误（不能把“物理上不可检出”计为漏检）。
    combos = [
        ("D1", "2", "D1", "1"),
        ("D1", "2", "R1", "1"),
        ("D1", "1", "R1", "1"),
        ("D1", "2", "R1", "2"),
    ]
    cases: list[InjectionCase] = []
    for case_no, (designator_a, number_a,
                   designator_b, number_b) in enumerate(combos, start=1):
        a = _find_pad_net(links, designator_a, number_a)
        b = _find_pad_net(links, designator_b, number_b)
        if a["net"] == b["net"]:
            raise RuntimeError(f"{a['designator']}:{a['pad_number']} 与 "
                               f"{b['designator']}:{b['pad_number']} 网络相同，无法交换")
        case_id = f"pin_swap-{case_no:02d}"
        lines_out = list(pcb_lines)
        body_a = dict(a["body"], padNet=b["net"])
        body_b = dict(b["body"], padNet=a["net"])
        lines_out[a["index"]] = _join_record_line(a["head"], body_a)
        lines_out[b["index"]] = _join_record_line(b["head"], body_b)
        pcb_rel = f"pin_swap/{case_id}.epcb2"
        schematic_rel = f"pin_swap/{case_id}.esch2"
        _write_modified_lines(workspace, pcb_rel, lines_out)
        _write_text_artifact(workspace, schematic_rel,
                             "\n".join(schematic_lines) + "\n")
        target = {
            "kind": "pad-net-name-exchange",
            "a": {"designator": a["designator"],
                  "pad": a.get("pad_number", ""),
                  "pad_id": a.get("pad_id", ""),
                  "from_net": a["net"],
                  "to_net": b["net"]},
            "b": {"designator": b["designator"],
                  "pad": b.get("pad_number", ""),
                  "pad_id": b.get("pad_id", ""),
                  "from_net": b["net"],
                  "to_net": a["net"]},
        }
        cases.append(InjectionCase(
            case_id=case_id,
            failure_class=FAILURE_PIN_SWAP,
            mechanism="exchange_pad_net",
            seed=DEFAULT_SEED + 4,
            target=target,
            magnitude={
                "action": "swap_network_names",
                "network_a": target["a"]["from_net"],
                "network_b": target["b"]["from_net"],
            },
            check="check2",
            detection={"kinds": ["POLARITY_NET_SUSPECT", "PIN_NET_COLLAPSE"],
                       "designators": sorted({a["designator"], b["designator"]})},
            artifacts=(pcb_rel, schematic_rel),
            note="通过 PAD_NET.body.padNet 交换网络；不改 PAD 几何、焊盘编号或原理图。",
        ))

    # 第五条：符号侧 Pin Number 1↔2 互换。PAD_NET 与几何保持不变，
    # 但对非对称 LED 来说 A/K 功能随编号互换，仍是极性相关的映射错误；
    # 使用与 PAD 网络无关的另一种注入机制，保持五条样本且不重复同一变异。
    case_id = "pin_swap-05"
    pcb_rel = f"pin_swap/{case_id}.epcb2"
    schematic_rel = f"pin_swap/{case_id}.esch2"
    _write_text_artifact(workspace, pcb_rel, "\n".join(pcb_lines) + "\n")
    _write_text_artifact(workspace, schematic_rel,
                         "\n".join(_exchange_symbol_pin_numbers(
                             schematic_lines, "KT-0603R.1")) + "\n")
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PIN_SWAP,
        mechanism="exchange_symbol_pin_numbers",
        seed=DEFAULT_SEED + 4,
        target={
            "kind": "symbol-pin-number-exchange",
            "designator": "D1",
            "part_id": "KT-0603R.1",
            "a": {"pin": "1"},
            "b": {"pin": "2"},
        },
        magnitude={"action": "exchange_pin_number_labels",
                   "pins": ["1", "2"]},
        check="check2",
        detection={"kinds": ["PIN_FUNCTION_MISMATCH",
                              "POLARITY_NET_SUSPECT"],
                   "designators": ["D1"]},
        artifacts=(pcb_rel, schematic_rel),
        note="交换 D1 符号引脚 1/2 的 Pin Number 属性；不改 PAD 网络与几何。"
             "仅对非对称极性器件注入，避免对称电阻的等价交换。",
    ))
    return cases


# ---------------------------------------------------------------------------
# 4. 过孔失效：删 VIA，或在保留记录的前提下漂移中心
# ---------------------------------------------------------------------------


def _via_records(lines: Sequence[str]) -> list[dict]:
    records: list[dict] = []
    for index, line in enumerate(lines):
        parts = _split_record_line(line)
        if parts is None:
            continue
        head, body = parts
        if head.get("type") != "VIA" or not body:
            continue
        diameter = _require_finite(body, "holeDiameter")
        if diameter <= 0:
            continue
        center = [_require_finite(body, "centerX"),
                  _require_finite(body, "centerY")]
        records.append({
            "index": index,
            "id": str(head.get("id", "")),
            "net": str(body.get("netName") or ""),
            "body": body,
            "head": head,
            "center": center,
        })
    return records


def _inject_via_failure(workspace: Path, lines: Sequence[str]) -> list[InjectionCase]:
    records = _via_records(lines)
    if not records:
        raise RuntimeError("Demo PCB 没有带孔径的有效 VIA")
    via = records[0]
    cases: list[InjectionCase] = []
    old_mm = [round(via["center"][0] * 0.0254, 6),
              round(via["center"][1] * 0.0254, 6)]

    # 1. 删除整条 VIA：所有权孔在源工程里消失，但钻孔包保持原样。
    case_id = "via_failure-01"
    rel = f"via_failure/{case_id}.epcb2"
    lines_out = [line for index, line in enumerate(lines) if index != via["index"]]
    _write_modified_lines(workspace, rel, lines_out)
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_VIA,
        mechanism="delete_via",
        seed=DEFAULT_SEED,
        target={"kind": "via", "via_id": via["id"], "net": via["net"],
                "center_mil": via["center"], "action": "delete"},
        magnitude={"action": "delete"},
        check="check4",
        detection={"kinds": ["DRILL_HOLE_EXTRA", "DRILL_HOLE_MISSING"],
                   "near_coordinates_mm": [old_mm],
                   "near_tol_mm": 0.02},
        artifacts=(rel,),
        note="删除 VIA 后生产包钻孔点没有同步删除；检查④把它判为多余孔。",
    ))

    # 2-5. 保留 VIA，沿四个方向各漂移 5 mil（0.127 mm，大于 0.01 mm 对账容差）。
    directions = [
        ("drift_px_positive", 5.0, 0.0),
        ("drift_py_positive", 0.0, 5.0),
        ("drift_px_negative", -5.0, 0.0),
        ("drift_py_negative", 0.0, -5.0),
    ]
    for case_no, (mechanism, dx, dy) in enumerate(directions, start=2):
        body = dict(via["body"])
        body["centerX"] = via["center"][0] + dx
        body["centerY"] = via["center"][1] + dy
        lines_out = list(lines)
        lines_out[via["index"]] = _join_record_line(via["head"], body)
        case_id = f"via_failure-{case_no:02d}"
        rel = f"via_failure/{case_id}.epcb2"
        _write_modified_lines(workspace, rel, lines_out)
        new_mm = [round((via["center"][0] + dx) * 0.0254, 6),
                  round((via["center"][1] + dy) * 0.0254, 6)]
        cases.append(InjectionCase(
            case_id=case_id,
            failure_class=FAILURE_VIA,
            mechanism=mechanism,
            seed=DEFAULT_SEED + 4,
            target={"kind": "via", "via_id": via["id"], "net": via["net"],
                    "center_mil": via["center"],
                    "new_center_mil": [via["center"][0] + dx,
                                       via["center"][1] + dy]},
            magnitude={"dx_mil": dx, "dy_mil": dy,
                       "delta_mm": round((dx * dx + dy * dy) ** 0.5 * 0.0254, 6)},
            check="check4",
            detection={"kinds": ["DRILL_HOLE_EXTRA", "DRILL_HOLE_MISSING"],
                       "near_coordinates_mm": [old_mm, new_mm],
                       "near_tol_mm": 0.02},
            artifacts=(rel,),
            note="VIA 保留；新旧坐标都可能成为源工程与钻孔文件的错配。",
        ))
    return cases


# ---------------------------------------------------------------------------
# 5. 生产包漂移：BOM 位号、PnP 坐标与 Gerber 焊盘端点
# ---------------------------------------------------------------------------


def _copy_package(src: Path, dst: Path) -> list[str]:
    shutil.copytree(src, dst)
    return _artifact_files(dst)


def _read_utf16_table(path: Path) -> tuple[list[str], str]:
    text, encoding = _decode_table_text(path.read_bytes())
    return text.splitlines(), encoding


def _decode_table_text(raw: bytes) -> tuple[str, str]:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252"), "cp1252"


def _write_utf16_table(path: Path, lines: Sequence[str],
                       crlf: bool) -> None:
    separator = "\r\n" if crlf else "\n"
    text = separator.join(lines) + separator
    path.write_bytes(text.encode("utf-16"))


def _bom_designator_index(header: Sequence[str]) -> int:
    for index, name in enumerate(header):
        if name.strip().casefold() == "designator":
            return index
    raise RuntimeError("BOM 缺少 Designator 列")


def _bom_select(lines: Sequence[str], designator: str) -> int:
    header = lines[0].split("\t")
    index = _bom_designator_index(header)
    hits = [row for row, line in enumerate(lines)
            if row and line.split("\t")[index].strip() == designator]
    if len(hits) != 1:
        raise RuntimeError(f"BOM 中 {designator} 行数应为 1，实际 {len(hits)}")
    return hits[0]


def _mutate_bom(rows: list[str], *, designator: str,
                action: str) -> dict[str, Any]:
    header = rows[0].split("\t")
    index = _bom_designator_index(header)
    source_index = _bom_select(rows, designator)
    fields = rows[source_index].split("\t")
    if action == "delete":
        del rows[source_index]
        return {"action": "delete_row", "deleted_designator": designator}
    if action == "rename":
        new_designator = designator + "X"
        old = fields[index].strip()
        fields[index] = new_designator
        rows[source_index] = "\t".join(fields)
        return {"action": "rename_row", "from": old, "to": new_designator}
    if action == "append":
        new_designator = "U99"
        row = [""] * len(header)
        row[index] = new_designator
        # 追加一行不参与几何的假位号；检查④应把它当成 BOM 多件。
        if len(header) > 4:
            row[4] = "LED-SMD_L1.6-W0.8-R-RD"
        if len(header) > 5:
            row[5] = "KT-0603R"
        rows.append("\t".join(row))
        return {"action": "append_row", "appended_designator": new_designator}
    raise ValueError(f"未知 BOM 动作: {action}")


def _write_bom(path: Path, rows: Sequence[str]) -> None:
    _write_utf16_table(path, rows, crlf=False)


def _pnp_mid_x_index(header: Sequence[str]) -> int:
    keys = [str(cell).strip().casefold() for cell in header]
    try:
        return keys.index("mid x")
    except ValueError as exc:
        raise RuntimeError("PnP 缺少 Mid X 列") from exc


def _mutate_pnp_mid_x(rows: list[str], *, designator: str,
                      delta_mm: float) -> dict[str, Any]:
    header = rows[0].split("\t")
    index = _pnp_mid_x_index(header)
    hits = [row for row, line in enumerate(rows)
            if row and line.split("\t")[0].strip().strip('"') == designator]
    if len(hits) != 1:
        raise RuntimeError(f"PnP 中 {designator} 行数应为 1，实际 {len(hits)}")
    fields = rows[hits[0]].split("\t")
    current_text = fields[index].strip()
    match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", current_text)
    if not match:
        raise RuntimeError(f"{designator} 的 Mid X 不是数字: {current_text!r}")
    old = float(match.group(0))
    new = old + delta_mm
    if current_text.startswith('"'):
        fields[index] = f'"{new:.3f}mm"'
    else:
        fields[index] = f"{new:.3f}mm"
    rows[hits[0]] = "\t".join(fields)
    return {"action": "shift_mid_x", "from_mm": old, "to_mm": new,
            "delta_mm": delta_mm}


def _pad_stroke_candidates(text: str) -> list[tuple[int, str, float, float]]:
    in_pad = False
    candidates: list[tuple[int, str, float, float]] = []
    for index, line in enumerate(text.splitlines()):
        if line.startswith("G04"):
            body = line[4:].casefold()
            if "pad end" in body:
                in_pad = False
            elif "pad start" in body:
                in_pad = True
            continue
        if not in_pad:
            continue
        if "G01" not in line or "D03" not in line:
            continue
        match = re.search(r"X([-+]?\d+)Y([-+]?\d+).*D0[123]\*", line)
        if not match:
            continue
        candidates.append((index, line, float(match.group(1)) / 1e5,
                           float(match.group(2)) / 1e5))
    if not candidates:
        raise RuntimeError("Gerber 顶层铜皮没有 Pad Start 焊盘端点")
    return candidates


def _mutate_gerber_pad(text: str, occurrence: int, delta_mm: float
                       ) -> tuple[str, dict[str, Any]]:
    candidates = _pad_stroke_candidates(text)
    if occurrence >= len(candidates):
        raise RuntimeError(f"Pad stroke 第 {occurrence + 1} 条不存在")
    line_index, line, old_x, old_y = candidates[occurrence]
    match = re.search(r"X([-+]?\d+)Y([-+]?\d+)", line)
    if not match:
        raise RuntimeError("Gerber Pad 线没有 X/Y 坐标")
    old_units = int(match.group(1))
    new_units = int(round(old_units + delta_mm * 1e5))
    new_line = line[: match.start(1)] + str(new_units) + line[match.end(1):]
    lines = text.splitlines()
    lines[line_index] = new_line
    info = {"action": "shift_pad_endpoint",
            "line": line,
            "from_mm": [round(old_x, 6), round(old_y, 6)],
            "to_mm": [round(new_units / 1e5, 6), round(old_y, 6)],
            "delta_mm": delta_mm}
    return "\n".join(lines) + "\n", info


def _rewrite_zip_member(src: Path, dst: Path, member: str,
                        text: str) -> None:
    with zipfile.ZipFile(src) as source, zipfile.ZipFile(dst, "w") as target:
        names = source.namelist()
        for name in names:
            info = zipfile.ZipInfo(name, date_time=(2024, 1, 1, 0, 0, 0))
            info.compress_type = source.getinfo(name).compress_type
            info.external_attr = source.getinfo(name).external_attr
            data = source.read(name)
            if name == member:
                data = text.encode("latin-1", errors="replace")
            target.writestr(info, data)


def _inject_package_drift(workspace: Path, production: Path) -> list[InjectionCase]:
    cases: list[InjectionCase] = []

    def copy_case(case_id: str) -> tuple[list[str], Path]:
        pack = workspace / "package_drift" / case_id
        pack.parent.mkdir(parents=True, exist_ok=True)
        return [f"package_drift/{case_id}/{name}" for name in _copy_package(production, pack)], pack

    # 1. BOM 删除 D1：BOM_DEVICE_MISSING 指向 D1。
    case_id = "package_drift-01"
    artifacts, pack = copy_case(case_id)
    bom = pack / "BOM_cli-demo.csv"
    rows, _encoding = _read_utf16_table(bom)
    info = _mutate_bom(rows, designator="D1", action="delete")
    _write_bom(bom, rows)
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PACKAGE_DRIFT,
        mechanism="delete_bom_row",
        seed=DEFAULT_SEED,
        target={"kind": "bom", "path": "BOM_cli-demo.csv", **info},
        magnitude={"info": info},
        check="check4",
        detection={"kinds": ["BOM_DEVICE_MISSING"], "designators": ["D1"]},
        artifacts=tuple(artifacts),
    ))

    # 2. 改 BOM 位号，制造一边缺一边多。
    case_id = "package_drift-02"
    artifacts, pack = copy_case(case_id)
    bom = pack / "BOM_cli-demo.csv"
    rows, _encoding = _read_utf16_table(bom)
    info = _mutate_bom(rows, designator="D1", action="rename")
    _write_bom(bom, rows)
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PACKAGE_DRIFT,
        mechanism="rename_bom_designator",
        seed=DEFAULT_SEED + 1,
        target={"kind": "bom", "path": "BOM_cli-demo.csv", **info},
        magnitude={"info": info},
        check="check4",
        detection={"kinds": ["BOM_DEVICE_MISSING", "BOM_DEVICE_EXTRA"],
                   "designators": ["D1", "D1X"]},
        artifacts=tuple(artifacts),
    ))

    # 3. PnP 中 D1 的装配中心水平偏移 1 mm（默认容差 0.01 mm）。
    case_id = "package_drift-03"
    artifacts, pack = copy_case(case_id)
    pnp = pack / "PickAndPlace_cli-demo.csv"
    text = (pnp.read_bytes().decode("utf-16")).splitlines()
    info = _mutate_pnp_mid_x(text, designator="D1", delta_mm=1.0)
    _write_utf16_table(pnp, text, crlf=True)
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PACKAGE_DRIFT,
        mechanism="shift_pick_and_place_position",
        seed=DEFAULT_SEED + 2,
        target={"kind": "pick_and_place", "path": pnp.name, **info},
        magnitude={"delta_mm": 1.0},
        check="check4",
        detection={"kinds": ["PICKPLACE_POSITION_DEVIATION"], "designators": ["D1"]},
        artifacts=tuple(artifacts),
    ))

    # 4. Gerber 焊盘端点平移 +0.5 mm；仍保留另一端点，制造 missing + extra。
    case_id = "package_drift-04"
    artifacts, pack_dir = copy_case(case_id)
    gerber = pack_dir / "Gerber_cli-demo.zip"
    with zipfile.ZipFile(gerber) as archive:
        candidate = "Gerber_TopLayer.GTL"
        gerber_text = archive.read(candidate).decode("latin-1")
    new_text, info = _mutate_gerber_pad(gerber_text, occurrence=0, delta_mm=0.5)
    tmp_zip = pack_dir / "Gerber_tmp.zip"
    _rewrite_zip_member(gerber, tmp_zip, candidate, new_text)
    shutil.move(str(tmp_zip), str(gerber))
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PACKAGE_DRIFT,
        mechanism="gerber_pad_endpoint_shift",
        seed=DEFAULT_SEED + 3,
        target={"kind": "gerber", "path": "Gerber_cli-demo.zip",
                "member": candidate, **info},
        magnitude={"delta_mm": 0.5},
        check="check4",
        detection={"kinds": ["GERBER_PAD_MISSING", "GERBER_PAD_EXTRA"]},
        artifacts=tuple(artifacts),
    ))

    # 5. 同一 Gerber 中另一条 Pad stroke 的端点，反向偏移 0.5 mm。
    case_id = "package_drift-05"
    artifacts, pack_dir = copy_case(case_id)
    gerber = pack_dir / "Gerber_cli-demo.zip"
    with zipfile.ZipFile(gerber) as archive:
        candidate = "Gerber_TopLayer.GTL"
        gerber_text = archive.read(candidate).decode("latin-1")
    new_text, info = _mutate_gerber_pad(gerber_text, occurrence=1, delta_mm=-0.5)
    tmp_zip = pack_dir / "Gerber_tmp.zip"
    _rewrite_zip_member(gerber, tmp_zip, candidate, new_text)
    shutil.move(str(tmp_zip), str(gerber))
    cases.append(InjectionCase(
        case_id=case_id,
        failure_class=FAILURE_PACKAGE_DRIFT,
        mechanism="gerber_pad_endpoint_shift",
        seed=DEFAULT_SEED + 4,
        target={"kind": "gerber", "path": "Gerber_cli-demo.zip",
                "member": candidate, **info},
        magnitude={"delta_mm": -0.5},
        check="check4",
        detection={"kinds": ["GERBER_PAD_MISSING", "GERBER_PAD_EXTRA"]},
        artifacts=tuple(artifacts),
    ))
    return cases


# ---------------------------------------------------------------------------
# Manifest / 对外入口
# ---------------------------------------------------------------------------


def _fixture_records(fixtures: FixtureSet) -> list[dict[str, Any]]:
    return [
        {"role": "schematic", "kind": "file",
         "path": fixtures.schematic.as_posix(),
         "sha256": _sha256(fixtures.schematic)},
        {"role": "pcb", "kind": "file",
         "path": fixtures.pcb.as_posix(),
         "sha256": _sha256(fixtures.pcb)},
        {"role": "sixlayer", "kind": "file",
         "path": fixtures.sixlayer.as_posix(),
         "sha256": _sha256(fixtures.sixlayer)},
        {"role": "production_package", "kind": "directory",
         "path": fixtures.production.as_posix()},
    ]


def _case_manifest_record(case: InjectionCase, workspace: Path) -> dict[str, Any]:
    if not case.artifacts:
        raise RuntimeError(f"{case.case_id} 没有注入产物")
    artifacts = [_sha_record(workspace, relative)
                 for relative in case.artifacts]
    return {
        "case_id": case.case_id,
        "failure_class": case.failure_class,
        "failure_class_label": FAILURE_LABELS[case.failure_class],
        "mechanism": case.mechanism,
        "seed": case.seed,
        "target": case.target,
        "magnitude": case.magnitude,
        "check": case.check,
        "detection": case.detection,
        "artifacts": artifacts,
        "note": case.note,
    }


def inject_all(fixtures: FixtureSet, workspace: Path,
               seed: int = DEFAULT_SEED) -> tuple[list[InjectionCase], dict]:
    """在临时 workspace 中生成五类注入样本，并写 manifest.json。

    所有产物只落到 ``workspace``；fixture 本身从不被修改。
    """

    # 参数前置校验（Round TL）：此前 seed 畸形（str/None）在
    # 全部产物写完后才 TypeError 崩溃、留半成品 workspace 无
    # manifest，bool/float seed 静默接受进 manifest；workspace
    # 与 fixture 重叠时 production 自复制递归嵌套至
    # ENAMETOOLONG、产物污染 fixture 树；重复注入同 workspace
    # 在 copytree 处 FileExistsError 崩溃且陈旧 manifest 仍
    # 声称旧 seed。现全部写盘前拒绝。
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed 须为 int，实际 {seed!r}")
    for path in (fixtures.schematic, fixtures.pcb, fixtures.sixlayer):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not fixtures.production.is_dir():
        raise FileNotFoundError(fixtures.production)
    workspace = Path(workspace)
    resolved_workspace = workspace.resolve()
    for fixture_path in (fixtures.schematic, fixtures.pcb,
                         fixtures.sixlayer, fixtures.production):
        resolved_fixture = Path(fixture_path).resolve()
        if (resolved_workspace == resolved_fixture
                or resolved_workspace in resolved_fixture.parents
                or resolved_fixture in resolved_workspace.parents):
            raise ValueError(
                f"workspace 不得与 fixture 路径重叠: {workspace} vs "
                f"{fixture_path}")
    if workspace.is_file():
        raise ValueError(f"workspace 是文件而非目录: {workspace}")
    if workspace.is_dir() and any(workspace.iterdir()):
        raise ValueError(
            f"workspace 非空，拒绝重复注入（陈旧产物/manifest "
            f"会与新样本混杂）: {workspace}")
    workspace.mkdir(parents=True, exist_ok=True)

    schematic_lines = _read_lines(fixtures.schematic)
    pcb_lines = _read_lines(fixtures.pcb)
    sixlayer_lines = _read_lines(fixtures.sixlayer)

    groups = [
        _inject_open_circuit(workspace, schematic_lines),
        _inject_foreign_short(workspace, pcb_lines),
        _inject_pin_swap(workspace, schematic_lines, pcb_lines),
        _inject_via_failure(workspace, pcb_lines),
        _inject_package_drift(workspace, fixtures.production),
    ]
    cases = [case for group in groups for case in group]

    # 注入目标由 fixture 的真实记录决定，固定为可复核的 5 条/类；seed 只作为
    # 实验标识写入 manifest，不用于事后挑样本。
    for case in cases:
        try:
            offset = int(case.case_id.rsplit("-", 1)[-1]) - 1
        except (ValueError, IndexError):
            offset = 0
        case.seed = seed + offset

    seen: set[str] = set()
    for case in cases:
        if case.case_id in seen:
            raise RuntimeError(f"重复 case id: {case.case_id}")
        seen.add(case.case_id)
        if case.failure_class not in FAILURE_CLASSES:
            raise RuntimeError(f"未知故障类别: {case.failure_class}")
        for relative in case.artifacts:
            _artifact_path(workspace, relative)

    counts = {name: sum(1 for case in cases if case.failure_class == name)
              for name in FAILURE_CLASSES}
    manifest = {
        "schema_version": 1,
        "generator": "geotruth.inject",
        "generator_seed": seed,
        "fixtures": _fixture_records(fixtures),
        "sample_counts": counts,
        "cases": [_case_manifest_record(case, workspace) for case in cases],
    }
    manifest_path = workspace / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return cases, manifest