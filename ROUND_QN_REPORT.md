# Round QN Report

Queue H step 59: check2 PAD_NET head-id link
segment coercions (`parts[1]`/`parts[2]`/`parts[3]` in
`_load_pcb_components`) counted disclosure.
Baseline HEAD `aa702d0`, code commit `995fb42`. No push.
Pre-existing modified reports (ROUND_EQ/ES/EX/FL/HS/IA/JE)
and untracked logs/reports/tools untouched; code/tests
were staged by filename in `995fb42` with the staged diff
verified before commit, and this report is staged by
filename alone likewise.

## Audit: three `str()` join-key sites in the PAD_NET branch

In `src/geotruth/check2.py` at `aa702d0`,
`_load_pcb_components` PAD_NET branch (lines 1720-1734)
parsed head `id` as a JSON list and, after the gate
`isinstance(link_parts, list) and len(link_parts) >= 4
and str(link_parts[3]).strip()`, stored:

- `pad_links[str(link_parts[3])]` — pad id join key
  (`str()` on any JSON type; guard only checks
  `str(...).strip()` truthiness, so `[]` passes as
  `"[]"`, `123` passes as `"123"`).
- `str(link_parts[1])` — component id stored in the
  link tuple and compared at consumption
  `link[0] != component_id`; `None` became `"None"`.
- `str(link_parts[2]) if link_parts[2] is not None
  else ""` — net-number storage slot in the link tuple;
  `0` became `"0"`, `True` became `"True"`, `None`
  already `""`.

Consumption (line 1753): `link =
pad_links.get(pad_id)`; `if link is None or link[0] !=
component_id: continue`; `net = (link[2] if link else
None) or pad["net"] or None`. Thus a non-string pad
segment could hijack a legal PAD id; a non-string
component segment could match a legal COMPONENT id; and
non-string number segments were silently stored as
net-number strings.

Synthetic proof on minimal temporary `.epcb2` records at
`aa702d0` before editing:

- COMPONENT `"123"` + PAD `"123"` + PAD_NET
  `["PAD_NET", 123, 0, 123]` produced component `123`
  with pad `{'123': ('1', 'N1')}` and empty stats: all
  three non-string segments were coerced (`parts[3]=123`
  -> key `"123"`, `parts[1]=123` -> `"123"` match,
  `parts[2]=0` -> `"0"` stored).
- COMPONENT `"c2"` + PAD `"[]"` + PAD_NET
  `["PAD_NET", "c2", 0, []]` produced `{'[]': ('1',
  'N2')}`: `parts[3]=[]` passed the guard as `"[]"` and
  forged a literal join key.
- Coverage carried no malformed key for any segment.

## Accepted segment shapes and fixing rule

Applied Round QN/check3 precedent:

- Legal strings are returned verbatim (no strip). The
  pad segment keeps the existing `strip()` truthiness
  gate for structure (whitespace-only still dropped,
  uncounted), while the stored key is the unstripped
  literal as before. Component and number segments are
  stored verbatim.
- `None` is unset for each segment: fallback `""`,
  uncounted. For pad segment it fails the strip gate and
  drops the link. For number segment this preserves the
  old ternary's `""`. For component segment `None` now
  yields `""` instead of the old `str(None)` -> `"None"`
  (disclosed behavior change, matching check3 Round PK).
- Present but non-string values (int, bool, float, list,
  dict, including falsy `0`/`False`/`[]`/`{}`) are
  counted once per segment and fallback `""`; no value
  is guessed and no join key is fabricated.
- Corpus check for numeric net numbers: every PAD_NET
  head id in test fixtures (4 in
  `tests/fixtures/pcb_wired/PCB2.epcb2`, plus the
  `tests/fixtures/sixlayer/fixed-node-6l.epru` sample
  ids) has all four segments as strings; there is no
  legitimate numeric-net-number evidence, so
  `str(parts[2])` is not retained (aligning with check3
  Round PI string-only rule).

Counting point and order (mirroring check3 PI/PJ/PK and
the QM docstring):

1. Structural gates first (uncounted skip): head `id`
   must be a string starting with `[`; JSON parse
   succeeds; parsed value is a list of length `>= 4`.
2. Pad segment `parts[3]` is read next via
   `_pcb_padnet_link_pad_id`. Malformed value counts
   `malformed_check2_padnet_pad_id_inputs` once, returns
   `""`; the following `if not pad_id.strip(): continue`
   drops the whole link before component segment, number
   segment or `padNet` are read. Same-record component/
   number/`padNet` malformations are therefore masked and
   not counted (same direction as check3 PJ masking).
3. With a legal non-empty pad segment, component segment
   `parts[1]` (`_pcb_padnet_link_component_id`) and
   number segment `parts[2]` (`_pcb_padnet_link_number`)
   and body `padNet` (`_pcb_padnet_pad_net`, Round QM)
   are each judged independently; one record can count
   each segment key once (no double counting per segment).
