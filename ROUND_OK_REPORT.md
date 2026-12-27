# Round OK Report — queue H seed step 4: LINE endpoints/width

Baseline `b71f505`. opencode died silently (no edits, no commit,
HEAD unchanged at `b71f505`); this round was completed manually.
No push from the round itself. Pre-existing modified reports
(EQ/ES/EX/FL/HS/IA/JE) and untracked logs/briefs untouched;
files staged by name only. `tools/foreign_lt4_ledger.py` not rerun.

## Selected item and evidence

Queue H seed step 4 per the OJ proposal: residual silent `_float`
fields, next family check3 LINE `startX`/`startY`/`endX`/`endY`
and `width` (field names confirmed in the LINE branch of
`src/geotruth/check3.py`, already net-first).

Synthetic proof before the fix (fixture PCB2, 18 LINE records of
which only 7 carry `netName` and enter geometry; baseline 12
elements): `startX` `"1000"` produced geometry identical to legal
numeric 1000, `True` identical to numeric 1, `"junk"`/NaN
identical to numeric 0; `width` `"1000"` gave width 1000.0,
`True` gave 1.0, `"junk"`/NaN gave 0.0 — in all cases stats
gained no malformed key and the cli result carried none. Legal
numeric values changed geometry (control: the fields are consumed).

## Fix

`src/geotruth/check3.py`: LINE endpoints now go through
`_line_endpoint`, `width` through `_line_width`, both delegating
to the existing strict `_transform_angle` check (finite non-bool
JSON number only; `None` = unset, uncounted; malformed falls back
to the existing default 0.0). Counted-disclosure keys are separate
and lazily created: `malformed_line_endpoint_inputs` (per
coordinate) and `malformed_line_width_inputs` (per field). Read
order preserved: net check first, so only netted LINEs are judged;
endpoints are read before the degenerate (a == b) check, so a
netted LINE dropped because malformed endpoints fell back to
(0,0)==(0,0) still discloses its endpoint count (same semantics
as OJ diameter), while its `width`, read only after that check,
is neither read nor counted. `src/geotruth/cli.py`: both keys
added to the dynamic-key emitter (nonzero only) and to the check3
stats seed; stats still passed to `check_spacing` only, so the
double load single-counts.

Pin test `test_malformed_line_endpoint_and_width_counted_not_guessed`
in `tests/test_check3.py`, registered in the `__main__` runner,
printed count bumped 32 → 33. It pins: all four malformed values
(`"1000"`/`True`/`"junk"`/NaN) on all 18 LINE records count
28 = 7 netted × 4 endpoints with geometry equal to legal-zero
endpoints (12 → 5 elements) and no width key; malformed width
counts 7 with geometry equal to legal width 0; `None` uncounted
with no new keys; legal endpoint/width controls change geometry
uncounted; cli emits each key only when nonzero, single-counted
(28 / 7), absent on clean input.

## Zero case and exact counts

- Zero case: cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2`,
  `json.dumps(sort_keys=True)`, 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  — byte-identical before and after the fix. Legal inputs:
  findings/verdicts unchanged.
- `tests/test_check3.py`: **33 check3 tests passed** (baseline 32).
- `tests/test_check3_dedup.py`: **12 check3 dedup tests passed**.
- `tests/test_check4.py`: **23 check4 tests passed**.

## Caveats

- Degenerate netted LINE (a == b, legal or by fallback): `width`
  is not read, so a malformed width there is not disclosed —
  existing read order, now explicit.
- Malformed width falls back to 0.0 and the segment is retained
  at width 0, exactly as junk behaved before; only disclosure is
  new. Negative finite width remains legal input, unchanged.
- Residual silent `_float` reads remain out of scope: LINE/POLY
  `layerId`, polyline path/arc tokens in `_parse_polyline`, and
  check4's own PAD center/size/hole reads.

## Next round OL proposal

Queue H seed step 5: polyline path/arc tokens in check3
`_parse_polyline` (same counted-disclosure pattern; token stream
needs care to count per malformed token without double-counting
arc samples), or check4 PAD center/size/hole fields. Either is
one small step; path/arc keeps the sweep inside check3.
