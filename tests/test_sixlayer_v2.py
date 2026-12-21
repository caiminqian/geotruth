"""六层 .epru fixture 的检查③ v2 基线测试。

这些断言把“层隔离 + 真实封装/PAD_NET 关联 + POUR 多边形参与”的信息
固化下来。当前 fixture 的 5V/3V3/GND 铺铜与部分通孔存在真实几何重叠；
这些 finding 来自几何关系，不是 v1 遗留的“8 个 PAD”计数或把 12 当成
物理层号的处理。

运行：python -m pytest tests/ -q，或逐个调用 test_*（无 pytest 的纯 runner
同样适用）。
"""
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import (
    DEFAULT_POUR_CLEARANCE,
    _layers_compatible,
    _distance,
    check_spacing,
    load_elements,
    summarize_elements,
)

FIXTURE = Path(__file__).parent / "fixtures" / "sixlayer" / "fixed-node-6l.epru"

EXPECTED_NET_PAIRS = {
    ("3V3", "5V"), ("3V3", "GND"), ("3V3", "GPIO17"), ("3V3", "GPIO2"),
    ("3V3", "SCL"), ("3V3", "SDA"),
    ("5V", "GND"), ("5V", "GPIO11"), ("5V", "GPIO12"), ("5V", "GPIO13"),
    ("5V", "GPIO14"), ("5V", "GPIO15"), ("5V", "GPIO16"), ("5V", "GPIO18"),
    ("5V", "GPIO21"), ("5V", "GPIO6"), ("5V", "SPK_N"), ("5V", "SPK_P"),
    ("GND", "3V3"), ("GND", "5V"), ("GND", "GPIO11"), ("GND", "GPIO12"),
    ("GND", "GPIO13"), ("GND", "GPIO14"), ("GND", "GPIO15"), ("GND", "GPIO16"),
    ("GND", "GPIO17"), ("GND", "GPIO18"), ("GND", "GPIO2"), ("GND", "GPIO21"),
    ("GND", "GPIO6"), ("GND", "SCL"), ("GND", "SDA"), ("GND", "SPK_N"),
    ("GND", "SPK_P"),
}


def test_sixlayer_loads_all_connected_pads_and_pour_polys():
    elements = load_elements(FIXTURE)
    counts = summarize_elements(elements)
    assert counts == {"PAD": 64, "POUR": 4}, counts
    pads = [e for e in elements if e.kind == "PAD"]
    assert len(pads) == 64
    assert len({e.net for e in pads}) == 22
    # Unconnected I2C-header pads have no PAD_NET; the non-plated mounting
    # hole is not copper. Neither may be assigned a guessed net.
    net_counts = Counter(e.net for e in elements)
    expected_net_counts = {
        "3V3": 9, "5V": 14, "GND": 21,
        "GPIO2": 1, "GPIO6": 1,
        "GPIO10": 1, "GPIO11": 1, "GPIO12": 1, "GPIO13": 1, "GPIO14": 1,
        "GPIO15": 1, "GPIO16": 1, "GPIO17": 1, "GPIO18": 1,
        "GPIO21": 1,
        "LED_CHAIN1": 2, "LED_CHAIN2": 2, "LED_DIN": 2,
        "SCL": 2, "SDA": 2, "SPK_N": 1, "SPK_P": 1,
    }
    assert len(elements) == 68, (
        f"expected 68 elements, got {len(elements)}: {net_counts}"
    )
    assert net_counts == expected_net_counts, (
        f"unexpected element net counts: {net_counts}"
    )


