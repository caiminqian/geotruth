# Round BI Report: Membership-Only Assertions in tests/test_attribute.py

Baseline commit: `3dc2ee2` (Add Round BH report).

## 1. Baseline

`tests/test_attribute.py` at `3dc2ee2` contained 16 tests; the recorded baseline
run before the edit was `16 passed`, exit code `0`.

Command:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

## 2. Audit Summary

Diff of `tests/test_attribute.py` against `3dc2ee2` contains only the three
membership-to-exact tightenings below; no other lines changed.

| Line (baseline) | Assertion | Finding | Action |
|---|---|---|---|
| 59 | `"foreign_net_contact" in _cause_ids(tree)` | Deterministic cause-id list | Tightened to exact list |
| 64 | `"ev-nets" in contact.evidence_ids` | Deterministic evidence-id tuple | Tightened to exact tuple |
| 105-107 | three `"... " in causes` membership checks | Deterministic cause dict keys | Collapsed into exact ordered key list |

Remaining semantic membership checks left as-is, with reasons:

- L81 `"未发现零距离接触" in claims`: prose substring of generated claim.
- L142 `"伪造" in tree.candidate_leaves()[0].claim`: prose substring.
- L174 `"FOREIGN_NET_SHORT" in contact.claim`: prose substring.
- L175 `"未附两个已声明网络名" in contact.claim`: prose substring.
- L258-259 `"ev-geometry"` / `"ev-nets"` in `body["messages"][1]["content"]`:
  prompt-text substrings, not container identity.
- L203 `"foreign_net_contact" in _cause_ids(tree)`: same shape as L59 and
  tighten-able, but left as-is to respect the 3-assertion-site cap for this round
  (probe confirmed its value is `['foreign_net_contact']`).

## 3. Probe Evidence

Fresh probe script (`/dev/shm/geotruth-tmp/probe_bi_verify.py`) run in two
independent fresh processes with the srs-server Python. Sets were printed as
`sorted(...)` and dict keys in sorted-key order. Outputs:

```
cause_ids = ['foreign_net_contact']
evidence_ids = ['ev-geometry', 'ev-nets']
cause_keys = ['foreign_net_contact', 'multi_net_copper_island', 'pour_outline_unresolved']
serialized_actions = ['inspect_geometry', 'read_implied_copper', 'verify_net_declaration']
evidence_ids_set = ['ev-geometry', 'ev-island', 'ev-level', 'ev-nets', 'ev-pour']
```

`diff` between run 1 and run 2 was empty (`DIFF_EMPTY`), confirming the asserted
values are deterministic across fresh processes.

## 4. Changes (`tests/test_attribute.py` only, commit `340a34f`)

- L59: `assert "foreign_net_contact" in _cause_ids(tree)` ->
  `assert _cause_ids(tree) == ["foreign_net_contact"]`.
- L64: `assert "ev-nets" in contact.evidence_ids` ->
  `assert contact.evidence_ids == ("ev-geometry", "ev-nets")`.
- L105-107: three membership checks on `causes` ->
  `assert list(causes) == ["foreign_net_contact", "pour_outline_unresolved", "multi_net_copper_island"]`.
- No other edits; no failure messages were lost (changed assertions had none).

## 5. Verification

After the edit:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
```

Result: `16 passed in 0.39s`, exit code `0` (test count unchanged from baseline).

## 6. Commits

- `340a34f` — Tighten attribute assertions to exact observed containers
  (`tests/test_attribute.py` only, author `caiminqian <caiminqian@gmail.com>`).
- Report commit — Add Round BI report (`ROUND_BI_REPORT.md` only, same author).
- No push performed; unrelated untracked files were not staged.

## 7. Proposed Next

- Round BJ: tighten the remaining L203 `"foreign_net_contact" in _cause_ids(tree)`
  (probe-confirmed `['foreign_net_contact']`), and audit subset assertions such as
  `set(...) <= {...}` (L63, L133, L154, L294) for exact-set tightening where
  deterministic; otherwise move to the next test file's membership assertions.
