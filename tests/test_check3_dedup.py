"""Dedup tests for duplicate finding emission in check3 (Round MY).

Round MX characterized the bug: ``scan_elements`` visits each pair of
*element indices* once, but repeated/coincident source records enter the
element list twice, so the same unordered geometric pair emitted duplicate
findings (lt4 ledger: 250 findings = 224 distinct pairs + 26 duplicates).
Round MY adds emission-time dedup by geometric-pair identity key (kind,
net, layers, geometry signature; ``primitive_id`` ignored).  These tests
assert the deduped behaviour plus mutation guards that genuinely distinct
pairs still emit.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import Segment, scan_elements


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


if __name__ == "__main__":
    test_duplicate_element_record_emits_once()
    test_distinct_element_pair_emits_once_no_symmetric_double_count()
    test_coincident_records_with_distinct_ids_emit_once()
    test_both_sides_duplicated_emit_once()
    test_distinct_geometry_is_not_swallowed()
    print("5 check3 dedup tests passed")
