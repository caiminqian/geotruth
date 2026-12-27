# Round QK Report

Queue H step 56: check2 schematic Pin Name value
`_as_text(values.get(_PIN_NAME_KEY))` counted
disclosure.
Baseline `5b34c7d`, code commit `bf42c89`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`bf42c89` with the staged diff verified before
commit, and this report is staged by filename alone
likewise. The dispatched opencode run died with
"API key validation failed" and no edits; the round
was hand-finished afterwards, with the synthetic
proof and zero-case captured before editing and
re-verified after.

## Audit: the pin name, coerced at construction

One read site in `src/geotruth/check2.py`
`_load_schematic`'s pin-construction pass (line 1273
at `5b34c7d`): for each raw PIN record passing the
x/y/partId gate, `name` was
`_as_text(values.get(_PIN_NAME_KEY))`, the sibling
read to QJ's Pin Number in the same pass, where
`values` is the `pin_attrs[(part_id, pin_id)]` bucket
when that bucket exists, else `attrs[pin_id]`. The
name string feeds function/polarity matching in
`_detect_errors`: `symbol_name` is compared against
the reference row's expected function
(`PIN_FUNCTION_MISMATCH`) and looked up in the
polarity roles (falling back to the expected name
when the lookup misses), and it is reported in the
component summary's `symbol_pins`. The ATTR branch
stores raw values including falsy malformed in both
sources (`pin_attrs` even stores missing/`None` as
`None` and creates the bucket; `attrs` skips `None`
but stores `""`/whitespace and falsy malformed), and
a Pin Name record with `partId` present dual-writes
both sources when the generic gate passes, so the
unset/source shapes were re-derived from that
storage path, not copied blindly from QJ (they
coincide because the storage path is shared).

Old coercion, proven synthetically at `5b34c7d`
before editing on a minimal component
(`partId="PART.1"`, one PIN `p1`), and pinned as
dismantled by the new test:

- Legal `"A"` verbatim modulo the existing strip:
  `" A "` strips to `"A"`. Legal `"0"` / `"None"` are
  ordinary pin names.
- No ATTR, value missing, explicit `None`, `""`, and
  whitespace-only were already unified to no name
  by `_as_text` in either source. No fabrication to
  dismantle. But bucket presence is itself
  observable: a bucket holding only Pin Number, or a
  `None`/missing Pin Name, shadows a legal
  `attrs[pin_id]` name to nameless.
- Truthy and falsy malformed coerced to their
  literal and matched: `2` / `["A"]` / `0` / `[]` /
  `1.5` / `{}` became names `"2"` / `"['A']"` /
  `"0"` / `"[]"` / `"1.5"` / `"{}"` (`str()` results
  are all truthy). `True`/`False` were silently
  swallowed to no name. The same held via the
  `attrs` fallback source (ATTR without `partId`).
- Source choice is whole-bucket: bucket malformed
  shadows `attrs` legal (coerced name wins), bucket
  legal shadows `attrs` malformed (never read),
  bucket `None` shadows `attrs` legal (nameless).
  A bucket keyed by a non-matching partId is orphaned,
  yet the same record's dual-written `attrs` copy is
  still consumed by a same-id pin under another part.
  Within one source, later records overwrite: legal
  then malformed yielded the fabricated literal,
  malformed then legal the legal name, legal then
  `None`/`""` nameless.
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
- Name and number are judged independently: the
  name is read (and now counted) even on pins whose
  number is unset or malformed (QJ key), although a
  numberless pin never enters `_pin_by_number`, so
  its name never reaches function/polarity matching.
- Consequence, re-derived (fixture D1, pin 1 name
  `"A"`, expected `"A"`): malformed `2` / `["A"]` /
  `0` / `[]` fabricated `symbol_name` `"2"` /
  `"['A']"` / `"0"` / `"[]"` and each reported
  `PIN_FUNCTION_MISMATCH` against expected `"A"`;
  `True`/`False`/`None`/`""` reported nothing.
  Dismantling a fabricated name leaves
  `symbol_name` empty, so the function mismatch is
  skipped and the polarity role falls to the
  reference-expected name — a silencing direction,
  unlike QJ's join-breaking one. For ordinary role
  keys (`A`/`K`) the fabricated literal already
  missed the role lookup, so polarity already fell
  back and dismantling does not change it; only
  when a reference role key literally equals the
  coerced form (e.g. `"2"` as anode) could the
  fabricated name claim a role, and dismantling
  returns the role to the expected name (pinned in
  the test on D1 pin 2 / GND).

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
6 Pin Name ATTR records, all with `partId` and
legal string values, for 6 raw PIN records; the
`pid8a0e77bacb214e` part's 2 pins are copied into 3
component instances (10 instance pin copies total).
No malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_schematic_pin_name` helper beside
`_schematic_pin_number`, dynamic key
`malformed_check2_pin_name_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Schematic-only key: the
PCB loader never reads this value, so the same
dirty file passed as both params counts the
schematic construction reads once, with no PCB-side
counterpart. The two stale `check_pin_mapping`
comment lists were also brought up to date (Pin
Name key), as was the QJ helper's closing sentence
that still called Pin Name deferred.

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`): legal values are
  byte-for-byte unchanged.
- Unset: name key absent, explicit `None`, `""`,
  and whitespace-only in the chosen source are the
  same unset (already unified by `_as_text`),
  uncounted, result `None`. Bucket presence still
  shadows `attrs` exactly as before; an unset bucket
  value does not fall back to the other source.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None` (nameless), never guessed. For
  bool the outcome is unchanged (was already
  swallowed to no name); it only gains the counter.

