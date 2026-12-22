# Round CU Report

## Baseline

Commit: `7ad6e1f` (docs: add Round CT report). CU opencode dispatches
(run_round_cu.sh, run_round_cu2.sh, pack2) both died silently with no
commit/report; coordinator completed this small round directly.

## Probe

Two separate processes, byte-identical JSON (15,996 bytes), over the 5
seeded `foreign_short` cases: relevant finding counts 4 / 2 / 3 / 2 / 2
(total 13), all level HARD, each detail dict 29 keys, disposition
`multi_label_island_review` throughout.

## Change

Edited `tests/test_disposition.py` only:

- Added `import json`; replaced the disposition multiset + detail
  key-count pins and the two `all()` grouping asserts (level HARD;
  disposition != pour-assumed WARN) in
  `test_seeded_foreign_short_is_still_hard` with exact full-detail dict
  pins per relevant finding per case, ordered by sorted detail JSON.
  Per-case counts kept. No production code changed.

## Verification

- `tests/test_disposition.py`: 16 passed.

## Commit

`e57570e` test(disposition): pin seeded foreign-short detail dicts exactly

## Audit for Round CV

- `tests/test_disposition.py`: no grouping `all()` asserts remain; the
  only `sorted(` is the exact full-detail comparison itself.
  Disposition pinning is exhausted.
- `tests/test_check3.py:325` and `:486`: sorted `(net_a, net_b,
  clearance)` tuple lists remain (lower value; full-dict pins nearby).
- Queue C (check4 all layers): copper layers are
  `Gerber_TopLayer.GTL` / `Gerber_BottomLayer.GBL`.
  `tests/test_check4.py:454` in `test_top_pad_findings_are_not_duplicated`
  still has a grouping assert
  `all(f["detail"]["layer"].startswith("TOP:") ...)` over the single
  GERBER_PAD_MISSING + single GERBER_PAD_EXTRA findings, with no
  full-dict pin.

## CV Proposal

Queue C first step: in `test_top_pad_findings_are_not_duplicated`,
probe the two findings in two byte-identical processes and replace the
`all(...startswith("TOP:"))` grouping assert with exact full finding
dict pins (missing and extras), keeping the count asserts. Then audit
remaining grouping asserts in `tests/test_check4.py` for CW.
