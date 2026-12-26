"""Dedup tests for duplicate finding emission in check3 (Round MY).

Round MX characterized the bug: ``scan_elements`` visits each pair of
*element indices* once, but repeated/coincident source records enter the
element list twice, so the same unordered geometric pair emitted duplicate
findings (lt4 ledger: 250 findings = 224 distinct pairs + 26 duplicates).
Round MY adds emission-time dedup by geometric-pair identity key (kind,
net, layers, geometry signature; ``primitive_id`` ignored).  These tests
assert the deduped behaviour plus mutation guards that genuinely distinct
pairs still emit.

Round OA adds element-level exact-identity dedup at load: repeated source
rows / ``PAD_NET`` links (same non-empty primitive_id, kind, net, layers,
full geometry) collapse before scan, so element counts and island_size
count physical primitives; coincident distinct-id primitives, unnamed
elements, and same-id elements with different geometry are retained.
"""
import copy
import json
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import (Circle, Segment, _dedup_exact_elements,
                             check_spacing, foreign_lt4_cluster_ledger,
                             load_elements, scan_elements)


def _line(net, primitive_id, y, width=2.0):
    return Segment(net, (0.0, y), (10.0, y), 1, primitive_id, "LINE",
                   (1,), width=width)


def test_duplicate_element_record_emits_once():
    # Three element records, two distinct geometric elements (A repeated
    # with the same primitive_id, plus one B).  A-B copper gap is
    # 5 - 1 - 1 = 3 mil (< 6 mil): exactly one SPACING_VIOLATION.
    a = _line("A", "a", 0.0)
    a_duplicate = _line("A", "a", 0.0)
    b = _line("B", "b", 5.0)
    findings = scan_elements([a, a_duplicate, b], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    assert findings[0].kind == "SPACING_VIOLATION"
    assert findings[0].detail["clearance"] == 3.0
    assert findings[0].detail["primitive_id_a"] == "a"
    assert findings[0].detail["primitive_id_b"] == "b"


def test_distinct_element_pair_emits_once_no_symmetric_double_count():
    a = _line("A", "a", 0.0)
    b = _line("B", "b", 5.0)
    findings = scan_elements([a, b], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    assert findings[0].kind == "SPACING_VIOLATION"
    assert findings[0].detail["clearance"] == 3.0


def test_coincident_records_with_distinct_ids_emit_once():
    # bk7258 class: same geometry under different primitive_ids is one
    # geometric pair, not two findings.
    a = _line("A", "a1", 0.0)
    a_coincident = _line("A", "a2", 0.0)
    b = _line("B", "b", 5.0)
    findings = scan_elements([b, a, a_coincident], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    assert findings[0].detail["clearance"] == 3.0


def test_both_sides_duplicated_emit_once():
    # count(A) * count(B) index pairs collapse to one geometric pair.
    elements = [_line("A", "a", 0.0), _line("A", "a", 0.0),
                _line("B", "b", 5.0), _line("B", "b", 5.0),
                _line("B", "b", 5.0)]
    findings = scan_elements(elements, min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings


def test_distinct_geometry_is_not_swallowed():
    # Mutation guard: two A lines at different positions (both violating
    # against B, with different clearances) are distinct pairs and must
    # both emit; dedup must not collapse by anchor/kind/net alone.
    a_near = _line("A", "a-near", 0.0)       # gap 3.0 mil
    a_farther = _line("A", "a-far", -1.0)    # gap 4.0 mil
    b = _line("B", "b", 5.0)
    findings = scan_elements([a_near, a_farther, b], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 2, findings
    assert sorted(f.detail["clearance"] for f in findings) == [3.0, 4.0]


def _record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return json.dumps(the_head) + "||" + json.dumps(body) + "|"


def _write(rows):
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".epcb2", delete=False, encoding="utf-8")
    handle.write("\n".join(rows))
    handle.close()
    return Path(handle.name)


def _line_row(net, primitive_id, y, width=2.0):
    return _record("LINE", {"netName": net, "startX": 0, "startY": y,
                            "endX": 10, "endY": y, "layerId": 1,
                            "width": width}, {"id": primitive_id})


def _pcb_rows():
    return [_record("DOCHEAD", {"docType": "PCB"}),
            _record("LAYER", {"layerType": "TOP"}, {"id": '["LAYER",1]'})]


def test_exact_duplicate_rows_collapse_at_load_coincident_id_retained():
    # gd32e230 class x4 exact rows + bk7258 class coincident distinct id:
    # elements 6 rows -> 3 primitives; the one HARD finding is unchanged.
    rows = _pcb_rows() + [_line_row("A", "a", 0)] * 4 + \
        [_line_row("A", "a2", 0), _line_row("B", "b", 5)]
    path = _write(rows)
    try:
        elements = load_elements(path)
        assert [e.primitive_id for e in elements] == ["a", "a2", "b"], \
            elements
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        finding = findings[0]
        assert (finding.kind, finding.level) == \
            ("SPACING_VIOLATION", "HARD"), finding
        assert (finding.detail["net_a"], finding.detail["net_b"],
                finding.detail["clearance"]) == ("A", "B", 3.0), finding
    finally:
        path.unlink()


def test_exact_duplicates_do_not_inflate_island_size():
    # Touching A/B pair with A row repeated x4: one short, island of the
    # 2 physical primitives (pre-OA island_size counted 5 rows).
    rows = _pcb_rows() + [_line_row("A", "a", 0)] * 4 + \
        [_line_row("B", "b", 1)]
    path = _write(rows)
    try:
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        assert (findings[0].kind, findings[0].level) == \
            ("FOREIGN_NET_SHORT", "HARD"), findings
        assert findings[0].detail["island_size"] == 2, findings
        assert findings[0].detail["island_n_labels"] == 2, findings
    finally:
        path.unlink()


def test_exact_duplicate_pour_rows_preserve_warn():
    pour = _record("POUR", {"netName": "GND", "layerId": 1,
                            "path": [0, 0, "L", 100, 0, 100, 100, 0, 100]},
                   {"id": "p1"})
    inside = _record("LINE", {"netName": "SIG", "startX": 40, "startY": 50,
                              "endX": 60, "endY": 50, "layerId": 1,
                              "width": 2.0}, {"id": "s1"})
    path = _write(_pcb_rows() + [pour] * 4 + [inside])
    try:
        assert [e.primitive_id for e in load_elements(path)] == \
            ["p1", "s1"]
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        assert findings[0].level == "WARN", findings
        assert findings[0].detail["tag"] == "pour-clearance-assumed", \
            findings
        assert findings[0].detail["island_size"] == 2, findings
    finally:
        path.unlink()


def test_exact_duplicate_pad_net_links_collapse():
    # Footprint expansion: repeated PAD_NET link for pad p0 expands once;
    # coincident pad p1 (distinct id, same geometry) is retained.
    pad = {"num": "1", "centerX": 0.0, "centerY": 0.0, "padAngle": 0,
           "layerId": 1, "plated": True,
           "defaultPad": {"padType": "RECT", "width": 10.0,
                          "height": 10.0}}
    rows = _pcb_rows() + [
        _record("COMPONENT", {"x": 100.0, "y": 100.0, "angle": 0},
                {"id": "e1"}),
        _record("ATTR", {"parentId": "e1", "key": "Footprint",
                         "value": "fp1"}, {"id": "attr1"}),
        _record("DOCHEAD", {"docType": "FOOTPRINT", "uuid": "fp1"}),
        _record("PAD", pad, {"id": "p0"}),
        _record("PAD", dict(pad, num="2"), {"id": "p1"}),
        _record("DOCHEAD", {"docType": "PCB"}),
    ]
    link_p0 = _record("PAD_NET", {"padNet": "A"},
                      {"id": '["PAD_NET","e1","1","p0"]'})
    rows += [link_p0] * 3 + [
        _record("PAD_NET", {"padNet": "A"},
                {"id": '["PAD_NET","e1","2","p1"]'})]
    path = _write(rows)
    try:
        elements = load_elements(path)
        assert [e.primitive_id for e in elements] == ["p0", "p1"], \
            elements
    finally:
        path.unlink()


def test_exact_key_guards():
    a = _line("A", "a", 0.0)
    # Reversed endpoints are the same geometry: collapse.
    reversed_a = Segment("A", (10.0, 0.0), (0.0, 0.0), 1, "a", "LINE",
                         (1,), width=2.0)
    assert _dedup_exact_elements([a, reversed_a]) == [a]
    # Same id/center/layer/size but rotated about the center: distinct
    # geometry, retained (center+size alone would wrongly collapse).
    rotated = Segment("A", (5.0, -5.0), (5.0, 5.0), 1, "a", "LINE",
                      (1,), width=2.0)
    assert len(_dedup_exact_elements([a, rotated])) == 2
    # Same id, different width or net: retained.
    assert len(_dedup_exact_elements([a, _line("A", "a", 0.0, 4.0)])) == 2
    assert len(_dedup_exact_elements([a, _line("B", "a", 0.0)])) == 2
    # Unnamed exact copies prove no identity: retained.
    unnamed = _line("A", "", 0.0)
    assert len(_dedup_exact_elements([unnamed, unnamed])) == 2
    # Circle hole radius is part of size: retained when it differs.
    solid = Circle("A", (0.0, 0.0), 5.0, 1, "v", "VIA", (1,))
    holed = Circle("A", (0.0, 0.0), 5.0, 1, "v", "VIA", (1,),
                   hole_radius=2.0)
    assert len(_dedup_exact_elements([solid, holed])) == 2
    assert _dedup_exact_elements([solid, solid]) == [solid]


def test_coincident_id_island_and_lt4_ledger_resolution():
    # Touching coincident pair a1/a2 (same net/geometry, distinct ids)
    # plus foreign b: one short, but island_size counts all 3 retained
    # primitives, not the 2 geometric positions.
    touching = [_line("A", "a1", 0.0), _line("A", "a2", 0.0),
                _line("B", "b", 1.0)]
    findings = scan_elements(touching, min_spacing=6.0)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings
    assert findings[0].detail["island_size"] == 3, findings
    assert findings[0].detail["island_n_labels"] == 2, findings
    # Live lt4 spacing case: emission dedup emits the geometric pair
    # once (representative a1), so the findings-only ledger sees
    # 2 distinct elements / 1 geometry and no duplicate excess; the
    # suppressed a2 is an element, not a finding-side identity.
    spacing = [_line("A", "a1", 0.0), _line("A", "a2", 0.0),
               _line("B", "b", 5.0)]
    live = scan_elements(spacing, min_spacing=6.0)
    assert len(live) == 1, live
    row, = foreign_lt4_cluster_ledger(live)
    assert (row["findings"], row["distinct_elements"],
            row["distinct_geometry"], row["hub_verdict"]) == \
        (1, 2, 1, "ISOLATED_PAIR"), row
    assert "duplicate_excess" not in row, row
    # Saved-style (pre-MY) pair of findings differing only by the
    # coincident id: ledger resolution keeps a1/a2 distinct elements
    # (3, not 2) while geometry stays 1, disclosed as coincident_id.
    saved = copy.deepcopy(live[0])
    saved.detail["primitive_id_a"] = "a2"
    row, = foreign_lt4_cluster_ledger([live[0], saved])
    assert (row["findings"], row["distinct_elements"],
            row["distinct_geometry"], row["hub_verdict"],
            row["duplicate_excess"], row["duplicate_sources"]) == \
        (2, 3, 1, "DUPLICATE_GEOMETRY", 1, {"coincident_id": 1}), row


def test_lt4_ledger_distinct_geometry_rank_not_duplicate_inflated():
    # Round OC: row order stays findings-desc, but explicit ranks expose
    # duplicate inflation.  Inflated cluster: hub vs two partners, each
    # partner duplicated under a coincident id -> 4 findings, only 2
    # distinct geometries.  Genuine cluster: hub vs three distinct
    # partners -> 3 findings, 3 distinct geometries.
    def finding(hub, prim, net, center):
        return types.SimpleNamespace(detail={
            "kind_a": "POUR", "primitive_id_a": hub, "net_a": "3V3",
            "center_a": [0.0, 0.0], "kind_b": "PAD",
            "primitive_id_b": prim, "net_b": net, "center_b": center,
            "clearance": 2.0, "disposition": "foreign_net_hard"})

    inflated = [finding("h1", "p1", "G1", [5.0, 0.0]),
                finding("h1", "p1b", "G1", [5.0, 0.0]),
                finding("h1", "p2", "G2", [6.0, 0.0]),
                finding("h1", "p2b", "G2", [6.0, 0.0])]
    genuine = [finding("h2", "q1", "G3", [15.0, 0.0]),
               finding("h2", "q2", "G4", [16.0, 0.0]),
               finding("h2", "q3", "G5", [17.0, 0.0])]
    # Note: hubs h1/h2 share kind/net/center but differ by primitive_id,
    # so the clusters stay separate element components.
    ledger = foreign_lt4_cluster_ledger(inflated + genuine)
    assert len(ledger) == 2, ledger
    first, second = ledger
    # Findings order unchanged: inflated (4) still listed first.
    assert (first["findings"], first["distinct_geometry"],
            first["findings_rank"],
            first["distinct_geometry_rank"]) == (4, 2, 1, 2), first
    assert (second["findings"], second["distinct_geometry"],
            second["findings_rank"],
            second["distinct_geometry_rank"]) == (3, 3, 2, 1), second
    # Under distinct-geometry ranking the genuine cluster outranks the
    # duplicate-inflated one, and ranks are input-order independent.
    assert foreign_lt4_cluster_ledger(genuine + inflated) == ledger


if __name__ == "__main__":
    test_duplicate_element_record_emits_once()
    test_distinct_element_pair_emits_once_no_symmetric_double_count()
    test_coincident_records_with_distinct_ids_emit_once()
    test_both_sides_duplicated_emit_once()
    test_distinct_geometry_is_not_swallowed()
    test_exact_duplicate_rows_collapse_at_load_coincident_id_retained()
    test_exact_duplicates_do_not_inflate_island_size()
    test_exact_duplicate_pour_rows_preserve_warn()
    test_exact_duplicate_pad_net_links_collapse()
    test_exact_key_guards()
    test_coincident_id_island_and_lt4_ledger_resolution()
    test_lt4_ledger_distinct_geometry_rank_not_duplicate_inflated()
    print("12 check3 dedup tests passed")
