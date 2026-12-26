# Round NT Report — 变换矩阵扩钉与畸形变换输入计数披露

Date: 2026-12-27
Baseline HEAD: `816dd0e`
Commit: `f36d349` (`fix(check2): strict transform inputs, count
malformed rotation/mirror, extend transform matrix pins`) + 本报告提交
Scope: 队列 E（变换矩阵）；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志/BRIEF）
未触碰，只按名暂存本轮文件。

## 1. 表征（展开前实测，不信摘要）

- 已钉形态（`tests/test_transform_matrix.py` 原 5 测试）：
  rotation {0, 90, 180, 270, 45} x mirror {False, True} x 3 个
  非对称点，check1/check2/check4 三模块逐值一致；显式期望值
  5 例；不变量 3 条（镜像两次=恒等、360°=恒等、距离保持）。
  只有 rotation 0/180 非镜像有 Demo fixture 实测证据，
  mirror 与 90/270/45 为约定实现。
- 未钉形态：负角、分数角（45 以外）、超 360° 角、合成顺序
  的反序对照、原点退化/零平移。缩放/剪切无参数、不可表示
  （三处变换均为镜像+旋转+平移，无 scale/shear 入口）。
- 语料实测（tests/fixtures 全量扫描）：COMPONENT rotation
  仅 0/180、PIN rotation 0/90/180/270、PCB angle 全 0、
  isMirror 全为布尔 false；rotation=null 只出现在 ATTR
  （129 处，不参与变换）。故严格化不改变基线输出。
- 真 bug（解析层）：check2 此前 `bool(isMirror)` 使字符串
  `"false"` 误翻转；`float(rotation)` 静默接受字符串数字
  `"90"`，且 NaN/inf 直接进几何产生 NaN 坐标；bool 角
  `float(True)=1.0` 被当 1°。check1/extract 同类 `bool()`/
  `float()` 未改（见第 4 节 caveat），check3/check4 的
  `_float` 已拒非有限值但静默回退、`bool(isMirror)` 同病。

## 2. 改了什么

- `check2.py`：新增 `_transform_angle` / `_transform_mirror`。
  角只认有限 JSON 数字（int/float，非 bool），镜像只认 JSON
  布尔 `true`；`None` 视为未设不计数（ATTR null 先例）。
  畸形值不猜几何：计数披露并回退既有默认（角 0.0、非镜像）。
  应用于原理图 PIN/COMPONENT rotation、COMPONENT isMirror、
  PCB angle/isMirror 四处。`coverage` 非零才带动态键
  `malformed_rotation_inputs` / `malformed_mirror_inputs`，
  全零不带键，基线输出逐字节不变（既有精确断言未改而全过）。
- `tests/test_transform_matrix.py`：5 → 8 测试。新增负角/
  分数角/超 360° 角（-90/-45/-0.5/30/123.4/450/720.5）三模块
  一致+解析式对照、合成顺序钉死（先镜像后旋转 (93,-43) 与
  反序 (107,-37) 不同；镜像+180 等于只翻 y）、原点退化与
  零平移。
- `tests/test_check2.py`：22 → 24 测试。新增畸形变换输入
  两组：原理图侧 isMirror="false"、rotation="180"/NaN/inf/
  True 计数且回退默认、None 不计数、基线无动态键；PCB 侧
  angle="90"/isMirror="false" 计数，合法布尔 true 不计数。

## 3. 测试计数（实测）

- transform matrix：8 passed（原 5）。
- check2：24 passed（原 22）。
- check4：23 passed（未改，精确基线）。
- check4 coverage audit：70 passed（逐个调用 test_*）。
- golden：4 passed；check1：10 passed（均未改，基线不变佐证）。

## 4. Caveats 与下一轮 NU 提案

- Caveat：畸形角回退 0.0 是既有默认的保留（计数披露后不再
  静默），不是几何猜测的消除；是否改为剔除该器件待拍板。
- Caveat：check1/extract/check3/check4 的同类解析
  （`bool(isMirror)`、check1/extract 无 try 的 `float()` 对
  畸形 rotation 直接抛错）本轮未动，属下一小步候选。
- NU 提案（队列 E 续）：把严格变换输入推广到 check1/extract
  （抛错改计数/回退）与 check3/check4（`bool(isMirror)` 严格化
  + `_float` 回退计数），各模块输出 schema 零畸形逐字节不变、
  动态键非零才出现；或 NS 遗留的 check2 符号侧形态（重复
  Pin Number、Pin Number/Name 缺失 ATTR 计数披露）。
