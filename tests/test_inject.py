"""T4 确定性注入器测试：五类故障、manifest 与 fixture 隔离。

控制器（``tools/run_t4.py``）另做检出率判断；本文件只验证注入器自身：
每条样本必须落在它声明的类别/机制上，产物必须可复核，fixture 原件不能被改，
同一 seed 重跑必须得到相同 manifest。这里不把“检查器是否检出”混进断言，
避免为了让测试变绿而给检查器或标注器塞一个迎合的样本。
"""

import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import inject


ROOT = Path(__file__).resolve().parents[1]
SCHEMATIC = ROOT / "tests" / "fixtures" / "demo" / "P1.esch2"
PCB = ROOT / "tests" / "fixtures" / "pcb_wired" / "PCB2.epcb2"
PACKAGE = ROOT / "tests" / "fixtures" / "production"
FIXTURES = inject.FixtureSet.from_repo(ROOT)

_EXPECTED_CASE_IDS = (
    "open_circuit-01", "open_circuit-02", "open_circuit-03",
    "open_circuit-04", "open_circuit-05",
    "foreign_short-01", "foreign_short-02", "foreign_short-03",
    "foreign_short-04", "foreign_short-05",
    "pin_swap-01", "pin_swap-02", "pin_swap-03", "pin_swap-04", "pin_swap-05",
    "via_failure-01", "via_failure-02", "via_failure-03",
    "via_failure-04", "via_failure-05",
    "package_drift-01", "package_drift-02", "package_drift-03",
    "package_drift-04", "package_drift-05",
)
_EXPECTED_SAMPLE_COUNTS = {
    "open_circuit": 5,
    "foreign_short": 5,
    "pin_swap": 5,
    "via_failure": 5,
    "package_drift": 5,
}
_EXPECTED_ARTIFACT_COUNT = 45
_EXPECTED_ARTIFACT_DIGEST = (
    "e66cdd6bb60122255d60800cacf9962db00e19c4b9049184548c69e672a76292"
)
_EXPECTED_CASES_DIGEST = (
    "53dec58b5733104575d5622d307ebdedd1f1ffec9a3e9b3425e9efe1da5e1509"
)


def _canonical_digest(value) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _artifact_digest(workspace: Path, cases) -> str:
    rows = []
    for case in cases:
        for record in _sha_records(workspace, case.artifacts):
            rows.append([record["path"], record["bytes"], record["sha256"]])
    return _canonical_digest(sorted(rows))


def _cases_digest(manifest) -> str:
    return _canonical_digest([
        [record["case_id"], record["target"], record["magnitude"]]
        for record in manifest["cases"]
    ])


def _split_line(line: str) -> tuple[dict, dict]:
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s[:-1] if body_s.endswith("|") else body_s
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}, {}


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _sha_records(workspace: Path, relative_paths) -> list[dict]:
    records = []
    for relative in relative_paths:
        path = workspace / relative
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        records.append({
            "path": relative,
            "sha256": digest.hexdigest(),
            "bytes": path.stat().st_size,
        })
    return records


def _workspace() -> Path:
    return Path(tempfile.mkdtemp(prefix="geotruth-inject-"))


def _cleanup(paths) -> None:
    for path in paths:
        shutil.rmtree(path, ignore_errors=True)


def _unmodified_production_candidates():
    return sorted(path.name for path in PACKAGE.iterdir() if path.is_file())


def test_sample_counts_and_unique_ids():
    workspace = _workspace()
    try:
        cases, manifest = inject.inject_all(FIXTURES, workspace)
        counts = Counter(case.failure_class for case in cases)
        assert len(cases) == 25
        assert counts == {name: 5 for name in inject.FAILURE_CLASSES}, counts
        assert len({case.case_id for case in cases}) == 25
        assert manifest["sample_counts"] == dict(counts)
        assert manifest["generator_seed"] == inject.DEFAULT_SEED
        assert manifest["schema_version"] == 1
    finally:
        _cleanup([workspace])


def test_fixture_files_are_not_modified_by_injection():
    def snapshot():
        return {
            "schematic": inject._sha256(SCHEMATIC),
            "pcb": inject._sha256(PCB),
            "package": {
                path.name: inject._sha256(path)
                for path in sorted(PACKAGE.iterdir())
                if path.is_file()
            },
        }

    before = snapshot()
    workspace = _workspace()
    try:
        inject.inject_all(FIXTURES, workspace)
    finally:
        _cleanup([workspace])
    assert snapshot() == before