4. Orphan links (component or pad missing) were read at
   intake and still count. Duplicate pad-key records are
   counted per read record; later writes overwrite
   `pad_links[pad_id]` as before, and a malformed pad
   segment record drops without overwriting an existing
   legal link.

Per-segment keys were chosen over a single
`malformed_check2_padnet_link_*` key following storage/
record precedent: check3 splits PAD_NET head-id segments
into `malformed_check3_padnet_number_inputs` /
`_pad_id_inputs` / `_component_id_inputs` (Rounds
PI/PJ/PK), and check2 already uses
`malformed_check2_padnet_pad_net_inputs` (QM). New keys:

- `malformed_check2_padnet_pad_id_inputs`
- `malformed_check2_padnet_component_id_inputs`
- `malformed_check2_padnet_number_inputs`

All are dynamic coverage keys (only present when non-zero),
so the zero-malformed output is unchanged. No cli.py
whitelist/zero-init change was needed for check2 (it
passes `input_stats` through dynamically into coverage);
check3/check4 outputs were unaffected.

## Tests and zero-case bytes

Added
`test_malformed_check2_padnet_link_segments_counted_not_guessed`
to `tests/test_check2.py` and registered it in the plain
runner (`42 check2 tests passed`). It covers clean zero
keys, legal string verbatim (including whitespace pad
key), `None` unset uncounted per segment, malformed
values per segment (`123`, `0`, `False`, `True`, `[]`,
`{}`, `1.5`) counted once with fallback and no literal-id
hijack, number segment not dropping the link, same-record
masking by malformed pad segment, independent multi-segment
counting, duplicate/overwrite semantics, structural skip
gates uncounted, orphan links counted, and cli
`check2`/`check_pin_mapping` coverage surfacing the keys
only when non-zero.

Plain-runner results with
`PYTHONPATH=src TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`:

- `python3 tests/test_check2.py` -> 42 check2 tests passed
- `python3 tests/test_check3.py` -> 51 check3 tests passed
- `python3 tests/test_check4.py` -> 42 check4 tests passed

Zero-case byte hashes (`json.dumps(sort_keys=True,
ensure_ascii=False)`) before and after edit were
identical:

- check2 (`P1.esch2`, `PCB2.epcb2`): 2159 B, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 (`PCB2.epcb2`): 369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production (`tests/fixtures/production`,
  `PCB2.epcb2`): 5233 B, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## Caveats

- The net-number slot `links[1]` has no downstream
  consumer in check2 (consumption reads `link[0]` and
  `link[2]`); its disclosure is still justified because
  it is stored as part of the link tuple and previously
  silently coerced. No join behavior changes from its
  strictness.
- With pad segment malformed, same-record malformed
  component/number/`padNet` are not counted (masked by
  the early link drop). This matches check3 PJ precedent
  but means one dirty record can report only the pad-id
  key.
- `pad_links` keys still preserve the pre-existing
  whitespace behavior: whitespace-only pad segments are
  dropped uncounted, and non-empty strings with padding
  are stored unstripped, so they only match pads with the
  same literal id.

## Next (QO proposal)

Smallest substantive next silent-coercion site:
`check1._load` (`src/geotruth/check1.py` lines 165-207)
is still wholly un-strictified and builds join keys with
bare `str()`:

- `attrs.setdefault(str(pid), {})[str(b["key"])] =
  b["value"]` (ATTR `parentId` / `key`;
  `attrs.get(inst_id)` joins COMPONENT head id),
- `pin_templates.setdefault(str(b["partId"]),
  []).append(...)` (PIN `partId`) joined by
  COMPONENT `part_id = str(b["partId"])` (line 198),
- `raw_components.append((str(rec.head.get("id", "")),
  b))` (COMPONENT head id join),
- `wire_id=str(b.get("lineGroup", ""))` (LINE
  `lineGroup`),
- `designator=str(a["Designator"])` and
  `net_name=str(a["Global Net Name"])` (true-value `str()`
  coercion of attribute labels).

A non-string JSON `parentId`/`key`/`partId`/head id can
silently become a string, match a legal literal id, and
fabricate or drop connectivity/labels with no disclosure.
Proposed QO: strict string-only per site with per-segment
`malformed_check1_*` dynamic keys on check1 results
(following the QN/QM/check3 naming and read-order
precedent), keeping legal strings verbatim/stripped per
site as existing, zero-case byte-identical. Deferred
beyond QO: schematic `partId` four sites at `37e4ed2`
(ATTR Symbol-model key, ATTR `pin_attrs` key, PIN
`partId`, COMPONENT `partId` — one field, four sites)
and check2 `float(x/y)` crash-hardening.
