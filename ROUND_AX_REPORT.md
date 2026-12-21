# Round AX Report (baseline e94cfee)

## Baseline
- `python3 tests/test_check2.py`: 18 check2 tests passed, rc=0.
- Read ranges via sed: tests/test_check2.py L210-275, L450-475.

## Probe evidence (/tmp/ax_probe.py)
Reused test module helpers/fixtures:
- network_symbols (pid8a0e77bacb214e): len == 3.
- first.pins / second.pins lengths: 2 / 2; shared identity count == 0.
- L264 scenario (D1 pad num 2 -> 3): hits len == 1; detail ==
  `{"designator": "D1", "pad_numbers": ["1", "3"], "pad_only": ["3"], "symbol_only": ["2"], "symbol_pins": ["1", "2"]}`.
- pin_refs.json parts: len == 4 (models KT-0603R, 0603WAF1002T5E, Power-5V, Ground-GND).

## Tightened assertions (tests/test_check2.py only)
- `assert len(network_symbols) == 3` (was `>= 2`).
- `assert sum(1 for a in first.pins for b in second.pins if a is b) == 0` (was `not any(...)`).
- L264 scenario: `assert len(hits) == 1, hits` plus direct `hits[0]["detail"] == {...}` exact-dict assertion (was `any(f["detail"]["pad_only"] == ["3"] for f in hits)`).
- `assert len(parts) == 4` (was `>= 4`).

## Verification greps/runs
- `grep -n 'any(' tests/test_check2.py`: 0 matches.
- Test function count: 18 (unchanged).
- `python3 tests/test_check2.py`: 18 check2 tests passed, rc=0.
- No src/fixture changes; no full suite run; no push.

## Commits
- `4fb4411` Tighten loose assertions in check2 tests (author caiminqian).
- Report committed separately.

## Proposed next
- Audit tests/test_check3.py and test_check4.py for similar `any(` / lower-bound assertions; tighten only against probed actuals.
- Keep per-round scope to the single test file and one probe script.
