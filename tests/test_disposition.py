"""Disposition evidence for residual check3 findings.

These tests keep the HARD7 boundary explicit: a multi-label copper island is
not a same-net proof, and a POUR outline that does not enclose the foreign
geometry is not a keepout permission.  Disposition tags may explain a
finding; they may not silently turn it into WARN.  The seeded T4 foreign-net
short is the negative control for that rule.
"""
import json
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import check3, inject
from geotruth.check3 import (
    Circle,
    Polygon,
    PourFinding,
    Segment,
    annotate_dispositions,
    scan_elements,
    summarize_dispositions,
)
from geotruth.inject import FixtureSet


ROOT = Path(__file__).resolve().parents[1]


def _pour() -> Polygon:
    return Polygon("GND", ((0.0, 0.0), (100.0, 0.0),
                           (100.0, 100.0), (0.0, 100.0)),
                  1, "pour", "POUR", (1,))


def _levels(findings):
    return [finding.level for finding in findings]


def test_multi_label_island_is_evidence_not_exoneration():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    findings = scan_elements([first, second], 6.0, 6.0)
    assert _levels(findings) == ["HARD"], findings
    annotate_dispositions(findings, [first, second])
    detail = findings[0].detail
    assert detail == {
        "center_a": [0.0, 0.0],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "co_island": True,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "PAD",
        "kind_b": "PAD",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "NET_A",
        "net_b": "NET_B",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "a",
        "primitive_id_b": "b",
        "threshold": 6.0,
    }
    assert findings[0].level == "HARD", "island membership must not soften the level"


def test_multi_label_label_count_is_recomputed_from_current_labels():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    extra = Circle("NET_A", (-6.0, 0.0), 3.0, 1, "c", "PAD", (1,))
    findings = scan_elements([first, second, extra], 6.0, 6.0)
    annotate_dispositions(findings, [first, second, extra])
    detail = findings[0].detail
    assert detail == {
        "center_a": [0.0, 0.0],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "co_island": True,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 3,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 3,
        "kind_a": "PAD",
        "kind_b": "PAD",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "NET_A",
        "net_b": "NET_B",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "a",
        "primitive_id_b": "b",
        "threshold": 6.0,
    }
    # Relabel the third island member; the tag must be recomputed from the
    # current label set instead of caching the earlier count.
    renamed_extra = replace(extra, net="NET_C")
    findings = scan_elements([first, second, renamed_extra], 6.0, 6.0)
    annotate_dispositions(findings, [first, second, renamed_extra])
    detail = findings[0].detail
    assert detail == {
        "center_a": [0.0, 0.0],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "co_island": True,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 3,
            "island_size": 3,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 3,
        "island_size": 3,
        "kind_a": "PAD",
        "kind_b": "PAD",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "NET_A",
        "net_b": "NET_B",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "a",
        "primitive_id_b": "b",
        "threshold": 6.0,
    }
    assert findings[0].level == "HARD", findings[0]


def test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved():
    foreign = Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1,
                      "line", "LINE", (1,), width=4.0)
    findings = scan_elements([_pour(), foreign], 6.0, 6.0)
    assert _levels(findings) == ["HARD"], findings
    annotate_dispositions(findings, [_pour(), foreign])
    detail = findings[0].detail
    assert detail == {
        "center_a": [50.0, 50.0],
        "center_b": [40.0, 10.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": None,
        "disposition": check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": True,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE",
        "disposition_tag": "multi_label_island__pour_outline_review",
        "evidence_tags": [
            "multi_label_copper_island",
            "pour_outline_unresolved",
        ],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": True,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }, detail
    assert findings[0].level == "HARD", "None margin is not a keepout"


def test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag():
    pour = _pour()
    # Centre-to-edge distance 8 mil, width 4 mil => copper margin 6 mil - 0.001,
    # still just below the default 6 mil keepout.
    line = Segment("NET", (10.0, 7.999), (90.0, 7.999), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, line], 6.0, 6.0)
    assert len(findings) == 1, findings
    annotate_dispositions(findings, [pour, line])
    detail = findings[0].detail
    assert detail == {
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 7.999],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": 5.999,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": 5.999,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }, detail
    assert findings[0].level == "HARD"


