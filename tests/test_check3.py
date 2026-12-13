"""检查③（异网几何间距/短路）测试。

好样本：真实导出的布线 PCB（tests/fixtures/pcb_wired/PCB2.epcb2）。
坏样本：对同一份语料做真实格式变异（逐行 ``head||body|`` 不变）：把 GND 走线改
成与 ``$1N1`` 走线重叠 → FOREIGN_NET_SHORT；再改到 3 mil 平行距离、
不接触 → SPACING_VIOLATION。

同时覆盖：默认阈值上 9.569 mil 的真实间距在阈值抬到 10 mil 时升级为
SPACING_VIOLATION（阈值可配置、按实测报数，不硬凑零）。

运行：python -m pytest tests/ -q，或用纯 python runner 逐个调用 test_* 函数。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import check_spacing, load_elements

FIXTURE = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"


def _kinds(findings):
    return [f.kind for f in findings]


def _read_lines():
    return FIXTURE.read_text(encoding="utf-8").splitlines()


def _split(line):
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (ValueError, json.JSONDecodeError):
        return {}, {}


def _join(head, body):
    return json.dumps(head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _write_tmp(lines):
    f = tempfile.NamedTemporaryFile("w", suffix=".epcb2",
                                    delete=False, encoding="utf-8")
    f.write("\n".join(lines))
    f.close()
    return Path(f.name)


def _mutate_gnd_line(lines, **kwargs):
    """改写 netName 为 GND 的那条有效走线（GND 有且只有一条）。"""
    hits = 0
    out = []
    for line in lines:
        head, body = _split(line)
        if head.get("type") == "LINE" and body.get("netName") == "GND":
            body = dict(body, **kwargs)
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits == 1, f"fixture 中 GND 有效走线数应为 1，实际 {hits}"
    return out


def test_clean_fixture_has_no_foreign_net_short():
    findings = check_spacing(FIXTURE)
    assert not [f for f in findings if f.kind == "FOREIGN_NET_SHORT"], findings
    # 同网 VCC / $1N1 / GND 的走线与焊盘不应进入判定，本语料默认阈值下
    # 实测也无间距违规（没硬凑零）。
    assert findings == [], findings


def test_clean_fixture_models_expected_elements():
    elements = load_elements(FIXTURE)
    counts = {}
    for e in elements:
        counts[e.kind] = counts.get(e.kind, 0) + 1
    assert counts.get("LINE") == 7, counts
    assert counts.get("VIA") == 1, counts
    assert counts.get("PAD") == 4, counts
    nets = {e.net for e in elements}
    assert {"VCC", "GND", "$1N1"}.issubset(nets), nets


def test_larger_threshold_reports_real_spacing_violation():
    findings = check_spacing(FIXTURE, min_spacing=10.0)
    assert not [f for f in findings if f.kind == "FOREIGN_NET_SHORT"], findings
    hits = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert hits, "阈值抬到 10 mil 时必须把实测 9.569 mil 的过孔—GND 焊盘间距报出"
    assert any(abs(f.detail.get("clearance", 0.0) - 9.569) < 1e-3
               for f in hits), [f.detail for f in hits]


def test_overlapping_gnd_track_is_foreign_short():
    lines = _mutate_gnd_line(_read_lines(),
                             startX=95.0, startY=-185.0,
                             endX=115.0, endY=-185.0)
    findings = check_spacing(_write_tmp(lines))
    kinds = _kinds(findings)
    assert "FOREIGN_NET_SHORT" in kinds, findings
    short = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert any(f.detail.get("net_a") == "GND" or
               f.detail.get("net_b") == "GND" for f in short), short
    assert any({f.detail.get("net_a"), f.detail.get("net_b")} == {"GND", "$1N1"}
               for f in short), short


def test_near_parallel_track_is_spacing_violation_not_short():
    # 与 $1N1 的水平段（y=−185）平行、垂直距离 3 mil，不接触、不压在过孔内。
    lines = _mutate_gnd_line(_read_lines(),
                             startX=95.0, startY=-188.0,
                             endX=115.0, endY=-188.0)
    findings = check_spacing(_write_tmp(lines))
    kinds = _kinds(findings)
    assert "FOREIGN_NET_SHORT" not in kinds, findings
    hits = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert hits, findings
    assert any(abs(f.detail.get("clearance", 0.0) - 3.0) < 1e-6
               for f in hits), [f.detail for f in hits]


def test_cli_check3_returns_findings_and_summary():
    from geotruth import cli
    out = cli.check3(str(FIXTURE), min_spacing=10.0)
    assert out["min_spacing"] == 10.0
    assert out["elements"] == 12
    assert out["element_counts"] == {"LINE": 7, "VIA": 1, "PAD": 4}
    assert [f["kind"] for f in out["findings"]] == ["SPACING_VIOLATION"]


def test_cli_rejects_missing_spacing_value():
    from geotruth import cli
    assert cli.main(["check3"]) == 2
    assert cli.main(["check3", str(FIXTURE), "--min-spacing", "abc"]) == 2


def test_cli_check3_accepts_pour_clearance_option():
    from geotruth import cli
    out = cli.check3(str(FIXTURE), min_spacing=10.0, pour_clearance=8.0)
    assert out["pour_clearance"] == 8.0
    assert out["min_spacing"] == 10.0
    # Both options may be supplied together; neither is silently ignored.
    assert cli.main(["check3", str(FIXTURE), "--min-spacing", "10",
                     "--pour-clearance", "8"]) == 0
    assert cli.main(["check3", str(FIXTURE), "--pour-clearance=-1"]) == 2