def test_same_seed_manifest_and_artifacts_are_deterministic():
    first = _workspace()
    second = _workspace()
    try:
        cases_a, manifest_a = inject.inject_all(FIXTURES, first, seed=1234)
        cases_b, manifest_b = inject.inject_all(FIXTURES, second, seed=1234)
        assert manifest_a == manifest_b
        assert [case.case_id for case in cases_a] == [
            case.case_id for case in cases_b
        ]
        assert len(cases_a) == 25, f"cases_a: expected 25, got {len(cases_a)}"
        assert len(cases_b) == 25, f"cases_b: expected 25, got {len(cases_b)}"
        for case_a, case_b in zip(cases_a, cases_b):
            assert case_a.target == case_b.target
            assert case_a.magnitude == case_b.magnitude
            assert case_a.artifacts == case_b.artifacts
            records_a = _sha_records(first, case_a.artifacts)
            records_b = _sha_records(second, case_b.artifacts)
            assert records_a == records_b
        assert manifest_a["sample_counts"] == _EXPECTED_SAMPLE_COUNTS
        assert tuple(case.case_id for case in cases_a) == _EXPECTED_CASE_IDS
        assert sum(len(case.artifacts) for case in cases_a) == _EXPECTED_ARTIFACT_COUNT
        assert _artifact_digest(first, cases_a) == _EXPECTED_ARTIFACT_DIGEST
        assert _cases_digest(manifest_a) == _EXPECTED_CASES_DIGEST
    finally:
        _cleanup([first, second])


def test_manifest_artifact_records_match_bytes_and_stay_inside_workspace():
    workspace = _workspace()
    try:
        _cases, manifest = inject.inject_all(FIXTURES, workspace)
        assert len(manifest["cases"]) == 25, len(manifest["cases"])
        for record in manifest["cases"]:
            assert record["seed"] == inject.DEFAULT_SEED + int(record["case_id"][-1]) - 1
            expected_artifacts = {
                "open_circuit": 1,
                "foreign_short": 1,
                "pin_swap": 2,
                "via_failure": 1,
                "package_drift": 4,
            }[record["case_id"].rsplit("-", 1)[0]]
            assert len(record["artifacts"]) == expected_artifacts, (
                record["case_id"], len(record["artifacts"]), expected_artifacts)
            for artifact in record["artifacts"]:
                path = Path(artifact["path"])
                assert not path.is_absolute()
                assert ".." not in path.parts
                written = workspace / path
                assert written.is_file(), written
                assert artifact["bytes"] == written.stat().st_size
                assert artifact["sha256"] == inject._sha256(written)
        # Every declared target/detection object is non-empty and agent-readable.
        for record in manifest["cases"]:
            assert record["target"], record["case_id"]
            assert record["magnitude"], record["case_id"]
            assert record["detection"]["kinds"], record["case_id"]
            expected_check = {
                "open_circuit": "check1",
                "pin_swap": "check2",
                "foreign_short": "check3",
                "via_failure": "check4",
                "package_drift": "check4",
            }[record["case_id"].rsplit("-", 1)[0]]
            assert record["check"] == expected_check, (
                record["case_id"], record["check"], expected_check)
    finally:
        _cleanup([workspace])


def test_different_seed_is_recorded_without_changing_artifacts():
    first = _workspace()
    second = _workspace()
    try:
        cases_a, manifest_a = inject.inject_all(FIXTURES, first, seed=10)
        cases_b, manifest_b = inject.inject_all(FIXTURES, second, seed=11)
        seeds = (manifest_a["generator_seed"], manifest_b["generator_seed"])
        assert seeds == (10, 11), seeds
        assert len(cases_a) == 25, f"cases_a: expected 25, got {len(cases_a)}"
        assert len(cases_b) == 25, f"cases_b: expected 25, got {len(cases_b)}"
        for case_a, case_b in zip(cases_a, cases_b):
            assert case_a.seed == 10 + int(case_a.case_id[-1]) - 1
            assert case_b.seed == 11 + int(case_b.case_id[-1]) - 1
            records_a = _sha_records(first, case_a.artifacts)
            records_b = _sha_records(second, case_b.artifacts)
            assert records_a == records_b
        assert manifest_a["sample_counts"] == _EXPECTED_SAMPLE_COUNTS
        assert manifest_b["sample_counts"] == _EXPECTED_SAMPLE_COUNTS
        assert tuple(case.case_id for case in cases_a) == _EXPECTED_CASE_IDS
        assert tuple(case.case_id for case in cases_b) == _EXPECTED_CASE_IDS
        assert sum(len(case.artifacts) for case in cases_a) == _EXPECTED_ARTIFACT_COUNT
        assert sum(len(case.artifacts) for case in cases_b) == _EXPECTED_ARTIFACT_COUNT
        assert _artifact_digest(first, cases_a) == _EXPECTED_ARTIFACT_DIGEST
        assert _artifact_digest(second, cases_b) == _EXPECTED_ARTIFACT_DIGEST
        assert _cases_digest(manifest_a) == _EXPECTED_CASES_DIGEST
        assert _cases_digest(manifest_b) == _EXPECTED_CASES_DIGEST
    finally:
        _cleanup([first, second])


