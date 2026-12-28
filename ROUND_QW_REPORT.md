# Round QW 报告：check1 PIN/COMPONENT 坐标畸形输入披露（队列 H step 68）

基线 `cdff1a4`（Round QV 报告），代码+测试提交 `8eab1be`。

## 1. 审计（合成证明，改前实测）

两站点均在 `src/geotruth/check1.py` `_load`：

1. PIN `x`/`y`（改前 L420）：
   `if "x" in b and "y" in b:` 后直接
   `(float(b["x"]), float(b["y"]))`，无 try。缺失 x/y 静默跳过；
   `None`/list 抛 `TypeError`、非数字串 `ValueError`、溢出大整数
   `10**400` 抛 `OverflowError`；`True` 静默接受为 `1.0`，
   `"nan"`/`"inf"` 静默接受为 NaN/inf 引脚模板几何。
2. COMPONENT `x`/`y`（改前 L453）：
   实例化 `x=float(b["x"]), y=float(b["y"])` 同款无守卫。
   缺失 x/y 静默跳过；`None`/list 抛 `TypeError`、非数字串
   `ValueError`、`10**400` 抛 `OverflowError`；bool/NaN/inf
   静默进放置几何。

合成记录逐形态实测（改前）：

- PIN / COMPONENT `x=None`、`x=[]`：`TypeError`
- `x="abc"`：`ValueError`
- `x=10**400`：`OverflowError`
- `x=True`：返回 `(1.0, 0.0)`、stats 为空
- `x="nan"` / `x="inf"`：返回 `(nan, 0.0)` / `(inf, 0.0)`、stats 为空

数字字符串（如 `"5"`、`"1.5"`）为既有合法接受行为，保持不计数。

## 2. 计数规则与 fallback

复用 check1 既有 QT helper `_line_endpoint_coordinate` 严格有限
判定（与 check2 QS/QU/QV 同口径）：有限 int/float（排除 bool）
与可 `float()` 为有限数的数字字符串合法、不计数；缺失/`None`/
bool/容器/非数字串/NaN/inf（含字符串形态）/溢出大整数整条记录
跳过并逐个计数一次：

- PIN：`malformed_check1_pin_coordinate_inputs`，逐记录计数；
  坐标门先于 `partId` 读取，畸形记录不消费 partId。
- COMPONENT：`malformed_check1_component_coordinate_inputs`，
  逐记录计数；坐标门先于 `partId`/head id 读取，畸形记录不消费
  这些字段与 rotation/mirror/designator/net_name，不入实例化列表。

空 body 为删除墓碑：两站点均跳过不计数（既有行为保持）。
动态键非零才经 `cli.check1` 的 `_add_malformed_transform_keys`
管线出现，零畸形不出现；`stats` 缺省不抛错，仍计 0/counted-skip。

既有门期望更新一处：`test_malformed_transform_inputs_counted_not_guessed`
的 `_mutate_components` 会给真实 fixture 里的空 COMPONENT 墓碑
补上非空 body（仍缺 x/y）；Round QW 起该记录按非空坐标畸形计
一次 `malformed_check1_component_coordinate_inputs`，rotation/
mirror 计数不变（与 QU「墓碑后获 body 计坐标」口径一致）。

## 3. 测试与零案例哈希

新增 pin 测试
`test_qw_pin_component_coordinate_inputs_counted_not_guessed`
（合法 int/float/数字字符串、空 body 墓碑两站点跳过不计数、
两站点各 19 种畸形形态、多条混合逐条计数、坐标门先于
partId/head id/transform、`cli.check1` 零畸形无动态键与非零
计数键），注册 plain runner，check1 20 → 21。

plain runner 全绿（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`,
`PYTHONPATH=src`）：test_check1 21 / test_check2 49 / test_check3 51
/ test_check4 43，coverage audit（test_check4_coverage_audit.py）
rc=0。

零畸形输出字节一致、无 malformed 键（`json.dumps(sort_keys=True,
ensure_ascii=False)`）：

- check1 demo 56 B
  `a98f66e6aee56c02ec3b4bd5a8f6efefbc658126013c352f6cab4eee4608128e`
- check2 demo 2159 B
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`
- check3 PCB2 369 B
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
- check_production 5233 B
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`

## 4. Caveats

- 坐标门顺序改为先于 partId/head id 读取：非空但缺 x/y 的
  PIN/COMPONENT 现在计入坐标畸形（此前静默跳过），与 QU
  对原理图侧同型记录的处置一致。
- 数字字符串坐标保持合法接受（QS/QT/QU/QV 一致）。
- 仅改 check1 PIN/COMPONENT 坐标站点；extract.py placements
  的同类站点留待 QX。

## 5. QX 提案（step 69）

`src/geotruth/extract.py:102` `placements` 的 COMPONENT
`float(b["x"])`/`float(b["y"])`（当前 `if "x" not in b or "y" not in b:
continue`，缺失静默跳过，其余形态崩溃/静默接受 bool/NaN/inf）：
镜像 QT/QW 严格有限判定与计数口径，坐标门先于 partId/
rotation/mirror 读取，空 body 墓碑跳过不计数，动态键非零才经
既有 stats/cli 管线出现，合法数字字符串保持接受；零案例四
哈希对账，pin 测试注册 plain runner，两提交。
