# Round UU 报告（queue H step 170，实质面）

基线 `2cd5692`，代码提交 `7262027`。合成证明先行，三面复核 + UT 交叉验证窄残留追加。

## 1. cli check2 PCB 侧 .kicad_pcb 按位号/焊盘号路由复核

- 合成证明：`check2 demo/P1.esch2 sht40-bare-accident.kicad_pcb` 此前 PCB 侧器件静默为零、matched=0、unmatched_pcb 空，只带 `malformed_record_lines=92` 披露——事故板 U1/C1/J1 全不可见，与 cli check3 US 前同类。
- 修复：check2 PCB 加载器按后缀走 kicad 直解建同一 `_PcbComponent`：逐 footprint 一器件（无焊盘/无位号亦入账，位号缺失不猜进 unmatched），焊盘按新增 `Pad.footprint_index` 归属实例（同位号多实例不并组，重复位号走既有 `DUPLICATE_DESIGNATOR`；同封装重复焊盘号保留两条，`DUPLICATE_PAD_NUMBER` 可检），焊盘号为 pad id（空号回退 None），网络为 pad net，型号为 footprint value（`fp_text value` / `property "Value"` 首个非空，封装名不冒充）。坐标 mm，local 为相对 footprint 原点。README 命令面与 cli usage 补 check2 的 .kicad_pcb 用法；UT 旧 pin（check2 malformed 披露）随口径更新注明。
- 实测：合成 R1/D1 板 matched=2、型号/焊盘号/网络逐项入账；事故板 U1/C1/J1 入 unmatched_pcb、无 malformed 键。

## 2. KiCad zone priority 降级与 filled 陈旧层/面积不一致组合仲裁复核

- 真洞在披露：stale/面积不一致只有板级计数，priority 降级 detail 无从归因裁决对象本身是否陈旧（filled 点落外框外时层集一致亦陈旧、面积比 <0.5/>1 不可见）。现 `to_check3_elements` 同步逐 zone 标记（`zone_stale_fill_flags` / `zone_fill_area_mismatch_flags`，与 zones 同序），priority detail 逐侧披露 `zone_stale_fill_a/b`、`zone_fill_area_mismatch_a/b` 真值，未标记不虚构键，只披露不改判，计数口径不变。
- 形态 pin：陈旧层+面积不一致同区双标记在场、另一侧无键；点落外框外 stale 标而面积不误标；一致形态双标记皆无。

## 3. check3 环形圆与 custom gr_rect/gr_circle 舌形 gap 取样边界复核

- 真洞：gr_rect 半宽外扩此前方角，角点距真铜圆 join 达 grow·(√2−1)——对角舌尖（矩形 43..60mil、描边宽 10mil）对环带外半径 30mil gap 低估约 2.07mil（23.74 对真 25.81），margin 归因误导。现四角按半径 grow 圆弧采样（弦高 ≤0.02mil、每角封顶 2048 步，同 roundrect 口径），退化线/点矩形成胶囊/圆盘；gr_circle 精确圆盘 pin（gap 3.0）；零宽 gr_rect 方框口径不变。filled/unfilled 不区分的保守包络口径不变。

## 4. UT 交叉验证窄残留

- `*.Cu` zone 无 filled 展开全部铜层建 POUR：探针证实既有口径已展开（F.Cu/B.Cu 双 POUR、未知层计数 0），pin 锁定。
- check4 `pad_id` 纳入位号/实例序号/层唯一化：此前 `pad:<封装名>:<焊盘号>`，同封装多实例同号焊盘尺寸核查去重键碰撞、后实例漏检。
- 位号双形态冲突计数披露：fp_text reference 与 property "Reference" 异值此前首个静默胜；现逐冲突声明计 `footprint_reference_conflict_count` 入 summary 动态键，首声明胜、同值重复不计。
- via drill=0 与缺失区分：显式 `(drill 0)` 入账 0.0、netclass via_drill 规则判违规、check4 孔径不回退外径；缺失 None 不猜不判、孔径回退外径口径不变。
- 类型回退绑 header_type↔层名：top 只绑 fcu、bottom 只绑 bcu，此前任一 KiCad 层名可借对方类型映射（B.Cu 标 top 时 TopLayer 头误映射到底层）。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 36、check2 60→61、check3 92→93、check4 131、kicad 49→50，含 coverage audit；测试函数 580→583，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 7262027` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UV 提案（实质面）

1. cli check1 原理图侧 KiCad .kicad_sch 路由可行性复核（合成证明先行，真洞修+pin，命令面收尾）。
2. KiCad zone priority 降级与 filled 岛重叠/自交组合仲裁复核。
3. check3 环形圆与 custom gr_arc 舌形 gap 取样边界复核。