def test_open_circuit_cases_delete_lines_or_move_one_endpoint():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        open_cases = [case for case in cases
                      if case.failure_class == inject.FAILURE_OPEN_CIRCUIT]
        assert [case.mechanism for case in open_cases] == [
            "delete_line", "delete_line", "delete_line",
            "translate_line_endpoint", "translate_line_endpoint",
        ]
        original = _read_lines(SCHEMATIC)
        for case in open_cases:
            lines = _read_lines(workspace / case.artifacts[0])
            if case.mechanism == "delete_line":
                assert len(lines) == len(original) - 1
                removed_ids = []
                for line in original:
                    head, _body = _split_line(line)
                    if line not in lines:
                        removed_ids.append(head.get("id"))
                assert removed_ids == [case.target["line_id"]], (
                    case.case_id, removed_ids, case.target["line_id"])
            else:
                assert len(lines) == len(original)
                field = case.magnitude["field"]
                hit = 0
                for before, after in zip(original, lines):
                    head, body = _split_line(before)
                    _after_head, after_body = _split_line(after)
                    if head.get("id") == case.target["line_id"]:
                        assert after_body[field] == case.magnitude["to"]
                        assert body[field] == case.magnitude["from"]
                        hit += 1
                    else:
                        assert after == before
                assert hit == 1, case.case_id
    finally:
        _cleanup([workspace])


def test_foreign_short_cases_keep_net_name_and_relocate_one_segment():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        short_cases = [case for case in cases
                       if case.failure_class == inject.FAILURE_FOREIGN_SHORT]
        assert len(short_cases) == 5, (
            len(short_cases), [case.case_id for case in short_cases])
        original = _read_lines(PCB)
        for case in short_cases:
            lines = _read_lines(workspace / case.artifacts[0])
            assert len(lines) == len(original)
            hits = 0
            for before, after in zip(original, lines):
                head, body = _split_line(before)
                after_head, after_body = _split_line(after)
                if head.get("id") != case.target["source_line_id"]:
                    assert after == before
                    continue
                hits += 1
                assert after_head.get("type") == "LINE"
                assert after_body.get("netName") == case.target["source_net"]
                assert [after_body["startX"], after_body["startY"]] == \
                    case.target["target_segment"][0]
                assert [after_body["endX"], after_body["endY"]] == \
                    case.target["target_segment"][1]
            assert hits == 1, case.case_id
    finally:
        _cleanup([workspace])


def test_pin_swap_cases_switch_pad_nets_or_symbol_pin_numbers():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        swap_cases = [case for case in cases
                      if case.failure_class == inject.FAILURE_PIN_SWAP]
        assert len(swap_cases) == 5
        for case in swap_cases:
            pcb = _read_lines(workspace / case.artifacts[0])
            schematic = _read_lines(workspace / case.artifacts[1])
            if case.mechanism == "exchange_pad_net":
                assert len(pcb) == len(_read_lines(PCB))
                assert schematic == _read_lines(SCHEMATIC)
                changed = []
                for before, after in zip(_read_lines(PCB), pcb):
                    if before != after:
                        head, body = _split_line(before)
                        assert head.get("type") == "PAD_NET", case.case_id
                        changed.append((head, body, _split_line(after)[1]))
                assert len(changed) == 2, case.case_id
                original_nets = {body.get("padNet") for _head, body, _new in changed}
                assert len(original_nets) == 2, case.case_id
                assert original_nets == {case.target["a"]["from_net"],
                                          case.target["b"]["from_net"]}, case.case_id
                assert {new.get("padNet") for _head, _body, new in changed} == \
                    original_nets, case.case_id
            else:
                assert case.mechanism == "exchange_symbol_pin_numbers"
                assert pcb == _read_lines(PCB)
                assert len(schematic) == len(_read_lines(SCHEMATIC))
                changed = []
                for before, after in zip(_read_lines(SCHEMATIC), schematic):
                    if before == after:
                        continue
                    head, body = _split_line(before)
                    assert head.get("type") == "ATTR", case.case_id
                    assert body.get("key") == "Pin Number", case.case_id
                    assert body.get("partId") == "KT-0603R.1", case.case_id
                    changed.append((body.get("value"),
                                    _split_line(after)[1].get("value")))
                assert sorted(changed) == [("1", "2"), ("2", "1")], case.case_id
    finally:
        _cleanup([workspace])


