# Round BZ Report

Baseline HEAD: `83c5910` (Add Round BY report). Worktree clean except
pre-existing untracked logs/briefs; none staged.

## 1. Baseline

- Target: `tests/test_attribute.py::test_all_cause_evidence_ids_are_from_the_same_finding`
  (near L125). It loops `for node in tree.candidate_leaves():` with asserts inside,
  but had no pin on the number or identity of candidate leaves, so an empty
  `candidate_leaves()` would pass the loop vacuously.
- Helper `_finding(kind="FOREIGN_NET_SHORT", **detail)` builds a `SimpleNamespace`
  with `level` popped (default `"HARD"`) and remaining detail fields.
- Baseline pytest (`TMPDIR=/dev/shm/geotruth-tmp`, srs-server venv):
  `tests/test_attribute.py -q` -> **16 passed**.

## 2. Probe (two separate Python processes)

Built the same tree as the test (`FOREIGN_NET_SHORT`, `kind_a="VIA"`,
`kind_b="LINE"`, `net_a="GND"`, `net_b="GND"`, `clearance=0.0`,
`pour_id=None`), printed `[node.cause_id for node in tree.candidate_leaves()]`:

- run 1: `['foreign_net_contact']`
- run 2: `['foreign_net_contact']`

Identical across processes, count 1, matching BY's probe. Deterministic, so
pinning was safe.

## 3. Changes

Only `tests/test_attribute.py` was touched (+4 lines): before the loop added

```python
cause_ids = _cause_ids(tree)
assert cause_ids == ["foreign_net_contact"], (
    f"actual candidate cause ids {cause_ids}"
)
```

`_cause_ids` is the existing helper used throughout the file; failure message
includes the actual list.

## 4. Verification

- Same command after edit: `tests/test_attribute.py -q` -> **16 passed**
  (count unchanged from baseline), all pass.
- Diff stat: `tests/test_attribute.py | 4 ++++`, 1 file changed.

## 5. Commits

- `34e7e1c` — author `caiminqian <caiminqian@gmail.com>` —
  `test(attribute): pin candidate leaves exactly` (code only, no untracked
  files staged).
- Report commit added separately at the end (`Add Round BZ report`). No push.

## 6. New Audit: assertion-strength sweep

Axis (vacuous-loop sweep exhausted per BY): filtered-list asserts that only
check non-empty / subset / membership where an exact count or exact id set is
deterministically probeable.

Scanned `tests/test_kicad.py` and `tests/test_check3.py`:
- `tests/test_check3.py`: filtered lists are consistently followed by exact
  `len(...) == N` or exact `== []` / exact dict assertions (e.g. L92-95,
  L159-161, L322-329, L483-488). No weak filtered-list site found.
- `tests/test_kicad.py`: one concrete weak site at L152-157
  `test_accident_board_reports_foreign_net_short`:
  - `assert findings, "事故版必须至少报出一条几何短路/间距 HARD"` (non-empty only)
  - `shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]`
  - `assert shorts, findings` (non-empty only)
  - `assert all(f.level == "HARD" for f in shorts)`
  Exact counts/ids are not pinned in this test (they are pinned indirectly in
  the neighbouring `test_accident_board_also_reports_near_pad_edge_spacing`).

Probe of this candidate (two separate processes, same call
`kicad.check_kicad_pcb(ACCIDENT)`):

- run 1 / run 2 identical:
  - `findings` = `[('SPACING_VIOLATION','HARD'), ('FOREIGN_NET_SHORT','HARD')]`
  - `len(shorts) == 1`
  - exact short ids:
    `[('3V3','GND','pad:J1-4P-TH-2.54:1','segment:4','PAD','LINE')]`
    i.e. `net_a='3V3'`, `net_b='GND'`, `primitive_id_a='pad:J1-4P-TH-2.54:1'`,
    `primitive_id_b='segment:4'`, `kind_a='PAD'`, `kind_b='LINE'`.

## 7. Proposal for Round CA

Pin the filtered lists in `tests/test_kicad.py::test_accident_board_reports_foreign_net_short`:

- Replace non-empty `assert findings` with `assert len(findings) == 2` (or keep
  as a guard) and pin `len(shorts) == 1` plus the exact tuple set above, with
  actual value in failure message. Deterministic per two-process probe.