def test_full_enclosure_keepout_is_the_only_warn_transition():
    pour = _pour()
    line = Segment("NET", (10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, line], 6.0, 6.0)
    assert len(findings) == 1, findings
    annotate_dispositions(findings, [pour, line])
    finding = findings[0]
    assert finding.level == "WARN", finding
    # The already-WARN finding is still inside the same multi-label island;
    # the island tag is additive and must not be promoted to a downgrade rule.
    assert finding.detail == {
        "assumed_keepout_mil": 6.0,
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 10.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": 8.0,
        "disposition": "pour_clearance_assumed_warn",
        "disposition_changed": True,
        "disposition_predicate": {
            "containment_margin": 8.0,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "keepout_satisfied": True,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
        "disposition_tag": "pour_clearance_assumed_warn",
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "WARN",
        "level_after": "WARN",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_clearance_assumed": True,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "tag": "pour-clearance-assumed",
        "threshold": 6.0,
    }


def test_pour_spacing_is_not_falsely_reported_as_an_outline_gap():
    pour = _pour()
    line = Segment("NET", (105.0, 10.0), (110.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, line], 6.0, 6.0)
    assert len(findings) == 1 and findings[0].kind == "SPACING_VIOLATION", findings
    annotate_dispositions(findings, [pour, line])
    detail = findings[0].detail
    # Full-dict pin: exact match to probed sorted JSON (33 keys)
    assert detail == {
        "center_a": [50.0, 50.0],
        "center_b": [107.5, 10.0],
        "clearance": 3.0,
        "co_island": False,
        "containment_margin": None,
        "disposition": check3.DISPOSITION_FOREIGN_NET_HARD,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": True,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "LINE",
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_tag": check3.DISPOSITION_FOREIGN_NET_HARD,
        "evidence_tags": [],
        "foreign_kind": "LINE",
        "island_n_labels": None,
        "island_size": None,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": False,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }
    # Keep original small asserts as secondary checks (redundant but explicit)
    assert detail["containment_margin"] is None
    assert detail["pour_outline_unresolved"] is False
    assert findings[0].level == "HARD"


def test_annotation_flag_can_be_separated_from_geometry():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    findings = scan_elements([first, second], 6.0, 6.0,
                             attach_dispositions=False)
    # Full-dict pin before annotation: exact probed detail (17 keys, no
    # co_island/disposition keys yet)
    assert findings[0].detail == {
        "center_a": [0.0, 0.0],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "kind_a": "PAD",
        "kind_b": "PAD",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_before": "HARD",
        "net_a": "NET_A",
        "net_b": "NET_B",
        "pour_clearance": 6.0,
        "primitive_id_a": "a",
        "primitive_id_b": "b",
        "threshold": 6.0,
    }, findings[0].detail
    annotate_dispositions(findings, [first, second])
    # Full-dict pin after annotation (29 keys)
    assert findings[0].detail == {
        "center_a": [0.0, 0.0],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "co_island": True,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "PAD",
        "kind_b": "PAD",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "NET_A",
        "net_b": "NET_B",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "a",
        "primitive_id_b": "b",
        "threshold": 6.0,
    }, findings[0].detail
    assert findings[0].level == "HARD"


def test_annotation_is_level_preserving():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    findings = scan_elements([first, second], 6.0, 6.0)
    before = _levels(findings)
    annotate_dispositions(findings, [first, second])
    assert _levels(findings) == before
    summary = summarize_dispositions(findings)
    assert summary == {
        "dispositioned_hard": 1,
        "dispositions": {check3.DISPOSITION_MULTI_LABEL_REVIEW: 1},
        "evidence_tags": {
            "co_island": 1,
            "multi_label_island": 1,
            "pour_outline_unresolved": 0,
        },
        "findings": 1,
        "hard_downgrades": 0,
        "levels": {"HARD": 1},
        "raw_hard": 1,
    }, summary


def test_keepout_boundary_mutation_does_not_loosen_the_threshold():
    # Exactly 6.0 mil of copper-to-boundary room satisfies the default
    # keepout; one thousandth below it does not.  The boundary is reported,
    # not rounded away.
    pour = _pour()
    at_threshold = Segment("NET", (10.0, 8.0), (90.0, 8.0), 1,
                           "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, at_threshold], 6.0, 6.0)
    assert len(findings) == 1, findings
    assert findings[0].level == "WARN", findings[0]
    assert findings[0].detail == {
        "assumed_keepout_mil": 6.0,
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 8.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": 6.0,
        "disposition": check3.DISPOSITION_POUR_ASSUMED_WARN,
        "disposition_changed": True,
        "disposition_predicate": {
            "containment_margin": 6.0,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "keepout_satisfied": True,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
        "disposition_tag": check3.DISPOSITION_POUR_ASSUMED_WARN,
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "WARN",
        "level_after": "WARN",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_clearance_assumed": True,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "tag": "pour-clearance-assumed",
        "threshold": 6.0,
    }

    just_below = replace(at_threshold, b=(90.0, 7.999))
    findings = scan_elements([pour, just_below], 6.0, 6.0)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD", findings[0]
    assert findings[0].detail == {
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 7.999],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": 5.999,
        "disposition": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": 5.999,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": check3.DISPOSITION_MULTI_LABEL_REVIEW,
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }


def test_combined_tags_preserve_the_level_when_both_predicates_fire():
    # A crossing foreign line can also be inside a multi-net pour island.  The
    # combined disposition labels both pieces of evidence; adding a second tag
    # must not manufacture a third downgrade path.
    pour = _pour()
    line = Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, line], 6.0, 6.0)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD", findings[0]
    assert findings[0].detail == {
        "center_a": [50.0, 50.0],
        "center_b": [40.0, 10.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": None,
        "disposition": (
            check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW),
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": True,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": (
            "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE"),
        "disposition_tag": (
            check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW),
        "evidence_tags": [
            "multi_label_copper_island",
            "pour_outline_unresolved",
        ],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": True,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }, findings[0]


def test_pour_outline_not_fully_enclosed_exact_kind_severity_detail_and_message():
    # A foreign-net LINE that crosses a POUR outline is always in the same
    # copper island as the POUR and therefore carries two net labels, so
    # scan_elements reaches the combined multi-label rule instead.  Exercise
    # this branch directly with island evidence absent (the finding's second
    # element is not in the supplied element list).
    pour = _pour()
    message = "异网元素 POUR 'GND' 与 LINE 'NET' 接触/重叠（间距 0 mil）"
    finding = PourFinding(
        "FOREIGN_NET_SHORT", message, net="GND", x=50.0, y=50.0,
        level="HARD",
        detail={
            "kind_a": "POUR",
            "primitive_id_a": "pour",
            "net_a": "GND",
            "layer_a": 1,
            "layers_a": [1],
            "center_a": [50.0, 50.0],
            "kind_b": "LINE",
            "primitive_id_b": "line",
            "net_b": "NET",
            "layer_b": 1,
            "layers_b": [1],
            "center_b": [40.0, 10.0],
            "clearance": 0.0,
            "threshold": 6.0,
            "level": "HARD",
            "level_before": "HARD",
            "pour_clearance": 6.0,
            "pour_id": "pour",
            "pour_net": "GND",
            "foreign_kind": "LINE",
            "containment_margin": None,
        })
    annotate_dispositions([finding], [pour])
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.level == "HARD"
    assert finding.severity == "HARD"
    assert finding.detail == {
        "kind_a": "POUR",
        "primitive_id_a": "pour",
        "net_a": "GND",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [50.0, 50.0],
        "kind_b": "LINE",
        "primitive_id_b": "line",
        "net_b": "NET",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [40.0, 10.0],
        "clearance": 0.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "foreign_kind": "LINE",
        "containment_margin": None,
        "co_island": False,
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": True,
        "evidence_tags": ["pour_outline_unresolved"],
        "disposition": "pour_outline_unresolved_review",
        "disposition_tag": "pour_outline_unresolved_review",
        "disposition_rule": "POUR_OUTLINE_NOT_FULLY_ENCLOSED",
        "disposition_predicate": {
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
            "contains_pour": True,
            "pour_id": "pour",
            "foreign_kind": "LINE",
            "foreign_fully_inside_pour": False,
            "containment_margin": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_changed": False,
        "level_after": "HARD",
    }
    assert finding.message == message


def _workspace() -> Path:
    return Path(tempfile.mkdtemp(prefix="geotruth-disposition-"))


def test_seeded_foreign_short_is_still_hard():
    workspace = _workspace()
    try:
        cases, _manifest = inject.inject_all(FixtureSet.from_repo(ROOT),
                                             workspace)
        shorts = [case for case in cases
                  if case.failure_class == inject.FAILURE_FOREIGN_SHORT]
        assert len(shorts) == 5, shorts
        expected_counts = {
            "foreign_short-01": 4,
            "foreign_short-02": 2,
            "foreign_short-03": 3,
            "foreign_short-04": 2,
            "foreign_short-05": 2,
        }
        # Exact full-detail dict per relevant finding, ordered by sorted
        # detail JSON; probed from two byte-identical processes.
        expected_details = {'foreign_short-01': [{'center_a': [143.6, -185.0],
                               'center_b': [143.6, -185.0],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'eac46fcae6f8a8f5',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0},
                              {'center_a': [200.0, -185.0],
                               'center_b': [143.6, -185.0],
                               'clearance': -25.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'VIA',
                               'kind_b': 'LINE',
                               'layer_a': None,
                               'layer_b': 1,
                               'layers_a': [1,
                                            2,
                                            15,
                                            16,
                                            17,
                                            18,
                                            19,
                                            20,
                                            21,
                                            22,
                                            23,
                                            24,
                                            25,
                                            26,
                                            27,
                                            28,
                                            29,
                                            30,
                                            31,
                                            32,
                                            33,
                                            34,
                                            35,
                                            36,
                                            37,
                                            38,
                                            39,
                                            40,
                                            41,
                                            42,
                                            43,
                                            44,
                                            45,
                                            46],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '521e6f62e8a0c5d3',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0},
                              {'center_a': [225.0, -185.0],
                               'center_b': [143.6, -185.0],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '135d43e0da851640',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0},
                              {'center_a': [87.2, -207.2],
                               'center_b': [143.6, -185.0],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '41e89457aba326d9',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0}],
         'foreign_short-02': [{'center_a': [18.95, -229.4],
                               'center_b': [18.95, -229.4],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'VCC',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'aea348dcead51a73',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0},
                              {'center_a': [18.95, -229.4],
                               'center_b': [27.871, -229.449],
                               'clearance': -5.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'PAD',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'GND',
                               'net_b': 'VCC',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '7a3077466510ddd9',
                               'primitive_id_b': 'e8',
                               'threshold': 6.0}],
         'foreign_short-03': [{'center_a': [87.2, -207.2],
                               'center_b': [143.6, -185.0],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'VCC',
                               'net_b': '$1N1',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'aea348dcead51a73',
                               'primitive_id_b': 'eac46fcae6f8a8f5',
                               'threshold': 6.0},
                              {'center_a': [87.2, -207.2],
                               'center_b': [87.191, -229.449],
                               'clearance': -5.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'PAD',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'VCC',
                               'net_b': '$1N1',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'aea348dcead51a73',
                               'primitive_id_b': 'e7',
                               'threshold': 6.0},
                              {'center_a': [87.2, -207.2],
                               'center_b': [87.2, -207.2],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 9,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 9,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'VCC',
                               'net_b': '$1N1',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'aea348dcead51a73',
                               'primitive_id_b': '41e89457aba326d9',
                               'threshold': 6.0}],
         'foreign_short-04': [{'center_a': [177.1, -244.75],
                               'center_b': [177.1, -244.75],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '41e89457aba326d9',
                               'primitive_id_b': '7a3077466510ddd9',
                               'threshold': 6.0},
                              {'center_a': [177.1, -244.75],
                               'center_b': [177.148, -229.451],
                               'clearance': -5.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'PAD',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'GND',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': '41e89457aba326d9',
                               'primitive_id_b': 'e15',
                               'threshold': 6.0}],
         'foreign_short-05': [{'center_a': [18.95, -229.4],
                               'center_b': [18.95, -229.4],
                               'clearance': -10.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'LINE',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': 'VCC',
                               'net_b': '$1N1',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'aea348dcead51a73',
                               'primitive_id_b': 'eac46fcae6f8a8f5',
                               'threshold': 6.0},
                              {'center_a': [18.95, -229.4],
                               'center_b': [27.871, -229.449],
                               'clearance': -5.0,
                               'co_island': True,
                               'disposition': 'multi_label_island_review',
                               'disposition_changed': False,
                               'disposition_predicate': {'containment_margin': None,
                                                         'contains_pour': False,
                                                         'foreign_fully_inside_pour': False,
                                                         'foreign_kind': '',
                                                         'island_connected': True,
                                                         'island_distinct_labels': 2,
                                                         'island_size': 3,
                                                         'pour_id': None,
                                                         'pour_keepout': 6.0,
                                                         'spacing_threshold': 6.0},
                               'disposition_rule': 'MULTI_LABEL_CO_ISLAND_NOT_SAME_NET',
                               'disposition_tag': 'multi_label_island_review',
                               'evidence_tags': ['multi_label_copper_island'],
                               'island_n_labels': 2,
                               'island_size': 3,
                               'kind_a': 'LINE',
                               'kind_b': 'PAD',
                               'layer_a': 1,
                               'layer_b': 1,
                               'layers_a': [1],
                               'layers_b': [1],
                               'level': 'HARD',
                               'level_after': 'HARD',
                               'level_before': 'HARD',
                               'multi_label_island': True,
                               'net_a': '$1N1',
                               'net_b': 'VCC',
                               'pour_clearance': 6.0,
                               'pour_outline_unresolved': False,
                               'primitive_id_a': 'eac46fcae6f8a8f5',
                               'primitive_id_b': 'e8',
                               'threshold': 6.0}]}
        for case in shorts:
            findings = check3.check_spacing(workspace / case.artifacts[0])
            expected = {case.detection["source_net"],
                        case.detection["target_net"]}
            relevant = [finding for finding in findings
                        if finding.kind == "FOREIGN_NET_SHORT"
                        and {finding.detail["net_a"],
                             finding.detail["net_b"]} == expected]
            assert relevant, case.case_id
            assert len(relevant) == expected_counts[case.case_id], \
                f"{case.case_id}: got {len(relevant)}, " \
                f"expected {expected_counts[case.case_id]}"
            assert sorted((finding.detail for finding in relevant),
                          key=lambda detail: json.dumps(detail,
                                                        sort_keys=True)) == \
                expected_details[case.case_id], case.case_id
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


def test_foreign_net_geometric_contact_or_spacing_exact_kind_severity_detail_and_message():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (9.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    findings = scan_elements([first, second], 6.0, 6.0)
    assert len(findings) == 1, findings
    finding = findings[0]
    assert finding.kind == "SPACING_VIOLATION"
    assert finding.level == "HARD"
    assert finding.severity == "HARD"
    assert finding.net == "NET_A"
    assert finding.x == 0.0
    assert finding.y == 0.0
    assert finding.detail == {
        "kind_a": "PAD",
        "primitive_id_a": "a",
        "net_a": "NET_A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [0.0, 0.0],
        "kind_b": "PAD",
        "primitive_id_b": "b",
        "net_b": "NET_B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [9.0, 0.0],
        "clearance": 3.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "co_island": False,
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": False,
        "evidence_tags": [],
        "disposition": "foreign_net_hard",
        "disposition_tag": "foreign_net_hard",
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_predicate": {
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
            "contains_pour": False,
            "pour_id": None,
            "foreign_kind": "",
            "foreign_fully_inside_pour": False,
            "containment_margin": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_changed": False,
        "level_after": "HARD",
    }
    assert finding.message == (
        "异网间距 3.000 mil 小于阈值 6 mil：'NET_A' 的 PAD 与 'NET_B' 的 PAD"
    )


def test_multi_label_co_island_not_same_net_exact_kind_severity_detail_and_message():
    first = Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))
    second = Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))
    findings = scan_elements([first, second], 6.0, 6.0)
    assert len(findings) == 1, findings
    annotate_dispositions(findings, [first, second])
    finding = findings[0]
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.level == "HARD"
    assert finding.severity == "HARD"
    assert finding.detail == {
        "kind_a": "PAD",
        "primitive_id_a": "a",
        "net_a": "NET_A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [0.0, 0.0],
        "kind_b": "PAD",
        "primitive_id_b": "b",
        "net_b": "NET_B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "co_island": True,
        "island_n_labels": 2,
        "island_size": 2,
        "multi_label_island": True,
        "pour_outline_unresolved": False,
        "evidence_tags": ["multi_label_copper_island"],
        "disposition": "multi_label_island_review",
        "disposition_tag": "multi_label_island_review",
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_predicate": {
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "contains_pour": False,
            "pour_id": None,
            "foreign_kind": "",
            "foreign_fully_inside_pour": False,
            "containment_margin": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_changed": False,
        "level_after": "HARD",
    }
    assert finding.message == (
        "异网元素 PAD 'NET_A' 与 PAD 'NET_B' 接触/重叠（间距 0 mil）"
    )


def test_multi_label_island_with_unresolved_pour_outline_exact_kind_severity_detail_and_message():
    pour = _pour()
    line = Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    elements = [pour, line]
    findings = scan_elements(elements, 6.0, 6.0)
    assert len(findings) == 1, findings
    annotate_dispositions(findings, elements)
    finding = findings[0]
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.level == "HARD"
    assert finding.severity == "HARD"
    assert finding.detail == {
        "kind_a": "POUR",
        "primitive_id_a": "pour",
        "net_a": "GND",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [50.0, 50.0],
        "kind_b": "LINE",
        "primitive_id_b": "line",
        "net_b": "NET",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [40.0, 10.0],
        "clearance": -2.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "foreign_kind": "LINE",
        "containment_margin": None,
        "co_island": True,
        "island_n_labels": 2,
        "island_size": 2,
        "multi_label_island": True,
        "pour_outline_unresolved": True,
        "evidence_tags": [
            "multi_label_copper_island",
            "pour_outline_unresolved",
        ],
        "disposition": "multi_label_island__pour_outline_review",
        "disposition_tag": "multi_label_island__pour_outline_review",
        "disposition_rule": (
            "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE"),
        "disposition_predicate": {
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "contains_pour": True,
            "pour_id": "pour",
            "foreign_kind": "LINE",
            "foreign_fully_inside_pour": False,
            "containment_margin": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_changed": False,
        "level_after": "HARD",
    }
    assert finding.message == (
        "异网元素 POUR 'GND' 与 LINE 'NET' 接触/重叠（间距 -2 mil）"
    )


def test_pour_full_enclosure_and_keepout_exact_kind_severity_detail_and_message():
    pour = _pour()
    line = Segment("NET", (10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pour, line], 6.0, 6.0)
    assert len(findings) == 1, findings
    finding = findings[0]
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.level == "WARN"
    assert finding.severity == "WARN"
    assert finding.net == "GND"
    assert finding.x == 50.0
    assert finding.y == 50.0
    assert finding.detail == {
        "kind_a": "POUR",
        "primitive_id_a": "pour",
        "net_a": "GND",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [50.0, 50.0],
        "kind_b": "LINE",
        "primitive_id_b": "line",
        "net_b": "NET",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [50.0, 10.0],
        "clearance": -2.0,
        "threshold": 6.0,
        "level": "WARN",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "foreign_kind": "LINE",
        "containment_margin": 8.0,
        "tag": "pour-clearance-assumed",
        "pour_clearance_assumed": True,
        "assumed_keepout_mil": 6.0,
        "co_island": True,
        "island_n_labels": 2,
        "island_size": 2,
        "multi_label_island": True,
        "pour_outline_unresolved": False,
        "evidence_tags": ["multi_label_copper_island"],
        "disposition": "pour_clearance_assumed_warn",
        "disposition_tag": "pour_clearance_assumed_warn",
        "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
        "disposition_predicate": {
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "contains_pour": True,
            "pour_id": "pour",
            "foreign_kind": "LINE",
            "foreign_fully_inside_pour": True,
            "containment_margin": 8.0,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "keepout_satisfied": True,
        },
        "disposition_changed": True,
        "level_after": "WARN",
    }
    assert finding.message == (
        "POUR 'pour' 的 'GND' 铜包络与 LINE 'line' "
        "（'NET'）重叠；按假定 keepout 6 mil 处理由 fill 意图叠合，待人工复核"
    )


if __name__ == "__main__":
    test_multi_label_island_is_evidence_not_exoneration()
    test_multi_label_label_count_is_recomputed_from_current_labels()
    test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved()
    test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag()
    test_full_enclosure_keepout_is_the_only_warn_transition()
    test_pour_spacing_is_not_falsely_reported_as_an_outline_gap()
    test_annotation_flag_can_be_separated_from_geometry()
    test_annotation_is_level_preserving()
    test_keepout_boundary_mutation_does_not_loosen_the_threshold()
    test_combined_tags_preserve_the_level_when_both_predicates_fire()
    test_pour_outline_not_fully_enclosed_exact_kind_severity_detail_and_message()
    test_seeded_foreign_short_is_still_hard()
    test_foreign_net_geometric_contact_or_spacing_exact_kind_severity_detail_and_message()
    test_multi_label_co_island_not_same_net_exact_kind_severity_detail_and_message()
    test_multi_label_island_with_unresolved_pour_outline_exact_kind_severity_detail_and_message()
    test_pour_full_enclosure_and_keepout_exact_kind_severity_detail_and_message()
    print("16 disposition tests passed")