def test_pin_swap_cases_do_not_swap_symmetric_part_ends():
    # R1 是对称、非极性两端电阻：把它自己的 1/2 网络互换不是功能缺陷，
    # 不能作为 pin_swap 注入样本进入判别分母。
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        pad_cases = [case for case in cases
                     if case.failure_class == inject.FAILURE_PIN_SWAP
                     and case.mechanism == "exchange_pad_net"]
        assert len(pad_cases) == 4, (
            len(pad_cases), [case.case_id for case in pad_cases])
        for case in pad_cases:
            assert not (case.target["a"]["designator"] == "R1"
                        and case.target["b"]["designator"] == "R1"), \
                case.case_id
            if case.target["a"]["designator"] == "R1":
                assert case.target["b"]["designator"] == "D1", case.case_id
            if case.target["b"]["designator"] == "R1":
                assert case.target["a"]["designator"] == "D1", case.case_id
    finally:
        _cleanup([workspace])


def test_via_cases_delete_one_via_or_move_its_center():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        via_cases = [case for case in cases
                     if case.failure_class == inject.FAILURE_VIA]
        assert len(via_cases) == 5
        original = _read_lines(PCB)
        delete_cases = [case for case in via_cases if case.mechanism == "delete_via"]
        drift_cases = [case for case in via_cases if case.mechanism != "delete_via"]
        assert len(delete_cases) == 1
        assert len(drift_cases) == 4
        for case in delete_cases:
            lines = _read_lines(workspace / case.artifacts[0])
            assert len(lines) == len(original) - 1
            removed = [line for line in original if line not in lines]
            head, _body = _split_line(removed[0])
            assert head.get("type") == "VIA"
            assert head.get("id") == case.target["via_id"]
        for case in drift_cases:
            lines = _read_lines(workspace / case.artifacts[0])
            assert len(lines) == len(original)
            hits = 0
            for before, after in zip(original, lines):
                head, body = _split_line(before)
                after_head, after_body = _split_line(after)
                if head.get("id") != case.target["via_id"]:
                    assert after == before
                    continue
                hits += 1
                dx = after_body["centerX"] - body["centerX"]
                dy = after_body["centerY"] - body["centerY"]
                assert (dx, dy) == (case.magnitude["dx_mil"],
                                    case.magnitude["dy_mil"])
            assert hits == 1, case.case_id
    finally:
        _cleanup([workspace])


def test_package_drift_cases_copy_full_package_and_mutate_one_file():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FIXTURES, workspace)
        drift_cases = [case for case in cases
                       if case.failure_class == inject.FAILURE_PACKAGE_DRIFT]
        assert len(drift_cases) == 5
        expected_names = set(_unmodified_production_candidates())
        original_lines = (PACKAGE / "BOM_cli-demo.csv").read_text(
            encoding="utf-16").splitlines()
        original_bom = (PACKAGE / "BOM_cli-demo.csv").read_bytes()
        original_pnp = (PACKAGE / "PickAndPlace_cli-demo.csv").read_bytes()
        for case in drift_cases:
            artifacts = [workspace / relative for relative in case.artifacts]
            assert {path.name for path in artifacts} == expected_names
            assert len({path.parent for path in artifacts}) == 1
            bom = next(path for path in artifacts if path.name.startswith("BOM_"))
            pnp = next(path for path in artifacts if path.name.startswith("PickAndPlace_"))
            if case.mechanism == "delete_bom_row":
                assert bom.read_bytes() != original_bom
                mutated = bom.read_text(encoding="utf-16").splitlines()
                assert len(mutated) == len(original_lines) - 1
                data_rows = mutated[1:]
                designators = [line.split("\t")[3] for line in data_rows]
                assert len(data_rows) == 1, (
                    f"expected 1 BOM data row after deleting D1, got {len(data_rows)}: {designators}"
                )
                assert designators == ["R1"], (
                    f"expected only ['R1'] after deleting D1, got {designators}"
                )
            elif case.mechanism == "rename_bom_designator":
                assert bom.read_bytes() != original_bom
                mutated = bom.read_text(encoding="utf-16").splitlines()
                designators = [line.split("\t")[3] for line in mutated[1:]]
                assert designators == ["D1X", "R1"], (
                    f"expected ['D1X', 'R1'] after renaming D1 to D1X, got {designators}"
                )
            elif case.mechanism == "shift_pick_and_place_position":
                assert pnp.read_bytes() != original_pnp
                # Only the PnP table changes; BOM and Gerber remain byte-identical.
                assert bom.read_bytes() == original_bom
                assert case.magnitude["delta_mm"] == 1.0
            else:
                # Gerber endpoint mutation: only the zip member's bytes change.
                gerber = next(path for path in artifacts if path.name.startswith("Gerber_") and path.suffix == ".zip")
                assert gerber.read_bytes() != (PACKAGE / gerber.name).read_bytes()
                assert bom.read_bytes() == original_bom
                assert pnp.read_bytes() == original_pnp
    finally:
        _cleanup([workspace])


