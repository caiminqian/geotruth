# Round EL Report

- Baseline HEAD: `9c22664`
- Scope: pin exact full-result dicts in 2 tests in `tests/test_attribute.py` (no production code change, no push).
- Code commit: `51abdaa46e3cfd8d309783fa7d66f49191577901` — `test(attribute): pin spacing and pour result dicts exactly`

## What was pinned

1. `test_spacing_is_not_served_as_contact`: added `assert tree.to_dict() == {exact full dict literal}` after the existing `actions` assertion, keeping all prior assertions.
2. `test_pour_and_multiple_labels_are_additive_context_not_exoneration`: added `assert serialized == {exact full dict literal}` after `serialized = tree.to_dict()`, keeping all prior assertions.

Both literals were generated as compact single-line `repr()` output via a tiny script and inserted after verified-unique anchors (anchor occurrence count == 1), matching the existing EK pin style.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result: `16 passed in 0.11s` (all passed, 0 skipped).

## EM proposal

Next 2 tests in `tests/test_attribute.py` that still lack full-result dict pins (next in file order):

1. `test_all_cause_evidence_ids_are_from_the_same_finding`
2. `test_missing_supported_fields_escalate_instead_of_unknown_evidence`

Alternatively, one next file from the EB audit table in `ROUND_EB_REPORT.md`, excluding done files (`test_check1`, `test_report_html`, `test_pad_hole_geometry`, `test_pad_zero_copper`, `test_arc_polyline`, `test_pad_geometry`, `test_transform_matrix`, `test_demo_fixture`, `test_inject`, `test_attribute`), at most 2 specific tests.
