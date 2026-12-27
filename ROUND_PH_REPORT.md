# Round PH Report

Queue H step 27: check2 PAD body `num` counted
disclosure. Baseline `71959db`, code commit `3aaec49`.
No push. Pre-existing modified reports and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. (This round was
hand-finished after the dispatched worker died silently
with zero edits.)

## Audit: which PAD records check2 consumes

One read site in `src/geotruth/check2.py`
`_load_pcb_components` (line 432 at baseline),
previously `"number": _as_text(body.get("num"))` when
collecting footprint pads into `pad_defs[pad_id]`.

Consumption gating, in read order:

- No footprint-doc gate: the PCB loader records
  `current_doc_uuid` on DOCHEAD but never uses it, and
  never checks docType. A PAD record in any document
  (or after the PCB document) is consumed the same way.
- `pad_id = str(head id or body id or "")`; empty
  `pad_id` records are skipped before `num` is read.
- `centerX`/`centerY` are float-converted before
  `num` in the dict literal's evaluation order; a
  record whose center raises TypeError/ValueError
  (`"bad"`, `None`, list, ...) is skipped and its
  `num` is never read. A skipped record also does not
  overwrite an earlier `pad_defs` entry.
- Consumed records land in `pad_defs[pad_id]`; a later
  same-id record overwrites the earlier one. Only
  afterwards are pads attached to components, and only
  when a PAD_NET link's component segment matches:
  an unlinked consumed pad never reaches a component.
- `_PcbPad.number` is the join key against schematic
  pin numbers and reference-table pin numbers:
  `_pads_by_number` keeps one pad per number (later
  duplicates overwrite), `_detect_errors` compares the
  number sets, and the reference stats count unmatched
  reference numbers against symbol/pad number sets.
  `None` numbers are excluded from `_pads_by_number`.

So "consumed" for counting = passed the pad_id and
center gates and stored in `pad_defs`, mirroring Round
PG (overwritten/unlinked records were still consumed)
and check2's transform stats (unmatched components'
rotation/mirror still count).

`_as_text` returned `None` for missing/`None`/bool/
empty-after-strip, but accepted other non-strings via
`str()` then strip: int `2` -> `"2"`, `123` -> `"123"`,
`2.0` -> `"2.0"`, `["2"]` -> `"['2']"`,
`{"n": 2}` -> `"{'n': 2}"`. A malformed `num` could
false-join pin/reference number `"2"`/`"123"` with no
disclosure; bool was swallowed silently as `None`.

Fixture census: 4 PAD records in
`tests/fixtures/pcb_wired/PCB2.epcb2` (`e7`/`e15`
num `'2'`, `e8`/`e16` num `'1'`) — all legal strings,
base count 0.

## Evidence (before fix)

Synthetic mutations of D1's pad `e15` (num `"2"`) in
tmp copies of the fixture, through `check_pin_mapping`
with `references=[]`, D1 pad numbers / findings:

- `num="2"` and `" 2 "` (legal, strip): pads
  `{1, 2}`, no mismatch.
- `num=2` (int): pads `{1, 2}`, no mismatch —
  false-join via `str(2) == "2"`, no count anywhere
  in coverage.
- `num=123`, `2.0`, `["2"]`, `{"n": 2}`: pads
  `{1, "123"}` / `{1, "2.0"}` / `{1, "['2']"}` /
  `{1, "{'n': 2}"}`, mismatch reported against the
  coerced string, no count.
- `num=True`: pads `{1, None}`, mismatch, no count
  (bool silently swallowed by `_as_text`).
- Missing / `None` / `""`: pads `{1, None}`,
  mismatch, no count (unset semantics, kept).

Appended-record probes confirmed the audit: an
unlinked PAD, an empty-pad_id PAD, and bad-center
PADs (`centerX="bad"` / `None`) left component pads
unchanged; a same-id `e15` record overwrote the
stored number; a second pad linked to D1 with number
`"1"` coexisted in `pcb.pads` while `_pads_by_number`
keeps one.

## Fix

Established `malformed_*_inputs` pattern, mirroring
Round PG's check3 `_pad_num` adapted to check2's
`None`-means-absent convention:

- New `_pad_num(value, stats)` in
  `src/geotruth/check2.py`: legal = string, keeping
  `_as_text` strip / empty->`None` semantics;
  missing/`None` = unset, returns `None`, uncounted;
  present-malformed (int/bool/float/list/dict/...)
  counted once per consumed PAD record on the dynamic
  key `malformed_check2_pad_num_inputs` and falls back
  `None` — the number is never guessed. The key is
  lazily created (`stats.get(key, 0) + 1`), so
  zero-malformed coverage gains no key.
- Read site restructured only to preserve the existing
  evaluation order explicitly: center float conversion
  first (skip on TypeError/ValueError, `num` unread),
  then `"number": _pad_num(body.get("num"), stats)`.
  Gating otherwise unchanged: empty-pad_id and
  bad-center records stay uncounted; same-id
  overwritten and duplicate-number records each count;
  consumed-but-unlinked pads count (see audit).
