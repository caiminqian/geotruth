# Round BK Report — tighten remaining attribute evidence assertions

Baseline: `feb9678` (Add Round BJ report).

## 1. Baseline

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result: `16 passed in 0.30s`, exit code `0` (expected 16 passed).

## 2. Audit (scope: `tests/test_attribute.py` only)

- L63 (`test_contact_candidate_is_bound_to_existing_evidence`): subset check
  `set(contact.evidence_ids) <= {item.evidence_id for item in tree.evidence}`
  only pinned the contact side indirectly; the tree-evidence set itself was
  not pinned. Next line already pins contact ids exactly.
- L135 (`test_all_cause_evidence_ids_are_from_the_same_finding`): loop only
  asserted `set(node.evidence_ids) <= set(ids)`, so any subset of tree
  evidence would pass; not exact per-leaf sets.

## 3. Probe Evidence

Probe script `/dev/shm/geotruth-bk-probe.py` (outside repo), run in two fresh
processes with the srs-server Python; outputs identical (`diff -u` empty,
`DIFF_EMPTY`). Sets printed as `sorted(...)`.

Observed values (both processes):

```
L63.tree_evidence_ids = ['ev-geometry', 'ev-level', 'ev-nets']
L63.node[foreign_net_contact].evidence_ids = ['ev-geometry', 'ev-nets']
L135.tree_evidence_ids = ['ev-geometry', 'ev-level', 'ev-nets']
L135.node[foreign_net_contact].evidence_ids = ['ev-geometry', 'ev-nets']
```

Both sites showed deterministic exact values, so both were tightened.

## 4. Changes (`tests/test_attribute.py` only, commit `28afc56`)

- L63: subset assertion ->
  `assert {item.evidence_id for item in tree.evidence} == {"ev-geometry", "ev-level", "ev-nets"}`
  (formatted across lines); contact exact-id assertion retained.
- L135: `ids` became a set; added
  `expected_evidence_ids = {"foreign_net_contact": {"ev-geometry", "ev-nets"}}`;
  kept the loop and its `node.cause_id` failure message on both assertions:
  exact per-leaf set equality plus the original tree-evidence subset check.
- No other edits; no invariant weakened; no src/ or other tests touched.

## 5. Verification

Same command after edits:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result: `16 passed in 0.71s`, exit code `0` (count unchanged).

## 6. Commits

- `28afc56` — Tighten remaining attribute evidence assertions
  (`tests/test_attribute.py` only, author `caiminqian <caiminqian@gmail.com>`).
- Report commit — Add Round BK report (`ROUND_BK_REPORT.md` only, same author).

## 7. Propose Next

`tests/test_attribute.py` now has 16 tests and no remaining loose subset
assertions in the audited sites. Propose next round move beyond this file:
audit `tests/test_attribute_model.py` / `tests/test_check3.py` (or nearest
attribution/check3 test modules) for similar `in` / `<=` assertions that can
be pinned to exact observed values using the same two-process probe method.