def test_sixlayer_pad_lanes_cover_the_full_copper_stack():
    elements = load_elements(FIXTURE)
    all_layer_pads = [e for e in elements
                      if e.kind == "PAD" and len(e.layers) > 1]
    surface_pads = [e for e in elements
                    if e.kind == "PAD" and e.layers == (1,)]
    assert all_layer_pads, "expected the plated through-hole pads"
    assert surface_pads, "expected the surface pads"
    assert len(all_layer_pads) == 27, (
        f"expected 27 plated through-hole pads, got {len(all_layer_pads)}"
    )
    assert len(surface_pads) == 37, (
        f"expected 37 surface pads, got {len(surface_pads)}"
    )
    assert all(set(e.layers) == {1, 2, 15, 16, 17, 18}
               for e in all_layer_pads)
    assert all(len(e.layers) == 1 for e in surface_pads)
    pours = {e.primitive_id: e for e in elements if e.kind == "POUR"}
    assert _layers_compatible(all_layer_pads[0], pours["e35"])
    assert not _layers_compatible(surface_pads[0], pours["e35"])


def _read_lines() -> list[str]:
    return FIXTURE.read_text(encoding="utf-8").splitlines()


def _split(line):
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (ValueError, json.JSONDecodeError):
        return {}, {}


def _join(head, body) -> str:
    return json.dumps(head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _write_tmp(lines: list[str]) -> Path:
    f = tempfile.NamedTemporaryFile("w", suffix=".epru",
                                     delete=False, encoding="utf-8")
    f.write("\n".join(lines))
    f.close()
    return Path(f.name)


def _set_pour_left_edge(lines: list[str], pour_id: str, new_x: float) -> list[str]:
    """Move a left bowl edge; returns the number of modified POUR records."""
    hits = 0
    out = []
    for line in lines:
        head, body = _split(line)
        if (head.get("type") == "POUR"
                and (head.get("id") == pour_id or body.get("id") == pour_id)):
            path = body.get("path")
            outer = path[0] if isinstance(path, list) and path else None
            old_x = outer[0] if isinstance(outer, list) and len(outer) >= 4 else None
            if isinstance(old_x, (int, float)):
                for i, token in enumerate(outer):
                    if isinstance(token, (int, float)) and token == old_x:
                        outer[i] = new_x
                body = dict(body, path=path)
                line = _join(head, body)
                hits += 1
        out.append(line)
    assert hits == 1, f"POUR {pour_id} modifications = {hits}"
    return out


def test_sixlayer_pour_findings_are_all_cross_net_overlaps():
    findings = check_spacing(FIXTURE)
    # The 5V and 3V3 planes overlay many through-hole pads; the board's
    # physical geometry is layout-stage source data, not DRC-clean copper.
    assert len(findings) == 64, findings
    assert all(f.kind == "FOREIGN_NET_SHORT" for f in findings)
    # A fully enclosed foreign pad is compatible with an EDA-generated
    # anti-pad; it is a review cue, not a definitive metal-to-metal claim.
    assert all(f.level == "WARN" for f in findings)
    assert all(f.detail["tag"] == "pour-clearance-assumed" for f in findings)
    assert all(f.detail["pour_clearance_assumed"] is True for f in findings)
    kind_pairs = Counter(
        (f.detail["kind_a"], f.detail["kind_b"]) for f in findings)
    assert set(kind_pairs) == {("POUR", "PAD")}, kind_pairs
    net_pairs = set()
    for finding in findings:
        a, b = finding.detail["net_a"], finding.detail["net_b"]
        assert (a, b) in EXPECTED_NET_PAIRS, (a, b)
        net_pairs.add((a, b))
        # Same-net pad/GND-plane pairs and same-net plane-plane pairs are
        # intentionally exempt; no such pair may appear in the report.
        assert not (a == "GND" and b == "GND")
        assert not (a == "5V" and b == "5V")
        if finding.detail["kind_b"] == "PAD":
            # Only the plated through-hole pads (covered by all six copper
            # layers) are allowed to touch an inner layer. A layer-1-only
            # surface pad must not turn a 3D stack into a projected clash.
            assert finding.detail["layer_b"] == 12
        margin = finding.detail["containment_margin"]
        assert margin is not None and margin >= DEFAULT_POUR_CLEARANCE - 1e-9
    assert net_pairs == EXPECTED_NET_PAIRS, net_pairs


def test_sixlayer_pour_cut_through_pad_center_is_hard():
    # Move the 3V3 plane boundary through the centre of a 5V pad. The pad is
    # then only half enclosed; an anti-pad ring cannot be asserted, so this
    # must remain an asserted HARD overlap rather than be downgraded.
    lines = _read_lines()
    lines = _set_pour_left_edge(lines, "e36", 2527.1668)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 64, findings
    hard = [f for f in findings if f.level == "HARD"]
    assert len(hard) == 1, hard
    finding = hard[0]
    assert "tag" not in finding.detail
    assert "pour_clearance_assumed" not in finding.detail
    assert {finding.detail["net_a"], finding.detail["net_b"]} == {"5V", "3V3"}
    assert finding.detail["primitive_id_a"] == "e36", finding.detail["primitive_id_a"]
    assert finding.detail["primitive_id_b"] == "e1", finding.detail["primitive_id_b"]


def test_sixlayer_pour_intrudes_past_pad_edge_is_hard():
    # Move the 3V3 boundary from x=2480.3163 to x=2500.0. The 5V pad spans
    # x=2491.7336..2562.5998 and previously had 11.417 mil of fully
    # enclosed margin. The shifted boundary now crosses the pad by 8.2664
    # mil (more than the assumed 6 mil keepout), so part of it is outside
    # the declared pour area. A keepout cannot be assumed for an outline that
    # leaves the pad; the intersection must remain a hard overlap.
    lines = _set_pour_left_edge(_read_lines(), "e36", 2500.0)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 64, findings
    hard = [f for f in findings if f.level == "HARD"]
    assert len(hard) == 1, hard
    finding = hard[0]
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.detail["clearance"] == 0.0
    assert finding.detail["containment_margin"] is None
    assert "tag" not in finding.detail
    assert "pour_clearance_assumed" not in finding.detail
    assert {finding.detail["net_a"], finding.detail["net_b"]} == {"5V", "3V3"}
    assert finding.detail["primitive_id_a"] == "e36", finding.detail["primitive_id_a"]
    assert finding.detail["primitive_id_b"] == "e1", finding.detail["primitive_id_b"]


def test_sixlayer_pour_margin_below_keepout_is_hard():
    # Move the same boundary only to x=2486.0. The pad stays wholly inside
    # the polygon, but its nearest edge is now 5.734 mil from the boundary,
    # below the default 6 mil anti-pad allowance. The keepout assumption
    # fails, so this pair must remain HARD rather than being labelled WARN.
    lines = _set_pour_left_edge(_read_lines(), "e36", 2486.0)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 64, findings
    hard = [f for f in findings if f.level == "HARD"]
    assert len(hard) == 1, hard
    assert hard[0].kind == "FOREIGN_NET_SHORT"
    assert hard[0].detail["containment_margin"] == 5.734
    assert "tag" not in hard[0].detail
    assert "pour_clearance_assumed" not in hard[0].detail


def test_sixlayer_pour_clearance_setting_changes_warn_scope():
    # The near-edge 3V3/5V pad is 11.417 mil from the plane boundary. Raising
    # the configured keepout beyond that margin removes the anti-pad
    # assumption; the geometry and the finding count do not change.
    findings = check_spacing(FIXTURE, pour_clearance=12.0)
    assert len(findings) == 64, findings
    hard = [f for f in findings if f.level == "HARD"]
    warn = [f for f in findings if f.level == "WARN"]
    assert len(hard) == 1, hard
    assert len(warn) == 63, warn
    assert hard[0].detail["containment_margin"] == 11.417


def test_sixlayer_5v_3v3_pour_have_positive_clearance():
    elements = load_elements(FIXTURE)
    pours = [e for e in elements if e.kind == "POUR" and e.net in {"5V", "3V3"}]
    assert len(pours) == 2
    for a in pours:
        for b in pours:
            if a is not b:
                distance = _distance(a, b)
                assert distance == 78.74019999999973, (a.net, b.net, distance)
