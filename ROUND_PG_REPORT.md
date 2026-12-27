# Round PG Report

Queue H step 26: check3 PAD body `num` counted
disclosure. Baseline `33ea5e0`, code commit `af0422b`.
No push. Pre-existing modified reports and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. (This round was
hand-finished after the dispatched worker died silently
with zero edits.)

## Audit: where the PAD `num` is consumed

One read site in `src/geotruth/check3.py` `_load_elements`,
previously `number=str(body.get("num", ""))` on the PAD
branch, landing in `_PadDef.number`. The PAD branch has
no doc-type gate (PAD definitions live in FOOTPRINT
documents, with an unqualified bucket otherwise); the
only skip before `num` is read is an empty
`primitive_id` (`str(rec.head.get("id", body.get("id",
"")))`, `if not primitive_id: continue`). Consumed PADs
are stored per footprint (`footprint_pads[doc_uuid]
[primitive_id]`, later same-id records overwrite) or in
`unqualified_pads`.

`_PadDef.number` has exactly one consumer:
`_resolve_pad_link`'s by-number fallback — when a
PAD_NET link's pad id misses inside the component's
footprint, pads with `p.number == link.number` are
collected and adopted only when exactly one matches.
So `num` is a join key against the PAD_NET number
segment `parts[2]` (itself string-judged in check4
since Round PB; check3 still coerces it, see caveats).

The old expression silently coerced every present
non-string: int `1` -> `"1"` could false-join a PAD_NET
link for number `"1"`; bool/list/dict/float became
distinct strings (`"True"`, `"['1']"`, `"{'n': 1}"`,
`"1.0"`). `None` -> `"None"`, inconsistent with
missing/`""` -> `""`. No disclosure anywhere: the
stats dict gained no key and cli `check3` output was
unchanged.

Fixture census: 4 PAD records in
`tests/fixtures/pcb_wired/PCB2.epcb2`, `num` values
`'2'`, `'1'`, `'2'`, `'1'` — all legal strings, base
count 0.

## Evidence (before fix)

Synthetic records (DOCHEAD FOOTPRINT `fp1`, PAD `p1`
with varied `num`, PAD `p2` num `"2"`, DOCHEAD PCB,
LAYER, COMPONENT `c1`, ATTR Footprint `fp1`, PAD_NET
number `"1"` with pad id `"nope"` so only the by-number
fallback can resolve) through `load_elements`:

- `num="1"` (legal): PAD element on `NET1` resolved.
- `num=1` (int): PAD element on `NET1` also resolved —
  false-join via `str(1) == "1"`, no count.
- `num=123`, `True`, `["1"]`, `{"n": 1}`, `1.0`: no
  element (distinct coerced strings never match `"1"`),
  no count.
- `num=None`: no element (`"None"`), no count;
  missing and `""`: no element (`""`), no count.

## Fix

Established `malformed_*_inputs` pattern, mirroring
`_layer_id` (Round OQ) and the check4 string helpers:

- New `_pad_num(value, stats)` in `src/geotruth/check3.py`:
  legal = string verbatim (including `""`, no strip);
  missing/`None` = unset, returns the existing default
  `""`, uncounted; present-malformed (int/bool/float/
  list/dict/...) counted once per consumed PAD record
  on the dynamic key `malformed_check3_pad_num_inputs`
  and falls back `""` — the number is never guessed.
  The key is lazily created (`stats.get(key, 0) + 1`),
  so zero-malformed stats gain no key.
- Read site: `number=_pad_num(body.get("num"), stats)`.
  Gating/order unchanged: a PAD skipped for empty
  `primitive_id` never reads `num` and stays uncounted;
  a same-id record later overwritten was still consumed
  and still counts; duplicates count per record.
- Disclosure surface is cli `check3` (check3 has no
  coverage dict of its own): the key joins
  `_add_malformed_transform_keys`' dynamic-key tuple
  (nonzero only) and the `check3()` stats seed. Stats
  are passed to `check_spacing` only, so the double
  load in cli `check3` does not double-count.

