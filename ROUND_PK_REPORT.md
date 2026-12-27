# Round PK Report

Queue H step 30: check3 PAD_NET component_id segment
`parts[1]` counted disclosure. Baseline `22f13f5`,
code commit `ada546b`. No push. Pre-existing modified
reports and untracked logs untouched; code/tests
staged by filename and staged diff verified before
commit. (This round was hand-finished after the
dispatched worker died silently with zero edits.)

## Audit: which PAD_NET records check3 consumes

Two read sites in `src/geotruth/check3.py`
`_load_elements` (lines 1929/1933 at baseline), both
`str(parts[1])`: `component_id=str(parts[1])` and
`footprint_id=component_footprints.get(str(parts[1]))`,
inside the non-empty-pad_id gate. Unlike its
neighbours there was no `None` ternary.

Consumption gating, in read order:

- PCB-doc gate: PAD_NET sits below
  `if doc_type != "PCB": continue`, so a PAD_NET in a
  FOOTPRINT (or any non-PCB) document is never read.
- `parts = _json_id(head id)`: the head id must be a
  string starting with `[` that parses to a JSON list,
  else `parts` is `[]`; `len(parts) >= 4` is required,
  so short/unparseable head ids are skipped. On a
  record reaching the component_id read the segment is
  therefore always present — there is no "missing"
  case, only `None`.
- Pad_id gate (Round PJ): `parts[3]` is evaluated
  first; empty/malformed pad_id drops the link before
  `parts[1]` (and `parts[2]`, body `padNet`) is read.
  Only consumed links — legal non-empty pad_id — read
  the component_id segment.
- Consumed records append to `pad_links` (duplicates
  included; exact-duplicate elements are deduped only
  at the end). Expansion later skips empty-`net`
  links. `_resolve_pad_link` looks up
  `components.get(link.component_id)` first: unknown
  component returns `None` before any pad map,
  unqualified bucket, global-unique search, or
  by-number fallback is reached. The same value also
  keys `component_footprints` for the footprint map.

So "counted" = passed the PCB-doc, segment-count,
and pad_id gates and reached the component_id read,
mirroring Round PG/PH/PI/PJ loader-consumption
counting. Empty-net links count (not a load-time
gate); non-PCB, short-head-id, and empty/malformed
pad_id records never reach the read and stay
uncounted.

Evaluation order vs the neighbouring counters:
pad_id (`parts[3]`, PJ) first — a malformed/empty/
`None` pad_id pre-empts component_id counting, the
same masking direction PJ pinned over the number
segment. Component_id and number (`parts[2]`, PI)
are independent: a malformed component_id does not
drop the link at load, so the number segment is
still read and judged; both-malformed counts both,
each at most once per record, no double count. The
segment is evaluated once into a local reused for
`component_id` and the `component_footprints`
lookup, so the two former read sites cannot
double-count.

The old expression silently coerced every present
non-string, `None` included: int `123` -> `"123"`
could false-join a component whose id is literally
`"123"` and pull its footprint map; `None` ->
`"None"` could false-join component `"None"`;
bool/list/dict/float became distinct strings
(`"True"`, `"['123']"`, `"{'id': '123'}"`, `"123.0"`)
that could likewise join a component literally id'd
that way. No disclosure anywhere.

Fixture census: 4 PAD_NET records in
`tests/fixtures/pcb_wired/PCB2.epcb2`, `parts[1]`
values `'8052bcab54d49116'` (x2) and
`'da46aaf6401a214b'` (x2) — all legal strings, base
count 0. (No other fixture carries PAD_NET.)

## Evidence (before fix)

Synthetic records (DOCHEAD FOOTPRINT `fp1`, PAD `p1`
num `"1"`, DOCHEAD PCB, LAYER, COMPONENT with varied
id, ATTR Footprint `fp1`, PAD_NET with number
segment `"9"` and pad_id `"p1"` so only the
component join can resolve, varied `parts[1]`)
through `load_elements`:

- `parts[1]="123"` against component `"123"` (legal):
  PAD element on `NET1` resolved. `" 123 "`: no
  element (verbatim, no strip). `""`: no element.
- `parts[1]=123` (int) against component `"123"`:
  PAD element on `NET1` also resolved — false-join
  via `str(123) == "123"`, no count anywhere in
  stats.
