# Round UT 报告（queue H step 169，实质面）

基线 `759426f`，代码提交 `d584a20`。合成证明先行，三面复核 + US 交叉验证窄残留追加。

## 1. cli report/scan/check4 对 .kicad_pcb 静默零元素同类路由复核

- 合成证明（事故板 fixture 实测）：`report` 此前 findings=0/hard=0、HTML 报未见异常；`scan` inventory 空、placements 空（只带 malformed_record_lines=92）；`check4` 源 designators=[]/pad_count=0/hole_count=0，BOM/PnP/钻孔单向全报 EXTRA。三处与 cli check3 US 前同类静默零元素。
- 修复：kicad 解析新增 footprint 位号（fp_text reference / property "Reference" 首个非空胜）与 FootprintPlacement 放置记录（无焊盘封装亦入账）；`scan` 走 kicad 直解（inventory 板级计数、placements 位号/封装/mm 坐标明示 units）；`report`（report_html.build_report）走 kicad 直解进同一判定、结果 schema 与 cli.check3 KiCad 分支一致、板几何按 mil 元素渲染；`check4` load_pcb 走 kicad 直解建同一 PcbModel（位号对账、y 取负对齐 Gerber、F.Cu/B.Cu/In*.Cu 映射 top/bottom/inner、Gerber TopLayer/BottomLayer 按层类型回退映射且仅源层名确为 F.Cu/B.Cu 时生效、畸形空层名不借类型复活）。
- 实测：scan footprints=3/pads=10/placements U1·C1·J1；report findings=2/hard=2；check4 source designators C1·J1·U1、hole_count=4、铜层双映射，BOM 双向 MISSING/EXTRA 不再单向全 EXTRA。通孔焊盘逐铜层入 pads（pad_count 含双层计数，口径注明）。README 命令面补 scan/report/check4 的 .kicad_pcb 用法。
- check1/check2 对 KiCad 输入以 malformed_record_lines=92 披露、不静默，pin 锁定（原理图侧路由不在本轮口径）。

## 2. KiCad zone priority 与 outline/filled 层声明组合仲裁复核

- 真洞在披露：US 披露声明层集，但 filled 实际落层与 outline 在场性无从归因——filled 层与声明不一致（改层未重填）时裁决对象是陈旧铜还是意图外框不可见。现 priority 降级 detail 逐侧披露 zone_filled_layers（声明序去重）/zone_outline_present，无 filled 不虚构键，只披露不改判。
- 形态 pin：高优先级 filled 落 B.Cu 与声明 F.Cu 不一致时双值并列披露；filled 同层重复条目去重；双 FILL 无 POUR 不降级、低优先级 FILL 落高外框维持 HARD（TY 口径不变）。

## 3. check3 环形圆与 custom gr_poly/gr_line 舌形 gap 取样边界复核

- 真洞：gr_line 矩形为平头帽、gr_poly 边矩形平头拼接凸顶点外侧留缺口，KiCad 描边为圆端帽/圆 join——舌尖指向环形圆时 gap 偏大至半宽量级、阈值附近可假绿（线段 x38..60mil 宽 10mil 对外半径 30mil：矩形 gap 8、真铜 gap 3）。
- 修复：gr_line 两端、gr_poly 逐顶点补半宽圆盘（精确圆元素、无采样）；零宽不补、口径不变。旧元素计数 pin 随口径更新（5→7、4→6，注明）。

## 4. US 交叉验证窄残留

- 空 zone name 按合法空值不计畸形、入表披露 ""，后续重复仍计重复不补位；空 uuid 维持畸形不入表（US 同口径 pin 期望随之更新，注明）。
- 畸形 .kicad_pcb 优雅报错：括号不平衡/非 KiCad 记录/非 UTF-8/深嵌套经 cli.main 统一 rc=1 + stderr 一行、无 traceback，scan/check3/report/check4 四命令面 pin。
- summarize_board 合并改显式 zone 披露键枚举 ZONE_DISCLOSURE_KEYS：cli scan/check3 与 report_html 三处合并统一按枚举取键，新增披露计数须先入列，基础计数键不在枚举内 pin。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 36、check2 60、check3 91→92、check4 130→131、kicad 48→49，含 coverage audit；测试函数 577→580，README 计数同步。
- 零案例基线 archive 与改后同法 cli 四项 sort_keys JSON 序列化（路径归一）cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1188B `b6e0a4e178dc`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive d584a20` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，计数一致。

## 6. UU 提案（实质面）

1. cli check2 PCB 侧 .kicad_pcb 按位号/焊盘号路由复核（合成证明先行，真洞修+pin，README 命令面收尾）。
2. KiCad zone priority 降级与 filled 陈旧层/面积不一致组合仲裁复核。
3. check3 环形圆与 custom gr_rect/gr_circle 舌形 gap 取样边界复核。
