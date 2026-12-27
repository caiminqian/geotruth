# Round QH Report

Queue H step 53: check2 schematic Global Net Name
`_as_text(attrs.get(component.component_id, {}).get(_NET_NAME_ATTR))`
counted disclosure.
Baseline `dd96edc`, code commit `97c259f`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`97c259f`, and this report is staged by filename
alone with the staged diff verified before commit.
The QH opencode run died (Transport socket closed)
after committing code+tests and before writing this
report; the report was finished afterwards from the
committed diff, with tests and the zero-case
independently re-run (below) rather than taken from
the run's word.

## Audit: the net-label join identity, coerced

One read site in `src/geotruth/check2.py`
`_load_schematic`'s net-label pass (line 1025 at
`4b925a9`):
`_as_text(attrs.get(component.component_id, {}).get(_NET_NAME_ATTR))`,
read once per instantiated component. A non-empty
result becomes a net point at the component's
position; a LINE segment takes a definite net
(`wire_net`) only when the labels lying on it name
exactly one net, and pins on the segment take that
net, otherwise none. The label is therefore a join
identity: it names the wire net that pin nets, and
downstream net comparisons, are derived from. The
value is stored raw by the ATTR branch (gate: parent
and key truthy, `value is not None`), so falsy
malformed values are stored too and explicit `None`
never is. `_as_text` coerces non-strings via `str()`
while swallowing bool to `None`.

Old coercion, proven synthetically at `4b925a9`
before editing (QG proposal) on a minimal
component/pin/segment, and pinned as dismantled by
the new test:

- Legal `"GND"` verbatim modulo the existing strip:
  spaced `" GND "` strips to `"GND"`, `" vcc "` to
  `"vcc"` (no casefold here, unlike pairing). Legal
  `"123"` / `"None"` are ordinary net names.
- Missing, explicit `None`, `""`, and whitespace-only
  were already unified to `None` by `_as_text` — no
  fabrication to dismantle. The four are
  indistinguishable at the read point (`None` is
  never stored).
- Truthy and falsy malformed coerced to their literal
  and labelled the segment: `123` / `0` / `["GND"]`
  became net labels `"123"` / `"0"` / `"['GND']"` and
  the pin on the labelled segment took that fabricated
  net (likewise `1.5` / `[]` / `{}`). `True`/`False`
  were silently swallowed to no label. A coerced label
  could also mask a real one: malformed `123` beside
  a legal `"VCC"` label on the same segment made two
  labels, so the segment got no net at all.