- `parts[1]=None` against a component id'd `"None"`,
  `True` against `"True"`, `["123"]` against
  `"['123']"`, `999` against `"999"`: all resolved —
  false-joins via the coerced strings, no count.

## Fix

Established `malformed_*_inputs` pattern, mirroring
Round PJ's `_pad_net_pad_id` (the neighbouring
segment of the same record):

- New `_pad_net_component_id(value, stats)` in
  `src/geotruth/check3.py`: legal = string verbatim
  (including `""`, no strip); `None` = unset, returns
  `""`, uncounted — mirroring PI/PJ, and a disclosed
  behavior change from the old `"None"` coercion;
  present-malformed (int/bool/float/list/dict/...)
  counted once per consumed record on the dynamic
  key `malformed_check3_padnet_component_id_inputs`
  and falls back `""` — the id is never guessed. The
  key is lazily created (`stats.get(key, 0) + 1`), so
  zero-malformed stats gain no key.
- Read site: `component_id =
  _pad_net_component_id(parts[1], stats)` evaluated
  once inside the pad_id gate, reused for
  `component_id=` and
  `component_footprints.get(component_id)` (no second
  `str()`). Gating/order otherwise unchanged:
  non-PCB, short-head-id, and empty/malformed pad_id
  records never read the segment and stay uncounted;
  duplicate links count per record; empty-net links
  were read at load and count (see audit).
- Trade-off, explicit: the `""` fallback fails the
  `components.get` lookup in `_resolve_pad_link`, so
  the link still enters `pad_links` (consumption
  unchanged) but resolves nowhere — **both the
  pad_id join and the by-number fallback are
  unreachable**, even with legal pad_id and number
  segments. Guessing the coerced id, or resolving by
  pad_id/number without a component, was rejected:
  it would invent a component attribution the source
  never legally stated, and component identity is
  what anchors the pad geometry (placement,
  footprint). The count discloses every such link.
  (Edge inherited from legal `""`: a component
  literally id'd `""` would still join — pre-existing
  verbatim-string semantics, unchanged.)
- Disclosure surface is cli `check3` (check3 has no
  coverage dict of its own): the key joins
  `_add_malformed_transform_keys`' dynamic-key tuple
  (nonzero only) and the `check3()` stats seed, every
  site PJ wired its key. Stats are passed to
  `check_spacing` only, so the double load in cli
  `check3` does not double-count.

## Pin test

`test_malformed_check3_padnet_component_id_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner, count 38 -> 39), using the synthetic
component-join harness above:

- Legal `"123"` resolves `NET1`, no key; legal
  `" 123 "` does not join component `"123"`
  (verbatim, no strip), legal unknown `"zz"` and
  legal `""` resolve nowhere, no key.
- `None` against a component literally id'd `"None"`:
  no element, no key (unset semantics; old `"None"`
  false-join gone).
- Malformed `123`, `999`, `True`, `False`, `0`,
  `1.0`, `["123"]`, `{"id": "123"}`: no element (int
  `123` no longer false-joins `"123"` nor pulls its
  footprint map), count 1 each.
- Bool/list/int against components literally id'd
  `"True"` / `"['123']"` / `"999"`: no element,
  count 1 each.
- Trade-off pin: malformed `123` with legal pad_id
  `"p1"` and legal number `"1"`: no element, count
  1 — neither pad_id join nor by-number fallback
  rescues an unknown-component link; same with
  pad_id miss `"nope"` + number `"1"`.
- Duplicates: same malformed link twice -> count 2
  (once per record despite two former read sites);
  malformed plus legal duplicate -> count 1 and the
  legal link resolves.
- Skipped: non-PCB-doc link and 3-segment head id
  carrying malformed component segments stay
  uncounted.
- Read-but-unusable: empty `padNet` with segment
  `123` counts 1.
- Gate order vs `parts[3]` (PJ): both malformed
  (component `123`, pad_id `456`) -> pad_id key 1,
  component and number keys absent; `None`/`""`
  pad_id + malformed component -> no keys at all
  (segment never read).
- Interaction with `parts[2]` (PI): component and
  number both malformed (legal pad_id) -> both keys
  count 1 each, pad_id key absent; legal component
  + malformed number (`"123"`/`1`) -> resolves,
  number key 1, component key absent; malformed
  component + legal number -> component key 1,
  number key absent.
- Real fixture: all 4 PAD_NET component segments
  mutated to `123` -> count 4, pad_id/number keys
  absent, geometry signature identical to the
  `parts[1]=""` fallback mutation.
- cli: clean fixture has no key; dirty duplicate
  synth reports
  `malformed_check3_padnet_component_id_inputs == 2`
  (no double count from cli's double load),
  pad_id/number keys absent.

## Verification

Plain runner, `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `tests/test_check3.py`: 39 passed (was 38).
- `tests/test_check3_dedup.py`: 12 passed.
- `tests/test_check4.py`: 42 passed.
- `tests/test_check2.py`: 25 passed.

