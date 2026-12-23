# Round EO Report

- Baseline: `d2015e7` (Round EN done).
- Scope: `tests/test_attribute.py` only; production code unchanged; no push.
- Original run: died on `Transport socket error` after the code commit; this tail only wrote the report.

## What was pinned (2 tests)

1. `test_malformed_detail_value_is_treated_as_empty` (L207) — added `assert tree.to_dict() == {...}` pinning the exact full result dict for a non-mapping legacy `detail` (`unmatched_finding_shape` / `escalate_to_human`, evidence `["ev-level"]`). Existing `_cause_ids` and `evidence_ids` assertions kept.
2. `test_mapping_finding_prefers_top_level_level` (L217) — added `assert tree.to_dict() == {...}` pinning the exact full result dict for a mapping-kind finding with top-level `level="WARN"` (evidence `ev-geometry`, `ev-nets`, `ev-level` with `level: WARN`). Existing `level_evidence`, `_cause_ids` assertions kept.

Method: each expected dict generated from the target test's own construction, serialized as a compact single-line `repr()` literal, inserted after a unique anchor line (anchor count verified == 1 before replacement), matching earlier pins in the file.

## Verification

- `pytest tests/test_attribute.py -q` -> `16 passed` (in-file).
- Coordinator: full `tests/` -> `188 passed`; `tests/test_attribute.py` synced to GitHub.

## Code commit

- `81b9ba5` — `test(attribute): pin malformed-detail and mapping-level result dicts exactly` (only `tests/test_attribute.py`).

## EO proposal

Next 2 tests in `tests/test_attribute.py` still without full-result pins:

1. `test_unknown_evidence_id_falls_back_to_deterministic_tree` (L329) — model cites unknown `ev-model-memory`; pin exact `tree.to_dict()` of the deterministic fallback tree (`foreign_net_contact`, no model evidence).
2. `test_unknown_closed_enum_action_falls_back_to_deterministic_tree` (L354) — model returns closed-enum-invalid action `delete_finding`; pin exact `tree.to_dict()` of the deterministic fallback tree.

Both: same compact single-line `repr()` literal + unique anchor method, existing assertions kept.
