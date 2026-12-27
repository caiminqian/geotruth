# Round PI Report

Queue H step 28: check3 PAD_NET number segment
`parts[2]` counted disclosure. Baseline `b9d1ae8`,
code commit `8d133af`. No push. Pre-existing modified
reports and untracked logs untouched; code/tests
staged by filename and staged diff verified before
commit. (This round was hand-finished after the
dispatched worker died silently with zero edits.)

## Audit: which PAD_NET records check3 consumes

One read site in `src/geotruth/check3.py`
`_load_elements` (line 1859 at baseline), previously
`number=str(parts[2]) if parts[2] is not None else ""`
when building `_PadLink` on the PAD_NET branch.

Consumption gating, in read order:

- PCB-doc gate: PAD_NET sits below
  `if doc_type != "PCB": continue`, so a PAD_NET in a
  FOOTPRINT (or any non-PCB) document is never read.
- `parts = _json_id(head id)`: the head id must be a
  string starting with `[` that parses to a JSON list,
  else `parts` is `[]`; `len(parts) >= 4` is required,
  so short/unparseable head ids are skipped. On a
  consumed record the segment is therefore always
  present — there is no "missing" case, only `None`.
- `pad_id = str(parts[3]) if parts[3] is not None
  else ""`; empty `pad_id` (segment `""` or `None`)
  records are skipped before `parts[2]` is read. Any
  other segment coerces truthy (`123` -> `"123"`,
  `False` -> `"False"`, `0` -> `"0"`).
- Consumed records append to `pad_links` (duplicates
  included; exact-duplicate elements are deduped only
  at the end). Expansion later skips empty-`net`
  links, and `_resolve_pad_link` requires the
  component to exist. `_PadLink.number` has exactly
  one consumer: the by-number fallback, consulted only
  when the link's pad id misses inside the component's
  footprint pad map and exactly one pad's
  `_PadDef.number` (Round PG) equals it. A pad_id hit,
  an empty net, or an unknown component means the
  number is never used.

So "consumed" for counting = passed the PCB-doc,
segment-count, and pad_id gates and appended to
`pad_links`, mirroring Round PG/PH loader-consumption
counting (overwritten/unlinked/unused records were
still consumed).

The old expression silently coerced every present
non-string except `None`: int `1` -> `"1"` could
false-join a legal pad number `"1"` in the by-number
fallback; bool/list/dict/float became distinct
strings (`"True"`, `"['1']"`, `"{'n': 1}"`, `"1.0"`,
`"0"`). `None` already mapped to `""` via the ternary,
consistent with `""`. No disclosure anywhere.

Fixture census: 4 PAD_NET records in
`tests/fixtures/pcb_wired/PCB2.epcb2`, `parts[2]`
values `'2'`, `'1'`, `'2'`, `'1'` — all legal strings,
base count 0. (No other fixture carries PAD_NET.)

## Evidence (before fix)

Synthetic records (DOCHEAD FOOTPRINT `fp1`, PAD `p1`
num `"1"`, PAD `p2` num `"2"`, DOCHEAD PCB, LAYER,
COMPONENT `c1`, ATTR Footprint `fp1`, PAD_NET with
pad id `"nope"` so only the by-number fallback can
resolve, varied `parts[2]`) through `load_elements`:

- `parts[2]="1"` (legal): PAD element on `NET1`
  resolved. `" 1 "`: no element (verbatim, no strip).
- `parts[2]=1` (int): PAD element on `NET1` also
  resolved — false-join via `str(1) == "1"`, no count
  anywhere in stats.
- `parts[2]=123`, `True`, `False`, `0`, `1.0`,
  `["1"]`, `{"n": 1}`: no element (distinct coerced
  strings never match `"1"`), no count.
- `parts[2]=None` / `""`: no element, no count (unset
  semantics, kept).

Appended-record probes confirmed the audit: a
pad_id-hit link (`"p1"`) with segment `123` resolved
regardless; empty/`None` pad_id, empty `padNet`, and
unknown-component links produced no element; a
duplicate int-segment link deduped to one element; a
PAD_NET in the FOOTPRINT document and a 3-segment
head id were ignored next to a legal main link.

## Fix

Established `malformed_*_inputs` pattern, mirroring
Round PG's `_pad_num` (the other side of this join)
and check4's Round PC `_pad_net_number`:

- New `_pad_net_number(value, stats)` in
  `src/geotruth/check3.py`: legal = string verbatim
  (including `""`, no strip); `None` = unset, returns
  the existing default `""`, uncounted; present-
  malformed (int/bool/float/list/dict/...) counted
  once per consumed PAD_NET record on the dynamic key
  `malformed_check3_padnet_number_inputs` and falls
  back `""` — the number is never guessed. The key is
  lazily created (`stats.get(key, 0) + 1`), so
  zero-malformed stats gain no key.
- Read site: `number=_pad_net_number(parts[2],
  stats)`. Gating/order unchanged: non-PCB, short
  head-id, and empty-pad_id records never read the
  segment and stay uncounted; duplicate links count
  per record; pad_id-hit / empty-net / unknown-
  component links were consumed at load and count
  (see audit).