Counting unit is the raw PIN record's construction
read (QJ precedent) — neither QF/QG/QH's
per-instance consumption nor QI's per-ATTR-record
count, forced by the read point: the value is read
once per gated raw PIN after ATTR ingestion, and
instance copies do not re-read it, so one malformed
template value serving three instances counts once,
not three times. Only the chosen source's final
value is judged: a malformed value overwritten by a
later legal record in the same source, or sitting
in the shadowed `attrs` source while a bucket
exists, is never read and uncounted; two malformed
records in one source leave one final value and
count once. Conversely a malformed value whose
bucket is orphaned by partId mismatch still counts
when its dual-written `attrs` copy is the consumed
source. Pins whose partId no component instantiates
still count (construction precedes instantiation
and cannot know), and duplicate PIN records
construct duplicate pins and count per record. The
name counts independently of the number: a pin
with unset or malformed number still has its
malformed name counted, even though that name can
never reach function/polarity matching. PIN-gate
failures (no x/y, `partId` missing/falsy) never
construct and never count; truthy malformed
`partId` still constructs under its deferred
`str(partId)` key and the value is judged
independently, on both the bucket-key and PIN
partId sides. A malformed key (PR) never equals
`Pin Name` and is uncounted here; a malformed
parent (QC) or missing/`None` parent stores into
neither source, so the value is unread here; parent
`""` enters only the `pin_attrs` empty-parent
bucket, consumed only by an empty-id pin (QB's live
bucket).

Fallback is `None` (nameless), the unset shape
itself: `""` is not a shape this site can produce
(legal `""` already maps to `None`), and
function/polarity matching gates on truthy
`symbol_name` either way, so a `""` fallback would
only make malformed output differ in shape from
unset. There is no fallback chain beyond the
existing source choice, and dismantling does not
revive the shadowed source.

## Silencing direction and fallback reasoning

- Dismantling a fabricated name (`2` -> `"2"`)
  leaves the pin nameless: the function mismatch
  the literal fabricated against the expected
  function disappears, and the polarity role is
  taken from the reference-expected name. That is
  the disclosed cost of removing a
  coercion-fabricated function name — the check
  goes silent rather than breaking a join (QJ) —
  including on dirty files where the literal
  happened to match the expected function or claim
  a polarity role; the counter names the exporter
  bug.
- A fabricated name that matched nothing
  (`["A"]` -> `"['A']"`) becomes nameless: the
  mismatch finding and the literal in the component
  summary both disappear.
- Malformed bool keeps its exact old outcome (no
  name) and only gains the counter.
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