- Same-record consumption, re-derived for the
  schematic loader (QF shape): key/parentId gates
  (PR/QC) decide presence (malformed key or parentId,
  or legal empty parentId, stores nothing); a
  component gated out by missing x/y or missing/
  empty/falsy partId never instantiates and never
  consumes; orphan-parent ATTRs never consume; last
  write wins in the attrs dict; duplicate same-id
  components each instantiate and each consume
  (schematic side, unlike QG's PCB dict collapse). A
  malformed component id (QB, fallback `""`) leaves
  no `""` key in attrs, so the value is unset there.
- Consequence: dismantling a fabricated label leaves
  the segment unlabelled and its pins net-less — no
  fallback chain; and where a legal label shares the
  segment, the segment now takes that unique legal
  net instead of none (the masking case above).

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
6 COMPONENT records, 5 instantiated (one empty body
gated out by x/y/partId), 4 `Global Net Name` ATTR
records. Only 2 are parented to instantiated
components (legal strings `VCC`/`GND`); the other 2
are parented to a PART id, not a component id —
orphans that never consume. No malformed exporter
form to preserve, and ATTR-record counting would
overcount the orphans.

## Counting rule, unset semantics, fallback decision

New `_schematic_global_net_name` helper beside
`_pcb_designator`, dynamic key
`malformed_check2_global_net_name_inputs` (nonzero
only, surfaced through `check_pin_mapping` coverage;
cli `check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Schematic-only key: the PCB
loader never reads this attribute, so the same dirty
file passed as both params counts the schematic
consumption once, with no PCB-side counterpart (unlike
the QF/QG designator pair, there is no mirror site).

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`), no casefold: legal
  values are byte-for-byte unchanged.
- Unset: missing, explicit `None`, `""`, and
  whitespace-only are the same unset (already unified
  by `_as_text`, indistinguishable at the read point),
  uncounted, result `None`. No behavior change for
  any non-malformed form.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None`, never guessed. For bool the outcome
  is unchanged (was already swallowed to `None`); it
  only gains the counter.

Counting unit is the consumed instantiated schematic
component, not the ATTR record — QF/QE precedent, same
read point shape: the value is stored raw and read
only in the net-label pass, and the ATTR branch cannot
know whether it will be consumed at all. An
orphan-parent Global Net Name ATTR, a value on a
component gated out by x/y/partId, and a malformed
value overwritten by a later legal write are all
zero-consumption and uncounted; duplicate same-id
components each instantiate, each consume, and each
count. Same-record gates that keep the value out of
the attrs dict (malformed key/parentId, `value: None`,
legal empty parentId) leave the label unset and
uncounted here; those records count under their own
keys (PR/QC), neither swallows the other. A malformed
component id (QB) likewise leaves it unset.

Fallback is `None` (no label), argued as in QF/QG
against QE/QD where the same choice arose: `""` also
creates no net point (`if net_name` gates both), so
the two are outcome-equivalent here and the choice is
convergence shape. But `""` is not a legal present
shape at this site — legal `""` already maps to `None`
through `_as_text` — so a `""` fallback would be a
shape no legal or unset input can produce, breaking
the established rule that malformed converges to the
unset shape modulo the counter; `None` is exactly the
missing/`None`/`""` unset shape. There is no fallback
chain to argue over beyond that: no label means the
segment's label set simply lacks this component.

## Join direction and fallback reasoning

- Dismantling a fabricated label (`123` -> `"123"`)
  leaves its segment unlabelled: the segment drops out
  of `wire_net` and pins on it go net-less (`None`),
  which downstream reads as unconnected rather than
  joined to a literal-named net. That is the disclosed
  cost of removing a coercion-fabricated net identity;
  the counter names the exporter bug.
- Where the fabricated label shared a segment with a
  legal one, dismantling un-masks the legal net: the
  segment takes the unique legal label (two legal
  labels still yield no net — not guessed).
- Malformed bool keeps its exact old outcome (no
  label) and only gains the counter.
- Legal (incl. spaced, lower-case, `"None"`, `"123"`)
  and unset values are byte-for-byte unchanged.

## Zero-case

Re-verified after the code commit against the QG
report's recorded values, relative paths from repo
root, `json.dumps(sort_keys=True, ensure_ascii=False)`,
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

New `test_malformed_check2_global_net_name_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 35 -> 36), pinning on the minimal
component/pin/segment above: legal strip verbatim
(`"GND"`, `" GND "` -> `"GND"`, `" vcc "` -> `"vcc"`,
legal `"123"`/`"None"` label normally);
missing/`None`/`""`/whitespace-only unset uncounted;
truthy and falsy malformed `123`/`0`/`["GND"]`/
`True`/`False`/`1.5`/`[]`/`{}` counted 1 with the pin
net-less; masking (malformed `123` beside legal
`"VCC"` on one segment -> pin takes `"VCC"`, counted
1; two legal labels still no net, uncounted);
counting unit (orphan parent counts 0, x/y/partId
gated-out components count 0 across five gate shapes,
duplicate same-id components count 2, malformed
overwritten by legal counts 0, legal overwritten by
malformed counts 1, two malformed writes count 1);
same-record gates (malformed key/parentId count under
PR/QC keys only, legal empty parentId unset, malformed
component id under QB key only); real-fixture mutation
(2 consumed legal values to `123` -> key 2, matched
stays 2, identical to `None`/`""` mutation modulo the
counter; all 4 Global Net Name values to `123` still
counts 2 — the 2 orphan-parent records never consume;
same dirty file as both params counts 2 once); cli
clean has no key, dirty counts 2.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0, independently re-run for this report:
`test_check2.py` 36 passed, `test_check3.py` 51
passed, `test_check4.py` 42 passed. No cli change:
the Global Net Name malformed key surfaces through
coverage dynamic keys, not the cli check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Global Net Name value loses that net label; the
  segment and its pins go net-less, and downstream
  net comparisons change with it. The counter names
  the exporter bug; the fix is string Global Net Name
  values.
