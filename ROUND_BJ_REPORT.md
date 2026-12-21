# Round BJ Report: Tightening Membership and Subset Assertions

Working baseline: `b8a759d` (Add Round BI report; `bf1d9d2` is present in
history). Scope limited to `tests/test_attribute.py`.

## 1. Baseline

Command:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result before edits: `16 passed`, exit code `0`.

## 2. Audit

Candidate sites identified by grep:

| Line | Assertion | Decision |
|---|---|---|
| 205 | `"foreign_net_contact" in _cause_ids(tree)` | Tightened to exact list |
| 63 | `set(contact.evidence_ids) <= {item.evidence_id ...}` | Left as-is |
| 135 | `set(node.evidence_ids) <= set(ids)` (loop) | Left as-is |
| 156 | `set(tree.candidate_leaves()[0].evidence_ids) <= {...}` | Tightened to exact sets |
| 296 | `set(contact.evidence_ids) <= {item.evidence_id ...}` | Tightened to exact set |

Reasons for leaving other sites:

- L63: the immediately preceding assertion already pins
  `contact.evidence_ids == ("ev-geometry", "ev-nets")`; the subset line only
  checks containment in tree evidence. Left untouched because the 2-subset cap
  was used on L156 and L296.
- L135: loop invariant over all candidate leaves ("every node's evidence comes
  from the same finding"). Replacing it with a per-node constant would hard-code
  the current single-leaf shape and weaken the generic invariant.

## 3. Probe Evidence

Probe script: `/dev/shm/geotruth-tmp/probe_bj.py`, run in two fresh processes
with the srs-server Python. Sets printed as `sorted(...)`; dict keys sorted;
tuples converted to lists. `diff -u` between both outputs was empty
(`DIFF_EMPTY`).

Observed values (identical in both processes):

```
L205.cause_ids = ['foreign_net_contact']
L205.evidence_ids = ['ev-geometry', 'ev-nets', 'ev-level']
L63.tree_evidence_ids = ['ev-geometry', 'ev-level', 'ev-nets']
L63.contact_evidence_ids = ['ev-geometry', 'ev-nets']
L135.tree_evidence_ids = ['ev-geometry', 'ev-level', 'ev-nets']
L135.node[foreign_net_contact].evidence_ids = ['ev-geometry', 'ev-nets']
L156.tree_evidence_ids = ['ev-level']
L156.leaf0_evidence_ids = ['ev-level']
L296.tree_evidence_ids = ['ev-geometry', 'ev-level', 'ev-nets']
L296.contact_evidence_ids = ['ev-geometry', 'ev-nets']
```

## 4. Changes (`tests/test_attribute.py` only, commit `6bb49f2`)

- L205: `assert "foreign_net_contact" in _cause_ids(tree)` ->
  `assert _cause_ids(tree) == ["foreign_net_contact"]`.
- L156: subset check ->
  `assert set(tree.candidate_leaves()[0].evidence_ids) == {item.evidence_id for item in tree.evidence} == {"ev-level"}` (formatted across lines).
- L296: `assert set(contact.evidence_ids) <= {item.evidence_id for item in tree.evidence}`
  -> `assert set(contact.evidence_ids) == {"ev-geometry", "ev-nets"}`.
- No other edits; no failure messages were lost (changed assertions had none).

## 5. Verification

Same command after edits:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result: `16 passed in 0.53s`, exit code `0` (test count unchanged from baseline).

## 6. Commits

- `6bb49f2` — Tighten attribute assertions to exact observed values
  (`tests/test_attribute.py` only, author `caiminqian <caiminqian@gmail.com>`).
- Report commit — Add Round BJ report (`ROUND_BJ_REPORT.md` only, same author).

## 7. Propose Next

- Round BK could revisit L63 and L135: tighten L63's tree-evidence side to
  `{"ev-geometry", "ev-level", "ev-nets"}` and L135 to exact per-leaf evidence
  sets while retaining the loop's failure message (`node.cause_id`).
