# Round NF Report — check4 光圈尺寸与源焊盘尺寸对账

Date: 2026-12-26
Baseline HEAD: `04e923e`
Commit: `cbb84cc` (`fix(check4): compare gerber aperture size with source pad size`)
+ 本报告提交
Scope: NE §3。`src/` 改动仅限 `src/geotruth/check4.py`；no push。
既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked
日志/brief）未触碰、未提交。

## 1. 改了什么

最小可辩护行为，不猜测：

- 解析 `%ADD%` 标准光圈参数：R 取宽 X 高、C 取直径（按
  (直径, 直径)），其后孔径参数忽略，inch 单位换算 mm。
  pad stroke/flash 端点在容差内唯一匹配到源焊盘时，按排序后
  (宽, 高) 对与 `PadSource.width_mm/height_mm` 逐维比较
  （旋转/镜像轴向互换不算超差），任一维超差报新 finding
  `GERBER_PAD_SIZE_MISMATCH`（detail 含光圈号/形状/原始参数、
  光圈与源尺寸、排序差、容差、端点）。
- 降级计数披露、不报 finding：宏光圈 `%AM%`、O/P 等其他形状、
  光圈未定义/参数不可解析、端点匹配歧义（容差内多个源焊盘）、
  源焊盘宽高未知（<=0，异形焊盘无可靠宽高）。计数进
  `pad_comparison.pad_size_uncovered_count`（附 reasons 分项），
  并动态进 `not_covered`/`coverage`。无匹配端点已由
  `GERBER_PAD_EXTRA` 披露，不重复计数；outline stroke 不参与
  尺寸比较（已计 `outline_strokes_uncovered`）。同一焊盘+
  光圈只判一次（去重）。
- 零超差且零未覆盖时输出 schema 与基线逐字一致：summary 的
  `gerber_pad_size_mismatch` 键、pad_comparison 计数键、
  coverage/not_covered 动态文案均只在非零时出现。实测基线包
  `check_production` 全量 JSON 与改动前快照逐字相同。

## 2. 测试

- 审计用例翻转：`test_aperture_size_change_produces_no_finding`
  改为 `test_aperture_size_change_produces_finding`（D10
  0.8x0.8 改 8x8，D1 两焊盘各报 1 条 mismatch，detail 钉住）。
- 新增钉住：`test_aperture_size_within_tolerance_and_axis_swap_
  no_finding`（容差内 0.805x0.795 不报、R1 非方光圈宽高互换
  不报、零计数不加键）、`test_macro_and_unknown_aperture_size_
  uncovered_counted`（宏与 O 形状各 uncovered=2、动态披露）、
  `test_circle_aperture_diameter_vs_square_pad`（C,0.8 对方
  焊盘不报、C,1.6 报 2 条、C,0.86401 对 R1 非方焊盘报 2 条）。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线
  未改）；覆盖审计逐个调用 `test_*` 21/21 全过。无回归。

## 3. 下一轮 NG 建议

Gerber 过孔点与源过孔中心对账（审计用例
`test_deleted_tracks_and_moved_via_produce_no_finding` 的 via
一半）：源侧 VIA 中心已在 `load_pcb` 加载（现只进 holes 与
钻孔对账），Gerber `via_points` 已解析但只计数。按铜皮层把
via flash 点与源过孔/带孔焊盘中心在容差内双向匹配，超差报
`GERBER_VIA_MISSING`/`GERBER_VIA_EXTRA`，零差时 schema 不变；
注意底层只有 Via 区块、源过孔层归属须先核实再定映射，不猜。
走线对账需源侧 track 几何加载（当前未加载），工作量大，
其后单独立项；pour region 几何同理排后。
