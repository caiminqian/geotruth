# Round PS Report

Queue H step 38: check2 PCB-side ATTR `key` counted
disclosure. Baseline `29f071a`, code commit `d2007db`.
No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched opencode run died silently with no edits;
HEAD verified unmoved at `29f071a` and the working
tree clean apart from the pre-existing reports/logs
before editing, and the zero-case captured before
editing.)

## Audit: the read site and consumption gating

One read site in scope, in `src/geotruth/check2.py`
`_load_pcb_components` ATTR branch (lines 498-499 at
baseline): `if parent and body.get("key") and
body.get("value") is not None:
attrs[str(parent)][str(body["key"])] = body["value"]`.
The coerced key is the `attrs` dict key downstream
lookups read exactly (no strip/lower) as `Designator`
(schematic/PCB pairing, via `_as_text`) and
`DeviceName` (PCB model, via `_model_from_device_name`,
only when the COMPONENT body `attrs` dict has no
`DeviceName` key of its own).

Proven synthetically before fixing (minimal PCB:
DOCHEAD PCB, Designator ATTR parentId comp1 value R1,
DeviceName ATTR value MODELX, COMPONENT comp1):
legal `"Designator"`/`"DeviceName"` -> R1/MODELX;
legal `" Designator "`/`"designator"`/`""` and unset
missing/`None` -> designator `None`; malformed
`123`/`["Designator"]`/`0`/`False`/`[]`/`True`/`1.5`/
`{"k": "Designator"}` -> same `None`, with no counter
in any case. Truthy malformed coerced silently
(`123` -> `"123"`, `["Designator"]` ->
`"['Designator']"`) and never matched; falsy malformed
was skipped by the truthiness gate, equally silent.
Malformed DeviceName keys likewise dropped the model
to `None`. No JSON non-string coerces into
`Designator`/`DeviceName`, so malformed can only
subtract linkage, never fabricate it; dirty-case output
is therefore unchanged by the fix — disclosure only
(the only internal difference is the absence of a
coerced `"123"`-style `attrs` entry nothing ever
looked up). Rounds PL-PR are the direct precedents and
their semantics are mirrored.

Fixture verified: PCB `PCB2.epcb2` has 29 ATTR records
(SYMBOL 16, FOOTPRINT 6, PCB 7; the PCB file embeds
SYMBOL/FOOTPRINT docs), all legal strings, none
`None`, including 6 `Designator` and no `DeviceName`
(the fixture model comes from body `attrs.DeviceName`).

Consumption gating, in read order:

- ATTR records are consumed in every doc type — the
  PCB loader records the DOCHEAD `uuid` into a variable
  it never reads, never gates on `docType`, and
  consumes ATTR even before any DOCHEAD (all pinned:
  legal links under SYMBOL/FOOTPRINT/SCH_PAGE/`""`
  heads and pre-DOCHEAD; malformed counts in each).
  This matches the schematic loader (PR), opposite of
  check3 PQ's PCB-only gate.
- Before the fix the truthiness gate read `key` only
  after a truthy `parent`, and falsy malformed never
  reached coercion. The fix reads `key` first (via
  `_attr_key`), before the parent/value gates, so no
  consumer gate gates counting: a malformed key counts
  even with missing/empty `parentId` or missing/`None`
  `value`, falsy malformed included — the PR rule.
- The single consumer branch (attrs store) requires
  truthy `parentId`, truthy key, and
  `value is not None`; `partId` is never read on the
  PCB side (legal with `partId` links, malformed with
  `partId` counts — pinned). The `""` fallback never
  enters `attrs` (store requires a truthy key), so a
  malformed record cannot overwrite a legal same-name
  attribute; pinned for `Designator` and `DeviceName`
  (legal-then-malformed keeps the legal value, count
  1). Duplicates count per record; linkage is
  last-wins, and a malformed record does not undo an
  existing linkage.
- Body `attrs.DeviceName` precedence is pre-existing
  and pinned: if the COMPONENT body `attrs` dict has
  the `DeviceName` key at all (even `None`), it
  shadows the ATTR value; a malformed ATTR DeviceName
  key still counts even when shadowed.

## Counting rule and key decision

`_attr_key` (PR helper) generalized with a `stats_key`
parameter, following the PL-PR rule:

- Legal = string, returned verbatim (existing exact
  lookups unchanged, so `" Designator "` still does
  not link and `"Designator"` still does).
- `None`/missing = unset, fallback `""` (no `attrs`
  entry), uncounted — exactly today's outcome.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed PCB ATTR record, fallback
  `""`, never guessed, dynamic key nonzero only.
- Key decision: split, not reuse. PCB-side counts go
  to the new dynamic key
  `malformed_check2_pcb_attr_key_inputs`, leaving
  `malformed_check2_attr_key_inputs` with its PR
  semantics (schematic loader only) unchanged for any
  consumer already reading it, and letting a nonzero
  count point at the file to fix. Surfaced via
  `check_pin_mapping` coverage stats (lazy-created,
  the `malformed_check2_pad_num_inputs` precedent).
  Each file is loaded once per side, so no double
  count within a key; pinned: both sides dirty ->
  schematic 233 / PCB 29 under their own keys, and
  the same dirty PCB file passed as both arguments ->
  each loader consumes it once, both keys 29.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in any output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233
  bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  (matches the prior-round value exactly).

