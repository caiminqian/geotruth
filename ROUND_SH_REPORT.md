# Round SH 报告（队列 H step 105）

基线 HEAD bb59142（Round SG 报告）。代码提交 625b4f2
（本报告单独提交，no push）。任务三项（SG §3 提案）：
钻孔 G93 零点/G90 坐标行选择与定义段连写
（T1T2C..）；%AM 同行 G04 体段豁免与无 "*" 注释行
吞噬边界；%AB 三段注释与嵌套块内注释深度。合成
证明先行，改前实测前两项各洞坐实、第三项改前已
正确 pin 住。

## 1. 改动（代码提交 625b4f2）

钻孔 G93/G90 与定义段连写：改前 G93X10Y10 坐标
当钻孔点入账（幻影点 (10,10)）、后续点不偏移；
T1T2C0.6/T1C0.9T2 选择+定义连写整行降级 None。
现 G93 坐标行只设零点不入点、后续点减零点（mm
口径，尾随选择 pending 延至下一点），G90 坐标行
入点不变 pin 住。工具序列逐段解析（选择段/定义
段连写，参数与直径有限校验）：以末个选择段为准
与分行等价，纯定义段不切换（SF 口径），畸形序列
整行降级；坐标后尾段同法 pending。

%AM 同行 G04 体段与无 "*" 注释：改前
%AMFOO*G04 note* 同行体段消耗首行豁免、次行坐标
字样触发门计未闭合泄漏幻影 via；次行无 "*" 的
G04 note 成真命令形态触发门、闭合宏计未闭合。
现同行体段全为 G04 注释段（无 "*" 尾段同）不消
耗豁免，含图元段照常消耗（SG 口径）；无 "*" 的
G04 行不触发门、不消耗豁免继续前瞻（非合法
Gerber 注释命令、只可能是宏体注释；后续真命令
仍触发门救援），带 "*" 的 G04 次行门不变（SF
pin）。

%AB 三段注释与嵌套块注释深度：改前已正确，pin
住——三段注释内假开/闭 token 不计深度、嵌套块
内三段注释假闭不误闭外层/假开不入表、真闭合后
几何照常、内外光圈皆入表。

新增 SH pin（check4 +1，68→69）：
test_sh_drill_zero_definition_concat_and_
comment_bounds，覆盖三项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 69、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 bb59142）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1089B 9c851eb30df2…、check3 292B 5ff4c2b1233f…、
check4 5444B 4d11b8cf7c34…（本轮剥路径口径，改
前/改后同法；check4 字节数与 SG 报告口径不同、
不可跨轮比）。

## 3. 下轮提案（SI，队列 H step 106）

钻孔 G91 增量坐标与 G93 无坐标行（当前点零点）
口径；%AM 同行 0 注释体段豁免与 G04 注释段含
图元字样边界；%AB 注释段含未闭合 G04 与块外
三段注释后开块。合成量化、pin + 计数对账，两
提交，no push。