- Disclosure surface is cli `check3` (check3 has no
  coverage dict of its own): the key joins
  `_add_malformed_transform_keys`' dynamic-key tuple
  (nonzero only) and the `check3()` stats seed. Stats
  are passed to `check_spacing` only, so the double
  load in cli `check3` does not double-count.

## Pin test

`test_malformed_check3_padnet_number_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner, count 36 -> 37), using the synthetic
by-number-fallback harness above:

- Legal `"1"` resolves `NET1`, no key; legal `" 1 "`
  does not join pad number `"1"` (verbatim, no strip),
  no key.
- `None` / `""`: no element, no key.
- Malformed `1`, `123`, `True`, `False`, `0`, `1.0`,
  `["1"]`, `{"n": 1}`: no element (int `1` no longer
  false-joins `"1"`), count 1 each.
- Duplicates: same malformed link twice -> count 2;
  malformed plus legal duplicate -> count 1 and the
  legal link resolves.
- Skipped: non-PCB-doc link, 3-segment head id, and
  empty/`None` pad_id records carrying malformed
  segments stay uncounted.
- Consumed-but-unused: pad_id hit, empty `padNet`,
  and unknown component with segment `123` each count
  1.
- Real fixture: all 4 PAD_NET segments mutated to
  `123` -> count 4, geometry signature identical to
  the `parts[2]=""` fallback mutation.
- cli: clean fixture has no key; dirty duplicate
  synth reports
  `malformed_check3_padnet_number_inputs == 2` (no
  double count from cli's double load).

## Verification

Plain runner, `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `tests/test_check3.py`: 37 passed (was 36).
- `tests/test_check3_dedup.py`: 12 passed.
- `tests/test_check4.py`: 42 passed.
- `tests/test_check2.py`: 25 passed.

Zero-case byte-identical (relative paths, repo root),
`json.dumps(sort_keys=True, ensure_ascii=False)`,
identical before and after the fix, no
`malformed_check3_padnet_number_inputs` key:

- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233 bytes,
  sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.
- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.

## Caveats

- Behavior change is confined to present-malformed
  segments: those links now carry number `""` instead
  of a coerced string. The only observable effect is
  the by-number fallback: a malformed segment can no
  longer match any pad number (previously int `1`
  matched `"1"`; a coerced `"True"`/`"['1']"` could in
  principle match a pad literally numbered that way).
  Legal strings, `None`, and `""` are unchanged.
- Two malformed links (or a malformed link plus a
  legal `""` link) both fall back to `""`; if the
  footprint holds exactly one pad numbered `""`, the
  by-number fallback would adopt it — disclosed by
  the count, not guessed. Same shape as Round PG's
  two-malformed-pads caveat.
- Counting is at loader consumption, not final use:
  a malformed segment on a pad_id-hit, empty-net, or
  unknown-component link still counts. This matches
  Round PG/PH and discloses malformed input present
  in the file; it does not claim the link affected a
  finding.
- The neighbouring segments are still coerced:
  `parts[3]` pad_id (`str(parts[3])`, line 1887),
  `parts[1]` component_id (`str(parts[1])`, lines
  1890/1894 — `None` even becomes `"None"`), and body
  `padNet` (`str(... or "")`, line 1893). check4
  closed its analogues in Rounds PA–PC; check3 has
  not. See PJ proposal.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged by this round,
  same as all prior check3 `malformed_*` keys.

## Next (PJ proposal)

Queue H step 29: check3 PAD_NET pad_id segment
`parts[3]` counted disclosure — the primary join key
of the same record, named in the caveats above.
Single read site in `src/geotruth/check3.py`
(line 1887 at this baseline):
`pad_id = str(parts[3]) if parts[3] is not None else
""`, gating whether the link is consumed at all. An
int segment `123` becomes `"123"` and can join a pad
whose id is literally `"123"` in `_resolve_pad_link`
(footprint map, unqualified bucket, and global-unique
paths), with no disclosure; bool/list/dict segments
likewise coerce to distinct strings. Apply the same
rule adapted to check3's `""`-means-absent convention
(as in PG/PI): legal = string verbatim; `None` unset
uncounted; present-malformed counted once per
record that reaches the pad_id read (PCB-doc and
`len(parts) >= 4` gates passed — note this gate is
one step earlier than PI's, since pad_id emptiness
is itself the consumption gate) on a dynamic key
(e.g. `malformed_check3_padnet_pad_id_inputs`, only
when nonzero, surfaced via cli `check3` like the
PG/PI keys) with fallback `""`, which then skips the
link under the existing empty-pad_id rule — a
disclosed behavior change (malformed pad_id links
stop resolving by number fallback too, since the
whole link is dropped; decide explicitly whether
that or keeping the link with `pad_id=""` for
by-number resolution is intended, and pin it).
Zero-case byte-identical check against the check3
fixture output. The remaining neighbours
(`parts[1]` component_id, body `padNet`) follow as
later steps in the same family.
