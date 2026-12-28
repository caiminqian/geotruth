# ROUND QR Report — schematic `partId` four read sites (`check2`)

Baseline HEAD: `4087b38`. Code+tests commit: `341f209`.

## 1. Scope and audit per site

All four sites read the same schematic record field `body["partId"]`.
Synthetic verification before editing used minimal temporary `.esch2` records
for `123`, `0`, `True`, `False`, `["A"]`, `[]`, `{"a": 1}`, `{}`, `None`,
missing, and legal strings.

| Site | Location | Behavior before Round QR | Counter (non-zero only) |
|---|---|---|---|
| ATTR `Symbol` model key | `_load_schematic` ATTR branch `symbol_models[str(partId)]` | Guard `key == "Symbol" and partId is not None`; every present non-string (including `0`/`False`/`[]`/`{}`) coerced by `str()` and written as a `symbol_models` key; could forge links to a legal-looking key (e.g. `123` -> `"123"`, `0` -> `"0"`). `None`/missing skipped silently. No counter. | `malformed_check2_attr_symbol_part_id_inputs` |
| ATTR `Pin Number`/`Pin Name` bucket key | `_load_schematic` ATTR branch `pin_attrs[(str(partId), parent)]` | Guard `key in (...) and parent is not None and partId is not None`; every present non-string coerced by `str()` into the `pin_attrs` key and could shadow the legal `attrs` fallback (probe: malformed value `9` under `str(123)` shadowed legal fallback `7`). `None`/missing skipped silently. No counter. | `malformed_check2_attr_pin_part_id_inputs` |
| PIN `partId` | `_load_schematic` PIN branch raw pin append | Guard `x/y` present and truthy `partId`; falsy malformed `0`/`False`/`[]`/`{}` skipped silently, truthy non-strings coerced by `str()` and could match a component/template. `None`/missing skipped silently. No counter. | `malformed_check2_pin_part_id_inputs` |
| COMPONENT `partId` | `_load_schematic` COMPONENT branch raw component append + instantiation | Same truthy gate as PIN; falsy malformed skipped silently, truthy coerced by `str()` at construction and again via `str(body.get("partId") or "")` at instantiation, could attach pins/instances. `None`/missing skipped silently. No counter. | `malformed_check2_component_part_id_inputs` |

## 2. Counting rule and fallback

Shared helper `_schematic_part_id(value, stats, stats_key)` in `check2.py`:

- legal `str`: returned verbatim (no strip; legal empty string `""` keeps
  pre-existing behavior and is uncounted);
- missing/`None`: returns `None` (unset), uncounted;
- present non-string (`123`, `0`, `True`, `False`, lists, dicts, ...): counted
  once per record read at that site, returns `None` (unset) — never guessed
  as `str(...)` or `""`;
- zero-case: no malformed key emitted.

Per-site gating follows existing read-site conventions:

- ATTR Symbol-model site: only ATTR records entering the
  `key == "Symbol" and partId is not None` branch are counted; `value` is still
  judged independently (its existing `malformed_check2_symbol_model_inputs`
  counter still fires on the same record);
- ATTR pin-attrs site: only ATTR records entering the
  `Pin Number`/`Pin Name` + `parent is not None` + `partId is not None` branch
  are counted; malformed partId no longer creates a bucket, so the existing
  `attrs[parentId]` fallback remains visible;
- PIN/COMPONENT sites: `partId` is read only after the existing `x`/`y`
  presence gate passes; all present non-strings (including falsy) are counted
  and fall back to unset (no pin/component constructed). COMPONENT stores the
  strict value once and reuses it at instantiation (no second read/count).

## 3. Plumbing

`check2` already emits every `input_stats` key dynamically into
`coverage` only when non-zero (`**{k: v for k, v in input_stats.items() if v}`).
`cli.check2` returns `check_pin_mapping` directly and has no post-filter
whitelist for check2 keys (whitelist in `cli.py` only covers scan/check1/check3
record-level wrappers). Therefore no `stats`/model/coverage/cli whitelist code
changes were needed beyond the four counters in the existing `stats` dict.
Verified zero-case `coverage` contains no `malformed_check2_*` key.

## 4. Tests and hashes

Added four pin tests in `tests/test_check2.py` and registered them in the plain
runner (42 -> 46 check2 tests):

- `test_malformed_check2_attr_symbol_part_id_counted_not_guessed`
- `test_malformed_check2_attr_pin_part_id_counted_not_guessed`
- `test_malformed_check2_pin_part_id_counted_not_guessed`
- `test_malformed_check2_component_part_id_counted_not_guessed`

Each covers int/bool/list/dict (incl. falsy `0`/`False`/`[]`/`{}`), `None`,
missing, legal string, counter values, and unchanged legal handling. Three
older tests with deferred partId expectations were updated to the new strict
counters (`global_net_name`, `symbol_model`, `pin_number`, `pin_name`).

Test run (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify PYTHONPATH=src`,
plain runners, no pytest):

- `tests/test_check1.py`: `19 check1 tests passed`
- `tests/test_check2.py`: `46 check2 tests passed`
- `tests/test_check3.py`: `51 check3 tests passed`
- `tests/test_check4.py`: `43 check4 tests passed`
- `tests/test_check4_coverage_audit.py`: exit 0

Zero-case byte-identical (`json.dumps(..., sort_keys=True, ensure_ascii=False)`,
post-edit):

- `check1("tests/fixtures/demo/P1.esch2")`: 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- `check2("tests/fixtures/demo/P1.esch2", "tests/fixtures/pcb_wired/PCB2.epcb2")`:
  2159 B `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- `check3("tests/fixtures/pcb_wired/PCB2.epcb2")`: 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- `check_production("tests/fixtures/production",
  "tests/fixtures/pcb_wired/PCB2.epcb2")`: 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

No malformed key in zero-case outputs.

## 5. Caveats

- Disclosure-only: legal string inputs unchanged; malformed non-strings are no
  longer coerced into dictionary/template/component keys. Existing legal empty
  string behavior (`""`) is preserved where pre-existing gates allowed it.
- Malformed ATTR `partId` still does not alter the pre-existing `attrs[parentId]`
  storage fallback; only `pin_attrs`/`symbol_models` keys and PIN/COMPONENT
  construction reject it, as required by the strict rule.
- COMPONENT `partId` is now read/counted once at construction and stored for
  instantiation; the previous second read at instantiation is eliminated.
- No unrelated uncommitted report edits or logs were touched.

## 6. QS proposal

Smallest substantive next site: `check2` LINE endpoint malformed-input
disclosure (currently `float(body["startX"])` etc. silently skip a LINE on
`KeyError`/`TypeError`/`ValueError` with no counter; adding a per-LINE
disclosure counter with the same guarded skip fallback is disclosure-only).

Explicitly deferred beyond QR:
- `check2` `float(x/y)` crash-hardening (PIN/COMPONENT/pad coordinates);
- `check1`/`extract` `float(x/y)` crash-hardening.
