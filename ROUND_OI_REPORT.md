# Round OI Report — queue H seed step 2: PAD size/hole

Baseline `dd7c0a4`. opencode died silently (started 2026-12-27
00:02 UTC, log stopped 00:03, no edits, no commit, HEAD unchanged);
this round was completed manually. No push. Pre-existing modified
reports (EQ/ES/EX/FL/HS/IA/JE) and untracked logs/briefs untouched;
files staged by name only.

## Selected item and evidence

Queue H seed step 2 per the OH proposal: residual silent `_float`
fields, next family check3 PAD size — `defaultPad` width/height,
with `hole` width/height done in the same step (same family, count
semantics kept clear by separate keys, below).

Synthetic proof before the fix (fixture PCB2, 4 PADs, both fields
mutated; baseline 12 elements): size `"1000"` produced geometry
identical to legal numeric 1000, `True` identical to numeric 1,
`"junk"`/NaN identical to numeric 0 (12 → 8 elements, pads dropped);
hole `"1000"` identical to legal 1000 (12 → 8, copper-free), `True`
identical to numeric 1, `"junk"`/NaN identical to numeric 0 — in all
cases stats stayed
`{malformed_rotation_inputs: 0, malformed_mirror_inputs: 0}` and the
cli result carried no malformed key. Legal numeric 1000 (size and
hole) also changed geometry (control: the fields are consumed).

## Fix

`src/geotruth/check3.py`: `defaultPad` width/height now go through
`_pad_size`, `hole` width/height through `_pad_hole_size` — the same
strict rule as OH pad center (finite JSON number, non-bool; `None` =
unset, uncounted). Malformed values fall back to the existing
default 0.0 and are counted per field under separate lazily-created
keys: `malformed_pad_size_inputs` (outer size) and
`malformed_pad_hole_inputs` (drill), so outer and hole counts never
mix. Only fields actually read are judged: hole width unset means
hole height is not read and not counted (existing chain semantics
unchanged). `src/geotruth/cli.py`: check3 stats carry both keys; the
dynamic-key disclosure emits each only when nonzero, single-counted
despite the double load. Legal inputs: findings/verdicts unchanged.

Pin: `test_malformed_pad_size_and_hole_counted_not_guessed` in
`tests/test_check3.py` — `"1000"`/`True`/`"junk"`/NaN on both size
fields each count 8 (4 PADs × width/height) with geometry equal to
legal size 0 and no hole key, and vice versa for hole (geometry
equal to legal hole 0, no size key); `None` uncounted with no new
keys; hole width `None` + malformed height uncounted, geometry
unchanged; legal 1000 changes geometry (size and hole) and counts
nothing; cli keys absent on clean input and each equals 8 (not 16)
on malformed input.

Code commit `0b79484`
(`fix(check3): count malformed PAD size/hole instead of silent
_float fallback`).

## Zero case and tests (exact)

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — measured before and after the fix, byte-identical to baseline.
- `python3 tests/test_check3.py`: 31 passed (30 baseline + 1 OI pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed (unmodified).
- `tools/foreign_lt4_ledger.py` not rerun (per instruction).

## Caveats

Fallback to 0.0 is the retained existing default, now disclosed by
count rather than silent; for outer size that drops the pad, and
whether to drop such pads remains a decision for the user (same
caveat family as NT–OH). Counting is per field as loaded (PAD
records only, matching where the geometry is built). Other `_float`
fields still fall back silently: VIA `centerX`/`centerY` and
`viaDiameter`, LINE start/end points and width, and the path/arc
token parses; check4 has its own `_float` reads of the same PAD
size/hole fields and was out of scope this round.

## Next round OJ proposal

Continue queue H seed step 3: the next residual silent `_float`
family — VIA `centerX`/`centerY` and `viaDiameter` — same
counted-disclosure pattern: synthetic proof before fix, pin in
`tests/test_check3.py`, zero-case byte-identical, no
findings/verdict change on legal inputs. LINE endpoints/width and
path/arc tokens remain later families, one at a time.
