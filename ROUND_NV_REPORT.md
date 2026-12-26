# Round NV Report — check4 严格变换输入

Date: 2026-12-27
Baseline HEAD: `63a0e50`
Commit: `38bef97` (`fix(check4): strict transform inputs, count
malformed rotation/mirror in coverage instead of guessing`)
+ 本报告提交。Scope: 队列 E 续（check4 only，check3 留 NW）；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md
及 untracked 日志/BRIEF）未触碰，只按名暂存本轮文件。

## 1. 表征（展开前实测）

- 纠正 NV2 日志探索的说法：check4 此前**没有**
  `_transform_angle`/`_transform_mirror`，也没有 stats 参数
  （那是 check2 的 `_load_pcb_components`）。check4 的
  `load_pcb` 对 PCB COMPONENT 用宽松解析：
  `_float(body.get("angle", body.get("rotation", 0)))` 静默
  接受 `"90"` 与 `True`（当 1°），
  `bool(body.get("isMirror", body.get("mirror", False)))` 使
  字符串 `"false"` 误翻转；计数无任何出口进 coverage。
- 语料扫描（tests/fixtures 3 文件）：PCB COMPONENT 仅 2 个，
  angle 全为 int 0，rotation/isMirror/mirror 字段全缺失。
  严格化不改变基线输出。
- 零畸形基线证据：改前
  `check_production(fixtures/production, pcb_wired/PCB2.epcb2)`
  输出 `json.dumps(..., sort_keys=True)` sha256 =
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （5233 B）；改后逐字节相同（同 sha、同字节数），coverage
  键集不变（7 键，无动态键）。

## 2. 改了什么

- 钉死规则（与 NT/check2、NU/check1-extract 逐字同口径）：
  角只认有限 JSON 数字（int/float，非 bool），镜像只认 JSON
  布尔 `true`；`None` 视为未设不计数；畸形值不猜几何，
  计数披露并回退既有默认（角 0.0、非镜像）。
- `check4.py`：新增 `_transform_angle`/`_transform_mirror`
  （沿用本仓跨模块复制惯例），应用于 `load_pcb` 的 PCB
  COMPONENT angle/isMirror。回退链只对实际取用的值判定
  计数、不双计：angle 在场时 rotation 不读（angle=None
  亦然），isMirror 在场时 mirror 不读；既有链语义不变。
  计数存 `PcbModel.malformed_rotation_inputs` /
  `malformed_mirror_inputs`（沿 pour_uncovered_count 先例，
  默认 0）。
- 披露出口：`_coverage` 新增两计数参数，非零才带动态键
  `malformed_rotation_inputs` / `malformed_mirror_inputs`
  （int，与 NT/NU 同名同型）。不并入
  `gerber_unreconciled_primitives` 文案——那是 Gerber 图元
  口径，此为源工程输入问题；coverage 已有数值键
  tolerance_mm，int 计数键不破例。零畸形 schema 逐字节
  不变（见第 1 节 sha）。
- `tests/test_check4_coverage_audit.py`：70 → 72 测试。
  新增合成 PCB 六形态（畸形主字段、None 未设+回退不读、
  回退字段畸形、合法 90/true、bool 角、合法主字段遮蔽
  畸形回退）计数 3/2 与回退值断言，及 coverage 动态键
  非零出现/零畸形缺席。`tests/test_check4.py` 未改。

## 3. 测试计数（实测）

- check4：23 passed（`python3 tests/test_check4.py`，
  文件未改，精确基线）。
- check4 coverage audit：72 passed（原 70，逐个调用
  test_*，无 pytest）。
- 无回归佐证：check1 12、check2 24、transform matrix 8，
  均 passed。

## 4. Caveats 与下一轮 NW 提案

- Caveat：畸形角回退 0.0 是既有默认的保留（计数披露后
  不再静默），不是几何猜测的消除；是否剔除该器件待拍板
  （与 NT/NU 同 caveat）。
- Caveat：计数在解析层进行，无 Designator 而被模型丢弃
  的 COMPONENT 的畸形变换输入同样计数（与 NT/NU 解析层
  计数口径一致；披露的是输入畸形，不是几何影响）。
- Caveat：check4 的 x/y 仍走 `_float` 静默回退，畸形
  坐标不计数——不在变换输入范围内，未动。
- NW 提案（队列 E 续收尾）：check3 严格变换输入。check3
  无 coverage 出口（findings 列表 + cli 汇总），须先设计
  披露出口：`load_elements`/`check_spacing` 计数出参 +
  cli check3 顶层动态键（仿 NU 的 cli 做法），零畸形
  输出逐字节不变；angle→rotation、isMirror→mirror 回退
  链同样只计实际取用值、不双计。
