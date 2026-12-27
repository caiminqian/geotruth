# Round PJ Report

Queue H step 29: check3 PAD_NET pad_id segment
`parts[3]` counted disclosure. Baseline `417d9a8`,
code commit `be41a05`. No push. Pre-existing modified
reports and untracked logs untouched; code/tests
staged by filename and staged diff verified before
commit. (This round was hand-finished after the
dispatched worker died silently with zero edits.)

## Audit: which PAD_NET records check3 consumes

One read site in `src/geotruth/check3.py`
`_load_elements` (line 1887 at baseline), previously
`pad_id = str(parts[3]) if parts[3] is not None else
""` on the PAD_NET branch, with `if pad_id:` gating
whether the `_PadLink` is appended at all.

Consumption gating, in read order:

- PCB-doc gate: PAD_NET sits below
  `if doc_type != "PCB": continue`, so a PAD_NET in a
  FOOTPRINT (or any non-PCB) document is never read.
- `parts = _json_id(head id)`: the head id must be a
  string starting with `[` that parses to a JSON list,
  else `parts` is `[]`; `len(parts) >= 4` is required,
  so short/unparseable head ids are skipped. On a
  record reaching the pad_id read the segment is
  therefore always present — there is no "missing"
  case, only `None`.
- Pad_id emptiness is itself the consumption gate —
  one step earlier than Round PI's number segment:
  empty `pad_id` (segment `""` or `None`) records are
  skipped before `parts[1]`, `parts[2]`, and body
  `padNet` are read. Any other segment coerced truthy
  (`123` -> `"123"`, `False` -> `"False"`, `0` ->
  `"0"`), so even falsy malformed segments consumed
  the link.
- Consumed records append to `pad_links` (duplicates
  included; exact-duplicate elements are deduped only
  at the end). Expansion later skips empty-`net`
  links, and `_resolve_pad_link` requires the
  component to exist. `_PadLink.pad_id` is the primary
  join key: footprint pad map first, then (no footprint
  map) the unqualified bucket and the global-unique
  footprint search; only a pad_id miss inside a
  footprint map falls through to the by-number
  fallback (Round PG/PI).

So "counted" = passed the PCB-doc and segment-count
gates and reached the pad_id read, mirroring Round
PG/PH/PI loader-consumption counting. Empty-net and
unknown-component links count (neither is a load-time
gate); non-PCB and short-head-id records never reach
the read and stay uncounted.

Evaluation order vs the Round PI counter: `parts[3]`
is read before `parts[2]`. A malformed (or empty/
`None`) pad_id drops the link before the number
segment is read, so that record's number segment is
never consumed and its malformedness is not counted —
the same rule PI pinned for empty/`None` pad_id
records. A legal non-empty pad_id lets `parts[2]` be
judged independently. Each counter owns one segment,
each segment counts at most once per record, and no
record double-counts; the one masking direction
(malformed pad_id pre-empts number counting) is the
documented gate order, pinned in tests.

The old expression silently coerced every present
non-string except `None`: int `123` -> `"123"` could
false-join a pad whose id is literally `"123"`;
bool/list/dict/float became distinct strings
(`"True"`, `"['123']"`, `"{'id': '123'}"`, `"123.0"`)
that could likewise join a pad literally id'd that
way; `0`/`False` coerced truthy and consumed links
that then resolved by number. `None` already mapped
to `""` via the ternary, consistent with `""`. No
disclosure anywhere.

Fixture census: 4 PAD_NET records in
`tests/fixtures/pcb_wired/PCB2.epcb2`, `parts[3]`
values `'e15'`, `'e16'`, `'e7'`, `'e8'` — all legal
strings, base count 0. (No other fixture carries
PAD_NET.)

## Evidence (before fix)

Synthetic records (DOCHEAD FOOTPRINT `fp1`, PAD `123`
num `"1"`, PAD `p2` num `"2"`, DOCHEAD PCB, LAYER,
COMPONENT `c1`, ATTR Footprint `fp1`, PAD_NET with
number segment `"9"` so only the pad_id join can
resolve, varied `parts[3]`) through `load_elements`:

- `parts[3]="123"` (legal): PAD element on `NET1`
  resolved. `" 123 "`: no element (verbatim, no
  strip). Legal miss `"nope"` with segment `"1"`:
  resolved via by-number fallback.
