# Round DJ Report

## Baseline

Starting HEAD observed at task start: `62d233b` (docs: add Round DI report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.25s
```

Scope: only `tests/test_check3.py`; no production change.

## Probe

Each of the three DJ-named tests was probed via
`/dev/shm/geotruth-tmp/probe_dj.py` in two separate Python processes, dumping
the full serialized findings (`[f.to_dict() for f in findings]`) plus count,
kind list, order, and `summarize_spacing_bands` counters where applicable as
sorted JSON (`sort_keys=True`, `ensure_ascii=False`). Both process outputs were
byte-identical (`cmp` exit 0), 5,059 B total, sha256
`428da525e3a40e29bd8cb75a8f01209ea48d391e9ab750d1181a2e83d9bb7c5e`:

- `test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope`
  (scenario `wide_tracks`): count **1**, kinds `["FOREIGN_NET_SHORT"]`, order
  single finding; level `HARD`, net `NET_A`, x `5.0`, y `0.0`, clearance `0.0`,
  primitive ids `top`/`bottom`, center_b `[5.0, 30.0]`, disposition
  `multi_label_island_review` (`co_island=True`, `island_n_labels=2`,
  `island_size=2`), message `异网元素 LINE 'NET_A' 与 LINE 'NET_B'
  接触/重叠（间距 0 mil）`.
- `test_spacing_bands_split_foreign_clearance_at_four_and_six_mil`
  (scenario `bands_split`): count **2**, kinds `["SPACING_VIOLATION",
  "SPACING_VIOLATION"]`, order first below/partner (nets `A`/`B`, clearance
  `3.0`, x `5.0`, y `0.0`, primitive ids `below`/`below_partner`), second
  band/partner (nets `C`/`D`, clearance `5.0`, x `5.0`, y `30.0`, primitive
  ids `band`/`band_partner`); both share the full `foreign_net_hard`
  disposition shape; band counters `lt_4_mil=1`, `4_to_6_mil=1`,
  `over_6_mil=0`, `foreign_short=0`, `foreign_total=2`.
- `test_spacing_bands_do_not_absorb_other_dispositions` (scenario
  `bands_other`): count **1**, kinds `["FOREIGN_NET_SHORT"]`, order single
  finding; level `HARD`, net `NET_A`, x `0.0`, y `0.0`, clearance `0.0`,
  primitive ids `left`/`right`, center_b `[6.0, 0.0]`, disposition
  `multi_label_island_review` (`co_island=True`, `island_n_labels=2`,
  `island_size=2`), message `异网元素 PAD 'NET_A' 与 PAD 'NET_B'
  接触/重叠（间距 0 mil）`; band counters all zero (`lt_4_mil=0`,
  `4_to_6_mil=0`, `over_6_mil=0`, `foreign_short=0`, `foreign_total=0`).

## Change

Edited `tests/test_check3.py` only; no production code changed (241 insertions,
0 deletions). Existing assertions were kept; **no assertions were removed**.
Existing summary counter assertions in the two band tests were left in place
intentionally even though the added full `expected_summary` equality makes
them redundant.

- `test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope`:
  added `expected_detail` and full `expected_serialized` (`kind/level/net/x/y/
  detail/message`), plus `detail`, `message`, `to_dict()` and ordered
  `[f.to_dict() for f in findings] == [expected_serialized]` pins.
- `test_spacing_bands_split_foreign_clearance_at_four_and_six_mil`: added full
  `expected_below_detail`/`expected_below` and
  `expected_band_detail`/`expected_band` serialized pins, ordered list
  equality `[expected_below, expected_band]`, and exact `expected_summary`
  equality covering all five band counters.
- `test_spacing_bands_do_not_absorb_other_dispositions`: added full
  `expected_detail`/`expected_serialized`, `len(findings) == 1`,
  detail/message/`to_dict()`/ordered list equality, and exact
  all-zero `expected_summary` equality.

## Verification

`tests/test_check3.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.32s
```

## Commit

`3c8d984` test(check3): pin wide-track and band findings exactly (code only,
1 file, 241 insertions / 0 deletions). The report is committed separately as
`docs: add Round DJ report`.

## DK Proposal

Continue with the remaining partially pinned `tests/test_check3.py` CLI
summary tests, same probe-first approach:

1. `test_cli_check3_returns_findings_and_summary` — pin the full finding
   dict (`out["findings"][0]`) and exact `spacing_bands` dict equality/order.
2. `test_cli_check3_accepts_pour_clearance_option` — pin summary/detail
   closure for the `pour_clearance=8.0` output, including the effect on
   `spacing_bands` and finding detail.
3. `test_cli_rejects_missing_spacing_value` — decide whether to extend beyond
   exit codes by pinning rejection output/stdout-stderr, or move to the next
   queue item (next test module) if exit-code pins are considered complete.
   Alternate next queue item: start applying the same full-finding pin method
   to the next test file in the queue.
