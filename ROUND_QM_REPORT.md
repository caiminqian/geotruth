# Round QM Report

Queue H step 58: check2 PCB pad net values
(`PAD.netName` and `PAD_NET.padNet`) counted disclosure.
Baseline HEAD `37e4ed2`, code commit `72173f7`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests were staged by filename in
`72173f7` with the staged diff verified before
commit, and this report is staged by filename alone
likewise.

## Audit: two `_as_text` sites feeding one pad net field

In `src/geotruth/check2.py` at `37e4ed2`,
`_load_pcb_components` reads two sources and combines
them at consumption:

- PAD branch, line 1605:
  `"net": _as_text(body.get("netName"))`, stored in
  `pad_defs[pad_id]["net"]` (after the pad-id and
  centerX/centerY gates).
- PAD_NET branch, line 1620:
  `_as_text(body.get("padNet")) or ""`, stored as the
  third item of `pad_links[pad_id]` (after the head-id
  `[`/JSON/`len >= 4`/non-empty pad-segment gate;
  component segment `str(link_parts[1])`, number
  segment `str(link_parts[2])` or `""`, pad key
  `str(link_parts[3])`).
- Consumption, line 1643:
  `net = (link[2] if link else None) or pad["net"] or None`.

Synthetic probes on copies of
`tests/fixtures/pcb_wired/PCB2.epcb2` at `37e4ed2`
confirmed the pre-fix behavior before editing:

- With `PAD_NET.padNet` legal (`GND`), malformed PAD
  `netName` values (`123`, `["GND"]`, `0`, `[]`,
  `True`, `False`, `""`, `"  "`, `None`) were all
  masked by the preferred PAD_NET net, so PAD-only
  proof used a deleted PAD_NET `padNet`: the `_as_text`
  site itself coerces non-strings via `str()`
  (`123` -> `"123"`, `["GND"]` -> `"['GND']"`,
  `0` -> `"0"`, `[]` -> `"[]"`) and swallows bool/None
  to unset.
- With PAD `netName` legal (`"PADNET"`) and PAD_NET
  `padNet` varied: `123` -> `"123"`, `["GND"]` ->
  `"['GND']"`, `0` -> `"0"`, `[]` -> `"[]"` (fabricated
  pad nets); `True`, `False`, `""`, `"  "`, missing
  (`None`) -> fell through the `or` chain to
  `"PADNET"`.
- Coverage carried no malformed key for either site.

Correction to the QL proposal wording: PAD_NET
`padNet` whitespace is *not* a shadowing value — it
returns `""`, which is falsy, so the `or` chain falls
through to PAD `netName`. Only a non-empty PAD_NET net
prefers over PAD. This was verified synthetically
(whitespace PAD_NET -> PAD legal net `"PADNET"`).

Consequence direction (confirmed from code): the pad
net feeds `PIN_NET_COLLAPSE` equality (via
`_as_text(pads[number].net)` comparison at lines
~1900-1908), `POLARITY_NET_SUSPECT` network class
(`_network_class(pad.net)`), `PIN_FUNCTION_MISMATCH`
finding `net`, and the `pcb_pads` summary `net` field.
Fabricated literal nets could therefore create a false
`PIN_NET_COLLAPSE` (both pads `123` -> `"123"`),
trigger or miss polarity classification when the
literal matches GND/VCC-like class, and appear in
summary output.

## Counting rule, unset shapes, and fallback decision

Two new strict helpers plus two new dynamic keys
(nonzero only, emitted in `coverage` automatically
from `input_stats`; `cli.check2` is a passthrough so
no cli whitelist or zero-init entry applies, and
check3/check_production never read these sites):

- `_pcb_pad_net_name(value, stats)` for PAD `netName`:
  legal strings use `_as_text` (existing strip;
  `""`/whitespace -> `None`), missing/`None` uncounted
  -> `None`; present non-string (int incl. `0`, bool,
  float, list incl. `[]`, dict) counted once at
  `malformed_check2_pad_net_name_inputs`, returns
  `None` (unset shape), never guessed.