The parallel check2 PAD site was not touched (see PH
proposal).

## Pin test

`test_malformed_check3_pad_num_counted_not_guessed` in
`tests/test_check3.py` (registered in the plain runner,
count 35 -> 36), using the synthetic by-number-fallback
harness above:

- Legal `"1"` resolves `NET1`, no key; legal `" A1 "`
  with link number `" A1 "` resolves (verbatim, no
  strip), no key.
- Missing / `None` / `""`: no element, no key.
- Malformed `1`, `123`, `True`, `False`, `1.0`, `["1"]`,
  `{"n": 1}`: no element (int `1` no longer false-joins
  `"1"`), count 1 each.
- Duplicates: same malformed PAD record twice -> count
  2; malformed then legal same-id overwrite -> count 1
  and the legal number resolves.
- Skipped: empty-`primitive_id` PADs (head id missing,
  head id `""` with body id `""`) carrying malformed
  `num` stay uncounted.
- Real fixture: all 4 PADs mutated to `num=123` ->
  count 4, geometry signature identical to the `num=""`
  fallback mutation.
- cli: clean fixture has no key; dirty duplicate synth
  reports `malformed_check3_pad_num_inputs == 2` (no
  double count from cli's double load).

## Verification

Plain runner, `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `tests/test_check3.py`: 36 passed (was 35).
- `tests/test_check3_dedup.py`: 12 passed.
- `tests/test_check4.py`: 42 passed.

Zero-case byte-identical (relative paths, repo root):

- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`,
  `json.dumps(sort_keys=True, ensure_ascii=False)`:
  5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
  no `malformed_check3_pad_num_inputs` key — identical
  before and after the fix.
- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`
  same dumps: 369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
  no key — identical before and after.

## Caveats

- Behavior change is confined to present-malformed
  `num`: those pads now carry number `""` instead of a
  coerced distinct string. The only observable effect
  is the by-number fallback: a malformed `num` can no
  longer match any PAD_NET number (previously int `1`
  matched `"1"`; a coerced `"None"`/`"True"` could in
  principle match a link literally numbered that way).
  Legal strings, missing, and `""` are unchanged;
  `None` changes `"None"` -> `""` (unset semantics,
  consistent with every other `malformed_*` field).
- Two malformed pads in one footprint both fall back to
  `""`; a PAD_NET link numbered `""` would then see two
  by-number candidates and resolve neither (exactly-one
  rule) — disclosed by the count, not guessed.
- check3's PAD_NET number segment itself
  (`number=str(parts[2]) if parts[2] is not None else
  ""`) is still coerced: an int segment `1` becomes
  `"1"` and can join a legal pad number `"1"`. That is
  the check3 analogue of check4's Round PB site and a
  candidate follow-up after PH.
- `report_html` runs check3 internally without surfacing
  malformed stats; unchanged by this round, same as all
  prior check3 `malformed_*` keys.

## Next (PH proposal)

Queue H step 27: check2 PAD body `num` counted
disclosure — the parallel site named in the PF report
and deliberately untouched here. Single read site in
`src/geotruth/check2.py` (line 432 at baseline):
`"number": _as_text(body.get("num"))` when collecting
footprint pads. `_as_text` returns `None` for
missing/`None`/bool/empty-after-strip, but accepts
other non-strings via `str()` (int `123` -> `"123"`,
list/dict likewise, then stripped), so a malformed
`num` can false-join the reference-table pin number
`"123"` with no disclosure. Apply the same rule,
adapted to check2's `None`-means-absent convention:
legal = string (keep `_as_text` strip/empty->`None`
semantics for strings); missing/`None` unset uncounted;
present-malformed (including bool, which `_as_text`
currently swallows silently) counted once per consumed
PAD record on a dynamic key (e.g.
`malformed_check2_pad_num_inputs`, only when nonzero)
with fallback `None`; zero-case byte-identical check
against the check2 fixture output. Audit first which
PAD records check2 actually consumes (footprint-doc
gating, duplicate pad numbers overwriting in
`_pads_by_number`) so only consumed records count.
