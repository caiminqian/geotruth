# Round QI Report

Queue H step 54: check2 schematic Symbol model value
`_as_text(body.get("value"))` counted disclosure.
Baseline `73d97fc`, code commit `65c5b11`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`65c5b11`, and this report is staged by filename
alone with the staged diff verified before commit.
The dispatched opencode run died silently
mid-exploration with no edits or commits; the round
was hand-finished afterwards, with the synthetic
proof and zero-case captured before editing and
re-verified after.

## Audit: the model identity, coerced at record time

One read site in `src/geotruth/check2.py`
`_load_schematic`'s ATTR branch (line 1027 at
`73d97fc`): when `key == "Symbol"` and `partId` is
present (not `None`), the coerced value was written
into `symbol_models[str(partId)]` and, when a doc
uuid is current, `symbol_models_by_doc[current_doc_uuid]`,
later consumed at component instantiation (lines
1094-1096 at baseline: by-doc lookup, then
`symbol_models[part_id]`, then
`_component_model(part_id)`). The model string is a
join identity against the reference table. Unlike
QF/QG/QH this branch is not parent-gated and stores
only truthy results, so the unset/falsy shapes were
re-derived, not copied.

Old coercion, proven synthetically at `73d97fc`
before editing on a minimal component
(`partId="PART.1"`, fallback model `"PART"`), and
pinned as dismantled by the new test:

- Legal `"MODEL"` verbatim modulo the existing
  strip: `" MODEL "` strips to `"MODEL"`. Legal
  `"123"` / `"None"` are ordinary model names.
- Missing value, explicit `None`, `""`, and
  whitespace-only were already unified to no entry
  by `_as_text` (missing/`None` indistinguishable at
  `body.get`); model fell to `_component_model`
  (`"PART"`). No fabrication to dismantle, and an
  unset record after a legal one preserved the legal
  entry (only truthy results store).
- Truthy and falsy malformed coerced to their
  literal and stored: `123` / `["X"]` / `0` / `[]` /
  `1.5` / `{}` became models `"123"` / `"['X']"` /
  `"0"` / `"[]"` / `"1.5"` / `"{}"` (`str()` results
  are all truthy, so falsy malformed stored too).
  `True`/`False` were silently swallowed to no
  entry. A malformed record after a legal one
  overwrote the legal entry with the fabricated
  literal; a legal record after a malformed one
  overwrote it back.
- The branch reads at ATTR-record time, not at a
  consumption read point: entries are written before
  anyone knows whether a component will look them
  up, and the same record writes two dicts. Parent
  does not gate the branch (missing/empty/malformed
  parent still stores); the raw value additionally
  lands in `attrs[parent]["Symbol"]` under the
  generic store gate, where it serves as the QE
  by-doc lookup key at instantiation. `partId`
  missing/`None` never enters the branch (that is
  the component-side lookup-key record shape);
  malformed non-`None` `partId` (`0`/`False`/`[]`/
  `""`) enters with dict key `str(partId)` — the
  deferred partId coercion.
- Consequence: dismantling a fabricated entry
  leaves model resolution to the remaining fallback
  chain — another legal `symbol_models[part_id]`
  entry if one exists, else
  `_component_model(part_id)` (partId up to the last
  dot). No model is guessed.

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
10 `Symbol` ATTR records, 5 with `partId` present
(the model records, all legal strings) and 5
component-side lookup-key records without `partId`.
No malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_schematic_symbol_model` helper beside
`_schematic_global_net_name`, dynamic key
`malformed_check2_symbol_model_inputs` (nonzero
only, surfaced through `check_pin_mapping` coverage;
cli `check2` is a passthrough, so no cli whitelist
or zero-init entry applies). Schematic-only key: the
PCB loader never reads this branch, so the same
dirty file passed as both params counts the
schematic records once, with no PCB-side
counterpart.

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`): legal values are
  byte-for-byte unchanged.
