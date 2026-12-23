# Round EP Report

- Baseline: `926a55e` (Round EO done).
- Scope: `tests/test_attribute.py` only; production code unchanged; no push by worker.
- Original run died after the code commit before writing this report; two EP-tail attempts also died without a report (2026-12-23 01:13 and 01:27 UTC starts, no process, no report file). Coordinator completed this report tail after independent verification (EE precedent).

## What was pinned (2 tests)

1. `test_unknown_evidence_id_falls_back_to_deterministic_tree` — model cites unknown `ev-model-memory`; added `assert tree.to_dict() == {...}` pinning the exact full result dict of the deterministic fallback tree (`foreign_net_contact`). Existing assertions kept.
2. `test_unknown_closed_enum_action_falls_back_to_deterministic_tree` — model returns closed-enum-invalid action `delete_finding`; added the same exact full-result dict pin for the deterministic fallback tree. Existing assertions kept.

Method: compact single-line `repr()` literal generated from each test's own construction, inserted after a unique anchor line (anchor count verified == 1 before replacement), matching EK–EO pins.

## Verification

- Worker: `pytest tests/test_attribute.py -q` -> `16 passed`.
- Coordinator (2026-12-23): full `tests/` -> `188 passed`; GitHub `tests/test_attribute.py` blob sha `7a246c97560365609afa06eaf0c731508e77529e` equals local `git hash-object`, so EP code is synced to caiminqian/geotruth.

## Code commit

- `33e8915` — `test(attribute): pin unknown-evidence and unknown-action fallback result dicts exactly` (only `tests/test_attribute.py`, +2 lines).

## EQ proposal

Remaining `tests/test_attribute.py` tests without a full-result dict pin: exactly 2.

1. `test_transport_failure_falls_back_to_deterministic_tree` (L374) — model raises `OSError`; pin exact `tree.to_dict()` of the deterministic fallback tree (`unmatched_finding_shape`), same compact repr + unique anchor method. This closes the file's dict-pin coverage.
2. `test_api_key_can_be_loaded_from_the_opencode_env_file` (L387) — already asserts exact values (`"file-key"` / `"process-key"`); no dict exists to pin, so no EQ change there. After EQ, next file from the EB audit table excluding done files (`test_check1`, `test_report_html`, `test_pad_hole_geometry`, `test_pad_zero_copper`, `test_arc_polyline`, `test_pad_geometry`, `test_transform_matrix`, `test_demo_fixture`, `test_inject`, `test_attribute`): `tests/test_kicad.py` (11 tests), e.g. `test_pad_position_net_layer_and_drill` and `test_trace_geometry_width_and_net`.
