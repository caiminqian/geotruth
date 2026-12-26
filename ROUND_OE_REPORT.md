# Round OE Report — queue G review-fix merge, step 1: PAD padAngle

Baseline `84e0bac`. opencode died silently (no edits, no commit, HEAD
unchanged); this round was completed manually. No push.

## Inventory (open caveats / pending)

Grepped `ROUND_NT/NW/NX/NY/NZ/OA/OB/OC/OD_REPORT.md` and `README.md`
for `pending|caveat`. README has no open caveat/pending items (hits
are unrelated prose). NX–OD caveats are scope/disclosure limits, not
one-step code fixes: per-board (not global) ranks, saved-250 subset
only, live corpus element count unmeasured, lt4 ledger generator
hardcoded 250 headings, footprint-scoped PAD id collapse (OA),
near-duplicates distinct by design. The only remaining unguarded
parses are NT/NW's: PAD `padAngle` via `_float` silent fallback, and
check3 COMPONENT x/y via `_float` silent fallback.

## Selected item and evidence

Selected PAD `padAngle` (highest severity: it is the pad's own
absolute rotation, so a malformed value silently changes copper
geometry and therefore clearance findings; NW required its count key
stay separate from component-transform counts).

Synthetic proof before the fix (fixture PCB2, 4 PADs, all
`padAngle` mutated): `"90"` changed element geometry (silently
accepted as 90°), `True` changed geometry (accepted as 1°), `"junk"`
silently became 0° — in all cases stats stayed
`{malformed_rotation_inputs: 0, malformed_mirror_inputs: 0}` and the
cli result carried no malformed key. Legal `90` also changed
geometry (control: the field is actually consumed).

## Fix

`src/geotruth/check3.py`: `padAngle` now goes through `_pad_angle`,
the same strict rule as transform angles (finite JSON number, non-
bool; `None` = unset, uncounted). Malformed values fall back to the
existing default 0.0 and are counted under the separate key
`malformed_pad_angle_inputs` (lazily created, so zero-malformed
stats/output gain no new key). `src/geotruth/cli.py`: check3 stats
carry the key; the dynamic-key disclosure emits it only when
nonzero, single-counted despite the double load. Legal inputs:
findings/verdicts unchanged.

Pin: `test_malformed_pad_angle_counted_not_guessed` in
`tests/test_check3.py` — `"90"`/`True`/`"junk"`/NaN each count 4,
geometry equals baseline, rotation count stays 0; `None` uncounted
with no new key; legal 90° changes geometry; cli key absent on
clean input and equals 4 (not 8) on malformed input.

## Zero case and tests (exact)

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — measured, byte-identical to baseline.
- `python3 tests/test_check3.py`: 28 passed (27 baseline + 1 OE pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed (unmodified).
- `python3 tests/test_pad_geometry.py`: 3 passed.

## Caveats

Fallback to 0.0 is the retained existing default, now disclosed by
count rather than silent; whether to drop such pads remains a
decision for the user (same caveat family as NT/NU/NV/NW). Counting
is per PAD record as loaded (footprint documents included), matching
how the geometry is built. Other `_float` fields (COMPONENT x/y,
pad centerX/centerY, widths, …) still fall back silently; check4
does not read `padAngle`, so no check4 change was needed.

## Next round OF proposal

Queue G step 2: the last NT/NW unguarded parse — check3 COMPONENT
x/y silent `_float` fallback — counted disclosure under its own key
(e.g. `malformed_position_inputs`), same strict-number rule, pin
test, zero case byte-identical. It outranks F (video) for the OD
reason (don't bake claims a pending fix retracts) and H (unbounded)
while G's finite list still has this item.