New `test_malformed_check2_pin_name_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 38 -> 39), pinning on the minimal
component above: legal strip verbatim (`"A"`,
`" A "` -> `"A"`, legal `"0"`/`"None"`); unset
(no ATTR, missing/`None`/`""`/whitespace-only)
uncounted in both the bucket and `attrs` sources;
truthy and falsy malformed `2`/`["A"]`/`0`/`[]`/
`True`/`False`/`1.5`/`{}` counted 1 with no name,
and via `attrs` `7`/`0`/`[]`/`False`/`True`; source
choice (Number-only bucket shadows legal and
malformed `attrs` names alike, bucket malformed/
`None`/missing shadows `attrs` legal without
fallback, bucket legal shadows `attrs` malformed
uncounted); overwrite semantics (malformed
overwritten by legal uncounted, legal overwritten
by malformed counted 1, two malformed records count
1, legal overwritten by `None`/`""` unset
uncounted); number interaction (number unset or
malformed still counts the name, both keys 1 when
both malformed, legal number retained); counting
unit (two instances count 1, orphan partId counts
1, duplicate PIN records count 2); PIN gate (no
x/y, `partId` missing/`0`/`False`/`[]`/`""`
uncounted, truthy malformed `partId` 123 on
PIN/ATTR/COMPONENT sides with deferred `str()`
keys and independent value judgment, orphaned-bucket
dual-written `attrs` copy consumed and counted);
key/parent gates (malformed key under PR only,
malformed parent under QC only, missing parent
uncounted, parent `""` consumed only by empty-id
pin); real-fixture mutation (6 Pin Name records to
`2` -> key 6, not the 10 instance copies, matched
stays 2, identical to `None`/`""` mutation modulo
the counter and to `["A"]` mutation including the
counter; same dirty file as both params counts 6
once); cli clean has no key, dirty counts 6;
consequence (D1 pin 1 name `2`/`["A"]` no longer
fabricates `PIN_FUNCTION_MISMATCH`, identical to
`None` modulo the counter; role-key `"2"` anode
case: legal `"2"` on D1 pin 2 reports function
mismatch + polarity suspect, malformed `2`
dismantles to expected-`K` cathode and reports
neither).

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 39 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the Pin Name malformed key
surfaces through coverage dynamic keys, not the cli
check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Pin Name loses that pin's name; function mismatch
  checking for the pin goes silent and polarity
  falls back to the reference-expected name, even
  where the old coercion (`2` -> `"2"`) happened to
  match the expected function. The counter names
  the exporter bug; the fix is string Pin Name
  values. This silencing is the deliberate opposite
  of QJ's join-breaking: a fabricated name must not
  manufacture findings, but dismantling it also
  removes the only symbol-side function evidence.
- Bool Pin Names were already nameless; they now
  also count. An exporter writing `true`/`false`
  placeholders will see the counter where before
  there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts construction reads, not ATTR records or
  instance consumption: a malformed value overwritten
  before construction, shadowed in `attrs`, or on a
  PIN-gate-failed record is not disclosed, while one
  on an orphan-partId pin, a duplicate PIN record,
  or a numberless pin (whose name never reaches
  matching) is, and one template value serving many
  instances discloses once. That is the construction
  read-point semantics argued above, but it means
  the count is neither an exporter-record census
  (QI) nor a consumed-instance census (QF/QG/QH).
- Dismantling does not revive shadowed sources: a
  malformed bucket value over a legal `attrs` name
  leaves the pin nameless, exactly as an unset
  bucket value does.
- The remaining silent-coercion surface is the
  deferred list below (DeviceName, padNet/netName,
  partId, float crash-hardening).

## Next (QL proposal)

Queue H step 57: check2 PCB `DeviceName` model
value via `_model_from_device_name` counted
disclosure — the smallest substantive next
silent-coercion site: `src/geotruth/check2.py`
line 1456 at `bf42c89` (helper), single call site
line 1581 in `_load_pcb_components`, where the
value comes from `body_attrs.get("DeviceName",
attrs[component_id].get("DeviceName"))` (line
1548) and becomes the PCB component's model
identity for reference lookup. The helper already
has legal non-string shapes that must be preserved
and re-derived, not flattened: a dict
`{"name": ...}` and a JSON-string encoding of one
are legal exporter forms, a plain string is legal
verbatim modulo strip, while a non-string scalar/
list (`123` -> `"123"`, `["X"]` -> `"['X']"`,
`0` -> `"0"`, `[]` -> `"[]"`) is coerced into a
fabricated model, a dict/JSON `name` that is itself
malformed is coerced one level down, and
`True`/`False` are silently swallowed to no model.
It is preferred over the other deferred sites
because it is one field at one helper/one call
site; the audit must pin the unset shapes per
source (body_attrs key present with `None` shadows
the attrs fallback, attrs value `None` never
stored, `""`/whitespace in either source), the
counting point (per PCB component constructed from
the `components` dict — duplicate component ids
overwrite before construction — vs per record),
the consequence direction (dismantled model leaves
the PCB side model-less, so reference lookup falls
to the schematic model only / `NO_REFERENCE`), and
whether a malformed inner `name` counts once at
the same key (e.g.
`malformed_check2_device_name_inputs`). Deferred
beyond QL: padNet line 1539 / PAD `netName` line
1524 at `bf42c89` (two sites feeding one pad net
field with an `or`-fallback); schematic `partId`
coercions (ATTR Symbol-model key line 1350, ATTR
pin_attrs key line 1356, PIN partId line 1364,
COMPONENT partId line 1408 at `bf42c89` — one
field, four sites, a bigger round); check2
`float(x/y)` raises instead of coercing
(crash-hardening, not silent disclosure).