- `_pcb_padnet_pad_net(value, stats)` for PAD_NET
  `padNet`: legal strings use `_as_text(...) or ""`
  (existing strip, `""`/whitespace -> `""`),
  missing/`None` uncounted -> `""`; present non-string
  counted once at
  `malformed_check2_padnet_pad_net_inputs`, returns
  `""`, never guessed.

Single key vs split: split per source because the two
sites are distinct record types, distinct body fields,
and distinct storage containers (`pad_defs` vs
`pad_links`), matching check2 precedent of splitting
per source/storage (`malformed_check2_designator_inputs`
vs `malformed_check2_pcb_designator_inputs`,
`malformed_check2_component_id_inputs` vs
`malformed_check2_pin_id_inputs`, PCB ATTR keys vs
schematic). Collapsing them into one key would hide
which record source was malformed; naming PAD_NET
after check3/check4 `malformed_check*_padnet_pad_net_inputs`
and PAD after existing `malformed_check2_pad_num_inputs`.

Fallback/shadowing decision: malformed converges to
the unset shape of its own source (`None` for PAD,
`""` for PAD_NET), so the existing consumption
`(link_net or pad_net or None)` preserves the
PAD_NET-over-PAD order unchanged. A malformed PAD_NET
therefore does not fabricate a net, and falls through
to a legal PAD `netName` (or `None` if none) — it does
not block PAD. Justification: (1) existing pre-fix
behavior for bool/empty PAD_NET already fell through
to PAD (counted only, outcome preserved); (2) precedent
`_symbol_lookup_key` malformed returns `None` and falls
through the existing lookup chain rather than blocking,
and check3/check4 strict `padNet` return `""` with the
same consequence as unset; (3) the existing chain is
value-truthiness based, not datum-presence based. Note
QL's `body_attrs.get("DeviceName", ...)` shadowing
precedent is key-presence based; applying it here
would require changing the established `or` semantics
and would newly discard a legal PAD net whenever a
PAD_NET record is malformed. We keep value-chain
fallback.

Counting point: at actual ingestion read sites, per
accepted PAD / PAD_NET record, not per constructed
component. The values are read when stored into
`pad_defs`/`pad_links`; consumption line 1643 only
combines already-judged strings. PAD `netName` is
counted once per PAD record that passes pad-id and
center gates (duplicate PAD id overwrite: earlier
malformed record still counted, final value wins;
orphan PAD never linked still counted — PH `num`
precedent). PAD_NET `padNet` is counted once per
record passing the link-structure gates (invalid link
id/unparsable/`<4` segments/empty pad segment is
skipped before the read and uncounted; orphan links
with no matching component/pad are already read and
counted — check3/check4 `padNet` precedent; duplicate
link id overwrite: earlier malformed still counted).
Both sources are judged independently, so a malformed
PAD `netName` shadowed by a legal PAD_NET still counts
(and vice versa a malformed PAD_NET with legal PAD
fallback counts).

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

