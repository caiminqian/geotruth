"""T4 检出率批跑：生成注入样本、逐条调用对应检查、输出报告。

用法：
    python3 tools/run_t4.py
可选：
    python3 tools/run_t4.py --seed 424242 --out reports/t4-custom.json

原则（docs/metrics.md §4）：
- 每个注入样本只计一次；只要与注入位置/类别指向同一实体的 HARD finding 就算检出。
- 不为让数字好看而挑阈值、挑过滤项；同一批样本使用检查器的默认参数。
- 检查器盲区会在案例的 ``miss_reason`` 中如实记录，不在注入侧做补偿。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from geotruth import cli  # noqa: E402
from geotruth import inject  # noqa: E402




# ---------------------------------------------------------------------------
# Finding 提取
# ---------------------------------------------------------------------------


def _line_coordinates(finding: dict) -> list[tuple[float, float]]:
    values: list[tuple[float, float]] = []
    x = finding.get("x")
    y = finding.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        values.append((float(x), float(y)))
    detail = finding.get("detail")
    if isinstance(detail, dict):
        for key in ("center_mm", "source_center_mm", "point_mm"):
            value = detail.get(key)
            if (isinstance(value, (list, tuple)) and len(value) >= 2
                    and isinstance(value[0], (int, float))
                    and isinstance(value[1], (int, float))):
                values.append((float(value[0]), float(value[1])))
        for key in ("center", "nearest_mm", "source_mm"):
            value = detail.get(key)
            if (isinstance(value, (list, tuple)) and len(value) >= 2
                    and isinstance(value[0], (int, float))
                    and isinstance(value[1], (int, float))):
                values.append((float(value[0]), float(value[1])))
    return values


def _near_any(values: list[tuple[float, float]], coordinates: Any,
              tolerance: float) -> bool:
    if not isinstance(coordinates, (list, tuple)):
        return False
    points: list[tuple[float, float]] = []
    for coordinate in coordinates:
        if (isinstance(coordinate, (list, tuple)) and len(coordinate) >= 2
                and isinstance(coordinate[0], (int, float))
                and isinstance(coordinate[1], (int, float))):
            points.append((float(coordinate[0]), float(coordinate[1])))
    return any(min((((x - px) ** 2 + (y - py) ** 2) ** 0.5
                   for px, py in points), default=10**18) <= tolerance
               for x, y in values)


def _harmless_severity(finding: dict) -> bool:
    return str(finding.get("severity", "error")).casefold() == "info"


def _has_error_level(finding: dict) -> bool:
    return not _harmless_severity(finding)


# ---------------------------------------------------------------------------
# 逐注入类型判定
# ---------------------------------------------------------------------------


def _detect_open_circuit(finding: dict, case: Any) -> bool:
    detection = case.detection
    if finding.get("kind") not in set(detection["kinds"]):
        return False
    return _near_any(_line_coordinates(finding),
                     detection.get("near_coordinates", []),
                     float(detection.get("near_tol", 20.0)))


def _detect_line_relocation(finding: dict, case: Any) -> bool:
    detection = case.detection
    if finding.get("kind") != "FOREIGN_NET_SHORT":
        return False
    if str(finding.get("level", "HARD")) != "HARD":
        return False
    detail = finding.get("detail") or {}
    expected_nets = {detection["source_net"], detection["target_net"]}
    observed_nets = {detail.get("net_a"), detail.get("net_b")}
    if observed_nets != expected_nets:
        return False
    identifiers = {detail.get("primitive_id_a"), detail.get("primitive_id_b")}
    return (detection.get("source_line_id") in identifiers
            or detection.get("target_line_id") in identifiers)


def _detect_pad_relocation(finding: dict, case: Any) -> bool:
    """裸 pad/Mylar pad 被搬到另一个网络的 pad 上时，按 primitive id 定位。"""
    detection = case.detection
    if finding.get("kind") != "FOREIGN_NET_SHORT":
        return False
    if str(finding.get("level", "HARD")) != "HARD":
        return False
    detail = finding.get("detail") or {}
    identifiers = {detail.get("primitive_id_a"), detail.get("primitive_id_b")}
    moved = detection.get("moved_pad_id")
    if moved not in identifiers:
        return False
    expected = {detection.get("source_net"), detection.get("target_net")}
    observed = {detail.get("net_a"), detail.get("net_b")}
    return observed == expected


def _detect_pin_swap(finding: dict, case: Any) -> bool:
    detection = case.detection
    if finding.get("kind") not in set(detection["kinds"]):
        return False
    if not _has_error_level(finding):
        return False
    required = detection.get("designators")
    if required:
        designators = finding.get("designator")
        if isinstance(designators, str) and designators not in required:
            return False
        detail = finding.get("detail") or {}
        if detail.get("designator") not in required:
            return False
    return True


def _detect_via_failure(finding: dict, case: Any) -> bool:
    detection = case.detection
    if finding.get("kind") not in set(detection["kinds"]):
        return False
    return _near_any(_line_coordinates(finding),
                     detection.get("near_coordinates_mm", []),
                     float(detection.get("near_tol_mm", 0.02)))


def _detect_any_kind(finding: dict, case: Any) -> bool:
    detection = case.detection
    if finding.get("kind") not in set(detection["kinds"]):
        return False
    required = detection.get("designators")
    if required:
        detail = finding.get("detail") or {}
        top_level = str(finding.get("designator") or "")
        from_detail = str(detail.get("designator") or "")
        if top_level not in required and from_detail not in required:
            return False
    return True


def _detect_finding(finding: dict, case: Any) -> bool:
    classes = {
        inject.FAILURE_OPEN_CIRCUIT: _detect_open_circuit,
        inject.FAILURE_FOREIGN_SHORT: _detect_line_relocation,
        inject.FAILURE_PIN_SWAP: _detect_pin_swap,
        inject.FAILURE_VIA: _detect_via_failure,
        inject.FAILURE_PACKAGE_DRIFT: _detect_any_kind,
    }
    # Pad relocation is an alternative for A/B layouts; no current case uses it,
    # but keeping it here avoids silently accepting a different geometry cause.
    if locating := classes.get(case.failure_class):
        if locating(finding, case):
            return True
    if case.failure_class == inject.FAILURE_FOREIGN_SHORT:
        return _detect_pad_relocation(finding, case)
    return False


def _finding_summary(finding: dict) -> dict[str, Any]:
    detail = finding.get("detail")
    return {
        "kind": finding.get("kind"),
        "severity": finding.get("severity"),
        "net": finding.get("net"),
        "designator": finding.get("designator"),
        "message": finding.get("message"),
        "detail": detail if isinstance(detail, dict) else {},
    }


# ---------------------------------------------------------------------------
# 批次入口
# ---------------------------------------------------------------------------


def _class_rate(detected: int, injected: int) -> float:
    return detected / injected if injected else 0.0


def _parameters_hash(fixtures: inject.FixtureSet) -> str:
    params = {
        "check1": {"near_miss_canvas_units": 10.0},
        "check2": {"reference_table": "src/geotruth/pin_refs.json"},
        "check3": {"min_spacing_mil": 6.0, "pour_clearance_mil": 6.0},
        "check4": {"tolerance_mm": 0.01},
        "t4_thresholds": {"per_class": 0.80, "overall": 0.90},
    }
    raw = json.dumps(params, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _repo_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _run_summary(cases: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for failure_class in inject.FAILURE_CLASSES:
        rows = [case for case in cases if case["failure_class"] == failure_class]
        detected = sum(1 for row in rows if row["detected"])
        injected = len(rows)
        rate = _class_rate(detected, injected)
        summary[failure_class] = {
            "injected": injected,
            "detected": detected,
            "missed": injected - detected,
            "rate": rate,
            "per_class_threshold": 0.80,
            "pass": rate >= 0.80,
        }
    total = len(cases)
    detected = sum(1 for case in cases if case["detected"])
    total_rate = _class_rate(detected, total)
    summary["overall"] = {
        "injected": total,
        "detected": detected,
        "missed": total - detected,
        "rate": total_rate,
        "overall_threshold": 0.90,
        "pass": total_rate >= 0.90,
    }
    summary["pass"] = (all(summary[name]["pass"] for name in inject.FAILURE_CLASSES)
                       and summary["overall"]["pass"])
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T4 注入故障检出率批跑")
    parser.add_argument("--seed", type=int, default=inject.DEFAULT_SEED,
                        help="注入实验标识（默认见模块 DEFAULT_SEED）")
    parser.add_argument("--out", type=Path, default=None,
                        help="结果 JSON 路径（默认 reports/t4-YYYYMMDD.json）")
    parser.add_argument("--keep-artifacts", action="store_true",
                        help="保留临时注入目录用于现场复核")
    parser.add_argument("--no-fixtures", action="store_true",
                        help="仅用于冒烟；不会生成任何样本")
    args = parser.parse_args(argv)

    if args.no_fixtures:
        parser.error("--no-fixtures 不属于 T4 完整口径")

    fixtures = inject.FixtureSet.from_repo(ROOT)
    now = datetime.now(timezone.utc)
    if args.out is not None:
        report_path = Path(args.out)
    else:
        report_path = ROOT / "reports" / f"t4-{now.date().isoformat().replace('-', '')}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    # 临时目录走系统默认（Round US）：此前硬编码
    # dir="/tmp/opencode"，干净机器上目录不存在即
    # FileNotFoundError 裸崩，README 验收用例 3
    # 在仓库外环境不可运行。
    workspace = Path(tempfile.mkdtemp(prefix="geotruth-t4-"))
    cases: list[dict[str, Any]] = []
    try:
        injected_cases, manifest = inject.inject_all(fixtures, workspace, seed=args.seed)
        baseline = {
            "check1_clean_demo": [
                f["kind"] for f in
                cli.check1(str(fixtures.schematic))["findings"]
            ],
            "check2_clean_pair": [
                f["kind"] for f in
                cli.check2(str(fixtures.schematic), str(fixtures.pcb))
                    ["findings"] if f.get("severity", "error") == "error"
            ],
            "check3_clean_demo": [
                f["kind"] for f in
                cli.check3(str(fixtures.pcb))["findings"]
            ],
            "check4_clean_package": [
                f["kind"] for f in
                cli.check4(str(fixtures.production), str(fixtures.pcb))
                    ["findings"]
            ],
        }
        for case in injected_cases:
            if case.check == "check1":
                result = cli.check1(str(workspace / case.artifacts[0]))
            elif case.check == "check2":
                result = cli.check2(
                    str(workspace / case.artifacts[1]),
                    str(workspace / case.artifacts[0]),
                )
            elif case.check == "check3":
                result = cli.check3(str(workspace / case.artifacts[0]))
            elif case.check == "check4":
                if case.failure_class == inject.FAILURE_PACKAGE_DRIFT:
                    package_dir = str(workspace / "package_drift" / case.case_id)
                    source_pcb = str(fixtures.pcb)
                else:
                    package_dir = str(fixtures.production)
                    source_pcb = str(workspace / case.artifacts[0])
                result = cli.check4(package_dir, source_pcb)
            else:
                raise RuntimeError(f"未知检查: {case.check}")

            matched = [finding for finding in result.get("findings", [])
                       if _detect_finding(finding, case)]
            detected = bool(matched)
            rec: dict[str, Any] = {
                "case_id": case.case_id,
                "failure_class": case.failure_class,
                "failure_class_label": inject.FAILURE_LABELS[case.failure_class],
                "mechanism": case.mechanism,
                "check": case.check,
                "seed": case.seed,
                "target": case.target,
                "magnitude": case.magnitude,
                "expected_kinds": case.detection.get("kinds", []),
                "detected": detected,
                "matched_findings": [_finding_summary(f) for f in matched],
                "findings": [_finding_summary(f) for f in result.get("findings", [])],
                "summary": result.get("summary"),
                "note": case.note,
            }
            if not detected:
                rec["miss_reason"] = (
                    f"检查 {case.check} 未产生与注入实体/类别匹配的 finding；"
                    f"实际 finding kinds={sorted({f.get('kind') for f in result.get('findings', [])})}"
                )
            cases.append(rec)
    finally:
        if not args.keep_artifacts:
            import shutil

            shutil.rmtree(workspace, ignore_errors=True)

    report = {
        "schema_version": 1,
        "report_type": "T4-injected-defect-recall",
        "generated_at_utc": now.isoformat(timespec="seconds"),
        "checker_commit": _repo_commit(),
        "parameters_sha256": _parameters_hash(fixtures),
        "corpus_manifest_sha256": hashlib.sha256(
            (ROOT / "corpus" / "manifest.csv").read_bytes()
        ).hexdigest(),
        "python_version": sys.version.split()[0],
        "seed": args.seed,
        "workdir": str(workspace),
        "thresholds": {
            "per_class_min": 0.80,
            "overall_min": 0.90,
            "source": "docs/metrics.md §4",
        },
        "sample_counts": manifest.get("sample_counts"),
        "baseline": baseline,
        "manifest": manifest,
        "cases": cases,
        "summary": _run_summary(cases),
    }
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"report: {report_path}")
    for name in inject.FAILURE_CLASSES:
        bucket = report["summary"][name]
        print(f"{name:22s} {bucket['detected']}/{bucket['injected']} "
              f"({bucket['rate']:.0%}, 阈值 {bucket['per_class_threshold']:.0%})")
    overall = report["summary"]["overall"]
    print(f"total       {overall['detected']}/{overall['injected']} "
          f"({overall['rate']:.0%}, 阈值 {overall['overall_threshold']:.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