## Tests

New `test_malformed_check2_pcb_attr_key_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 26 -> 27), pinning on the minimal PCB
above: legal `Designator`/`DeviceName` link and are
uncounted; other legal strings `" Designator "`/
`designator`/`DesignatorX`/`""`/`DeviceName` (and
DeviceName-side variants) verbatim no linkage,
uncounted; missing/`None` unset uncounted with shape
identical to the `""` case; present-malformed
`123/0/True/False/1.5/["Designator"]/[]/
{"k": "Designator"}` as Designator key and
`123/["DeviceName"]/0/False/[]` as DeviceName key
(both malformed counting 2), each counted once with
the linkage dropped and the rest unchanged; consumer
gates do not gate counting (missing/empty parent,
missing/`None` value, falsy malformed, `partId`
present still count), while legal-side gates are
pinned (no/empty parent, missing/`None` value do not
link; `partId` ignored); doc-type non-gating
(SYMBOL/FOOTPRINT/SCH_PAGE/`""` heads and
pre-DOCHEAD: legal links, malformed counts);
duplicates count per record (legal+malformed and
malformed+legal: count 1, linkage present;
malformed+malformed: count 2, none; legal R1 then
legal R2: last-wins); attrs-overwrite pin (malformed
after legal `Designator`/`DeviceName` overwrites
nothing); body `attrs.DeviceName` precedence incl.
`None` shadowing and counting while shadowed;
real-fixture mutation (all 29 ATTR `key` = `123` ->
PCB key exactly 29, schematic key absent, output
identical to the `key=None` and `key=""` mutations
modulo counter and path, both uncounted); split-key
semantics (both dirty 233/29; same dirty file both
arguments 29/29); cli clean has neither key, dirty
PCB counts 29 under the PCB key only.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 45 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric/list ATTR keys still loses those
  designator/model linkages (pairing falls to
  unmatched, model to `None` unless body attrs carry
  it), now counted instead of silent. Guessing a key
  name from a malformed value would risk fabricating
  a linkage.
- The counter does not split by which linkage was
  lost; a malformed key carries no reliable signal
  of the intended attribute name, and non-linkage
  attributes are equally invisible either way.
- With this round both check2 ATTR `key` read sites
  are covered. Remaining `str(...)` / silent-coercion
  sites in the check2/check3 loaders (grep after this
  round, line numbers at `d2007db`): check2 join keys
  `str(parent)` (374/515), pin-attr join keys
  `str(partId)`/`str(parentId)` (385), PIN/COMPONENT
  head `id` (390/397), component `partId` (391/429),
  PCB COMPONENT/PAD `id` (517/521), PAD_NET link parts
  (544-547), `float(body.get("x"/"y"/center))` without
  disclosure (525-526/562-563, raises on malformed
  rather than coercing); check3 PAD `plated`
  `bool(body.get("plated", True))` (2161), COMPONENT/
  PAD head `id` (2091/2118), LINE/VIA head `id`
  (2224/2239/2257). The detail-dict sites read
  internally generated findings, not source records,
  and are not disclosure candidates.

## Next (PT proposal)

Queue H step 39: check3 PAD `plated` counted
disclosure — the smallest substantive remaining site,
found by the PR/PS audits (`src/geotruth/check3.py`
line 2161 at `d2007db`, PAD definition branch:
`plated=bool(body.get("plated", True))`). Unlike the
ATTR-key sites this one can fabricate geometry:
`"false"`/`"0"`/`[False]` -> `True` makes a pad a
plated through-hole (MULTI layer 12 then spans all
copper layers in `_pad_copper_layers`), while
`None`/`0`/`""` -> `False` silently un-plates it, and
missing defaults `True` — three different silent
outcomes for unset-ish values. It is a single read
site with an established stats/dynamic-key channel
(`malformed_check3_*_inputs`), so the round is small;
but because the fallback changes geometry (not
disclosure-only), it needs its own audit: prove
current behavior synthetically (legal true/false,
missing, `None`, `"false"`, `0`/`1`, list/dict);
decide unset semantics (missing vs `None`: keep
missing -> `True` default, `None` unset-uncounted or
counted?) and malformed fallback (keep `True`
default vs `False`, which error direction is safer
for spacing: fabricated plated adds copper layers and
can create findings, dropped plated can hide shorts);
audit consumption gating (PAD defs are read in every
doc type, FOOTPRINT vs unqualified buckets, duplicate
pad ids last-wins — count per consumed PAD record or
per surviving def?); zero-case byte-identical on the
check3 fixtures. Alternatives considered and
deferred: the check2/check3 join-key sites
(`partId`/`parentId`/head `id` above), where a strict
fallback changes join semantics across many call
sites at once and each key family needs its own
audit; check2 `float(x/y)` raises instead of
coercing, a crash-hardening question rather than
silent disclosure.
