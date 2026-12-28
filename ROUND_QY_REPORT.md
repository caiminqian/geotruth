# Round QY 报告：report_html 板几何数值畸形输入披露（队列 H step 70）

基线 `6887f21`（Round QX 报告），代码+测试提交 `7134589`。

## 1. 审计（合成证明，改前实测）

站点：`src/geotruth/report_html.py` `collect_board()` 三处 try 内
`float()` 站点（改前 L142 LAYER `int(float(body.get("layerId")))`、
L151 LINE `float(body.get("width"))`、L158 POLY
`int(float(body.get("layerId")))`）。改前合成记录逐形态实测：

- LAYER `layerId=True`：接受为层 1（bool 静默接受），无计数
- LAYER `layerId="2.5"` / `"5"`：接受为 2 / 5（数字字符串既有合法接受）
- LAYER `layerId=10**400`：`OverflowError: int too large to convert to float` 未捕
- LAYER `layerId="inf"`：`OverflowError: cannot convert float infinity to integer` 未捕
- LAYER `layerId="abc"` / `None`：静默 `continue`，无计数
- LAYER 空 body：静默跳过；head id `[3]` 且空 body：仍生成层 `Layer 3`
- LINE `width=True`：接受为 1.0；`width="5"`：接受为 5.0
- LINE `width="inf"`：经 `isfinite` 静默过滤，无计数
- LINE `width=10**400`：`OverflowError` 未捕
- LINE `width="abc"` / `None` / 缺失：静默回退 0.0，无计数
- POLY `layerId=10**400` / `"inf"`：`OverflowError` 未捕
- POLY `layerId="abc"` / `None`：静默 `continue`，无计数
- POLY `layerId=True`：接受为 1（非 11，不形成板框）

## 2. 计数规则与 fallback

新增本地 helper `_board_finite_number` / `_board_layer_id`，与
check1/check2 QS-QX `_line_endpoint_coordinate` / `_placement_coordinate`
同口径严格有限判定：

- 有限 JSON int/float（排除 bool）与可 `float()` 为有限数的数字字符串
  合法接受、不计数（`int(float(...))` 取整口径保持：`4.9`→4、`"6.7"`→6）。
- 缺失/`None`/bool/容器/非数字串/NaN/inf（含字符串形态 `"nan"`/`"inf"`/
  `"-inf"`）/溢出大整数（捕获 `OverflowError`）一律判畸形：
  - LAYER body `layerId` 畸形：跳过该层（不入 `layer_names`/`copper_ids`），
    逐记录计一次 `malformed_report_layer_id_inputs`；
  - POLY body `layerId` 畸形：整条跳过（不读 path），逐记录计一次
    `malformed_report_layer_id_inputs`；
  - LINE body `width` 畸形：回退 0.0（不入 `line_widths`），逐记录计一次
    `malformed_report_line_width_inputs`。
- 空 body 墓碑（LAYER/LINE/POLY）：整条跳过、不计数（既有行为保持）。
- 非空 body 但缺失 `layerId`/`width`：计入畸形（与 QX 非空 COMPONENT
  缺失 x/y 计入畸形一致）。
- 两键只在 `stats` 非 None 时动态递增；零畸形 `stats` 为空 dict。

## 3. 管线接线

- `collect_board(path, elements=None, stats=None)` 新增可选 `stats` 参数，
  缺省不传不抛错、返回结构不变（`test_collect_board_outline_and_widths`
  逐键精确断言保持通过）。
- `build_report()` 构造 `board_stats = {}` 传入 `collect_board`，随后
  `result.update(board_stats)`：动态键仅在非零时出现于结果 JSON，
  零畸形结果与改前逐字节一致；`cli.report` 摘要结构不变。
- 空 body 墓碑判定在 LAYER/LINE/POLY 分支前统一执行（不影响 DOCHEAD/
  CANVAS）；LAYER 空 body 即使 head id 合法也不再生成层名（墓碑口径
  统一，见 caveats）。

