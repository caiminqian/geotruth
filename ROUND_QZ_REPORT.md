# Round QZ 报告：inject 数值输入严格有限校验（队列 H step 71）

基线 `cfab8bb`（Round QY 报告），代码+测试提交 `82f9975`。

## 1. 审计（合成证明，改前实测）

站点：`src/geotruth/inject.py` 的 `float()` 输入面：
L201-202 `_inject_open_circuit` 端点、L314-315 / L322
`_line_record_objects` 端点与 `layerId`、L606 / L612-613
`_via_records` `holeDiameter` 与 `centerX`/`centerY`。改前逐形态合成实测
（bool/缺失/None/非数字串/数字串/NaN/inf/溢出大整数）：

- `_inject_open_circuit` `startX`：
  - bool `True` / 数字串 `"5.5"` / NaN/inf（数值或字符串）：静默接受
  - 缺失：`KeyError 'startX'`
  - `None`：`TypeError: float() argument must be...`
  - `"abc"`：`ValueError: could not convert string to float`
  - `10**400`：`OverflowError: int too large to convert to float`
- `_line_record_objects` `startX`：
  - bool / 数字串 / NaN / inf：静默接受
  - 缺失 / `None` / `"abc"` / NaN / inf：被 `except` 静默 `continue` 跳过
  - `10**400`：`OverflowError` 未捕
- `_line_record_objects` `layerId`：
  - bool `True`：接受为层 1；数字串 `"5.5"`：接受为 5
  - 缺失 / `None` / `"abc"` / NaN 浮点：静默回退 `None`
  - 字符串 `"inf"` 或浮点 `inf`：`OverflowError: cannot convert float infinity to integer` 未捕
  - `10**400`：`OverflowError` 未捕
- `_via_records` `holeDiameter`：
  - bool / NaN / inf / 数字串：接受（`True`/NaN/inf 通过 `<=0` 门）
  - 缺失 / `None` / `"abc"`：静默回退 0.0 并跳过（无报错）
  - `10**400`：`OverflowError` 未捕
- `_via_records` `centerX`：
  - bool / 数字串 / NaN / inf：接受为坐标
  - 缺失：静默回退 0.0（`body.get("centerX", 0.0)`）
  - `None` / `"abc"`：被 `except` 静默 `continue` 跳过
  - `10**400`：`OverflowError` 未捕
- 正则组 `float()`（out of scope）：L826 PnP Mid X 匹配
  `[-+]?(?:\d+(?:\.\d*)?|\.\d+)`、L855-856 Gerber 坐标匹配
  `X([-+]?\d+)Y([-+]?\d+)`，均为解析器内部从已匹配数字串转浮点
  （超长数字串可静默得 inf），非 fixture body 直接字段，本轮未改。

## 2. 规则与实现

新增 `_finite_number(value, field)` / `_require_finite(body, field)`，
与 QS-QY `_board_finite_number` / `_line_endpoint_coordinate` 同口径：

- 合法：有限 JSON 数字（int/float，排除 bool）与可 `float()` 解析为有限
  数的数字字符串（数字字符串维持既有合法接受；`layerId` 仍以
  `int(float(...))` 取整，如 `"6.7"`→6）。
- 缺失 / `None` / bool / 容器 / 非数字串 / NaN / inf（含字符串形态
  `"NaN"`/`"inf"`/`"-inf"`）/ 溢出大整数（捕获 `OverflowError`）：
  一律抛带字段名的明确 `ValueError`，无静默回退、无静默跳过、不新增
  计数键（本模块无校验结果面）。
- 替换站点：
  - `_inject_open_circuit.endpoints` 四端点改 `_require_finite`；
  - `_line_record_objects` 端点与 `layerId` 改严格校验，删去 `try/except
    continue` 与 `layer=None` 回退；
  - `_via_records` `holeDiameter` 与 `centerX`/`centerY` 改严格校验，
    删去 0.0 回退与 `except continue`；`diameter <= 0` 的语义过滤保留。

## 3. 空 body 墓碑语义

- `_line_record_objects`：空 body 先于数值校验跳过（保留墓碑跳过），
  非空 body 畸形才报错；另 `not body.get("netName")` 既有非数值过滤保持。
- `_via_records`：新增 `not body` 早跳过，保留既有空 body 墓碑跳过
  （真实 PCB2 fixture 有 2 条空 body VIA、11 条空 body LINE，均不触校验）；
  非空 body 缺字段按畸形报 `ValueError`。
- `_inject_open_circuit`：目标 LINE 是必需记录，空 body 现报
  `ValueError` 命名 `startX`（原为 `KeyError`，仍属明确拒绝，不新增
  墓碑语义）。

## 4. 测试与零案例哈希

新增 4 个 pin 测试（`tests/test_inject.py` plain runner，11 → 15）：

- `test_qz_finite_number_accepts_only_finite_numbers`：合法 int/float/
  数字字符串接受，11 种畸形（bool/None/非数字串/NaN/inf 字符串与浮点/
  溢出大整数/容器）逐个带字段名 `ValueError`。
- `test_qz_line_record_numeric_inputs_reject_malformed`：合法字符串/数字
  + `layerId` 取整 + 空 body 墓碑跳过；5 字段 ×（缺失 + 11 种畸形）
  逐个报错并含字段名。
- `test_qz_via_record_numeric_inputs_reject_malformed`：合法 VIA、空 body
  墓碑、`holeDiameter<=0` 跳过；3 字段 ×（缺失 + 11 种畸形）逐个报错。
- `test_qz_open_circuit_endpoint_inputs_reject_malformed`：合法数字串
  端点通过；4 字段 ×（缺失 + 11 种畸形）及空 body 逐个报错。

plain runner 全绿（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`，无 pytest）：

- `tests/test_check1.py`：22 check1 tests passed
- `tests/test_check2.py`：49 check2 tests passed
- `tests/test_check3.py`：51 check3 tests passed
- `tests/test_check4.py`：43 check4 tests passed
- `tests/test_check4_coverage_audit.py`：rc=0
- `tests/test_report_html.py`：20 PASS，rc=0
- `tests/test_inject.py`：15 PASS，rc=0

零案例输出字节一致（`json.dumps(..., sort_keys=True, ensure_ascii=False)`，
改前改后同测）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 5. 下轮提案（RA）

优先修 Round QY caveat 留下的 `src/geotruth/report_html.py:183`
`int(float(parsed[-1]))`（LAYER head id 解析）：当前 `[10**400]` 抛
`OverflowError` 未捕、字符串 `"inf"` 亦未捕；按 QY 严格有限判定补捕获并
并入 LAYER 层号计数口径（窄改 + pin 测试 + 零案例哈希对账，两提交）。
