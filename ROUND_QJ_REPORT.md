# Round QJ Report

Queue H step 55: check2 schematic Pin Number value
`_as_text(values.get(_PIN_NUMBER_KEY))` counted
disclosure.
Baseline `e1e1850`, code commit `1c1386e`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`1c1386e` with the staged diff verified before
commit, and this report is staged by filename alone
likewise. The dispatched opencode run died
mid-exploration with no edits or commits; the round
was hand-finished afterwards, with the synthetic
proof and zero-case captured before editing and
re-verified after.

## Audit: the pin number identity, coerced at construction

One read site in `src/geotruth/check2.py`
`_load_schematic`'s pin-construction pass (line 1163
at `e1e1850`): for each raw PIN record passing the
x/y/partId gate, `number` was
`_as_text(values.get(_PIN_NUMBER_KEY))`, where
`values` is the `pin_attrs[(part_id, pin_id)]` bucket
when that bucket exists, else `attrs[pin_id]`. The
number string is the join identity against PCB pads
and reference rows (`_pin_by_number`, number-set
matching, function/polarity checks). The ATTR branch
stores raw values including falsy malformed in both
sources (`pin_attrs` even stores missing/`None` as
`None` and creates the bucket; `attrs` skips `None`
but stores `""`/whitespace and falsy malformed), and
a Pin Number record with `partId` present dual-writes
both sources when the generic gate passes, so the
unset/source shapes were re-derived, not copied from
QF-QI.

Old coercion, proven synthetically at `e1e1850`
before editing on a minimal component
(`partId="PART.1"`, one PIN `p1`), and pinned as
dismantled by the new test:

- Legal `"2"` verbatim modulo the existing strip:
  `" 2 "` strips to `"2"`. Legal `"0"` / `"None"` are
  ordinary pin numbers.
- No ATTR, value missing, explicit `None`, `""`, and
  whitespace-only were already unified to no number
  by `_as_text` in either source. No fabrication to
  dismantle. But bucket presence is itself
  observable: a bucket holding only Pin Name, or a
  `None`/missing Pin Number, shadows a legal
  `attrs[pin_id]` number to numberless.
- Truthy and falsy malformed coerced to their
  literal and joined: `2` / `["2"]` / `0` / `[]` /
  `1.5` / `{}` became numbers `"2"` / `"['2']"` /
  `"0"` / `"[]"` / `"1.5"` / `"{}"` (`str()` results
  are all truthy). `True`/`False` were silently
  swallowed to no number. The same held via the
  `attrs` fallback source (ATTR without `partId`).
- Source choice is whole-bucket: bucket malformed
  shadows `attrs` legal (coerced number wins), bucket
  legal shadows `attrs` malformed (never read),
  bucket `None` shadows `attrs` legal (numberless).
  A bucket keyed by a non-matching partId is orphaned,
  yet the same record's dual-written `attrs` copy is
  still consumed by a same-id pin under another part.
  Within one source, later records overwrite: legal
  then malformed yielded the fabricated literal,
  malformed then legal the legal number, legal then
  `None`/`""` numberless.
- The value is read once per raw PIN record at pin
  construction, after all ATTR ingestion and before
  instantiation; pin objects are then copied per
  component instance (`replace()`), so one template
  pin serves every instance of its partId. PIN
  records failing the gate (no x/y, `partId`
  missing/falsy incl. `0`/`False`/`[]`/`""`) are
  never constructed and their values never read.
  Truthy malformed `partId` (`123`) passes the gate
  and is `str()`-coerced on both the PIN side and
  the `pin_attrs` bucket key, so the bucket still
  hits — the deferred partId coercion.