## 4. 测试与零案例哈希

新增 pin 测试 `test_qy_board_numeric_inputs_counted_not_guessed`
（`tests/test_report_html.py`，该文件 plain runner 自动注册
`test_*`）：合法 int/float/数字字符串（LAYER/POLY/LINE）、空 body 三种
墓碑跳过不计数、LAYER/POLY 11 种畸形 layerId 逐条计数、缺失 layerId
计数、LINE 11 种畸形 width 逐条计数与缺失 width 计数、多条混合逐条计数、
`stats` 缺省不抛错、`build_report` 零畸形无动态键与非零带计数键。
`test_report_html.py` plain runner 19 → 20 PASS，rc=0。

plain runner 全绿（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`，无 pytest）：

- `tests/test_check1.py`：22 check1 tests passed
- `tests/test_check2.py`：49 check2 tests passed
- `tests/test_check3.py`：51 check3 tests passed
- `tests/test_check4.py`：43 check4 tests passed
- `tests/test_check4_coverage_audit.py`：rc=0
- `tests/test_report_html.py`：20 PASS，rc=0

零畸形输出字节一致、无 malformed 键（`json.dumps(sort_keys=True,
ensure_ascii=False)` / UTF-8 HTML，改前改后同测）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
- 附带 `build_report` PCB2 结果 JSON 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  与 HTML 11066 B
  `f543ebed8f7bd8c095358d387d7e8d04b5f4b121e8fc662d3cbcaf98008df8a1`
  （改前改后一致；本次新建的测量）
- 附带 sixlayer `build_report` 结果 JSON 95832 B
  `6f2111bbe7e1b7608940ce2c94d74c9d7c7d2b1a0f557d7b7d5aa6fb8045a20a`
  （改前改后一致）；HTML 132239 B
  `ae00d7577d1cb36d55fcb05f0a313561da7eb649e91f8617c50ce56a0d2a78e5`
  （改后测得）

## 5. Caveats

- 非空 body 缺 `layerId`/`width` 现计入畸形（此前静默跳过/回退 0），
  与 QX 对同型记录的处置一致；空 body 墓碑仍不计数。
- 数字字符串保持合法接受（QS/QT/QU/QV/QW/QX 一致）；`int(float())`
  截断取整口径保持，未改为严格整数值校验。
- 空 body LAYER 即使 head id 可解析出层号现也按墓碑跳过（原会生成
  `Layer N` 层名）；真实 fixture 零案例哈希未变。
- LAYER head id `[10**400]` 的 L137 `int(float(parsed[-1]))` 仍只捕
  `(JSONDecodeError, TypeError, ValueError)`、未捕 `OverflowError`：
  不在 QX 提案点名的三处 try-block 站点内，留作后续候选。
- `collect_board` 返回键集合保持逐键不变（动态键只进 `stats` /
  `build_report` 结果），未破坏既有精确断言的公共结构。

## 6. QZ 提案（step 71）

`src/geotruth/inject.py` 注入工具自有输入面的 `float(body[...])` 站点
（L201-202 LINE 端点、L314-315 端点、L322 `int(float(layer))`、
L606 PAD/VIA `diameter`、L612-613 `centerX/centerY`，以及后续同类）：
优先逐点核对 malformed 形态（bool/缺失/None/非数字串/NaN/inf/溢出大整数）
现行为（是否 `KeyError`/`TypeError`/`ValueError`/`OverflowError` 或静默
接受），再按 QS-QX 严格有限判定统一拒绝（工具输入面：以明确 `ValueError`
带字段名报错而非静默回退；若需计数披露则另建参数校验结果键），pin 测试
注册 `tests/test_inject.py` plain runner，两提交。若 QZ 需数据管线优先，
次选 report_html L137 LAYER head id 解析处补 `OverflowError` 并并入
LAYER 层号计数口径。