- Disclosure surface is `check_pin_mapping` coverage:
  the stats dict passed to both loaders (renamed
  `transform_stats` -> `input_stats`, comments updated)
  is spread into coverage nonzero-only, so the lazy key
  surfaces exactly when nonzero. cli `check2` returns
  `check_pin_mapping` directly, so it inherits the key
  with no cli change.

## Pin test

`test_malformed_check2_pad_num_counted_not_guessed` in
`tests/test_check2.py` (registered in the plain runner,
count 24 -> 25), mutating D1 pad `e15` and appending
synthetic PAD/PAD_NET records:

- Legal `"2"` / `" 2 "` resolve pads `{1, 2}`, no key;
  clean fixture has no key.
- Missing / `None` / `""` / `"  "`: number `None`,
  no key.
- Malformed `2`, `123`, `True`, `False`, `2.0`,
  `["2"]`, `{"n": 2}`: count 1 each, pads `{1, None}`,
  mismatch reported (int `2` no longer false-joins).
- Duplicates: same-id malformed twice -> count 2;
  malformed then legal same-id overwrite -> count 1
  and the legal number resolves; two distinct linked
  malformed pads -> count 2, both numbers `None`.
- Skipped: empty pad_id, `centerX="bad"`,
  `centerY=None` records carrying malformed `num`
  stay uncounted.
- Consumed-but-unlinked pads (head id and body-id
  fallback) count 2 while D1 pads stay `{1, 2}`.
- Real fixture: all 4 PADs mutated to `num=123` ->
  count 4.
- cli: clean fixture has no key; dirty `e15` int `2`
  reports `malformed_check2_pad_num_inputs == 1`.

## Verification

Plain runner, `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `tests/test_check2.py`: 25 passed (was 24).
- `tests/test_check3.py`: 36 passed.
- `tests/test_check4.py`: 42 passed.

Zero-case byte-identical (relative paths, repo root),
`json.dumps(sort_keys=True, ensure_ascii=False)`,
identical before and after the fix, no
`malformed_check2_pad_num_inputs` key:

- `check_pin_mapping('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')` (also cli
  `check2` same paths): 2159 bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- Same with `references=[]`: 2645 bytes, sha256
  `5e43bf9833726175bf4bba29c070a728d5bb36e1d364cf38439633b530fd83bc`.

## Caveats

- Behavior change is confined to present-malformed
  `num`: those pads now carry number `None` instead of
  a coerced string. The observable effects are the
  number-set comparison (int `2` no longer matches
  pin `"2"`; a coerced `"123"`/`"['2']"` no longer
  appears as a pad-only number), reference-unmatched
  counting, and PIN_NET_COLLAPSE/function/polarity
  checks keyed by number. Legal strings (including
  strip/empty), missing, and `None` are unchanged;
  bool still falls back `None` but is now counted.
- Counting is at loader consumption, not final use:
  a malformed pad that is overwritten by a later
  same-id record, never linked by PAD_NET, or attached
  to an unmatched/duplicate-designator component still
  counts. This matches Round PG and the transform
  stats, and discloses malformed input present in the
  file; it does not claim the pad affected a finding.
- Two malformed pads on one component both fall back
  `None` and are both excluded from `_pads_by_number`;
  the count discloses them, no number is guessed.
- check2's own PAD_NET number segment
  (`str(link_parts[2])`) is still coerced, but in
  check2 it is recorded only in the link tuple and
  never used as a join key (attachment is by pad id,
  number comes from PAD `num`), so it cannot
  false-join here. The check3 analogue below can.

## Next (PI proposal)

Queue H step 28: check3 PAD_NET number segment
`parts[2]` counted disclosure — the follow-up named
in the PG report caveats. Single read site in
`src/geotruth/check3.py` (line 1859 at this baseline):
`number=str(parts[2]) if parts[2] is not None else ""`
when building `_PadLink` on the PCB-doc PAD_NET
branch. An int segment `1` becomes `"1"` and can join
a legal pad number `"1"` in `_resolve_pad_link`'s
by-number fallback, with no disclosure; bool/list/
dict segments likewise coerce to distinct strings.
Apply the same rule adapted to check3's
`""`-means-absent convention (as in PG's `_pad_num`):
legal = string verbatim; `None` unset uncounted;
present-malformed counted once per consumed PAD_NET
record on a dynamic key (e.g.
`malformed_check3_padnet_number_inputs`, only when
nonzero, surfaced via cli `check3` like the PG key)
with fallback `""`; zero-case byte-identical check
against the check3 fixture output. Audit first which
PAD_NET records check3 actually consumes (PCB-doc
gating, `len(parts) >= 4`, empty `pad_id` skip,
duplicate links) so only consumed records count.