- Unset: missing, explicit `None`, `""`, and
  whitespace-only are the same unset (already
  unified by `_as_text`), uncounted, result `None`,
  nothing stored, prior legal entry preserved. No
  behavior change for any non-malformed form.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None`, nothing stored, never guessed.
  For bool the outcome is unchanged (was already
  swallowed to no entry); it only gains the counter.

Counting unit is the ATTR record entering the
branch, not the consumed lookup — PR/QC precedent,
forced by the read point: the value is read and
both dicts written at record time, and the
consumption lookup cannot know which record an
entry came from (or whether it will be looked up at
all). Each entering record counts at most once: the
two dict writes do not double-count, and a record
with no current doc uuid (one dict) counts the
same. Entries never looked up — orphan `partId`,
superseded doc uuid, a malformed record later
overwritten by a legal one — still count; two
malformed records count twice even for the same
key. Overwrite semantics follow convergence to the
unset shape: malformed after legal preserves the
legal entry (exactly as unset after legal does;
previously the fabricated literal overwrote it),
legal after malformed stores the legal entry.
`partId` missing/`None` never enters the branch, so
the value is unread and uncounted here (a malformed
lookup-key value there is QE's, at consumption);
malformed non-`None` `partId` still enters, its
`str(partId)` dict-key coercion is deferred, and
the value is judged independently. A malformed key
(PR) never equals `"Symbol"` and is uncounted here;
a malformed parent (QC) does not gate this branch,
and where the raw value also lands in
`attrs[parent]["Symbol"]` for an instantiated
component, QE counts that consumption separately —
neither site swallows the other.

Fallback is `None` (no entry), the unset shape
itself: `""` is not a shape this site can store
(legal `""` already maps to `None` and only truthy
results store), so a `""` fallback would either be
unreachable or fabricate an empty model entry no
legal or unset input can produce. Resolution then
falls to the remaining chain — another legal entry
or `_component_model(part_id)` — which is existing
behavior for unset, not a new guess.

## Join direction and fallback reasoning

- Dismantling a fabricated model (`123` -> `"123"`)
  leaves resolution to the fallback chain: the
  component takes another legal entry or the
  partId-derived model, which downstream reads as
  that model's reference row or `NO_REFERENCE`
  rather than joined to a literal-named model. That
  is the disclosed cost of removing a
  coercion-fabricated model identity; the counter
  names the exporter bug.
- Malformed after legal no longer masks the legal
  entry: the legal model survives, where previously
  the fabricated literal overwrote it in both
  dicts. Models can therefore reappear, not only
  change, on dirty files.
- Malformed bool keeps its exact old outcome (no
  entry) and only gains the counter.
- Legal (incl. spaced, `"123"`, `"None"`) and unset
  values are byte-for-byte unchanged.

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

New `test_malformed_check2_symbol_model_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 36 -> 37), pinning on the minimal
component above: legal strip verbatim (`"MODEL"`,
`" MODEL "` -> `"MODEL"`, legal `"123"`/`"None"`);
missing/`None`/`""`/whitespace-only unset uncounted
with `_component_model` fallback; truthy and falsy
malformed `123`/`["X"]`/`0`/`[]`/`True`/`False`/
`1.5`/`{}` counted 1 with fallback model; overwrite
semantics (malformed after legal preserves legal,
legal after malformed stores, unset after legal
preserves, two malformed records count 2); by-doc
bucket (dismantled by-doc entry falls to
`symbol_models` then `_component_model`, legal
by-doc entry preserved under later malformed, two
dict writes count once); counting unit (orphan
partId and superseded doc uuid still count);
branch gates (`partId` missing/`None` uncounted,
malformed non-`None` partId enters with deferred
`str(partId)` key and independent value judgment,
missing/malformed parent does not gate with QC
counted separately, parent = instantiated component
counts QI and QE once each, malformed key under PR
only); real-fixture mutation (5 model records to
`123` -> key 5, matched stays 2, identical to
`None`/`""` mutation modulo the counter; all 10
Symbol values to `123` still counts QI 5 with the 5
lookup-key values under the QE key; same dirty file
as both params counts 5 once); cli clean has no
key, dirty counts 5.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 37 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the Symbol model malformed
key surfaces through coverage dynamic keys, not the
cli check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Symbol model value loses that model entry; the
  component resolves via another legal entry or the
  partId-derived model, and downstream reference
  matching changes with it. The counter names the
  exporter bug; the fix is string Symbol values.
- Bool Symbol values were already no-entry; they
  now also count. An exporter writing `true`/`false`
  placeholders will see the counter where before
  there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts records, not consumption: a malformed
  Symbol record whose entry is never looked up, or
  is overwritten by a later legal record, is still
  disclosed, and duplicate malformed records
  disclose once each. That is the record-time
  read-point semantics argued above, but it means
  the count is not a consumed-lookup census (the
  opposite choice from QF/QG/QH, forced by where
  this site reads).
- Preservation cuts the other way from dismantling:
  a legal entry previously overwritten by a later
  fabricated literal now survives. Models can
  therefore reappear on dirty files.
- The remaining silent-coercion surface is the
  deferred list below (partId, other `_as_text`
  value sites, float crash-hardening).

## Next (QJ proposal)

Queue H step 55: check2 schematic Pin Number value
`_as_text(values.get(_PIN_NUMBER_KEY))` counted
disclosure — the smallest substantive next
silent-coercion site: `src/geotruth/check2.py`
line 1163 at `65c5b11`, the single read site in
`_load_schematic`'s pin-construction pass, where a
coerced value (`2` -> `"2"`, `["2"]` -> `"['2']"`,
`0` -> `"0"`, `[]` -> `"[]"`) becomes the pin number
that joins symbol pins to PCB pads and reference
rows, while `True`/`False` are silently swallowed
to no number. It is preferred over the other
deferred sites because it is one field at one site:
Pin Name (line 1164) is its sibling but only feeds
function/polarity matching, so Number goes first
alone; padNet (line 1307) pairs with PAD `netName`
(line 1292) as two sites feeding one net field with
an `or`-fallback; `DeviceName` runs through
`_model_from_device_name`'s dict/JSON-string
branches (line 1224) plus a body-attrs-vs-ATTR
source choice; schematic `partId` is one field
across four sites. Audit needs synthetic proof
first (legal verbatim modulo the existing strip;
missing/`None`/`""`/whitespace-only — values come
from `pin_attrs[(partId, parent)]` when present
else `attrs[pin_id]`, and the ATTR branch stores
raw including falsy malformed, so unset shapes need
re-deriving; truthy and falsy malformed vs pad/
reference join, bool swallowed; consequence:
dismantled number leaves the pin numberless in
number-set matching). Counting points to pin: the
value is read once per raw PIN record at pin
construction, then pin objects are copied per
component instance — per-raw-pin counting vs
per-instance consumption; `pin_attrs`-vs-`attrs`
source choice (a malformed value in the shadowed
source); pins whose partId no component
instantiates; duplicate PIN records; interaction
with the deferred `partId` coercion in the
`pin_attrs` key (line 1126) and PIN `partId`
(line 1134). Stats key to pin (e.g.
`malformed_check2_pin_number_inputs`). Deferred
beyond QJ: Pin Name (line 1164); schematic
`partId` coercions (ATTR Symbol-model key line
1120, ATTR pin_attrs key line 1126, PIN partId line
1134, COMPONENT partId line 1176 — one field, four
sites, a bigger round); remaining `_as_text` value
sites (DeviceName, padNet/netName); check2
`float(x/y)` raises instead of coercing
(crash-hardening, not silent disclosure).
