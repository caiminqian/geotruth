# Round UC 报告（queue H step 152，实质面）

基线 `fc3c712`，代码提交 `a011059`。合成证明先行，三面真洞全部修 + pin。

## 1. Gerber %AM 轮廓图元退化/自交与 %AB bounds 组合复核

- 真洞一：退化轮廓（distinct 点 <3 或全共线）无铜面积，此前顶点照常入 bounds——与真图元混合时幻影撑大（合成坐实共线 ±5 + 2×1 矩形判 10×1）、%AB 模板引用时线形 bounds 入 flash bbox（[-1,0,1,0]）。现同 UB 无铜图元口径跳过不入 bounds：混合只取真图元判 2×1，单独出现整宏降级，%AB 模板整块 `unknown_aperture_shape`、bbox 只剩 flash 中心点。
- 真洞二：未闭合轮廓（首尾点不重合）此前照常按顶点判尺寸，外形语义不可靠。现整宏降级，混合形态同样降级不猜。
- 自交 bowtie 两叶有铜、包围盒精确（2×2），重复点、三角形轮廓照常判，%AB 模板引用 bowtie 宏照常展开，pin 锁定。

## 2. KiCad zone hatch/island_removal 未应用形态披露复核

- 真洞：zone 级 `(hatch style pitch)` 此前整段忽略（未知 style、畸形 pitch、重复声明全静默）；fill 子项 smoothing/island_removal_mode/island_area_min/radius 此前只认名字不验取值（smoothing 未知值、island_removal_mode 9、island_area_min 非数、radius 负值、子项重复全静默，合成坐实十形态 summary 全无计数）。
- 现 hatch 逐项计数 `zone_unknown_hatch_count`、fill 子项取值/重复计数入 `zone_unknown_fill_count`，均入 board 字段与 summary 动态键，判定口径不变（hatch 只影响编辑器显示、island/smoothing 不改 filled 实际铜判定）；合法形态（hatch edge/none、smoothing fillet/none、island_removal_mode 0/2、radius/island_area_min 正值）不计数，计数零时 summary schema 不变。

## 3. check3 环形圆与 POUR 舌形铜/洞环 margin 归因复核

- 真洞：环形圆 POUR margin 此前按圆心到铜边距减外半径——pour 洞环落钻孔内时圆心在洞内 margin 恒 None 假 HARD（合成坐实洞环距铜环内边 7.27 mil ≥ keepout 仍 HARD），anti-pad 实际只需铜环到铜边净距够 keepout。
- 现逐铜边段按段到圆心距离区间计净距：段全在孔内取内边距、全在外取外边距、穿铜环取负值（量级同 UB 口径只判符号）；铜环整体在铜区内才有 margin。洞环净距 7.27 降 WARN、0.20 维持 HARD、穿铜环负 margin HARD；无洞环外框余量口径不变（70），环形圆在 pour 外 margin None 不变。
- UA 旧 pin 同步更新：pour 洞环穿铜环 margin 由 None 改负值，等级 HARD 不变。

## 4. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 74→75 / check4 113→114 / kicad 31→32，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 109B `6c309feb0a93…`、check2 1342B `79bdd2891cc7…`、check3 387B `5259ab664213…`、check4 6881B `f0e7702de05c…`，无 malformed/unclosed/discarded 键。

## 5. UD 提案（实质面）

Gerber %AM 宏图元变量表达式退化（除零/溢出/自引用赋值）与 %AB bounds 组合复核 + KiCad zone 未知 outline/polygon 形态（多 polygon、未知子节点）披露复核 + check3 环形圆与 LINE 舌形铜包络 margin 归因复核，各补 pin；交叉验证窄残留追加。