- `parts[3]=123` (int): PAD element on `NET1` also
  resolved — false-join via `str(123) == "123"`, no
  count anywhere in stats.
- `parts[3]=True` against a pad id'd `"True"`, and
  `["123"]` against a pad id'd `"['123']"`: both
  resolved — false-joins via the coerced strings.
- `parts[3]=999` with legal number `"1"`: resolved
  by number (coerced `"999"` misses, fallback hits).
  `0` and `False` with number `"1"` likewise resolved
  by number — falsy segments coerced truthy (`"0"`,
  `"False"`) and consumed the link.
- `parts[3]=True`, `["123"]`, `{"id": "123"}`,
  `123.0` (number `"9"`): no element (distinct coerced
  strings never match `"123"`), no count.
- `parts[3]=None` / `""` with legal number `"1"`: no
  element, no count (unset semantics, kept; the link
  is skipped before the number segment is read).
- Both segments malformed (`parts[3]=123`,
  `parts[2]=456`): resolved by pad_id false-join, and
  only the PI number counter fired — the pad_id
  coercion itself was undisclosed.
- A PAD_NET in the FOOTPRINT document and a 3-segment
  head id carrying int pad_id were ignored next to a
  legal main link; a duplicate int-pad_id link deduped
  to one element.

## Fix

Established `malformed_*_inputs` pattern, mirroring
Round PI's `_pad_net_number` (the neighbouring
segment of the same record) and check4's Round PB
`_pad_net_pad_id`:

- New `_pad_net_pad_id(value, stats)` in
  `src/geotruth/check3.py`: legal = string verbatim
  (including `""`, no strip); `None` = unset, returns
  the existing default `""`, uncounted; present-
  malformed (int/bool/float/list/dict/...) counted
  once per record reaching the pad_id read on the
  dynamic key `malformed_check3_padnet_pad_id_inputs`
  and falls back `""` — the id is never guessed. The
  key is lazily created (`stats.get(key, 0) + 1`), so
  zero-malformed stats gain no key.
- Read site: `pad_id = _pad_net_pad_id(parts[3],
  stats)`. Gating/order unchanged: non-PCB and
  short-head-id records never read the segment and
  stay uncounted; duplicate links count per record;
  empty-net / unknown-component links were read at
  load and count (see audit).
- Trade-off, explicit: the `""` fallback trips the
  existing empty-pad_id gate, so a malformed pad_id
  drops the **whole link, including the by-number
  fallback** — a legal number segment no longer
  rescues it (previously int `999`/`0`/`False` links
  resolved by number). Keeping the link with
  `pad_id=""` for by-number resolution was rejected:
  it would invent a link the source never legally
  stated, and would diverge from the empty/`None`
  pad_id rule (whole link skipped) that PI already
  pinned. The count discloses every dropped link.
- Disclosure surface is cli `check3` (check3 has no
  coverage dict of its own): the key joins
  `_add_malformed_transform_keys`' dynamic-key tuple
  (nonzero only) and the `check3()` stats seed. Stats
  are passed to `check_spacing` only, so the double
  load in cli `check3` does not double-count.

## Pin test

`test_malformed_check3_padnet_pad_id_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner, count 37 -> 38), using the synthetic
pad_id-join harness above:

- Legal `"123"` resolves `NET1`, no key; legal
  `" 123 "` does not join pad id `"123"` (verbatim, no
  strip), no key; legal miss `"nope"` + number `"1"`
  still resolves by number, no key.
- `None` / `""` with legal number `"1"`: no element,
  neither key (link skipped before `parts[2]` read).
- Malformed `123`, `999`, `True`, `False`, `0`, `1.0`,
  `["123"]`, `{"id": "123"}`: no element (int `123`
  no longer false-joins `"123"`), count 1 each.
- Trade-off pin: malformed `999`/`0`/`False` with
  legal number `"1"`: no element, count 1 — the
  by-number fallback does not rescue a malformed
  pad_id link.
- Bool/list against pads literally id'd `"True"` /
  `"['123']"`: no element, count 1 each.
- Duplicates: same malformed link twice -> count 2;
  malformed plus legal duplicate -> count 1 and the
  legal link resolves.
- Skipped: non-PCB-doc link and 3-segment head id
  carrying malformed pad_id segments stay uncounted.
- Read-but-unusable: empty `padNet` and unknown
  component with segment `123` each count 1.
- Interaction with `parts[2]`: both malformed
  (`123`/`456`) -> pad_id key 1, number key absent;
  legal pad_id + malformed number (`"123"`/`1`) ->
  resolves, number key 1, pad_id key absent;
  `None` pad_id + malformed number -> neither key.
- Real fixture: all 4 PAD_NET pad_id segments mutated
  to `123` -> count 4, number key absent, geometry
  signature identical to the `parts[3]=""` fallback
  mutation.
- cli: clean fixture has no key; dirty duplicate
  synth reports
  `malformed_check3_padnet_pad_id_inputs == 2` (no
  double count from cli's double load), number key
  absent.

## Verification

Plain runner, `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `tests/test_check3.py`: 38 passed (was 37).
- `tests/test_check2.py`: 25 passed.
- `tests/test_check4.py`: 42 passed.

