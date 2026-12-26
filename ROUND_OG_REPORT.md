# Round OG Report — queue F video material, step 1: inventory + refresh

Baseline `bd8a76d`. opencode died silently (no edits, no commit, HEAD
unchanged; its partial log only re-drafted narration already on disk);
this round was completed manually. No push. Pre-existing modified
reports (EQ/ES/EX/FL/HS/IA/JE) and untracked logs/briefs untouched.

## Inventory

Video material in repo: `docs/VIDEO_SCRIPT.md` (70 lines) and
`docs/VIDEO_SHOTLIST.md` (28 lines); no video/demo docs in repo root.
Checked against landed behavior and `docs/FOREIGN_LT4_LEDGER.md`.

Already current on disk (no change needed): the Round MY deduped live
counts — HARD 23,349 (foreign 2,333 + multi-label island 19,149 +
pour-outline 1,867), WARN 16,876, foreign bands lt4 224 / 4–6 mil
2,109 / >6 mil 0, 224 distinct lt4 pairs with 26 duplicate emissions,
pre-dedup 250/125-cluster table labelled pre-dedup, foreign-class
`FOREIGN_NET_SHORT` = 0 with all-finding SHORT 25,046, confirmed
short = 0 as observation state, T4 25/25, `pin_refs` = 4 (verified
against `src/geotruth/pin_refs.json`).

## Stale / missing, fixed (docs only, commit `f2b048d`)

1. Baseline/date stale in both docs: `4601b68` / 2026-12-20 →
   `bd8a76d` / 2026-12-27, with the qualifier that census numbers are
   the Round MY deduped counts, corpus not in-repo, not re-measured
   this round.
2. Test counts stale: 19 scripts / 193 test functions → 20 scripts /
   295 `def test_` functions, all 20 scripts run this round, exit 0.
3. Malformed-input counted disclosure was absent: added shotlist row
   and script §5 narration — rotation/mirror/padAngle/COMPONENT x·y
   malformed values fall back to existing defaults and are counted;
   cli emits `malformed_rotation_inputs` / `malformed_mirror_inputs`
   / `malformed_pad_angle_inputs` / `malformed_position_inputs` only
   when nonzero; clean input gains no key, findings/verdict unchanged
   (keys verified in `src/geotruth/cli.py` / `check3.py`).
4. Foreign clearance qualifier made explicit in both docs
   (copper-envelope basis, positive clearance, non-zero-contact, not
   confirmed short; threshold still 6.0 mil).
5. lt4 cluster ranks/verdicts added as pre-dedup evidence only:
   C001 cooleasy-pico2 18 `SINGLE_HUB_FANOUT`, C002 candis-esp32s31
   13 `SINGLE_HUB_FANOUT`, C003 gd32e230 8→2 geometries
   `DUPLICATE_GEOMETRY`; not a confirmed-short upgrade.

No code change, no findings/verdict change.
`tools/foreign_lt4_ledger.py` not rerun (per instruction).

## Tests (exact)

- `python3 tests/test_check3.py`: 29 passed.
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed.
- Additionally all 20 `tests/test_*.py` scripts run, each exit 0
  (backs the refreshed 20/295 claim); 295 = `grep -c "def test_"` sum.

## Caveats

Census numbers remain Round MY deduped counts; the corpus is not in
the repo and was not re-measured, so the docs now say so next to the
new baseline instead of implying a fresh census. Cluster
ranks/verdicts are pre-dedup (250-emission) evidence; live lt4 is 224
distinct pairs. The malformed-disclosure narration states fallback +
counting only; dropping such components remains a user decision
(same caveat family as NT–OF).

## Next round OH proposal

Queue F step 1 is done; step 2 (recording assets / shot capture) needs
the user's recording setup, so OH should take the H seed from the OF
report: residual silent `_float` fields (pad centerX/centerY, widths,
line endpoints, …), one field family at a time with the same
counted-disclosure pattern — first family: pad centerX/centerY,
synthetic proof before fix, pin in `tests/test_check3.py`, zero-case
byte-identical, no findings/verdict change on legal inputs.
