# Round AF Report — FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING thin-kind mutation round

Baseline `4e5c4e4`. Scope: `FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING` only
(emitter `src/geotruth/check3.py:575`).

## Step 1 — existing hits and baseline run

- Existing references: none in `tests/*.py` for the exact rule string; the
  enclosing disposition layer is covered by `tests/test_disposition.py`
  (11 tests, none asserted exact kind/severity/detail/message for this rule).
- Emitter: `src/geotruth/check3.py:575` (`annotate_dispositions` fallback rule).
- `python3 tests/test_disposition.py` → `11 disposition tests passed`, rc=0.

## Step 2 — mutation check (temp copy only)

- Copied `tests/fixtures/pcb_wired/PCB2.epcb2` to a temp workspace; perturbed
  the GND line `startX/endX` from `177.1` to `49.0` (sub-threshold spacing to
  the VCC pad edge, copper clearance `0.254` mil).
- Mutated: `total_findings=1`, exactly one `SPACING_VIOLATION` / `HARD`,
  `disposition_rule="FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING"`,
  `disposition="foreign_net_hard"`, `net_a=GND`, `net_b=VCC`.
- Restored original member bytes: `total_findings=0`.
- Removal makes the finding disappear; no `src` defect found, no `src` changes.

## Step 3 — dedicated regression

- Added `test_foreign_net_geometric_contact_or_spacing_exact_kind_severity_detail_and_message`
  in `tests/test_disposition.py`.
- Asserts exact kind (`SPACING_VIOLATION`), level/severity (`HARD`), net/x/y,
  exact `detail` dict (including `disposition_rule` and predicate), and exact
  message.
- Added to `__main__` runner; count updated to `12 disposition tests passed`.
- `python3 tests/test_disposition.py` → `12 disposition tests passed`, rc=0.
- Commit `828f889` (author `caiminqian <caiminqian@gmail.com>`).

## Step 4 — next queue

- Next thin kind lacking exact-kind regression:
  `MULTI_LABEL_CO_ISLAND_NOT_SAME_NET` (emitter `src/geotruth/check3.py:569`,
  zero test references; existing tests assert the disposition constant, not
  the exact rule string/detail/message).
- Full suite not run in this round (coordinator verifies); no push performed.
