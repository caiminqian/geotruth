# Round TY 报告（queue H step 148，实质面）

基线 `da92560`，代码提交 `8d1b768`。合成证明先行，三面真洞 + TX 交叉验证窄残留两项，全部修 + pin。

## 1. Gerber %SR 边界 pad/via stroke 跨界展开复核

- 跨界 draw 段 TX 已不展开，但 stroke 被 SR 边界 flush 切分后块内部分端点/via 点此前仍展开成幻影实例（跨入、跨出、D02 在块内 D01 在块外三形态均坐实，可假绿匹配源焊盘/过孔）。
- 现跨入子段标记 pad_strokes/via_points 下标闭块过滤展开；块内子段跨出（闭块后首操作 D01 续画）撤回其已展开端点/via 点并回减展开计数；连续边界（闭块紧接开块）保留边界点仍按跨界判。D02 子段独立：跨入子段后的完整子段 via 点照常展开，两完整子段第二段跨出只撤第二段。基础点照常入账，未展开缺口由既有 `step_repeat_unexpanded_draws` 披露；完整块内 stroke、D03 flash 照常展开，单实例基础集即全集不计数，全部 pin。

## 2. KiCad zone filled 岛与 keepout/异网 zone 优先级重叠判定复核

- copperpour keepout 内 filled 实际铜皮报 `KEEPOUT_VIOLATION`，限制项不含 copperpour 时不报，pin 锁定既有口径。
- 真洞：优先级降级此前不分方向——低优先级 FILL 实际铜皮落入高优先级外框（陈旧填充实体铜）同样降 WARN 假绿。现降级只许被切的是低优先级外框意图：低 FILL 对高 POUR 的 SHORT 与近距 SPACING 维持 HARD；高 FILL 对低 POUR、双 POUR 仍 WARN `zone-priority-resolved`，同优先级与 filled-filled 口径不变。

## 3. check3 相交环 POUR margin 多环归因与并集/XOR 口径边界复核

- 真洞一：Polygon 元素 containment margin 此前只取顶点到铜边距离——元素边跨 POUR 凹口/洞环、或整洞环被元素包住时顶点余量仍大，假降 WARN。现铜边顶点严格落元素内判未完整包住（margin None），余量按元素边到铜边段距计（跨界段距 0 维持 HARD）；完整包住对照 margin 口径不变仍 WARN。
- 真洞二：同记录相交多环并集铜下，异网元素完整包住于一环且余量达 keepout 时，另一环内部边余量不足/切穿元素报 HARD 并在去重中压过 WARN——内部边归因假报。现同记录 SHORT 对中 `pour-clearance-assumed` WARN 优先于 HARD；异记录同几何各报不变，SPACING 去重口径不变，落并集外缘仍 HARD。

## 4. TX 交叉验证窄残留

- 共享 zone id 限于重叠岛组：重叠岛并查集连通共享 `zone:<序号>:<组首环序号>`，分离岛保留环序号归因，同走线贯穿两分离岛各报一条 HARD（此前全环共享 id 只报一条）；重叠岛组仍只报一条，单环/POUR 外框 id 口径不变。
- 同外环异洞岛重叠检测补洞边采样：岛重叠采样含洞环顶点+边中点，同外环异洞、实心对带洞此前外环采样全落对方边界漏检，现计 `zone_fill_island_overlap_count`；同洞重复岛去重不计。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 70→71 / check4 109→110 / kicad 27→28，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. TZ 提案（实质面）

Gerber %SR 边界 region/pad stroke 与 %AB 模板 bounds 跨界组合复核 + KiCad zone filled 岛组与 keepout 多层/通配归因复核 + check3 POUR margin 弧边/圆元素多环归因复核，各补 pin；交叉验证窄残留追加。
