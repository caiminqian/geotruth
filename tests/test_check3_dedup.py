"""Characterization tests for duplicate finding emission in check3.

Round MX audit (baseline 4f6046c): ``scan_elements`` visits each pair of
*element indices* once (``j <= i`` skip), but it does not deduplicate equal
element records.  ``_load_elements`` appends one element per source record /
per PAD_NET link, so a repeated LINE/VIA/PAD record (or two coincident pad
ids with the same geometry) enters the element list twice.  The same
unordered geometric pair is then paired once per duplicate index and emits
two findings with identical geometry and clearance.

These tests PIN THE CURRENT BUGGY BEHAVIOUR (duplicated count = 2).  The
dedup fix will intentionally change the first test's expected count from 2
to 1; see ROUND_MX_REPORT.md for the fix proposal and mutation guards.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import Segment, scan_elements


def _line(net, primitive_id, y, width=2.0):
    return Segment(net, (0.0, y), (10.0, y), 1, primitive_id, "LINE",
                   (1,), width=width)


def test_duplicate_element_record_emits_two_findings():
    # PINNED BUG: three element records, but only two distinct geometric
    # elements (A line repeated with the same primitive_id, plus one B line).
    # A-B copper gap is 5 - 1 - 1 = 3 mil (< 6 mil), so the pair is one
    # SPACING_VIOLATION; the duplicate A record currently produces it twice.
    a = _line("A", "a", 0.0)
    a_duplicate = _line("A", "a", 0.0)
    b = _line("B", "b", 5.0)
    findings = scan_elements([a, a_duplicate, b], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 2, findings
    assert [f.kind for f in findings] == [
        "SPACING_VIOLATION", "SPACING_VIOLATION"], findings
    assert [f.detail["clearance"] for f in findings] == [3.0, 3.0], findings
    assert [f.detail["primitive_id_a"] for f in findings] == ["a", "a"]
    assert [f.detail["primitive_id_b"] for f in findings] == ["b", "b"]
    # Both emissions describe the exact same unordered geometric pair.
    assert findings[0].detail == findings[1].detail, findings


def test_distinct_element_pair_emits_once_no_symmetric_double_count():
    # Contrast: with two distinct elements the unordered pair is visited once
    # (scan_elements skips j <= i), so there is no (a,b)/(b,a) duplicate.
    a = _line("A", "a", 0.0)
    b = _line("B", "b", 5.0)
    findings = scan_elements([a, b], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    assert findings[0].kind == "SPACING_VIOLATION"
    assert findings[0].detail["clearance"] == 3.0
    assert findings[0].detail["primitive_id_a"] == "a"
    assert findings[0].detail["primitive_id_b"] == "b"


if __name__ == "__main__":
    test_duplicate_element_record_emits_two_findings()
    test_distinct_element_pair_emits_once_no_symmetric_double_count()
    print("2 check3 dedup characterization tests passed")
