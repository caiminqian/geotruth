# Round QX 报告：extract placements 坐标畸形输入披露（队列 H step 69）

基线 `fdea331`（Round QW 报告），代码+测试提交 `12ca013`。
opencode 三次静默死亡后由协调方子代理手完。

## 1. 审计（合成证明，改前实测）

站点：`src/geotruth/extract.py` `placements()` COMPONENT
`float(b["x"])`/`float(b["y"])`（改前 L102 一带），此前
`if "x" not in b or "y" not in b: continue` 后无守卫强转。

合成记录逐形态实测（改前）：

- 缺失 x / 缺失 y / 空 body：静默跳过，stats 为空
- `x=None`、`x=[]`：`TypeError`
- `x="abc"`：`ValueError`
- `x=10**400`：`OverflowError`
- `x=True`：返回 `(1.0, 1.0)`、stats 为空
- `x="nan"` / `x="inf"`：返回 `(nan, 1.0)` / `(inf, 1.0)`、stats 为空
- `x="5", y="1.5"`：返回 `(5.0, 1.5)`（数字字符串既有合法接受）

## 2. 计数规则与 fallback

新增 extract 本地 helper `_placement_coordinate`，与 check1
QT/QW `_line_endpoint_coordinate` 同口径严格有限判定：有限
int/float（排除 bool）与可 `float()` 为有限数的数字字符串合法、
不计数；缺失/`None`/bool/容器/非数字串/NaN/inf（含字符串形态）/
溢出大整数整条记录跳过并逐记录计数一次
`malformed_placement_coordinate_inputs`（双坐标同时畸形也只计一次）。

- 坐标门先于 partId/rotation/mirror 读取：畸形记录不消费这些
  字段（不产生对应计数），不入放置表。
- 空 body 为删除墓碑：跳过不计数（既有行为保持）。
- 动态键非零才经 `cli.scan` 的 `_add_malformed_transform_keys`
  管线出现（白名单与 scan stats 零初始化各加一键），零畸形
  不出现；`stats` 缺省不抛错，仍整条跳过。
- `cli.check1` 走 `_load` 不读 placements，不出现该键。

既有门期望更新一处：`test_malformed_transform_inputs_counted_not_guessed`
的 `_mutate_components` 给空 COMPONENT 墓碑补非空 body（仍缺
x/y）后，placements 侧现计一次
`malformed_placement_coordinate_inputs`，rotation/mirror
计数不变（与 QW check1 侧口径一致）。

## 3. 测试与零案例哈希

新增 pin 测试
`test_qx_placement_coordinate_inputs_counted_not_guessed`
（合法 int/float/数字字符串、空 body 墓碑跳过不计数、15 种
畸形形态逐条计数且不消费 partId/rotation/mirror、多条混合
逐条计数、`cli.scan` 零畸形无动态键与非零计数键、check1
不受影响），注册 plain runner，check1 21 → 22。

plain runner 全绿（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
`PYTHONPATH=src`）：test_check1 22 / test_check2 49 / test_check3 51
/ test_check4 43，coverage audit（test_check4_coverage_audit.py）
rc=0。

零畸形输出字节一致、无 malformed 键（`json.dumps(sort_keys=True,
ensure_ascii=False)`，改前改后同测）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
- 附带 cli.scan demo 801 B
  `83f8fdd8ce6ac17312ff774edfa662df5c756fed1ad54c744d42b9154d865936`
  （改前改后一致）

## 4. Caveats

- 非空但缺 x/y 的 COMPONENT 现在计入坐标畸形（此前静默跳过），
  与 QU/QW 对同型记录的处置一致；空 body 墓碑仍不计数。
- 数字字符串坐标保持合法接受（QS/QT/QU/QV/QW 一致）。
- helper 在 extract 本地复制一份（与 check2 QS 自有 helper 同
  先例），避免 extract→check1 耦合；判定口径逐字一致。

## 5. QY 提案（step 70）

`src/geotruth/report_html.py` 三处 try 内 `float()` 站点
（L142 LAYER `int(float(body.get("layerId")))`、L151 LINE
`float(body.get("width"))`、L158 POLY `int(float(body.get("layerId")))`）：
现只捕 `TypeError/ValueError`，`10**400`/`"inf"` 层号抛
`OverflowError` 未捕；bool 静默接受（`layerId=True`→1、
`width=True`→1.0），`width="inf"` 经 `isfinite` 过滤但无披露，
畸形一律静默回退/跳过无计数。镜像严格有限判定与计数口径
（渲染层动态键经 report 管线出现与否须先审计 build_report
输出面，零案例 HTML/sample 字节对账），pin 测试注册 plain
runner，两提交。inject.py 的 `float(body[...])` 站点为注入
工具自有输入面，优先级次之。