- Bool Global Net Name values were already no-label;
  they now also count. An exporter writing `true`/
  `false` placeholders will see the counter where
  before there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts consumption, not records: a malformed Global
  Net Name ATTR that is orphaned, on a gated-out
  component, or overwritten is not disclosed, and
  duplicate same-id components disclose the stored
  value once per instantiation. That is the read-point
  semantics argued above, but it means the count is
  not an ATTR-record census.
- Un-masking cuts the other way from dismantling: a
  segment that previously had no net because a
  fabricated label sat beside a legal one now takes
  the legal net. Pin nets can therefore appear, not
  only disappear, on dirty files.
- The remaining silent-coercion surface is the
  deferred list below (partId, other `_as_text` value
  sites, float crash-hardening).

## Next (QI proposal)

Queue H step 54: check2 schematic Symbol model value
`_as_text(body.get("value"))` counted disclosure —
the smallest substantive next silent-coercion site:
`src/geotruth/check2.py` line 1027 at `97c259f`, the
single read site in `_load_schematic`'s ATTR branch,
where a `key == "Symbol"` record with `partId` present
writes the coerced value into two model dicts
(`symbol_models[str(partId)]` and, when a doc uuid is
current, `symbol_models_by_doc[current_doc_uuid]`),
later consumed at component instantiation (lines 1094-1096:
by-doc lookup, then `symbol_models[part_id]`, then
`_component_model(part_id)`). The model string is a
join identity against the reference table, so a coerced
value (`123` -> `"123"`, `["X"]` -> `"['X']"`, `0` ->
`"0"`, `[]` -> `"[]"`, all truthy after `str()`) can
fabricate or mask model identity exactly as a coerced
label fabricated net identity, while `True`/`False`
are silently swallowed to no entry. It is preferred
over the other deferred sites because it is one site
with no second field: Pin Number/Name (lines
1072-1073) are two fields with a `pin_attrs`-vs-`attrs`
fallback and per-pin consumption; padNet (line 1216)
pairs with PAD `netName` (line 1201) as two sites
feeding one net field with an `or`-fallback at line
1239; `DeviceName` runs through
`_model_from_device_name`'s dict/JSON-string branches
(lines 1134-1150) plus a body-attrs-vs-ATTR source
choice (line 1225); schematic `partId` is one field
across four sites. Audit needs synthetic proof first
(legal verbatim modulo the existing strip;
missing/`None`/`""`/whitespace-only — note this branch
is not parent-gated and stores only truthy results, so
unset shapes and falsy malformed need re-deriving, not
copying QF/QG/QH; truthy and falsy malformed vs model
resolution, bool swallowed; consequence: dismantled
entry leaves model resolution to the remaining
fallback chain). Counting points to pin, since this
site reads at ATTR-record time rather than at a
consumption read point: per-record counting (PR/QC
precedent) vs per-consumed-lookup; overwrite semantics
(malformed after legal — preserve the legal entry or
clear it; legal after malformed); entries never looked
up (orphan partId, superseded doc uuid); interaction
with the deferred `partId` coercion in the dict key
(`str(symbol_part)`, line 1029) and with the same
record's generic attrs store, where the raw value also
lands under `attrs[parent]["Symbol"]` as the by-doc
lookup key. Stats key to pin (e.g.
`malformed_check2_symbol_model_inputs`). Deferred
beyond QI: schematic `partId` coercions (ATTR
Symbol-model key, ATTR pin_attrs key, PIN partId,
COMPONENT partId — one field, four sites, a bigger
round); remaining `_as_text` value sites (Pin
Number/Name, DeviceName, padNet/netName); check2
`float(x/y)` raises instead of coercing
(crash-hardening, not silent disclosure).