Zero-case byte-identical (relative paths, repo root),
`json.dumps(sort_keys=True, ensure_ascii=False)`,
captured before editing and identical after, no
`malformed_check3_padnet_component_id_inputs` key:

- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.

Code diff vs baseline `22f13f5`: 3 files
(`src/geotruth/check3.py`, `src/geotruth/cli.py`,
`tests/test_check3.py`), 251 insertions,
5 deletions.

## Caveats

- Behavior change is confined to present-malformed
  segments plus `None`: those links now carry
  `component_id=""` instead of a coerced id.
  Observable effects: a malformed segment can no
  longer match any component (previously int `123`
  matched `"123"`, `True` matched `"True"`, `None`
  matched `"None"`, etc.), and it can no longer reach
  the pad_id join or by-number fallback either
  (previously such links resolved fully). Legal
  strings (including `""`) are unchanged. This is
  the disclosed trade-off above, not a silent
  regression: every malformed link is counted;
  `None` is uncounted unset, as in PI/PJ.
- Counting is at loader read, not final use: a
  malformed segment on an empty-net link still
  counts. This matches Round PG/PH/PI/PJ and
  discloses malformed input present in the file; it
  does not claim the link affected a finding.
- Masking direction: a malformed/empty/`None`
  pad_id pre-empts component_id counting on the same
  record (the segment is never read), exactly as PJ
  pre-empts number counting. A file with both
  pad_id and component_id malformed therefore
  discloses only the pad_id count for that record;
  fixing the pad_id would surface the component
  count on the next run. Component_id and number
  do not mask each other.
- The last coerced field of the record is body
  `padNet` (`str(body.get("padNet") or "")`, line
  1974 at this baseline): int `123` -> `"123"` names
  a net the source never legally stated, `True` ->
  `"True"`, list/dict likewise, with no disclosure;
  falsy values (`None`/`0`/`False`/`""`) collapse to
  `""` and the link is skipped at expansion.
  check4 closed its analogue in Round OW
  (`malformed_check4_pad_net_inputs`); check3 has
  not. See PL proposal.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged by this round,
  same as all prior check3 `malformed_*` keys.

## Next (PL proposal)

Queue H step 31: check3 PAD_NET body `padNet`
counted disclosure — the last coerced field of the
same record, closing the PAD_NET family
(PI number / PJ pad_id / PK component_id / PL
padNet). One read site in `src/geotruth/check3.py`
(line 1974 at this baseline):
`net=str(body.get("padNet") or "")`, inside the
non-empty-pad_id gate, so only consumed links read
it. Present-malformed values are coerced into net
names (`123` -> `"123"`, `True` -> `"True"`,
`["NET1"]` -> `"['NET1']"`) that can false-join a
real net of that literal name in spacing findings,
with no disclosure; check4's Round OW
`_pad_net` helper is the direct precedent. Apply
the same rule adapted to check3's `""`-means-absent
convention: legal = string verbatim; `None`/missing
unset uncounted (fallback `""`, link skipped at
expansion as today); present-malformed counted once
per consumed record on a dynamic key (e.g.
`malformed_check3_padnet_pad_net_inputs`, only when
nonzero, surfaced via cli `check3` like the
PG/PI/PJ/PK keys) with fallback `""`, never guessed
— note `0`/`False` are present-malformed here, not
unset, unlike the current `or ""` collapse. Pin the
evaluation order against the PJ pad_id gate
(malformed/empty pad_id pre-empts padNet counting)
and independence from the PI/PK segment counters
(all three can count on one consumed record).
Zero-case byte-identical check against the check3
fixture output (369 bytes, sha256 above).
