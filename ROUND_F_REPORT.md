# Round F Report — video material refresh

Date: 2026-12-20
Baseline commit: `4601b68` (Round E done + verified: 18/18 test scripts, 152 test functions, committed).
Docs commit: `f1bd1ae` (`docs(round-f): refresh video script and add evidence shotlist`).
Scope: documentation only (`docs/VIDEO_SCRIPT.md`, `docs/VIDEO_SHOTLIST.md`, this report). No code, thresholds, or corpus changes; no push.

## 1. Stale → refreshed numbers (each verified in source before use)

| Item | Old `docs/VIDEO_SCRIPT.md` (c415a33) | Refreshed value | Source file |
|---|---:|---:|---|
| Commit shown on screen | `c415a33` | baseline `4601b68` (docs commit `f1bd1ae`) | `git log` |
| Date on screen | 2026-12-18 | 2026-12-20 | this round |
| raw HARD / dispositioned HARD | 10,811 | 24,100 / 24,100 | `reports/corpus15-20261219-copper-envelope.json`, `docs/ACCEPTANCE.md`, `ROUND_A_REPORT.md` §2 |
| `foreign_net_hard` | 501 (4.6%) | 2,377 (9.9%) | `reports/corpus15-20261219-copper-envelope.json`, `docs/ACCEPTANCE.md`, `ROUND_A_REPORT.md` §2 |
| multi-label island review | 8,606 | 19,798 | same |
| multi-label + POUR unresolved | 1,704 | 1,925 | same |
| three HARD classes sum | 10,811 | 24,100 (2,377 + 19,798 + 1,925) | `docs/ACCEPTANCE.md`, `ROUND_A_REPORT.md` §2 |
| WARN `pour-clearance-assumed` | not shown | 17,192 (excluded from HARD) | `reports/corpus15-20261219-copper-envelope.json`, `docs/ACCEPTANCE.md` |
| foreign clearance bands | not shown | `<4 mil` 250 / `4–6 mil` 2,127 / `>6 mil` 0 | `ROUND_A_REPORT.md` §2, `ROUND_B_REPORT.md` §1, `docs/FOREIGN_LT4_LEDGER.md` §1 |
| foreign-class `FOREIGN_NET_SHORT` | SHORT=0 unqualified | class-internal 0 (min clearance 0.001 mil); all-class 25,911 (HARD 8,719 + WARN 17,192), HARD 8,719 all from multi-label island/POUR-unresolved | `ROUND_A_REPORT.md` §2, `docs/ADJUDICATION.md` 2026-12-20 update, `docs/ACCEPTANCE.md` |
| confirmed short | 0 | 0 (observed state, not "no geometry problem" and not 24,100 false positives) | `docs/ACCEPTANCE.md`, `docs/ADJUDICATION.md`, `docs/metrics.md` §7 |
| `<4 mil` clusters | not shown | 125 clusters (56 multi-finding covering 181 + 69 isolated pairs); 224 distinct geometry pairs; 26 excess emissions / 16 duplicated geometries | `ROUND_B_REPORT.md` §3, `docs/FOREIGN_LT4_LEDGER.md` §2 |
| test scripts / test functions | 17 scripts / 136 functions | 18 scripts / 152 functions (all exit 0 per-script) | `tests/test_*.py`, `ROUND_E_REPORT.md` §5, this round run |

Additional claims added as sidebar segments (previously absent from script):

| Added claim | Evidence source |
|---|---|
| `check4` parses all copper Gerber layers (Top/Bottom) with evidenced `G04 Layer:` ↔ source `LAYER` mapping; explicit `not_covered` list | `ROUND_C_REPORT.md` §1–§3, `src/geotruth/check4.py` docstring, `CHECK4_REPORT.md` |
| Mirror branch (x-flip convention), rotation 90/270/45, and combinations are convention-only; fixture `isMirror` all false; tests prove module agreement/algebraic invariants only, not EasyEDA export behavior | `ROUND_E_REPORT.md` §4, `tests/test_transform_matrix.py` |
| `pin_refs` holds 4 evidence-backed entries (not padded to 12+); 2 physical BOM parts + 2 power/ground library symbols | `ROUND_D_REPORT.md` §2–§3, `src/geotruth/pin_refs.json`, `tests/test_check2.py` |
| T4 fixed synthetic injection remains 25/25 (5/5 per class), raw count only | `reports/t4-20261213-v2.json`, `docs/metrics.md` §4, `tools/run_t4.py` |
| Accident board default 6 mil gives 2 HARD, fixed board gives 0 | `T1_REPORT.md`, `docs/ACCEPTANCE.md` T1 row, `tests/test_kicad.py` |

## 2. Files changed

- `docs/VIDEO_SCRIPT.md` — v2 header; new commit/date; §3.1 honest boundary updated to 24,100 with old 10,811 marked as different geometry model; §3 all-copper sidebar; §4 test counts updated to 18 scripts / 152 functions; §5 honest ledger rewritten with 24,100 / 2,377 / 19,798 / 1,925 / 17,192, bands 250 & 2,127, foreign-class SHORT=0 qualifier and all-class 25,911 (HARD 8,719) qualifier, LT4 clustering sidebar, confirmed-short caveat kept; §5 mirror convention-only sidebar; closing date/commit updated.
- `docs/VIDEO_SHOTLIST.md` — new shot table mapping each on-screen number/claim to exact evidence file + reproduction command, plus stale-number reminder and no-overclaim reminders.
- `ROUND_F_REPORT.md` — this report.

No code, thresholds, corpus, fixtures, or pin_refs were modified. No recall/false-positive claims were invented.

## 3. Verification

- Source check: all listed numbers were grepped/read from `ROUND_A/B/C/D/E_REPORT.md`, `docs/ACCEPTANCE.md`, `docs/ADJUDICATION.md`, `docs/FOREIGN_LT4_LEDGER.md`, `reports/corpus15-20261219-copper-envelope.json`, `README.md`, and `tests/test_*.py`. No mismatch found; source values used.
- Tests: per-script `PYTHONPATH=src python3 tests/test_<X>.py` → 18/18 exit 0; `grep -c "def test_" tests/test_*.py` total = 152.
- Commits: docs commit `f1bd1ae` first (author `caiminqian <caiminqian@gmail.com>`), then this report committed separately; no push.
