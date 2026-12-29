# Round TS Report（queue H step 142）

基线 `5ad7f9c`（Round TR report）。KiCad 规则面横扫 + Gerber %SR/%AB 光圈选择状态作用域横扫，合成证明先行，真洞修 + pin。

## 1. KiCad 规则面

真洞四处（合成探针改前坐实，边距统一 0.2 mm = 7.87 mil）：

1. pad 级 `(clearance 0.3)` 覆盖整段忽略，只按全局 6 mil / netclass 判，声明 0.3 mm 间隙的焊盘假绿。修复：`Pad.clearance_mm` 严格有限非负解析（畸形不猜、焊盘保留），入间距对阈值 `max(全局, 两网 netclass, 差分 gap, 两端 pad clearance)`；pad 以 primitive_id 定位，同封装同号多实例取最大声明（保守不假绿）。探针：0.2 mm 边距在 0.3 mm 声明下 SPACING、阈值约 11.811 mil 披露；`clearance inf` 不猜零 finding。
2. netclass `diff_pair_gap` 整段忽略，差分对 0.2 mm 间距在 0.3 mm gap 规则下假绿。修复：只绑定同类内互为差分对（`_P/_N`、`_+/-`、`+/-` 后缀同基名）的网，只在两网互为对端时入对阈值；同类非对网、单侧绑定均不猜（探针零 finding）。
3. netclass `track_width` / `diff_pair_width` 整段忽略，0.1 mm 走线在 0.25 mm 线宽规则下假绿。修复：逐网取最大声明，差分宽度只绑定差分对网且与 track_width 取大；走线（含 arc 采样段，同组只报一条）窄于声明报新 kind `TRACK_WIDTH_VIOLATION`（HARD，detail 带 width/threshold），等宽不报。单项规则畸形（如 `clearance inf`）只跳过该项、不连带同类其余规则（此前整类跳过）。
4. zone `connect_pads (clearance …)` 整段忽略，POUR 外框内异网焊盘假定 anti-pad 余量恒按全局 pour_clearance 6 mil 判，双向错判：声明 0.5 mm、余量 15.7 mil 此前误降 WARN（假绿），声明 0.05 mm、余量 3.9 mil 此前误报 HARD。修复：按 zone 声明间隙重判降级（余量达标 WARN、不足恢复 HARD，detail/message 同步披露声明值）；`filled_polygon` 实际铜皮（FILL）不适用、仍 HARD。边界：只判包络内余量降级，POUR 外框外间距项口径不变。

pin：`test_ts_pad_clearance_diff_pair_track_width_connect_pads`（kicad）。

## 2. Gerber %SR/%AB 光圈选择状态作用域

真洞：%SR 块内 `Dnn` 选光圈泄漏块后——块前 D10、块内 D11 flash、块后未重选 flash 此前按 D11 判尺寸/bbox（与 TR 极性泄漏同族）。修复：SR 栈记录开块时 `current_aperture`，闭块恢复（嵌套逐层恢复、畸形块同一 pop 路径恢复、孤立 `%SR*%` 不恢复任何状态）；块前选择块内可用不变。

已探行为 pin：%AB 模板内选择本不泄漏主层（捕获吞噬）；AB 定义在 SR 内时块后 flash 用恢复的块前光圈、模板显式 D20 flash 展开几何不变；SR 在 %AB 模板内时模板内闭合恢复模板块前选择（bbox 右界 10.5 而非泄漏的 11.5）。

pin：`test_ts_sr_ab_aperture_selection_scope`（check4）。

## 3. 测试与零案例对账

全套 plain runner 20 脚本 rc=0（`rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：

- check1 36（基线 36）、check2 60（60）、check3 65（65）、check4 104（103）、kicad 22（21）；
- 其余：arc_polyline 5、check3_dedup 12、disposition 16、pad_geometry 3、pad_hole_geometry 8、pad_zero_copper 5、pour_semantics 6、transform_matrix 8，attribute/inject/report_html PASS，check4_coverage_audit/demo_fixture/golden/sixlayer_v2 rc=0。

零案例同法序列化（`cli.check1/2/3/4` + `json.dumps(sort_keys=True, ensure_ascii=False)`，剥 `tests/fixtures/`）改前/改后 `cmp` 四文件逐字一致，无 `malformed`/`unclosed`/`discarded` 键：

- check1 41 B sha256 `2ef5570d97fc…`
- check2 2129 B sha256 `0524635de254…`
- check3 354 B sha256 `79ca6e3510b4…`
- check4 5143 B sha256 `04c41f8b77b3…`

## 4. TT 提案

TT：Gerber modal 状态作用域横扫（%SR/%AB 内 G02/G03 插补模式与 G74/G75 象限模式泄漏）+ KiCad via 规则面（netclass `via_dia`/`via_drill`、zone `thermal_gap`/`thermal_bridge_width`）+ check3 POUR 多边形自交/洞环面，合成证明先行、真洞修 + pin。
