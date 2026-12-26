# Round OF Report — queue G review-fix merge, step 2: COMPONENT x/y

Baseline `f02a7f0`. opencode died silently (no edits, no commit, HEAD
unchanged); this round was completed manually. No push.

## Selected item and evidence

Queue G step 2 per the OE proposal: the last NT/NW unguarded parse —
check3 COMPONENT `x`/`y` via `_float` silent fallback. Position is
the component's absolute placement, so a malformed value silently
moves every pad of that component and therefore clearance findings.

Synthetic proof before the fix (fixture PCB2, 2 COMPONENTs, both
`x`/`y` mutated): `"1000"`/`"-1000"` produced geometry identical to
legal numeric 1000/−1000 (silently accepted), `True`/`True` identical
to numeric 1/1 (accepted as 1 mil), `"junk"`/`"junk"` identical to
numeric 0/0 — in all cases stats stayed
`{malformed_rotation_inputs: 0, malformed_mirror_inputs: 0}` and the
cli result carried no malformed key. Legal numeric 1000/−1000 also
changed geometry (control: the fields are actually consumed).

## Fix

`src/geotruth/check3.py`: COMPONENT `x`/`y` now go through
`_component_position`, the same strict rule as transform angles and
OE's `padAngle` (finite JSON number, non-bool; `None` = unset,
uncounted). Malformed values fall back to the existing default 0.0
and are counted per coordinate under the separate key
`malformed_position_inputs` (lazily created, so zero-malformed
stats/output gain no new key). `src/geotruth/cli.py`: check3 stats
carry the key; the dynamic-key disclosure emits it only when
nonzero, single-counted despite the double load. Legal inputs:
findings/verdicts unchanged.

Pin: `test_malformed_position_counted_not_guessed` in
`tests/test_check3.py` — `"1000"`/`True`/`"junk"`/NaN on both
coordinates each count 4 (2 COMPONENTs × x/y) with geometry equal to
legal x=0/y=0 and rotation count 0; x-only malformed counts 2;
`None` uncounted with no new key; legal 1000/−1000 changes geometry
and counts nothing; cli key absent on clean input and equals 4 (not
8) on malformed input.

## Zero case and tests (exact)

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — measured, byte-identical to baseline.
- `python3 tests/test_check3.py`: 29 passed (28 baseline + 1 OF pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed (unmodified).
- `tools/foreign_lt4_ledger.py` not rerun (per instruction).

## Caveats

Fallback to 0.0 is the retained existing default, now disclosed by
count rather than silent; whether to drop such components remains a
decision for the user (same caveat family as NT/NU/NV/NW/OE).
Counting is per coordinate as loaded (PCB COMPONENT records only,
matching where the geometry is built); footprint-local pad offsets
are not position inputs. Other `_float` fields (pad centerX/centerY,
widths, line endpoints, …) still fall back silently — they were
never on the NT/NW list, so they are not G items; check4 does not
read COMPONENT x/y, so no check4 change was needed.

## Next round OG proposal

Queue G's finite list is now exhausted: OE (padAngle) and OF
(COMPONENT x/y) closed the last two NT/NW unguarded parses, and the
OE inventory found no other one-step review fixes. Of the remaining
queue — F video material, H free mining — F is next: the OD reason
for doing G first (don't bake claims a pending fix retracts) no
longer applies, so video material can now state the malformed-input
disclosure behavior as landed. H stays last because it is unbounded;
if F turns out already satisfied, the natural H seed is the residual
silent `_float` fields noted above, taken one field family at a
time with the same counted-disclosure pattern.
