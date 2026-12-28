# Round RB 报告：_float 拒绝 bool 并捕 OverflowError（队列 H step 73）

基线 `a3a93b4`（Round RA 报告），代码+测试提交 `325ecd9`，
clearance 硬化提交 `46edb4a`。
注：本轮 opencode 四次派工（rb/rb2/rb3/rb4）均静默死亡；rb4 已提交
代码+测试后死于报告前，协调方按 QT/RA 先例手工收尾：独立核验、
补 clearance 站点、跑全套测试与零案例哈希后写本报告。

## 1. 改动站点与规则

站点：`src/geotruth/check3.py` 与 `src/geotruth/check4.py` 的
`_float(value, default)` 助手。改前：`except (TypeError, ValueError)`
未捕 `OverflowError`（溢出大整数 `10**400` 直接抛错），且 bool
静默接受为 1.0/0.0，与 QS-RA 严格有限口径不一致。

实现（两处同改）：

- bool 先行拒绝，回退 `default`。
- `except (TypeError, ValueError, OverflowError)` 回退 `default`。
- 非有限（NaN/Infinity/"inf"）既有拒绝保持；数字字符串 "2.5"
  仍接受（`_float` 调用方众多，先 pin 行为、不新增计数键，
  计数披露留待评估）。

附带站点 `check3.py` `annotate_dispositions` 原裸
`float(detail.get("clearance", 0.0))`：clearance 内部唯一写入点是
`round(d, 3)`（有限 float），正常管线不可达畸形值；但该函数是
公开边界，外部构造的 Finding 可带 bool/字符串/溢出大整数，
改前分别误判（True 当 1.0）或抛错。现改走 `_float`，畸形回退
0.0（与缺失同义，pour_outline_unresolved 按触碰判定）。

## 2. 测试与零案例哈希

新增 pin 测试：`test_float_rejects_bool_and_overflow`
（test_check3 与 test_check4 各一份，51→52 / 43→44）覆盖
True/False/10**400/"inf"/NaN/"2.5"/None/自定义 default；
`test_annotate_malformed_clearance_does_not_raise`
（test_check3，52→53）覆盖四种畸形 clearance 不抛错且判
unresolved、合法 5.0 不判。

plain runner 全绿（协调方独立实测，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`，无 pytest）：

- `tests/test_check1.py`：22 check1 tests passed
- `tests/test_check2.py`：49 check2 tests passed
- `tests/test_check3.py`：53 check3 tests passed
- `tests/test_check4.py`：44 check4 tests passed
- `tests/test_check4_coverage_audit.py`：rc=0
- `tests/test_report_html.py`：21 PASS，rc=0
- `tests/test_inject.py`：15 PASS，rc=0

零案例输出字节一致（`json.dumps(..., sort_keys=True,
ensure_ascii=False)`，协调方独立重算，与 ROUND_RA_REPORT.md §2
逐字一致，无 malformed 键）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 3. 下轮提案（RC）

`src/geotruth/check3.py` COMPONENT 构造的
`except (TypeError, ValueError): pass`（约 L2535）：畸形 COMPONENT
行被静默丢弃、无计数披露，且 `OverflowError` 未捕可直接抛错，
与队列 H 严格披露口径不一致。RC 窄改：先 pin 现行静默丢弃行为，
再加动态计数键（如 `malformed_check3_component_inputs`，非零才
出现、零案例字节一致）并补捕 `OverflowError`，加 pin 测试 +
零案例哈希对账，两提交。