New `test_malformed_check2_pcb_pad_net_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 40 -> 41), pinning:

- clean fixture has neither key; legal PAD `netName`
  and PAD_NET `padNet` strip verbatim; legal PAD_NET
  preferred over legal PAD;
- unset shapes uncounted: PAD missing/`None`/`""`/
  whitespace -> `None`; PAD_NET missing/`None`/`""`/
  whitespace -> `""` falls through to PAD net (both
  with legal PAD and with empty PAD -> `None`);
- malformed PAD `netName` (`123`, `["GND"]`, `0`,
  `[]`, `True`, `False`, `1.5`, dict) counted 1 at
  `malformed_check2_pad_net_name_inputs`, returns
  `None`; malformed PAD_NET `padNet` (same shapes)
  counted 1 at
  `malformed_check2_padnet_pad_net_inputs`, no
  fabricated net, falls to legal PAD or `None`;
- independent sources: legal PAD_NET + malformed PAD
  yields legal PAD_NET, PAD key 1; malformed PAD_NET +
  legal PAD yields legal PAD, PAD_NET key 1; both
  malformed yields both keys 1, net `None`;
- duplicate PAD id overwrite and duplicate PAD_NET link
  id overwrite: first malformed already read counts 1,
  final value wins;
- orphan PAD and orphan PAD_NET links counted; skipped
  PAD (empty id, bad center) and malformed/empty link
  ids uncounted;
- consequence: legal both `SHORT` still raises
  `PIN_NET_COLLAPSE`; malformed `123` on both links (or
  both PAD netNames with PAD_NET unset) no longer raises
  collapse, `pcb_pads` nets are `None`, counts 2;
- cli `check2` passthrough: clean no keys, malformed
  counts 1 on each key.

Ran plain runners: `tests/test_check2.py` (41 passed),
`tests/test_check3.py` (51 passed), `tests/test_check4.py`
(42 passed), with `TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`
and `PYTHONPATH=src`.

## Caveats

- Counting is per accepted record at ingestion (PAD
  `netName` and PAD_NET `padNet` read points), not per
  constructed component: a malformed PAD netName on an
  orphan/unlinked PAD or shadowed by a legal PAD_NET is
  counted. This follows the actual read sites plus
  PH/check3/check4 precedents, but differs from QL
  `DeviceName` per-constructed-component count; if a
  future round wants "consumed pad only" counting it
  would require deferring judgment past the dict
  overwrites.
- PAD_NET `padNet` legal whitespace now still strips to
  `""` as before (`_as_text`), unlike check3/check4
  which preserve legal strings without strip; this
  preserves check2's existing behavior as required.
- Malformed PAD_NET falls through to legal PAD netName
  rather than blocking/shadowing it; this preserves the
  pre-fix fallback outcome for bool/empty values and
  the `_symbol_lookup_key` unset-convergence precedent.
- PAD_NET link-id segment coercions (`str(link_parts[1])`,
  `str(link_parts[2])`, `str(link_parts[3])`) and
  `_reference_map` `_as_text` on external reference
  rows were outside this round. `float(x/y)` raising is
  crash-hardening, not silent disclosure, deferred.

## Next (QN proposal)

Queue H step 59: check2 PAD_NET head-id link segment
coercions in `_load_pcb_components` — the smallest
substantive next silent-coercion site, directly
adjacent to QM. The PAD_NET branch parses head `id` as
a JSON list and currently fabricates join keys with
`str(link_parts[1])` (component id), `str(link_parts[2])`
or `""` (net number), and `str(link_parts[3])` (pad id
key, guarded only by truthiness of
`str(link_parts[3]).strip()`). Non-string JSON
segments silently become strings: `parts[3] = 123` ->
`"123"` can hijack a legal PAD id `"123"`; `parts[1] =
123` / `True` -> `"123"` / `"True"` can match a legal
COMPONENT id; `parts[2] = 0` -> `"0"` is stored as the
net number; `parts[3] = []` -> `"[]"` passes the guard.
The QN audit should re-derive accepted segment shapes
(string requirement per segment, missing/`None`/falsy
handling, whether to keep `str(...)` for numeric net
numbers or check corpus evidence), choose per-segment
vs single `malformed_check2_padnet_link_*` keys by
storage/record precedent, count at the PAD_NET branch
read point (with duplicate link id/overwrite and skip
gates), and preserve zero-case bytes. Deferred beyond
QN: schematic `partId` coercions at `37e4ed2` (ATTR
Symbol-model key, ATTR `pin_attrs` key, PIN `partId`,
COMPONENT `partId` — one field, four sites) and
check2 `float(x/y)` crash-hardening.
