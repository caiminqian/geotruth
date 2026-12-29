# Round US 报告（queue H step 168，实质面+提交自查修复优先）

基线 `96762cb`，代码提交 `e3318e6`。合成证明先行，README 三用例实测修复第一优先，三面复核 + UR 交叉验证窄残留追加。

## 0. 提交自查：README 三用例实测

- 用例 1 真洞修复：`cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6` 此前落入 .epcb2 记录解析，整板静默零元素（实测 elements=0/findings=0/raw_hard=0，另带 malformed_record_lines=92），与 README 期望 2 条 HARD 不符。现 cli.check3 按 `.kicad_pcb` 后缀走 kicad 直解进同一 check3 判定，输出 schema 不变，zone 披露计数非零动态入结果。实测：rc=0、elements=23（PAD 10/LINE 13）、raw_hard=2、dispositioned_hard=2，findings 为 SPACING_VIOLATION HARD + FOREIGN_NET_SHORT HARD，与期望逐项一致；修复版 sht40-mod-fixed elements=16、零 finding。
- 用例 2 实测一致：六层 fixture elements=68、findings=64 全 WARN 带 pour-clearance-assumed、raw_hard=0、dispositioned_hard=0，rc=0，未改。
- 用例 3 真洞修复：`tools/run_t4.py` 硬编码临时目录 `dir="/tmp/opencode"`，干净机器目录不存在即 FileNotFoundError 裸崩，仓库外不可运行。现走系统默认临时目录。实测：rc=0，五类各 detected=5，summary.overall injected=25/detected=25，summary.pass=true。README 期望字段路径同步对齐实际结构（summary.overall.* / summary.pass），安装节补 check3 .kicad_pcb 用法，测试计数更新为 20 脚本 577 函数（check1 36/check2 60/check3 91/check4 130，2026-12-29 实测）。

## 1. Gerber %AB 模板内嵌套 %AB 重定义与 bounds 记忆失效时序组合复核

- 探针全口径正确 pin 锁定：模板内嵌套同号重定义（flash 前后、SR 内）走 UL 时序歧义整块降级 unknown 不猜；主层重定义 ABD/父层标准光圈/嵌套所引父层光圈后再次 flash，bbox 角点按 flash 时几何（缓存失效重算）、尺寸按终表；主层同号 ABD 定义不污染模板内嵌套定义（flash 前后同）；宏重定义不回溯首定义快照。
- UR 交叉残留：operation_bounds 缓存键前提注释固化——本调用内 parsed/父层表不可变、seen 固定、编号解析路径确定、重定义时序歧义已整块降级；任一前提变化时键须扩维。

## 2. KiCad zone priority 降级与 net/net_name/layer 声明组合仲裁复核

- 真洞在披露：priority 降级 detail 此前只有元素级 net_a/layer_a（单层 id），zone 声明的多层/通配层集与 net 编号无从归因。现逐侧披露 zone_net_*/zone_net_number_*/zone_layers_*（声明层名集原样，含 "*.Cu" 通配不展开），未声明不虚构键，只披露不改判；net_name 与 net 编号冲突时编号胜、冲突计 zone_unknown_net_layer_count，披露以生效 net 为准。
- UR 交叉残留：`(name "")` 空名与空 uuid 同口径计 zone_unknown_meta_count 畸形不入表、不披露空标识、后续合法重复不补位；UF 旧 pin（空 name 合法不计数）期望随口径更新注明。

## 3. check3 环形圆与 trapezoid/custom 采样元素舌形 gap 取样边界复核

- trapezoid 精确四边形无采样：舌形旋转 0–165° gap 恒负半环宽，点数恒 4，pin 锁定。
- custom gr_arc 真洞：此前固定 16 步采样，半径 25mil 半圆弦切内缩约 0.12mil、整圆约 0.48mil，环形圆舌形 gap 偏大同量级、阈值附近可假绿。现步数按弦高 ≤0.02mil 自适应（同 oval/roundrect 口径，封顶 8192 步）：半径 25mil 半圆 40 步（元素 41 = 锚点 1 + 40），小半径维持 16 步。

## 4. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 36、check2 60、check3 90→91、check4 129→130、kicad 47→48，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 2159B `ec26bbc66d5d`、check3 369B `18d10b724994`、check4 5233B `2e6a60f3364a`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive e3318e6` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，计数一致。

## 5. UT 提案（实质面）

1. cli report/scan/check4 对 .kicad_pcb 输入的静默零元素同类路由复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 outline/filled 层声明组合仲裁复核。
3. check3 环形圆与 custom gr_poly/gr_line 元素舌形 gap 取样边界复核。
