# Round VL 报告（queue H step 187，实质面）

基线 `44ea6d9`（VK 报告），代码提交 `3ce8ab8`（8 文件，+684/−32）。
三面合成证明先行，真洞修 + pin；VK 交叉验证窄残留四项并入。

## 1. Description property 与 lib 符号描述/型号回退仲裁

合成证明（改前）：lib `Device:R` 声明 Value/Footprint/Datasheet/
Description，实例只声明 Reference；PCB 侧异封装异型号时 check2
只有 `NO_REFERENCE`，`FOOTPRINT_MISMATCH` 静默落空（原理图封装/
型号为 None）；lib 电源符号 Value `GND` 不传播，check1/check2
计 `kicad_sch_power_without_net_name: 1`；实例 Description 无
scan/check2 出口。

修复：实例非空 property 胜，缺失/空串的 Value/Footprint/
Datasheet/Description 回退 lib 符号默认（去首尾）；Reference
不回退（lib 侧是 `R`/`#PWR` 前缀模板，回退会造重复位号）。
lib property 畸形/重复与实例同 `_kicad_symbol_properties`
仲裁计数；重复 lib 符号首胜不重解析。Description 非空时动态
披露于 scan placements 与 check2 component summary。

改后：`FOOTPRINT_MISMATCH` 命中，型号/封装/datasheet/
description 取 lib 值，电源网名传播、without_net_name 计数
消失，实例 Description 胜 lib。pin：
`test_vl_description_lib_property_fallback_arbitration`。

## 2. zone priority × netclass diff_pair_gap 内联空白网名逐区披露

绑定本身改前已正确（`_net_name` 通用回退）；真洞在非
priority 消解的 zone-zone finding 披露：两填充区相距 0.3mm、
`diff_pair_gap 0.5`、priority 2/1 时 `SPACING_VIOLATION`
HARD detail 无 priority、无 diff_pair_gap、无逐区 netclass
unknown 归因；填充重叠 SHORT 同缺。

修复：独立披露遍（两端 primitive 均解析为 zone 时），不覆盖
既有键：`zone_priority_a/b`、非零时
`zone_netclass_unknown_count_a/b`、差分对端且 gap 为正时
`diff_pair_gap`。仅披露，severity/阈值/判定不变（填充重叠
priority 不降级，HARD 保持）。

pin：`test_vl_zone_priority_netclass_diff_pair_gap_inline_blank`。

## 3. anchor rect × gr_arc fill 扇区舌形 gap

几何 pin：anchor rect 10×6mil、扇区半径 15mil、四分之一圆
fill solid 宽 0：x/y 舌尖 gap 0.5、对角舌尖约 0.49948（采样
效应）、扇区内为负、扇区外象限 gap >9 无幻影、fill none
零宽只剩 anchor。

真洞两处：① 整圆扇区（start=end、mid 对径）三点行列式为零，
改前 primitive 解析成功但元素生成静默丢弃整块铜（顶层
`_arc_sample_points` 同病退化为同点弦）；② mid 与端点重合
方向不可判，改前静默丢弃零计数。

修复：① start=end 且 mid≠start 按整圆构造（圆心为 start/mid
中点，fill 为外半径圆盘、stroke 为采样环，弦高 ≤0.02mil、
最少 16 步、上限 8192）；② mid 与任一端点重合计
`custom_primitive_malformed_point_count` 并整 primitive
丢弃，不猜方向。pin：
`test_vl_annulus_custom_anchor_rect_gr_arc_sector_gap`。

## 4. VK 交叉验证窄残留四项

1. property 附属白名单加 `hide`（KiCad 7 `(hide yes)`/`(hide)`
   合法形态，改前计 malformed 3）。
2. 空串内联名 `(net 1 "")`/zone `net_name ""` 与空格形态同计
   unknown 归因声明网；net 0 空名规范形态不计。
3. 内联名与声明名冲突计数披露：`(net 1 "VCC")` 声明 GND 改前
   内联名静默胜零信号；现逐处计 unknown 归因实际网名，绑定
   口径不变（内联名胜）；zone net_name 冲突另入 netclass
   unknown 归因（与 zone unknown 两账非互斥）。
4. PCB property 非标量值计冲突不静默跳过：值缺失/列表形态、
   名非标量、额外裸标量 token 逐项计
   `footprint_property_conflict_count`；合法附属列表节点与
   空串未填值不计。

pin：`test_vl_vk_residual_hide_empty_inline_conflict_pcb_property`。

## 5. 测试与零案例对账

- 全套 20 脚本 rc=0（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，
  先 `rm -rf /tmp/gtverify`）：check1 51 / check2 64（+1）/
  check3 110（+1）/ check4 131 / kicad 68（+2），总函数
  632→636，README 计数已同步。coverage audit 通过。
- 零案例改前基线、改后同法同路径序列化 cmp 逐字一致：
  check1 56B（sha256 `1869b3b3663d6c04…`）、check2 659B
  （`000285f04893ffd2…`）、check3 374B（`70bada6118037af5…`）、
  check4 2016B（`2106fd3ae95481f2…`）；无
  malformed/unclosed/discarded 键。
- 结案门：`git archive 3ce8ab8` 解包等长路径（52 字符）复跑
  全套 20 脚本 rc=0，计数同上；临时树已清理。

## 6. VM 提案（实质面）

KiCad lib 符号 `ki_keywords`/alternate pin-function 回退仲裁
复核（合成证明先行）；zone priority × netclass
`diff_pair_width` 声明侧内联空白网名逐区披露复核；check3
anchor circle × 整圆 gr_arc stroke/fill 舌形 gap 复核。