_QZ_FIELD_SHAPES = [
    ("bool", True),
    ("none", None),
    ("non_numeric_str", "abc"),
    ("nan_str", "NaN"),
    ("inf_str", "inf"),
    ("neg_inf_str", "-inf"),
    ("nan_float", float("nan")),
    ("inf_float", float("inf")),
    ("huge_int", 10**400),
    ("list", []),
    ("dict", {}),
]


def _synthetic_line(record_id: str, record_type: str, body: dict) -> str:
    return inject._join_record_line(
        {"id": record_id, "type": record_type}, body)


def _expect_field_value_error(function, field: str) -> None:
    try:
        function()
    except ValueError as exc:
        assert field in str(exc), (field, str(exc))
    else:
        raise AssertionError(f"expected ValueError naming {field}")


def test_qz_finite_number_accepts_only_finite_numbers():
    for value in (0, 3, -7, 4.9, "5.5", " 6 "):
        assert inject._finite_number(value, "probe") == float(value)
    assert inject._finite_number("4.9", "layerId") == 4.9
    for name, value in _QZ_FIELD_SHAPES:
        _expect_field_value_error(
            lambda value=value, name=name:
                inject._finite_number(value, f"field_{name}"),
            f"field_{name}")


def test_qz_line_record_numeric_inputs_reject_malformed():
    valid_lines = [
        _synthetic_line("1", "LINE", {
            "netName": "N", "layerId": "6.7",
            "startX": "5.5", "startY": 0, "endX": -3.0, "endY": "2"}),
        _synthetic_line("2", "LINE", {
            "netName": "M", "layerId": 1,
            "startX": 0, "startY": 0, "endX": 5, "endY": 0}),
        _synthetic_line("3", "LINE", {}),
    ]
    records = inject._line_record_objects(valid_lines)
    assert len(records) == 2
    assert records[0]["start"] == [5.5, 0.0]
    assert records[0]["end"] == [-3.0, 2.0]
    assert records[0]["layer"] == 6
    for field in ("startX", "startY", "endX", "endY", "layerId"):
        base = {"netName": "N", "layerId": 1,
                "startX": 0, "startY": 0, "endX": 5, "endY": 0}
        good_other = _synthetic_line("2", "LINE", {
            "netName": "M", "layerId": 1,
            "startX": 0, "startY": 0, "endX": 5, "endY": 0})
        missing_body = dict(base)
        missing_body.pop(field)
        missing_lines = [
            _synthetic_line("1", "LINE", missing_body), good_other]
        _expect_field_value_error(
            lambda lines=missing_lines: inject._line_record_objects(lines),
            field)
        for name, value in _QZ_FIELD_SHAPES:
            bad_body = dict(base, **{field: value})
            bad_lines = [_synthetic_line("1", "LINE", bad_body), good_other]
            _expect_field_value_error(
                lambda lines=bad_lines: inject._line_record_objects(lines),
                field)