Zero-case byte-identical (relative paths, repo root),
`json.dumps(sort_keys=True, ensure_ascii=False)`,
captured before editing and identical after, no
`malformed_check3_padnet_pad_id_inputs` key:

- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.

## Caveats

- Behavior change is confined to present-malformed
  segments: those links are now dropped whole instead
  of carrying a coerced pad_id. Observable effects:
  a malformed segment can no longer match any pad id
  (previously int `123` matched `"123"`, `True`
  matched `"True"`, etc.), and it can no longer reach
  the by-number fallback either (previously
  `999`/`0`/`False` links with a legal number segment
  resolved by number). Legal strings, `None`, and
  `""` are unchanged. This is the disclosed trade-off
  above, not a silent regression: every dropped link
  is counted.
- Counting is at loader read, not final use: a
  malformed segment on an empty-net or
  unknown-component link still counts. This matches
  Round PG/PH/PI and discloses malformed input present
  in the file; it does not claim the link affected a
  finding.
- Masking direction: a malformed pad_id pre-empts
  Round PI number counting on the same record (the
  number segment is never read), exactly as empty/
  `None` pad_id already did. A file with both segments
  malformed therefore discloses only the pad_id count
  for that record; fixing the pad_id would surface
  the number count on the next run.
- The neighbouring fields are still coerced:
  `parts[1]` component_id (`str(parts[1])`, read twice
  — lines 1929/1933 at this baseline — `None` even
  becomes `"None"`) and body `padNet`
  (`str(body.get("padNet") or "")`, line 1932).
  check4 closed its analogues in Rounds OW/PA–PC;
  check3 has not. See PK proposal.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged by this round,
  same as all prior check3 `malformed_*` keys.

## Next (PK proposal)

Queue H step 30: check3 PAD_NET component_id segment
`parts[1]` counted disclosure — the last coerced
head-id segment of the same record, named in the
caveats above. Two read sites in
`src/geotruth/check3.py` (lines 1929/1933 at this
baseline): `component_id=str(parts[1])` and
`footprint_id=component_footprints.get(str(parts[1]))`,
both inside the non-empty-pad_id gate, so only
consumed links read the segment. Unlike its
neighbours there is no `None` ternary: `None` becomes
`"None"` and can join a component literally id'd
`"None"`; int `123` becomes `"123"` and can join
component `"123"` in `_resolve_pad_link` (and pull
its footprint map), bool/list/dict likewise, with no
disclosure. Apply the same rule adapted to check3's
`""`-means-absent convention (as in PG/PI/PJ):
legal = string verbatim; `None` unset uncounted
(fallback `""`, which then fails the component
lookup and leaves the link unresolved — a disclosed
behavior change from `"None"`); present-malformed
counted once per consumed record on a dynamic key
(e.g. `malformed_check3_padnet_component_id_inputs`,
only when nonzero, surfaced via cli `check3` like the
PG/PI/PJ keys) with fallback `""`, never guessed.
Evaluate the segment **once** into a local and reuse
it for both `component_id` and the
`component_footprints` lookup, so the two read sites
cannot double-count; pin the evaluation order against
the PJ pad_id gate (malformed/empty pad_id pre-empts
component_id counting, as it does number counting)
and against the PI number counter (independent
segments, each at most once). Zero-case
byte-identical check against the check3 fixture
output (369 bytes, sha256 above). The remaining
neighbour (body `padNet`) follows as the next step in
the same family, closing the PAD_NET record.
