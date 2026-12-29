# Round VM 报告（queue H step 188，实质面）

基线 `da959c3`（VL 报告），代码提交 `247b650`（9 文件，+593/−99）。
三面合成证明先行，真洞修 + pin；VL 交叉验证窄残留四项并入。

## 1. KiCad lib 符号 ki_keywords / alternate pin-function 回退仲裁

合成证明（改前）：lib `MCU:X` 声明 `ki_keywords "mcu gpio adc"`，
pin 1 基础名 `GPIO1` 带 `(alternate "ADC1" input line)` /
`(alternate "PWM1" output line)`，实例以
`(pin "1" (uuid "u1") (alternate "ADC1"))` 选定 ADC1。改前
scan placement 无 ki_keywords 出口；check2 summary 引脚名恒
`GPIO1`，参照期望 ADC1 时误报 `PIN_FUNCTION_MISMATCH`
（symbol `GPIO1` vs reference `ADC1`）——alternate 选择整段
静默忽略。

修复：`ki_keywords` 入已知保留 property 名（空白/大小写异写
归一计数同既有五名），实例非空胜、空/缺失回退 lib 默认，
非空时动态披露于 scan placements 与 check2 component summary。
lib pin alternate 与实例 pin 选择共享解析（check1/check2/scan
同账）：合法选择（在所选 unit/style 的 lib alternate 表内）
替代基础名入 check2 功能对账；lib alternate 缺 token/额外
token/非标量/空名/与基础名重名/重复名，实例选择引脚号畸形/
alternate 畸形/重复选择/未知选择名/pin 内未知子节点，逐项计
`kicad_sch_malformed_pin_alternates` 并忽略该声明，不猜功能。

改后：引脚名 `ADC1`、零 finding，ki_keywords 双出口披露；
未知选择不改写基础名且计数。pin：
`test_vm_ki_keywords_alternate_pin_function_arbitration`。

## 2. zone priority × netclass diff_pair_width 内联空白逐区披露

合成证明（改前）：USB_P/USB_N netclass 声明 `track_width 0.2`、
`diff_pair_width 0.5`，USB_P zone（priority 2）与 segment 均
内联空白网名 `(net 1 " ")`。绑定正确（两网 diff_pair_width
19.685 mil、track_width 7.874 mil，板级
`netclass_unknown_by_net == {"USB_P": 2}`），但
`TRACK_WIDTH_VIOLATION` detail 只剩取大 `threshold`，哪项
声明抬高门槛、该网空白名回退计数逐网多少全不可见；zone-zone
项只披露 diff_pair_gap 不披露 diff_pair_width。

修复：track-width detail 非零逐项带 `track_width`、
`diff_pair_width`、`netclass_unknown_count`；zone-zone 差分对
项补 `diff_pair_width` 披露。判定与 threshold 不变，干净形态
不带 unknown 键。pin：
`test_vm_zone_priority_diff_pair_width_inline_blank`。

## 3. check3 anchor circle × 整圆 gr_arc stroke/fill 舌形 gap

合成证明（改前）：anchor circle 半径 5 mil、整圆 gr_arc 半径
15 mil。fill solid 零宽对侧舌尖 gap 0.5199（采样多边形弦切
误差近 0.02 mil）；fill none 宽描边建 70 元素（矩形串）；
stroke 未知子节点 `(stroke (width 0.1) (bogus 1))`、裸 token、
未知 type 值、type 多 token、color 分量畸形全静默
unknown 计数 0。

修复：整圆 gr_arc 改精确圆/环元素（同 gr_circle 口径）——
fill solid 圆盘半径+半宽、fill none 环带外半径+半宽/内半径
−半宽，元素恒 2（锚点+整圆），舌尖 gap 精确（外侧 0.5、
环带内腔 1.0）；fill none 零宽仍只剩锚点（解析期 unknown
计数不变）。stroke 子节点仲裁：合法仅 width/type/color，
未知子节点/裸 token/未知 type/color 畸形/重复 type·color
逐项计 unknown，width 取值不变。pin：
`test_vm_annulus_custom_anchor_circle_full_gr_arc_gap`。

## 4. VL 交叉验证窄残留四项

1. 整圆 mid 非对径：明示口径——gr_arc 无独立圆心声明，
   start==end 且 mid 相异时 start-mid 即直径、mid 按构造
   对径，任意方向/偏心 mid 均定义同一整圆，不存在可判畸形
   的"非对径 mid"；mid 与 start 重合才退化（解析期计
   malformed 丢弃，VL 已 pin）。代码注释明示，VM 测试 pin
   偏心 mid（圆心 (7.5,7.5)）舌尖 gap 精确 0.5。顶层 arc
   走线同口径注释。
2. hide 注释示例更正：VL 注释误写"KiCad 7 (hide yes) 形态"，
   更正为新版 property 直挂 `(hide yes)`、旧版 hide 在
   effects 内（代码与 VL 测试注释同改）；顺带白名单新版合法
   附属 `show_name`/`do_not_autoplace`，VM 测试 pin 合法
   形态不计 malformed。
3. zone 冲突账本语义注释：zone-zone 披露处明示
   `zone_netclass_unknown_count_{a,b}` 是 per-net 总账
   （内联空白回退 + netclass 畸形摊派 + 跨类冲突精确归因
   之和），不是本 zone 单次计数，同网多 finding 重复带同一
   总账、跨 finding 求和会重复计。VM 测试 pin：zone+segment
   两处内联空白总账 2 同时带在 spacing 与 track-width 两条
   finding 上。
4. lib_id 未注册回退计数披露：实例 lib_id 不在 lib_symbols
   注册表时此前原点回退/无引脚静默，现逐实例计
   `kicad_sch_unregistered_lib_ids`（check1/check2/scan
   同账、动态键非零才出现），回退几何不变。VM 测试 pin；
   check1 旧 clean 合成（无 lib_symbols）断言同步更新。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调 demo/production
fixture，`json.dumps(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字 cmp 一致：check1 106 B、
check2 1264 B、check3 357 B、check4 6485 B，四文件 sha256
改前改后相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner（先 `rm -rf /tmp/gtverify`，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）全绿：
check1 51 / check2 65 / check3 111 / check4 131 / kicad 69，
总测试函数 639（基线 636，+3）。提交版树门：`git archive
247b650` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，
验证树已清理。README 测试数同步更新。未 push（协调方同步）。

## 6. VN 提案（实质面）

KiCad lib 符号 `ki_fp_filters`/`ki_locked`/`ki_description`
保留 property 回退与 footprint 过滤器匹配仲裁（声明过滤器与
实际封装不匹配披露）；zone priority 与 netclass via_dia/
via_drill 内联空白逐区披露复核；check3 anchor oval 与整圆
gr_arc stroke/fill 舌形 gap 复核。