def test_qz_via_record_numeric_inputs_reject_malformed():
    valid_lines = [
        _synthetic_line("1", "VIA", {
            "holeDiameter": "10", "centerX": "2.5", "centerY": 3}),
        _synthetic_line("2", "VIA", {}),
        _synthetic_line("3", "VIA", {
            "holeDiameter": 0, "centerX": 0, "centerY": 0}),
    ]
    records = inject._via_records(valid_lines)
    assert len(records) == 1
    assert records[0]["center"] == [2.5, 3.0]
    base = {"holeDiameter": 10, "centerX": 0, "centerY": 0}
    for field in ("holeDiameter", "centerX", "centerY"):
        missing_body = dict(base)
        missing_body.pop(field)
        _expect_field_value_error(
            lambda body=missing_body:
                inject._via_records([_synthetic_line("1", "VIA", body)]),
            field)
        for name, value in _QZ_FIELD_SHAPES:
            bad_body = dict(base, **{field: value})
            _expect_field_value_error(
                lambda body=bad_body:
                    inject._via_records([_synthetic_line("1", "VIA", body)]),
                field)


def test_qz_open_circuit_endpoint_inputs_reject_malformed():
    workspace = _workspace()
    try:
        valid_bodies = {
            inject.DEMO_LINE_IDS["vcc_stub"]: {
                "startX": "1.5", "startY": 2, "endX": 3, "endY": 4},
            inject.DEMO_LINE_IDS["main_wire"]: {
                "startX": 320, "startY": 300, "endX": 320, "endY": 300},
            inject.DEMO_LINE_IDS["gnd_stub"]: {
                "startX": 520, "startY": 300, "endX": 520, "endY": 300},
        }
        lines = [_synthetic_line(line_id, "LINE", body)
                 for line_id, body in valid_bodies.items()]
        assert len(inject._inject_open_circuit(workspace, lines)) == 5
        for field in ("startX", "startY", "endX", "endY"):
            missing = dict(valid_bodies[inject.DEMO_LINE_IDS["vcc_stub"]])
            missing.pop(field)
            missing_lines = [_synthetic_line(
                inject.DEMO_LINE_IDS["vcc_stub"], "LINE", missing)] + lines[1:]
            _expect_field_value_error(
                lambda ls=missing_lines:
                    inject._inject_open_circuit(workspace, ls),
                field)
            for name, value in _QZ_FIELD_SHAPES:
                bad = dict(valid_bodies[inject.DEMO_LINE_IDS["vcc_stub"]],
                           **{field: value})
                bad_lines = [_synthetic_line(
                    inject.DEMO_LINE_IDS["vcc_stub"], "LINE", bad)] + lines[1:]
                _expect_field_value_error(
                    lambda ls=bad_lines:
                        inject._inject_open_circuit(workspace, ls),
                    field)
        empty_lines = [_synthetic_line(
            inject.DEMO_LINE_IDS["vcc_stub"], "LINE", {})] + lines[1:]
        _expect_field_value_error(
            lambda: inject._inject_open_circuit(workspace, empty_lines),
            "startX")
    finally:
        _cleanup([workspace])



def test_tl_inject_parameter_and_workspace_guards():
    # Round TL：seed 畸形前置拒绝、workspace 与 fixture 重叠
    # 拒绝、重复注入非空 workspace 拒绝，拒绝均无写盘副作用。
    def expect_value_error(fn, label):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError(f"{label} 应抛 ValueError")

    for bad_seed in ("x", True, 1.5, None):
        workspace = _workspace()
        try:
            expect_value_error(
                lambda: inject.inject_all(FIXTURES, workspace,
                                          seed=bad_seed),
                f"seed={bad_seed!r}")
            assert not workspace.exists() or \
                not any(workspace.iterdir()), workspace
        finally:
            _cleanup([workspace])
    # workspace 与 fixture 重叠（等同/祖先/后代）一律拒绝，
    # fixture 原件不动。
    for workspace in (PACKAGE, PACKAGE.parent, PACKAGE / "sub",
                      SCHEMATIC.parent, ROOT):
        expect_value_error(
            lambda ws=workspace: inject.inject_all(FIXTURES, ws),
            f"workspace={workspace}")
    # 重复注入同 workspace：拒绝且首轮 manifest 完好。
    workspace = _workspace()
    try:
        _cases, manifest = inject.inject_all(FIXTURES, workspace)
        expect_value_error(
            lambda: inject.inject_all(FIXTURES, workspace), "repeat")
        on_disk = json.loads(
            (workspace / "manifest.json").read_text(encoding="utf-8"))
        assert on_disk == manifest, on_disk
    finally:
        _cleanup([workspace])


if __name__ == "__main__":
    import traceback

    failures = 0
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            try:
                function()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    if failures:
        raise SystemExit(1)
