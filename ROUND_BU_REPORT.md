# Round BU Report

## Baseline
- HEAD at start: `64f253f49aa7a0eb9f3f8c6ff29e02ccbee52696` (`Add Round BT report`).
- Baseline pytest: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q` -> `16 passed`.

## Target
- `tests/test_attribute.py` L146: `assert set(node.evidence_ids) <= ids, node.cause_id` only checked subset membership and did not pin `tree.evidence` exact contents, so orphan extra evidence could pass.

## Probe Evidence
Reproduced `test_all_cause_evidence_ids_are_from_the_same_finding` in two separate Python processes (FOREIGN_NET_SHORT, VIA, LINE, GND, GND, clearance 0.0, pour_id None):
- Run 1 and Run 2 identical (`diff` empty):
  - `ids`: `['ev-geometry', 'ev-level', 'ev-nets']`
  - leaf `foreign_net_contact` evidence_ids: `['ev-geometry', 'ev-nets']`
- Deterministic across processes. `ev-level` is expected in `tree.evidence` even though the leaf cites only geometry+nets; pinning the observed full set is semantically justified and catches orphan findings.

## Changes
- Replaced the subset assertion at L146 with exact equality:
  `assert ids == {"ev-geometry", "ev-level", "ev-nets"}, (f"{node.cause_id}: actual evidence ids {sorted(ids)}")`.
- Failure message shows both `cause_id` and actual sorted evidence IDs.
- Existing L142-145 still pins every leaf's `evidence_ids` to `expected_evidence_ids[node.cause_id]` (`{"ev-geometry", "ev-nets"}` for `foreign_net_contact`); L141 keeps the non-empty guard.
- Only `tests/test_attribute.py` was modified.

## Verification
- Post-edit same pytest command: `16 passed in 0.10s` (count unchanged, all pass).
- Probe was deterministic before edit; no new dependencies.

## Commits
- `41f8e11d33026a362576b4fa10c9ff34062ed59c` — `test(attribute): pin evidence ids exactly` (author caiminqian <caiminqian@gmail.com>; only `tests/test_attribute.py`).
- Report committed separately; no push. Unrelated untracked files left unstaged.

## New Audit Axis (Step 7)
- Grepped `tests/` for `not in`, `all(`, `any(`, and AST-scanned `for` loops containing asserts.
- Every `all()` over a derived collection has a guard or exact-count pin:
  - test_sixlayer_v2 L77-81 (non-empty asserts), L140/231 (`len == 64`); test_report_html L305 (`len == 7`); test_disposition L321 (`assert relevant`); test_check4 L448-449 (`len == 1` each); test_kicad L136 (Counter exact), L156 (`assert shorts`), L175/181/200/204 (len pins).
- Negative `not in` assertions target scalar strings, path parts, or keys with non-vacuous inputs; no empty-collection loophole found there.
- Next concrete site for Round BV: `tests/test_inject.py` `test_manifest_artifact_records_match_bytes_and_stay_inside_workspace` iterates `manifest["cases"]` (L132 and L152) with asserts but no explicit non-empty guard or exact count in that test; an empty manifest would pass vacuously (L76 pins `len(cases) == 25` elsewhere).
- Proposal: Round BV adds `assert len(manifest["cases"]) == 25` before those loops, then audits remaining filtered-list `for` loops for the same vacuity.
