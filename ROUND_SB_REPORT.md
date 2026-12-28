# Round SB 报告（队列 H step 99）

基线 HEAD 1b73e81（Round SA 报告）。代码提交 a8d43ec
（本报告单独提交，no push）。任务四项（SA §3 提案）：
弃用扩展命令语义、%AB flash 几何边界、单行 %AM
歧义、钻孔直径非正降级。合成证明先行，改前实测
四洞全坐实。

## 1. 改动（代码提交 a8d43ec）

弃用扩展命令语义量化+披露：改前非恒等形态静默不
应用且零披露——%IR90 点 (1,2) 不旋转（真值
(-2,1)）、%IPNEG 极性不反、%OFA1.0B2.0 不偏移、
%MIA1B0 不镜像，对账偏差无从归因。应用语义须变换
全部几何/极性，与 SR/region/modal 状态交互面大，
猜测变换比披露更危险；现维持不应用，%IR 非 360
倍数/%IPNEG/%MI 任一轴镜像/%OF/%IO 任一轴偏移
非零及形态不可判者逐条计数，新字段
unapplied_deprecated_command_count 进
unreconciled_counts 动态键 unapplied_deprecated_
commands。恒等形态（IR0/IR360/IPPOS/MIA0B0/
OFA0B0/OFX0Y0）与纯命名 %IN/%LN 无几何影响不
计数，零案例 schema 不变。同行与分行同计数。

%AB flash 几何边界：块内模板几何不入板上图元，
块内 SR/region/%LP 同吞不进板上状态（改前已然，
补 pin）；flash 引用块光圈点位入账、尺寸判
unknown_aperture_shape 披露。嵌套 %AB 改前首个
%AB*% 误闭外层，内层块后几何泄漏幻影 via (5,6)
且内层光圈不入表；现开/闭 token 深度计数吞噬
（同行嵌套同然），内外光圈皆入表判 unknown。
嵌套缺闭合（后文闭合 token 不足深度归零）不进
吞噬维持 SA 无闭合旧口径，不整段吞真几何。

单行 %AM 歧义：改前宏注释含 "%"（如 50%
coverage）时 RZ [^%]* 门使同行余段整吞 via 空、
分行正常。现逐个扫描 "*%" 出现位置，首个余段
过块首门（% G X Y D M I J *）或行尾者为终结：
注释内 "*%" 后续文不误拆，余段链式（%ADD）救
回，宏名特殊字符（My.Macro-1）同然。注释内
"*%" 后恰为块首字样与真终结+余段不可区分，按
终结口径。%TF/%TA/%TD 属性值 "%" 歧义门不变，
余段数字开头不拆披露不变。RZ/SA 两处旧 pin
（%AM 注释含 "%" 整吞）语义更新并注明。

钻孔直径非正降级：改前 T1C0/T1C-0.5 原样入工具
表，点直径 0/-0.5 进对账与 summary。现 diameter
<= 0 不入表，点 diameter=None 既有降级披露；
重定义为非正移除既有条目不沿用旧直径，其后正
直径重定义恢复。英制同口径。

新增 SB pin（check4 +1，62→63）：
test_sb_deprecated_ab_nested_am_single_and_drill_
nonpositive，覆盖四项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 63、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线、改后同法序列化 cmp：cli 四
检查好样本（剥路径字段、sort_keys）四文件逐字
一致，无 malformed 键：check1 36B
6450e7e92915…、check2 1095B 75aeab6c6f98…、
check3 344B 74c509188ae4…、check4 6365B
f3ad7ac83809…（与 SA 同口径同值）。

## 3. 下轮提案（SC，队列 H step 100）

属性命令余段与重定义降级一致性：%TF/%TA/%TD
值含 "%" 同行余段整吞（SB 只修 %AM），扫描拆行
可行性评估（属性值 "*%"+块首字样歧义量化）；
钻孔工具重定义为畸形（inf/超界/不完整指数）时
旧条目仍沿用，与 SB 非正移除口径不一致，统一
移除降级；%AB 块内 %ADD/%AM 定义与块外光圈表
交互边界（块内定义是否应入表）。合成量化、pin
+ 计数对账，两提交，no push。
