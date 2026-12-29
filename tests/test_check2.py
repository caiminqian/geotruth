"""检查②（符号引脚 ↔ 封装焊盘 ↔ 参照表引脚定义）测试。

基线：Demo 工程 ``P1.esch2`` 与 PCB2 ``tests/fixtures/pcb_wired/PCB2.epcb2``
的真实对应器件 R1/D1 应无错误发现；两个语料器件都已在 ``pin_refs.json`` 中。

变异（只改写临时副本，fixture 原件不动）：

1. 交换 D1 的符号引脚 1/2 的 Pin Number 属性 → 功能名对调或引脚极性网络
   可疑；
2. 把 D1 的 PAD ``num`` 从 2 改成 3 → 焊盘编号集合不再等于符号编号集合；
3. （对照）交换 R1 对称电阻的 Pin Number → 不算错误；
4. 空参照表 → 只产生信息级 NO_REFERENCE，不混入错误数。

运行：python -m pytest tests/（若已安装）或用纯 Python runner 逐项调用
``test_*`` 函数。
"""

import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check2 import (_load_pcb_components, _load_schematic,
                             check_pin_mapping)
from geotruth import check2 as check2_mod
from geotruth import cli


SCHEMATIC = Path(__file__).parent / "fixtures" / "demo" / "P1.esch2"
PCB = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"

D1_PART_ID = "KT-0603R.1"
R1_PART_ID = "0603WAF1002T5E.1"
D1_COMPONENT_ID = "24945e43db35f4d7"
# PCB2 中 D1 的下脚（num 2、GND）图元 id；修改其 num 即等价于把焊盘编号改错一位。
D1_PAD_2_ID = "e15"


def _split_line(line: str) -> tuple[dict, dict]:
    """与 parse.iter_records 同等宽容的单行拆分，供测试改写。"""
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (ValueError, json.JSONDecodeError):
        return {}, {}


def _join(head: dict, body: dict) -> str:
    return (json.dumps(head, ensure_ascii=False) + "||" +
            json.dumps(body, ensure_ascii=False) + "|")


def _replace_pad_net(lines: list[str], pad_id: str, net: str) -> list[str]:
    hits = 0
    out = []
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "PAD_NET" and body.get("padNet") is not None:
            try:
                link = json.loads(head["id"])
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                link = None
            if isinstance(link, list) and len(link) >= 4 \
                    and str(link[3]) == str(pad_id):
                body = dict(body, padNet=net)
                line = _join(head, body)
                hits += 1
        out.append(line)
    assert hits == 1, f"PAD_NET {pad_id} 应出现一次，实际 {hits}"
    return out


def _write_tmp(lines: list[str], suffix: str) -> Path:
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False,
                                   encoding="utf-8")
    f.write("\n".join(lines))
    f.close()
    return Path(f.name)


def _mutate_components(lines: list[str], **fields) -> tuple[list[str], int]:
    """把全部 COMPONENT 记录的指定字段改写为给定值，返回 (行, 命中数)。"""
    hits = 0
    out = []
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "COMPONENT":
            body = dict(body, **fields)
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits >= 1, "COMPONENT 变异应至少命中一次"
    return out, hits


def _replace_pad_num(lines: list[str], pad_id: str, new_number: str) -> list[str]:
    hits = 0
    out = []
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "PAD" and head.get("id") == pad_id:
            body = dict(body, num=new_number)
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits == 1, f"PAD {pad_id} 应出现一次，实际 {hits}"
    return out


def _swap_pin_numbers(lines: list[str], part_id: str,
                      mapping: dict[str, str]) -> list[str]:
    """按 (partId, Pin Number) 标签改写某个符号的编号属性。"""
    hits = []
    out = []
    for line in lines:
        head, body = _split_line(line)
        if (head.get("type") == "ATTR"
                and body.get("key") == "Pin Number"
                and body.get("partId") == part_id
                and body.get("value") in mapping):
            hits.append(body["value"])
            body = dict(body, value=mapping[body["value"]])
            line = _join(head, body)
        out.append(line)
    assert len(hits) == 2, f"{part_id} 的 Pin Number 变异应同时命中两个引脚"
    return out


def _replace_pin_name(lines: list[str], part_id: str,
                      old_value: str, new_value: str) -> list[str]:
    """按 (partId, Pin Name 值) 改写单个符号引脚的 Pin Name 属性。"""
    hits = 0
    out = []
    for line in lines:
        head, body = _split_line(line)
        if (head.get("type") == "ATTR"
                and body.get("key") == "Pin Name"
                and body.get("partId") == part_id
                and body.get("value") == old_value):
            body = dict(body, value=new_value)
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits == 1, f"{part_id} 的 Pin Name {old_value!r} 应命中一次"
    return out


def _duplicate_designator(lines: list[str], component_id: str,
                         new_component_id: str) -> list[str]:
    """Clone an instance and its Designator ATTR under a new component id.

    The duplicate keeps the same Designator and partId, which is the invalid
    condition that pairing must not guess through.
    """
    cloned = []
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "COMPONENT" and head.get("id") == component_id:
            cloned.append(_join(dict(head, id=new_component_id), dict(body)))
        elif (head.get("type") == "ATTR"
              and body.get("key") == "Designator"
              and body.get("parentId") == component_id):
            cloned.append(_join(
                dict(head, id=f"{new_component_id}-attr"),
                dict(body, parentId=new_component_id)))
    assert len(cloned) == 2, cloned
    return lines + cloned


def _error_kinds(result: dict) -> list[str]:
    return [f["kind"] for f in result["findings"] if f.get("severity", "error") == "error"]


def _all_kinds(result: dict) -> list[str]:
    return [f["kind"] for f in result["findings"]]


def _component(result: dict, designator: str) -> dict:
    return next(c for c in result["components"] if c["designator"] == designator)


# Round NS：参照表形态案例的双器件参照（D1 可变、R1 固定正确），
# 使 NO_REFERENCE 不混入形态断言。
_R1_REFERENCE = {
    "model": "0603WAF1002T5E", "symmetric": True,
    "pins": {"1": "1", "2": "2"},
}


def _d1_reference(**overrides) -> dict:
    row = {"model": "KT-0603R", "pins": {"1": "A", "2": "K"}}
    row.update(overrides)
    return row


def _with_d1_reference(row: dict, pcb=PCB) -> dict:
    return check_pin_mapping(SCHEMATIC, pcb, references=[row, _R1_REFERENCE])


_EXPECTED_BASELINE_SUMMARY = {
    "matched": 2,
    "error_findings": 0,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {},
}

_EXPECTED_BASELINE_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_DUPLICATE_FINDING = {
    "kind": "DUPLICATE_DESIGNATOR",
    "severity": "error",
    "message": (
        "位号 'd1' 实例数量不唯一（符号侧 2 个、PCB 侧 1 个），"
        "无法唯一配对，该位号不进入逐器件对账"
    ),
    "detail": {
        "designator": "d1",
        "schematic_count": 2,
        "pcb_count": 1,
        "schematic_component_ids": [D1_COMPONENT_ID, "e9900001"],
        "pcb_component_ids": ["8052bcab54d49116"],
    },
    "net": None,
    "x": None,
    "y": None,
}

_EXPECTED_DUPLICATE_SUMMARY = {
    "matched": 1,
    "error_findings": 1,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {"DUPLICATE_DESIGNATOR": 1},
}

_EXPECTED_DUPLICATE_COVERAGE = {
    "schematic_instances": 6,
    "physical_components_matched": 1,
    "schematic_instances_without_pcb": 5,
    "pcb_components_without_schematic": 1,
    "reference_entries": 4,
    "matched_components_with_reference": 1,
}


def _expected_baseline_result() -> dict:
    return {
        "schematic": str(SCHEMATIC),
        "pcb": str(PCB),
        "reference_file": str(
            Path(__file__).resolve().parents[1] / "src" / "geotruth"
            / "pin_refs.json"),
        "components": [
            {
                "designator": "D1",
                "model": "KT-0603R",
                "schematic_model": "KT-0603R",
                "pcb_model": "KT-0603R",
                "schematic_part_id": "KT-0603R.1",
                "pcb_component_id": "8052bcab54d49116",
                "reference_model": "KT-0603R",
                "symbol_pins": [
                    {
                        "number": "2",
                        "name": "K",
                        "net": "GND",
                        "position": (520.0, 300.0),
                    },
                    {
                        "number": "1",
                        "name": "A",
                        "net": None,
                        "position": (480.0, 300.0),
                    },
                ],
                "pcb_pads": [
                    {
                        "number": "2",
                        "net": "GND",
                        "local_center": [-29.528, -0.002],
                        "center": [177.148, -229.4514],
                    },
                    {
                        "number": "1",
                        "net": "$1N1",
                        "local_center": [29.532, -0.002],
                        "center": [236.208, -229.4514],
                    },
                ],
            },
            {
                "designator": "R1",
                "model": "0603WAF1002T5E",
                "schematic_model": "0603WAF1002T5E",
                "pcb_model": "0603WAF1002T5E",
                "schematic_part_id": "0603WAF1002T5E.1",
                "pcb_component_id": "da46aaf6401a214b",
                "reference_model": "0603WAF1002T5E",
                "symbol_pins": [
                    {
                        "number": "2",
                        "name": "2",
                        "net": None,
                        "position": (320.0, 300.0),
                    },
                    {
                        "number": "1",
                        "name": "1",
                        "net": "VCC",
                        "position": (280.0, 300.0),
                    },
                ],
                "pcb_pads": [
                    {
                        "number": "2",
                        "net": "$1N1",
                        "local_center": [29.66, 0.0],
                        "center": [87.191, -229.4494],
                    },
                    {
                        "number": "1",
                        "net": "VCC",
                        "local_center": [-29.66, 0.0],
                        "center": [27.871, -229.4494],
                    },
                ],
            },
        ],
        "matched": 2,
        "unmatched_schematic": [
            {
                "designator": None,
                "model": "3faece34a69a1152",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": None,
                "model": "Power-5V",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": None,
                "model": "Ground-GND",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
        ],
        "unmatched_pcb": [],
        "findings": [],
        "summary": {
            "matched": 2,
            "error_findings": 0,
            "info_findings": 0,
            "no_reference": 0,
            "by_kind": {},
        },
        "coverage": {
            "schematic_instances": 5,
            "physical_components_matched": 2,
            "schematic_instances_without_pcb": 3,
            "pcb_components_without_schematic": 0,
            "reference_entries": 4,
            "matched_components_with_reference": 2,
        },
    }


def _expected_duplicate_finding() -> dict:
    return {
        "kind": "DUPLICATE_DESIGNATOR",
        "severity": "error",
        "message": (
            "位号 'd1' 实例数量不唯一（符号侧 2 个、PCB 侧 1 个），"
            "无法唯一配对，该位号不进入逐器件对账"
        ),
        "net": None,
        "x": None,
        "y": None,
        "detail": {
            "designator": "d1",
            "schematic_count": 2,
            "pcb_count": 1,
            "schematic_component_ids": [D1_COMPONENT_ID, "e9900001"],
            "pcb_component_ids": ["8052bcab54d49116"],
        },
    }


def _expected_duplicate_result(schematic_path: Path) -> dict:
    return {
        "schematic": str(Path(schematic_path)),
        "pcb": str(PCB),
        "reference_file": str(
            Path(__file__).resolve().parents[1] / "src" / "geotruth"
            / "pin_refs.json"),
        "components": [
            {
                "designator": "R1",
                "model": "0603WAF1002T5E",
                "schematic_model": "0603WAF1002T5E",
                "pcb_model": "0603WAF1002T5E",
                "schematic_part_id": "0603WAF1002T5E.1",
                "pcb_component_id": "da46aaf6401a214b",
                "reference_model": "0603WAF1002T5E",
                "symbol_pins": [
                    {
                        "number": "2",
                        "name": "2",
                        "net": None,
                        "position": (320.0, 300.0),
                    },
                    {
                        "number": "1",
                        "name": "1",
                        "net": "VCC",
                        "position": (280.0, 300.0),
                    },
                ],
                "pcb_pads": [
                    {
                        "number": "2",
                        "net": "$1N1",
                        "local_center": [29.66, 0.0],
                        "center": [87.191, -229.4494],
                    },
                    {
                        "number": "1",
                        "net": "VCC",
                        "local_center": [-29.66, 0.0],
                        "center": [27.871, -229.4494],
                    },
                ],
            },
        ],
        "matched": 1,
        "unmatched_schematic": [
            {
                "designator": None,
                "model": "3faece34a69a1152",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": "D1",
                "model": "KT-0603R",
                "part_id": "KT-0603R.1",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": None,
                "model": "Power-5V",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": None,
                "model": "Ground-GND",
                "part_id": "pid8a0e77bacb214e",
                "reason": "no PCB component with this designator",
            },
            {
                "designator": "D1",
                "model": "KT-0603R",
                "part_id": "KT-0603R.1",
                "reason": "no PCB component with this designator",
            },
        ],
        "unmatched_pcb": [
            {
                "designator": "D1",
                "model": "KT-0603R",
                "component_id": "8052bcab54d49116",
                "reason": "no schematic component with this designator",
            },
        ],
        "findings": [_expected_duplicate_finding()],
        "summary": {
            "matched": 1,
            "error_findings": 1,
            "info_findings": 0,
            "no_reference": 0,
            "by_kind": {"DUPLICATE_DESIGNATOR": 1},
        },
        "coverage": {
            "schematic_instances": 6,
            "physical_components_matched": 1,
            "schematic_instances_without_pcb": 5,
            "pcb_components_without_schematic": 1,
            "reference_entries": 4,
            "matched_components_with_reference": 1,
        },
    }


_UNMATCHED_SCHEMATIC_BASELINE = [
    {
        "designator": None,
        "model": "3faece34a69a1152",
        "part_id": "pid8a0e77bacb214e",
        "reason": "no PCB component with this designator",
    },
    {
        "designator": None,
        "model": "Power-5V",
        "part_id": "pid8a0e77bacb214e",
        "reason": "no PCB component with this designator",
    },
    {
        "designator": None,
        "model": "Ground-GND",
        "part_id": "pid8a0e77bacb214e",
        "reason": "no PCB component with this designator",
    },
]

_EXPECTED_SWAP_D1_SUMMARY = {
    "matched": 2,
    # Round TJ：交换编号后 pin1 原理图网络 GND 与焊盘 $1N1
    # 不一致新增 PIN_PAD_NET_MISMATCH；Round TK $ 自动名
    # 降级 info，错误数 3、info 1。
    "error_findings": 3,
    "info_findings": 1,
    "no_reference": 0,
    "by_kind": {"PIN_PAD_NET_MISMATCH": 1,
                "PIN_FUNCTION_MISMATCH": 2, "POLARITY_NET_SUSPECT": 1},
}

_EXPECTED_SWAP_D1_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_PAD_NUM_SUMMARY = {
    "matched": 2,
    "error_findings": 1,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {"PIN_PAD_NUMBER_MISMATCH": 1},
}

_EXPECTED_PAD_NUM_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_SYM_R1_SUMMARY = {
    "matched": 2,
    "error_findings": 0,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {},
}

_EXPECTED_SYM_R1_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_COLLAPSE_SUMMARY = {
    "matched": 2,
    # Round TJ：焊盘 2 改 $1N1 后与原理图 GND 亦不一致，
    # 新增 PIN_PAD_NET_MISMATCH；Round TK $ 自动名降级
    # info，错误数 1、info 1。
    "error_findings": 1,
    "info_findings": 1,
    "no_reference": 0,
    "by_kind": {"PIN_PAD_NET_MISMATCH": 1, "PIN_NET_COLLAPSE": 1},
}

_EXPECTED_COLLAPSE_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_CATHODE_SUPPLY_SUMMARY = {
    "matched": 2,
    # Round TJ：焊盘 2 改 VCC 后与原理图 GND 亦不一致，
    # 新增 PIN_PAD_NET_MISMATCH，错误数 1 -> 2。
    "error_findings": 2,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {"PIN_PAD_NET_MISMATCH": 1, "POLARITY_NET_SUSPECT": 1},
}

_EXPECTED_CATHODE_SUPPLY_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_FUNCTION_MISMATCH_SUMMARY = {
    "matched": 2,
    "error_findings": 1,
    "info_findings": 0,
    "no_reference": 0,
    "by_kind": {"PIN_FUNCTION_MISMATCH": 1},
}

_EXPECTED_FUNCTION_MISMATCH_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 4,
    "matched_components_with_reference": 2,
}

_EXPECTED_NO_REFERENCE_SUMMARY = {
    "matched": 2,
    "error_findings": 0,
    "info_findings": 2,
    "no_reference": 2,
    "by_kind": {"NO_REFERENCE": 2},
}

_EXPECTED_NO_REFERENCE_COVERAGE = {
    "schematic_instances": 5,
    "physical_components_matched": 2,
    "schematic_instances_without_pcb": 3,
    "pcb_components_without_schematic": 0,
    "reference_entries": 0,
    "matched_components_with_reference": 0,
}


def _expected_swap_d1_findings() -> list[dict]:
    return [
        {
            # Round TJ 新增：编号交换后 GND 引脚落到 $1N1 焊盘；
            # Round TK $ 自动名降级 info。
            "kind": "PIN_PAD_NET_MISMATCH",
            "severity": "info",
            "message": "器件 D1：引脚 1 原理图网络 'GND' "
                       "与焊盘网络 '$1N1' 不一致",
            "net": "$1N1",
            "x": None,
            "y": None,
            "detail": {
                "designator": "D1",
                "number": "1",
                "schematic_net": "GND",
                "pcb_net": "$1N1",
                "auto_net_name": True,
            },
        },
        {
            "kind": "PIN_FUNCTION_MISMATCH",
            "severity": "error",
            "message": "器件 D1：焊盘 1 的符号功能 'K' 与参考定义 'A' 不一致",
            "net": "$1N1",
            "x": None,
            "y": None,
            "detail": {
                "designator": "D1",
                "number": "1",
                "symbol_name": "K",
                "reference": "A",
            },
        },
        {
            "kind": "PIN_FUNCTION_MISMATCH",
            "severity": "error",
            "message": "器件 D1：焊盘 2 的符号功能 'A' 与参考定义 'K' 不一致",
            "net": "GND",
            "x": None,
            "y": None,
            "detail": {
                "designator": "D1",
                "number": "2",
                "symbol_name": "A",
                "reference": "K",
            },
        },
        {
            "kind": "POLARITY_NET_SUSPECT",
            "severity": "error",
            "message": "极性器件 D1：阳极引脚 2 接到 GND 类网络 'GND'",
            "net": "GND",
            "x": None,
            "y": None,
            "detail": {
                "designator": "D1",
                "number": "2",
                "function": "A",
                "net": "GND",
                "reason": "anode_on_ground_like_net",
            },
        },
    ]


def _expected_pad_num_finding() -> dict:
    return {
        "kind": "PIN_PAD_NUMBER_MISMATCH",
        "severity": "error",
        "message": (
            "器件 D1：符号引脚编号 ['1', '2'] 与焊盘编号 ['1', '3'] 不一致；"
            "仅符号=['2']，仅焊盘=['3']"
        ),
        "net": None,
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "pad_numbers": ["1", "3"],
            "pad_only": ["3"],
            "symbol_only": ["2"],
            "symbol_pins": ["1", "2"],
        },
    }


def _expected_pin_function_mismatch_finding() -> dict:
    return {
        "kind": "PIN_FUNCTION_MISMATCH",
        "severity": "error",
        "message": "器件 D1：焊盘 1 的符号功能 'Z' 与参考定义 'A' 不一致",
        "net": "$1N1",
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "number": "1",
            "symbol_name": "Z",
            "reference": "A",
        },
    }


def _expected_no_reference_findings() -> list[dict]:
    return [
        {
            "kind": "NO_REFERENCE",
            "severity": "info",
            "message": (
                "器件 D1（型号 KT-0603R）不在 pins.json 参照表中，"
                "未启用功能/极性判定"
            ),
            "net": None,
            "x": None,
            "y": None,
            "detail": {
                "designator": "D1",
                "model": "KT-0603R",
                "schematic_part_id": "KT-0603R.1",
            },
        },
        {
            "kind": "NO_REFERENCE",
            "severity": "info",
            "message": (
                "器件 R1（型号 0603WAF1002T5E）不在 pins.json 参照表中，"
                "未启用功能/极性判定"
            ),
            "net": None,
            "x": None,
            "y": None,
            "detail": {
                "designator": "R1",
                "model": "0603WAF1002T5E",
                "schematic_part_id": "0603WAF1002T5E.1",
            },
        },
    ]


def _expected_r1_component() -> dict:
    return {
        "designator": "R1",
        "model": "0603WAF1002T5E",
        "schematic_model": "0603WAF1002T5E",
        "pcb_model": "0603WAF1002T5E",
        "schematic_part_id": "0603WAF1002T5E.1",
        "pcb_component_id": "da46aaf6401a214b",
        "reference_model": "0603WAF1002T5E",
        "symbol_pins": [
            {
                "number": "2",
                "name": "2",
                "net": None,
                "position": (320.0, 300.0),
            },
            {
                "number": "1",
                "name": "1",
                "net": "VCC",
                "position": (280.0, 300.0),
            },
        ],
        "pcb_pads": [
            {
                "number": "2",
                "net": "$1N1",
                "local_center": [29.66, 0.0],
                "center": [87.191, -229.4494],
            },
            {
                "number": "1",
                "net": "VCC",
                "local_center": [-29.66, 0.0],
                "center": [27.871, -229.4494],
            },
        ],
    }


def _expected_d1_component(symbol_pins: list[dict],
                           pcb_pads: list[dict]) -> dict:
    return {
        "designator": "D1",
        "model": "KT-0603R",
        "schematic_model": "KT-0603R",
        "pcb_model": "KT-0603R",
        "schematic_part_id": "KT-0603R.1",
        "pcb_component_id": "8052bcab54d49116",
        "reference_model": "KT-0603R",
        "symbol_pins": symbol_pins,
        "pcb_pads": pcb_pads,
    }


_D1_BASELINE_SYMBOL_PINS = [
    {"number": "2", "name": "K", "net": "GND", "position": (520.0, 300.0)},
    {"number": "1", "name": "A", "net": None, "position": (480.0, 300.0)},
]

_D1_BASELINE_PCB_PADS = [
    {
        "number": "2",
        "net": "GND",
        "local_center": [-29.528, -0.002],
        "center": [177.148, -229.4514],
    },
    {
        "number": "1",
        "net": "$1N1",
        "local_center": [29.532, -0.002],
        "center": [236.208, -229.4514],
    },
]


def _reference_file_path() -> str:
    return str(Path(__file__).resolve().parents[1] / "src" / "geotruth"
               / "pin_refs.json")


def _expected_swap_d1_result(schematic_path: Path) -> dict:
    swapped_symbol_pins = [
        {"number": "1", "name": "K", "net": "GND", "position": (520.0, 300.0)},
        {"number": "2", "name": "A", "net": None, "position": (480.0, 300.0)},
    ]
    return {
        "schematic": str(Path(schematic_path)),
        "pcb": str(PCB),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component(swapped_symbol_pins,
                                   [dict(p) for p in _D1_BASELINE_PCB_PADS]),
            _expected_r1_component(),
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": _expected_swap_d1_findings(),
        "summary": dict(_EXPECTED_SWAP_D1_SUMMARY,
                        by_kind={"PIN_PAD_NET_MISMATCH": 1,
                                 "PIN_FUNCTION_MISMATCH": 2,
                                 "POLARITY_NET_SUSPECT": 1}),
        "coverage": dict(_EXPECTED_SWAP_D1_COVERAGE),
    }


def _expected_pad_num_result(pcb_path: Path) -> dict:
    mutated_pads = [
        {
            "number": "3",
            "net": "GND",
            "local_center": [-29.528, -0.002],
            "center": [177.148, -229.4514],
        },
        dict(_D1_BASELINE_PCB_PADS[1]),
    ]
    return {
        "schematic": str(SCHEMATIC),
        "pcb": str(Path(pcb_path)),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component([dict(p) for p in _D1_BASELINE_SYMBOL_PINS],
                                   mutated_pads),
            _expected_r1_component(),
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": [_expected_pad_num_finding()],
        "summary": dict(_EXPECTED_PAD_NUM_SUMMARY,
                        by_kind={"PIN_PAD_NUMBER_MISMATCH": 1}),
        "coverage": dict(_EXPECTED_PAD_NUM_COVERAGE),
    }


def _expected_function_mismatch_result(schematic_path: Path) -> dict:
    return {
        "schematic": str(Path(schematic_path)),
        "pcb": str(PCB),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component(
                [
                    {
                        "number": "2",
                        "name": "K",
                        "net": "GND",
                        "position": (520.0, 300.0),
                    },
                    {
                        "number": "1",
                        "name": "Z",
                        "net": None,
                        "position": (480.0, 300.0),
                    },
                ],
                [dict(p) for p in _D1_BASELINE_PCB_PADS],
            ),
            _expected_r1_component(),
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": [_expected_pin_function_mismatch_finding()],
        "summary": dict(
            _EXPECTED_FUNCTION_MISMATCH_SUMMARY,
            by_kind={"PIN_FUNCTION_MISMATCH": 1},
        ),
        "coverage": dict(_EXPECTED_FUNCTION_MISMATCH_COVERAGE),
    }


def _expected_no_reference_result() -> dict:
    d1 = _expected_d1_component(
        [dict(p) for p in _D1_BASELINE_SYMBOL_PINS],
        [dict(p) for p in _D1_BASELINE_PCB_PADS],
    )
    d1["reference_model"] = None
    r1 = _expected_r1_component()
    r1["reference_model"] = None
    return {
        "schematic": str(SCHEMATIC),
        "pcb": str(PCB),
        "reference_file": None,
        "components": [d1, r1],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": _expected_no_reference_findings(),
        "summary": dict(
            _EXPECTED_NO_REFERENCE_SUMMARY,
            by_kind={"NO_REFERENCE": 2},
        ),
        "coverage": dict(_EXPECTED_NO_REFERENCE_COVERAGE),
    }


def _expected_collapse_net_mismatch_finding() -> dict:
    # Round TJ 新增：collapse 场景焊盘 2 网络改 $1N1，
    # 原理图引脚 2 网络 GND，两侧不一致。Round TK：$ 自动
    # 网名降级 info 并披露 auto_net_name。
    return {
        "kind": "PIN_PAD_NET_MISMATCH",
        "severity": "info",
        "message": "器件 D1：引脚 2 原理图网络 'GND' "
                   "与焊盘网络 '$1N1' 不一致",
        "net": "$1N1",
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "number": "2",
            "schematic_net": "GND",
            "pcb_net": "$1N1",
            "auto_net_name": True,
        },
    }


def _expected_pin_net_collapse_finding() -> dict:
    return {
        "kind": "PIN_NET_COLLAPSE",
        "severity": "error",
        "message": "器件 D1：焊盘 ['1', '2'] 同接同一网络 '$1N1'，两端被旁路",
        "net": "$1N1",
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "numbers": ["1", "2"],
            "net": "$1N1",
        },
    }


def _expected_cathode_net_mismatch_finding() -> dict:
    # Round TJ 新增：cathode 场景焊盘 2 网络改 VCC，
    # 原理图引脚 2 网络 GND，两侧不一致。
    return {
        "kind": "PIN_PAD_NET_MISMATCH",
        "severity": "error",
        "message": "器件 D1：引脚 2 原理图网络 'GND' "
                   "与焊盘网络 'VCC' 不一致",
        "net": "VCC",
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "number": "2",
            "schematic_net": "GND",
            "pcb_net": "VCC",
        },
    }


def _expected_cathode_supply_finding() -> dict:
    return {
        "kind": "POLARITY_NET_SUSPECT",
        "severity": "error",
        "message": "极性器件 D1：阴极引脚 2 接到 VCC 类网络 'VCC'",
        "net": "VCC",
        "x": None,
        "y": None,
        "detail": {
            "designator": "D1",
            "number": "2",
            "function": "K",
            "net": "VCC",
            "reason": "cathode_on_supply_like_net",
        },
    }


def _expected_collapse_result(pcb_path: Path) -> dict:
    collapsed_pads = [
        {
            "number": "2",
            "net": "$1N1",
            "local_center": [-29.528, -0.002],
            "center": [177.148, -229.4514],
        },
        dict(_D1_BASELINE_PCB_PADS[1]),
    ]
    return {
        "schematic": str(SCHEMATIC),
        "pcb": str(Path(pcb_path)),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component([dict(p) for p in _D1_BASELINE_SYMBOL_PINS],
                                   collapsed_pads),
            _expected_r1_component(),
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": [_expected_collapse_net_mismatch_finding(),
                     _expected_pin_net_collapse_finding()],
        "summary": dict(_EXPECTED_COLLAPSE_SUMMARY,
                        by_kind={"PIN_PAD_NET_MISMATCH": 1,
                                 "PIN_NET_COLLAPSE": 1}),
        "coverage": dict(_EXPECTED_COLLAPSE_COVERAGE),
    }


def _expected_cathode_supply_result(pcb_path: Path) -> dict:
    supply_pads = [
        {
            "number": "2",
            "net": "VCC",
            "local_center": [-29.528, -0.002],
            "center": [177.148, -229.4514],
        },
        dict(_D1_BASELINE_PCB_PADS[1]),
    ]
    return {
        "schematic": str(SCHEMATIC),
        "pcb": str(Path(pcb_path)),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component([dict(p) for p in _D1_BASELINE_SYMBOL_PINS],
                                   supply_pads),
            _expected_r1_component(),
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": [_expected_cathode_net_mismatch_finding(),
                     _expected_cathode_supply_finding()],
        "summary": dict(_EXPECTED_CATHODE_SUPPLY_SUMMARY,
                        by_kind={"PIN_PAD_NET_MISMATCH": 1,
                                 "POLARITY_NET_SUSPECT": 1}),
        "coverage": dict(_EXPECTED_CATHODE_SUPPLY_COVERAGE),
    }


def _expected_sym_r1_result(schematic_path: Path) -> dict:
    r1 = _expected_r1_component()
    r1["symbol_pins"] = [
        {"number": "1", "name": "2", "net": None, "position": (320.0, 300.0)},
        {"number": "2", "name": "1", "net": "VCC", "position": (280.0, 300.0)},
    ]
    return {
        "schematic": str(Path(schematic_path)),
        "pcb": str(PCB),
        "reference_file": _reference_file_path(),
        "components": [
            _expected_d1_component([dict(p) for p in _D1_BASELINE_SYMBOL_PINS],
                                   [dict(p) for p in _D1_BASELINE_PCB_PADS]),
            r1,
        ],
        "matched": 2,
        "unmatched_schematic": [dict(u) for u in _UNMATCHED_SCHEMATIC_BASELINE],
        "unmatched_pcb": [],
        "findings": [],
        "summary": dict(_EXPECTED_SYM_R1_SUMMARY, by_kind={}),
        "coverage": dict(_EXPECTED_SYM_R1_COVERAGE),
    }


def test_baseline_is_handoff_clean():
    result = check_pin_mapping(SCHEMATIC, PCB)
    assert result["matched"] == 2, result["matched"]
    assert _error_kinds(result) == [], result["findings"]
    assert result["summary"]["no_reference"] == 0
    assert result["coverage"]["physical_components_matched"] == 2
    assert result["coverage"]["matched_components_with_reference"] == 2
    assert result["findings"] == []
    assert result["summary"] == _EXPECTED_BASELINE_SUMMARY
    assert result["coverage"] == _EXPECTED_BASELINE_COVERAGE
    assert result["findings"] == []
    assert result == _expected_baseline_result()


def test_duplicate_designator_is_reported_not_silently_skipped():
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _duplicate_designator(lines, D1_COMPONENT_ID, "e9900001")
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    hits = [f for f in result["findings"]
            if f["kind"] == "DUPLICATE_DESIGNATOR"]
    assert len(hits) == 1, result["findings"]
    hit = hits[0]
    assert hit["severity"] == "error"
    assert hit["detail"]["schematic_count"] == 2
    assert hit["detail"]["pcb_count"] == 1
    assert result["summary"]["by_kind"]["DUPLICATE_DESIGNATOR"] == 1
    assert result["summary"]["error_findings"] == 1
    # D1 不再参与配对；唯一的其余配对 R1 仍保持干净。
    assert result["matched"] == 1, result["matched"]
    assert result["summary"]["info_findings"] == 0
    expected_finding = _expected_duplicate_finding()
    assert hit == expected_finding
    assert result["findings"] == [expected_finding]
    assert result == _expected_duplicate_result(tmp)


def test_duplicate_designator_detail_exact_kind_and_fields():
    # 专用回归：克隆 D1 实例及其 Designator 后只报一条 DUPLICATE_DESIGNATOR，
    # 且 kind/severity/detail/message 逐字段精确。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _duplicate_designator(lines, D1_COMPONENT_ID, "e9900001")
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    assert _error_kinds(result) == ["DUPLICATE_DESIGNATOR"], result["findings"]
    (finding,) = result["findings"]
    assert finding["kind"] == "DUPLICATE_DESIGNATOR"
    assert finding["severity"] == "error"
    assert finding["detail"] == {
        "designator": "d1",
        "schematic_count": 2,
        "pcb_count": 1,
        "schematic_component_ids": [D1_COMPONENT_ID, "e9900001"],
        "pcb_component_ids": ["8052bcab54d49116"],
    }
    assert finding["message"] == (
        "位号 'd1' 实例数量不唯一（符号侧 2 个、PCB 侧 1 个），"
        "无法唯一配对，该位号不进入逐器件对账"
    )
    assert result["summary"]["by_kind"]["DUPLICATE_DESIGNATOR"] == 1
    assert result["summary"]["error_findings"] == 1
    expected_finding = _expected_duplicate_finding()
    assert finding == expected_finding
    assert result["findings"] == [expected_finding]
    assert result == _expected_duplicate_result(tmp)


def test_symbol_pins_are_not_shared_between_instances():
    components = _load_schematic(SCHEMATIC)
    network_symbols = [c for c in components
                       if c.part_id == "pid8a0e77bacb214e"]
    assert len(network_symbols) == 3
    first, second = network_symbols[0], network_symbols[1]
    assert first.pins is not second.pins
    assert sum(1 for a in first.pins for b in second.pins if a is b) == 0
    # Round TO：Power/Ground 变体不再并集为 2 脚；
    # 无选定者空模板，选定者各 1 脚。
    assert [len(c.pins) for c in network_symbols] == [0, 1, 1]


def test_pin_number_name_and_net_fields_are_readable():
    result = check_pin_mapping(SCHEMATIC, PCB)
    d1 = _component(result, "D1")
    pins = {pin["number"]: pin for pin in d1["symbol_pins"]}
    pads = {pin["number"]: pin for pin in d1["pcb_pads"]}
    assert pins["1"]["name"] == "A"
    assert pins["2"]["name"] == "K"
    # PIN 模板本身没有网络；$1N1 线段在 Schematic 无网络标号，保持未知。
    assert pins["1"]["net"] is None
    assert pins["2"]["net"] == "GND"
    # PCB 侧由 PAD_NET 给出网络，且几何中心可读。
    assert pads["1"]["net"] == "$1N1"
    assert pads["2"]["net"] == "GND"
    assert d1["reference_model"] == "KT-0603R"
    assert d1["schematic_model"] == d1["pcb_model"] == "KT-0603R"
    assert result == _expected_baseline_result()


def test_swapping_d1_pin_numbers_is_found():
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _swap_pin_numbers(lines, D1_PART_ID, {"1": "2", "2": "1"})
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    kinds = _error_kinds(result)
    # Round TK：PIN_PAD_NET_MISMATCH 因 $ 自动名降级 info，
    # 不在 error kinds 内（findings 全表仍含，见下）。
    assert kinds == [
        "PIN_FUNCTION_MISMATCH",
        "PIN_FUNCTION_MISMATCH",
        "POLARITY_NET_SUSPECT",
    ], kinds
    expected_findings = _expected_swap_d1_findings()
    mismatches = [f for f in result["findings"]
                  if f["kind"] == "PIN_FUNCTION_MISMATCH"]
    assert mismatches == expected_findings[1:3], mismatches
    polarity = [f for f in result["findings"]
                if f["kind"] == "POLARITY_NET_SUSPECT"]
    assert polarity == expected_findings[3:], polarity
    assert result["findings"] == expected_findings
    assert result["summary"] == dict(
        _EXPECTED_SWAP_D1_SUMMARY,
        by_kind={"PIN_PAD_NET_MISMATCH": 1,
                 "PIN_FUNCTION_MISMATCH": 2, "POLARITY_NET_SUSPECT": 1})
    assert result["coverage"] == _EXPECTED_SWAP_D1_COVERAGE
    assert result == _expected_swap_d1_result(tmp)


def test_mutated_pad_number_breaks_number_set():
    lines = PCB.read_text(encoding="utf-8").splitlines()
    lines = _replace_pad_num(lines, D1_PAD_2_ID, "3")
    tmp = _write_tmp(lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp)
    kinds = _error_kinds(result)
    assert kinds == ["PIN_PAD_NUMBER_MISMATCH"], kinds
    hits = [f for f in result["findings"]
            if f["kind"] == "PIN_PAD_NUMBER_MISMATCH"]
    assert len(hits) == 1, hits
    assert hits[0]["detail"] == {
        "designator": "D1",
        "pad_numbers": ["1", "3"],
        "pad_only": ["3"],
        "symbol_only": ["2"],
        "symbol_pins": ["1", "2"],
    }
    expected_finding = _expected_pad_num_finding()
    assert hits[0] == expected_finding
    assert result["findings"] == [expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_PAD_NUM_SUMMARY,
        by_kind={"PIN_PAD_NUMBER_MISMATCH": 1})
    assert result["coverage"] == _EXPECTED_PAD_NUM_COVERAGE
    assert result == _expected_pad_num_result(tmp)


def test_symmetric_resistor_number_swap_is_not_an_error():
    # 对称电阻的 1/2 对调在电气上等价；不应因为名称/编号交换产生功能误报。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _swap_pin_numbers(lines, R1_PART_ID, {"1": "2", "2": "1"})
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    assert _error_kinds(result) == [], result["findings"]
    assert _all_kinds(result) == [], result["findings"]
    assert result["findings"] == []
    assert result["summary"] == dict(_EXPECTED_SYM_R1_SUMMARY, by_kind={})
    assert result["coverage"] == _EXPECTED_SYM_R1_COVERAGE
    assert result == _expected_sym_r1_result(tmp)


def test_two_pad_component_with_both_pads_on_same_net_collapses():
    # D1 的两个焊盘都落到 $1N1：LED 两端被旁路，属于可客观复核的映射错误。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    lines = _replace_pad_net(lines, D1_PAD_2_ID, "$1N1")
    tmp = _write_tmp(lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp)
    hits = [f for f in result["findings"]
            if f["kind"] == "PIN_NET_COLLAPSE"]
    assert len(hits) == 1, result["findings"]
    assert hits[0]["severity"] == "error"
    assert hits[0]["net"] == "$1N1"
    assert hits[0]["detail"]["designator"] == "D1"
    assert sorted(hits[0]["detail"]["numbers"]) == ["1", "2"]
    # Round TJ：另有 PIN_PAD_NET_MISMATCH 一条；Round TK
    # $ 自动名降级 info，错误数 1、info 1。
    assert result["summary"]["error_findings"] == 1
    assert result["summary"]["info_findings"] == 1
    expected_finding = _expected_pin_net_collapse_finding()
    assert hits[0] == expected_finding
    assert result["findings"] == [
        _expected_collapse_net_mismatch_finding(), expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_COLLAPSE_SUMMARY,
        by_kind={"PIN_PAD_NET_MISMATCH": 1, "PIN_NET_COLLAPSE": 1})
    assert result["coverage"] == _EXPECTED_COLLAPSE_COVERAGE
    assert result == _expected_collapse_result(tmp)


def test_pin_net_collapse_detail_exact_kind_and_fields():
    # 专用回归：D1 两焊盘同接 $1N1 时报 PIN_NET_COLLAPSE
    # （Round TJ 起另有 PIN_PAD_NET_MISMATCH），
    # 且 kind/net/detail 逐字段精确。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    lines = _replace_pad_net(lines, D1_PAD_2_ID, "$1N1")
    tmp = _write_tmp(lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp)
    # Round TK：mismatch 因 $ 自动名降级 info，不在 error 内。
    assert _error_kinds(result) == ["PIN_NET_COLLAPSE"], \
        result["findings"]
    finding = result["findings"][1]
    assert finding["kind"] == "PIN_NET_COLLAPSE"
    assert finding["severity"] == "error"
    assert finding["net"] == "$1N1"
    assert finding["detail"] == {
        "designator": "D1",
        "numbers": ["1", "2"],
        "net": "$1N1",
    }
    assert finding["message"] == (
        "器件 D1：焊盘 ['1', '2'] 同接同一网络 '$1N1'，两端被旁路"
    )
    expected_finding = _expected_pin_net_collapse_finding()
    assert finding == expected_finding
    assert result["findings"] == [
        _expected_collapse_net_mismatch_finding(), expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_COLLAPSE_SUMMARY,
        by_kind={"PIN_PAD_NET_MISMATCH": 1, "PIN_NET_COLLAPSE": 1})
    assert result["coverage"] == _EXPECTED_COLLAPSE_COVERAGE
    assert result == _expected_collapse_result(tmp)


def test_polarity_cathode_on_supply_detail_exact_kind_and_fields():
    # 专用回归：D1 阴极焊盘从 GND 改接 VCC 类网络时报
    # POLARITY_NET_SUSPECT（Round TJ 起另有
    # PIN_PAD_NET_MISMATCH），且 kind/net/detail 逐字段精确。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    lines = _replace_pad_net(lines, D1_PAD_2_ID, "VCC")
    tmp = _write_tmp(lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp)
    assert _error_kinds(result) == [
        "PIN_PAD_NET_MISMATCH", "POLARITY_NET_SUSPECT"], result["findings"]
    finding = result["findings"][1]
    assert finding["kind"] == "POLARITY_NET_SUSPECT"
    assert finding["severity"] == "error"
    assert finding["net"] == "VCC"
    assert finding["detail"] == {
        "designator": "D1",
        "number": "2",
        "function": "K",
        "net": "VCC",
        "reason": "cathode_on_supply_like_net",
    }
    assert result["summary"]["error_findings"] == 2
    expected_finding = _expected_cathode_supply_finding()
    assert finding == expected_finding
    assert result["findings"] == [
        _expected_cathode_net_mismatch_finding(), expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_CATHODE_SUPPLY_SUMMARY,
        by_kind={"PIN_PAD_NET_MISMATCH": 1, "POLARITY_NET_SUSPECT": 1})
    assert result["coverage"] == _EXPECTED_CATHODE_SUPPLY_COVERAGE
    assert result == _expected_cathode_supply_result(tmp)


def test_polarity_net_suspect_detail_exact_kind_and_fields():
    # 专用回归：D1 符号引脚 1/2 对调后报一条 PIN_PAD_NET_MISMATCH
    # （Round TJ）、两条 PIN_FUNCTION_MISMATCH 与一条
    # POLARITY_NET_SUSPECT，且极性发现的 detail 逐字段精确。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _swap_pin_numbers(lines, D1_PART_ID, {"1": "2", "2": "1"})
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    # Round TK：mismatch 因 $ 自动名降级 info，不在 error 内。
    assert _error_kinds(result) == [
        "PIN_FUNCTION_MISMATCH",
        "PIN_FUNCTION_MISMATCH",
        "POLARITY_NET_SUSPECT",
    ], result["findings"]
    hits = [f for f in result["findings"]
            if f["kind"] == "POLARITY_NET_SUSPECT"]
    assert len(hits) == 1, result["findings"]
    (finding,) = hits
    assert finding["severity"] == "error"
    assert finding["net"] == "GND"
    assert finding["detail"] == {
        "designator": "D1",
        "number": "2",
        "function": "A",
        "net": "GND",
        "reason": "anode_on_ground_like_net",
    }
    assert finding["message"] == (
        "极性器件 D1：阳极引脚 2 接到 GND 类网络 'GND'"
    )
    expected_findings = _expected_swap_d1_findings()
    assert finding == expected_findings[3]
    assert result["findings"] == expected_findings
    assert result["summary"] == dict(
        _EXPECTED_SWAP_D1_SUMMARY,
        by_kind={"PIN_PAD_NET_MISMATCH": 1,
                 "PIN_FUNCTION_MISMATCH": 2, "POLARITY_NET_SUSPECT": 1})
    assert result["coverage"] == _EXPECTED_SWAP_D1_COVERAGE
    assert result == _expected_swap_d1_result(tmp)


def test_pin_function_mismatch_detail_exact_kind_and_fields():
    # 专用回归：D1 引脚 1 的符号功能名从 A 改为 Z 时只报一条
    # PIN_FUNCTION_MISMATCH，且 kind/net/detail/message 逐字段精确。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    lines = _replace_pin_name(lines, D1_PART_ID, "A", "Z")
    tmp = _write_tmp(lines, ".esch2")
    result = check_pin_mapping(tmp, PCB)
    assert _error_kinds(result) == ["PIN_FUNCTION_MISMATCH"], result["findings"]
    (finding,) = result["findings"]
    assert finding["kind"] == "PIN_FUNCTION_MISMATCH"
    assert finding["severity"] == "error"
    assert finding["net"] == "$1N1"
    assert finding["detail"] == {
        "designator": "D1",
        "number": "1",
        "symbol_name": "Z",
        "reference": "A",
    }
    assert finding["message"] == (
        "器件 D1：焊盘 1 的符号功能 'Z' 与参考定义 'A' 不一致"
    )
    assert result["summary"]["error_findings"] == 1
    expected_finding = _expected_pin_function_mismatch_finding()
    assert finding == expected_finding
    assert result["findings"] == [expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_FUNCTION_MISMATCH_SUMMARY,
        by_kind={"PIN_FUNCTION_MISMATCH": 1},
    )
    assert result["coverage"] == _EXPECTED_FUNCTION_MISMATCH_COVERAGE
    assert result == _expected_function_mismatch_result(tmp)


def test_pin_pad_number_mismatch_detail_exact_kind_and_fields():
    # 专用回归：D1 焊盘 2 的编号从 2 改为 3 时只报一条
    # PIN_PAD_NUMBER_MISMATCH，且 kind/severity/detail/message 逐字段精确。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    lines = _replace_pad_num(lines, D1_PAD_2_ID, "3")
    tmp = _write_tmp(lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp)
    assert _error_kinds(result) == ["PIN_PAD_NUMBER_MISMATCH"], result["findings"]
    (finding,) = result["findings"]
    assert finding["kind"] == "PIN_PAD_NUMBER_MISMATCH"
    assert finding["severity"] == "error"
    assert finding["detail"] == {
        "designator": "D1",
        "symbol_pins": ["1", "2"],
        "pad_numbers": ["1", "3"],
        "symbol_only": ["2"],
        "pad_only": ["3"],
    }
    assert finding["message"] == (
        "器件 D1：符号引脚编号 ['1', '2'] 与焊盘编号 ['1', '3'] 不一致；"
        "仅符号=['2']，仅焊盘=['3']"
    )
    assert result["summary"]["error_findings"] == 1
    expected_finding = _expected_pad_num_finding()
    assert finding == expected_finding
    assert result["findings"] == [expected_finding]
    assert result["summary"] == dict(
        _EXPECTED_PAD_NUM_SUMMARY,
        by_kind={"PIN_PAD_NUMBER_MISMATCH": 1},
    )
    assert result["coverage"] == _EXPECTED_PAD_NUM_COVERAGE
    assert result == _expected_pad_num_result(tmp)


def test_missing_reference_is_info_not_error():
    result = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert _error_kinds(result) == [], result["findings"]
    assert _all_kinds(result) == ["NO_REFERENCE", "NO_REFERENCE"]
    assert result["summary"]["error_findings"] == 0
    assert result["summary"]["info_findings"] == 2
    assert result["summary"]["no_reference"] == 2
    expected_findings = _expected_no_reference_findings()
    assert result["findings"] == expected_findings
    assert result["summary"] == dict(
        _EXPECTED_NO_REFERENCE_SUMMARY,
        by_kind={"NO_REFERENCE": 2},
    )
    assert result["coverage"] == _EXPECTED_NO_REFERENCE_COVERAGE
    assert result["reference_file"] is None
    assert result == _expected_no_reference_result()


def test_no_reference_detail_exact_kind_and_fields():
    # 专用回归：空参照表下 D1/R1 逐条 NO_REFERENCE，kind/severity/detail/message 精确。
    result = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert _all_kinds(result) == ["NO_REFERENCE", "NO_REFERENCE"]
    assert _error_kinds(result) == []
    d1, r1 = result["findings"]
    assert d1["kind"] == "NO_REFERENCE"
    assert d1["severity"] == "info"
    assert d1["detail"] == {
        "designator": "D1",
        "model": "KT-0603R",
        "schematic_part_id": "KT-0603R.1",
    }
    assert d1["message"] == (
        "器件 D1（型号 KT-0603R）不在 pins.json 参照表中，未启用功能/极性判定"
    )
    assert r1["kind"] == "NO_REFERENCE"
    assert r1["severity"] == "info"
    assert r1["detail"] == {
        "designator": "R1",
        "model": "0603WAF1002T5E",
        "schematic_part_id": "0603WAF1002T5E.1",
    }
    assert r1["message"] == (
        "器件 R1（型号 0603WAF1002T5E）不在 pins.json 参照表中，未启用功能/极性判定"
    )
    assert result["summary"]["by_kind"]["NO_REFERENCE"] == 2
    assert result["summary"]["no_reference"] == 2
    assert result["summary"]["info_findings"] == 2
    assert result["summary"]["error_findings"] == 0
    expected_findings = _expected_no_reference_findings()
    assert d1 == expected_findings[0]
    assert r1 == expected_findings[1]
    assert result["findings"] == expected_findings
    assert result["summary"] == dict(
        _EXPECTED_NO_REFERENCE_SUMMARY,
        by_kind={"NO_REFERENCE": 2},
    )
    assert result["coverage"] == _EXPECTED_NO_REFERENCE_COVERAGE
    assert result["reference_file"] is None
    assert result == _expected_no_reference_result()


def test_cli_check2_baseline_and_usage():
    result = cli.check2(str(SCHEMATIC), str(PCB))
    assert result["matched"] == 2
    assert _error_kinds(result) == []
    assert result == _expected_baseline_result()
    assert cli.main(["check2"]) == 2
    assert cli.main(["check2", str(SCHEMATIC)]) == 2


def test_pin_refs_every_entry_matches_fixture_symbol_attr():
    """每条参照表记录都必须能在 P1.esch2 的 SYMBOL ATTR 中逐脚复核。"""
    refs_path = Path(__file__).resolve().parents[1] / "src" / "geotruth" / "pin_refs.json"
    raw = json.loads(refs_path.read_text(encoding="utf-8"))
    parts = raw["parts"]
    assert len(parts) == 4
    assert len({row["model"] for row in parts}) == len(parts)
    # Round NS 表征：4 条策展记录共 6 个引脚（2+2+1+1）；语料内无更多可实证
    # 策展的符号型号，扩充靠形态案例钉住（见下方四个 pin_refs 形态测试），
    # 不编造 datasheet 条目凑数。
    assert {row["model"] for row in parts} == {
        "KT-0603R", "0603WAF1002T5E", "Power-5V", "Ground-GND"}
    assert sum(len(row["pins"]) for row in parts) == 6
    fixture_pins = {}
    for component in _load_schematic(SCHEMATIC):
        if component.model:
            fixture_pins.setdefault(component.model, set()).update(
                (pin.number, pin.name) for pin in component.pins
                if pin.number and pin.name)
    for row in parts:
        model = row["model"]
        expected = {(str(number), str(name))
                    for number, name in row["pins"].items()}
        assert model in fixture_pins, model
        assert fixture_pins[model] == expected, (model, fixture_pins[model], expected)
        assert "tests/fixtures/" in row["source"], row["source"]
    # 本轮新增的是 Power-5V / Ground-GND 两个库内网络符号；lcsc_number 为空集合已精确固定，
    # 后续扩充条目必须同步更新本测试。
    assert {row["model"] for row in parts if row.get("polarity_sensitive")} == {"KT-0603R"}
    lcsc_none_models = {
        row["model"] for row in parts if row.get("lcsc_number") is None}
    assert lcsc_none_models == {"Power-5V", "Ground-GND"}, lcsc_none_models


def test_pin_refs_normalized_pin_forms_are_pinned():
    # 案例 1-5：功能名大小写不敏感、编号/功能去首尾空白、整数编号键、
    # 整数功能值、归一后编号重复后写覆盖且计数披露。
    for pins in ({"1": "a", "2": "k"},
                 {" 1 ": " A ", "2": "K"},
                 {1: "A", 2: "K"}):
        result = _with_d1_reference(_d1_reference(pins=pins))
        assert result["findings"] == [], (pins, result["findings"])
        assert "reference_pins_dropped" not in result["coverage"]
    result = check_pin_mapping(SCHEMATIC, PCB, references=[
        _d1_reference(),
        {"model": "0603WAF1002T5E", "symmetric": True,
         "pins": {1: 1, 2: 2}},
    ])
    assert result["findings"] == [], result["findings"]
    result = _with_d1_reference(
        _d1_reference(pins={"1": "Z", " 1 ": "A", "2": "K"}))
    assert result["findings"] == [], result["findings"]
    assert result["coverage"]["reference_pins_dropped"] == 1


def test_pin_refs_disjoint_and_partial_pin_forms_are_counted_not_guessed():
    # 案例 6-11：字母数字编号（A1/A2）、前导零（01/02）与 1/2 是不同编号，
    # 不猜球栅/数值等价；多余参照脚、缺失参照脚、bool/空功能只计数披露。
    for pins in ({"A1": "A", "A2": "K"}, {"01": "A", "02": "K"}):
        result = _with_d1_reference(_d1_reference(pins=pins))
        assert result["findings"] == [], (pins, result["findings"])
        assert result["coverage"]["reference_pins_unmatched"] == 2
        assert result["coverage"]["symbol_pins_without_reference"] == 2
    result = _with_d1_reference(
        _d1_reference(pins={"1": "A", "2": "K", "3": "X"}))
    assert result["findings"] == [], result["findings"]
    assert result["coverage"]["reference_pins_unmatched"] == 1
    assert "symbol_pins_without_reference" not in result["coverage"]
    result = _with_d1_reference(_d1_reference(pins={"1": "A"}))
    assert result["findings"] == [], result["findings"]
    assert result["coverage"]["symbol_pins_without_reference"] == 1
    assert "reference_pins_unmatched" not in result["coverage"]
    for pins in ({True: "A", "1": "A", "2": "K"},
                 {"1": "A", "2": "K", "3": ""}):
        result = _with_d1_reference(_d1_reference(pins=pins))
        assert result["findings"] == [], (pins, result["findings"])
        assert result["coverage"]["reference_pins_dropped"] == 1


def test_pin_refs_malformed_rows_are_counted_not_silently_dropped():
    # 案例 12-16：无型号、非 dict 行、pins 非 dict、空 pins、全空功能行
    # 均计 reference_rows_rejected；同型号重复后写覆盖且计数。
    malformed = [
        {"pins": {"1": "A", "2": "K"}},
        "not-a-row",
        _d1_reference(pins=["1", "2"]),
        _d1_reference(pins={}),
    ]
    for row in malformed:
        result = _with_d1_reference(row)
        assert _all_kinds(result) == ["NO_REFERENCE"], result["findings"]
        assert result["coverage"]["reference_rows_rejected"] == 1
        assert result["coverage"]["reference_entries"] == 1
    result = _with_d1_reference(_d1_reference(pins={"1": "", "2": True}))
    assert _all_kinds(result) == ["NO_REFERENCE"], result["findings"]
    assert result["coverage"]["reference_rows_rejected"] == 1
    assert result["coverage"]["reference_pins_dropped"] == 2
    result = check_pin_mapping(SCHEMATIC, PCB, references=[
        _d1_reference(pins={"1": "Z", "2": "K"}),
        _d1_reference(),
        _R1_REFERENCE,
    ])
    assert result["findings"] == [], result["findings"]
    assert result["coverage"]["duplicate_reference_models"] == 1
    assert result["coverage"]["reference_entries"] == 3


def test_pin_refs_string_booleans_do_not_enable_symmetric_or_polarity():
    # 案例 17-20：symmetric/polarity_sensitive 只认布尔 true，字符串
    # "false" 不得启用；polarity_roles 角色名大小写不敏感，畸形 roles 不猜。
    result = _with_d1_reference(_d1_reference(
        pins={"1": "Z", "2": "K"}, symmetric="false"))
    assert _error_kinds(result) == ["PIN_FUNCTION_MISMATCH"], result["findings"]
    lines = PCB.read_text(encoding="utf-8").splitlines()
    tmp = _write_tmp(_replace_pad_net(lines, D1_PAD_2_ID, "VCC"), ".epcb2")
    roles = {"A": "anode", "K": "cathode"}
    # Round TJ：焊盘改 VCC 与原理图 GND 不一致恒报
    # PIN_PAD_NET_MISMATCH，与极性判定是否启用无关。
    result = _with_d1_reference(_d1_reference(
        polarity_sensitive="false", polarity_roles=roles), pcb=tmp)
    assert _error_kinds(result) == ["PIN_PAD_NET_MISMATCH"], \
        result["findings"]
    result = _with_d1_reference(_d1_reference(
        polarity_sensitive=True,
        polarity_roles={"A": "Anode", "K": "Cathode"}), pcb=tmp)
    assert _error_kinds(result) == [
        "PIN_PAD_NET_MISMATCH", "POLARITY_NET_SUSPECT"], result["findings"]
    result = _with_d1_reference(_d1_reference(
        polarity_sensitive=True, polarity_roles=["anode", "cathode"]),
        pcb=tmp)
    assert _error_kinds(result) == ["PIN_PAD_NET_MISMATCH"], \
        result["findings"]


def test_malformed_transform_inputs_counted_not_guessed():
    # Round NT：isMirror="false" 不得误翻转，rotation 字符串/NaN/inf/
    # bool 不得静默进几何；只计数披露并回退默认（角 0、非镜像）。
    baseline = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert "malformed_rotation_inputs" not in baseline["coverage"]
    assert "malformed_mirror_inputs" not in baseline["coverage"]

    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    mutated, _ = _mutate_components(
        lines, isMirror="false", rotation="180")
    tmp = _write_tmp(mutated, ".esch2")
    hits = len(_load_schematic(tmp))
    result = check_pin_mapping(tmp, PCB, references=[])
    assert result["coverage"]["malformed_mirror_inputs"] == hits, result["coverage"]
    assert result["coverage"]["malformed_rotation_inputs"] == hits, result["coverage"]
    for component in _load_schematic(tmp):
        assert component.mirror is False, component
        assert component.rotation == 0.0, component

    for bad_angle in (float("nan"), float("inf"), True):
        mutated, _ = _mutate_components(lines, rotation=bad_angle)
        tmp = _write_tmp(mutated, ".esch2")
        hits = len(_load_schematic(tmp))
        result = check_pin_mapping(tmp, PCB, references=[])
        assert result["coverage"]["malformed_rotation_inputs"] == hits, (
            bad_angle, result["coverage"])
        for component in _load_schematic(tmp):
            assert math.isfinite(component.rotation), component
            assert component.rotation == 0.0, component

    # None 视为未设，不计数（语料 ATTR rotation 有 null 形态）。
    mutated, _ = _mutate_components(lines, rotation=None, isMirror=None)
    tmp = _write_tmp(mutated, ".esch2")
    result = check_pin_mapping(tmp, PCB, references=[])
    assert "malformed_rotation_inputs" not in result["coverage"]
    assert "malformed_mirror_inputs" not in result["coverage"]


def test_malformed_pcb_transform_inputs_counted_not_guessed():
    # PCB 侧 angle/isMirror 同口径：字符串角与 "false" 镜像只计数。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    mutated, _ = _mutate_components(lines, angle="90", isMirror="false")
    tmp = _write_tmp(mutated, ".epcb2")
    hits = len(_load_pcb_components(tmp))
    result = check_pin_mapping(SCHEMATIC, tmp, references=[])
    assert result["coverage"]["malformed_rotation_inputs"] == hits, result["coverage"]
    assert result["coverage"]["malformed_mirror_inputs"] == hits, result["coverage"]
    # 合法布尔 true 仍启用镜像且不计数（约定分支，非语料实测）。
    mutated, _ = _mutate_components(lines, isMirror=True)
    tmp = _write_tmp(mutated, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp, references=[])
    assert "malformed_mirror_inputs" not in result["coverage"]
    assert "malformed_rotation_inputs" not in result["coverage"]


def test_malformed_check2_pad_num_counted_not_guessed():
    # Round PH：PAD body num 只认字符串（_as_text 去空白/空串缺失）；
    # 缺失/None 未设不计数；在场非字符串逐取用记录计数并回退 None，
    # int 2 不得误连编号 "2"，bool 不得再被静默吞掉。
    key = "malformed_check2_pad_num_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def mutate_e15(value, delete=False, extra=()):
        out = []
        hits = 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "PAD" and head.get("id") == D1_PAD_2_ID:
                body = dict(body)
                if delete:
                    body.pop("num", None)
                else:
                    body["num"] = value
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 1, hits
        return _write_tmp(out + list(extra), ".epcb2")

    def pad_record(pad_id, body):
        return _join({"type": "PAD", "id": pad_id}, body)

    def d1_numbers(result):
        return sorted(str(p["number"])
                      for p in _component(result, "D1")["pcb_pads"])

    # 干净 fixture 无动态键；合法字符串（含去空白）正常解析。
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"], clean["coverage"]
    for legal in ("2", " 2 "):
        result = check_pin_mapping(
            SCHEMATIC, mutate_e15(legal), references=[])
        assert key not in result["coverage"], (legal, result["coverage"])
        assert d1_numbers(result) == ["1", "2"], (legal, result)
        assert "PIN_PAD_NUMBER_MISMATCH" not in _error_kinds(result)

    # 缺失/None/空串/纯空白：未设不计数，编号为 None。
    for value, delete in ((None, True), (None, False), ("", False),
                          ("  ", False)):
        result = check_pin_mapping(
            SCHEMATIC, mutate_e15(value, delete=delete), references=[])
        assert key not in result["coverage"], (value, result["coverage"])
        assert d1_numbers(result) == ["1", "None"], (value, result)

    # 畸形在场值：逐条计数 1、回退 None、不误连（int 2 尤甚）。
    for bad in (2, 123, True, False, 2.0, ["2"], {"n": 2}):
        result = check_pin_mapping(
            SCHEMATIC, mutate_e15(bad), references=[])
        assert result["coverage"][key] == 1, (bad, result["coverage"])
        assert d1_numbers(result) == ["1", "None"], (bad, result)
        assert "PIN_PAD_NUMBER_MISMATCH" in _error_kinds(result), bad

    # 重复逐取用记录计数：同 pad_id 两条畸形 -> 2；
    # 畸形后被合法同 id 覆盖 -> 仍计 1 且合法编号解析。
    extra = [pad_record(D1_PAD_2_ID,
                        {"num": 123, "centerX": 0, "centerY": 0})]
    result = check_pin_mapping(
        SCHEMATIC, mutate_e15(2, extra=extra), references=[])
    assert result["coverage"][key] == 2, result["coverage"]
    assert d1_numbers(result) == ["1", "None"], result
    extra = [pad_record(D1_PAD_2_ID,
                        {"num": "2", "centerX": 0, "centerY": 0})]
    result = check_pin_mapping(
        SCHEMATIC, mutate_e15(2, extra=extra), references=[])
    assert result["coverage"][key] == 1, result["coverage"]
    assert d1_numbers(result) == ["1", "2"], result

    # 不同 pad_id 的重复畸形记录各计一条（编号同为 None，
    # _pads_by_number 不收 None，不产生误连）。
    d1_pcb_id = "8052bcab54d49116"
    extra = []
    for pad_id in ("zz4", "zz5"):
        extra.append(pad_record(
            pad_id, {"num": 7, "centerX": 5, "centerY": 5}))
        link = json.dumps(["PAD_NET", d1_pcb_id, "7", pad_id])
        extra.append(_join({"type": "PAD_NET", "id": link},
                           {"padNet": "VCC"}))
    result = check_pin_mapping(
        SCHEMATIC, _write_tmp(lines + extra, ".epcb2"), references=[])
    assert result["coverage"][key] == 2, result["coverage"]
    assert d1_numbers(result) == ["1", "2", "None", "None"], result

    # 跳过记录不计数：pad_id 为空、center 不可 float 时 num 未取用
    # （既有读序：center 先于 num 求值）。
    skipped = [
        pad_record("", {"num": 123, "centerX": 0, "centerY": 0}),
        pad_record("zz6", {"num": 123, "centerX": "bad", "centerY": 0}),
        pad_record("zz7", {"num": 123, "centerX": 0, "centerY": None}),
    ]
    result = check_pin_mapping(
        SCHEMATIC, _write_tmp(lines + skipped, ".epcb2"), references=[])
    assert key not in result["coverage"], result["coverage"]

    # 已取用但未挂 PAD_NET 的 PAD（进 pad_defs 后未挂到器件）仍计数：
    # 与 PG 及变换输入对未配对记录的计数口径一致；body id 回退同然。
    unlinked = [
        pad_record("zz8", {"num": 123, "centerX": 0, "centerY": 0}),
        _join({"type": "PAD"},
              {"id": "zz9", "num": True, "centerX": 0, "centerY": 0}),
    ]
    result = check_pin_mapping(
        SCHEMATIC, _write_tmp(lines + unlinked, ".epcb2"), references=[])
    assert result["coverage"][key] == 2, result["coverage"]
    assert d1_numbers(result) == ["1", "2"], result

    # 真实 fixture 全部 4 条 PAD 畸形 -> 计数 4。
    mutated = []
    hits = 0
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "PAD":
            line = _join(head, dict(body, num=123))
            hits += 1
        mutated.append(line)
    assert hits == 4, hits
    result = check_pin_mapping(
        SCHEMATIC, _write_tmp(mutated, ".epcb2"), references=[])
    assert result["coverage"][key] == 4, result["coverage"]

    # cli check2 直通 coverage：干净无键，畸形计数 1。
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty = cli.check2(str(SCHEMATIC), str(mutate_e15(2)))
    assert dirty["coverage"][key] == 1, dirty["coverage"]


def test_malformed_check2_attr_key_counted_not_guessed():
    # Round PR：原理图 ATTR key 只认字符串原样（与 Symbol/
    # Pin Number/Pin Name 精确比较，兼作属性字典键）；缺失/None
    # 未设不计数；在场非字符串（含 0/False/[]）逐取用记录计数
    # 并回退 ""，不猜键名、不覆盖合法同名属性。
    key = "malformed_check2_attr_key_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def attr(id_, body):
        return rec("ATTR", id_, body)

    def build(symbol_key="Symbol", pin_number_key="Pin Number",
              pin_name_key="Pin Name", doc="SYMBOL", pre=False,
              symbol_body=None, extra=()):
        if symbol_body is None:
            symbol_body = {"parentId": "sym1", "partId": "PART.1",
                           "key": symbol_key, "value": "MODELX"}
        symbol_attr = attr("a1", symbol_body)
        lines = [symbol_attr] if pre else []
        lines.append(rec("DOCHEAD", "d1",
                         {"docType": doc, "uuid": "doc1"}))
        if not pre:
            lines.append(symbol_attr)
        lines += [
            rec("PIN", "pin1", {"partId": "PART.1", "x": 0, "y": 0}),
            attr("a2", {"parentId": "pin1", "partId": "PART.1",
                        "key": pin_number_key, "value": "1"}),
            attr("a3", {"parentId": "pin1", "partId": "PART.1",
                        "key": pin_name_key, "value": "A"}),
            rec("COMPONENT", "comp1",
                {"partId": "PART.1", "x": 10, "y": 10}),
            attr("a4", {"parentId": "comp1", "key": "Designator",
                        "value": "R1"}),
        ] + list(extra)
        stats = {}
        comp = _load_schematic(_write_tmp(lines, ".esch2"), stats)[0]
        return comp, stats.get(key, 0)

    def shape(comp):
        return (comp.model, comp.designator,
                [(p.number, p.name) for p in comp.pins])

    # 合法字符串原样精确比较：仅 "Symbol" 命中，带空白/小写/
    # 近似名均不命中且不计数（无 strip/lower）。
    comp, count = build()
    assert shape(comp) == ("MODELX", "R1", [("1", "A")]) and count == 0
    for legal in (" Symbol ", "symbol", "SymbolX", "", "Designator"):
        comp, count = build(symbol_key=legal)
        assert shape(comp) == ("PART", "R1", [("1", "A")]), legal
        assert count == 0, legal

    # 缺失/None 未设不计数，与合法 "" 同形。
    for body in ({"parentId": "sym1", "partId": "PART.1",
                  "value": "MODELX"},
                 {"parentId": "sym1", "partId": "PART.1",
                  "key": None, "value": "MODELX"}):
        comp, count = build(symbol_body=body)
        assert shape(comp) == ("PART", "R1", [("1", "A")]) and count == 0
    comp, count = build(pin_number_key=None)
    assert shape(comp) == ("MODELX", "R1", [(None, "A")]) and count == 0

    # 畸形在场值：逐条计数 1、回退 ""、链接丢失但其余不变。
    for bad in (123, 0, True, False, 1.5, ["Symbol"], [],
                {"k": "Symbol"}):
        comp, count = build(symbol_key=bad)
        assert shape(comp) == ("PART", "R1", [("1", "A")]), bad
        assert count == 1, bad
    for bad in (123, ["Pin Number"], 0, False, []):
        comp, count = build(pin_number_key=bad)
        assert shape(comp) == ("MODELX", "R1", [(None, "A")]), bad
        assert count == 1, bad
    comp, count = build(pin_name_key=["Pin Name"])
    assert shape(comp) == ("MODELX", "R1", [("1", None)]) and count == 1
    comp, count = build(pin_number_key=123, pin_name_key=0)
    assert shape(comp) == ("MODELX", "R1", [(None, None)]) and count == 2

    # 消费者门不门控 key 读取：parent/partId/value 缺失时畸形
    # 仍计数；合法侧各门行为钉住（Symbol 分支不要求 parent，
    # Pin 分支缺 partId 时经 attrs 回退仍读到编号）。
    for body in ({"partId": "PART.1", "key": 123, "value": "MODELX"},
                 {"parentId": "", "partId": "PART.1", "key": 123,
                  "value": "MODELX"},
                 {"parentId": "sym1", "key": 123, "value": "MODELX"},
                 {"parentId": "sym1", "partId": "PART.1", "key": 123},
                 {"parentId": "sym1", "partId": "PART.1", "key": 123,
                  "value": None}):
        comp, count = build(symbol_body=body)
        assert comp.model == "PART" and count == 1, body
    comp, count = build(symbol_body={"partId": "PART.1", "key": "Symbol",
                                     "value": "MODELX"})
    assert comp.model == "MODELX" and count == 0
    for body in ({"parentId": "sym1", "key": "Symbol", "value": "MODELX"},
                 {"parentId": "sym1", "partId": None, "key": "Symbol",
                  "value": "MODELX"},
                 {"parentId": "sym1", "partId": "PART.1", "key": "Symbol"},
                 {"parentId": "sym1", "partId": "PART.1", "key": "Symbol",
                  "value": None},
                 {"parentId": "sym1", "partId": "PART.1", "key": "Symbol",
                  "value": ""}):
        comp, count = build(symbol_body=body)
        assert comp.model == "PART" and count == 0, body
    comp, count = build(extra=[
        attr("a5", {"parentId": "pin1", "key": "Pin Number",
                    "value": "9"})])
    assert comp.pins[0].number == "1" and count == 0  # pin_attrs 先命中

    # 无文档类型门：任何 doc 头下（乃至 DOCHEAD 之前）ATTR
    # 都被取用，合法链接、畸形计数。
    for doc in ("FOOTPRINT", "SCH_PAGE", "PCB", ""):
        comp, count = build(doc=doc)
        assert comp.model == "MODELX" and count == 0, doc
        comp, count = build(symbol_key=123, doc=doc)
        assert comp.model == "PART" and count == 1, doc
    comp, count = build(pre=True)
    assert comp.model == "MODELX" and count == 0
    comp, count = build(symbol_key=["Symbol"], pre=True)
    assert comp.model == "PART" and count == 1

    # 重复逐条计数、链接后写覆盖、畸形不撤销/不覆盖合法属性：
    # "" 回退不进属性字典，Designator/Pin Number/Symbol 均保住。
    evil_symbol = attr("a9", {"parentId": "sym1", "partId": "PART.1",
                              "key": 123, "value": "EVIL"})
    comp, count = build(extra=[evil_symbol])
    assert comp.model == "MODELX" and count == 1
    comp, count = build(symbol_key=123, extra=[
        attr("a9", {"parentId": "sym1", "partId": "PART.1",
                    "key": "Symbol", "value": "MODELX"})])
    assert comp.model == "MODELX" and count == 1
    comp, count = build(symbol_key=123, extra=[evil_symbol])
    assert comp.model == "PART" and count == 2
    comp, count = build(extra=[
        attr("a9", {"parentId": "sym1", "partId": "PART.1",
                    "key": "Symbol", "value": "MODEL2"})])
    assert comp.model == "MODEL2" and count == 0
    comp, count = build(extra=[
        attr("a9", {"parentId": "comp1", "key": 123, "value": "EVIL"}),
        attr("a10", {"parentId": "pin1", "partId": "PART.1",
                     "key": ["Pin Number"], "value": "9"})])
    assert shape(comp) == ("MODELX", "R1", [("1", "A")]) and count == 2

    # 真实 fixture：原理图 233 条 ATTR（SYMBOL 67/FOOTPRINT 6/
    # SCH_PAGE 160，含 42 条 key=None）全部畸形 -> 计数 233
    # 且只计一次；None/"" 变异不计数；三者输出除计数与路径外
    # 逐字相同（纯披露）。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()

    def mutate_all(value):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR":
                line = _join(head, dict(body, key=value))
                hits += 1
            out.append(line)
        assert hits == 233, hits
        return _write_tmp(out, ".esch2")

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result["coverage"].pop(key, None)
        return result

    dirty_path = mutate_all(123)
    dirty = check_pin_mapping(dirty_path, PCB, references=[])
    assert dirty["coverage"][key] == 233, dirty["coverage"]
    for unset in (None, ""):
        result = check_pin_mapping(mutate_all(unset), PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    # cli check2 直通 coverage：干净无键，畸形计数 233 不双计。
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert cli.check2(str(dirty_path), str(PCB))["coverage"][key] == 233


def test_malformed_check2_pcb_attr_key_counted_not_guessed():
    # Round PS: PCB ATTR key 只认字符串原样（兼作属性字典键，
    # 下游按 Designator/DeviceName 精确查表）；缺失/None 未设
    # 不计数；在场非字符串（含 0/False/[]）逐取用记录计数
    # （与原理图侧拆分的新键）并回退 ""，不猜键名、不覆盖
    # 合法同名属性。
    key = "malformed_check2_pcb_attr_key_inputs"
    sch_key = "malformed_check2_attr_key_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def attr(id_, body):
        return rec("ATTR", id_, body)

    def build(desig_key="Designator", dev_key="DeviceName", doc="PCB",
              pre=False, desig_body=None, comp_body=None, extra=()):
        if desig_body is None:
            desig_body = {"parentId": "comp1", "key": desig_key,
                          "value": "R1"}
        if comp_body is None:
            comp_body = {"x": 10, "y": 20}
        first = attr("a1", desig_body)
        lines = [first] if pre else []
        lines.append(rec("DOCHEAD", "d1",
                         {"docType": doc, "uuid": "doc1"}))
        if not pre:
            lines.append(first)
        lines += [
            attr("a2", {"parentId": "comp1", "key": dev_key,
                        "value": "MODELX"}),
            rec("COMPONENT", "comp1", comp_body),
        ] + list(extra)
        stats = {}
        comp = _load_pcb_components(_write_tmp(lines, ".epcb2"), stats)[0]
        return comp, stats.get(key, 0)

    def shape(comp):
        return comp.designator, comp.model

    # 合法字符串原样精确查表：仅 Designator/DeviceName
    # 命中，带空白/小写/近似名均不命中且不计数。
    comp, count = build()
    assert shape(comp) == ("R1", "MODELX") and count == 0
    for legal in (" Designator ", "designator", "DesignatorX", "",
                  "DeviceName"):
        comp, count = build(desig_key=legal)
        assert shape(comp) == (None, "MODELX"), legal
        assert count == 0, legal
    for legal in (" DeviceName ", "devicename", ""):
        comp, count = build(dev_key=legal)
        assert shape(comp) == ("R1", None), legal
        assert count == 0, legal

    # 缺失/None 未设不计数，与合法空串同形。
    for body in ({"parentId": "comp1", "value": "R1"},
                 {"parentId": "comp1", "key": None, "value": "R1"}):
        comp, count = build(desig_body=body)
        assert shape(comp) == (None, "MODELX") and count == 0
    comp, count = build(dev_key=None)
    assert shape(comp) == ("R1", None) and count == 0

    # 畸形在场值：逐条计数 1、回退空串、链接丢失但其余不变。
    for bad in (123, 0, True, False, 1.5, ["Designator"], [],
                {"k": "Designator"}):
        comp, count = build(desig_key=bad)
        assert shape(comp) == (None, "MODELX"), bad
        assert count == 1, bad
    for bad in (123, ["DeviceName"], 0, False, []):
        comp, count = build(dev_key=bad)
        assert shape(comp) == ("R1", None), bad
        assert count == 1, bad
    comp, count = build(desig_key=123, dev_key=0)
    assert shape(comp) == (None, None) and count == 2

    # 消费者门不门控 key 读取：parent 缺失/空、value 缺失/
    # None 时畸形仍计数（key 先于 parent/value 门读取，假值
    # 畸形亦然）；PCB 侧不读 partId，带 partId 合法照常链接、
    # 畸形照常计数。合法侧各门行为钉住。
    for body in ({"key": 123, "value": "R1"},
                 {"parentId": "", "key": 0, "value": "R1"},
                 {"parentId": "comp1", "key": False},
                 {"parentId": "comp1", "key": [], "value": None},
                 {"parentId": "comp1", "partId": "PART.1", "key": 123,
                  "value": "R1"}):
        comp, count = build(desig_body=body)
        assert comp.designator is None and count == 1, body
    comp, count = build(desig_body={"parentId": "comp1",
                                    "partId": "PART.1",
                                    "key": "Designator", "value": "R1"})
    assert shape(comp) == ("R1", "MODELX") and count == 0
    for body in ({"key": "Designator", "value": "R1"},
                 {"parentId": "", "key": "Designator", "value": "R1"},
                 {"parentId": "comp1", "key": "Designator"},
                 {"parentId": "comp1", "key": "Designator",
                  "value": None}):
        comp, count = build(desig_body=body)
        assert comp.designator is None and count == 0, body

    # 无文档类型门：任何 doc 头下（乃至 DOCHEAD 之前）ATTR
    # 都被取用，合法链接、畸形计数（PCB 文件本身含 SYMBOL/
    # FOOTPRINT 文档的 ATTR，见下方 fixture 盘点）。
    for doc in ("SYMBOL", "FOOTPRINT", "SCH_PAGE", ""):
        comp, count = build(doc=doc)
        assert shape(comp) == ("R1", "MODELX") and count == 0, doc
        comp, count = build(desig_key=123, doc=doc)
        assert shape(comp) == (None, "MODELX") and count == 1, doc
    comp, count = build(pre=True)
    assert shape(comp) == ("R1", "MODELX") and count == 0
    comp, count = build(desig_key=["Designator"], pre=True)
    assert shape(comp) == (None, "MODELX") and count == 1

    # 重复逐条计数、链接后写覆盖、畸形不撤销/不覆盖合法
    # 属性：空串回退不进属性字典，Designator/DeviceName 均保住。
    evil = attr("a9", {"parentId": "comp1", "key": 123, "value": "EVIL"})
    comp, count = build(extra=[evil])
    assert shape(comp) == ("R1", "MODELX") and count == 1
    comp, count = build(desig_key=123, extra=[
        attr("a9", {"parentId": "comp1", "key": "Designator",
                    "value": "R1"})])
    assert shape(comp) == ("R1", "MODELX") and count == 1
    comp, count = build(desig_key=123, extra=[evil])
    assert shape(comp) == (None, "MODELX") and count == 2
    comp, count = build(extra=[
        attr("a9", {"parentId": "comp1", "key": "Designator",
                    "value": "R2"}),
        attr("a10", {"parentId": "comp1", "key": ["DeviceName"],
                     "value": "EVIL"})])
    assert shape(comp) == ("R2", "MODELX") and count == 1

    # COMPONENT body attrs.DeviceName 优先于 ATTR（既有行为）：
    # body 有该键（哪怕 None）即遮蔽 ATTR；畸形 ATTR key 在
    # 被遮蔽时仍逐条计数披露。
    comp, count = build(comp_body={"x": 10, "y": 20,
                                   "attrs": {"DeviceName": "BODYMODEL"}})
    assert shape(comp) == ("R1", "BODYMODEL") and count == 0
    comp, count = build(comp_body={"x": 10, "y": 20,
                                   "attrs": {"DeviceName": None}})
    assert shape(comp) == ("R1", None) and count == 0
    comp, count = build(dev_key=123,
                        comp_body={"x": 10, "y": 20,
                                   "attrs": {"DeviceName": "BODYMODEL"}})
    assert shape(comp) == ("R1", "BODYMODEL") and count == 1

    # 真实 fixture：PCB2 共 29 条 ATTR（SYMBOL 16/FOOTPRINT 6/
    # PCB 7，全部合法字符串、无 None）全部畸形 -> PCB 键计数
    # 29 且只计一次、原理图键不出现；None/空串变异不计数；
    # 三者输出除计数与路径外逐字相同（纯披露）。
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def mutate_pcb(value):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR":
                line = _join(head, dict(body, key=value))
                hits += 1
            out.append(line)
        assert hits == 29, hits
        return _write_tmp(out, ".epcb2")

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_pcb = mutate_pcb(123)
    dirty = check_pin_mapping(SCHEMATIC, dirty_pcb, references=[])
    assert dirty["coverage"][key] == 29, dirty["coverage"]
    assert sch_key not in dirty["coverage"]
    for unset in (None, ""):
        result = check_pin_mapping(SCHEMATIC, mutate_pcb(unset),
                                   references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    # 拆分键语义：两侧都畸形时各计各的（原理图 233/PCB 29）；
    # 同一畸形 PCB 文件同时作两参数时两侧加载器各消费一次，
    # 两键各 29、单键内不双计。
    sch_lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    sch_out, sch_hits = [], 0
    for line in sch_lines:
        head, body = _split_line(line)
        if head.get("type") == "ATTR":
            line = _join(head, dict(body, key=123))
            sch_hits += 1
        sch_out.append(line)
    assert sch_hits == 233, sch_hits
    both = check_pin_mapping(_write_tmp(sch_out, ".esch2"), dirty_pcb,
                             references=[])
    assert both["coverage"][sch_key] == 233, both["coverage"]
    assert both["coverage"][key] == 29, both["coverage"]
    same = check_pin_mapping(dirty_pcb, dirty_pcb, references=[])
    assert same["coverage"][sch_key] == 29, same["coverage"]
    assert same["coverage"][key] == 29, same["coverage"]

    # cli check2 直通 coverage：干净两键皆无，PCB 畸形只带
    # PCB 键计数 29 不双计。
    clean = cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert key not in clean and sch_key not in clean
    dirty_cli = cli.check2(str(SCHEMATIC), str(dirty_pcb))["coverage"]
    assert dirty_cli[key] == 29 and sch_key not in dirty_cli


def test_malformed_check2_doc_uuid_counted_not_guessed():
    # Round PZ: 原理图 DOCHEAD uuid 只认字符串（沿 _as_text
    # strip、空串未设），是 symbol_models_by_doc 分桶键、
    # 元件 Symbol 属性值的 join 目标；缺失/None 未设不计数；
    # 在场非字符串（含 0/False/[]）逐 DOCHEAD 计数并回退
    # None 不建桶，不猜 uuid。PCB 加载器不消费 uuid，不读
    # 不计数（无 PCB 键）。
    key = "malformed_check2_doc_uuid_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def dochead(uuid_marker, doc="SYMBOL"):
        body = {"docType": doc}
        if uuid_marker[0] == "set":
            body["uuid"] = uuid_marker[1]
        return rec("DOCHEAD", "d1", body)

    def build(uuid_marker=("set", "u1"), join_key="u1", doc="SYMBOL",
              symbol_part="OTHER.1", symbol_value="MODELX",
              pre=(), mid=()):
        # 文档 Symbol ATTR 的 partId 与元件 partId 不同：
        # 型号 MODELX 只能经 by_doc 分桶 join 命中，否则
        # 回退 _component_model("PART.1") == "PART"。
        lines = list(pre)
        lines.append(dochead(uuid_marker, doc))
        lines += list(mid)
        lines += [
            rec("ATTR", "a1", {"parentId": "s1", "partId": symbol_part,
                               "key": "Symbol", "value": symbol_value}),
            rec("COMPONENT", "comp1",
                {"x": 10, "y": 20, "partId": "PART.1"}),
            rec("ATTR", "a2", {"parentId": "comp1",
                               "key": "Designator", "value": "R1"}),
            rec("ATTR", "a3", {"parentId": "comp1", "key": "Symbol",
                               "value": join_key}),
        ]
        stats = {}
        comp = _load_schematic(_write_tmp(lines, ".esch2"), stats)[0]
        # Round TQ：Symbol 回退计数可与畸形键同现。
        assert set(stats) <= {key, "symbol_template_fallbacks",
                              "symbol_model_fallbacks"}, stats
        return comp.model, stats.get(key, 0)

    # 合法字符串沿 _as_text strip 后分桶；join 侧不 strip
    # 的既有不对称钉住：带空白 uuid 只命中去空白 join。
    model, count = build()
    assert (model, count) == ("MODELX", 0)
    model, count = build(("set", " u1 "), "u1")
    assert (model, count) == ("MODELX", 0)
    for uuid, join_key in ((" u1 ", " u1 "), ("u1", " u1 "),
                           ("u1", "u2"), ("", ""), ("   ", "")):
        model, count = build(("set", uuid), join_key)
        assert (model, count) == ("PART", 0), (uuid, join_key)

    # 缺失/None 同为未设不计数、不建桶（"None" 字面亦不命中）。
    for marker in (("missing",), ("set", None)):
        for join_key in ("u1", "None", ""):
            model, count = build(marker, join_key)
            assert (model, count) == ("PART", 0), (marker, join_key)

    # 畸形在场值：逐条计数 1、回退 None，字面量伪造 join
    # 拆除（此前 123/["u1"]/0/1.5/[]/{} 均命中同字面
    # Symbol 属性，bool 被静默吞掉）。
    for bad, literal in ((123, "123"), (0, "0"), (True, "True"),
                         (False, "False"), (1.5, "1.5"),
                         (["u1"], "['u1']"), ([], "[]"), ({}, "{}")):
        model, count = build(("set", bad), literal)
        assert (model, count) == ("PART", 1), bad

    # 无文档类型门：任何 doc 头下合法照常分桶、畸形照常计数。
    for doc in ("SYMBOL", "FOOTPRINT", "SCH_PAGE", "PCB", ""):
        model, count = build(doc=doc)
        assert (model, count) == ("MODELX", 0), doc
        model, count = build(("set", 123), "123", doc=doc)
        assert (model, count) == ("PART", 1), doc

    # uuid 在 DOCHEAD 处即取用：其后无 Symbol ATTR、或
    # Symbol value 缺失/None/空时畸形仍计数（合法亦不建桶）。
    for symbol_value in (None, "", "   "):
        model, count = build(("set", 123), "123",
                             symbol_value=symbol_value)
        assert (model, count) == ("PART", 1), symbol_value
        model, count = build(symbol_value=symbol_value)
        assert (model, count) == ("PART", 0), symbol_value
    stats = {}
    _load_schematic(_write_tmp([dochead(("set", 123))], ".esch2"),
                    stats)
    assert stats == {key: 1}, stats

    # 重复 DOCHEAD 逐条计数、状态后写覆盖：合法头后畸形头
    # 在 Symbol ATTR 前覆盖状态则不建桶；已存合法桶不被
    # 后写畸形头撤销；畸形后合法照常分桶；两畸形计 2。
    model, count = build(mid=[dochead(("set", 123))])
    assert (model, count) == ("PART", 1)
    stored = [dochead(("set", "u1")),
              rec("ATTR", "a0", {"parentId": "s1",
                                 "partId": "OTHER.1", "key": "Symbol",
                                 "value": "MODELX"})]
    model, count = build(("set", 123), "u1", pre=stored)
    assert (model, count) == ("MODELX", 1)
    model, count = build(("set", 123), "u1",
                         mid=[dochead(("set", "u1"))])
    assert (model, count) == ("MODELX", 1)
    model, count = build(("set", 123), "123",
                         mid=[dochead(("set", ["u1"]))])
    assert (model, count) == ("PART", 2)
    # Symbol ATTR 在任何 DOCHEAD 之前：无桶可存，畸形头
    # 在其后出现只计数、不补建 join。
    early = [rec("ATTR", "a0", {"parentId": "s1",
                                "partId": "OTHER.1", "key": "Symbol",
                                "value": "MODELX"})]
    model, count = build(("set", 123), "123", pre=early)
    assert (model, count) == ("PART", 1)

    # partId 路径不受影响：Symbol ATTR partId 与元件相同
    # 时畸形 uuid 仍计数，但型号经 symbol_models 命中。
    model, count = build(("set", 123), "123", symbol_part="PART.1")
    assert (model, count) == ("MODELX", 1)

    # PCB 加载器不消费 uuid：合法/畸形/未设同形、无计数。
    for uuid in ("u1", 123, ["u1"], 0, False, None):
        lines = [rec("DOCHEAD", "d1", {"docType": "PCB",
                                       "uuid": uuid}),
                 rec("COMPONENT", "comp1", {"x": 10, "y": 20}),
                 rec("ATTR", "a1", {"parentId": "comp1",
                                    "key": "Designator",
                                    "value": "R1"})]
        stats = {}
        comp = _load_pcb_components(_write_tmp(lines, ".epcb2"),
                                    stats)[0]
        assert (comp.designator, comp.model) == ("R1", None), uuid
        assert stats == {}, (uuid, stats)

    # 真实 fixture：原理图 14 条 DOCHEAD（SYMBOL 5/DEVICE 5/
    # FOOTPRINT 2/BLOB 1/SCH_PAGE 1，uuid 全合法字符串）
    # 全部畸形 -> 计数 14；已配对 D1/R1 型号经 partId 路径
    # 不变，未配对网络标号实例的型号原经 by_doc 桶命中、
    # 畸形后回退 symbol_models[partId] 后写值（钉住确切
    # 变化）；与 None/空串变异除计数外逐字相同。PCB 7 条
    # DOCHEAD 全部畸形 -> 无键、输出不变（纯披露）。
    def mutate(path, value):
        out, hits = [], 0
        for line in path.read_text(encoding="utf-8").splitlines():
            head, body = _split_line(line)
            if head.get("type") == "DOCHEAD":
                line = _join(head, dict(body, uuid=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        # Round TQ：Symbol 回退计数随变异形态而异，
        # 归一化一并剔除（计数本身另有 pin）。
        result["coverage"].pop("symbol_template_fallbacks", None)
        result["coverage"].pop("symbol_model_fallbacks", None)
        return result

    sch_out, sch_hits = mutate(SCHEMATIC, 123)
    assert sch_hits == 14, sch_hits
    dirty_sch = _write_tmp(sch_out, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 14, dirty["coverage"]
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert [c["schematic_model"] for c in dirty["components"]] == \
        [c["schematic_model"] for c in clean["components"]] == \
        ["KT-0603R", "0603WAF1002T5E"]
    assert [u["model"] for u in clean["unmatched_schematic"]] == \
        ["3faece34a69a1152", "Power-5V", "Ground-GND"]
    assert [u["model"] for u in dirty["unmatched_schematic"]] == \
        ["Ground-GND"] * 3
    for unset in (None, ""):
        result = check_pin_mapping(
            _write_tmp(mutate(SCHEMATIC, unset)[0], ".esch2"),
            PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    pcb_out, pcb_hits = mutate(PCB, 123)
    assert pcb_hits == 7, pcb_hits
    dirty_pcb = _write_tmp(pcb_out, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, dirty_pcb, references=[])
    assert key not in result["coverage"], result["coverage"]
    assert normalized(result) == normalized(clean)
    # 两侧都畸形只计原理图 14；同一畸形原理图文件作两参数
    # 只计一次（PCB 加载器不读 uuid、不双计）。
    both = check_pin_mapping(dirty_sch, dirty_pcb, references=[])
    assert both["coverage"][key] == 14, both["coverage"]
    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 14, same["coverage"]

    # cli check2 直通 coverage：干净无键，畸形计数 14 不双计。
    clean_cli = cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert key not in clean_cli
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 14, dirty_cli


def test_malformed_check2_pcb_component_pad_id_counted_not_guessed():
    # Round QA: PCB COMPONENT/PAD head/body id 只认字符串
    # 原样；head 缺失/None/"" 未设回退 body id（同口径）；
    # 在场非字符串（含 0/False/[]，head 或被取用的 body）
    # 按种类拆键逐条计数并回退 ""（COMPONENT 不存、PAD
    # 跳过），不读另一处 id、不猜身份。
    ckey = "malformed_check2_pcb_component_id_inputs"
    pkey = "malformed_check2_pcb_pad_id_inputs"
    miss = object()

    def rec(type_, id_, body):
        head = {"type": type_}
        if id_ is not miss:
            head["id"] = id_
        return _join(head, body)

    def build(ch="c1", cb=miss, parent="c1", ph="p1", pb=miss,
              linkc="c1", linkp="p1", cextra=None, pextra=None,
              pre=(), extra=()):
        cbody = {"x": 10, "y": 20}
        if cb is not miss:
            cbody["id"] = cb
        if cextra:
            cbody.update(cextra)
        pbody = {"num": "1", "centerX": 1, "centerY": 2}
        if pb is not miss:
            pbody["id"] = pb
        if pextra:
            pbody.update(pextra)
        lines = list(pre) + [
            rec("COMPONENT", ch, cbody),
            rec("ATTR", "a1", {"parentId": parent,
                               "key": "Designator", "value": "R1"}),
            rec("PAD", ph, pbody),
            rec("PAD_NET", json.dumps(["PAD_NET", linkc, "1", linkp]),
                {"padNet": "NET1"}),
        ] + list(extra)
        stats = {"malformed_rotation_inputs": 0,
                 "malformed_mirror_inputs": 0}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"),
                                     stats)
        summary = [(c.component_id, c.designator,
                    sorted((k, v.number, v.net)
                           for k, v in c.pads.items()))
                   for c in comps]
        return summary, {k: v for k, v in stats.items() if v}

    joined = [("c1", "R1", [("p1", "1", "NET1")])]
    no_pad = [("c1", "R1", [])]

    # 合法字符串原样（不 strip）：带空白 id 只命中带空白
    # parentId/PAD_NET 段；纯空白 PAD id 存入但 PAD_NET 段
    # strip 门使其永不命中（既有行为）。
    assert build() == (joined, {})
    assert build(ch=" c1 ", parent=" c1 ", linkc=" c1 ") == \
        ([(" c1 ", "R1", [("p1", "1", "NET1")])], {})
    assert build(ch=" c1 ")[0] == [(" c1 ", None, [])]
    assert build(ph=" p1 ", linkp=" p1 ")[0] == \
        [("c1", "R1", [(" p1 ", "1", "NET1")])]
    assert build(ph=" p1 ")[0] == no_pad
    assert build(ph=" ", linkp=" ")[0] == no_pad

    # head 缺失/None/"" 同为未设、回退合法 body id 照常
    # join；body 亦缺失/None/"" 则 COMPONENT 不存、PAD
    # 跳过，均不计数，空 parentId/PAD_NET 段也不能命中
    # （不建 "" 匿名桶，与 check3 收敛不同）。
    for head in (miss, None, ""):
        assert build(ch=head, cb="c1") == (joined, {}), head
        assert build(ph=head, pb="p1") == (joined, {}), head
        for body in (miss, None, ""):
            assert build(ch=head, cb=body, parent="", linkc="") == \
                ([], {}), (head, body)
            assert build(ph=head, pb=body, linkp="") == \
                (no_pad, {}), (head, body)

    # 畸形 head（含假值）：逐条计数 1、回退 "" 丢弃，合法
    # body id 不读（此前真值畸形落字面键、假值畸形经 or
    # 塌缩进 body 照常 join）。
    for bad in (123, ["c1"], True, 1.5, 0, False, [], {}):
        assert build(ch=bad, cb="c1") == ([], {ckey: 1}), bad
        assert build(ph=bad, pb="p1") == (no_pad, {pkey: 1}), bad
    # 字面量伪造 join 拆除：123/["c1"] 对合法字符串
    # parentId/PAD_NET 段同字面此前照常命中。
    for bad, literal in ((123, "123"), (["c1"], "['c1']"),
                         (True, "True"), (1.5, "1.5")):
        assert build(ch=bad, parent=literal, linkc=literal) == \
            ([], {ckey: 1}), bad
        assert build(ph=bad, linkp=literal) == \
            (no_pad, {pkey: 1}), bad

    # 畸形 body 只在 head 未设被取用时计数；合法 head 下
    # 畸形 body 未读不计数；双畸形只计 head 一次。
    for head in (miss, None, ""):
        for bad in (123, 0, False, ["c1"], []):
            assert build(ch=head, cb=bad) == ([], {ckey: 1}), \
                (head, bad)
            assert build(ph=head, pb=bad) == (no_pad, {pkey: 1}), \
                (head, bad)
    assert build(cb=123) == (joined, {})
    assert build(pb=123) == (joined, {})
    assert build(ch=123, cb=["c1"]) == ([], {ckey: 1})
    assert build(ph=0, pb=123) == (no_pad, {pkey: 1})
    # 两键拆分：两侧都畸形各计 1，单侧畸形不带另一键。
    assert build(ch=123, ph=123) == ([], {ckey: 1, pkey: 1})

    # 同记录字段消费：畸形 COMPONENT 丢弃后 angle 不取用
    # （合法对照照常计数）；畸形 PAD 跳过后 num 不取用；
    # PAD id 先于 center 门读取，center 畸形时 id 仍计数、
    # num 不计数（合法 id 同门对照无键）。
    assert build(ch=123, cextra={"angle": "90"}) == ([], {ckey: 1})
    assert build(cextra={"angle": "90"}) == \
        (joined, {"malformed_rotation_inputs": 1})
    assert build(ph=123, pextra={"num": 2}) == (no_pad, {pkey: 1})
    # Round QV: center 畸形不再静默 skip，计数披露；num 不取用。
    assert build(pextra={"num": 2, "centerX": "bad"}) == \
        (no_pad, {"malformed_check2_pad_coordinate_inputs": 1})
    assert build(ph=123, pextra={"num": 2, "centerX": "bad"}) == \
        (no_pad, {pkey: 1})

    # 无文档类型门：任何 DOCHEAD 之下（或之前，默认板）
    # 畸形照常计数、合法照常 join。
    for doc in ("PCB", "FOOTPRINT", "SYMBOL", ""):
        pre = [rec("DOCHEAD", "d1", {"docType": doc, "uuid": "u1"})]
        assert build(pre=pre) == (joined, {}), doc
        assert build(ch=123, ph=0, pre=pre) == \
            ([], {ckey: 1, pkey: 1}), doc

    # 重复记录逐条计数：畸形不覆盖合法、合法后写照常
    # join、两畸形计 2。
    bad_comp = rec("COMPONENT", 123, {"x": 0, "y": 0})
    good_comp = rec("COMPONENT", "c1", {"x": 10, "y": 20})
    assert build(extra=[bad_comp]) == (joined, {ckey: 1})
    assert build(ch=123, extra=[good_comp]) == (joined, {ckey: 1})
    assert build(ch=123, extra=[bad_comp]) == ([], {ckey: 2})
    bad_pad = rec("PAD", 123, {"num": "9", "centerX": 5,
                               "centerY": 5})
    good_pad = rec("PAD", "p1", {"num": "1", "centerX": 1,
                                 "centerY": 2})
    assert build(extra=[bad_pad]) == (joined, {pkey: 1})
    assert build(ph=123, extra=[good_pad]) == (joined, {pkey: 1})
    assert build(ph=123, extra=[bad_pad]) == (no_pad, {pkey: 2})

    # 真实 fixture：PCB 2 条 COMPONENT、4 条 PAD，head id
    # 全合法字符串、无 body id。head 全部畸形 -> 分别计
    # 2/4，元件/焊盘丢弃；与 None/"" 变异除计数外逐字
    # 相同；合法 head 下加畸形 body id 未读、无键不变。
    def mutate(kind, value, body_id=False):
        out, hits = [], 0
        for line in PCB.read_text(encoding="utf-8").splitlines():
            head, body = _split_line(line)
            if head.get("type") == kind:
                if body_id:
                    line = _join(head, dict(body, id=value))
                else:
                    line = _join(dict(head, id=value), body)
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(ckey, None)
        result["coverage"].pop(pkey, None)
        return result

    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert ckey not in clean["coverage"]
    assert pkey not in clean["coverage"]

    comp_out, comp_hits = mutate("COMPONENT", 123)
    assert comp_hits == 2, comp_hits
    dirty_comp = _write_tmp(comp_out, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, dirty_comp, references=[])
    assert result["coverage"][ckey] == 2, result["coverage"]
    assert pkey not in result["coverage"]
    assert result["components"] == []
    assert result["summary"]["matched"] == 0
    for unset in (None, ""):
        other = check_pin_mapping(
            SCHEMATIC, _write_tmp(mutate("COMPONENT", unset)[0],
                                  ".epcb2"), references=[])
        assert ckey not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset

    pad_out, pad_hits = mutate("PAD", 123)
    assert pad_hits == 4, pad_hits
    dirty_pad = _write_tmp(pad_out, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, dirty_pad, references=[])
    assert result["coverage"][pkey] == 4, result["coverage"]
    assert ckey not in result["coverage"]
    assert result["summary"]["matched"] == 2
    assert all(not c["pcb_pads"] for c in result["components"])
    for unset in (None, ""):
        other = check_pin_mapping(
            SCHEMATIC, _write_tmp(mutate("PAD", unset)[0], ".epcb2"),
            references=[])
        assert pkey not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset

    for kind in ("COMPONENT", "PAD"):
        other = check_pin_mapping(
            SCHEMATIC,
            _write_tmp(mutate(kind, 123, body_id=True)[0], ".epcb2"),
            references=[])
        assert ckey not in other["coverage"], kind
        assert pkey not in other["coverage"], kind
        assert normalized(other) == normalized(clean), kind

    # 两侧都畸形各计 2/4；同一畸形文件作两参数只计 PCB
    # 加载器一次（原理图加载器不消费这两键）。
    both_lines, _ = mutate("COMPONENT", 123)
    both = []
    for line in both_lines:
        head, body = _split_line(line)
        if head.get("type") == "PAD":
            line = _join(dict(head, id=123), body)
        both.append(line)
    dirty_both = _write_tmp(both, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, dirty_both, references=[])
    assert result["coverage"][ckey] == 2, result["coverage"]
    assert result["coverage"][pkey] == 4, result["coverage"]
    same = check_pin_mapping(dirty_both, dirty_both, references=[])
    assert same["coverage"][ckey] == 2, same["coverage"]
    assert same["coverage"][pkey] == 4, same["coverage"]

    # cli check2 直通 coverage：干净无键，畸形计数 2/4。
    clean_cli = cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert ckey not in clean_cli and pkey not in clean_cli
    dirty_cli = cli.check2(str(SCHEMATIC),
                           str(dirty_both))["coverage"]
    assert dirty_cli[ckey] == 2, dirty_cli
    assert dirty_cli[pkey] == 4, dirty_cli


def test_malformed_check2_schematic_component_pin_id_counted_not_guessed():
    # Round QB: 原理图 COMPONENT/PIN head id 只认字符串
    # 原样，无 body 回退；缺失/None/"" 未设不计数；在场
    # 非字符串（含 0/False/[]）按种类拆键逐条计数并回退
    # ""，记录保留（与 QA 丢弃相反）：COMPONENT 无位号
    # join 但仍挂引脚，PIN 可命中空 parentId 属性桶。
    ckey = "malformed_check2_component_id_inputs"
    pkey = "malformed_check2_pin_id_inputs"
    miss = object()

    def rec(type_, id_, body):
        head = {"type": type_}
        if id_ is not miss:
            head["id"] = id_
        return _join(head, body)

    def build(ch="c1", cb=miss, cparent="c1", ph="p1", pb=miss,
              pparent="p1", cextra=None, pextra=None, pre=(),
              extra=(), pin_attr_part=True):
        cbody = {"partId": "M.1", "x": 10, "y": 20}
        if cb is not miss:
            cbody["id"] = cb
        if cextra:
            cbody.update(cextra)
        pbody = {"partId": "M.1", "x": 1, "y": 2}
        if pb is not miss:
            pbody["id"] = pb
        if pextra:
            pbody.update(pextra)
        pattr = {"parentId": pparent, "key": "Pin Number",
                 "value": "1"}
        if pin_attr_part:
            pattr["partId"] = "M.1"
        lines = list(pre) + [
            rec("COMPONENT", ch, cbody),
            rec("ATTR", "a1", {"parentId": cparent,
                               "key": "Designator", "value": "R1"}),
            rec("PIN", ph, pbody),
            rec("ATTR", "a2", pattr),
        ] + list(extra)
        stats = {"malformed_rotation_inputs": 0,
                 "malformed_mirror_inputs": 0}
        comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
        summary = [(c.component_id, c.designator, c.model,
                    [(p.pin_id, p.number) for p in c.pins])
                   for c in comps]
        return summary, {k: v for k, v in stats.items() if v}

    joined = [("c1", "R1", "M", [("p1", "1")])]
    empty_comp = [("", None, "M", [("p1", "1")])]
    empty_pin = [("c1", "R1", "M", [("", None)])]

    # 合法字符串原样（不 strip）：带空白 id 只命中带空白
    # parentId。
    assert build() == (joined, {})
    assert build(ch=" c1 ", cparent=" c1 ") == \
        ([(" c1 ", "R1", "M", [("p1", "1")])], {})
    assert build(ch=" c1 ")[0] == [(" c1 ", None, "M", [("p1", "1")])]
    assert build(ph=" p1 ", pparent=" p1 ")[0] == \
        [("c1", "R1", "M", [(" p1 ", "1")])]
    assert build(ph=" p1 ")[0] == [("c1", "R1", "M", [(" p1 ", None)])]

    # 缺失/None/"" 同为未设不计数、记录保留；无 body 回退，
    # 合法 body id 不救、畸形 body id 未读。空 COMPONENT
    # 无位号 join（attrs 无 "" 键，空 parentId 也命中不了）
    # 但引脚照挂；空 PIN 可命中空 parentId 的 pin_attrs
    # 桶（须带 partId），无 partId 的属性走 attrs 回退则
    # 命中不了。
    for head in (miss, None, ""):
        assert build(ch=head) == (empty_comp, {}), head
        assert build(ch=head, cb="c1") == (empty_comp, {}), head
        assert build(ch=head, cb=123) == (empty_comp, {}), head
        assert build(ph=head) == (empty_pin, {}), head
        assert build(ph=head, pb="p1") == (empty_pin, {}), head
        assert build(ph=head, pb=123) == (empty_pin, {}), head
    assert build(ch="", cparent="") == (empty_comp, {})
    assert build(ph="", pparent="") == \
        ([("c1", "R1", "M", [("", "1")])], {})
    assert build(ph="", pparent="", pin_attr_part=False) == \
        (empty_pin, {})
    assert build(cb=123) == (joined, {})
    assert build(pb=123) == (joined, {})

    # 畸形 head（含假值）：逐条计数 1、回退 "" 收敛到合法
    # 空形态（记录保留），合法 body id 不读。此前真值畸形
    # 落字面键、假值畸形塌缩 ""，均无披露。
    for bad in (123, ["c1"], True, 1.5, 0, False, [], {}):
        assert build(ch=bad, cb="c1") == (empty_comp, {ckey: 1}), bad
        assert build(ph=bad, pb="p1") == (empty_pin, {pkey: 1}), bad
    # 字面量伪造 join 拆除：123/["c1"]/True/1.5 对合法
    # 字符串 parentId 同字面此前照常命中。
    for bad, literal in ((123, "123"), (["c1"], "['c1']"),
                         (True, "True"), (1.5, "1.5")):
        assert build(ch=bad, cparent=literal) == \
            (empty_comp, {ckey: 1}), bad
    for bad, literal in ((123, "123"), (["p1"], "['p1']"),
                         (True, "True")):
        assert build(ph=bad, pparent=literal) == \
            (empty_pin, {pkey: 1}), bad
    # 真值畸形 PIN 收敛 "" 后落入空 parent 属性桶（与合法
    # 空 id 同形）；COMPONENT 无此桶。
    assert build(ph=123, pparent="") == \
        ([("c1", "R1", "M", [("", "1")])], {pkey: 1})
    assert build(ch=123, cparent="") == (empty_comp, {ckey: 1})
    # 两键拆分：两侧都畸形各计 1，单侧不带另一键。
    assert build(ch=123, ph=0) == \
        ([("", None, "M", [("", None)])], {ckey: 1, pkey: 1})

    # 同记录字段消费：空/畸形 id 记录保留，rotation/mirror
    # 照常取用计数（与 QA 丢弃后不取用相反）。
    assert build(ch=123, cextra={"rotation": "90",
                                 "isMirror": "yes"}) == \
        (empty_comp, {ckey: 1, "malformed_rotation_inputs": 1,
                      "malformed_mirror_inputs": 1})
    assert build(ph=123, pextra={"rotation": "90"}) == \
        (empty_pin, {pkey: 1, "malformed_rotation_inputs": 1})

    # 计数只及被取用记录：x/y/partId 门外记录 id 未读不
    # 计数（合法对照同样不进结果）。
    assert build(extra=[rec("COMPONENT", 123,
                            {"x": 0, "y": 0})]) == (joined, {})
    # Round QU 起缺 x 的 PIN 坐标计数披露（id 仍未读不计数）。
    assert build(extra=[rec("PIN", 123,
                            {"partId": "M.1", "y": 0})]) == \
        (joined, {"malformed_check2_pin_coordinate_inputs": 1})

    # 无文档类型门：任何 DOCHEAD 之下（或之前，默认板）
    # 畸形照常计数、合法照常 join。
    for doc in ("SCHEMATIC", "SYMBOL", "PCB", ""):
        pre = [rec("DOCHEAD", "d1", {"docType": doc, "uuid": "u1"})]
        assert build(pre=pre) == (joined, {}), doc
        assert build(ch=123, ph=0, pre=pre)[1] == \
            {ckey: 1, pkey: 1}, doc

    # 重复记录全保留、逐条计数、互不覆盖：合法重复 id
    # 两实例都 join，畸形不撤销合法，两个空 PIN 共享
    # 空 parent 桶。
    dup_comp = rec("COMPONENT", "c1",
                   {"partId": "M.1", "x": 0, "y": 0})
    assert build(extra=[dup_comp])[0] == joined + joined
    bad_comp = rec("COMPONENT", 123,
                   {"partId": "M.1", "x": 0, "y": 0})
    summary, counts = build(extra=[bad_comp])
    assert summary == joined + empty_comp and counts == {ckey: 1}
    assert build(ch=123, extra=[bad_comp])[1] == {ckey: 2}
    bad_pin = rec("PIN", 123, {"partId": "M.1", "x": 3, "y": 4})
    summary, counts = build(extra=[bad_pin])
    assert summary == [("c1", "R1", "M",
                        [("p1", "1"), ("", None)])]
    assert counts == {pkey: 1}
    assert build(ph="", pparent="",
                 extra=[rec("PIN", "",
                            {"partId": "M.1", "x": 3, "y": 4})])[0] == \
        [("c1", "R1", "M", [("", "1"), ("", "1")])]

    # 真实 fixture：原理图 6 条 COMPONENT（5 条过
    # x/y/partId 门、1 条门外）与 6 条 PIN（全过门），
    # head id 全合法字符串、无 body id。head 全部畸形 ->
    # 分别计 5/6（门外 COMPONENT 未读），位号 join 全失、
    # matched 0；与 None/"" 变异除计数外逐字相同；合法
    # head 下加畸形 body id 未读、无键不变。
    def mutate(kind, value, body_id=False):
        out, hits = [], 0
        for line in SCHEMATIC.read_text(
                encoding="utf-8").splitlines():
            head, body = _split_line(line)
            if head.get("type") == kind:
                if body_id:
                    line = _join(head, dict(body, id=value))
                else:
                    line = _join(dict(head, id=value), body)
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(ckey, None)
        result["coverage"].pop(pkey, None)
        return result

    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert ckey not in clean["coverage"]
    assert pkey not in clean["coverage"]

    comp_out, comp_hits = mutate("COMPONENT", 123)
    assert comp_hits == 6, comp_hits
    dirty_comp = _write_tmp(comp_out, ".esch2")
    result = check_pin_mapping(dirty_comp, PCB, references=[])
    assert result["coverage"][ckey] == 5, result["coverage"]
    assert pkey not in result["coverage"]
    assert result["summary"]["matched"] == 0
    for unset in (None, ""):
        other = check_pin_mapping(
            _write_tmp(mutate("COMPONENT", unset)[0], ".esch2"),
            PCB, references=[])
        assert ckey not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset

    pin_out, pin_hits = mutate("PIN", 123)
    assert pin_hits == 6, pin_hits
    dirty_pin = _write_tmp(pin_out, ".esch2")
    result = check_pin_mapping(dirty_pin, PCB, references=[])
    assert result["coverage"][pkey] == 6, result["coverage"]
    assert ckey not in result["coverage"]
    for unset in (None, ""):
        other = check_pin_mapping(
            _write_tmp(mutate("PIN", unset)[0], ".esch2"),
            PCB, references=[])
        assert pkey not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset

    for kind in ("COMPONENT", "PIN"):
        other = check_pin_mapping(
            _write_tmp(mutate(kind, 123, body_id=True)[0],
                       ".esch2"),
            PCB, references=[])
        assert ckey not in other["coverage"], kind
        assert pkey not in other["coverage"], kind
        if kind == "COMPONENT":
            # Round QU: 空 body 墓碑被注入 body id 后成非空
            # 缺坐标记录，坐标计数 1，其余与 clean 一致。
            assert other["coverage"][
                "malformed_check2_component_coordinate_inputs"] == 1
            other["coverage"].pop(
                "malformed_check2_component_coordinate_inputs")
        assert normalized(other) == normalized(clean), kind

    # 两侧都畸形各计 5/6；同一畸形文件作两参数：原理图
    # 键各计一次，PCB 加载器另读 COMPONENT head 计
    # pcb 键 6（无门），PIN 不被 PCB 加载器消费。
    both_lines, _ = mutate("COMPONENT", 123)
    both = []
    for line in both_lines:
        head, body = _split_line(line)
        if head.get("type") == "PIN":
            line = _join(dict(head, id=123), body)
        both.append(line)
    dirty_both = _write_tmp(both, ".esch2")
    result = check_pin_mapping(dirty_both, PCB, references=[])
    assert result["coverage"][ckey] == 5, result["coverage"]
    assert result["coverage"][pkey] == 6, result["coverage"]
    same = check_pin_mapping(dirty_both, dirty_both, references=[])
    assert same["coverage"][ckey] == 5, same["coverage"]
    assert same["coverage"][pkey] == 6, same["coverage"]
    assert same["coverage"][
        "malformed_check2_pcb_component_id_inputs"] == 6

    # cli check2 直通 coverage：干净无键，畸形计数 5/6。
    clean_cli = cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert ckey not in clean_cli and pkey not in clean_cli
    dirty_cli = cli.check2(str(dirty_both), str(PCB))["coverage"]
    assert dirty_cli[ckey] == 5, dirty_cli
    assert dirty_cli[pkey] == 6, dirty_cli


def test_malformed_check2_attr_parent_id_counted_not_guessed():
    # Round QC: 原理图 ATTR parentId 只认字符串原样；
    # 缺失/None 未设不计数，合法 "" 只进 pin_attrs 不进
    # attrs；在场非字符串（含 0/False/[]）单键逐条计数
    # 一次并回退 None（两分支都不存、不建桶，尤其不伪造
    # 空 id PIN 的 "" 桶、也不给 attrs 造 "" 键）。
    key = "malformed_check2_attr_parent_id_inputs"
    miss = object()

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def build(ch="c1", cparent="c1", ckey="Designator", cval="R1",
              ph="p1", pparent="p1", pkey="Pin Number", pval="1",
              pin_part=True, pre=(), extra=()):
        cattr = {"key": ckey, "value": cval}
        if cparent is not miss:
            cattr["parentId"] = cparent
        pattr = {"key": pkey, "value": pval}
        if pparent is not miss:
            pattr["parentId"] = pparent
        if pin_part:
            pattr["partId"] = "M.1"
        lines = list(pre) + [
            rec("COMPONENT", ch, {"partId": "M.1", "x": 10, "y": 20}),
            rec("ATTR", "a1", cattr),
            rec("PIN", ph, {"partId": "M.1", "x": 1, "y": 2}),
            rec("ATTR", "a2", pattr),
        ] + list(extra)
        stats = {"malformed_rotation_inputs": 0,
                 "malformed_mirror_inputs": 0}
        comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
        summary = [(c.component_id, c.designator, c.model,
                    [(p.pin_id, p.number, p.name) for p in c.pins])
                   for c in comps]
        return summary, {k: v for k, v in stats.items() if v}

    joined = [("c1", "R1", "M", [("p1", "1", None)])]
    no_desig = [("c1", None, "M", [("p1", "1", None)])]
    no_num = [("c1", "R1", "M", [("p1", None, None)])]

    # 合法字符串原样（不 strip）：带空白 parentId 只命中
    # 带空白 id，两分支皆然。
    assert build() == (joined, {})
    assert build(ch=" c1 ", cparent=" c1 ") == \
        ([(" c1 ", "R1", "M", [("p1", "1", None)])], {})
    assert build(ch=" c1 ")[0] == \
        [(" c1 ", None, "M", [("p1", "1", None)])]
    assert build(ph=" p1 ", pparent=" p1 ")[0] == \
        [("c1", "R1", "M", [(" p1 ", "1", None)])]
    assert build(ph=" p1 ")[0] == \
        [("c1", "R1", "M", [(" p1 ", None, None)])]

    # 缺失/None 未设不计数、两分支都不存；合法 "" 分支
    # 不对称不变：attrs 真值门挡下（空 id COMPONENT 不可
    # join），pin_attrs 接受（空 id PIN 命中空桶，须带
    # partId；无 partId 走 attrs 回退则命中不了）。
    for unset in (miss, None):
        assert build(cparent=unset) == (no_desig, {}), unset
        assert build(pparent=unset) == (no_num, {}), unset
    assert build(ch="", cparent="") == \
        ([("", None, "M", [("p1", "1", None)])], {})
    assert build(ph="", pparent="") == \
        ([("c1", "R1", "M", [("", "1", None)])], {})
    assert build(ph="", pparent="", pin_part=False) == \
        ([("c1", "R1", "M", [("", None, None)])], {})

    # 真值畸形：逐条计数 1、回退 None 收敛未设形态；
    # 字面量伪造 join 拆除（123/["c1"]/True/1.5 对合法
    # 字符串 id 同字面此前照常命中，两分支皆然）。
    for bad, literal in ((123, "123"), (["c1"], "['c1']"),
                         (True, "True"), (1.5, "1.5")):
        assert build(ch=literal, cparent=bad) == \
            ([(literal, None, "M", [("p1", "1", None)])],
             {key: 1}), bad
    for bad, literal in ((123, "123"), (["p1"], "['p1']"),
                         (True, "True"), (1.5, "1.5")):
        assert build(ph=literal, pparent=bad) == \
            ([("c1", "R1", "M", [(literal, None, None)])],
             {key: 1}), bad
    # 假值畸形分支分裂拆除：此前永不进 attrs、却落
    # pin_attrs 的 "0"/"False"/"[]"/"{}" 桶命中同字面
    # PIN；现两分支都不存、只计数。
    for bad, literal in ((0, "0"), (False, "False"),
                         ([], "[]"), ({}, "{}")):
        assert build(ch=literal, cparent=bad) == \
            ([(literal, None, "M", [("p1", "1", None)])],
             {key: 1}), bad
        assert build(ph=literal, pparent=bad) == \
            ([("c1", "R1", "M", [(literal, None, None)])],
             {key: 1}), bad
    # 回退 None 不建桶：畸形 parent 不伪造空 id PIN 的
    # "" 桶，也不给 attrs 造 "" 键让空 id COMPONENT
    # 可 join（回退 "" 则两者都会发生）。
    assert build(ph="", pparent=123) == \
        ([("c1", "R1", "M", [("", None, None)])], {key: 1})
    assert build(ch="", cparent=123) == \
        ([("", None, "M", [("p1", "1", None)])], {key: 1})
    # 单键逐记录一次：Pin Number 记录双存也只计 1，
    # 两条畸形记录计 2。
    assert build(pparent=123) == (no_num, {key: 1})
    assert build(cparent=123, pparent=0) == \
        ([("c1", None, "M", [("p1", None, None)])], {key: 2})

    # 同记录门不门控计数（parentId 先于 key/value/
    # partId 门读取）：key 畸形时两计数各计一次；value
    # 为 None 照计；无 partId 的 Pin Number 此前经 attrs
    # 回退伪造命中，现拆除且照计；非 pin 键照计。
    assert build(ch="123", cparent=123, ckey=123) == \
        ([("123", None, "M", [("p1", "1", None)])],
         {key: 1, "malformed_check2_attr_key_inputs": 1})
    assert build(cparent=123, cval=None) == (no_desig, {key: 1})
    assert build(ph="123", pparent=123, pin_part=False) == \
        ([("c1", "R1", "M", [("123", None, None)])], {key: 1})
    assert build(pparent=123, pkey="Designator", pval="R9") == \
        (no_num, {key: 1})
    # pin 分支无 value 门：畸形 parent + value None 此前
    # 建空桶遮蔽 attrs 回退，现不建桶、合法回退照常命中。
    shadow = [rec("ATTR", "a0", {"parentId": "123",
                                 "key": "Pin Number",
                                 "value": "7"})]
    assert build(ph="123", pparent=123, pval=None,
                 pre=shadow) == \
        ([("c1", "R1", "M", [("123", "7", None)])], {key: 1})
    # 同记录其余消费不变：key="Symbol" 的 partId 型号
    # 链接不查 parentId，畸形 parent 下照常存入计数。
    assert build(extra=[rec("ATTR", "a3",
                            {"parentId": 123, "key": "Symbol",
                             "value": "XYZ", "partId": "M.1"})]) == \
        ([("c1", "R1", "XYZ", [("p1", "1", None)])], {key: 1})

    # 重复记录逐条计数：畸形不覆盖/不撤销合法（真值与
    # 假值皆然，此前两者都后写覆盖），合法后写照常 join。
    assert build(extra=[rec("ATTR", "a3",
                            {"parentId": 123, "key": "Designator",
                             "value": "R9"})],
                 ch="123", cparent="123") == \
        ([("123", "R1", "M", [("p1", "1", None)])], {key: 1})
    assert build(extra=[rec("ATTR", "a3",
                            {"parentId": 0, "key": "Pin Number",
                             "value": "9", "partId": "M.1"})],
                 ph="0", pparent="0") == \
        ([("c1", "R1", "M", [("0", "1", None)])], {key: 1})
    assert build(extra=[rec("ATTR", "a3",
                            {"parentId": "c1", "key": "Designator",
                             "value": "R9"})],
                 cparent=123) == \
        ([("c1", "R9", "M", [("p1", "1", None)])], {key: 1})
    assert build(cparent=123,
                 extra=[rec("ATTR", "a3",
                            {"parentId": ["c1"],
                             "key": "Designator",
                             "value": "R9"})]) == \
        (no_desig, {key: 2})

    # 无文档类型门：任何 DOCHEAD 之下（或之前）畸形
    # 照常计数、合法照常 join。
    for doc in ("SCHEMATIC", "SYMBOL", "PCB", ""):
        pre = [rec("DOCHEAD", "d1", {"docType": doc, "uuid": "u1"})]
        assert build(pre=pre) == (joined, {}), doc
        assert build(cparent=123, pre=pre)[1] == {key: 1}, doc

    # 真实 fixture：233 条 ATTR，parentId 179 条非空合法
    # 字符串、42 条缺失、12 条 ""，无畸形。全部改 123 ->
    # 计 233（逐记录一次）、matched 0；与 None/"" 变异
    # 除计数外逐字相同（fixture 无空 id PIN，"" 桶无人
    # 命中）；同一畸形文件作两参数时原理图键计 233
    # （PCB 侧 parentId 于 Round QD 另键披露、另计
    # 233，见 QD 测试的拆分键断言）。
    def mutate(value):
        out, hits = [], 0
        for line in SCHEMATIC.read_text(
                encoding="utf-8").splitlines():
            head, body = _split_line(line)
            if head.get("type") == "ATTR":
                line = _join(head, dict(body, parentId=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    dirty_lines, hits = mutate(123)
    assert hits == 233, hits
    dirty = _write_tmp(dirty_lines, ".esch2")
    result = check_pin_mapping(dirty, PCB, references=[])
    assert result["coverage"][key] == 233, result["coverage"]
    assert result["summary"]["matched"] == 0
    for unset in (None, ""):
        other = check_pin_mapping(
            _write_tmp(mutate(unset)[0], ".esch2"),
            PCB, references=[])
        assert key not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset
    same = check_pin_mapping(dirty, dirty, references=[])
    assert same["coverage"][key] == 233, same["coverage"]

    # cli check2 直通 coverage：干净无键，畸形计数 233。
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert cli.check2(str(dirty), str(PCB))["coverage"][key] == 233


def test_malformed_check2_pcb_attr_parent_id_counted_not_guessed():
    # Round QD: PCB ATTR parentId 只认字符串原样（兼作 attrs
    # 键，下游按 PCB COMPONENT id 查 Designator/DeviceName）；
    # 缺失/None 未设不计数，合法 "" 被真值门挡下永不存入
    # （本侧无活空桶）；在场非字符串（含 0/False/[]）逐条
    # 计数一次（与原理图侧拆分的新键）并回退 None（不存
    # 不建桶、与未设同形，不回退合法空串形态）。
    key = "malformed_check2_pcb_attr_parent_id_inputs"
    sch_key = "malformed_check2_attr_parent_id_inputs"
    miss = object()

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def build(ch="comp1", dparent="comp1", dkey="Designator",
              dval="R1", vparent="comp1", vkey="DeviceName",
              vval="MODELX", comp_body=None, pre=(), extra=()):
        dattr = {"key": dkey}
        if dparent is not miss:
            dattr["parentId"] = dparent
        if dval is not miss:
            dattr["value"] = dval
        vattr = {"key": vkey, "value": vval}
        if vparent is not miss:
            vattr["parentId"] = vparent
        lines = list(pre) + [
            rec("ATTR", "a1", dattr),
            rec("ATTR", "a2", vattr),
            rec("COMPONENT", ch, comp_body or {"x": 10, "y": 20}),
        ] + list(extra)
        stats = {}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"),
                                     stats)
        summary = [(c.component_id, c.designator, c.model)
                   for c in comps]
        return summary, {k: v for k, v in stats.items() if v}

    joined = [("comp1", "R1", "MODELX")]
    no_desig = [("comp1", None, "MODELX")]
    no_model = [("comp1", "R1", None)]
    neither = [("comp1", None, None)]

    # 合法字符串原样（不 strip）：带空白 parentId 只命中
    # 带空白 COMPONENT id。
    assert build() == (joined, {})
    assert build(ch=" comp1 ", dparent=" comp1 ",
                 vparent=" comp1 ") == \
        ([(" comp1 ", "R1", "MODELX")], {})
    assert build(ch=" comp1 ") == \
        ([(" comp1 ", None, None)], {})

    # 缺失/None 未设不计数、不存；合法 "" 同样被真值门
    # 挡下永不存入（无活空桶，空 id COMPONENT 本就被
    # QA 丢弃），三者同形。
    for unset in (miss, None, ""):
        assert build(dparent=unset, vparent=unset) == \
            (neither, {}), unset
    assert build(ch="", dparent="", vparent="") == ([], {})

    # 真值畸形：逐条计数、回退 None 收敛未设形态；字面量
    # 伪造 join 拆除（123/["c1"]/True/1.5 对合法字符串
    # COMPONENT id 同字面此前照常命中位号与型号）。
    for bad, literal in ((123, "123"), (["c1"], "['c1']"),
                         (True, "True"), (1.5, "1.5")):
        assert build(ch=literal, dparent=bad, vparent=bad) == \
            ([(literal, None, None)], {key: 2}), bad
    # 假值畸形此前被真值门静默挡下（同字面 id 也命中不
    # 了）；现存储结果不变、只多计数披露。
    for bad, literal in ((0, "0"), (False, "False"),
                         ([], "[]"), ({}, "{}")):
        assert build(ch=literal, dparent=bad, vparent=bad) == \
            ([(literal, None, None)], {key: 2}), bad
    # 收敛形态：畸形与缺失/None/"" 除计数外逐字相同，
    # 不建桶、不给任何 COMPONENT 造 join。
    for bad in (123, ["c1"], 0, False, []):
        assert build(dparent=bad, vparent=bad) == \
            (neither, {key: 2}), bad
    # 单键逐记录一次：一条畸形计 1，两条计 2。
    assert build(dparent=123) == (no_desig, {key: 1})
    assert build(vparent=0) == (no_model, {key: 1})

    # 同记录门不门控计数（parentId 先于 key/value 门
    # 读取）：key 畸形时两计数各计一次；value 为 None
    # 或缺失照计；非 Designator/DeviceName 键照计。
    # 后果按被存键分：只畸形 Designator 丢位号保型号，
    # 只畸形 DeviceName 保位号丢型号（上方已钉）。
    assert build(ch="123", dparent=123, dkey=123,
                 vparent="123") == \
        ([("123", None, "MODELX")],
         {key: 1, "malformed_check2_pcb_attr_key_inputs": 1})
    assert build(dparent=123, dval=None) == (no_desig, {key: 1})
    assert build(dparent=123, dval=miss) == (no_desig, {key: 1})
    assert build(ch="123", dparent=123, dkey="Foo",
                 dval="bar", vparent="123") == \
        ([("123", None, "MODELX")], {key: 1})
    # 同记录其余消费不变：COMPONENT body attrs.DeviceName
    # 优先遮蔽 ATTR（哪怕 None），畸形 parent 的
    # DeviceName ATTR 照常计数、遮蔽照常生效。
    assert build(comp_body={"x": 10, "y": 20, "attrs":
                            {"DeviceName": "BODYMODEL"}}) == \
        ([("comp1", "R1", "BODYMODEL")], {})
    assert build(vparent=123,
                 comp_body={"x": 10, "y": 20, "attrs":
                            {"DeviceName": "BODYMODEL"}}) == \
        ([("comp1", "R1", "BODYMODEL")], {key: 1})
    assert build(comp_body={"x": 10, "y": 20, "attrs":
                            {"DeviceName": None}}) == \
        (no_model, {})

    # 重复记录逐条计数：畸形不覆盖/不撤销合法（真值
    # 此前可后写覆盖合法同字面链接 R1->R9，假值此前
    # 被门挡下），合法后写照常 join 且覆盖。
    assert build(ch="123", dparent="123", vparent="123",
                 extra=[rec("ATTR", "a3",
                            {"parentId": 123,
                             "key": "Designator",
                             "value": "R9"})]) == \
        ([("123", "R1", "MODELX")], {key: 1})
    assert build(ch="0", dparent="0", vparent="0",
                 extra=[rec("ATTR", "a3",
                            {"parentId": 0,
                             "key": "Designator",
                             "value": "R9"})]) == \
        ([("0", "R1", "MODELX")], {key: 1})
    assert build(dparent=123,
                 extra=[rec("ATTR", "a3",
                            {"parentId": "comp1",
                             "key": "Designator",
                             "value": "R9"})]) == \
        ([("comp1", "R9", "MODELX")], {key: 1})
    assert build(extra=[rec("ATTR", "a3",
                            {"parentId": "comp1",
                             "key": "Designator",
                             "value": "R2"})]) == \
        ([("comp1", "R2", "MODELX")], {})

    # 无文档类型门：任何 DOCHEAD 之下（或之前）畸形
    # 照常计数、合法照常 join（PCB 文件本身含 SYMBOL/
    # FOOTPRINT 文档的 ATTR，见下方 fixture 盘点）。
    for doc in ("PCB", "SYMBOL", "FOOTPRINT", ""):
        pre = [rec("DOCHEAD", "d1", {"docType": doc,
                                     "uuid": "u1"})]
        assert build(pre=pre) == (joined, {}), doc
        assert build(dparent=123, pre=pre) == \
            (no_desig, {key: 1}), doc

    # 真实 fixture：PCB2 共 29 条 ATTR，parentId 19 条
    # 非空合法字符串、10 条 ""，无缺失/None/畸形。全部
    # 改 123 -> PCB 键计 29、原理图键不出现、matched 0；
    # 与 None/"" 变异除计数外逐字相同（收敛未设形态）。
    def mutate(path, value):
        out, hits = [], 0
        for line in path.read_text(
                encoding="utf-8").splitlines():
            head, body = _split_line(line)
            if head.get("type") == "ATTR":
                line = _join(head, dict(body, parentId=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        result["coverage"].pop(sch_key, None)
        return result

    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert sch_key not in clean["coverage"]
    dirty_lines, hits = mutate(PCB, 123)
    assert hits == 29, hits
    dirty = _write_tmp(dirty_lines, ".epcb2")
    result = check_pin_mapping(SCHEMATIC, dirty, references=[])
    assert result["coverage"][key] == 29, result["coverage"]
    assert sch_key not in result["coverage"]
    assert result["summary"]["matched"] == 0
    for unset in (None, ""):
        other = check_pin_mapping(
            SCHEMATIC,
            _write_tmp(mutate(PCB, unset)[0], ".epcb2"),
            references=[])
        assert key not in other["coverage"], unset
        assert normalized(other) == normalized(result), unset

    # 拆分键语义：两侧都畸形时各计各的（原理图 233/
    # PCB 29）；同一畸形 PCB 文件同时作两参数时两侧
    # 加载器各消费一次，两键各 29、单键内不双计。
    sch_lines, sch_hits = mutate(SCHEMATIC, 123)
    assert sch_hits == 233, sch_hits
    both = check_pin_mapping(_write_tmp(sch_lines, ".esch2"),
                             dirty, references=[])
    assert both["coverage"][sch_key] == 233, both["coverage"]
    assert both["coverage"][key] == 29, both["coverage"]
    same = check_pin_mapping(dirty, dirty, references=[])
    assert same["coverage"][sch_key] == 29, same["coverage"]
    assert same["coverage"][key] == 29, same["coverage"]

    # cli check2 直通 coverage：干净两键皆无，PCB 畸形
    # 只带 PCB 键计数 29 不双计。
    clean_cli = cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert key not in clean_cli and sch_key not in clean_cli
    dirty_cli = cli.check2(str(SCHEMATIC), str(dirty))["coverage"]
    assert dirty_cli[key] == 29 and sch_key not in dirty_cli


def test_malformed_check2_symbol_lookup_counted_not_guessed():
    # Round QE: 元件 Symbol 属性值只认字符串原样查
    # symbol_models_by_doc（PZ uuid 桶的 join 另一半）；
    # 缺失/None 未设不计数并跳过查表（此前 str(None)
    # 查 "None" 桶可伪造 join）；在场非字符串（含
    # 0/False/[]，属性字典 value is not None 门照常
    # 存入）逐被消费 COMPONENT 记录计数并回退 None
    # 跳过 by-doc 查表，不猜字面键。PCB 加载器不做
    # 此查表，不读不计数。
    key = "malformed_check2_symbol_lookup_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def build(uuid="u1", sym="u1", marker="set", symbol_part="OTHER.1",
              comp_id="comp1", comp_body=None, parent="comp1",
              sym_key="Symbol", pre=(), extra=()):
        # 文档 Symbol ATTR 的 partId 与元件 partId 不同：
        # 型号 MODELX 只能经 by_doc 桶 join 命中，否则
        # 回退 _component_model("PART.1") == "PART"。
        lines = list(pre)
        lines.append(rec("DOCHEAD", "d1",
                         {"docType": "SYMBOL", "uuid": uuid}))
        lines.append(rec("ATTR", "a1", {"parentId": "s1",
                                        "partId": symbol_part,
                                        "key": "Symbol",
                                        "value": "MODELX"}))
        lines.append(rec("COMPONENT", comp_id,
                         comp_body or {"x": 10, "y": 20,
                                       "partId": "PART.1"}))
        lines += list(extra)
        lines.append(rec("ATTR", "a2", {"parentId": "comp1",
                                        "key": "Designator",
                                        "value": "R1"}))
        if marker == "set":
            lines.append(rec("ATTR", "a3", {"parentId": parent,
                                            "key": sym_key,
                                            "value": sym}))
        stats = {}
        comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
        return [c.model for c in comps], stats

    # 合法字符串原样查表、不 strip：带空白 uuid 沿
    # _doc_uuid strip 分桶、只命中去空白查表键，带
    # 空白查表键永不命中（既有不对称）；合法 "None"
    # 字面照常命中同字面桶；合法 "" 无桶可命中。
    assert build() == (["MODELX"], {})
    assert build(uuid=" u1 ", sym="u1") == (["MODELX"], {})
    assert build(uuid="None", sym="None") == (["MODELX"], {})
    for uuid, sym in ((" u1 ", " u1 "), ("u1", " u1 "),
                      ("u1", "u2"), ("u1", ""), ("", "")):
        assert build(uuid=uuid, sym=sym) == (["PART"], {}), (uuid, sym)

    # 缺失/显式 None 同为未设不计数、跳过查表：
    # uuid 字面 "None" 亦不命中（此前两者均经
    # str(None) 伪造 join）；空 id 元件无属性字典
    # 同样未设。
    for marker, sym in (("missing", None), ("set", None)):
        assert build(uuid="None", sym=sym, marker=marker) == \
            (["PART"], {}), marker
    assert build(uuid="None", marker="missing", comp_id="") == \
        (["PART"], {})

    # 畸形在场值：真/假均逐条计数 1、回退 None，
    # 字面量伪造 join 拆除（此前全部命中同字面桶）；
    # 无同字面桶时同样计数、结果不变。
    for bad, literal in ((123, "123"), (["u1"], "['u1']"),
                         (True, "True"), (1.5, "1.5"),
                         (0, "0"), (False, "False"),
                         ([], "[]"), ({}, "{}")):
        assert build(uuid=literal, sym=bad) == \
            (["PART"], {key: 1}), bad
    assert build(sym=123) == (["PART"], {key: 1})

    # 回退链：by-doc 查表拆除/跳过后走
    # symbol_models[partId]（文档 Symbol ATTR partId
    # 与元件相同）再 _component_model，畸形计数、
    # 未设不计数，型号同为 MODELX。
    assert build(uuid="123", sym=123, symbol_part="PART.1") == \
        (["MODELX"], {key: 1})
    assert build(uuid="None", marker="missing",
                 symbol_part="PART.1") == (["MODELX"], {})

    # 计数单位是被消费的 COMPONENT 记录：同 id 重复
    # 元件各自查表计 2；元件被 x/y/partId 门挡下
    # 不实例化、孤儿 parent 无元件消费，均零计数；
    # 属性字典后写覆盖决定消费值——畸形被合法覆盖
    # 不计数，合法被畸形覆盖计 1，两畸形只消费
    # 最后一条计 1。
    dup = [rec("COMPONENT", "comp1",
               {"x": 1, "y": 2, "partId": "PART.1"})]
    assert build(uuid="123", sym=123, extra=dup) == \
        (["PART", "PART"], {key: 2})
    # Round QU: 缺 x/y 的非空 COMPONENT 坐标计数披露；
    # 缺 partId 仍静默出门。
    for body, want in (({"y": 20, "partId": "PART.1"},
                        {"malformed_check2_component_coordinate_inputs": 1}),
                       ({"x": 10, "partId": "PART.1"},
                        {"malformed_check2_component_coordinate_inputs": 1}),
                       ({"x": 10, "y": 20}, {}),
                       ({"x": 10, "y": 20, "partId": ""}, {})):
        assert build(uuid="123", sym=123, comp_body=body) == \
            ([], want), body
    assert build(uuid="123", sym=123, parent="ghost") == \
        (["PART"], {})
    early_bad = [rec("ATTR", "a0", {"parentId": "comp1",
                                    "key": "Symbol", "value": 123})]
    assert build(sym="u1", pre=early_bad) == (["MODELX"], {})
    early_legal = [rec("ATTR", "a0", {"parentId": "comp1",
                                      "key": "Symbol",
                                      "value": "u1"})]
    assert build(uuid="123", sym=123, pre=early_legal) == \
        (["PART"], {key: 1})
    assert build(uuid="0", sym=0, pre=early_bad) == \
        (["PART"], {key: 1})

    # 同记录其余门决定值是否在场：key 畸形（PR）、
    # parentId 畸形（QC）时值不存入，查表未设不另
    # 计数；元件 id 畸形（QB、回退 ""）无属性字典，
    # 同样未设。各计数互不吞没、本站不双计。
    assert build(uuid="123", sym=123, sym_key=123) == \
        (["PART"], {"malformed_check2_attr_key_inputs": 1})
    assert build(uuid="123", sym=123, parent=123) == \
        (["PART"], {"malformed_check2_attr_parent_id_inputs": 1})
    assert build(uuid="123", sym=123, comp_id=123) == \
        (["PART"], {"malformed_check2_component_id_inputs": 1})

    # 真实 fixture：5 个实例化元件的 Symbol 属性全
    # 合法字符串（10 条 Symbol ATTR 中仅这 5 条被
    # 消费，其余 parent 为 ""/partId 串不消费）。
    # 被消费 5 条改 123 -> 计数 5，已配对型号经
    # partId 路径不变，未配对回退
    # symbol_models[partId] 后写值；与 None/"" 变异
    # 除计数外逐字相同。全部 10 条改 123 仍只计 5，
    # 钉住按消费而非按 ATTR 记录计数。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    consumed = set()
    for line in lines:
        head, body = _split_line(line)
        if (head.get("type") == "COMPONENT" and "x" in body
                and "y" in body and body.get("partId")):
            consumed.add(head.get("id"))
    assert len(consumed) == 5, consumed

    def mutate(value, only_consumed=True):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if (head.get("type") == "ATTR"
                    and body.get("key") == "Symbol"
                    and (not only_consumed
                         or body.get("parentId") in consumed)):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        # Round TQ：Symbol 回退计数随变异形态而异，
        # 归一化一并剔除（计数本身另有 pin）。
        result["coverage"].pop("symbol_template_fallbacks", None)
        result["coverage"].pop("symbol_model_fallbacks", None)
        return result

    dirty_lines, hits = mutate(123)
    assert hits == 5, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 5, dirty["coverage"]
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert [c["schematic_model"] for c in dirty["components"]] == \
        [c["schematic_model"] for c in clean["components"]] == \
        ["KT-0603R", "0603WAF1002T5E"]
    assert [u["model"] for u in clean["unmatched_schematic"]] == \
        ["3faece34a69a1152", "Power-5V", "Ground-GND"]
    assert [u["model"] for u in dirty["unmatched_schematic"]] == \
        ["Ground-GND"] * 3
    for unset in (None, ""):
        result = check_pin_mapping(
            _write_tmp(mutate(unset)[0], ".esch2"),
            PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    all_lines, all_hits = mutate(123, only_consumed=False)
    assert all_hits == 10, all_hits
    all_dirty = check_pin_mapping(_write_tmp(all_lines, ".esch2"),
                                  PCB, references=[])
    assert all_dirty["coverage"][key] == 5, all_dirty["coverage"]

    # 同一畸形文件同时作两参数：PCB 加载器不做此
    # 查表，只计原理图侧 5、不双计。cli check2 直通
    # coverage：干净无键，畸形只带本站键计数 5。
    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 5, same["coverage"]
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 5, dirty_cli


def test_malformed_check2_designator_counted_not_guessed():
    # Round QF: 原理图元件 Designator 属性值只认字符串
    # （沿 _as_text strip、空串/纯空白 -> None，配对
    # casefold 不变）；缺失/None/"" 未设不计数；在场非
    # 字符串（含 0/False/[] 与此前被 _as_text 静默吞
    # 为 None 的 bool，属性字典 value is not None 门
    # 照常存入）逐被消费 COMPONENT 记录计数并回退
    # None 无位号，不猜字面位号。PCB 侧镜像 Round
    # QG 另键披露，本站不读不计数。
    key = "malformed_check2_designator_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def build(desig="R1", marker="set", comp_id="comp1", comp_body=None,
              parent="comp1", desig_key="Designator", pre=(), extra=()):
        lines = list(pre)
        lines.append(rec("COMPONENT", comp_id,
                         comp_body or {"x": 10, "y": 20,
                                       "partId": "PART.1"}))
        lines += list(extra)
        if marker == "set":
            lines.append(rec("ATTR", "a1", {"parentId": parent,
                                            "key": desig_key,
                                            "value": desig}))
        stats = {}
        comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
        return [c.designator for c in comps], stats

    def pair(desig, pcb_desig, marker="set"):
        sch = [rec("COMPONENT", "comp1",
                   {"x": 10, "y": 20, "partId": "PART.1"})]
        if marker == "set":
            sch.append(rec("ATTR", "a1", {"parentId": "comp1",
                                          "key": "Designator",
                                          "value": desig}))
        pcb = [rec("COMPONENT", "pcb1",
                   {"x": 0, "y": 0, "partId": "PART.1"}),
               rec("ATTR", "pa1", {"parentId": "pcb1",
                                   "key": "Designator",
                                   "value": pcb_desig})]
        result = check_pin_mapping(_write_tmp(sch, ".esch2"),
                                   _write_tmp(pcb, ".epcb2"),
                                   references=[])
        cov = result["coverage"]
        return (cov["physical_components_matched"],
                len(result["unmatched_schematic"]),
                len(result["unmatched_pcb"]), cov.get(key, 0))

    # 合法字符串沿 _as_text strip（与 QE 查表不 strip
    # 不同，本站既有 strip 保留），配对 casefold 不变；
    # 合法 "None"/"123" 字面照常作位号配对。
    assert build() == (["R1"], {})
    assert build(desig=" R1 ") == (["R1"], {})
    assert build(desig="r1") == (["r1"], {})
    assert build(desig="None") == (["None"], {})
    assert build(desig="123") == (["123"], {})
    assert pair("R1", "R1") == (1, 0, 0, 0)
    assert pair(" R1 ", "R1") == (1, 0, 0, 0)
    assert pair("r1", "R1") == (1, 0, 0, 0)
    assert pair("123", "123") == (1, 0, 0, 0)

    # 缺失/显式 None/""/纯空白同为未设不计数、无位号
    # （本就被 _as_text 统一为 None，无 str(None)
    # 伪造可拆）；空 id 元件无属性字典同样未设。
    assert build(marker="missing") == ([None], {})
    for unset in (None, "", "  "):
        assert build(desig=unset) == ([None], {}), unset
    assert build(comp_id="") == ([None], {})
    assert pair(None, "R1", marker="missing") == (0, 1, 1, 0)

    # 畸形在场值：真/假均逐条计数 1、回退 None，
    # 字面量伪造配对拆除（此前 123/0/["R1"]/1.5/[]/{}
    # 经 str() 与同字面 PCB 位号配对，True/False 被
    # 静默吞为无位号）；无同字面 PCB 位号时同样计数、
    # 结果不变（unmatched/coverage-only，无回退链）。
    for bad in (123, 0, ["R1"], True, False, 1.5, [], {}):
        assert build(desig=bad) == ([None], {key: 1}), bad
        assert pair(bad, str(bad)) == (0, 1, 1, 1), bad
    assert pair(123, "R1") == (0, 1, 1, 1)
    # 计数单位是被消费的 COMPONENT 记录（与 QE 同
    # 读点）：同 id 重复元件各自消费计 2；元件被
    # x/y/partId 门挡下不实例化、孤儿 parent 无元件
    # 消费，均零计数；属性字典后写覆盖决定消费值——
    # 畸形被合法覆盖不计数，合法被畸形覆盖计 1，
    # 两畸形只消费最后一条计 1。
    dup = [rec("COMPONENT", "comp1",
               {"x": 1, "y": 2, "partId": "PART.1"})]
    assert build(desig=123, extra=dup) == ([None, None], {key: 2})
    for body, want in (({"y": 20, "partId": "PART.1"},
         {"malformed_check2_component_coordinate_inputs": 1}),
         ({"x": 10, "partId": "PART.1"},
          {"malformed_check2_component_coordinate_inputs": 1}),
         ({"x": 10, "y": 20}, {}),
         ({"x": 10, "y": 20, "partId": ""}, {})):
        assert build(desig=123, comp_body=body) == ([], want), body
    assert build(desig=123, parent="ghost") == ([None], {})
    early_bad = [rec("ATTR", "a0", {"parentId": "comp1",
                                    "key": "Designator", "value": 123})]
    assert build(desig="R1", pre=early_bad) == (["R1"], {})
    early_legal = [rec("ATTR", "a0", {"parentId": "comp1",
                                      "key": "Designator",
                                      "value": "R1"})]
    assert build(desig=123, pre=early_legal) == ([None], {key: 1})
    assert build(desig=0, pre=early_bad) == ([None], {key: 1})

    # 同记录其余门决定值是否在场：key 畸形（PR）、
    # parentId 畸形（QC）时值不存入，本站未设不另
    # 计数；元件 id 畸形（QB、回退 ""）无属性字典，
    # 同样未设。各计数互不吞没、本站不双计。
    assert build(desig=123, desig_key=123) == \
        ([None], {"malformed_check2_attr_key_inputs": 1})
    assert build(desig=123, parent=123) == \
        ([None], {"malformed_check2_attr_parent_id_inputs": 1})
    assert build(desig=123, comp_id=123) == \
        ([None], {"malformed_check2_component_id_inputs": 1})

    # 真实 fixture：5 个实例化元件，8 条 Designator
    # ATTR 中仅 4 条 parent 为实例化元件（R1/D1 合法
    # 字符串、2 条显式 None 不存入），其余 4 条是
    # 模板默认 R?/LED?/U?/? 不消费；第 5 个元件无
    # Designator ATTR。被消费合法 2 条改 123 -> 计数
    # 2、配对 2 -> 0、两侧 unmatched 各增 2；与
    # None/"" 变异除计数外逐字相同。全部 8 条改 123
    # 只计 4（合法 2 + 显式 None 变在场畸形 2，模板
    # 默认 4 条不消费），钉住按消费而非按 ATTR 记录
    # 计数。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    consumed = set()
    for line in lines:
        head, body = _split_line(line)
        if (head.get("type") == "COMPONENT" and "x" in body
                and "y" in body and body.get("partId")):
            consumed.add(head.get("id"))
    assert len(consumed) == 5, consumed

    def mutate(value, scope):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Designator" \
                    and (scope == "all"
                         or (body.get("parentId") in consumed
                             and isinstance(body.get("value"), str))):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(123, "legal-consumed")
    assert hits == 2, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 2, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 0
    assert len(dirty["unmatched_schematic"]) == 5
    assert len(dirty["unmatched_pcb"]) == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, ""):
        result = check_pin_mapping(
            _write_tmp(mutate(unset, "legal-consumed")[0], ".esch2"),
            PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    all_lines, all_hits = mutate(123, "all")
    assert all_hits == 8, all_hits
    all_dirty = check_pin_mapping(_write_tmp(all_lines, ".esch2"),
                                  PCB, references=[])
    assert all_dirty["coverage"][key] == 4, all_dirty["coverage"]
    assert all_dirty["coverage"]["physical_components_matched"] == 0

    # 同一畸形文件同时作两参数：PCB 侧镜像 Round
    # QG 已披露，两侧各计各的消费 2、单键内不双计。
    # cli check2 直通 coverage：干净无键，畸形只带
    # 本站键计数 2。
    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 2, same["coverage"]
    assert same["coverage"][
        "malformed_check2_pcb_designator_inputs"] == 2, same["coverage"]
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 2, dirty_cli


def test_malformed_check2_pcb_designator_counted_not_guessed():
    # Round QG: PCB 元件 Designator 属性值只认字符串
    # （沿 _as_text strip、空串/纯空白 -> None，配对
    # casefold 不变），QF 原理图侧的镜像、另键拆分；
    # 缺失/None/"" 未设不计数；在场非字符串（含
    # 0/False/[] 与此前被 _as_text 静默吞为 None 的
    # bool，属性字典 value is not None 门照常存入）
    # 逐被消费 PCB COMPONENT 记录计数并回退 None
    # 无位号，不猜字面位号。至此配对 join 两侧均已
    # 披露。
    key = "malformed_check2_pcb_designator_inputs"
    sch_key = "malformed_check2_designator_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    def build(desig="R1", marker="set", comp_id="pcb1", comp_body=None,
              parent="pcb1", desig_key="Designator", pre=(), extra=()):
        lines = list(pre)
        lines.append(rec("COMPONENT", comp_id,
                         comp_body if comp_body is not None
                         else {"x": 0, "y": 0}))
        lines += list(extra)
        if marker == "set":
            lines.append(rec("ATTR", "pa1", {"parentId": parent,
                                             "key": desig_key,
                                             "value": desig}))
        stats = {}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"), stats)
        return [c.designator for c in comps], stats

    def pair(sch_desig, pcb_desig, marker="set"):
        sch = [rec("COMPONENT", "comp1",
                   {"x": 10, "y": 20, "partId": "PART.1"}),
               rec("ATTR", "a1", {"parentId": "comp1",
                                  "key": "Designator",
                                  "value": sch_desig})]
        pcb = [rec("COMPONENT", "pcb1", {"x": 0, "y": 0})]
        if marker == "set":
            pcb.append(rec("ATTR", "pa1", {"parentId": "pcb1",
                                           "key": "Designator",
                                           "value": pcb_desig}))
        result = check_pin_mapping(_write_tmp(sch, ".esch2"),
                                   _write_tmp(pcb, ".epcb2"),
                                   references=[])
        cov = result["coverage"]
        return (cov["physical_components_matched"],
                len(result["unmatched_schematic"]),
                len(result["unmatched_pcb"]), cov.get(key, 0),
                cov.get(sch_key, 0))

    # 合法字符串沿 _as_text strip（本站既有 strip
    # 保留），配对 casefold 不变；合法 "None"/"123"
    # 字面照常作位号配对。
    assert build() == (["R1"], {})
    assert build(desig=" R1 ") == (["R1"], {})
    assert build(desig="r1") == (["r1"], {})
    assert build(desig="None") == (["None"], {})
    assert build(desig="123") == (["123"], {})
    assert pair("R1", "R1") == (1, 0, 0, 0, 0)
    assert pair("R1", " R1 ") == (1, 0, 0, 0, 0)
    assert pair("R1", "r1") == (1, 0, 0, 0, 0)
    assert pair("123", "123") == (1, 0, 0, 0, 0)

    # 缺失/显式 None/""/纯空白同为未设不计数、无
    # 位号（本就被 _as_text 统一为 None，无 str(None)
    # 伪造可拆）。
    assert build(marker="missing") == ([None], {})
    for unset in (None, "", "  "):
        assert build(desig=unset) == ([None], {}), unset
    assert pair("R1", None, marker="missing") == (0, 1, 1, 0, 0)

    # 畸形在场值：真/假均逐条计数 1、回退 None，
    # 字面量伪造配对拆除（此前 123/0/["R1"]/1.5/[]/{}
    # 经 str() 与同字面原理图位号配对，True/False 被
    # 静默吞为无位号）；无同字面原理图位号时同样
    # 计数、结果不变（unmatched/coverage-only，无
    # 回退链）。原理图侧键不被本站触碰。
    for bad in (123, 0, ["R1"], True, False, 1.5, [], {}):
        assert build(desig=bad) == ([None], {key: 1}), bad
        assert pair(str(bad), bad) == (0, 1, 1, 1, 0), bad
    assert pair("R1", 123) == (0, 1, 1, 1, 0)

    # 计数单位是被消费的 PCB COMPONENT 记录（与
    # QF/QE 同读点），但 PCB 门与原理图侧不同：
    # 同 id 重复 COMPONENT 在 components 字典中后写
    # 覆盖、塌缩为一条，只消费一次计 1（原理图侧
    # 逐个计 2）；Round QV 起空 body 为墓碑跳过、
    # 不消费不计数；孤儿 parent 无元件消费零计数；
    # 属性字典后写覆盖决定消费值——畸形被合法覆盖
    # 不计数，合法被畸形覆盖计 1，两畸形只消费
    # 最后一条计 1；body attrs 里的 Designator 从不
    # 读取（与 DeviceName 的 body 回退不同），合法/
    # 畸形均不消费不计数。
    dup = [rec("COMPONENT", "pcb1", {"x": 5, "y": 5})]
    assert build(desig=123, extra=dup) == ([None], {key: 1})
    assert build(extra=dup) == (["R1"], {})
    assert build(desig=123, comp_body={}) == ([], {})
    assert build(desig=123, parent="ghost") == ([None], {})
    early_bad = [rec("ATTR", "pa0", {"parentId": "pcb1",
                                     "key": "Designator", "value": 123})]
    assert build(desig="R1", pre=early_bad) == (["R1"], {})
    early_legal = [rec("ATTR", "pa0", {"parentId": "pcb1",
                                       "key": "Designator",
                                       "value": "R1"})]
    assert build(desig=123, pre=early_legal) == ([None], {key: 1})
    assert build(desig=0, pre=early_bad) == ([None], {key: 1})
    assert build(marker="missing",
                 comp_body={"x": 0, "y": 0,
                            "attrs": {"Designator": "R9"}}) == ([None], {})
    assert build(comp_body={"x": 0, "y": 0,
                            "attrs": {"Designator": 123}}) == (["R1"], {})

    # 同记录其余门决定值是否在场/元件是否实例化：
    # key 畸形（PS）、parentId 畸形（QD）时值不存入，
    # 合法空 parentId 被真值门挡下，本站均未设不另
    # 计数；空 id 元件被 QA 丢弃不消费不计数，畸形
    # id 只计 QA 键；head 空回退 body id 取到合法
    # id 照常消费，body id 畸形只计 QA 键后丢弃。
    # 各计数互不吞没、本站不双计。
    assert build(desig=123, desig_key=123) == \
        ([None], {"malformed_check2_pcb_attr_key_inputs": 1})
    assert build(desig=123, parent=123) == \
        ([None], {"malformed_check2_pcb_attr_parent_id_inputs": 1})
    assert build(desig=123, parent="") == ([None], {})
    assert build(desig=123, comp_id="") == ([], {})
    assert build(desig=123, comp_id=123) == \
        ([], {"malformed_check2_pcb_component_id_inputs": 1})
    assert build(desig=123, comp_id="",
                 comp_body={"id": "pcb1", "x": 0, "y": 0}) == \
        ([None], {key: 1})
    assert build(desig=123, comp_id="",
                 comp_body={"id": 123}) == \
        ([], {"malformed_check2_pcb_component_id_inputs": 1})

    # 真实 fixture：2 个 PCB 元件，6 条 Designator
    # ATTR 中仅 2 条 parent 为实例化元件（D1/R1 合法
    # 字符串），其余 4 条是模板默认 R?/LED?/U?/?、
    # parent 为空串被真值门挡下从不存入。被消费
    # 合法 2 条改 123 -> 计数 2、配对 2 -> 0、两侧
    # unmatched 5 原理图 / 2 PCB；与 None/"" 变异除
    # 计数外逐字相同。全部 6 条改 123 仍只计 2
    # （模板默认 parent 空串永不存入，与原理图侧
    # 全改计 4 不同），钉住按消费而非按 ATTR 记录
    # 计数。
    lines = PCB.read_text(encoding="utf-8").splitlines()
    consumed = set()
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "COMPONENT" and head.get("id"):
            consumed.add(head.get("id"))
    assert len(consumed) == 2, consumed

    def mutate(value, scope):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Designator" \
                    and (scope == "all"
                         or (body.get("parentId") in consumed
                             and isinstance(body.get("value"), str))):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(123, "legal-consumed")
    assert hits == 2, hits
    dirty_pcb = _write_tmp(dirty_lines, ".epcb2")
    dirty = check_pin_mapping(SCHEMATIC, dirty_pcb, references=[])
    assert dirty["coverage"][key] == 2, dirty["coverage"]
    assert sch_key not in dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 0
    assert len(dirty["unmatched_schematic"]) == 5
    assert len(dirty["unmatched_pcb"]) == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, ""):
        result = check_pin_mapping(
            SCHEMATIC,
            _write_tmp(mutate(unset, "legal-consumed")[0], ".epcb2"),
            references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    all_lines, all_hits = mutate(123, "all")
    assert all_hits == 6, all_hits
    all_dirty = check_pin_mapping(
        SCHEMATIC, _write_tmp(all_lines, ".epcb2"), references=[])
    assert all_dirty["coverage"][key] == 2, all_dirty["coverage"]
    assert all_dirty["coverage"]["physical_components_matched"] == 0

    # 同一畸形 PCB 文件同时作两参数：原理图加载器
    # 无 partId 门下实例化 0 个元件，只计 PCB 侧 2、
    # 原理图侧键不出现。cli check2 直通 coverage：
    # 干净无键，畸形只带本站键计数 2。
    same = check_pin_mapping(dirty_pcb, dirty_pcb, references=[])
    assert same["coverage"][key] == 2, same["coverage"]
    assert sch_key not in same["coverage"]
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(SCHEMATIC), str(dirty_pcb))["coverage"]
    assert dirty_cli[key] == 2, dirty_cli
    assert sch_key not in dirty_cli


def test_malformed_check2_global_net_name_counted_not_guessed():
    # Round QH: 原理图网络标号 Global Net Name 属性值
    # 只认字符串（沿 _as_text strip、空串/纯空白 ->
    # None，合法字符串除既有 strip 外逐字保留）；缺失/
    # None/""/纯空白未设不计数；在场非字符串（含
    # 0/False/[] 与此前被 _as_text 静默吞为 None 的
    # bool）逐被消费的实例化元件计数并回退 None 无
    # 标号：被标线段因标号集为空而不入 wire_net、
    # 其下引脚 net 为 None，不猜网名、无回退链。
    key = "malformed_check2_global_net_name_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    comp_body = {"x": 0, "y": 0, "partId": "P1",
                 "rotation": 0, "isMirror": False}

    def build(value, marker="set", parent="c1", net_key="Global Net Name",
              comp_id="c1", body=None, extra=(), pre=()):
        lines = [
            rec("COMPONENT", comp_id,
                comp_body if body is None else body),
            rec("PIN", "p1", {"x": 0, "y": 0, "partId": "P1",
                              "rotation": 0}),
            rec("ATTR", "pn1", {"parentId": "p1",
                                "key": "Pin Number", "value": "1"}),
            rec("LINE", "l1", {"startX": -10, "startY": 0,
                               "endX": 10, "endY": 0}),
        ]
        lines += list(pre)
        if marker == "set":
            lines.append(rec("ATTR", "a1", {"parentId": parent,
                                            "key": net_key,
                                            "value": value}))
        lines += list(extra)
        stats = {}
        comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
        return [[pin.net for pin in c.pins] for c in comps], stats

    # 合法字符串：除既有 strip 外逐字保留，原行为
    # 逐字节不变（非法字面 "123"/"None" 是普通网名）。
    assert build("GND") == ([["GND"]], {})
    assert build(" GND ") == ([["GND"]], {})
    assert build(" vcc ") == ([["vcc"]], {})
    assert build("123") == ([["123"]], {})
    assert build("None") == ([["None"]], {})

    # 缺失/显式 None/""/纯空白同为未设，不计数、无
    # 标号（本就被 _as_text 统一为 None）。
    assert build(None, marker="missing") == ([[None]], {})
    for unset in (None, "", "   "):
        assert build(unset) == ([[None]], {}), unset

    # 在场畸形：真/假均计数 1、回退 None 无标号，被
    # 标线段无网、引脚 net 为 None（此前 123/0/
    # ["GND"]/1.5/[]/{} 经 str() 变字面网名被线段与
    # 引脚采用，True/False 被静默吞为无标号且无披露）。
    for bad in (123, 0, ["GND"], True, False, 1.5, [], {}):
        assert build(bad) == ([[None]], {key: 1}), bad

    # 同一线段上另有合法标号时：畸形标号不再参与
    # 标号集，线段取唯一合法网名（此前伪造字面量
    # 与合法标号并存成多标号 -> 线段无网，畸形可
    # 遮蔽真实网身份）；两合法标号仍不猜（无网）。
    other = [
        rec("COMPONENT", "c2", dict(comp_body, x=5, partId="P2")),
        rec("ATTR", "a2", {"parentId": "c2",
                           "key": "Global Net Name", "value": "VCC"}),
    ]
    assert build(123, extra=other) == ([["VCC"], []], {key: 1})
    assert build("GND", extra=other) == ([[None], []], {})

    # 计数单位是被消费的实例化元件（net-label pass
    # 逐元件读一次）：孤儿 parent 零消费；被 x/y/
    # partId 门挡下的元件未实例化零消费；同 id 重复
    # 元件各自实例化、逐个消费逐个计数。
    assert build(123, parent="ghost") == ([[None]], {})
    for bad_body, want in (
            ({"x": 0, "partId": "P1"},
             {"malformed_check2_component_coordinate_inputs": 1}),
            ({"y": 0, "partId": "P1"},
             {"malformed_check2_component_coordinate_inputs": 1}),
            ({"x": 0, "y": 0}, {}),
            ({"x": 0, "y": 0, "partId": ""}, {})):
        assert build(123, body=bad_body) == ([], want), bad_body
    # Round QR: 元件 partId 0 现按读点计数一次（仍不实例化）。
    assert build(123, body={"x": 0, "y": 0, "partId": 0}) == \
        ([], {"malformed_check2_component_part_id_inputs": 1})
    dup = [rec("COMPONENT", "c1", comp_body)]
    assert build(123, extra=dup) == ([[None], [None]], {key: 2})
    assert build("GND", extra=dup) == ([["GND"], ["GND"]], {})

    # 属性字典后写覆盖决定消费值：畸形被合法覆盖
    # 不计数且取合法网名，合法被畸形覆盖计 1 且
    # 无网名，两畸形只消费最后一条计 1。
    bad_attr = [rec("ATTR", "a0", {"parentId": "c1",
                                   "key": "Global Net Name",
                                   "value": 123})]
    good_attr = [rec("ATTR", "a0", {"parentId": "c1",
                                    "key": "Global Net Name",
                                    "value": "VCC"})]
    assert build("GND", pre=bad_attr) == ([["GND"]], {})
    assert build(123, pre=good_attr) == ([[None]], {key: 1})
    assert build(0, pre=bad_attr) == ([[None]], {key: 1})

    # 同记录其余门决定值是否在场：key 畸形（PR）
    # /parentId 畸形（QC）/value 为 None 时值不存入，
    # 本站即未设不另计数；合法空 parentId 被真值门
    # 挡下；元件 id 畸形（QB 回退 ""）时属性字典
    # 无 "" 键，同样未设。各计数互不吞没。
    assert build(123, net_key=123) == \
        ([[None]], {"malformed_check2_attr_key_inputs": 1})
    assert build(123, parent=123) == \
        ([[None]], {"malformed_check2_attr_parent_id_inputs": 1})
    assert build(123, parent="") == ([[None]], {})
    assert build(123, comp_id=123) == \
        ([[None]], {"malformed_check2_component_id_inputs": 1})

    # 真实 fixture：6 条 COMPONENT 记录（其中 7a69... 一条
    # body 空、被 x/y/partId 门挡下）实例化 5 个元件，
    # 4 条 Global Net Name ATTR 中仅 2 条 parent 为实例化
    # 元件（d28a/f9dd 合法字符串 VCC/GND），另 2 条 parent
    # 为 PART id pid8a0e77bacb214e 非元件 id（孤儿）。
    # 被消费 2 条改 123 -> 计数 2，与 None/"" 变异
    # 除计数外逐字相同；全部 4 条改 123 仍只计 2
    # （孤儿不消费），钉住按消费而非按 ATTR 记录
    # 计数。同一畸形文件同时作两参数时 PCB 加载器
    # 不读此属性，只有原理图侧计 2。cli check2 直通
    # coverage：干净无键，畸形带本站键 2。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()
    component_ids = set()
    for line in lines:
        head, body = _split_line(line)
        if head.get("type") == "COMPONENT" and head.get("id"):
            component_ids.add(head.get("id"))
    assert len(component_ids) == 6, component_ids

    def mutate(value, scope):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Global Net Name" \
                    and (scope == "all"
                         or (body.get("parentId") in component_ids
                             and isinstance(body.get("value"), str))):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(123, "legal-consumed")
    assert hits == 2, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 2, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, ""):
        result = check_pin_mapping(
            _write_tmp(mutate(unset, "legal-consumed")[0], ".esch2"),
            PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    all_lines, all_hits = mutate(123, "all")
    assert all_hits == 4, all_hits
    all_dirty = check_pin_mapping(
        _write_tmp(all_lines, ".esch2"), PCB, references=[])
    assert all_dirty["coverage"][key] == 2, all_dirty["coverage"]
    assert normalized(all_dirty) == normalized(dirty)

    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 2, same["coverage"]

    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 2, dirty_cli


def test_malformed_check2_symbol_model_counted_not_guessed():
    # Round QI: 原理图 Symbol 型号属性值（key=="Symbol"
    # 且 partId 在场）只认字符串（沿 _as_text strip、
    # 空串/纯空白 -> None，合法字符串除既有 strip 外
    # 逐字保留）；value 缺失/None/""/纯空白未设不
    # 计数、不存入、不清先前合法条目；在场非字符串
    # （含 0/False/[] 与此前被 _as_text 静默吞为不
    # 存入的 bool）逐进入分支的 ATTR 记录计数并回退
    # None 不存入，不猜型号：解析落到回退链其余环节
    # （symbol_models 另一合法条目或
    # _component_model(partId)）。
    key = "malformed_check2_symbol_model_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    comp = rec("COMPONENT", "c1",
               {"x": 0, "y": 0, "partId": "PART.1",
                "rotation": 0, "isMirror": False})

    def sym(value, part="PART.1", parent="", sym_key="Symbol",
            marker="set"):
        body = {"parentId": parent, "key": sym_key, "partId": part}
        if marker != "missing":
            body["value"] = value
        if marker == "no_part":
            del body["partId"]
        elif marker == "no_parent":
            del body["parentId"]
        return rec("ATTR", "a1", body)

    def build(records):
        stats = {}
        comps = _load_schematic(
            _write_tmp([comp] + list(records), ".esch2"), stats)
        return [c.model for c in comps], stats

    # 合法字符串：除既有 strip 外逐字保留（"123"/
    # "None" 是普通型号），原行为逐字节不变。
    assert build([sym("MODEL")]) == (["MODEL"], {})
    assert build([sym(" MODEL ")]) == (["MODEL"], {})
    assert build([sym("123")]) == (["123"], {})
    assert build([sym("None")]) == (["None"], {})

    # 未设：value 缺失/显式 None/""/纯空白同归不
    # 存入，型号落 _component_model 回退 "PART"，
    # 不计数（本站不受 parent 门控、只存真值结果）。
    assert build([sym(None, marker="missing")]) == (["PART"], {})
    for unset in (None, "", "   "):
        assert build([sym(unset)]) == (["PART"], {}), unset

    # 在场畸形：真/假均计数 1、不存入、落回退
    # "PART"（此前 123/["X"]/0/[]/1.5/{} 经 str()
    # 变字面型号被采用，True/False 被静默吞掉）。
    for bad in (123, ["X"], 0, [], True, False, 1.5, {}):
        assert build([sym(bad)]) == (["PART"], {key: 1}), bad

    # 覆盖语义与未设同形：畸形在合法之后保留合法
    # 条目（此前伪造字面量覆盖之），合法在畸形之后
    # 照常存入，未设在合法之后同样保留；两条畸形
    # 记录逐条计数（按记录而非按条目）。
    assert build([sym("MODEL"), sym(123)]) == (["MODEL"], {key: 1})
    assert build([sym(123), sym("MODEL")]) == (["MODEL"], {key: 1})
    assert build([sym("MODEL"), sym("")]) == (["MODEL"], {})
    assert build([sym(123), sym(0)]) == (["PART"], {key: 2})
    assert build([sym(123), sym(123)]) == (["PART"], {key: 2})

    # by-doc 桶同口径：畸形条目拆解后查表落空、
    # 走 symbol_models/_component_model 回退；同 doc
    # 合法条目不被后写畸形清除；两字典同写只计
    # 一次，无 doc uuid 只写一字典也计一次。
    doc = rec("DOCHEAD", "d1", {"uuid": "u1"})
    lookup = rec("ATTR", "a2", {"parentId": "c1", "key": "Symbol",
                                "value": "u1"})
    assert build([doc, sym(123), lookup]) == (["PART"], {key: 1})
    assert build([sym("MODEL"), doc, sym(123), lookup]) == \
        (["MODEL"], {key: 1})
    assert build([doc, sym("MODEL"), sym(123), lookup]) == \
        (["MODEL"], {key: 1})
    assert build([doc, sym("BYDOC"), lookup]) == (["BYDOC"], {})

    # 计数单位是进入分支的 ATTR 记录（PR/QC 先例，
    # 本站在记录时读值）：条目从未被查（孤儿 partId、
    # doc uuid 无人引用）照常计数。
    assert build([sym(123, part="OTHER.1")]) == (["PART"], {key: 1})
    assert build([doc, sym(123, part="OTHER.1"),
                  rec("DOCHEAD", "d2", {"uuid": "u2"})]) == \
        (["PART"], {key: 1})

    # 分支门：partId 缺失/None 时不进入、值不读不
    # 计数（元件侧 Symbol 查表键记录即此形）；partId
    # 畸形非 None 照常进入，Round QR 后 partId 读点
    # 逐记录计数（0/False/[] 计数；合法空串不计数）
    # 并回退未设，value 独立判定照常计数。
    assert build([sym(123, marker="no_part")]) == (["PART"], {})
    assert build([sym(123, part=None)]) == (["PART"], {})
    pkey = "malformed_check2_attr_symbol_part_id_inputs"
    for bad_part in (0, False, []):
        assert build([sym(123, part=bad_part)]) == \
            (["PART"], {key: 1, pkey: 1}), bad_part
        assert build([sym("MODEL", part=bad_part)]) == \
            (["PART"], {pkey: 1}), bad_part
    assert build([sym(123, part="")]) == (["PART"], {key: 1})
    assert build([sym("MODEL", part="")]) == (["PART"], {})

    # parent 不门控本站：缺失/空/畸形 parent 照常
    # 计数存入（畸形 parent 另计 QC）；原始值另存
    # attrs[parent]["Symbol"] 作 QE 查表键，parent 为
    # 实例化元件时两站各计一次、互不吞没。key 畸形
    # （PR）时不等于 "Symbol"，本站不计数。
    assert build([sym(123, marker="no_parent")]) == (["PART"], {key: 1})
    assert build([sym(123, parent=123)]) == \
        (["PART"], {key: 1,
                    "malformed_check2_attr_parent_id_inputs": 1})
    assert build([sym(123, parent="c1")]) == \
        (["PART"], {key: 1,
                    "malformed_check2_symbol_lookup_inputs": 1})
    assert build([sym(123, sym_key=123)]) == \
        (["PART"], {"malformed_check2_attr_key_inputs": 1})
    assert build([sym(123, sym_key="Other")]) == (["PART"], {})

    # 真实 fixture：10 条 Symbol ATTR 中 5 条带 partId
    # （型号记录，合法字符串）、5 条为元件侧查表键
    # 记录（无 partId）。5 条型号记录改 123 -> 计数
    # 5，R1/D1 型号经 _component_model 回退不变、
    # matched 仍 2，与 None/"" 变异除计数外逐字
    # 相同；全部 10 条改 123 仍只计本站 5，另 5 条
    # 查表键畸形计 QE 键。同一畸形文件同时作两参数
    # 时 PCB 加载器不读此分支，只计原理图侧 5。cli
    # check2 直通 coverage：干净无键，畸形带本站键 5。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()

    def mutate(value, scope):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Symbol" \
                    and (scope == "all" or body.get("partId") is not None):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(123, "model")
    assert hits == 5, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 5, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, ""):
        result = check_pin_mapping(
            _write_tmp(mutate(unset, "model")[0], ".esch2"),
            PCB, references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    all_lines, all_hits = mutate(123, "all")
    assert all_hits == 10, all_hits
    all_dirty = check_pin_mapping(
        _write_tmp(all_lines, ".esch2"), PCB, references=[])
    assert all_dirty["coverage"][key] == 5, all_dirty["coverage"]
    assert all_dirty["coverage"][
        "malformed_check2_symbol_lookup_inputs"] == 5

    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 5, same["coverage"]

    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 5, dirty_cli


def test_malformed_check2_pin_number_counted_not_guessed():
    # Round QJ: 原理图 Pin Number 属性值在引脚构造遍
    # 只认字符串（沿 _as_text strip、空串/纯空白 ->
    # None，合法字符串除既有 strip 外逐字保留）；值
    # 取 pin_attrs[(partId, pin_id)] 桶、无桶才回退
    # attrs[pin_id]（桶在场整桶优先遮蔽 attrs）；键
    # 缺失/显式 None/""/纯空白未设不计数；在场非
    # 字符串（含 0/False/[] 与此前被 _as_text 静默
    # 吞为无编号的 bool）逐原始 PIN 构造读点计数并
    # 回退 None 无编号，不猜编号。
    key = "malformed_check2_pin_number_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    comp = rec("COMPONENT", "c1",
               {"x": 0, "y": 0, "partId": "PART.1",
                "rotation": 0, "isMirror": False})
    comp2 = rec("COMPONENT", "c2",
                {"x": 10, "y": 0, "partId": "PART.1",
                 "rotation": 0, "isMirror": False})
    pin = rec("PIN", "p1", {"x": 0, "y": 0, "partId": "PART.1"})

    def attr(attr_key, value, parent="p1", part="PART.1",
             marker="set"):
        body = {"parentId": parent, "key": attr_key}
        if marker != "no_part":
            body["partId"] = part
        if marker != "missing":
            body["value"] = value
        if marker == "no_parent":
            del body["parentId"]
        return rec("ATTR", "a1", body)

    def num(value, **kw):
        return attr("Pin Number", value, **kw)

    def build(records, comps=(comp,), pins=(pin,)):
        stats = {}
        loaded = _load_schematic(
            _write_tmp(list(comps) + list(pins) + list(records),
                       ".esch2"), stats)
        return ([[(p.number, p.name) for p in c.pins]
                 for c in loaded], stats)

    # 合法字符串：除既有 strip 外逐字保留（"0"/"None"
    # 是普通编号），原行为逐字节不变。
    assert build([num("2")]) == ([[("2", None)]], {})
    assert build([num(" 2 ")]) == ([[("2", None)]], {})
    assert build([num("0")]) == ([[("0", None)]], {})
    assert build([num("None")]) == ([[("None", None)]], {})

    # 未设（pin_attrs 桶内）：无 ATTR、value 缺失/显式
    # None/""/纯空白同归无编号不计数（ATTR 分支原样
    # 存入、连 None 也建桶）。
    assert build([]) == ([[(None, None)]], {})
    assert build([num(None, marker="missing")]) == \
        ([[(None, None)]], {})
    for unset in (None, "", "   "):
        assert build([num(unset)]) == ([[(None, None)]], {}), unset

    # 在场畸形（pin_attrs 桶内）：真/假均计数 1、无
    # 编号（此前 2/["2"]/0/[]/1.5/{} 经 str() 变字面
    # 编号参与焊盘/参照 join，True/False 被静默吞掉）。
    for bad in (2, ["2"], 0, [], True, False, 1.5, {}):
        assert build([num(bad)]) == ([[(None, None)]], {key: 1}), bad

    # attrs 回退来源（ATTR 无 partId、不建桶）：合法/
    # 未设/畸形同口径（attrs 不存 None、存 "" 与假值
    # 畸形原样）。
    assert build([num("7", marker="no_part")]) == \
        ([[("7", None)]], {})
    for unset in (None, "", "   "):
        assert build([num(unset, marker="no_part")]) == \
            ([[(None, None)]], {}), unset
    assert build([num(None, marker="missing")]) == \
        ([[(None, None)]], {})
    for bad in (7, 0, [], False, True):
        assert build([num(bad, marker="no_part")]) == \
            ([[(None, None)]], {key: 1}), bad

    # 来源选择：桶在场整桶优先、attrs 被遮蔽——桶内
    # 只有 Pin Name 时 attrs 合法编号亦被遮蔽为未设；
    # 桶内畸形/None 遮蔽 attrs 合法（不回退另一来源）；
    # 桶内合法遮蔽 attrs 畸形（畸形不计数）；桶内未设
    # 遮蔽 attrs 畸形同样不计数。
    assert build([attr("Pin Name", "A"),
                  num("7", marker="no_part")]) == \
        ([[(None, "A")]], {})
    assert build([attr("Pin Name", "A"),
                  num(7, marker="no_part")]) == \
        ([[(None, "A")]], {})
    assert build([num(2), num("7", marker="no_part")]) == \
        ([[(None, None)]], {key: 1})
    assert build([num(None), num("7", marker="no_part")]) == \
        ([[(None, None)]], {})
    assert build([num(None, marker="missing"),
                  num("7", marker="no_part")]) == \
        ([[(None, None)]], {})
    assert build([num("2"), num(7, marker="no_part")]) == \
        ([[("2", None)]], {})

    # 覆盖语义：只判被选来源最终值——畸形被后写合法
    # 覆盖不计数，合法被后写畸形覆盖计数 1，两条畸形
    # 只剩最终值计 1（读点在 ATTR 摄入之后，与 QI
    # 逐记录计数不同）；合法被后写 None/"" 覆盖为
    # 未设不计数。
    assert build([num(3), num("2")]) == ([[("2", None)]], {})
    assert build([num("2"), num(3)]) == \
        ([[(None, None)]], {key: 1})
    assert build([num(2), num(0)]) == ([[(None, None)]], {key: 1})
    assert build([num("2"), num(None)]) == ([[(None, None)]], {})
    assert build([num("2"), num("")]) == ([[(None, None)]], {})

    # 计数单位是原始 PIN 构造读点：同 partId 两实例
    # 拷贝引脚不重计；无元件实例化的孤儿 partId 引脚
    # 照常计数；重复 PIN 记录逐条构造逐条计数。
    assert build([num(2)], comps=(comp, comp2)) == \
        ([[(None, None)], [(None, None)]], {key: 1})
    assert build([num(2)], comps=()) == ([], {key: 1})
    assert build([num(2)], pins=(pin, pin)) == \
        ([[(None, None), (None, None)]], {key: 2})

    # PIN 门：无 x/y、partId 缺失/假值时不构造、值
    # 不读不计数；partId 真值畸形 123 的 str() 键强制
    # 转换延后（PIN/ATTR/COMPONENT 同经 str() 仍命中
    # 桶与实例化），value 独立判定照常计数；ATTR
    # partId 123 桶键不命中时同记录双写的 attrs 副本
    # 被消费，畸形照常计数、合法照常采用。
    # Round QU: 无 x/y 的非空 PIN 坐标计数披露。
    assert build([num(2)],
                 pins=(rec("PIN", "p1", {"partId": "PART.1"}),)) == \
        ([[]], {"malformed_check2_pin_coordinate_inputs": 1})
    assert build([num(2)],
                 pins=(rec("PIN", "p1", {"x": 0, "y": 0}),)) == \
        ([[]], {})
    part_key = "malformed_check2_attr_pin_part_id_inputs"
    pin_key = "malformed_check2_pin_part_id_inputs"
    comp_key = "malformed_check2_component_part_id_inputs"
    for bad_part in (0, False, []):
        assert build([num(2, part=bad_part)],
                     pins=(rec("PIN", "p1",
                               {"x": 0, "y": 0,
                                "partId": bad_part}),)) == \
            ([[]], {part_key: 1, pin_key: 1}), bad_part
    assert build([num(2, part="")],
                 pins=(rec("PIN", "p1",
                           {"x": 0, "y": 0, "partId": ""}),)) == \
        ([[]], {})
    pin123 = rec("PIN", "p1", {"x": 0, "y": 0, "partId": 123})
    comp123 = rec("COMPONENT", "c1",
                  {"x": 0, "y": 0, "partId": 123,
                   "rotation": 0, "isMirror": False})
    # Round QR: 三处 partId 畸形均计数且回退未设（不实例化/
    # 不建引脚/不建桶），无引脚读编号故 pin_number 不计数。
    assert build([num(2, part=123)], comps=(comp123,),
                 pins=(pin123,)) == \
        ([], {part_key: 1, pin_key: 1, comp_key: 1})
    assert build([num(2, part="123")], comps=(comp123,),
                 pins=(pin123,)) == \
        ([], {pin_key: 1, comp_key: 1})
    assert build([num(2, part=123)]) == \
        ([[(None, None)]], {key: 1, part_key: 1})
    assert build([num("7", part=123)]) == \
        ([[("7", None)]], {part_key: 1})

    # key/parent 门：key 畸形（PR）不等于 Pin Number
    # 不计数；parent 畸形（QC）/缺失时两来源都不存入
    # 不计数；parent "" 只进 pin_attrs 空 parent 桶，
    # 非空 id 引脚不消费不计数、空 id 引脚消费计数
    # （QB 活桶）。
    assert build([attr(123, 2)]) == \
        ([[(None, None)]],
         {"malformed_check2_attr_key_inputs": 1})
    assert build([num(2, parent=123)]) == \
        ([[(None, None)]],
         {"malformed_check2_attr_parent_id_inputs": 1})
    assert build([num(2, marker="no_parent")]) == \
        ([[(None, None)]], {})
    assert build([num(2, parent="")]) == ([[(None, None)]], {})
    empty_pin = rec("PIN", "", {"x": 0, "y": 0, "partId": "PART.1"})
    assert build([num(2, parent="")], pins=(empty_pin,)) == \
        ([[(None, None)]], {key: 1})
    assert build([num("2", parent="")], pins=(empty_pin,)) == \
        ([[("2", None)]], {})

    # 真实 fixture：6 条 Pin Number ATTR（全带 partId、
    # 合法字符串）对应 6 条原始 PIN；pid 部件被 3 个
    # 元件实例化、引脚拷贝共 10 份。6 条全改 int 2 ->
    # 计数 6（按原始 PIN、非实例拷贝 10），编号拆除
    # 为无编号，matched 仍 2，与 None/"" 变异除计数外
    # 逐字相同；改 ["2"] 同口径。同一畸形文件同时作
    # 两参数时 PCB 加载器不读此值，只计原理图侧 6。
    # cli check2 直通 coverage：干净无键，畸形带键 6。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()

    def mutate(value):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Pin Number":
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(2)
    assert hits == 6, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 6, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, "", ["2"]):
        result = check_pin_mapping(
            _write_tmp(mutate(unset)[0], ".esch2"),
            PCB, references=[])
        if isinstance(unset, list):
            assert result["coverage"][key] == 6, result["coverage"]
        else:
            assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 6, same["coverage"]

    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 6, dirty_cli


def test_malformed_check2_pin_name_counted_not_guessed():
    # Round QK: 原理图 Pin Name 属性值在引脚构造遍
    # 只认字符串（沿 _as_text strip、空串/纯空白 ->
    # None，合法字符串除既有 strip 外逐字保留）；值
    # 与 Pin Number 同取 pin_attrs[(partId, pin_id)]
    # 桶、无桶才回退 attrs[pin_id]（桶在场整桶优先
    # 遮蔽 attrs）；键缺失/显式 None/""/纯空白未设
    # 不计数；在场非字符串（含 0/False/[] 与此前被
    # _as_text 静默吞为无名称的 bool）逐原始 PIN
    # 构造读点计数并回退 None 无名称，不猜名称：
    # 功能不一致判定跳过、极性角色落参照期望名称
    # （静默化方向）。
    key = "malformed_check2_pin_name_inputs"

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    comp = rec("COMPONENT", "c1",
               {"x": 0, "y": 0, "partId": "PART.1",
                "rotation": 0, "isMirror": False})
    comp2 = rec("COMPONENT", "c2",
                {"x": 10, "y": 0, "partId": "PART.1",
                 "rotation": 0, "isMirror": False})
    pin = rec("PIN", "p1", {"x": 0, "y": 0, "partId": "PART.1"})

    def attr(attr_key, value, parent="p1", part="PART.1",
             marker="set"):
        body = {"parentId": parent, "key": attr_key}
        if marker != "no_part":
            body["partId"] = part
        if marker != "missing":
            body["value"] = value
        if marker == "no_parent":
            del body["parentId"]
        return rec("ATTR", "a1", body)

    def name(value, **kw):
        return attr("Pin Name", value, **kw)

    def build(records, comps=(comp,), pins=(pin,)):
        stats = {}
        loaded = _load_schematic(
            _write_tmp(list(comps) + list(pins) + list(records),
                       ".esch2"), stats)
        return ([[(p.number, p.name) for p in c.pins]
                 for c in loaded], stats)

    # 合法字符串：除既有 strip 外逐字保留（"0"/"None"
    # 是普通名称），原行为逐字节不变。
    assert build([name("A")]) == ([[(None, "A")]], {})
    assert build([name(" A ")]) == ([[(None, "A")]], {})
    assert build([name("0")]) == ([[(None, "0")]], {})
    assert build([name("None")]) == ([[(None, "None")]], {})

    # 未设（pin_attrs 桶内）：无 ATTR、value 缺失/显式
    # None/""/纯空白同归无名称不计数（ATTR 分支原样
    # 存入、连 None 也建桶）。
    assert build([]) == ([[(None, None)]], {})
    assert build([name(None, marker="missing")]) == \
        ([[(None, None)]], {})
    for unset in (None, "", "   "):
        assert build([name(unset)]) == ([[(None, None)]], {}), unset

    # 在场畸形（pin_attrs 桶内）：真/假均计数 1、无
    # 名称（此前 2/["A"]/0/[]/1.5/{} 经 str() 变字面
    # 名称参与功能/极性匹配，True/False 被静默吞掉）。
    for bad in (2, ["A"], 0, [], True, False, 1.5, {}):
        assert build([name(bad)]) == ([[(None, None)]], {key: 1}), bad

    # attrs 回退来源（ATTR 无 partId、不建桶）：合法/
    # 未设/畸形同口径（attrs 不存 None、存 "" 与假值
    # 畸形原样）。
    assert build([name("B", marker="no_part")]) == \
        ([[(None, "B")]], {})
    for unset in (None, "", "   "):
        assert build([name(unset, marker="no_part")]) == \
            ([[(None, None)]], {}), unset
    for bad in (7, 0, [], False, True):
        assert build([name(bad, marker="no_part")]) == \
            ([[(None, None)]], {key: 1}), bad

    # 来源选择：桶在场整桶优先、attrs 被遮蔽——桶内
    # 只有 Pin Number 时 attrs 合法/畸形名称均被遮蔽
    # 为未设；桶内畸形/None/缺失遮蔽 attrs 合法（不
    # 回退另一来源）；桶内合法遮蔽 attrs 畸形（畸形
    # 不计数）。
    assert build([attr("Pin Number", "1"),
                  name("B", marker="no_part")]) == \
        ([[("1", None)]], {})
    assert build([attr("Pin Number", "1"),
                  name(7, marker="no_part")]) == \
        ([[("1", None)]], {})
    assert build([name(2), name("B", marker="no_part")]) == \
        ([[(None, None)]], {key: 1})
    assert build([name(None), name("B", marker="no_part")]) == \
        ([[(None, None)]], {})
    assert build([name(None, marker="missing"),
                  name("B", marker="no_part")]) == \
        ([[(None, None)]], {})
    assert build([name("A"), name(7, marker="no_part")]) == \
        ([[(None, "A")]], {})

    # 覆盖语义：只判被选来源最终值——畸形被后写合法
    # 覆盖不计数，合法被后写畸形覆盖计数 1，两条畸形
    # 只剩最终值计 1（读点在 ATTR 摄入之后）；合法被
    # 后写 None/"" 覆盖为未设不计数。
    assert build([name(3), name("A")]) == ([[(None, "A")]], {})
    assert build([name("A"), name(3)]) == \
        ([[(None, None)]], {key: 1})
    assert build([name(2), name(0)]) == ([[(None, None)]], {key: 1})
    assert build([name("A"), name(None)]) == ([[(None, None)]], {})
    assert build([name("A"), name("")]) == ([[(None, None)]], {})

    # 与编号独立判定：编号未设时畸形名称照常计数；
    # 编号畸形（QJ 键）时名称照常读、照常计数，两键
    # 各 1；编号合法时畸形名称计数、编号保留。无编号
    # 引脚不进功能/极性匹配，计数仍按构造读点。
    assert build([name(2)]) == ([[(None, None)]], {key: 1})
    assert build([attr("Pin Number", 9), name(2)]) == \
        ([[(None, None)]],
         {key: 1, "malformed_check2_pin_number_inputs": 1})
    assert build([attr("Pin Number", "1"), name(2)]) == \
        ([[("1", None)]], {key: 1})

    # 计数单位是原始 PIN 构造读点（QJ 先例）：同
    # partId 两实例拷贝引脚不重计；无元件实例化的
    # 孤儿 partId 引脚照常计数；重复 PIN 记录逐条
    # 构造逐条计数。
    assert build([name(2)], comps=(comp, comp2)) == \
        ([[(None, None)], [(None, None)]], {key: 1})
    assert build([name(2)], comps=()) == ([], {key: 1})
    assert build([name(2)], pins=(pin, pin)) == \
        ([[(None, None), (None, None)]], {key: 2})

    # PIN 门：无 x/y、partId 缺失/假值时不构造、值
    # 不读不计数；partId 真值畸形 123 的 str() 键强制
    # 转换延后（PIN/ATTR/COMPONENT 同经 str() 仍命中
    # 桶与实例化），value 独立判定照常计数；ATTR
    # partId 123 桶键不命中时同记录双写的 attrs 副本
    # 被消费，畸形照常计数、合法照常采用。
    assert build([name(2)],
                 pins=(rec("PIN", "p1", {"partId": "PART.1"}),)) == \
        ([[]], {"malformed_check2_pin_coordinate_inputs": 1})
    assert build([name(2)],
                 pins=(rec("PIN", "p1", {"x": 0, "y": 0}),)) == \
        ([[]], {})
    part_key = "malformed_check2_attr_pin_part_id_inputs"
    pin_key = "malformed_check2_pin_part_id_inputs"
    comp_key = "malformed_check2_component_part_id_inputs"
    for bad_part in (0, False, []):
        assert build([name(2, part=bad_part)],
                     pins=(rec("PIN", "p1",
                               {"x": 0, "y": 0,
                                "partId": bad_part}),)) == \
            ([[]], {part_key: 1, pin_key: 1}), bad_part
    assert build([name(2, part="")],
                 pins=(rec("PIN", "p1",
                           {"x": 0, "y": 0, "partId": ""}),)) == \
        ([[]], {})
    pin123 = rec("PIN", "p1", {"x": 0, "y": 0, "partId": 123})
    comp123 = rec("COMPONENT", "c1",
                  {"x": 0, "y": 0, "partId": 123,
                   "rotation": 0, "isMirror": False})
    assert build([name(2, part=123)], comps=(comp123,),
                 pins=(pin123,)) == \
        ([], {part_key: 1, pin_key: 1, comp_key: 1})
    assert build([name(2, part="123")], comps=(comp123,),
                 pins=(pin123,)) == \
        ([], {pin_key: 1, comp_key: 1})
    assert build([name(2, part=123)]) == \
        ([[(None, None)]], {key: 1, part_key: 1})
    assert build([name("B", part=123)]) == \
        ([[(None, "B")]], {part_key: 1})

    # key/parent 门：key 畸形（PR）不等于 Pin Name
    # 不计数；parent 畸形（QC）/缺失时两来源都不存入
    # 不计数；parent "" 只进 pin_attrs 空 parent 桶，
    # 非空 id 引脚不消费不计数、空 id 引脚消费计数
    # （QB 活桶）。
    assert build([attr(123, 2)]) == \
        ([[(None, None)]],
         {"malformed_check2_attr_key_inputs": 1})
    assert build([name(2, parent=123)]) == \
        ([[(None, None)]],
         {"malformed_check2_attr_parent_id_inputs": 1})
    assert build([name(2, marker="no_parent")]) == \
        ([[(None, None)]], {})
    assert build([name(2, parent="")]) == ([[(None, None)]], {})
    empty_pin = rec("PIN", "", {"x": 0, "y": 0, "partId": "PART.1"})
    assert build([name(2, parent="")], pins=(empty_pin,)) == \
        ([[(None, None)]], {key: 1})
    assert build([name("A", parent="")], pins=(empty_pin,)) == \
        ([[(None, "A")]], {})

    # 真实 fixture：6 条 Pin Name ATTR（全带 partId、
    # 合法字符串）对应 6 条原始 PIN；pid 部件被 3 个
    # 元件实例化、引脚拷贝共 10 份。6 条全改 int 2 ->
    # 计数 6（按原始 PIN、非实例拷贝 10），名称拆除
    # 为无名称，matched 仍 2，与 None/"" 变异除计数外
    # 逐字相同；改 ["A"] 同口径。同一畸形文件同时作
    # 两参数时 PCB 加载器不读此值，只计原理图侧 6。
    # cli check2 直通 coverage：干净无键，畸形带键 6。
    lines = SCHEMATIC.read_text(encoding="utf-8").splitlines()

    def mutate(value, old=None, part=None):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "ATTR" \
                    and body.get("key") == "Pin Name" \
                    and (old is None or body.get("value") == old) \
                    and (part is None or body.get("partId") == part):
                line = _join(head, dict(body, value=value))
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate(2)
    assert hits == 6, hits
    dirty_sch = _write_tmp(dirty_lines, ".esch2")
    dirty = check_pin_mapping(dirty_sch, PCB, references=[])
    assert dirty["coverage"][key] == 6, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert clean["coverage"]["physical_components_matched"] == 2
    for unset in (None, "", ["A"]):
        result = check_pin_mapping(
            _write_tmp(mutate(unset)[0], ".esch2"),
            PCB, references=[])
        if isinstance(unset, list):
            assert result["coverage"][key] == 6, result["coverage"]
        else:
            assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset

    same = check_pin_mapping(dirty_sch, dirty_sch, references=[])
    assert same["coverage"][key] == 6, same["coverage"]

    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(dirty_sch), str(PCB))["coverage"]
    assert dirty_cli[key] == 6, dirty_cli

    # 后果方向（静默化）：D1 引脚 1 名称 A 改畸形 2 /
    # ["A"] 此前经 str() 变 "2"/"['A']" 对期望 A 报
    # PIN_FUNCTION_MISMATCH，拆除后 symbol_name 为空、
    # 判定跳过、无错误发现，只带计数 1，与改 None
    # 除计数外逐字相同。
    for bad in (2, ["A"]):
        result = check_pin_mapping(
            _write_tmp(mutate(bad, old="A", part=D1_PART_ID)[0],
                       ".esch2"), PCB)
        assert result["coverage"][key] == 1, result["coverage"]
        assert _error_kinds(result) == [], result["findings"]
    unset_result = check_pin_mapping(
        _write_tmp(mutate(None, old="A", part=D1_PART_ID)[0],
                   ".esch2"), PCB)
    assert key not in unset_result["coverage"]
    assert normalized(unset_result) == normalized(result)

    # 极性角色抢占：参照角色键含字面量 "2"（anode）
    # 时，合法名称 "2" 在 D1 引脚 2（期望 K、焊盘
    # GND）报功能不一致 + 极性可疑；畸形 2 拆除后
    # 角色落参照期望 K（cathode、GND 相符），两发现
    # 均消失，只带计数 1。
    refs = [{"model": "KT-0603R", "pins": {"1": "A", "2": "K"},
             "polarity_sensitive": True,
             "polarity_roles": {"A": "anode", "K": "cathode",
                                "2": "anode"}},
            _R1_REFERENCE]
    legal = check_pin_mapping(
        _write_tmp(mutate("2", old="K", part=D1_PART_ID)[0],
                   ".esch2"), PCB, references=refs)
    assert _error_kinds(legal) == ["PIN_FUNCTION_MISMATCH",
                                   "POLARITY_NET_SUSPECT"], legal
    dismantled = check_pin_mapping(
        _write_tmp(mutate(2, old="K", part=D1_PART_ID)[0],
                   ".esch2"), PCB, references=refs)
    assert dismantled["coverage"][key] == 1, dismantled["coverage"]
    assert _error_kinds(dismantled) == [], dismantled["findings"]


def test_malformed_check2_device_name_counted_not_guessed():
    # Round QL: PCB DeviceName 属性值在逐组件构造时只认合法
    # 形态（纯字符串 strip、JSON 对象字符串或顶层 dict 的
    # 内层 name 字符串 strip）；顶层非字符串非 dict 畸形与
    # 容器内非字符串畸形均计数一次并回退 None，不再经
    # _as_text 强制成字面型号。未设（缺失/None/""/纯空白，
    # 含 body attrs 键在场 None 遮蔽 attrs 回退）不计数。
    key = "malformed_check2_device_name_inputs"
    from geotruth.check2 import _model_from_device_name

    def rec(type_, id_, body):
        return _join({"type": type_, "id": id_}, body)

    # 直接 helper：合法形态逐字保留（除既有 strip），
    # 未设与在场畸形区分，内外层畸形共用一键只计一次。
    legal = ["MODEL", "123", "None"]
    for value in legal:
        stats = {}
        assert _model_from_device_name(value, stats) == value, value
        assert stats == {}, (value, stats)
    for raw, expected in ((" MODEL ", "MODEL"),
                          ('{"name":"MODEL","source":"","uuid":"x"}',
                           "MODEL"),
                          ('{"name":" MODEL "}', "MODEL"),
                          ("{not json", "{not json")):
        stats = {}
        assert _model_from_device_name(raw, stats) == expected, raw
        assert stats == {}, (raw, stats)
    for value in ({"name": "MODEL"}, {"name": " MODEL "}):
        stats = {}
        assert _model_from_device_name(value, stats) == "MODEL", value
        assert stats == {}, (value, stats)

    for unset in (None, "", "   ", {}, {"name": None}, {"other": "x"},
                  {"name": ""}, {"name": "   "},
                  '{"name":null}', '{"name":""}', '{"name":"   "}'):
        stats = {}
        assert _model_from_device_name(unset, stats) is None, unset
        assert stats == {}, (unset, stats)

    malformed = (123, ["X"], 0, [], True, False, 1.5,
                 {"name": 123}, {"name": ["X"]}, {"name": 0},
                 {"name": []}, {"name": True}, {"name": False},
                 {"name": {"name": "MODEL"}},
                 '{"name":123}', '{"name":["X"]}', '{"name":0}',
                 '{"name":[]}', '{"name":true}', '{"name":false}')
    for bad in malformed:
        stats = {}
        assert _model_from_device_name(bad, stats) is None, bad
        assert stats == {key: 1}, (bad, stats)

    # 装载器：source 选择与未设形态按本站存储路径重导。
    # body attrs 键在场（含 None/""/纯空白）遮蔽 attrs 回退；
    # ATTR 分支 value None 不存入（不清先前合法条目）。
    def load(lines):
        stats = {}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"), stats)
        return [c.model for c in comps], stats

    def pcb(component_attrs="ABSENT", attr_records=(), comp_id="c1",
            extra=(), designator="D1"):
        body = {"x": 0, "y": 0, "angle": 0, "isMirror": False}
        if component_attrs != "ABSENT":
            body["attrs"] = component_attrs
        lines = [rec("COMPONENT", comp_id, body),
                 rec("ATTR", "d1", {"parentId": comp_id,
                                    "key": "Designator",
                                    "value": designator})]
        for idx, (attr_key, value) in enumerate(attr_records):
            attr_body = {"parentId": comp_id, "key": attr_key}
            if value is not ...:
                attr_body["value"] = value
            lines.append(rec("ATTR", f"t{idx}", attr_body))
        lines.extend(extra)
        return lines

    # 合法：body attrs 的 JSON 字符串与 dict 形态，attrs 回退。
    assert load(pcb({"DeviceName": '{"name":"MODEL"}'})) ==         (["MODEL"], {})
    assert load(pcb({"DeviceName": {"name": "MODEL"}})) ==         (["MODEL"], {})
    assert load(pcb(attr_records=[("DeviceName", "ATTRMODEL")])) ==         (["ATTRMODEL"], {})

    # 未设：缺失/None/""/纯空白不计数；body attrs 键在场
    # None/""/纯空白遮蔽 attrs 合法回退（不回退）。
    assert load(pcb()) == ([None], {})
    for unset in (None, "", "   "):
        assert load(pcb({"DeviceName": unset})) == ([None], {}), unset
        assert load(pcb({"DeviceName": unset},
                        [("DeviceName", "ATTRMODEL")])) ==             ([None], {}), unset
        assert load(pcb(attr_records=[("DeviceName", unset)])) ==             ([None], {}), unset
    # ATTR value None 不存入：单独 None 无型号；先前合法不被
    # 后写 None 清除（本站未设形态）。
    assert load(pcb(attr_records=[("DeviceName", None)])) == ([None], {})
    assert load(pcb(attr_records=[("DeviceName", "KEEP"),
                                  ("DeviceName", None)])) ==         (["KEEP"], {})
    assert load(pcb(attr_records=[("DeviceName", ...)])) == ([None], {})

    # 在场畸形：body attrs 与 attrs 回退两侧、顶层与内层、
    # bool 均计数 1 且无型号。
    for bad in (123, ["X"], 0, [], True, False,
                {"name": 123}, {"name": ["X"]}, {"name": True},
                '{"name":123}', '{"name":["X"]}', '{"name":true}'):
        assert load(pcb({"DeviceName": bad})) == ([None], {key: 1}), bad
        assert load(pcb(attr_records=[("DeviceName", bad)])) ==             ([None], {key: 1}), bad
    # 来源遮蔽：body 合法遮蔽 attrs 畸形（不读不计数）；
    # body 畸形遮蔽 attrs 合法（计 1、不读合法）；body 缺席
    # 才用 attrs 畸形（计 1）；body attrs 非 dict 既有清零
    # 后回退 attrs。
    assert load(pcb({"DeviceName": "BODY"},
                    [("DeviceName", 123)])) == (["BODY"], {})
    assert load(pcb({"DeviceName": 123},
                    [("DeviceName", "ATTR")])) == ([None], {key: 1})
    assert load(pcb(attr_records=[("DeviceName", 123)])) ==         ([None], {key: 1})
    assert load(pcb([], [("DeviceName", "ATTR")])) == (["ATTR"], {})
    assert load(pcb([], [("DeviceName", 123)])) == ([None], {key: 1})

    # ATTR 同键覆盖语义只判最终值：畸形后被合法覆盖不计数，
    # 合法后被畸形覆盖计 1，两条畸形只剩最终值计 1。
    assert load(pcb(attr_records=[("DeviceName", 123),
                                  ("DeviceName", "LEGAL")])) ==         (["LEGAL"], {})
    assert load(pcb(attr_records=[("DeviceName", "LEGAL"),
                                  ("DeviceName", 123)])) ==         ([None], {key: 1})
    assert load(pcb(attr_records=[("DeviceName", 123),
                                  ("DeviceName", 456)])) ==         ([None], {key: 1})

    # 计数点是逐被构造 PCB COMPONENT：重复 id 在 components
    # 字典中后写覆盖、只构造最终记录一次；孤儿 ATTR 无组件
    # 构造不读不计数；未被原理图配对的 PCB 组件照常构造计数。
    def two_components(first_attrs, second_attrs, extra=()):
        lines = [
            rec("COMPONENT", "c1", {"x": 0, "y": 0, "angle": 0,
                                    "attrs": {"DeviceName": first_attrs}}),
            rec("COMPONENT", "c1", {"x": 0, "y": 0, "angle": 0,
                                    "attrs": {"DeviceName": second_attrs}}),
        ] + list(extra)
        return load(lines)

    assert two_components(123, "LEGAL") == (["LEGAL"], {})
    assert two_components("LEGAL", 123) == ([None], {key: 1})
    assert two_components(123, 456) == ([None], {key: 1})
    orphan_lines = pcb({"DeviceName": "OK"}, extra=[
        rec("ATTR", "orphan", {"parentId": "c2",
                               "key": "DeviceName", "value": 123})])
    assert load(orphan_lines) == (["OK"], {})
    unmatched = check_pin_mapping(
        SCHEMATIC,
        _write_tmp(pcb({"DeviceName": 123}, comp_id="c9",
                       designator="Z9"), ".epcb2"),
        references=[])
    assert unmatched["coverage"][key] == 1, unmatched["coverage"]
    assert unmatched["summary"]["matched"] == 0
    assert len(unmatched["unmatched_pcb"]) == 1

    # 真实 fixture：2 条 COMPONENT 的 DeviceName 均为合法 JSON
    # 字符串。全改畸形 -> 计数 2（不按 ATTR 记录或实例化重复
    # 计数），与 None/""/纯空白变异除计数外逐字相同；clean 与
    # cli 干净无键，cli 畸形带键 2；同一畸形文件作两参数时
    # 原理图加载器不读 DeviceName，只计 PCB 侧 2。
    lines = PCB.read_text(encoding="utf-8").splitlines()

    def mutate_device(value, only_component=None):
        out, hits = [], 0
        for line in lines:
            head, body = _split_line(line)
            if head.get("type") == "COMPONENT" \
                    and (only_component is None
                         or head.get("id") == only_component):
                attrs = dict(body.get("attrs") or {})
                attrs["DeviceName"] = value
                body = dict(body, attrs=attrs)
                line = _join(head, body)
                hits += 1
            out.append(line)
        return out, hits

    def normalized(result):
        result = json.loads(json.dumps(result))
        result.pop("schematic")
        result.pop("pcb")
        result["coverage"].pop(key, None)
        return result

    dirty_lines, hits = mutate_device(123)
    assert hits == 2, hits
    dirty_pcb = _write_tmp(dirty_lines, ".epcb2")
    dirty = check_pin_mapping(SCHEMATIC, dirty_pcb, references=[])
    assert dirty["coverage"][key] == 2, dirty["coverage"]
    assert dirty["coverage"]["physical_components_matched"] == 2
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in clean["coverage"]
    assert key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty_cli = cli.check2(str(SCHEMATIC), str(dirty_pcb))["coverage"]
    assert dirty_cli[key] == 2, dirty_cli
    for unset in (None, "", "   "):
        result = check_pin_mapping(
            SCHEMATIC,
            _write_tmp(mutate_device(unset)[0], ".epcb2"),
            references=[])
        assert key not in result["coverage"], unset
        assert normalized(result) == normalized(dirty), unset
    for bad_inner in ({"name": 123}, {"name": ["X"]},
                      {"name": True}, '{"name":123}'):
        result = check_pin_mapping(
            SCHEMATIC,
            _write_tmp(mutate_device(bad_inner)[0], ".epcb2"),
            references=[])
        assert result["coverage"][key] == 2, bad_inner
        assert normalized(result) == normalized(dirty), bad_inner
    same = check_pin_mapping(dirty_pcb, dirty_pcb, references=[])
    assert same["coverage"][key] == 2, same["coverage"]

    # 后果方向：PCB 型号只作原理图型号未命中时的参照兜底。
    # 参照表含伪造字面 "123" 时，合法 D1 DeviceName "123"
    # 命中参照；畸形 D1 DeviceName 拆除后 pcb.model 为 None，
    # 查找只走原理图型号 KT-0603R（不在参照表）-> NO_REFERENCE，
    # 组件摘要 pcb_model/reference_model 均变 None。若原理图
    # 型号本身在参照表，拆除前后参照均按原理图型号命中，
    # 仅 pcb_model 字段由伪造字面变 None、发现不变。
    d1_id = "8052bcab54d49116"
    fake_ref = {"model": "123", "pins": {"1": "A", "2": "K"}}
    refs_fake = [fake_ref, _R1_REFERENCE]
    legal_lines, legal_hits = mutate_device('{"name":"123"}',
                                            d1_id)
    assert legal_hits == 1, legal_hits
    legal_pcb = _write_tmp(legal_lines, ".epcb2")
    legal_res = check_pin_mapping(SCHEMATIC, legal_pcb,
                                  references=refs_fake)
    assert key not in legal_res["coverage"]
    assert legal_res["summary"]["no_reference"] == 0, legal_res["summary"]
    assert legal_res["coverage"][
        "matched_components_with_reference"] == 2
    assert _component(legal_res, "D1")["pcb_model"] == "123"
    assert _component(legal_res, "D1")["reference_model"] == "123"
    bad_lines, bad_hits = mutate_device({"name": 123}, d1_id)
    assert bad_hits == 1, bad_hits
    bad_pcb = _write_tmp(bad_lines, ".epcb2")
    bad_res = check_pin_mapping(SCHEMATIC, bad_pcb,
                                references=refs_fake)
    assert bad_res["coverage"][key] == 1, bad_res["coverage"]
    assert bad_res["summary"]["no_reference"] == 1, bad_res["summary"]
    assert bad_res["coverage"][
        "matched_components_with_reference"] == 1
    assert _component(bad_res, "D1")["pcb_model"] is None
    assert _component(bad_res, "D1")["reference_model"] is None
    assert any(f["kind"] == "NO_REFERENCE" and f["severity"] == "info"
               and f["detail"]["designator"] == "D1"
               for f in bad_res["findings"]), bad_res["findings"]

    refs_clean = [_d1_reference(), _R1_REFERENCE]
    legal_res2 = check_pin_mapping(SCHEMATIC, legal_pcb,
                                   references=refs_clean)
    bad_res2 = check_pin_mapping(SCHEMATIC, bad_pcb,
                                 references=refs_clean)
    assert bad_res2["coverage"][key] == 1
    for res, expected_model in ((legal_res2, "123"),
                                (bad_res2, None)):
        assert res["summary"]["no_reference"] == 0
        assert res["coverage"]["matched_components_with_reference"] == 2
        assert _error_kinds(res) == []
        assert _component(res, "D1")["pcb_model"] == expected_model
        assert _component(res, "D1")["reference_model"] == "KT-0603R"


def test_malformed_check2_pcb_pad_net_counted_not_guessed():
    # Round QM：PAD netName / PAD_NET padNet 两源只认字符串（沿既有
    # _as_text strip），畸形逐记录计数、不伪造网络名；未设不计数，
    # 保留 PAD_NET-over-PAD 真值回退链。
    pad_key = "malformed_check2_pad_net_name_inputs"
    link_key = "malformed_check2_padnet_pad_net_inputs"
    lines = PCB.read_text(encoding="utf-8").splitlines()
    base_lines = lines

    def _is_pad_e15(head):
        return head.get("type") == "PAD" and head.get("id") == D1_PAD_2_ID

    def _is_link_e15(head):
        if head.get("type") != "PAD_NET":
            return False
        try:
            parts = json.loads(head.get("id", ""))
        except (ValueError, TypeError):
            return False
        return isinstance(parts, list) and len(parts) >= 4 and parts[3] == D1_PAD_2_ID

    def mutate(pad_name=None, pad_delete=False, link_net=None,
               link_delete=False, pad_set=False, link_set=False,
               extra=(), source=None):
        out = []
        for line in (base_lines if source is None else source):
            head, body = _split_line(line)
            body = dict(body)
            changed = False
            if _is_pad_e15(head) and (pad_set or pad_delete):
                if pad_delete:
                    body.pop("netName", None)
                else:
                    body["netName"] = pad_name
                changed = True
            if _is_link_e15(head) and (link_set or link_delete):
                if link_delete:
                    body.pop("padNet", None)
                else:
                    body["padNet"] = link_net
                changed = True
            out.append(_join(head, body) if changed else line)
        return _write_tmp(out + list(extra), ".epcb2")

    def pad_e15_net(path):
        stats = {}
        comps = _load_pcb_components(path, stats)
        d1 = next(c for c in comps if c.component_id == "8052bcab54d49116")
        return d1.pads[D1_PAD_2_ID].net, stats

    def pad_record(pad_id, body):
        return _join({"type": "PAD", "id": pad_id}, body)

    def link_record(parts, pad_net):
        return _join({"type": "PAD_NET", "id": json.dumps(parts)},
                     {"padNet": pad_net})

    # 干净 fixture 无键；合法字符串沿既有 strip 逐字保留。
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert pad_key not in clean["coverage"], clean["coverage"]
    assert link_key not in clean["coverage"], clean["coverage"]
    net, stats = pad_e15_net(PCB)
    assert net == "GND" and stats == {}, (net, stats)
    path = mutate(pad_set=True, pad_name=" PADNET ", link_delete=True)
    assert pad_e15_net(path) == ("PADNET", {})
    path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                  link_net=" NET1 ")
    assert pad_e15_net(path) == ("NET1", {})
    # 合法 PAD_NET 优先于合法 PAD netName。
    path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                  link_net="$1N1")
    assert pad_e15_net(path) == ("$1N1", {})

    # 未设形态（缺失/None/""/纯空白）不计数：PAD 未设 -> None；
    # PAD_NET 未设/空白 -> "" 经真值链落到 PAD 网络（不遮蔽）。
    for bad_unset in (None, "", "  "):
        path = mutate(pad_set=True, pad_name=bad_unset, link_delete=True)
        assert pad_e15_net(path) == (None, {}), bad_unset
    path = mutate(pad_delete=True, pad_set=False, link_delete=True)
    assert pad_e15_net(path) == (None, {})
    for empty_link in (None, "", "  "):
        path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                      link_net=empty_link)
        assert pad_e15_net(path) == ("PADNET", {}), empty_link
    path = mutate(pad_set=True, pad_name="PADNET", link_delete=True)
    assert pad_e15_net(path) == ("PADNET", {})

    # PAD netName 畸形（含此前被 _as_text 吞掉的 bool）：计数 1、
    # 回退 None，不伪造网络名；PAD_NET 未设时焊盘网络为 None。
    for bad in (123, ["GND"], 0, [], True, False, 1.5, {"n": "GND"}):
        path = mutate(pad_set=True, pad_name=bad, link_delete=True)
        net, stats = pad_e15_net(path)
        assert net is None, (bad, net)
        assert stats == {pad_key: 1}, (bad, stats)

    # PAD_NET padNet 畸形：计数 1、回退 ""，不伪造网络名；落到合法
    # PAD netName（若无则 None）。
    for bad in (123, ["GND"], 0, [], True, False, 1.5, {"n": "GND"}):
        path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                      link_net=bad)
        net, stats = pad_e15_net(path)
        assert net == "PADNET", (bad, net)
        assert stats == {link_key: 1}, (bad, stats)
        path = mutate(link_set=True, link_net=bad)
        net, stats = pad_e15_net(path)
        assert net is None, (bad, net)
        assert stats == {link_key: 1}, (bad, stats)

    # 两源独立判定：合法 PAD_NET 遮蔽畸形 PAD netName 时仍计 PAD 键；
    # 畸形 PAD_NET 回退合法 PAD netName；两源皆畸形各计一次。
    path = mutate(pad_set=True, pad_name=123, link_set=True, link_net="GND")
    net, stats = pad_e15_net(path)
    assert net == "GND" and stats == {pad_key: 1}, (net, stats)
    path = mutate(pad_set=True, pad_name=123, link_set=True, link_net=456)
    net, stats = pad_e15_net(path)
    assert net is None and stats == {pad_key: 1, link_key: 1}, (net, stats)

    # 同 id 后写覆盖：先写畸形已取用仍计，最终值取后写记录。
    extra_fix = [pad_record(
        D1_PAD_2_ID,
        {"num": "2", "centerX": 0, "centerY": 0, "netName": "FIXED"})]
    path = mutate(pad_set=True, pad_name=123, link_delete=True,
                  extra=extra_fix)
    net, stats = pad_e15_net(path)
    assert net == "FIXED" and stats == {pad_key: 1}, (net, stats)
    extra_bad = [pad_record(
        D1_PAD_2_ID,
        {"num": "2", "centerX": 0, "centerY": 0, "netName": 123})]
    path = mutate(pad_set=True, pad_name="GOOD", link_delete=True,
                  extra=extra_bad)
    net, stats = pad_e15_net(path)
    assert net is None and stats == {pad_key: 1}, (net, stats)
    link_parts = ["PAD_NET", "8052bcab54d49116", "2", D1_PAD_2_ID]
    extra_link_fix = [link_record(link_parts, "FIXED")]
    path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                  link_net=123, extra=extra_link_fix)
    net, stats = pad_e15_net(path)
    assert net == "FIXED" and stats == {link_key: 1}, (net, stats)
    extra_link_bad = [link_record(link_parts, 123)]
    path = mutate(pad_set=True, pad_name="PADNET", link_set=True,
                  link_net="GOOD", extra=extra_link_bad)
    net, stats = pad_e15_net(path)
    assert net == "PADNET" and stats == {link_key: 1}, (net, stats)

    # 孤儿/未消费记录：合法取用的 PAD/PAD_NET 在摄入读点计数；链接
    # 结构非法或 PAD 前置门跳过的记录不读不计。
    orphan = [
        pad_record("orphan1", {"num": "9", "centerX": 0, "centerY": 0,
                               "netName": 123}),
        _join({"type": "PAD_NET",
               "id": json.dumps(["PAD_NET", "no_comp", "9", "orphan1"])},
              {"padNet": 123}),
        _join({"type": "PAD_NET",
               "id": json.dumps(["PAD_NET", "no_comp", "8", "no_pad"])},
              {"padNet": 456}),
    ]
    path = _write_tmp(lines + orphan, ".epcb2")
    net, stats = pad_e15_net(path)
    assert net == "GND" and stats == {pad_key: 1, link_key: 2}, stats
    skipped = [
        pad_record("", {"num": "9", "centerX": 0, "centerY": 0,
                        "netName": 123}),
        pad_record("zzbad", {"num": "9", "centerX": "bad", "centerY": 0,
                             "netName": 123}),
        _join({"type": "PAD_NET", "id": json.dumps(
            ["PAD_NET", "8052bcab54d49116", "2"])}, {"padNet": 123}),
        _join({"type": "PAD_NET", "id": json.dumps(
            ["PAD_NET", "8052bcab54d49116", "2", "  "])},
              {"padNet": 123}),
        _join({"type": "PAD_NET", "id": "not-json"}, {"padNet": 123}),
    ]
    path = _write_tmp(lines + skipped, ".epcb2")
    net, stats = pad_e15_net(path)
    # Round QV: centerX 畸形计坐标键一次，netName 不取用。
    assert net == "GND" and stats == {
        "malformed_check2_pad_coordinate_inputs": 1}, stats

    # 后果方向：畸形网络不再伪造相等（PIN_NET_COLLAPSE）或摘要 net。
    collapse_lines = []
    for line in lines:
        head, body = _split_line(line)
        body = dict(body)
        if _is_link_e15(head) or (head.get("type") == "PAD_NET"
                                  and json.loads(head.get("id", "[]"))[3] == "e16"):
            body["padNet"] = "SHORT"
            line = _join(head, body)
        collapse_lines.append(line)
    legal_collapse = check_pin_mapping(
        SCHEMATIC, _write_tmp(collapse_lines, ".epcb2"), references=[])
    assert "PIN_NET_COLLAPSE" in _error_kinds(legal_collapse)
    bad_collapse_lines = []
    for line in lines:
        head, body = _split_line(line)
        body = dict(body)
        if _is_link_e15(head) or (head.get("type") == "PAD_NET"
                                  and json.loads(head.get("id", "[]"))[3] == "e16"):
            body["padNet"] = 123
            line = _join(head, body)
        bad_collapse_lines.append(line)
    bad_collapse = check_pin_mapping(
        SCHEMATIC, _write_tmp(bad_collapse_lines, ".epcb2"), references=[])
    assert "PIN_NET_COLLAPSE" not in _error_kinds(bad_collapse)
    assert bad_collapse["coverage"][link_key] == 2, bad_collapse["coverage"]
    assert all(p["net"] is None
               for p in _component(bad_collapse, "D1")["pcb_pads"])

    # PAD netName 畸形同样不伪造：两焊盘同为 123 时不再折叠。
    pad_collapse = []
    for line in lines:
        head, body = _split_line(line)
        body = dict(body)
        if (head.get("type") == "PAD"
                and head.get("id") in (D1_PAD_2_ID, "e16")):
            body["netName"] = 123
            line = _join(head, body)
        if head.get("type") == "PAD_NET":
            body.pop("padNet", None)
            line = _join(head, body)
        pad_collapse.append(line)
    pad_bad = check_pin_mapping(
        SCHEMATIC, _write_tmp(pad_collapse, ".epcb2"), references=[])
    assert "PIN_NET_COLLAPSE" not in _error_kinds(pad_bad)
    assert pad_bad["coverage"][pad_key] == 2, pad_bad["coverage"]
    assert all(p["net"] is None
               for p in _component(pad_bad, "D1")["pcb_pads"])

    # cli check2 直通 coverage：干净无键，畸形计数。
    assert pad_key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    assert link_key not in cli.check2(str(SCHEMATIC), str(PCB))["coverage"]
    dirty = cli.check2(str(SCHEMATIC), str(mutate(
        pad_set=True, pad_name=123, link_delete=True)))
    assert dirty["coverage"][pad_key] == 1, dirty["coverage"]
    dirty = cli.check2(str(SCHEMATIC), str(mutate(
        link_set=True, link_net=123)))
    assert dirty["coverage"][link_key] == 1, dirty["coverage"]


def test_malformed_check2_padnet_link_segments_counted_not_guessed():
    # Round QN：PAD_NET head-id 三段（元件段/号段/焊盘段）只认
    # 字符串原样（不 strip，焊盘段沿用既有 strip 真值门）；
    # None 为未设不计数回退 ""；在场非字符串按段独立计数、
    # 不猜值、不伪造 join 键。
    pkey = "malformed_check2_padnet_pad_id_inputs"
    ckey = "malformed_check2_padnet_component_id_inputs"
    nkey = "malformed_check2_padnet_number_inputs"
    netkey = "malformed_check2_padnet_pad_net_inputs"
    miss = object()

    def link_record(parts, pad_net="NET1", head_id=miss):
        head = {"type": "PAD_NET"}
        head["id"] = json.dumps(parts) if head_id is miss else head_id
        return _join(head, {"padNet": pad_net})

    def build(comp="c1", pad="p1", seg1=miss, seg2=miss, seg3=miss,
              pad_net="NET1", attach=True, extra=()):
        parts = ["PAD_NET",
                 "c1" if seg1 is miss else seg1,
                 "1" if seg2 is miss else seg2,
                 "p1" if seg3 is miss else seg3]
        lines = []
        if attach:
            lines += [
                _join({"type": "COMPONENT", "id": comp}, {"x": 0, "y": 0}),
                _join({"type": "ATTR", "id": "a"},
                      {"parentId": comp, "key": "Designator",
                       "value": "R1"}),
                _join({"type": "PAD", "id": pad},
                      {"num": "1", "centerX": 0, "centerY": 0}),
            ]
        lines += [link_record(parts, pad_net)] + list(extra)
        stats = {"malformed_rotation_inputs": 0,
                 "malformed_mirror_inputs": 0}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"), stats)
        summary = [(c.component_id, c.designator,
                    sorted((k, v.number, v.net)
                           for k, v in c.pads.items()))
                   for c in comps]
        return summary, {k: v for k, v in stats.items() if v}

    joined = [("c1", "R1", [("p1", "1", "NET1")])]
    no_pad = [("c1", "R1", [])]

    # 干净合成基线与真夹具零畸形均无键。
    assert build() == (joined, {})
    clean = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert pkey not in clean["coverage"], clean["coverage"]
    assert ckey not in clean["coverage"], clean["coverage"]
    assert nkey not in clean["coverage"], clean["coverage"]

    # 合法字符串逐字保留（焊盘段键不 strip）：带空白可匹配同字面。
    assert build(comp=" c1 ", seg1=" c1 ") == \
        ([(" c1 ", "R1", [("p1", "1", "NET1")])], {})
    assert build(pad=" p1 ", seg3=" p1 ") == \
        ([("c1", "R1", [(" p1 ", "1", "NET1")])], {})
    assert build(seg3=" ") == (no_pad, {})
    assert build(seg3="") == (no_pad, {})

    # None 各段为未设、不计数：元件段 "" 不匹配、号段 "" 仍挂、
    # 焊盘段 "" 被 strip 空门丢弃整条链接。
    assert build(seg1=None) == (no_pad, {})
    assert build(seg2=None) == (joined, {})
    assert build(seg3=None) == (no_pad, {})

    # 焊盘段畸形：计 pkey 一次、回退 "" 丢弃整条链接，
    # 同记录元件段/号段/padNet 不再读不计数（不双计）。
    for bad in (123, 0, False, True, [], {}, 1.5):
        assert build(seg3=bad) == (no_pad, {pkey: 1}), bad
        assert build(seg3=bad, seg1=123, seg2=0, pad_net=123) == \
            (no_pad, {pkey: 1}), bad
    # 字面量劫持拆除：非字符串焊盘段不再命中合法同字面 PAD id。
    for bad, literal in ((123, "123"), (True, "True"), ([], "[]"),
                         (["p1"], "['p1']")):
        assert build(pad=literal, seg3=bad) == \
            (no_pad, {pkey: 1}), bad

    # 元件段畸形：计 ckey 一次、回退 "" 不挂任何元件；
    # 不再命中合法同字面 COMPONENT id；号段/padNet 照读不遮蔽。
    for bad in (123, 0, False, True, [], {}, 1.5):
        assert build(seg1=bad) == (no_pad, {ckey: 1}), bad
    for bad, literal in ((123, "123"), (True, "True"), ([], "[]")):
        assert build(comp=literal, seg1=bad) == \
            ([(literal, "R1", [])], {ckey: 1}), bad

    # 号段畸形：计 nkey 一次、链接仍按合法焊盘/元件挂上，
    # 不因号段畸形丢链接，也不伪造号段。
    for bad in (0, 1, False, True, [], {}, 1.5):
        assert build(seg2=bad) == (joined, {nkey: 1}), bad

    # 三段独立判定：焊盘段合法非空时其余各段可同记录各计一次。
    assert build(seg1=123, seg2=0) == \
        (no_pad, {ckey: 1, nkey: 1})
    assert build(seg1=123, seg2=0, pad_net=123) == \
        (no_pad, {ckey: 1, nkey: 1, netkey: 1})

    # 同焊盘段键后写覆盖：合法链接后至的畸形焊盘段记录不覆盖、
    # 单独计数；畸形元件段先写已取用仍计数，合法后写覆盖网络。
    assert build(extra=[link_record(["PAD_NET", "c1", "1", 123])]) == \
        (joined, {pkey: 1})
    assert build(extra=[link_record(["PAD_NET", "c1", "1", "p1"],
                                   pad_net="NET2")]) == \
        ([("c1", "R1", [("p1", "1", "NET2")])], {})
    assert build(extra=[
        link_record(["PAD_NET", 123, "1", "p1"], pad_net="BADNET"),
        link_record(["PAD_NET", "c1", "1", "p1"], pad_net="NET2"),
    ]) == ([("c1", "R1", [("p1", "1", "NET2")])], {ckey: 1})

    # 结构门先行跳过不计数：head id 非字符串/不以 [ 开头/
    # JSON 失败/非 list/段数 < 4；畸形 padNet 亦不读。
    for hid in (123, None, ["PAD_NET", 123, 0, []], "PAD_NET",
                "not-json", "[bad", '{"a":1}'):
        stats = {}
        p = _write_tmp([link_record([], pad_net=123, head_id=hid)],
                       ".epcb2")
        assert _load_pcb_components(p, stats) == [] and \
            {k: v for k, v in stats.items() if v} == {}, hid
    for short in (["PAD_NET"], ["PAD_NET", "c1"],
                  ["PAD_NET", "c1", "1"]):
        stats = {}
        p = _write_tmp([link_record(short, pad_net=123)], ".epcb2")
        assert _load_pcb_components(p, stats) == [] and \
            {k: v for k, v in stats.items() if v} == {}, short

    # 孤儿链接（元件/焊盘不存在）在摄入读点照常计数：
    # 焊盘段畸形只计 pkey；焊盘段合法时元件段与号段各计一次。
    stats = {}
    p = _write_tmp([link_record(["PAD_NET", 123, 0, 123])], ".epcb2")
    assert _load_pcb_components(p, stats) == []
    assert {k: v for k, v in stats.items() if v} == {pkey: 1}
    stats = {}
    p = _write_tmp([link_record(["PAD_NET", 123, 0, "p1"])], ".epcb2")
    assert _load_pcb_components(p, stats) == []
    assert {k: v for k, v in stats.items() if v} == \
        {ckey: 1, nkey: 1}

    # cli check2 直通 coverage：动态键非零才出现。
    dirty = check_pin_mapping(
        SCHEMATIC,
        _write_tmp([link_record(["PAD_NET", 123, 0, "p1"])], ".epcb2"),
        references=[])
    assert dirty["coverage"][ckey] == 1, dirty["coverage"]
    assert dirty["coverage"][nkey] == 1, dirty["coverage"]
    assert pkey not in dirty["coverage"], dirty["coverage"]
    dirty = check_pin_mapping(
        SCHEMATIC,
        _write_tmp([link_record(["PAD_NET", "c1", "1", 123])], ".epcb2"),
        references=[])
    assert dirty["coverage"][pkey] == 1, dirty["coverage"]
    assert ckey not in dirty["coverage"] and \
        nkey not in dirty["coverage"], dirty["coverage"]


def _qr_rec(type_, id_, body):
    return _join({"type": type_, "id": id_}, body)


def _qr_load(lines):
    stats = {}
    comps = _load_schematic(_write_tmp(lines, ".esch2"), stats)
    return comps, stats


def test_malformed_check2_attr_symbol_part_id_counted_not_guessed():
    # Round QR site 1: ATTR Symbol 型号表键 partId 只认字符串；
    # 缺失/None 不计数；在场非字符串（含 0/False/[]/{}）逐
    # 进入 Symbol 分支的 ATTR 计数并回退未设、不建 symbol_models
    # 项（不把 str(partId) 当键伪造链接）；value 独立判定。
    key = "malformed_check2_attr_symbol_part_id_inputs"
    bads = [123, 0, True, False, ["A"], [], {"a": 1}, {}]
    for bad in bads:
        comps, stats = _qr_load([
            _qr_rec("ATTR", "a1", {"parentId": "s1", "partId": bad,
                                   "key": "Symbol", "value": "MODELX"}),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0,
                                        "partId": str(bad)}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {key: 1}, (bad, stats)
        assert comps[0].model != "MODELX", (bad, comps[0].model)
    # 合法字符串逐字链接（含空串键既有行为不变，不计数）。
    comps, stats = _qr_load([
        _qr_rec("ATTR", "a1", {"parentId": "s1", "partId": "PART.1",
                               "key": "Symbol", "value": "MODELX"}),
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0,
                                    "partId": "PART.1"}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert comps[0].model == "MODELX" and stats == {}, (comps[0], stats)
    comps, stats = _qr_load([
        _qr_rec("ATTR", "a1", {"parentId": "s1", "partId": "",
                               "key": "Symbol", "value": "MODELX"}),
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0,
                                    "partId": "PART.1"}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert comps[0].model != "MODELX" and stats == {}, (comps[0], stats)
    # 缺失/None 未设不计数；非 Symbol key 不读该站点不计数。
    for body in ({"parentId": "s1", "key": "Symbol", "value": "MODELX"},
                 {"parentId": "s1", "partId": None, "key": "Symbol",
                  "value": "MODELX"},
                 {"parentId": "c1", "partId": 123, "key": "Designator",
                  "value": "R1"}):
        lines = [_qr_rec("ATTR", "a1", body),
                 _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0,
                                             "partId": "123"}),
                 _qr_rec("ATTR", "a2", {"parentId": "c1",
                                        "key": "Designator", "value": "R1"})]
        comps, stats = _qr_load(lines)
        assert stats == {}, (body, stats)


def test_malformed_check2_attr_pin_part_id_counted_not_guessed():
    # Round QR site 2: ATTR Pin Number/Name 的 pin_attrs 桶键
    # partId 只认字符串；缺失/None 不计数；在场非字符串逐进入
    # 分支的 ATTR 计数并回退未设、不建桶（不让桶遮蔽 attrs 回退
    # 的合法值）。探针：畸形桶值 9 在前、合法 attrs 值 7 在后，
    # PIN 合法 partId=str(bad)，修复后引脚编号取回退值 7。
    key = "malformed_check2_attr_pin_part_id_inputs"
    for bad in [123, 0, True, False, ["A"], [], {"a": 1}, {}]:
        pid = str(bad)
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", {"partId": pid, "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": bad,
                                   "key": "Pin Number", "value": "9"}),
            _qr_rec("ATTR", "a2", {"parentId": "p1", "partId": "OTHER",
                                   "key": "Pin Number", "value": "7"}),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": pid}),
            _qr_rec("ATTR", "a3", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {key: 1}, (bad, stats)
        assert comps[0].pins[0].number == "7", (bad, comps[0].pins[0])
    # Pin Name 桶同站点同样计数。
    comps, stats = _qr_load([
        _qr_rec("PIN", "p1", {"partId": "P.1", "x": 0, "y": 0}),
        _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": 123,
                               "key": "Pin Name", "value": "X"}),
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": "P.1"}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert stats == {key: 1}, stats
    # 畸形 partId 不建桶，值仍经既有 attrs 回退来源采用。
    assert comps[0].pins[0].name == "X", comps[0].pins[0]
    # 合法字符串照常建桶并遮蔽 attrs 回退；缺失/None 不计数。
    comps, stats = _qr_load([
        _qr_rec("PIN", "p1", {"partId": "P.1", "x": 0, "y": 0}),
        _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": "P.1",
                               "key": "Pin Number", "value": "7"}),
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": "P.1"}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert stats == {} and comps[0].pins[0].number == "7", (stats, comps)
    for marker in ("missing", None):
        body = {"parentId": "p1", "key": "Pin Number", "value": "7"}
        if marker != "missing":
            body["partId"] = marker
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", {"partId": "P.1", "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", body),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": "P.1"}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {} and comps[0].pins[0].number == "7", (marker, stats)


def test_malformed_check2_pin_part_id_counted_not_guessed():
    # Round QR site 3: PIN body partId 只认字符串；x/y 门通过后
    # 读取；缺失/None 不计数；在场非字符串（含 0/False/[]/{}）
    # 逐 PIN 记录计数并回退未设（不建引脚、不挂元件）。
    key = "malformed_check2_pin_part_id_inputs"
    for bad in [123, 0, True, False, ["A"], [], {"a": 1}, {}]:
        pid = str(bad)
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", {"partId": bad, "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": pid,
                                   "key": "Pin Number", "value": "7"}),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": pid}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {key: 1}, (bad, stats)
        assert comps[0].pins == [], (bad, comps[0].pins)
    # x/y 门未过不读 partId 不计数（Round QU 起坐标本身计数）；
    # partId 缺失/None 不计数。
    coord = {"malformed_check2_pin_coordinate_inputs": 1}
    for body, want in (({"partId": 123, "y": 0}, coord),
                       ({"x": 0, "partId": 123}, coord),
                       ({"x": 0, "y": 0}, {}),
                       ({"partId": None, "x": 0, "y": 0}, {})):
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", body),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": "123"}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == want and comps[0].pins == [], (body, stats)
    # 合法字符串照常建引脚；合法空串门控关闭不计数。
    for part_id, expect_pins in (("P.1", 1), ("", 0)):
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", {"partId": part_id, "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": part_id,
                                   "key": "Pin Number", "value": "7"}),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0,
                                        "partId": part_id}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {}, (part_id, stats)
        assert comps == [] if expect_pins == 0 else \
            (len(comps) == 1 and len(comps[0].pins) == 1 and
             comps[0].pins[0].number == "7"), (part_id, comps)


def test_malformed_check2_component_part_id_counted_not_guessed():
    # Round QR site 4: COMPONENT body partId 只认字符串；x/y 门
    # 通过后读取一次并存入实例（实例化不再二次读/计）；缺失/
    # None 不计数；在场非字符串（含 0/False/[]/{}）逐 COMPONENT
    # 计数并回退未设（不实例化元件、不挂引脚）。
    key = "malformed_check2_component_part_id_inputs"
    for bad in [123, 0, True, False, ["A"], [], {"a": 1}, {}]:
        pid = str(bad)
        comps, stats = _qr_load([
            _qr_rec("PIN", "p1", {"partId": pid, "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": pid,
                                   "key": "Pin Number", "value": "7"}),
            _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": bad}),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == {key: 1}, (bad, stats)
        assert comps == [], (bad, comps)
    # x/y 门未过不读 partId 不计数（Round QU 起坐标本身计数）；
    # partId 缺失/None 不计数。
    coord = {"malformed_check2_component_coordinate_inputs": 1}
    for body, want in (({"partId": 123, "y": 0}, coord),
                       ({"x": 0, "partId": 123}, coord),
                       ({"x": 0, "y": 0}, {}),
                       ({"partId": None, "x": 0, "y": 0}, {})):
        comps, stats = _qr_load([
            _qr_rec("COMPONENT", "c1", body),
            _qr_rec("ATTR", "a2", {"parentId": "c1",
                                   "key": "Designator", "value": "R1"}),
        ])
        assert stats == want and comps == [], (body, stats)
    # 合法字符串照常实例化并挂引脚；合法空串门控关闭不计数。
    comps, stats = _qr_load([
        _qr_rec("PIN", "p1", {"partId": "P.1", "x": 0, "y": 0}),
        _qr_rec("ATTR", "a1", {"parentId": "p1", "partId": "P.1",
                               "key": "Pin Number", "value": "7"}),
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": "P.1"}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert stats == {} and len(comps) == 1, (stats, comps)
    assert comps[0].part_id == "P.1" and comps[0].pins[0].number == "7"
    comps, stats = _qr_load([
        _qr_rec("COMPONENT", "c1", {"x": 0, "y": 0, "partId": ""}),
        _qr_rec("ATTR", "a2", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ])
    assert stats == {} and comps == [], (stats, comps)


def test_malformed_check2_line_endpoint_counted_not_guessed():
    # Round QS: 原理图 LINE 端点只认有限数字（int/float 非 bool）
    # 与可 float() 为有限数的数字字符串；缺失/None/bool/容器/非数字串/
    # NaN/inf 整条 LINE 跳过一次并计数，线段不入几何（挂点引脚无网名）。
    key = "malformed_check2_line_endpoint_inputs"

    def probe(line_body, extra=()):
        lines = [
            _qr_rec("LINE", "l1", line_body),
            *extra,
            _qr_rec("COMPONENT", "cl", {"x": 5, "y": 0,
                                        "partId": "LBL.1"}),
            _qr_rec("ATTR", "a0", {"parentId": "cl",
                                   "key": "Global Net Name",
                                   "value": "NETX"}),
            _qr_rec("COMPONENT", "cp", {"x": 5, "y": 0,
                                        "partId": "P.1"}),
            _qr_rec("PIN", "p1", {"partId": "P.1", "x": 0, "y": 0}),
            _qr_rec("ATTR", "a1", {"parentId": "cp",
                                   "key": "Designator",
                                   "value": "R1"}),
        ]
        comps, stats = _qr_load(lines)
        return comps[-1].pins[0].net, stats

    # 合法输入：int/float/数字字符串保持接受（不计数、线段保留挂上 NETX）。
    for legal in (
        {"startX": 0, "startY": 0, "endX": 10, "endY": 0},
        {"startX": 0.0, "startY": 0.0, "endX": 10.5, "endY": 0.0},
        {"startX": "0", "startY": "0", "endX": "10", "endY": "0"},
        {"startX": "0.0", "startY": "0.0", "endX": "10.5",
         "endY": "0.0"},
    ):
        net, stats = probe(legal)
        assert net == "NETX" and stats == {}, (legal, net, stats)

    # 退化线段（start == end）照旧丢弃、不计数。
    net, stats = probe({"startX": 5, "startY": 0,
                        "endX": 5, "endY": 0})
    assert net is None and stats == {}, (net, stats)
    net, stats = probe({"startX": "5", "startY": "0",
                        "endX": "5", "endY": "0"})
    assert net is None and stats == {}, (net, stats)

    # 畸形端点：整条 LINE 跳过（不挂网）并逐记录计数一次；
    # 多端点同时畸形也只计一次；bool 明确拒绝（True/False 均计数）。
    bads = [
        {},
        {"startX": 0, "startY": 0, "endX": 10},  # 缺 endY
        {"startX": None, "startY": 0, "endX": 10, "endY": 0},
        {"startX": 0, "startY": None, "endX": 10, "endY": 0},
        {"startX": [0], "startY": 0, "endX": 10, "endY": 0},
        {"startX": {"a": 1}, "startY": 0, "endX": 10, "endY": 0},
        {"startX": "abc", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "", "startY": 0, "endX": 10, "endY": 0},
        {"startX": True, "startY": 0, "endX": 10, "endY": 0},
        {"startX": False, "startY": 0, "endX": 10, "endY": 0},
        {"startX": "nan", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "inf", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "-inf", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "Infinity", "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("nan"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("inf"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("-inf"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": None, "startY": None, "endX": None, "endY": None},
    ]
    for bad in bads:
        net, stats = probe(bad)
        # Round TI：NaN/Infinity 常量另计非有限常量一次。
        expected = {key: 1}
        if any(isinstance(v, float) for v in bad.values()):
            expected["malformed_record_nonfinite_constants"] = 1
        assert net is None and stats == expected, (bad, net, stats)

    # 多条畸形 LINE 逐条计数（l2 不参与几何，l1 仍解码）。
    net, stats = probe(
        {"startX": 0, "startY": 0, "endX": 10, "endY": 0},
        extra=(_qr_rec("LINE", "l2",
                       {"startX": None, "startY": 0,
                        "endX": 10, "endY": 0}),),
    )
    assert net == "NETX" and stats == {key: 1}, (net, stats)
    net, stats = probe(
        {"startX": "x", "startY": 0, "endX": 10, "endY": 0},
        extra=(_qr_rec("LINE", "l2", {"startX": 0, "startY": 0,
                                      "endX": [], "endY": 0}),),
    )
    assert net is None and stats == {key: 2}, (net, stats)

    # 零畸形不出现 coverage 键；check_pin_mapping 透传非零计数。
    baseline = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert key not in baseline["coverage"]
    tmp = _write_tmp(
        [_qr_rec("LINE", "l1",
                 {"startX": None, "startY": 0, "endX": 10, "endY": 0})],
        ".esch2")
    result = check_pin_mapping(tmp, PCB, references=[])
    assert result["coverage"][key] == 1, result["coverage"]


def test_malformed_check2_pin_component_coordinate_counted_not_guessed():
    # Round QU: PIN/COMPONENT x/y 只认有限数字（int/float 非 bool）
    # 与可 float() 为有限数的数字字符串；非空 body 但坐标缺失/
    # None/bool/容器/非数字串/NaN/inf/溢出大整数整条记录跳过
    # 并逐记录计数一次；空 body 为删除墓碑，跳过不计数。
    pin_key = "malformed_check2_pin_coordinate_inputs"
    comp_key = "malformed_check2_component_coordinate_inputs"

    def probe(pin_body, comp_body):
        lines = [
            _qr_rec("COMPONENT", "cp", comp_body),
            _qr_rec("PIN", "p1", pin_body),
            _qr_rec("ATTR", "a1", {"parentId": "cp",
                                   "key": "Designator",
                                   "value": "R1"}),
        ]
        return _qr_load(lines)

    good_pin = {"partId": "P.1", "x": 0, "y": 0}
    good_comp = {"x": 5, "y": 0, "partId": "P.1"}
    # 合法：int/float/数字字符串不计数、记录保留。
    for xy in ((0, 0), (0.0, 1.5), ("0", "1.5")):
        comps, stats = probe({"partId": "P.1", "x": xy[0], "y": xy[1]},
                             {"x": xy[0], "y": xy[1], "partId": "P.1"})
        assert stats == {} and len(comps) == 1, (xy, comps, stats)
        assert len(comps[0].pins) == 1, (xy, comps)
    # 空 body 墓碑：不计数。
    comps, stats = probe({}, {})
    assert stats == {} and comps == [], (comps, stats)
    # 畸形坐标：逐记录计数一次，记录不入几何。
    bads = [
        {"partId": "P.1", "y": 0},
        {"partId": "P.1", "x": None, "y": 0},
        {"partId": "P.1", "x": True, "y": 0},
        {"partId": "P.1", "x": [0], "y": 0},
        {"partId": "P.1", "x": {"a": 1}, "y": 0},
        {"partId": "P.1", "x": "abc", "y": 0},
        {"partId": "P.1", "x": "nan", "y": 0},
        {"partId": "P.1", "x": "inf", "y": 0},
        {"partId": "P.1", "x": 10 ** 400, "y": 0},
        {"partId": "P.1", "x": None, "y": None},
    ]
    for bad in bads:
        comps, stats = probe(bad, good_comp)
        assert stats == {pin_key: 1}, (bad, stats)
        assert len(comps) == 1 and comps[0].pins == [], (bad, comps)
        bad_comp = {k: v for k, v in bad.items() if k != "partId"}
        bad_comp["partId"] = "P.1"
        comps, stats = probe(good_pin, bad_comp)
        assert stats == {comp_key: 1}, (bad_comp, stats)
        assert comps == [], (bad_comp, comps)
    # 零畸形不出现 coverage 键；check_pin_mapping 透传非零计数。
    baseline = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert pin_key not in baseline["coverage"]
    assert comp_key not in baseline["coverage"]
    tmp = _write_tmp(
        [_qr_rec("COMPONENT", "cp",
                 {"x": None, "y": 0, "partId": "P.1"})], ".esch2")
    result = check_pin_mapping(tmp, PCB, references=[])
    assert result["coverage"][comp_key] == 1, result["coverage"]


def test_malformed_check2_pcb_pad_component_coordinate_counted():
    # Round QV: PAD centerX/centerY 与 PCB COMPONENT x/y 只认
    # 有限数字（int/float 非 bool）与可 float() 为有限数的数字
    # 字符串；非空 body 但坐标缺失/None/bool/容器/非数字串/
    # NaN/inf/溢出大整数整条跳过并计数一次（PAD 逐记录、
    # COMPONENT 逐构造）；空 body 为删除墓碑，跳过不计数。
    pad_key = "malformed_check2_pad_coordinate_inputs"
    comp_key = "malformed_check2_pcb_component_coordinate_inputs"

    def probe(pad_body, comp_body):
        lines = [
            _qr_rec("COMPONENT", "c1", comp_body),
            _qr_rec("PAD", "pad1", pad_body),
            _qr_rec("PAD_NET", '["x","c1","1","pad1"]',
                    {"padNet": "GND"}),
            _qr_rec("ATTR", "a1", {"parentId": "c1",
                                   "key": "Designator",
                                   "value": "R1"}),
        ]
        stats = {}
        comps = _load_pcb_components(_write_tmp(lines, ".epcb2"),
                                     stats)
        return comps, stats

    good_pad = {"centerX": 1, "centerY": 2, "num": "1"}
    good_comp = {"x": 10, "y": 20}
    # 合法：int/float/数字字符串不计数、记录保留。
    for xy in ((0, 0), (0.0, 1.5), ("0", "1.5")):
        comps, stats = probe(
            {"centerX": xy[0], "centerY": xy[1], "num": "1"},
            {"x": xy[0], "y": xy[1]})
        assert stats == {} and len(comps) == 1, (xy, comps, stats)
        assert len(comps[0].pads) == 1, (xy, comps)
    # 空 body 墓碑：PAD/COMPONENT 均跳过不计数。
    comps, stats = probe({}, good_comp)
    assert stats == {} and len(comps) == 1 and comps[0].pads == {}
    comps, stats = probe(good_pad, {})
    assert stats == {} and comps == [], (comps, stats)
    # 畸形坐标：计数一次，记录不入几何。
    bad_pads = [
        {"num": "1"},
        {"centerX": None, "centerY": 0, "num": "1"},
        {"centerX": True, "centerY": 0, "num": "1"},
        {"centerX": [0], "centerY": 0, "num": "1"},
        {"centerX": {"a": 1}, "centerY": 0, "num": "1"},
        {"centerX": "abc", "centerY": 0, "num": "1"},
        {"centerX": "nan", "centerY": 0, "num": "1"},
        {"centerX": "inf", "centerY": 0, "num": "1"},
        {"centerX": 10 ** 400, "centerY": 0, "num": "1"},
        {"centerX": None, "centerY": None, "num": "1"},
    ]
    for bad in bad_pads:
        comps, stats = probe(bad, good_comp)
        assert stats == {pad_key: 1}, (bad, stats)
        assert len(comps) == 1 and comps[0].pads == {}, (bad, comps)
    bad_comps = [
        {"y": 0},
        {"x": None, "y": 0},
        {"x": True, "y": 0},
        {"x": [0], "y": 0},
        {"x": {"a": 1}, "y": 0},
        {"x": "abc", "y": 0},
        {"x": "nan", "y": 0},
        {"x": "inf", "y": 0},
        {"x": 10 ** 400, "y": 0},
        {"x": None, "y": None},
    ]
    for bad in bad_comps:
        comps, stats = probe(good_pad, bad)
        assert stats == {comp_key: 1}, (bad, stats)
        assert comps == [], (bad, comps)
    # 零畸形不出现 coverage 键；check_pin_mapping 透传计数。
    baseline = check_pin_mapping(SCHEMATIC, PCB, references=[])
    assert pad_key not in baseline["coverage"]
    assert comp_key not in baseline["coverage"]
    tmp = _write_tmp(
        [_qr_rec("COMPONENT", "c1", {"x": None, "y": 0})], ".epcb2")
    result = check_pin_mapping(SCHEMATIC, tmp, references=[])
    assert result["coverage"][comp_key] == 1, result["coverage"]


def test_rm_check2_float_sites_overflow_and_overlong_strings():
    # Round RM：check2 全部 float() 站点审计。rotation/angle 超大
    # int（±10**400）的 math.isfinite/float 均抛 OverflowError，
    # 此前原理图 PIN/COMPONENT 与 PCB angle 三调用方未捕获中断
    # 整批；现与 check1 RL 同款按畸形计数回退 0.0。坐标数值/
    # 字符串两站点（QS/QU/QV）已守卫：补 pin 此前未覆盖的负超大
    # int、"±1e999" 与超长数字串（float 静默溢出 inf）。
    for bad_angle in (10 ** 400, -(10 ** 400)):
        comps, stats = _qr_load([
            _qr_rec("COMPONENT", "c1",
                    {"x": 0, "y": 0, "partId": "P.1",
                     "rotation": bad_angle}),
            _qr_rec("PIN", "p1", {"x": 0, "y": 0, "partId": "P.1"}),
        ])
        assert comps[0].rotation == 0.0, comps
        assert stats == {"malformed_rotation_inputs": 1}, stats
        comps, stats = _qr_load([
            _qr_rec("COMPONENT", "c1",
                    {"x": 0, "y": 0, "partId": "P.1"}),
            _qr_rec("PIN", "p1",
                    {"x": 0, "y": 0, "partId": "P.1",
                     "rotation": bad_angle}),
        ])
        assert comps[0].pins[0].rotation == 0.0, comps
        assert stats == {"malformed_rotation_inputs": 1}, stats
        for field in ("angle", "rotation"):
            stats = {}
            pcb_comps = _load_pcb_components(_write_tmp([
                _qr_rec("COMPONENT", "c1",
                        {"x": 0, "y": 0, field: bad_angle}),
            ], ".epcb2"), stats)
            assert pcb_comps[0].angle == 0.0, pcb_comps
            assert stats == {"malformed_rotation_inputs": 1}, stats
    # 端到端：coverage 动态键透传，cli.check2 同口径、不抛错。
    sch = _write_tmp([
        _qr_rec("COMPONENT", "c1",
                {"x": 0, "y": 0, "partId": "P.1",
                 "rotation": 10 ** 400}),
        _qr_rec("ATTR", "a1", {"parentId": "c1",
                               "key": "Designator", "value": "R1"}),
    ], ".esch2")
    pcb = _write_tmp([_qr_rec("COMPONENT", "c1", {"x": 0, "y": 0})],
                     ".epcb2")
    result = check_pin_mapping(sch, pcb, references=[])
    assert result["coverage"]["malformed_rotation_inputs"] == 1, \
        result["coverage"]
    assert cli.check2(str(sch), str(pcb))["coverage"].get(
        "malformed_rotation_inputs") == 1
    # 有界安全：超大有限角（1e308 / 10**308）照常接受、不计数。
    for ok_angle in (1e308, 10 ** 308, -90):
        stats = {}
        assert check2_mod._transform_angle(ok_angle, stats) == \
            float(ok_angle)
        assert stats == {}, (ok_angle, stats)
    # 坐标两站点：负超大 int 与溢出字符串一律 None（调用方跳过计数）。
    for bad_coord in (-(10 ** 400), "1e999", "-1e999",
                      "9" * 5000, "1" + "0" * 5000):
        assert check2_mod._line_endpoint_coordinate(bad_coord) \
            is None, repr(bad_coord)[:30]
    # 原理图三调用方：LINE 超长串、PIN "1e999"、COMPONENT 负
    # 超大 int 各跳过计数一次。
    _, stats = _qr_load([
        _qr_rec("LINE", "l1",
                {"startX": "9" * 5000, "startY": 0,
                 "endX": 10, "endY": 0}),
        _qr_rec("PIN", "p1", {"x": "1e999", "y": 0, "partId": "P.1"}),
        _qr_rec("COMPONENT", "c1",
                {"x": -(10 ** 400), "y": 0, "partId": "P.1"}),
    ])
    assert stats == {
        "malformed_check2_line_endpoint_inputs": 1,
        "malformed_check2_pin_coordinate_inputs": 1,
        "malformed_check2_component_coordinate_inputs": 1}, stats
    # PCB 两调用方：PAD "-1e999"、COMPONENT 超长串各跳过计数一次。
    stats = {}
    pcb_comps = _load_pcb_components(_write_tmp([
        _qr_rec("PAD", "pad1",
                {"centerX": "-1e999", "centerY": 0, "num": "1"}),
        _qr_rec("COMPONENT", "c1", {"x": "9" * 5000, "y": 0}),
    ], ".epcb2"), stats)
    assert pcb_comps == [], pcb_comps
    assert stats == {
        "malformed_check2_pad_coordinate_inputs": 1,
        "malformed_check2_pcb_component_coordinate_inputs": 1}, stats


def test_rp_coordinate_bound_entry_clamp():
    # Round RP（step 87）：与 check1 同阈值 1e9 入口钳制，
    # 超界走既有坐标计数键整条跳过（helper 返回 None）。
    f = check2_mod._line_endpoint_coordinate
    assert f(1e9) == 1e9 and f(-1e9) == -1e9
    for bad in (1e9 + 1, -(1e9 + 1), 1e308, "-1e308"):
        assert f(bad) is None, bad


def test_th_reference_loading_malformed_sweep():
    """Round TH：pin_refs 加载面畸形（BOM/重复键/非有限常量/深嵌套）。"""
    load = check2_mod._load_references
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "refs.json"

        def run(data):
            if isinstance(data, bytes):
                path.write_bytes(data)
            else:
                path.write_text(data, encoding="utf-8")
            stats = {"reference_rows_rejected": 0,
                     "reference_pins_dropped": 0}
            return load(path, stats), stats

        refs, _ = run(b'\xef\xbb\xbf{"parts": []}')
        assert refs == []
        refs, _ = run('{"parts": []}'.encode("utf-16"))
        assert refs == []
        refs, stats = run(
            '{"parts": [{"model":"A","pins":{"1":"X","1":"Y"}}]}')
        assert refs[0].pins == {"1": "Y"}
        assert stats["reference_duplicate_keys"] == 1, stats
        refs, stats = run(
            '{"parts": [{"model":"A","pins":{"1":"X"}}], "parts": []}')
        assert refs == [] and stats["reference_duplicate_keys"] == 1
        for bad in ('{not json',
                    '{"parts": [{"model":"A","pins":{"1":NaN}}]}',
                    '{"parts": [{"model":Infinity,"pins":{"1":"X"}}]}',
                    '{"parts": ' + "[" * 100000 + "]" * 100000 + "}",
                    '{"parts": [{"model":"A","pins":{"1":1'
                    + "0" * 5000 + "}}]}"):
            try:
                run(bad)
            except ValueError:
                pass
            else:
                raise AssertionError(f"malformed refs must raise: {bad[:40]}")
        # 直传 references 列表的非有限浮点不 str() 成 nan/inf 入账。
        assert check2_mod._as_text(float("nan")) is None
        assert check2_mod._as_text(float("inf")) is None


def test_tj_symbol_footprint_mapping_sweep():
    # Round TJ：重复引脚/焊盘号、pin-pad 网络互换、双参照
    # 型号不一致、单侧重复位号、引脚号形态不猜规范化。
    pin = check2_mod._SchematicPin
    pad = check2_mod._PcbPad
    sym = check2_mod._SchematicComponent(
        "s1", "p1", "KT-0603R", "D1", 0, 0, 0, False,
        [pin("pin1", "p1", "1", "A", 0, 0, 0),
         pin("pin2", "p1", "2", "K", 10, 0, 0)])
    sym.pins[0].net = "GND"
    sym.pins[1].net = "VCC"
    pcb = check2_mod._PcbComponent(
        "b1", "D1", "KT-0603R", 0, 0, 0, False,
        {"pad1": pad("pad1", "1", "VCC", 0, 0, (0, 0)),
         "pad2": pad("pad2", "2", "GND", 10, 0, (10, 0))})
    findings = []
    check2_mod._detect_errors(sym, pcb, None, findings)
    assert [f.kind for f in findings] == ["PIN_PAD_NET_MISMATCH"] * 2, \
        findings
    # 同网（大小写差异）不报；一侧未知不猜。
    pcb.pads["pad1"].net = "gnd"
    pcb.pads["pad2"].net = None
    findings = []
    check2_mod._detect_errors(sym, pcb, None, findings)
    assert findings == [], findings
    # 重复号显式报告，不再静默后写覆盖。
    sym2 = check2_mod._SchematicComponent(
        "s1", "p1", "M", "R1", 0, 0, 0, False,
        [pin("pin1", "p1", "1", "A", 0, 0, 0),
         pin("pin2", "p1", "1", "B", 10, 0, 0),
         pin("pin3", "p1", "2", "C", 20, 0, 0)])
    pcb2 = check2_mod._PcbComponent(
        "b1", "R1", "M", 0, 0, 0, False,
        {"pad1": pad("pad1", "1", None, 0, 0, (0, 0)),
         "pad2": pad("pad2", "2", None, 10, 0, (10, 0)),
         "pad3": pad("pad3", "2", None, 20, 0, (20, 0))})
    findings = []
    check2_mod._detect_errors(sym2, pcb2, None, findings)
    assert [f.kind for f in findings] == [
        "DUPLICATE_PIN_NUMBER", "DUPLICATE_PAD_NUMBER"], findings
    # 引脚号形态 "01" 与 "1" 不猜规范化，编号不一致披露。
    sym2.pins = [pin("pin1", "p1", "01", "A", 0, 0, 0)]
    pcb2.pads = {"pad1": pad("pad1", "1", None, 0, 0, (0, 0))}
    findings = []
    check2_mod._detect_errors(sym2, pcb2, None, findings)
    assert [f.kind for f in findings] == ["PIN_PAD_NUMBER_MISMATCH"]

    def write(records, suffix):
        return _write_tmp([_join(h, b) for h, b in records], suffix)

    def schematic(designators, model_part="KT-0603R.1"):
        records = []
        for i, designator in enumerate(designators):
            records.append(({"type": "COMPONENT", "id": f"c{i}"},
                            {"partId": model_part, "x": 0, "y": 0}))
            records.append(({"type": "ATTR", "id": f"a{i}"},
                            {"parentId": f"c{i}", "key": "Designator",
                             "value": designator}))
        records.append(({"type": "PIN", "id": "pin1"},
                        {"partId": model_part, "x": -10, "y": 0}))
        records.append(({"type": "ATTR", "id": "ap1"},
                        {"parentId": "pin1", "partId": model_part,
                         "key": "Pin Number", "value": "1"}))
        records.append(({"type": "PIN", "id": "pin2"},
                        {"partId": model_part, "x": 10, "y": 0}))
        records.append(({"type": "ATTR", "id": "ap2"},
                        {"parentId": "pin2", "partId": model_part,
                         "key": "Pin Number", "value": "2"}))
        return write(records, ".esch2")

    def pcb_file(designator="D1", device="0603WAF1002T5E"):
        records = [
            ({"type": "COMPONENT", "id": "b1"}, {"x": 0, "y": 0}),
            ({"type": "ATTR", "id": "ba1"},
             {"parentId": "b1", "key": "Designator",
              "value": designator}),
            ({"type": "ATTR", "id": "ba2"},
             {"parentId": "b1", "key": "DeviceName", "value": device}),
            ({"type": "PAD", "id": "pad1"},
             {"centerX": -10, "centerY": 0, "num": "1"}),
            ({"type": "PAD", "id": "pad2"},
             {"centerX": 10, "centerY": 0, "num": "2"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "b1", "1", "pad1"])},
             {"padNet": "GND"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "b1", "2", "pad2"])},
             {"padNet": "VCC"}),
        ]
        return write(records, ".epcb2")

    # 两侧型号都在参照表且不一致 -> MODEL_MISMATCH。
    result = check_pin_mapping(schematic(["D1"]), pcb_file())
    kinds = [f["kind"] for f in result["findings"]]
    assert "MODEL_MISMATCH" in kinds, result["findings"]
    # 同型号不报；一侧不在参照表不猜形态差异。
    result = check_pin_mapping(
        schematic(["D1"]), pcb_file(device="KT-0603R"))
    assert "MODEL_MISMATCH" not in [
        f["kind"] for f in result["findings"]], result["findings"]
    result = check_pin_mapping(
        schematic(["D1"]), pcb_file(device="UNKNOWN-XYZ"))
    assert "MODEL_MISMATCH" not in [
        f["kind"] for f in result["findings"]], result["findings"]
    # 单侧重复位号（PCB 无此位号）也报告，不只进 unmatched。
    result = check_pin_mapping(
        schematic(["R1", "R1"]), pcb_file(designator="D9"))
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds == ["DUPLICATE_DESIGNATOR"], result["findings"]
    assert len(result["unmatched_schematic"]) == 2


def test_tk_auto_net_downgrade_and_model_casefold():
    # Round TK（TJ 交叉残留）：$ 自动网名 PIN_PAD_NET_MISMATCH
    # 降级 info+披露；参照查找 casefold 统一。
    pin = check2_mod._SchematicPin
    pad = check2_mod._PcbPad
    sym = check2_mod._SchematicComponent(
        "s1", "p1", "M", "D1", 0, 0, 0, False,
        [pin("pin1", "p1", "1", "A", 0, 0, 0),
         pin("pin2", "p1", "2", "K", 10, 0, 0)])
    sym.pins[0].net = "$1N1"
    sym.pins[1].net = "GND"
    pcb = check2_mod._PcbComponent(
        "b1", "D1", "M", 0, 0, 0, False,
        {"pad1": pad("pad1", "1", "$2N3", 0, 0, (0, 0)),
         "pad2": pad("pad2", "2", "VCC", 10, 0, (10, 0))})
    findings = []
    check2_mod._detect_errors(sym, pcb, None, findings)
    assert [(f.kind, f.severity) for f in findings] == [
        ("PIN_PAD_NET_MISMATCH", "info"),
        ("PIN_PAD_NET_MISMATCH", "error")], findings
    assert findings[0].detail["auto_net_name"] is True
    assert "auto_net_name" not in findings[1].detail

    def write(records, suffix):
        return _write_tmp([_join(h, b) for h, b in records], suffix)

    schematic = write([
        ({"type": "COMPONENT", "id": "c0"},
         {"partId": "kt-0603r.1", "x": 0, "y": 0}),
        ({"type": "ATTR", "id": "a0"},
         {"parentId": "c0", "key": "Designator", "value": "D1"}),
        ({"type": "PIN", "id": "pin1"},
         {"partId": "kt-0603r.1", "x": -10, "y": 0}),
        ({"type": "ATTR", "id": "ap1"},
         {"parentId": "pin1", "partId": "kt-0603r.1",
          "key": "Pin Number", "value": "1"}),
        ({"type": "PIN", "id": "pin2"},
         {"partId": "kt-0603r.1", "x": 10, "y": 0}),
        ({"type": "ATTR", "id": "ap2"},
         {"parentId": "pin2", "partId": "kt-0603r.1",
          "key": "Pin Number", "value": "2"}),
    ], ".esch2")
    pcb_file = write([
        ({"type": "COMPONENT", "id": "b1"}, {"x": 0, "y": 0}),
        ({"type": "ATTR", "id": "ba1"},
         {"parentId": "b1", "key": "Designator", "value": "D1"}),
        ({"type": "ATTR", "id": "ba2"},
         {"parentId": "b1", "key": "DeviceName",
          "value": "0603waf1002t5e"}),
        ({"type": "PAD", "id": "pad1"},
         {"centerX": -10, "centerY": 0, "num": "1"}),
        ({"type": "PAD", "id": "pad2"},
         {"centerX": 10, "centerY": 0, "num": "2"}),
        ({"type": "PAD_NET",
          "id": json.dumps(["PAD_NET", "b1", "1", "pad1"])},
         {"padNet": "GND"}),
        ({"type": "PAD_NET",
          "id": json.dumps(["PAD_NET", "b1", "2", "pad2"])},
         {"padNet": "VCC"}),
    ], ".epcb2")
    result = check_pin_mapping(schematic, pcb_file)
    kinds = [f["kind"] for f in result["findings"]]
    assert "MODEL_MISMATCH" in kinds, result["findings"]
    assert "NO_REFERENCE" not in kinds, result["findings"]



def test_tl_casefold_reference_conflict_disclosed():
    # Round TL（TK 交叉残留）：参照表 KT-0603R 与 kt-0603r
    # 并存时 fold 查找此前静默后写胜；现冲突计数披露，
    # 变体型号不猜（NO_REFERENCE），精确命中不受影响。
    refs = [
        {"model": "KT-0603R", "symmetric": False,
         "polarity_sensitive": True,
         "polarity_roles": {"A": "anode", "K": "cathode"},
         "pins": {"1": "A", "2": "K"}},
        {"model": "kt-0603r", "symmetric": False,
         "polarity_sensitive": True,
         "polarity_roles": {"A": "anode", "K": "cathode"},
         "pins": {"1": "K", "2": "A"}},
        # Round TM 计数语义：同 fold 第三型号再计 1（共 2）；
        # 完全同名重复行计 duplicate_reference_models、不进
        # 本计数。
        {"model": "Kt-0603R", "symmetric": False,
         "pins": {"1": "A", "2": "K"}},
        {"model": "KT-0603R", "symmetric": False,
         "pins": {"1": "A", "2": "K"}},
    ]
    schematic = _write_tmp([_join(h, b) for h, b in [
        ({"type": "COMPONENT", "id": "c0"},
         {"partId": "kT-0603R.1", "x": 0, "y": 0}),
        ({"type": "ATTR", "id": "a0"},
         {"parentId": "c0", "key": "Designator", "value": "D1"}),
        ({"type": "PIN", "id": "pin1"},
         {"partId": "kT-0603R.1", "x": -10, "y": 0}),
        ({"type": "ATTR", "id": "ap1"},
         {"parentId": "pin1", "partId": "kT-0603R.1",
          "key": "Pin Number", "value": "1"}),
        ({"type": "PIN", "id": "pin2"},
         {"partId": "kT-0603R.1", "x": 10, "y": 0}),
        ({"type": "ATTR", "id": "ap2"},
         {"parentId": "pin2", "partId": "kT-0603R.1",
          "key": "Pin Number", "value": "2"}),
    ]], ".esch2")
    pcb_file = _write_tmp([_join(h, b) for h, b in [
        ({"type": "COMPONENT", "id": "b1"}, {"x": 0, "y": 0}),
        ({"type": "ATTR", "id": "ba1"},
         {"parentId": "b1", "key": "Designator", "value": "D1"}),
        ({"type": "ATTR", "id": "ba2"},
         {"parentId": "b1", "key": "DeviceName",
          "value": "kT-0603R"}),
        ({"type": "PAD", "id": "pad1"},
         {"centerX": -10, "centerY": 0, "num": "1"}),
        ({"type": "PAD", "id": "pad2"},
         {"centerX": 10, "centerY": 0, "num": "2"}),
    ]], ".epcb2")
    result = check_pin_mapping(schematic, pcb_file, references=refs)
    assert result["coverage"]["casefold_reference_model_conflicts"] == 2, \
        result["coverage"]
    assert result["coverage"]["duplicate_reference_models"] == 1, \
        result["coverage"]
    kinds = [f["kind"] for f in result["findings"]]
    assert "NO_REFERENCE" in kinds, result["findings"]


def test_tm_symmetric_multiset_collapse_case_and_role_conflict():
    # Round TM：对称只豁免置换——任意网错配/同名异号多重集
    # 不一致须报；collapse 大小写变体须报；symmetric+polarity
    # 角色冲突不对称优先不报 suspect；置换形态仍零 finding。
    mod = check2_mod

    def sym(pins):
        return mod._SchematicComponent(
            "c1", "M.1", "M", "R1", 0, 0, 0, False,
            [mod._SchematicPin(f"p{n}", "M.1", n, name, 0, 0, 0, net)
             for n, name, net in pins])

    def pcb(pads):
        return mod._PcbComponent(
            "c1", "R1", "M", 0, 0, 0, False,
            {f"pad{n}": mod._PcbPad(f"pad{n}", n, net, 0, 0, (0, 0))
             for n, net in pads})

    def kinds(s, p, ref=None):
        findings = []
        mod._detect_errors(s, p, ref, findings)
        return [(f.kind, f.severity) for f in findings]

    sym_ref = mod._Reference("M", {"1": "1", "2": "2"}, True, False,
                             {}, None, "")
    assert kinds(sym([("1", "1", "VCC"), ("2", "2", "GND")]),
                 pcb([("1", "SIGA"), ("2", "SIGB")]), sym_ref) == \
        [("PIN_PAD_NET_MISMATCH", "error")]
    assert kinds(sym([("1", "1", "VCC"), ("2", "2", "GND")]),
                 pcb([("1", "GND"), ("2", "VCC")]), sym_ref) == []
    assert kinds(sym([("1", "1", "VCC"), ("2", "1", "GND")]),
                 pcb([("1", "VCC"), ("2", "GND")]), sym_ref) == \
        [("PIN_FUNCTION_MISMATCH", "error")]
    assert kinds(sym([("1", "A", "GND"), ("2", "K", "gnd")]),
                 pcb([("1", "GND"), ("2", "gnd")])) == \
        [("PIN_NET_COLLAPSE", "error")]
    conflict = mod._Reference(
        "M", {"1": "A", "2": "K"}, True, True,
        {"A": "anode", "K": "cathode"}, None, "")
    assert kinds(sym([("1", "A", "GND"), ("2", "K", "VCC")]),
                 pcb([("1", "GND"), ("2", "VCC")]), conflict) == []


def test_to_hierarchy_multi_document_scope_isolation():
    # Round TO：同 partId 符号变体按 Symbol 文档选模板，
    # pin/component id 跨文档复用不串 ATTR，跨页同坐标
    # 导线/标号不误赋网络；无选定多模板冲突计数不并集。
    def rec(kind, rid, body):
        return _join({"type": kind, "id": rid}, body)

    def symbol_doc(uuid, model, number, name, pin_x):
        return [
            rec("DOCHEAD", uuid, {"uuid": uuid}),
            rec("ATTR", "m", {"parentId": "root", "key": "Symbol",
                              "partId": "P.1", "value": model}),
            rec("PIN", "e1", {"partId": "P.1", "x": pin_x, "y": 0}),
            rec("ATTR", "n", {"parentId": "e1", "partId": "P.1",
                              "key": "Pin Number", "value": number}),
            rec("ATTR", "a", {"parentId": "e1", "partId": "P.1",
                              "key": "Pin Name", "value": name}),
        ]

    lines = []
    lines += symbol_doc("symA", "ModelA", "1", "A", 0)
    lines += symbol_doc("symB", "ModelB", "2", "B", 100)
    lines += [
        rec("DOCHEAD", "page1", {"uuid": "page1"}),
        rec("COMPONENT", "c1", {"partId": "P.1", "x": 0, "y": 0}),
        rec("ATTR", "d1", {"parentId": "c1", "key": "Designator",
                           "value": "U1"}),
        rec("ATTR", "s1", {"parentId": "c1", "key": "Symbol",
                           "value": "symA"}),
        rec("LINE", "w1", {"startX": -10, "startY": 0,
                           "endX": 10, "endY": 0}),
        rec("DOCHEAD", "page2", {"uuid": "page2"}),
        rec("COMPONENT", "c1", {"partId": "FLAG", "x": 0, "y": 0}),
        rec("ATTR", "d2", {"parentId": "c1", "key": "Designator",
                           "value": "U1"}),
        rec("ATTR", "s2", {"parentId": "c1", "key": "Symbol",
                           "value": "symB"}),
        rec("ATTR", "g2", {"parentId": "c1",
                           "key": "Global Net Name",
                           "value": "GND"}),
        rec("LINE", "w2", {"startX": -10, "startY": 0,
                           "endX": 10, "endY": 0}),
        rec("DOCHEAD", "page3", {"uuid": "page3"}),
        rec("COMPONENT", "c9", {"partId": "P.1", "x": 0, "y": 0}),
        rec("ATTR", "d9", {"parentId": "c9", "key": "Designator",
                           "value": "U9"}),
    ]
    stats = {}
    components = _load_schematic(
        _write_tmp(lines, ".esch2"), stats)
    assert [c.designator for c in components] == [
        "U1", "U1", "U9"], components
    selected = components[0]
    assert selected.model == "ModelA", selected
    assert [(p.number, p.name, p.net) for p in selected.pins] == [
        ("1", "A", None)], selected.pins
    assert components[1].model == "ModelB", components[1]
    assert components[2].pins == [], components[2]
    assert stats == {"symbol_template_conflicts": 1,
                     "symbol_model_conflicts": 1}, stats


def test_tp_net_propagation_chain_port_and_casefold():
    # Round TP：网络沿导线连通分量传播（链式导线、
    # 偏移端口引脚点、大小写变体同分量），异名冲突
    # 分量不猜、$ 自动名不参与冲突。
    def rec(kind, rid, body):
        return _join({"type": kind, "id": rid}, body)

    def comp(cid, part, x, attrs):
        out = [rec("COMPONENT", cid,
                   {"partId": part, "x": x, "y": 0})]
        for i, (key, value) in enumerate(attrs):
            out.append(rec("ATTR", f"{cid}a{i}",
                           {"parentId": cid, "key": key,
                            "value": value}))
        return out

    def pin_net(lines):
        components = _load_schematic(_write_tmp(lines, ".esch2"))
        return [p.net for c in components if c.designator
                for p in c.pins]

    base = [rec("DOCHEAD", "page1", {"uuid": "page1"}),
            rec("PIN", "pin1", {"partId": "R", "x": 0, "y": 0})]
    device = comp("c1", "R", 200, [("Designator", "R1")])
    # 链式导线：标号在第一段、引脚在相连的第二段。
    lines = (base + device
             + comp("f1", "flag", 0,
                    [("Global Net Name", "GND")])
             + [rec("LINE", "w1", {"startX": 0, "startY": 0,
                                   "endX": 100, "endY": 0}),
                rec("LINE", "w2", {"startX": 100, "startY": 0,
                                   "endX": 200, "endY": 0})])
    assert pin_net(lines) == ["GND"]
    # 偏移端口：导线穿引脚模板点（10,0）不穿原点。
    lines = (base + [rec("PIN", "pin2",
                         {"partId": "FLAG", "x": 10, "y": 0})]
             + device
             + comp("f1", "FLAG", 0,
                    [("Global Net Name", "GND")])
             + [rec("LINE", "w1", {"startX": 10, "startY": 0,
                                   "endX": 200, "endY": 0})])
    assert pin_net(lines) == ["GND"]
    # 大小写变体同分量归一；异名冲突不猜；$ 不冲突。
    for extra, expected in (("gnd", "GND"), ("VCC", None),
                            ("$1N1", "GND")):
        lines = (base + device
                 + comp("f1", "flag", 0,
                        [("Global Net Name", "GND")])
                 + comp("f2", "flag", 100,
                        [("Global Net Name", extra)])
                 + [rec("LINE", "w1",
                        {"startX": 0, "startY": 0,
                         "endX": 200, "endY": 0})])
        assert pin_net(lines) == [expected], extra


def test_tq_symbol_fallback_and_undesignated_conflict_disclosed():
    # Round TQ（TO 交叉残留）：Symbol 选定无匹配回退
    # 全部模板/型号计数披露；无位号型号冲突任选
    # 独立计数，不再静默。
    def rec(kind, rid, body):
        return _join({"type": kind, "id": rid}, body)

    def symbol_doc(uuid, model):
        return [
            rec("DOCHEAD", uuid, {"uuid": uuid}),
            rec("ATTR", "m", {"parentId": "root", "key": "Symbol",
                              "partId": "P.1", "value": model}),
            rec("PIN", "e1", {"partId": "P.1", "x": 0, "y": 0}),
            rec("ATTR", "n", {"parentId": "e1", "partId": "P.1",
                              "key": "Pin Number", "value": "1"}),
        ]

    lines = symbol_doc("symA", "ModelA") + symbol_doc("symB", "ModelB")
    lines += [
        rec("DOCHEAD", "page1", {"uuid": "page1"}),
        # 选定不存在的符号：回退全部模板（冲突不并集）
        # 与全部型号（冲突），两回退计数。
        rec("COMPONENT", "c1", {"partId": "P.1", "x": 0, "y": 0}),
        rec("ATTR", "d1", {"parentId": "c1", "key": "Designator",
                           "value": "U1"}),
        rec("ATTR", "s1", {"parentId": "c1", "key": "Symbol",
                           "value": "symMissing"}),
        # 无位号：型号冲突任选计数。
        rec("COMPONENT", "c2", {"partId": "P.1", "x": 0, "y": 0}),
    ]
    stats = {}
    components = _load_schematic(_write_tmp(lines, ".esch2"), stats)
    assert stats["symbol_template_fallbacks"] == 1, stats
    assert stats["symbol_model_fallbacks"] == 1, stats
    assert stats["symbol_model_conflicts_undesignated"] == 1, stats
    assert [pin.number for pin in components[0].pins] == ["1"]


def test_tr_hierarchy_sheet_port_net_propagation():
    # Round TR：带位号层次符号原点未附着、引脚附着
    # 时网络此前不传播（pin.net 静默 None）；原点附
    # 着时只取原点，器件引脚异网不被标号命名。
    def rec(kind, rid, body):
        return _join({"type": kind, "id": rid}, body)

    def comp(cid, part, x, attrs):
        out = [rec("COMPONENT", cid,
                   {"partId": part, "x": x, "y": 0})]
        for i, (key, value) in enumerate(attrs):
            out.append(rec("ATTR", f"{cid}a{i}",
                           {"parentId": cid, "key": key,
                            "value": value}))
        return out

    base = [rec("DOCHEAD", "p1", {"uuid": "p1"}),
            rec("PIN", "pin1", {"partId": "SHEET", "x": 10, "y": 0}),
            rec("PIN", "pin2", {"partId": "R", "x": 0, "y": 0})]
    sheet = comp("s1", "SHEET", 0,
                 [("Designator", "S1"),
                  ("Global Net Name", "SIG")])
    device = comp("c1", "R", 200, [("Designator", "R1")])
    lines = base + sheet + device + [
        rec("LINE", "w1", {"startX": 10, "startY": 0,
                           "endX": 200, "endY": 0})]
    components = _load_schematic(_write_tmp(lines, ".esch2"))
    assert [(c.designator, [pin.net for pin in c.pins])
            for c in components] == [
                ("S1", ["SIG"]), ("R1", ["SIG"])], components
    # 原点附着：标号只命名原点分量，引脚分量不命名。
    lines = base + sheet + device + [
        rec("LINE", "w1", {"startX": 0, "startY": 0,
                           "endX": 0, "endY": 50}),
        rec("LINE", "w2", {"startX": 10, "startY": 0,
                           "endX": 200, "endY": 0})]
    components = _load_schematic(_write_tmp(lines, ".esch2"))
    assert [(c.designator, [pin.net for pin in c.pins])
            for c in components] == [
                ("S1", [None]), ("R1", [None])], components



def test_uu_cli_check2_kicad_pcb_routing():
    # Round UU：cli check2 PCB 侧 .kicad_pcb 此前
    # 落入记录解析，器件静默为零、matched=0 只带
    # malformed_record_lines。现按位号/焊盘号路由
    # 进同一对账：footprint 位号配对、pad id 为焊
    # 盘号、pad net 对账、value 为型号。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
            '(net 0 "") (net 1 "GND") (net 2 "VCC") ')

    def board(text):
        return _write_tmp([head + text + ")"], ".kicad_pcb")

    def footprint(ref, value, pads, x=0):
        pad_text = "".join(
            f'(pad "{num}" smd rect (at {x + i} 0) '
            f'(size 1 1) (net {net} "{name}") '
            f'(layers "F.Cu"))'
            for i, (num, net, name) in enumerate(pads))
        return (f'(footprint "PKG" (layer "F.Cu") '
                f'(at {x} 0) '
                f'(fp_text reference "{ref}" (at {x} -2)) '
                f'(fp_text value "{value}" (at {x} 2)) '
                f'{pad_text})')

    path = board(
        footprint("R1", "0603WAF1002T5E",
                  [("1", 2, "VCC"), ("2", 1, "GND")])
        + footprint("D1", "KT-0603R",
                    [("1", 2, "VCC"), ("2", 1, "GND")], x=10)
        # 无焊盘封装入账 unmatched；无位号封装不猜。
        + footprint("TP1", "TEST", [], x=20)
        + '(footprint "PKG" (layer "F.Cu") (at 30 0) '
          '(pad "1" smd rect (at 30 0) (size 1 1) '
          '(net 1 "GND") (layers "F.Cu")))')
    result = cli.check2(str(SCHEMATIC), str(path))
    assert "malformed_record_lines" not in result["coverage"]
    assert result["matched"] == 2, result["summary"]
    by_ref = {c["designator"]: c for c in result["components"]}
    assert by_ref["R1"]["pcb_model"] == "0603WAF1002T5E"
    assert [(p["number"], p["net"])
            for p in by_ref["R1"]["pcb_pads"]] == [
                ("1", "VCC"), ("2", "GND")]
    assert [(p["number"], p["net"])
            for p in by_ref["D1"]["pcb_pads"]] == [
                ("1", "VCC"), ("2", "GND")]
    assert {u["designator"]
            for u in result["unmatched_pcb"]} == {"TP1", None}
    # 同位号多实例焊盘不并组：重复位号走既有
    # DUPLICATE_DESIGNATOR，实例焊盘各自归属。
    dup = board(
        footprint("R1", "0603WAF1002T5E", [("1", 2, "VCC")])
        + footprint("R1", "0603WAF1002T5E",
                    [("2", 1, "GND")], x=10))
    components = _load_pcb_components(dup)
    assert [[pad.number for pad in c.pads.values()]
            for c in components] == [["1"], ["2"]]
    result = cli.check2(str(SCHEMATIC), str(dup))
    assert [f["kind"] for f in result["findings"]
            if f["kind"] == "DUPLICATE_DESIGNATOR"]
    # 同封装重复焊盘号保留两条，DUPLICATE_PAD_NUMBER
    # 可检（此前按 pad id 建 dict 会静默覆盖）。
    dup_pad = board(footprint(
        "R1", "0603WAF1002T5E",
        [("1", 2, "VCC"), ("1", 1, "GND"), ("2", 1, "GND")]))
    result = cli.check2(str(SCHEMATIC), str(dup_pad))
    assert [f["kind"] for f in result["findings"]
            if f["kind"] == "DUPLICATE_PAD_NUMBER"]
    # property Reference/Value 形态同口径。
    prop = board(
        '(footprint "PKG" (layer "F.Cu") (at 0 0) '
        '(property "Reference" "R1") '
        '(property "Value" "0603WAF1002T5E") '
        '(pad "1" smd rect (at 0 0) (size 1 1) '
        '(net 2 "VCC") (layers "F.Cu")))')
    components = _load_pcb_components(prop)
    assert [(c.designator, c.model) for c in components] == [
        ("R1", "0603WAF1002T5E")]
    # UT 交叉残留：check4 pad_id 纳入位号/实例/
    # 层唯一，同封装多实例同号焊盘尺寸核查去重
    # 不再碰撞；via drill=0 孔径不回退外径。
    from geotruth import check4 as check4_mod
    multi = board(
        footprint("U1", "A", [("1", 2, "VCC")])
        + footprint("U2", "A", [("1", 2, "VCC")], x=10)
        + '(via (at 20 0) (size 0.8) (drill 0) '
          '(layers "F.Cu" "B.Cu") (net 1))'
        + '(via (at 25 0) (size 0.8) '
          '(layers "F.Cu" "B.Cu") (net 1))')
    model = check4_mod.load_pcb(str(multi))
    pad_ids = [pad.pad_id for pad in model.pads]
    assert len(pad_ids) == len(set(pad_ids)) == 2, pad_ids
    assert pad_ids[0].startswith("pad:U1:0:")
    assert pad_ids[1].startswith("pad:U2:1:")
    via_holes = [hole for hole in model.holes
                 if hole[0] == ""]
    assert [hole[3] for hole in via_holes] == [0.0, 0.8]
    # UT 交叉残留：类型回退绑 header_type↔层名，
    # B.Cu 标 top 时 TopLayer 头不误映射，F.Cu
    # 标 top 照常映射；bottom 同理绑 bcu。
    def map_layer(layer_name, layers):
        gerber = check4_mod.GerberLayer(
            path="", display_name="", units="mm",
            decimal_places=6, apertures={},
            pad_strokes=(), pad_section_present=False,
            layer_name=layer_name)
        pcb_model = check4_mod.PcbModel(
            path="", components={}, pads=[], holes=[],
            layers=layers)
        return check4_mod._map_copper_layer(
            pcb_model, gerber)[0]
    assert map_layer("TopLayer", {
        "31": {"layerType": "top",
               "layerName": "B.Cu"}}) is None
    assert map_layer("TopLayer", {
        "0": {"layerType": "top",
              "layerName": "F.Cu"}}) == "0"
    assert map_layer("BottomLayer", {
        "0": {"layerType": "bottom",
              "layerName": "F.Cu"}}) is None
    assert map_layer("BottomLayer", {
        "31": {"layerType": "bottom",
               "layerName": "B.Cu"}}) == "31"

    # UU 交叉残留（Round UV）：check2 KiCad 路径
    # board 畸形/冲突计数回填 coverage；local 反
    # 旋转/反镜像；位号冲突计数口径（同形态重复
    # 异值同计、逐后续异值计一、大小写敏感、
    # 同值重复不计、首声明胜）。
    conflict = board(
        '(footprint "PKG" (layer "F.Cu") (at 0 0 90) '
        '(fp_text reference "R1" (at 0 -2)) '
        '(fp_text reference "R2" (at 0 -2)) '
        '(property "Reference" "r1") '
        '(property "Reference" "R1") '
        '(fp_text value "0603WAF1002T5E" (at 0 2)) '
        '(pad "1" smd rect (at 0 1) (size 1 1) '
        '(net 2 "VCC") (layers "F.Cu")) '
        '(pad "2" smd rect (at 0 -1) (size 1 1) '
        '(net 1 "GND") (layers "F.Cu")))')
    result = cli.check2(str(SCHEMATIC), str(conflict))
    # R2 异值 + r1 大小写异值计二，R1 同值不计。
    assert result["coverage"][
        "footprint_reference_conflict_count"] == 2, result
    components = _load_pcb_components(conflict)
    assert components[0].designator == "R1"
    # 旋转 90 度：板面偏移 (0,1)/(0,-1) 反旋转为
    # 局部 (1,0)/(-1,0)；center 仍板面坐标。
    locals_ = [(round(p.local_x, 6), round(p.local_y, 6))
               for p in components[0].pads.values()]
    assert locals_ == [(1.0, 0.0), (-1.0, 0.0)], locals_
    centers = [p.center for p in components[0].pads.values()]
    assert centers == [(0.0, 1.0), (0.0, -1.0)], centers
    # B.Cu 镜像：板面偏移 (1,1) 反镜像局部 (1,-1)。
    mirrored = board(
        '(footprint "PKG" (layer "B.Cu") (at 10 10) '
        '(fp_text reference "R1" (at 10 8)) '
        '(pad "1" smd rect (at 11 11) (size 1 1) '
        '(net 2 "VCC") (layers "B.Cu")))')
    components = _load_pcb_components(mirrored)
    pad = next(iter(components[0].pads.values()))
    assert (pad.local_x, pad.local_y) == (1.0, -1.0), pad


def test_uw_cli_check2_kicad_sch_routing():
    # Round UW：cli check2 原理图侧 KiCad
    # .kicad_sch 路由。此前整页落入记录解析、
    # 器件静默为零 matched=0（两脚网络与焊盘
    # 全交换亦零 finding）。现直解 lib_symbols
    # 引脚编号/名称、实例位号/型号、wire/label
    # 网络传播进同一对账：交换网络报两条
    # PIN_PAD_NET_MISMATCH，bus/sheet 计数披露，
    # 畸形根节点 ValueError 不静默。
    sch = (
        '(kicad_sch (version 20230121) (lib_symbols '
        '(symbol "Device:R" (symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "A") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "B") (number "2"))))) '
        '(symbol (lib_id "Device:R") (at 100 100 0) '
        '(unit 1) (property "Reference" "R1") '
        '(property "Value" "10k")) '
        '(wire (pts (xy 100 96.19) (xy 100 90))) '
        '(label "GND" (at 100 90 0)) '
        '(wire (pts (xy 100 103.81) (xy 100 110))) '
        '(label "VCC" (at 100 110 0)) '
        '(bus (pts (xy 0 0) (xy 10 0))) '
        '(sheet (at 200 200) (size 20 20)))')
    pcb = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal)) '
        '(net 0 "") (net 1 "GND") (net 2 "VCC") '
        '(footprint "R_0603" (layer "F.Cu") (at 10 10) '
        '(fp_text reference "R1" (at 0 0) '
        '(layer "F.SilkS")) '
        '(fp_text value "10k" (at 0 1) (layer "F.Fab")) '
        '(pad "1" smd rect (at -0.8 0) (size 0.8 0.95) '
        '(layers "F.Cu") (net 2 "VCC")) '
        '(pad "2" smd rect (at 0.8 0) (size 0.8 0.95) '
        '(layers "F.Cu") (net 1 "GND"))))')
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "probe.kicad_sch"
        pp = Path(tmp) / "probe.kicad_pcb"
        sp.write_text(sch, encoding="utf-8")
        pp.write_text(pcb, encoding="utf-8")
        result = cli.check2(str(sp), str(pp))
    assert result["matched"] == 1, result
    assert result["unmatched_pcb"] == []
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds.count("PIN_PAD_NET_MISMATCH") == 2, result
    pins = result["components"][0]["symbol_pins"]
    assert [(pin["number"], pin["name"], pin["net"])
            for pin in pins] == [
        ("1", "A", "GND"), ("2", "B", "VCC")], pins
    assert "malformed_record_lines" not in result["coverage"]
    assert result["coverage"]["kicad_sch_bus_segments"] == 1
    assert result["coverage"][
        "kicad_sch_sheet_instances"] == 1
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "bad.kicad_sch"
        pp = Path(tmp) / "probe.kicad_pcb"
        sp.write_text("(kicad_pcb (version 1))",
                      encoding="utf-8")
        pp.write_text(pcb, encoding="utf-8")
        try:
            cli.check2(str(sp), str(pp))
        except ValueError:
            pass
        else:
            raise AssertionError("bad root must raise")


def test_vk_footprint_datasheet_property_model_arbitration():
    # Round VK：KiCad 电源/普通符号 Footprint/
    # Datasheet property 重复畸形与 check2 型号
    # 仲裁。合成证明改前：原理图 Footprint 声明
    # 0805、PCB 落 0603 且 Value 一致时零
    # finding 静默假绿；Datasheet 解析入表无
    # 出口；property 未知附属节点静默；PCB 侧
    # Value 重复异值首个静默胜、封装名空白原
    # 样入表。现 FOOTPRINT_MISMATCH 对账（一侧
    # 无 Lib: 前缀只比名段、两侧有前缀全名比、
    # 一侧缺失不报），Datasheet 入 scan/check2
    # 摘要动态披露，未知附属节点计畸形，PCB
    # 侧冲突计 footprint_property_conflict_count。
    lib = ('(lib_symbols (symbol "Device:R" '
           '(symbol "R_1_1" (pin passive line '
           '(at 0 3.81 270) (length 2.54) '
           '(name "~") (number "1")) '
           '(pin passive line (at 0 -3.81 90) '
           '(length 2.54) (name "~") '
           '(number "2"))))) ')
    wire = ('(wire (pts (xy 100 96.19) (xy 100 90))) '
            '(label "GND" (at 100 90 0)) '
            '(wire (pts (xy 100 103.81) (xy 100 110))) '
            '(label "VCC" (at 100 110 0)) ')

    def run(sch_fp, pcb_name, pcb_props=None):
        props = ('(property "Reference" "R1") '
                 '(property "Value" "10k") '
                 f'(property "Footprint" "{sch_fp}") '
                 '(property "Datasheet" "r.pdf")')
        sch = (f'(kicad_sch (version 20230121) {lib}'
               f'(symbol (lib_id "Device:R") '
               f'(at 100 100 0) (unit 1) {props}) '
               f'{wire})')
        if pcb_props is None:
            pcb_props = ('(property "Reference" "R1") '
                         '(property "Value" "10k")')
        pcb = f"""(kicad_pcb (version 20221018)
         (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
         (net 0 "") (net 1 "GND") (net 2 "VCC")
         (footprint "{pcb_name}" (layer "F.Cu")
          (at 100 100) {pcb_props}
          (pad "1" smd rect (at -0.8 0)
           (size 0.8 0.8) (layers "F.Cu")
           (net 1 "GND"))
          (pad "2" smd rect (at 0.8 0)
           (size 0.8 0.8) (layers "F.Cu")
           (net 2 "VCC"))))"""
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return (cli.check2(str(sp), str(pp)),
                    cli.scan(str(sp)))

    # 声明 0805 落 0603：FOOTPRINT_MISMATCH。
    result, scan = run(
        "Resistor_SMD:R_0805_2012Metric",
        "Resistor_SMD:R_0603_1608Metric")
    kinds = [f["kind"] for f in result["findings"]]
    assert "FOOTPRINT_MISMATCH" in kinds, result
    comp = result["components"][0]
    assert comp["schematic_footprint"] == \
        "Resistor_SMD:R_0805_2012Metric"
    assert comp["pcb_footprint"] == \
        "Resistor_SMD:R_0603_1608Metric"
    assert comp["datasheet"] == "r.pdf"
    assert scan["placements"][0]["datasheet"] == "r.pdf"
    # 同名/一侧无前缀/空白形态不误报。
    for sch_fp, pcb_name in (
            ("Resistor_SMD:R_0603_1608Metric",
             "Resistor_SMD:R_0603_1608Metric"),
            ("R_0603_1608Metric",
             "Resistor_SMD:R_0603_1608Metric"),
            ("Resistor_SMD:R_0603_1608Metric",
             "R_0603_1608Metric"),
            ("", "Resistor_SMD:R_0603_1608Metric")):
        result, _scan = run(sch_fp, pcb_name)
        assert "FOOTPRINT_MISMATCH" not in [
            f["kind"] for f in result["findings"]], \
            (sch_fp, pcb_name, result)
    # 同名异库报；PCB 名空白归一+冲突计数，
    # Value 重复异值同计、首声明胜。
    result, _scan = run(
        "LibA:R_0603", " LibB:R_0603 ",
        pcb_props='(property "Reference" "R1") '
                  '(property "Value" "10k") '
                  '(property "Value" "20k") '
                  '(property "Datasheet" "a.pdf") '
                  '(property "Datasheet" "b.pdf")')
    assert "FOOTPRINT_MISMATCH" in [
        f["kind"] for f in result["findings"]]
    assert result["coverage"][
        "footprint_property_conflict_count"] == 3, result
    assert result["components"][0]["pcb_model"] == "10k"
    # property 未知附属节点计畸形，合法 id/at/
    # effects 零计数（check1 同账）。
    sch = (f'(kicad_sch (version 20230121) {lib}'
           '(symbol (lib_id "Device:R") (at 100 100 0) '
           '(unit 1) (property "Reference" "R1" '
           '(id 0) (at 100 95 0) '
           '(effects (font (face "KiCad Font") (size 1.27 1.27) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no))) '
           '(property "Footprint" "Lib:R" '
           '(bogus_node 1)) '
           f'(property "Datasheet" "r.pdf")) {wire})')
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "a.kicad_sch"
        sp.write_text(sch, encoding="utf-8")
        result1 = cli.check1(str(sp))
    assert result1["kicad_sch_malformed_properties"] == 1



def test_vl_description_lib_property_fallback_arbitration():
    # Round VL：KiCad 电源符号 Description
    # property 与 lib 符号描述/型号回退仲裁。
    # 合成证明改前：lib 带 Value/Footprint/
    # Datasheet/Description 默认、实例全省略时
    # 型号/封装仲裁整段跳过静默假绿（声明
    # 0805 落 0603 零 finding），电源实例省略
    # Value 时 lib 网名 GND 不传播计
    # power_without_net_name，Description 解析
    # 入表无出口。现实例非空胜、空/缺失回退
    # lib 默认（Reference 前缀模板不回退），
    # Description 入 scan/check2 摘要动态披露，
    # lib property 畸形/重复同实例口径计数。
    lib = ('(lib_symbols '
           '(symbol "Device:R" '
           '(property "Reference" "R") '
           '(property "Value" "10k") '
           '(property "Footprint" "Lib:R_0805") '
           '(property "Datasheet" "lib.pdf") '
           '(property "Description" "lib resistor") '
           '(symbol "R_1_1" (pin passive line '
           '(at 0 3.81 270) (length 2.54) '
           '(name "~") (number "1")) '
           '(pin passive line (at 0 -3.81 90) '
           '(length 2.54) (name "~") '
           '(number "2")))) '
           '(symbol "power:GND" '
           '(property "Reference" "#PWR") '
           '(property "Value" "GND") '
           '(property "Description" "ground") '
           '(symbol "GND_1_1" (pin power_in line '
           '(at 0 0 270) (length 0) (name "GND") '
           '(number "1"))))) ')
    wire = ('(wire (pts (xy 100 96.19) (xy 100 90))) '
            '(label "GND" (at 100 90 0)) '
            '(wire (pts (xy 100 103.81) (xy 100 110))) '
            '(label "VCC" (at 100 110 0)) '
            '(wire (pts (xy 50 50) (xy 50 40))) '
            '(label "GND" (at 50 40 0))')
    pcb = """(kicad_pcb (version 20221018)
     (layers (0 "F.Cu" signal) (31 "B.Cu" signal))
     (net 0 "") (net 1 "GND") (net 2 "VCC")
     (footprint "Lib:R_0603" (layer "F.Cu")
      (at 100 100) (property "Reference" "R1")
      (property "Value" "20k")
      (pad "1" smd rect (at -0.8 0)
       (size 0.8 0.8) (layers "F.Cu") (net 2 "VCC"))
      (pad "2" smd rect (at 0.8 0)
       (size 0.8 0.8) (layers "F.Cu") (net 2 "VCC"))))"""

    def run(inst_props):
        sch = (f'(kicad_sch (version 20230121) {lib}'
               '(symbol (lib_id "Device:R") '
               f'(at 100 100 0) (unit 1) {inst_props}) '
               '(symbol (lib_id "power:GND") '
               '(at 50 50 0) (unit 1) '
               '(property "Reference" "#PWR01")) '
               f'{wire})')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return (cli.check2(str(sp), str(pp)),
                    cli.check1(str(sp)), cli.scan(str(sp)))

    # 实例全省略：lib 默认回退，封装仲裁生效，
    # 电源网名传播，Description 双出口披露。
    result, result1, scan = run(
        '(property "Reference" "R1")')
    assert "FOOTPRINT_MISMATCH" in [
        f["kind"] for f in result["findings"]], result
    comp = result["components"][0]
    assert comp["schematic_model"] == "10k"
    assert comp["schematic_footprint"] == "Lib:R_0805"
    assert comp["datasheet"] == "lib.pdf"
    assert comp["description"] == "lib resistor"
    assert "kicad_sch_power_without_net_name" not in \
        result["coverage"]
    assert "kicad_sch_power_without_net_name" not in result1
    place = scan["placements"][0]
    assert place["value"] == "10k"
    assert place["footprint"] == "Lib:R_0805"
    assert place["description"] == "lib resistor"
    assert scan["placements"][1]["value"] == "GND"
    assert scan["placements"][1]["description"] == "ground"
    # 实例非空胜 lib 默认；实例空值回退。
    result, _r1, scan = run(
        '(property "Reference" "R1") '
        '(property "Value" "") '
        '(property "Footprint" "Lib:R_0603") '
        '(property "Description" "inst desc")')
    assert "FOOTPRINT_MISMATCH" not in [
        f["kind"] for f in result["findings"]]
    assert result["components"][0][
        "schematic_model"] == "10k"
    assert result["components"][0][
        "description"] == "inst desc"
    assert scan["placements"][0][
        "description"] == "inst desc"

def test_vm_ki_keywords_alternate_pin_function_arbitration():
    # Round VM：KiCad lib 符号 ki_keywords 与
    # alternate pin-function 回退仲裁。合成证
    # 明改前：ki_keywords 解析入表无出口、实例
    # 省略不回退 lib；实例 (pin "1" (alternate
    # "ADC1")) 整段忽略，check2 恒报基础名
    # GPIO1，参照期望 ADC1 误报 PIN_FUNCTION_
    # MISMATCH。现 ki_keywords 实例非空胜、空/
    # 缺失回退 lib 并入 scan/check2 摘要；合法
    # alternate 选择替代基础名入功能对账，lib
    # alternate 畸形/重复、实例选择重复/未知逐
    # 项计 malformed_pin_alternates。VL 交叉残
    # 留：lib_id 未注册逐实例计数披露（原点回
    # 退不再静默）；property 直挂 (hide yes)/
    # (show_name yes) 合法形态不计 malformed。
    lib = ('(lib_symbols (symbol "MCU:X" '
           '(property "Reference" "U") '
           '(property "Value" "MCU") '
           '(property "Footprint" "QFN") '
           '(property "ki_keywords" "mcu gpio adc") '
           '(symbol "X_1_1" '
           '(pin bidirectional line (at -5 0 0) '
           '(length 2.54) (name "GPIO1") '
           '(number "1") '
           '(alternate "ADC1" input line) '
           '(alternate "PWM1" output line) '
           '(alternate "ADC1" input line) '
           '(alternate "BROKEN" input)) '
           '(pin power_in line (at 5 0 180) '
           '(length 2.54) (name "GND") '
           '(number "2"))))) ')
    pcb = """(kicad_pcb (version 20221018)
     (layers (0 "F.Cu" signal)) (net 0 "") (net 1 "GND")
     (net 2 "VCC") (footprint "QFN" (layer "F.Cu") (at 100 100)
      (property "Reference" "U1")
      (property "Value" "MCU")
      (pad "1" smd rect (at -1 0) (size 0.5 0.5)
       (layers "F.Cu") (net 2 "VCC"))
      (pad "2" smd rect (at 1 0) (size 0.5 0.5)
       (layers "F.Cu") (net 1 "GND"))))"""
    refs = [{"model": "MCU",
             "pins": {"1": "ADC1", "2": "GND"}}]

    def run(inst):
        sch = (f'(kicad_sch (version 20230121) {lib}'
               f'(symbol (lib_id "MCU:X") (at 100 100 0) '
               f'(unit 1) {inst})'
               '(symbol (lib_id "Missing:X") '
               '(at 150 100 0) (unit 1) '
               '(property "Reference" "U2")))')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return (check_pin_mapping(str(sp), str(pp),
                               references=refs),
                    cli.check1(str(sp)), cli.scan(str(sp)))

    result, result1, scan = run(
        '(property "Reference" "U1" (hide yes) '
        '(show_name yes)) '
        '(pin "1" (uuid "u1") (alternate "ADC1"))')
    assert result["findings"] == [], result
    comp = result["components"][0]
    assert comp["symbol_pins"][0]["name"] == "ADC1"
    assert comp["ki_keywords"] == "mcu gpio adc"
    assert scan["placements"][0]["ki_keywords"] == \
        "mcu gpio adc"
    # lib alternate 畸形 2（重复 ADC1、BROKEN 缺
    # 图形样式）三路同账；未注册 lib_id 计 1。
    for out in (result["coverage"], result1, scan):
        assert out[
            "kicad_sch_malformed_pin_alternates"] == 2, out
        assert out["kicad_sch_unregistered_lib_ids"] == 1
    assert "kicad_sch_malformed_properties" not in result1
    # 实例 ki_keywords 非空胜；首选未知计 1
    # 不阻断次选合法（VN，VM 交叉残留统一
    # 仲裁），PWM1 胜入功能对账。
    result, result1, scan = run(
        '(property "Reference" "U1") '
        '(property "ki_keywords" "inst kw") '
        '(pin "1" (alternate "BOGUS")) '
        '(pin "1" (alternate "PWM1"))')
    assert result["components"][0]["ki_keywords"] == \
        "inst kw"
    assert scan["placements"][0]["ki_keywords"] == \
        "inst kw"
    assert result["components"][0][
        "symbol_pins"][0]["name"] == "PWM1"
    assert "PIN_FUNCTION_MISMATCH" in [
        f["kind"] for f in result["findings"]]
    for out in (result["coverage"], result1, scan):
        assert out[
            "kicad_sch_malformed_pin_alternates"] == 3, out


def test_vn_ki_fp_filters_locked_description_arbitration():
    # Round VN：KiCad lib ki_fp_filters/
    # ki_locked/ki_description 保留 property
    # 回退与 footprint 过滤器匹配仲裁。合成证
    # 明改前：三名不在已知名集（异写不归一、
    # 不计数），解析入表无出口，声明过滤器
    # R_0603*/R_0805* 而落板 LQFP-48 整段静
    # 默。现实例非空胜、空/缺失回退 lib，
    # ki_locked 存在即锁定，scan/check2 摘要
    # 动态披露；实际封装（PCB 优先）不在任
    # 一通配模式内报 FOOTPRINT_FILTER_
    # MISMATCH，无声明/两侧皆缺不猜。
    lib = ('(lib_symbols (symbol "Device:R" '
           '(property "Reference" "R") '
           '(property "Value" "10k") '
           '(property "Footprint" "Resistor_SMD:R_0603") '
           '(property "ki_fp_filters" "R_0603* R_0805*") '
           '(property "ki_locked" "") '
           '(property "ki_description" "chip resistor") '
           '(symbol "R_1_1" '
           '(pin passive line (at 0 0 0) (length 1) '
           '(name "~") (number "1")) '
           '(pin passive line (at 0 5 0) (length 1) '
           '(name "~") (number "2"))))) ')

    def run(inst, pcb_fp):
        sch = (f'(kicad_sch (version 20230121) {lib}'
               f'(symbol (lib_id "Device:R") '
               f'(at 100 100 0) (unit 1) {inst})'
               ')')
        pcb = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (net 2 "VCC") '
            f'(footprint "{pcb_fp}" (layer "F.Cu") '
            '(at 100 100) '
            '(property "Reference" "R1") '
            '(property "Value" "10k") '
            '(pad "1" smd rect (at -1 0) (size 0.5 0.5) '
            '(layers "F.Cu") (net 2 "VCC")) '
            '(pad "2" smd rect (at 1 0) (size 0.5 0.5) '
            '(layers "F.Cu") (net 1 "GND"))))')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return (check_pin_mapping(str(sp), str(pp)),
                    cli.scan(str(sp)))

    # lib 回退 + 落板封装越界：过滤器不匹配
    # 与封装不一致分开报，摘要/scan 三键披露。
    result, scan = run('(property "Reference" "R1")',
                       "Package_QFP:LQFP-48")
    kinds = [f["kind"] for f in result["findings"]]
    assert "FOOTPRINT_FILTER_MISMATCH" in kinds, result
    assert "FOOTPRINT_MISMATCH" in kinds
    detail = next(f["detail"] for f in result["findings"]
                  if f["kind"]
                  == "FOOTPRINT_FILTER_MISMATCH")
    assert detail["footprint_source"] == "pcb"
    assert detail["ki_locked"] is True
    comp = result["components"][0]
    assert comp["ki_fp_filters"] == "R_0603* R_0805*"
    assert comp["ki_locked"] is True
    assert comp["ki_description"] == "chip resistor"
    place = scan["placements"][0]
    assert place["ki_fp_filters"] == "R_0603* R_0805*"
    assert place["ki_locked"] is True
    assert place["ki_description"] == "chip resistor"
    # 模式命中名段（带库前缀、大小写不敏感）：
    # 零过滤器 finding。
    result, _scan = run('(property "Reference" "R1")',
                        "Resistor_SMD:r_0805_2012metric")
    assert "FOOTPRINT_FILTER_MISMATCH" not in [
        f["kind"] for f in result["findings"]]
    # 实例过滤器非空胜 lib：实例放宽后 LQFP
    # 命中，不报；实例空值回退 lib 照报。
    result, _scan = run(
        '(property "Reference" "R1") '
        '(property "ki_fp_filters" "LQFP*")',
        "Package_QFP:LQFP-48")
    assert "FOOTPRINT_FILTER_MISMATCH" not in [
        f["kind"] for f in result["findings"]]
    assert result["components"][0][
        "ki_fp_filters"] == "LQFP*"
    result, _scan = run(
        '(property "Reference" "R1") '
        '(property "ki_fp_filters" "")',
        "Package_QFP:LQFP-48")
    assert "FOOTPRINT_FILTER_MISMATCH" in [
        f["kind"] for f in result["findings"]]


def test_vn_vm_residual_pin_unknown_empty_lib_id_arbitration():
    # VM 交叉验证窄残留（Round VN）：
    # 1 实例 pin 未知子节点计数口径明示：无
    #   alternate 的 pin 内未知子节点/裸 token
    #   照常计数（与 docstring 对齐），普通
    #   pin（仅 uuid）不计数；
    # 2 空/缺失 lib_id 回退计 unregistered
    #   （此前守卫短路零信号）；
    # 3 首选未知时次选合法胜（首选未知计数、
    #   不阻断），胜者后多余候选计数。
    lib = ('(lib_symbols (symbol "MCU:X" '
           '(property "Reference" "U") '
           '(symbol "X_1_1" '
           '(pin bidirectional line (at -5 0 0) '
           '(length 2.54) (name "GPIO1") '
           '(number "1") '
           '(alternate "ADC1" input line) '
           '(alternate "PWM1" output line))))) ')

    def run(body):
        sch = (f'(kicad_sch (version 20230121) {lib}'
               f'{body})')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            sp.write_text(sch, encoding="utf-8")
            return cli.check1(str(sp)), cli.scan(str(sp))

    def inst(pin):
        return ('(symbol (lib_id "MCU:X") '
                '(at 100 100 0) (unit 1) '
                '(property "Reference" "U1") '
                + pin + ')')

    result1, scan = run(inst('(pin "1" (uuid "u"))'))
    assert "kicad_sch_malformed_pin_alternates" \
        not in result1
    for pin in ('(pin "1" (uuid "u") (bogus 1))',
                '(pin "1" bogus)'):
        result1, scan = run(inst(pin))
        assert result1[
            "kicad_sch_malformed_pin_alternates"] == 1
        assert scan[
            "kicad_sch_malformed_pin_alternates"] == 1
    for body in (
            '(symbol (lib_id "") (at 10 10 0) '
            '(property "Reference" "R1"))',
            '(symbol (at 10 10 0) '
            '(property "Reference" "R1"))'):
        result1, scan = run(body)
        assert result1[
            "kicad_sch_unregistered_lib_ids"] == 1
        assert scan[
            "kicad_sch_unregistered_lib_ids"] == 1
    # 首选未知、次选合法：未知计 1，合法胜
    # （功能名经 check2 摘要验证见 VM 测试
    # 更新）；胜者后多余候选再计 1。
    result1, scan = run(inst(
        '(pin "1" (alternate "BOGUS")) '
        '(pin "1" (alternate "PWM1"))'))
    assert result1[
        "kicad_sch_malformed_pin_alternates"] == 1
    result1, scan = run(inst(
        '(pin "1" (alternate "PWM1")) '
        '(pin "1" (alternate "ADC1"))'))
    assert result1[
        "kicad_sch_malformed_pin_alternates"] == 1


def test_vo_footprint_empty_ki_locked_arbitration():
    # Round VO：KiCad 符号 Footprint 空值与
    # ki_locked 锁定仲裁。合成证明改前：
    # ki_locked + 原理图封装空（实例空白/lib
    # 空）+ PCB 封装空整段静默（仅
    # NO_REFERENCE），锁定空指派与过滤器无
    # 目标均假绿；锁定下封装不一致 detail 无
    # ki_locked。现锁定/过滤器声明下封装空
    # 缺报 FOOTPRINT_MISSING，锁定冲突 detail
    # 带 ki_locked；无锁定无过滤器的普通未指
    # 派不报，锁定且封装在场命中过滤器不报。
    def run(lib_extra, inst, pcb_fp):
        lib = ('(lib_symbols (symbol "Device:R" '
               '(property "Reference" "R") '
               '(property "Value" "10k") '
               '(property "Footprint" "") '
               + lib_extra +
               '(symbol "R_1_1" '
               '(pin passive line (at 0 0 0) '
               '(length 1) (name "~") '
               '(number "1")) '
               '(pin passive line (at 0 5 0) '
               '(length 1) (name "~") '
               '(number "2"))))) ')
        sch = (f'(kicad_sch (version 20230121) {lib}'
               '(symbol (lib_id "Device:R") '
               f'(at 100 100 0) (unit 1) {inst}))')
        pcb = ('(kicad_pcb (version 20240108) '
               '(layers (0 "F.Cu" signal)) '
               '(net 0 "") (net 1 "GND") '
               '(net 2 "VCC") '
               f'(footprint "{pcb_fp}" '
               '(layer "F.Cu") (at 100 100) '
               '(property "Reference" "R1") '
               '(property "Value" "10k") '
               '(pad "1" smd rect (at -1 0) '
               '(size 0.5 0.5) (layers "F.Cu") '
               '(net 2 "VCC")) '
               '(pad "2" smd rect (at 1 0) '
               '(size 0.5 0.5) (layers "F.Cu") '
               '(net 1 "GND"))))')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return check_pin_mapping(str(sp), str(pp))

    locked = ('(property "ki_fp_filters" "R_0603*") '
              '(property "ki_locked" "") ')
    # 锁定 + 双空：FOOTPRINT_MISSING 带两声明。
    result = run(locked,
                 '(property "Reference" "R1") '
                 '(property "Footprint" "  ")', "")
    kinds = [f["kind"] for f in result["findings"]]
    assert "FOOTPRINT_MISSING" in kinds, result
    detail = next(f["detail"] for f in result["findings"]
                  if f["kind"] == "FOOTPRINT_MISSING")
    assert detail["ki_locked"] is True
    assert detail["ki_fp_filters"] == "R_0603*"
    assert detail["schematic_footprint"] is None
    assert detail["pcb_footprint"] is None
    # 双声明消息并列提及过滤器（VP，VO 交叉
    # 残留）：此前只提锁定。
    message = next(f["message"]
                   for f in result["findings"]
                   if f["kind"] == "FOOTPRINT_MISSING")
    assert "ki_locked" in message
    assert "ki_fp_filters" in message
    # 锁定 + 原理图空 + PCB 越界：空缺与过滤
    # 器冲突分开报。
    result = run(locked,
                 '(property "Reference" "R1")',
                 "Package_QFP:LQFP-48")
    kinds = [f["kind"] for f in result["findings"]]
    assert "FOOTPRINT_MISSING" in kinds, result
    assert "FOOTPRINT_FILTER_MISMATCH" in kinds
    # 锁定 + 封装不一致：detail 带 ki_locked。
    result = run(
        locked,
        '(property "Reference" "R1") '
        '(property "Footprint" '
        '"Resistor_SMD:R_0805")',
        "Resistor_SMD:R_0603")
    detail = next(f["detail"] for f in result["findings"]
                  if f["kind"] == "FOOTPRINT_MISMATCH")
    assert detail["ki_locked"] is True
    # 仅过滤器声明 + 双空：同报空缺（无锁定键）。
    result = run('(property "ki_fp_filters" '
                 '"R_0603*") ',
                 '(property "Reference" "R1")', "")
    detail = next(f["detail"] for f in result["findings"]
                  if f["kind"] == "FOOTPRINT_MISSING")
    assert "ki_locked" not in detail
    # 仅过滤器 + PCB 已落封装形态口径明示
    # （VP，VO 交叉残留）：不报 MISSING（同
    # 报只锁定分支），过滤器以 PCB 封装为目
    # 标——命中零封装 finding，越界只报
    # FILTER_MISMATCH。
    result = run('(property "ki_fp_filters" '
                 '"R_0603*") ',
                 '(property "Reference" "R1")',
                 "Resistor_SMD:R_0603")
    assert not [f for f in result["findings"]
                if f["kind"].startswith("FOOTPRINT")], \
        result
    result = run('(property "ki_fp_filters" '
                 '"R_0603*") ',
                 '(property "Reference" "R1")',
                 "Package_QFP:LQFP-48")
    kinds = [f["kind"] for f in result["findings"]]
    assert "FOOTPRINT_MISSING" not in kinds
    assert "FOOTPRINT_FILTER_MISMATCH" in kinds
    # 无锁定无过滤器双空：普通未指派不报；
    # 锁定且封装命中过滤器：零封装 finding。
    result = run("", '(property "Reference" "R1")', "")
    assert "FOOTPRINT_MISSING" not in [
        f["kind"] for f in result["findings"]]
    result = run(
        locked,
        '(property "Reference" "R1") '
        '(property "Footprint" '
        '"Resistor_SMD:R_0603")',
        "Resistor_SMD:R_0603")
    assert not [f for f in result["findings"]
                if f["kind"].startswith("FOOTPRINT")], \
        result
    # "*:名段" 过滤器模式口径明示（VO，VN
    # 交叉残留）：带冒号模式对封装全名匹配
    # （名段无冒号不命中该模式），任意库前
    # 缀同名段通过、异名段不通过。
    for filters, expect in (("*:R_0603*", False),
                            ("*:R_0805*", True)):
        result = run(
            f'(property "ki_fp_filters" "{filters}") ',
            '(property "Reference" "R1") '
            '(property "Footprint" '
            '"Resistor_SMD:R_0603")',
            "Resistor_SMD:R_0603")
        assert ("FOOTPRINT_FILTER_MISMATCH" in [
            f["kind"] for f in result["findings"]]) \
            is expect, (filters, result)


def test_vp_symbol_flags_arbitration_disclosure():
    # Round VP：KiCad 符号 in_bom/on_board/
    # exclude_from_sim/dnp 标志仲裁披露。合成
    # 证明改前：标志整段忽略——lib on_board
    # no + ki_locked + 封装双空误报
    # FOOTPRINT_MISSING，in_bom/exclude_from_
    # sim/dnp 无出口，(in_bom maybe) 畸形零
    # 信号。现实例/lib 回退仲裁、非默认值摘
    # 要+scan 动态披露、on_board no 封装三项
    # 不报、畸形逐项计
    # kicad_sch_malformed_symbol_flags 三路
    # 同账；默认形态零键。
    def run(lib_flags, inst_flags, inst_extra="",
            pcb_fp=""):
        lib = ('(lib_symbols (symbol "Device:R" '
               + lib_flags +
               '(property "Reference" "R") '
               '(property "Value" "10k") '
               '(property "Footprint" "") '
               '(property "ki_locked" "") '
               '(symbol "R_1_1" '
               '(pin passive line (at 0 0 0) '
               '(length 1) (name "~") '
               '(number "1")) '
               '(pin passive line (at 0 5 0) '
               '(length 1) (name "~") '
               '(number "2"))))) ')
        sch = (f'(kicad_sch (version 20230121) {lib}'
               '(symbol (lib_id "Device:R") '
               f'(at 100 100 0) (unit 1) {inst_flags} '
               '(property "Reference" "R1") '
               + inst_extra + '))')
        pcb = ('(kicad_pcb (version 20240108) '
               '(layers (0 "F.Cu" signal)) '
               '(net 0 "") (net 1 "GND") '
               '(net 2 "VCC") '
               f'(footprint "{pcb_fp}" '
               '(layer "F.Cu") (at 100 100) '
               '(property "Reference" "R1") '
               '(property "Value" "10k") '
               '(pad "1" smd rect (at -1 0) '
               '(size 0.5 0.5) (layers "F.Cu") '
               '(net 2 "VCC")) '
               '(pad "2" smd rect (at 1 0) '
               '(size 0.5 0.5) (layers "F.Cu") '
               '(net 1 "GND"))))')
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "a.kicad_sch"
            pp = Path(tmp) / "b.kicad_pcb"
            sp.write_text(sch, encoding="utf-8")
            pp.write_text(pcb, encoding="utf-8")
            return (check_pin_mapping(str(sp), str(pp)),
                    cli.scan(str(sp)),
                    cli.check1(str(sp)))

    # lib on_board/in_bom no + 实例 exclude/dnp
    # yes + 畸形 in_bom maybe：封装空缺不报，
    # 四标志摘要+scan 披露，畸形三路同计 1，
    # 畸形实例值不绑定回退 lib no。
    result, scan, check1 = run(
        '(in_bom no) (on_board no) ',
        '(exclude_from_sim yes) (dnp yes) '
        '(in_bom maybe)')
    assert "FOOTPRINT_MISSING" not in [
        f["kind"] for f in result["findings"]], result
    comp = result["components"][0]
    assert comp["in_bom"] is False
    assert comp["on_board"] is False
    assert comp["exclude_from_sim"] is True
    assert comp["dnp"] is True
    placement = scan["placements"][0]
    assert placement["in_bom"] is False
    assert placement["on_board"] is False
    assert placement["exclude_from_sim"] is True
    assert placement["dnp"] is True
    assert result["coverage"][
        "kicad_sch_malformed_symbol_flags"] == 1
    assert scan[
        "kicad_sch_malformed_symbol_flags"] == 1
    assert check1[
        "kicad_sch_malformed_symbol_flags"] == 1
    # 实例 on_board yes 覆盖 lib no：封装空缺
    # 照报，摘要无 on_board 键。
    result, scan, _c1 = run(
        '(on_board no) ', '(on_board yes)')
    assert "FOOTPRINT_MISSING" in [
        f["kind"] for f in result["findings"]]
    assert "on_board" not in result["components"][0]
    assert "on_board" not in scan["placements"][0]
    # on_board no + 封装不一致/过滤器越界：
    # 三项全不报。
    result, _s, _c1 = run(
        '', '(on_board no)',
        '(property "Footprint" '
        '"Resistor_SMD:R_0805") '
        '(property "ki_fp_filters" "R_0603*")',
        "Package_QFP:LQFP-48")
    assert not [f for f in result["findings"]
                if f["kind"].startswith("FOOTPRINT")], \
        result
    # 重复冲突首合法胜+计数、额外 token 计数、
    # 大小写异写绑定+计数、缺值计数。
    result, scan, _c1 = run(
        '', '(dnp yes) (dnp no) (in_bom yes extra) '
        '(exclude_from_sim YES) (on_board)')
    comp = result["components"][0]
    assert comp["dnp"] is True
    assert comp["exclude_from_sim"] is True
    assert "in_bom" not in comp
    assert "on_board" not in comp
    assert result["coverage"][
        "kicad_sch_malformed_symbol_flags"] == 4
    assert scan[
        "kicad_sch_malformed_symbol_flags"] == 4
    # 同值重复不计、仅冲突计；非法首值不阻断
    # 合法次值绑定（VQ，VP 交叉残留 pin）：
    # (dnp yes)(dnp yes) 零计数，(in_bom
    # maybe)(in_bom no) 畸形计 1 且 no 绑定。
    result, scan, check1 = run(
        '', '(dnp yes) (dnp yes) (in_bom maybe) '
        '(in_bom no)')
    comp = result["components"][0]
    assert comp["dnp"] is True
    assert comp["in_bom"] is False
    assert result["coverage"][
        "kicad_sch_malformed_symbol_flags"] == 1
    assert scan[
        "kicad_sch_malformed_symbol_flags"] == 1
    assert check1[
        "kicad_sch_malformed_symbol_flags"] == 1
    # 默认形态：零标志键、零计数键。
    result, scan, check1 = run(
        '(in_bom yes) (on_board yes) '
        '(exclude_from_sim no) (dnp no) ', '')
    comp = result["components"][0]
    for key in ("in_bom", "on_board",
                "exclude_from_sim", "dnp"):
        assert key not in comp
        assert key not in scan["placements"][0]
    assert "kicad_sch_malformed_symbol_flags" \
        not in result["coverage"]
    assert "kicad_sch_malformed_symbol_flags" \
        not in scan
    assert "kicad_sch_malformed_symbol_flags" \
        not in check1


if __name__ == "__main__":
    test_baseline_is_handoff_clean()
    test_duplicate_designator_is_reported_not_silently_skipped()
    test_duplicate_designator_detail_exact_kind_and_fields()
    test_symbol_pins_are_not_shared_between_instances()
    test_pin_number_name_and_net_fields_are_readable()
    test_swapping_d1_pin_numbers_is_found()
    test_mutated_pad_number_breaks_number_set()
    test_symmetric_resistor_number_swap_is_not_an_error()
    test_two_pad_component_with_both_pads_on_same_net_collapses()
    test_pin_net_collapse_detail_exact_kind_and_fields()
    test_polarity_cathode_on_supply_detail_exact_kind_and_fields()
    test_polarity_net_suspect_detail_exact_kind_and_fields()
    test_pin_function_mismatch_detail_exact_kind_and_fields()
    test_pin_pad_number_mismatch_detail_exact_kind_and_fields()
    test_missing_reference_is_info_not_error()
    test_no_reference_detail_exact_kind_and_fields()
    test_cli_check2_baseline_and_usage()
    test_pin_refs_every_entry_matches_fixture_symbol_attr()
    test_pin_refs_normalized_pin_forms_are_pinned()
    test_pin_refs_disjoint_and_partial_pin_forms_are_counted_not_guessed()
    test_pin_refs_malformed_rows_are_counted_not_silently_dropped()
    test_pin_refs_string_booleans_do_not_enable_symmetric_or_polarity()
    test_malformed_transform_inputs_counted_not_guessed()
    test_malformed_pcb_transform_inputs_counted_not_guessed()
    test_malformed_check2_pad_num_counted_not_guessed()
    test_malformed_check2_attr_key_counted_not_guessed()
    test_malformed_check2_pcb_attr_key_counted_not_guessed()
    test_malformed_check2_doc_uuid_counted_not_guessed()
    test_malformed_check2_pcb_component_pad_id_counted_not_guessed()
    test_malformed_check2_schematic_component_pin_id_counted_not_guessed()
    test_malformed_check2_attr_parent_id_counted_not_guessed()
    test_malformed_check2_pcb_attr_parent_id_counted_not_guessed()
    test_malformed_check2_symbol_lookup_counted_not_guessed()
    test_malformed_check2_designator_counted_not_guessed()
    test_malformed_check2_pcb_designator_counted_not_guessed()
    test_malformed_check2_global_net_name_counted_not_guessed()
    test_malformed_check2_symbol_model_counted_not_guessed()
    test_malformed_check2_pin_number_counted_not_guessed()
    test_malformed_check2_pin_name_counted_not_guessed()
    test_malformed_check2_device_name_counted_not_guessed()
    test_malformed_check2_pcb_pad_net_counted_not_guessed()
    test_malformed_check2_padnet_link_segments_counted_not_guessed()
    test_malformed_check2_attr_symbol_part_id_counted_not_guessed()
    test_malformed_check2_attr_pin_part_id_counted_not_guessed()
    test_malformed_check2_pin_part_id_counted_not_guessed()
    test_malformed_check2_component_part_id_counted_not_guessed()
    test_malformed_check2_line_endpoint_counted_not_guessed()
    test_malformed_check2_pin_component_coordinate_counted_not_guessed()
    test_malformed_check2_pcb_pad_component_coordinate_counted()
    test_rm_check2_float_sites_overflow_and_overlong_strings()
    test_rp_coordinate_bound_entry_clamp()
    test_th_reference_loading_malformed_sweep()
    test_tj_symbol_footprint_mapping_sweep()
    test_tk_auto_net_downgrade_and_model_casefold()
    test_tl_casefold_reference_conflict_disclosed()
    test_tm_symmetric_multiset_collapse_case_and_role_conflict()
    test_to_hierarchy_multi_document_scope_isolation()
    test_tp_net_propagation_chain_port_and_casefold()
    test_tq_symbol_fallback_and_undesignated_conflict_disclosed()
    test_tr_hierarchy_sheet_port_net_propagation()
    test_uu_cli_check2_kicad_pcb_routing()
    test_uw_cli_check2_kicad_sch_routing()
    test_vk_footprint_datasheet_property_model_arbitration()
    test_vl_description_lib_property_fallback_arbitration()
    test_vm_ki_keywords_alternate_pin_function_arbitration()
    test_vn_ki_fp_filters_locked_description_arbitration()
    test_vn_vm_residual_pin_unknown_empty_lib_id_arbitration()
    test_vo_footprint_empty_ki_locked_arbitration()
    test_vp_symbol_flags_arbitration_disclosure()
    # called==defined 断言（Round WN，WM 交
    # 叉残留）：globals 派生计数只数定义，
    # 未入 __main__ 调用表的测试会静默漏跑
    # 而计数照报。现核调用表与定义集逐名一
    # 致（无漏跑/无重复/无幻影调用）。
    _defined = sorted(
        _n for _n, _v in list(globals().items())
        if _n.startswith("test_") and callable(_v))
    # AST 解析调用表（Round WO，WN 交叉残
    # 留）：文本行解析会被注释/字符串里的
    # test_ 行误计、带参调用漏计；现 ast 解
    # 析 __main__ 块内顶层 Call 节点逐名核。
    # 守卫限定（Round WP，WO 交叉残留）：此
    # 前任一顶层 If 块内调用皆入表，非
    # __main__ 条件块的 test_ 调用会误计为
    # 已跑；现只认 __name__=="__main__" 守
    # 卫块（Compare 左 Name __name__、单
    # Eq、右 Constant "__main__"）。
    import ast as _ast
    _tree = _ast.parse(
        open(__file__, encoding="utf-8").read())
    _called = sorted(
        _node.value.func.id
        for _top in _tree.body
        if isinstance(_top, _ast.If)
        and isinstance(_top.test, _ast.Compare)
        and isinstance(_top.test.left, _ast.Name)
        and _top.test.left.id == "__name__"
        and len(_top.test.ops) == 1
        and isinstance(_top.test.ops[0], _ast.Eq)
        and len(_top.test.comparators) == 1
        and isinstance(
            _top.test.comparators[0], _ast.Constant)
        and _top.test.comparators[0].value
        == "__main__"
        for _node in _top.body
        if isinstance(_node, _ast.Expr)
        and isinstance(_node.value, _ast.Call)
        and isinstance(_node.value.func, _ast.Name)
        and _node.value.func.id.startswith("test_"))
    assert _called == _defined, (
        set(_defined) ^ set(_called))
    print(f"{sum(1 for _n, _v in list(globals().items()) if _n.startswith('test_') and callable(_v))} check2 tests passed")