- Consequence: dismantling a fabricated number
  leaves the pin numberless — excluded from
  `_pin_by_number` and the symbol number set, so the
  pad/reference row for that number loses its join
  (`PIN_PAD_NUMBER_MISMATCH` pad-only side, function/
  polarity checks skip the number). No number is
  guessed and no fallback source is consulted beyond
  the existing bucket-vs-attrs choice.

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
6 Pin Number ATTR records, all with `partId` and
legal string values, for 6 raw PIN records; the
`pid8a0e77bacb214e` part's 2 pins are copied into 3
component instances (10 instance pin copies total).
No malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_schematic_pin_number` helper beside
`_schematic_symbol_model`, dynamic key
`malformed_check2_pin_number_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Schematic-only key: the
PCB loader never reads this value (pad number is
PH's `num`), so the same dirty file passed as both
params counts the schematic construction reads once,
with no PCB-side counterpart. The two stale
`check_pin_mapping` comment lists were also brought
up to date (Symbol model and Pin Number keys).

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`): legal values are
  byte-for-byte unchanged.
- Unset: number key absent, explicit `None`, `""`,
  and whitespace-only in the chosen source are the
  same unset (already unified by `_as_text`),
  uncounted, result `None`. Bucket presence still
  shadows `attrs` exactly as before; an unset bucket
  value does not fall back to the other source.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None` (numberless), never guessed. For
  bool the outcome is unchanged (was already
  swallowed to no number); it only gains the counter.

Counting unit is the raw PIN record's construction
read — neither QF/QG/QH's per-instance consumption
nor QI's per-ATTR-record count, forced by the read
point: the value is read once per gated raw PIN
after ATTR ingestion, and instance copies do not
re-read it, so one malformed template value serving
three instances counts once, not three times. Only
the chosen source's final value is judged: a
malformed value overwritten by a later legal record
in the same source, or sitting in the shadowed
`attrs` source while a bucket exists, is never read
and uncounted; two malformed records in one source
leave one final value and count once. Conversely a
malformed value whose bucket is orphaned by partId
mismatch still counts when its dual-written `attrs`
copy is the consumed source. Pins whose partId no
component instantiates still count (construction
precedes instantiation and cannot know), and
duplicate PIN records construct duplicate pins and
count per record. PIN-gate failures (no x/y,
`partId` missing/falsy) never construct and never
count; truthy malformed `partId` still constructs
under its deferred `str(partId)` key and the value
is judged independently, on both the bucket-key
(line 1126 at baseline) and PIN partId (line 1134)
sides. A malformed key (PR) never equals
`Pin Number` and is uncounted here; a malformed
parent (QC) or missing/`None` parent stores into
neither source, so the value is unread here; parent
`""` enters only the `pin_attrs` empty-parent
bucket, consumed only by an empty-id pin (QB's live
bucket). `Pin Name` shares the bucket and source
choice and still goes through `_as_text` — deferred.

Fallback is `None` (numberless), the unset shape
itself: `""` is not a shape this site can produce
(legal `""` already maps to `None`), and number-set
matching filters falsy numbers either way, so a `""`
fallback would only make malformed output differ in
shape from unset. There is no fallback chain beyond
the existing source choice, and dismantling does
not revive the shadowed source.

## Join direction and fallback reasoning

- Dismantling a fabricated number (`2` -> `"2"`)
  leaves the pin numberless: the pad and reference
  row for `"2"` lose their symbol join and surface
  as pad-only mismatch / skipped function and
  polarity checks, rather than joining on a coerced
  identity. That is the disclosed cost of removing a
  coercion-fabricated number identity — including on
  dirty files where the coercion happened to join
  correctly; the counter names the exporter bug.
- A fabricated number that never joined (`["2"]` ->
  `"['2']"`) becomes numberless: the mismatch detail
  loses the literal from the symbol-only side.
- Malformed bool keeps its exact old outcome (no
  number) and only gains the counter.
- Legal (incl. spaced, `"0"`, `"None"`) and unset
  values, source shadowing, and overwrite semantics
  are byte-for-byte unchanged.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in any output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- cli `check4('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`
  (check_production): 5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.

## Tests

New `test_malformed_check2_pin_number_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 37 -> 38), pinning on the minimal
component above: legal strip verbatim (`"2"`,
`" 2 "` -> `"2"`, legal `"0"`/`"None"`); unset
(no ATTR, missing/`None`/`""`/whitespace-only)
uncounted in both the bucket and `attrs` sources;
truthy and falsy malformed `2`/`["2"]`/`0`/`[]`/
`True`/`False`/`1.5`/`{}` counted 1 with no number,
and via `attrs` `7`/`0`/`[]`/`False`/`True`; source
choice (Name-only bucket shadows legal and malformed
`attrs` numbers alike, bucket malformed/`None`/
missing shadows `attrs` legal without fallback,
bucket legal shadows `attrs` malformed uncounted);
overwrite semantics (malformed overwritten by legal
uncounted, legal overwritten by malformed counted 1,
two malformed records count 1, legal overwritten by
`None`/`""` unset uncounted); counting unit (two
instances count 1, orphan partId counts 1, duplicate
PIN records count 2); PIN gate (no x/y, `partId`
missing/`0`/`False`/`[]`/`""` uncounted, truthy
malformed `partId` 123 on PIN/ATTR/COMPONENT sides
with deferred `str()` keys and independent value
judgment, orphaned-bucket dual-written `attrs` copy
consumed and counted); key/parent gates (malformed
key under PR only, malformed parent under QC only,
missing parent uncounted, parent `""` consumed only
by empty-id pin); real-fixture mutation (6 Pin
Number records to `2` -> key 6, not the 10 instance
copies, matched stays 2, identical to `None`/`""`
mutation modulo the counter and to `["2"]` mutation
including the counter; same dirty file as both
params counts 6 once); cli clean has no key, dirty
counts 6.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 38 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the Pin Number malformed key
surfaces through coverage dynamic keys, not the cli
check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Pin Number loses that pin's number; the pin exits
  number-set matching and the corresponding pad/
  reference join breaks, even where the old coercion
  (`2` -> `"2"`) happened to join correctly. The
  counter names the exporter bug; the fix is string
  Pin Number values.
- Bool Pin Numbers were already numberless; they now
  also count. An exporter writing `true`/`false`
  placeholders will see the counter where before
  there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts construction reads, not ATTR records or
  instance consumption: a malformed value overwritten
  before construction, shadowed in `attrs`, or on a
  PIN-gate-failed record is not disclosed, while one
  on an orphan-partId pin is, and one template value
  serving many instances discloses once. That is the
  construction read-point semantics argued above,
  but it means the count is neither an exporter-record
  census (QI) nor a consumed-instance census
  (QF/QG/QH).
- Dismantling does not revive shadowed sources: a
  malformed bucket value over a legal `attrs` number
  leaves the pin numberless, exactly as an unset
  bucket value does.
- The remaining silent-coercion surface is the
  deferred list below (Pin Name, partId, other
  `_as_text` value sites, float crash-hardening).

## Next (QK proposal)

Queue H step 56: check2 schematic Pin Name value
`_as_text(values.get(_PIN_NAME_KEY))` counted
disclosure — the smallest substantive next
silent-coercion site: `src/geotruth/check2.py`
line 1273 at `1c1386e`, the sibling read in the same
pin-construction pass, where a coerced value
(`2` -> `"2"`, `["A"]` -> `"['A']"`, `0` -> `"0"`,
`[]` -> `"[]"`) becomes the pin name feeding
function/polarity matching (`symbol_name` vs the
reference row's expected function and polarity
role), while `True`/`False` are silently swallowed
to no name. It is preferred over the other deferred
sites because it is one field at one site sharing
QJ's bucket-vs-attrs source choice and construction
read point, so the audit scaffolding carries over;
the consequence differs and must be re-derived
(dismantled name leaves `symbol_name` empty, so
function mismatch is skipped and polarity role
falls to the reference-expected name — a silencing
direction, unlike QJ's join-breaking one), as must
the interaction that the name is read and counted
even on pins whose number is unset or malformed.
Counting points to pin: per-raw-PIN construction
read vs instance copies (QJ precedent), shadowed
source, orphan partId, duplicate PIN records,
overwritten values, PIN gate, deferred partId
coercion. Stats key to pin (e.g.
`malformed_check2_pin_name_inputs`). Deferred
beyond QK: schematic `partId` coercions (ATTR
Symbol-model key line 1228, ATTR pin_attrs key line
1234, PIN partId line 1242, COMPONENT partId line
1285 at `1c1386e` — one field, four sites, a bigger
round); remaining `_as_text` value sites
(DeviceName via `_model_from_device_name` line
1333, padNet line 1416 / PAD `netName` line 1401 as
two sites feeding one net field with an
`or`-fallback); check2 `float(x/y)` raises instead
of coercing (crash-hardening, not silent
disclosure).
