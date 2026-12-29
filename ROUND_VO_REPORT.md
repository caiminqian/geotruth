# Round VO 报告（queue H step 190，实质面）

基线 `e824607`（VN 报告），代码提交 `f6220b9`（6 文件，
+339/−3）+ VN 交叉残留提交 `4f33b7d`（4 文件，+96/−50）。
三面合成证明先行，真洞修 + pin；VN 交叉验证窄残留四项并入。

## 1. KiCad 符号 Footprint 空值与 ki_locked 锁定仲裁

合成证明（改前）：lib 声明 `ki_locked` + `ki_fp_filters
"R_0603*"`，实例 Footprint 空白、lib Footprint 空、PCB 封装
名空——整段静默，仅 NO_REFERENCE，锁定一个空指派与过滤器
无目标可判均假绿；锁定下原理图 0805/PCB 0603 不一致
detail 无 ki_locked，与普通不一致不可区分。

修复：锁定（ki_locked）且原理图封装回退后仍空、或声明
ki_fp_filters 且两侧封装皆空，报 `FOOTPRINT_MISSING`
（detail 带两侧封装与锁定/过滤器声明；锁定分支 PCB 已落
封装而原理图指派空缺同报，落板封装无原理图依据——仅过
滤器声明且 PCB 已落封装时不报 MISSING，过滤器以 PCB 封
装为目标判定，VP 交叉残留收窄）；无锁定无过滤器
的普通未指派不猜不报。`FOOTPRINT_MISMATCH` detail 补
ki_locked（同 VN 过滤器项口径）。pin：
`test_vo_footprint_empty_ki_locked_arbitration`。

## 2. zone priority × netclass clearance 内联空白逐区披露

合成证明（改前）：HV/GND 两网 clearance 不对称（0.5/0.2
mm），HV zone 内联空白 `(net 1 " ")` 回退绑定后 zone-zone
间距 detail 只剩取大 threshold——netclass_clearance 最大值
仅 pad 共存或 priority 裁决时披露，哪侧声明抬高门槛、回
退绑定后规则是否生效逐区查无。

修复：zone-zone 项逐侧补 `clearance_a/b`（非零披露，同
via/diff_pair_width 口径；clearance 零为合法最小值、与未
声明同不带键），判定与 threshold 不变，干净形态 unknown
键不出现。pin：`test_vo_zone_priority_clearance_inline_blank`。

## 3. check3 anchor oval × gr_arc 非整圆扇区舌形 gap

合成复核：四分之一扇区 fill solid 对角舌尖 gap 0.5（采样
弦高误差 ≤0.02mil、只偏大），fill+描边宽 4 外包络半径+
半宽、fill none 环带内腔 gap 1.0 同口径；270° 大弧扇区
内舌尖照常、缺失象限只受锚点胶囊约束（gap 0.071 精确、
无扇区幻影铜）；半圆扇区平边侧锚点胶囊主导 gap 精确
0.5。几何 sound，pin 锁定（含文件解析 anchor oval + 非整
圆 gr_arc 零 unknown）。pin：
`test_vo_annulus_custom_anchor_oval_gr_arc_sector_gap`。

## 4. VN 交叉验证窄残留四项

1. color 校验显式长度守卫：此前 `len(sub) != 5` 与
   `components[3]` 靠 or 短路耦合防越界，重排条件即
   IndexError；现长度先判、合规才查分量，计数口径不变。
   pin：分量不足/过多各计一（VN check3 测试 stroke 段）。
2. check2 新增 import 续行缩进对齐：
   `_kicad_resolve_pin_alternates` 行多余缩进与同组对齐。
3. `oval_stadium_points` 提升模块级：此前嵌套于
   `to_check3_elements` 闭包不可直测；现模块级构造，
   shape oval 与 anchor oval 共用不变。pin：包络半宽/半
   高误差 ≤0.02mil（VO check3 测试）。
4. `*:名段` 过滤器模式口径明示：带冒号模式对封装全名
   匹配（名段无冒号不命中该模式），任意库前缀同名段通
   过、异名段不通过。pin：VO check2 测试两形态。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调 demo/production
fixture，`json.dumps(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，四文件 sha256 改前改后
相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner（先 `rm -rf /tmp/gtverify`，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）全绿：
check1 51 / check2 68 / check3 113 / check4 131 / kicad 71，
总测试函数 646（基线 643，+3）。提交版树门：`git archive
4f33b7d` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，验证
树已清理。README 测试数同步更新。未 push（协调方同步）。

## 6. VP 提案（实质面）

KiCad 符号 in_bom/on_board/exclude_from_sim 标志 property
仲裁披露 + zone priority 与 netclass track_width 内联空白
逐区披露复核 + check3 anchor oval 与 gr_circle fill none
环带舌形 gap 复核。
