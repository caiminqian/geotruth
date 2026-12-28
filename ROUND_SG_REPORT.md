# Round SG 报告（队列 H step 104）

基线 HEAD cf95f1b（Round SF 报告）。代码提交 4629796
（本报告单独提交，no push）。任务三项（SF §3 提案）
+ 追加一窄残留（SF 交叉验证）：%AM 名段含 "%" 与
开行同行体首行豁免、钻孔多工具连写与 G 码前缀
选择、%AB 开行同行注释后几何与 %AM 吞噬内 G04
含 "*%" 终结边界；同段第二个 G04 注释内 %AB 开/
闭 token 仍计深度。合成证明先行，改前实测各洞
坐实。

## 1. 改动（代码提交 4629796）

%AM 名段含 "%"：改前名段 [^*%] 截断，%AMFOO%BAR*
闭合宏首行坐标泄漏幻影 via (3,4)、未闭合零计数、
单行余段整吞。现名段放宽至任意非 "*" 字符，开行/
单行扫描/无 * 整行同口径；裸余段救援须余段成真
命令形态（%X 数值/%GDM 数字/% 两字母），名续段
%BAR 不误救援，%AMFOO%BAR%X.. 救援照常且不重复
计数。开行同行体段消耗首行豁免：%AMFOO*1,..* 后
次行坐标字样改前仍享豁免整吞、与分行形态不一致，
现同分行口径触发门计未闭合；开行无体段豁免不变。

钻孔多工具连写与 G 码前缀：改前 T1T2/T1 T2 选择
序列降级 None（T1T2 工具表侧更移除 T1 条目、
T1F00T2 同），G90T1/G05T1 前缀连写不切换沿用旧
直径。现行首可带 G 码前缀（可连写/空格），工具
选择序列逐段校验参数（字母+有限数值、C 定义段
不作选择）、以末个工具为准与分行等价，任一段
畸形整行降级 None；工具表侧合法选择序列不移除
条目。坐标后选择序列（含 G 前缀/连写）pending
延至下一点，同 SF 口径。

%AB 注释边界：开行同行注释后模板几何（同行/次行
闭合）改前已正确、pin 住。追加残留：strip_g04_
comment 只剥首段注释，同段第二个 G04 内假闭 token
误闭外层泄漏模板几何 (3,4)、假开 token 计未闭合
且内层光圈入表（开行与吞噬行同）；现循环剥离
G04 注释至段尾，假 token 全不计深度。

%AM G04/0 注释含 "*%"：改前裸 find "*%" 误终结，
次行 G04 先触发门计未闭合、首行误终结后体行
泄漏。现 find_am_terminator 统一前瞻/吞噬/单行
扫描：注释段至首个 "*" 不参与终结判定，注释内
"*%" 后续文不终结、注释后真终结同行判闭合；
注释段首个 "*" 即 "*%" 且余段过块首门/行尾者
为真终结（0 note*%X.. 口径不变）。无 "*%" 的
G04 次行门与计数不变（SF pin），注释后坐标行
仍触发门（豁免已消耗、不可区分不猜）。

新增 SG pin（check4 +1，67→68）：
test_sg_am_percent_name_drill_sequence_and_
comment_bounds，覆盖四项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 68、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线、改后同法序列化 cmp：cli 四检查
好样本（剥路径字段、sort_keys）四文件逐字一致，
无 malformed 键、无 unclosed 键：check1 16B
6e96a492bc9f…、check2 1089B 9c851eb30df2…、
check3 292B 5ff4c2b1233f…、check4 5054B
79df810ccb84…（本轮剥路径口径，改前/改后同法；
与 SF 报告字节数口径不同、不可跨轮比）。

## 3. 下轮提案（SH，队列 H step 105）

钻孔 G93 零点/G90 坐标行选择与定义段连写
（T1T2C..）口径；%AM 同行 G04 体段豁免与无 "*"
注释行吞噬边界；%AB 三段注释与嵌套块内注释
深度。合成量化、pin + 计数对账，两提交，no push。
