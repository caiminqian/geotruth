# Round NW Report — check3 严格变换输入（队列 E 收官）

Date: 2026-12-27
Baseline HEAD: `0a239a3`
Commit: `59a4edd` (`fix(check3): strict transform inputs, count
malformed rotation/mirror instead of guessing`) + 本报告提交。
Scope: 队列 E 续收官（check3 only）；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志/BRIEF）
未触碰，只按名暂存本轮文件。本轮由协调方手工接续完成
（opencode 静默退出、无编辑无提交）。

## 1. 表征（展开前实测）

- check3 此前无 `_transform_angle`/`_transform_mirror`、无
  stats 参数：`_load_elements` 对 PCB COMPONENT 用
  `_float(body.get("angle", body.get("rotation", 0)))` 静默
  接受 `"90"` 与 `True`（当 1°），
  `bool(body.get("isMirror", body.get("mirror", False)))` 使
  字符串 `"false"` 误翻转；计数无任何出口。
- 语料扫描（tests/fixtures 全部 2 个 .epcb2）：PCB COMPONENT
  仅 2 个，angle 全为 int 0，rotation/isMirror/mirror 字段
  全缺失。严格化不改变基线输出。
- 零畸形基线证据：改前 cli `check3(pcb_wired/PCB2.epcb2)`
  输出 `json.dumps(..., ensure_ascii=False, indent=2)`
  sha256 =
  `6ea6b64becb3d9bbe4e639db3d0daf73daa5c5662ecfce9fd5e2362933ff9033`
  （433 B，11 个顶层键）；改后逐字节相同（同 sha、同字节
  数、同键集，无动态键）。

## 2. 改了什么

- 钉死规则（与 NT/check2、NU/check1-extract、NV/check4
  逐字同口径）：角只认有限 JSON 数字（int/float，非 bool），
  镜像只认 JSON 布尔 `true`；`None` 视为未设不计数；畸形值
  不猜几何，计数披露并回退既有默认（角 0.0、非镜像）。
- 披露出口设计（check3 无 coverage dict，仿 NU 先例）：
  `load_elements(path, stats=None)` 与
  `check_spacing(..., stats=None)` 新增可选 stats out-param
  （旧调用签名兼容，含 `attach_dispositions` 位置不变）；
  cli `check3` 顶层动态键 `malformed_rotation_inputs` /
  `malformed_mirror_inputs`，非零才出现（复用 NU 的
  `_add_malformed_transform_keys`），零畸形 schema
  逐字节不变（§1 实证）。
- `check3.py`：新增 `_transform_angle`/`_transform_mirror`
  （沿用本仓跨模块复制惯例，与 check4 版逐字相同），应用于
  `_load_elements` 的 PCB COMPONENT angle/isMirror。回退链
  只对实际取用的值判定计数、不双计：angle 在场时 rotation
  不读（angle=None 亦停链、不计数），isMirror 在场时
  mirror 不读。
- cli 双加载防双计：cli `check3` 对同一文件加载两次
  （`load_elements` 取元素计数、`check_spacing` 取
  findings），stats 只传 `check_spacing` 一处，同一畸形值
  只计一份（测试钉死）。
- 至此队列 E 全部关闭：check1/extract（NU）、check2（NT）、
  check3（NW）、check4（NV）变换输入口径统一。

## 3. 测试计数（实测）

- check3：21 passed（`python3 tests/test_check3.py`，原 17，
  新增 4：畸形角/镜像计数不猜+合法变换对照、回退链只计
  实际取用值、bool/NaN/inf 角畸形、cli 动态键非零出现/
  零畸形缺席+双加载不双计）。
- check4：23 passed（`python3 tests/test_check4.py`，文件
  未改，精确基线）。
- check4 coverage audit：72 passed（逐个调用 test_*，
  无 pytest，与 NV 后基线一致）。
- 无回归佐证：report_html 19、golden 4（cli/check3 触及
  面），逐个调用 test_* 均 passed。

## 4. Caveats 与下一轮 NX 提案

- Caveat：畸形角回退 0.0 是既有默认的保留（计数披露后
  不再静默），不是几何猜测的消除；是否剔除该器件待拍板
  （与 NT/NU/NV 同 caveat）。
- Caveat：PAD 的 `padAngle` 仍走 `_float` 静默回退——它
  不是 COMPONENT 变换回退链的一部分，NT/NU/NV 均未纳入；
  是否扩到焊盘自身旋转计数，留待拍板（若扩，计数键须与
  器件变换分开，避免混口径）。
- Caveat：check3 的 x/y 仍走 `_float` 静默回退，畸形
  坐标不计数——不在变换输入范围内，未动（同 NV caveat）。
- NX 提案（队列 B）：异网 <4mil 250 条成簇台账。理由：
  队列 E 已收官，变换输入口径四检查统一；B 是现存最大
  残余桶（250 条），且 spacing_bands 已有 lt_4_mil 分带
  仪器，成簇台账可直接把「250 条」拆成可处置的簇（同
  器件/同网络对/同几何形态），为真板 HARD 消解排优先级；
  F（视频素材）不产判定证据，G（三方评审）更适合在 B
  产出新台账面后一并审，H（自由挖掘）无界、排在有界
  队列之后。
