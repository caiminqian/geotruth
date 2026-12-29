# Round TX 报告（queue H step 147，实质面）

基线 `ce9a8a0`，代码提交 `3860b01`。合成证明先行，三面真洞 + TW 交叉验证窄残留三项，全部修 + pin。

## 1. Gerber %AB 模板内 %SR × G36/G37 跨界 bounds 降级复核

- region 跨界四形态（G36 在块外 G37 在块内、反之、横跨整块、嵌套 G36 放弃）模板 bounds 一律降级 `unknown_aperture_shape` 不猜实例几何，完全块内照常展开（30×10，TW pin 不变），单实例跨界基础几何即全集照常判（10×10），全部 pin 锁定。
- 真洞：跨 SR 边界 draw 段（D02 在块外、D01 在块内或反之）此前随边界重置 modal 点整段静默消失——主层走线对账无段无披露，模板无几何整块降级。现与跨界 region 同口径：边界后首个 D01/modal 操作恢复边界另一侧 modal 点，基础段照常记录、实例不展开，已展开块（实例 >1）逐段计动态键 `step_repeat_unexpanded_draws`；模板 bounds 见未展开降级，单实例照常判（11×11）。区段切换断开恢复，region/clear/D02/D03 首操作不恢复。

## 2. KiCad filled 岛间重叠/自交环面积与判定复核

- 同 zone 同层 filled 岛部分重叠此前零披露：异网焊盘落重叠区逐岛各报一条重复 HARD，面积比双计重叠区可掩盖 mismatch。现逐对计 `zone_fill_island_overlap_count`（边严格交叉或顶点/边中点严格落对方铜区；贴边、共顶点、岛落洞内不计），同 zone 各环共享 primitive_id `zone:<序号>` 使 scan 同记录去重只留最强一条（层标识在去重键内，跨层不误吞；connect_pads 的 pour_id 解析同步适配两段形态）。
- 重复 filled 岛跨条目去重（此前只去单条内重复子环）：面积不再双计——重复岛面积比由双计 0.5 掩盖恢复真实 0.25 计 mismatch；TW 旧 pin（重复岛面积和超 outline 计一）随口径更新为去重后不计。
- 自交 bowtie filled 环计 `zone_fill_self_intersecting_count`，鞋带面积不可靠由面积比 mismatch 披露，奇偶判定不变（叶内焊盘报 HARD、腰外不报，pin）。

## 3. check3 相交环并集口径与洞环跨界 finding 归因复核

- 异网元素落一环内（SHORT）又近另一相交环边（SPACING）此前两条并存重复归因。现同记录同异网元素跨 kind 去重，按 (level, kind) 强弱只留一条，SHORT 不被 SPACING 吞、HARD 不被 WARN 吞。
- 洞环跨外环边界：环外部分按并集铜判（TW 相交披露 `intersecting_polygon_ring_inputs` 口径不变），finding 只报一条 SHORT 不叠加 SPACING，pin 锁定。

## 4. TW 交叉验证窄残留

- 披露计数接 cli 输出：`summarize_board`（模块 cli summary 同源）非零动态入键——`zone_fill_area_mismatch_count` 连带 `stale_zone_fill_count`/`malformed_zone_priority_count` 同口径核，并含本轮岛重叠/自交及 zone_rule_conflict/padstack 未识别计数；全零 schema 不变。stale/面积类计数先触发 `to_check3_elements` 再读。
- 面积比阈值对称容差：上界此前带 1e-9、下界裸比，现两界同加 1e-9（比值 0.5−5e-10 与 1+5e-10 均不计、0.499 计，pin）。
- 模板 SR clear 操作展开复核 pin：clear flash/draw 在 SR 内或块外均使模板 bounds 降级不猜挖空几何，dark 对照照常展开（22×2）；主层 SR 内 clear 计 `step_repeat_unexpanded_clear_primitives` 披露。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 69→70 / check4 108→109 / kicad 26→27，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 109B `6c309feb0a93…`、check2 1342B `79bdd2891cc7…`、check3 387B `5259ab664213…`、check4 6881B `f0e7702de05c…`，无 malformed/unclosed/discarded 键。

## 6. TY 提案（实质面）

Gerber %SR 边界 pad/via stroke 跨界展开复核 + KiCad zone filled 岛与 keepout/异网 zone 优先级重叠判定复核 + check3 相交环 POUR margin 多环归因与并集/XOR 口径边界复核，各补 pin；交叉验证窄残留追加。
