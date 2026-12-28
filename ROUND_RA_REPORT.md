# Round RA 报告：LAYER head id 严格有限校验（队列 H step 72）

基线 `f10c120`（Round QZ 报告），代码+测试提交 `5e01e11`。
注：本轮 opencode 三次派工（ra/ra2/ra3）均静默死亡、无报告，协调方按
QT 先例手工收尾：核验既有未提交实现、清理测试两处丑陋表达式、独立
跑全套测试与零案例哈希后提交。

## 1. 改动站点与规则

站点：`src/geotruth/report_html.py` `collect_board` 的 LAYER head id
解析（原 L183 `int(float(parsed[-1]))`）。改前：head id JSON 列表末位
为溢出大整数（`[1` 后接 400 个 0）或字符串 `"inf"` 时抛
`OverflowError` 未捕；`[true]` 静默接受为层 1。

实现：改走既有 `_board_layer_id(parsed[-1])`（内部
`_board_finite_number`，与 QY 严格有限判定同口径）：

- 合法：有限 JSON 数字（int/float，排除 bool）与可 `float()` 解析为
  有限数的数字字符串，保持 `int(float())` 取整（如 `[4.9]`→4、
  `["5.5"]`→5、`[-3]`→-3）。
- 畸形：bool / null / 非数字串 / NaN / Infinity / `"inf"` / `"-inf"` /
  溢出大整数 / `1e999` / 空串 / 非法 JSON / 空列表 / 末位 null / 缺失
  id 键：一律拒绝、不抛错，回退 body `layerId`；body 亦无合法层号时
  跳过该层并并入既有计数键 `malformed_report_layer_id_inputs`
  （不新增键）。
- head 畸形但 body `layerId` 合法时回退 body、不计数（既有行为保持）。

## 2. 测试与零案例哈希

新增 1 个 pin 测试（`tests/test_report_html.py` plain runner，
20 → 21）：`test_ra_layer_head_id_strict_finite_and_counted`，覆盖
合法 4 形态、畸形 15 形态逐条计数、缺失 id、body 回退、
`build_report` 管线三畸形合并计数为 3 且不新增键。

plain runner 全绿（协调方独立实测，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`，无 pytest）：

- `tests/test_check1.py`：22 check1 tests passed
- `tests/test_check2.py`：49 check2 tests passed
- `tests/test_check3.py`：51 check3 tests passed
- `tests/test_check4.py`：43 check4 tests passed
- `tests/test_check4_coverage_audit.py`：rc=0
- `tests/test_report_html.py`：21 PASS，rc=0
- `tests/test_inject.py`：15 PASS，rc=0

零案例输出字节一致（`json.dumps(..., sort_keys=True,
ensure_ascii=False)`，与 ROUND_QZ_REPORT.md §4 逐字一致，
无 malformed 键）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 3. 下轮提案（RB）

`src/geotruth/check3.py:1179` 与 `src/geotruth/check4.py:925` 的
`_float(value, default)` 助手：`except (TypeError, ValueError)` 未捕
`OverflowError`（溢出大整数 `10**400` 直接抛错），且 bool 静默接受
为 1.0/0.0，与 QS-RA 严格有限口径不一致。RB 窄改：两处助手补捕
`OverflowError` 并拒绝 bool（回退 default，暂不新增计数键——调用方
众多，先 pin 行为再评估计数披露），加 pin 测试 + 零案例哈希对账，
两提交。附带核 `check3.py:525` 裸 `float(detail.get("clearance",
0.0))` 是否可达畸形输入，可达则一并改走 `_float`。
