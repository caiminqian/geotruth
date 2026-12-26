# Round NS Report — pin_refs 形态扩钉至 20 案例与畸形参照计数披露

Date: 2026-12-27
Baseline HEAD: `b1ca1cc`
Commit: `b1011d0` (`fix(check2): pin pin_refs forms to 20 cases, count
malformed reference forms, strict boolean flags`) + 本报告提交
Scope: 队列 D（pin_refs 扩 12+）；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）未触碰。

## 1. 表征（展开前实测，不信摘要）

- `pin_refs.json` 实为 4 条、共 6 脚（KT-0603R 1=A/2=K、
  0603WAF1002T5E 1/2、Power-5V 1=Pin1、Ground-GND 1=Pin1）；
  ROADMAP「策展 2 条」已过期，本轮已修正。
- 语料内无更多可实证策展的符号型号：唯一原理图 fixture
  P1.esch2 只有上述符号（另 Drawing-Symbol_A4 图框），六层
  .epru 无原理图符号。故不编造 datasheet 条目凑 12 条，改为
  把参照表形态案例钉到 12+（本轮 20 个）。
- 未覆盖形态实测：字母数字编号 A1/A2、前导零 01/02 与 1/2
  不等价且静默不比对；多余/缺失参照脚静默；无型号、非 dict
  行、pins 非 dict、空 pins、bool/空功能脚静默丢弃；同型号
  重复后写静默覆盖；归一后编号重复（"1" 与 " 1 "）静默覆盖。
- 真 bug：`symmetric="false"` / `polarity_sensitive="false"`
  字符串 truthy，被 `bool()` 误启用（前者抑制功能不符判定，
  后者可误报极性）。

## 2. 改了什么

- `check2.py`：`symmetric`/`polarity_sensitive` 只认 JSON
  布尔 `true`。畸形/缺失形态只计数披露、不猜功能/几何：
  `coverage` 非零才带动态键 `reference_rows_rejected`、
  `reference_pins_dropped`（空编号/功能、归一重复覆盖）、
  `duplicate_reference_models`、`reference_pins_unmatched`
  （参照编号不在符号∪焊盘中）、
  `symbol_pins_without_reference`（有参照时符号编号不在
  参照表）。全零不带键，基线输出逐字节不变（既有精确
  coverage 断言未改而全过）。
- `tests/test_check2.py`：新增 4 测试钉 20 案例——归一形态
  5（大小写/空白/整数键/整数功能值/归一重复）、不交与
  部分形态 6（A1、01、多余脚、缺失脚、bool 脚、空功能）、
  畸形行 5+同型号重复、严格 bool 与 roles 形态 4；
  pin_refs 审计测试扩断言 4 条型号集合与总脚数 6。
- `docs/ROADMAP.md`：策展条数 2→4（6 脚）。

## 3. 测试计数（实测）

- check2：18 → 22 passed。
- check4：23 passed（未改，精确基线）。
- check4 coverage audit：70 passed（逐个调用 test_*）。
- golden：4 passed（reference_entries=4 不变）。

## 4. 下一轮 NT 提案

队列 E 变换矩阵续：或 check2 符号侧形态——重复 Pin Number
实例（网络符号共用 partId 时每实例挂 2 个 1=Pin1 脚的
现状表征）、Pin Number/Name 缺失 ATTR 的计数披露、
多单元符号 unit 分组评估；畸形只计数、动态键非零才出现、
基线逐字节不变。
