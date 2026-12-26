# Round NU Report — check1/extract 严格变换输入

Date: 2026-12-27
Baseline HEAD: `e4e0870`
Commit: `1588e93` (`fix(check1/extract): strict transform inputs,
count malformed rotation/mirror instead of throwing or guessing`)
+ 本报告提交。Scope: 队列 E 续（NT 提案前半）；no push。既有
未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked
日志/BRIEF）未触碰，只按名暂存本轮文件。

## 1. 表征（展开前实测）

- 语料扫描（tests/fixtures 全量，41 个 COMPONENT / 3 文件）：
  原理图侧 rotation 仅 int 0（4）/180（1）、isMirror 仅布尔
  false（5）；其余 36 个为 PCB COMPONENT（用 angle、无
  rotation/isMirror 字段）。严格化不改变基线输出。
- 真 bug（解析层，与 NT 的 check2 同病且更重）：check1/extract
  此前无 try 的 `float(rotation)` 对 `"abc"` 抛 ValueError、
  对 `None` 抛 TypeError（整轮崩），对 `"90"`/`True` 静默接受
  （bool 角当 1°），NaN/inf 直接进几何；`bool(isMirror)` 使
  字符串 `"false"` 误翻转。
- 范围裁决：check3/check4 同轮做过大——check3 无 coverage
  出口（findings 列表 + cli 汇总），check4 须把计数穿过其
  加载管线进 coverage 且精确基线不可动；本轮只做
  check1/extract，check3/check4 留 NV（见第 4 节）。

## 2. 改了什么

- 钉死规则（与 NT/check2 逐字同口径）：角只认有限 JSON 数字
  （int/float，非 bool），镜像只认 JSON 布尔 `true`；`None`
  视为未设不计数；畸形值不猜几何，计数披露并回退既有默认
  （角 0.0、非镜像）。
- `check1.py` / `extract.py`：各加 `_transform_angle` /
  `_transform_mirror`（沿用本仓 `_transform`/`_float` 的
  跨模块复制惯例），应用于 COMPONENT rotation/isMirror。
  `check_connectivity(path, stats=None)`、
  `placements(path, stats=None)` 新增可选计数出参，旧调用
  签名兼容。
- `cli.py`：scan/check1 输出零畸形逐字节不变（无新键）；
  非零才带顶层动态键 `malformed_rotation_inputs` /
  `malformed_mirror_inputs`（两模块均无 coverage dict，
  故用顶层动态键而非新造 coverage）。
- `tests/test_check1.py`：10 → 12 测试。新增畸形五形态
  （"180"/"abc"/True/NaN/inf + isMirror="false"）计数与回退、
  None 不计数不抛错、合法 true 真镜像不计数；cli 基线键集
  精确断言 + 非零动态键。

## 3. 测试计数（实测）

- check1：12 passed（原 10，`python3 tests/test_check1.py`）。
- check4：23 passed（未改，`python3 tests/test_check4.py`，
  精确基线）；check4 coverage audit：70 passed（逐个调用
  test_*，无 pytest）。
- 未改基线佐证：demo fixture 2、golden 4、transform
  matrix 8、check2 24，均 passed。

## 4. Caveats 与下一轮 NV 提案

- Caveat：畸形角回退 0.0 是既有默认的保留（计数披露后不再
  静默/抛错），不是几何猜测的消除；是否剔除该器件待拍板
  （与 NT 同 caveat）。
- Caveat：check1/extract 的 x/y 仍是无 try 的 `float()`，
  畸形坐标仍抛错——不在变换输入范围内，未动。
- NV 提案（队列 E 续后半）：check3/check4 严格变换输入。
  check3：`_float(body.get("angle", body.get("rotation", 0)))`
  静默回退改计数（须设计披露出口：load_elements/
  check_spacing 签名与 cli check3 顶层动态键，零畸形不变）；
  check4：同口径 angle + `bool(isMirror)` 严格化，计数进
  coverage 动态键（非零才出现，23 精确基线与 70 audit
  须未改全过）。注意两模块 angle 缺失时回退读 rotation
  字段，畸形判定须只对实际取用的值计数、不双计。
