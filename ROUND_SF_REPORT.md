# Round SF 报告（队列 H step 103）

基线 HEAD ae1fae7（Round SE 报告）。代码提交 447f9b3
（本报告单独提交，no push）。任务三项（SE §3 提案）
+ 追加三窄残留（SE 交叉验证实测属实）：%AM 开行
形态变体、钻孔选择行参数畸形与定义行同行坐标、
%AB/%AM 块内空行注释行同族审计；钻孔 C 后参数含
C、空格数字/点号垃圾、畸形重定义沿用旧条目。
合成证明先行，改前实测各洞坐实。

## 1. 改动（代码提交 447f9b3）

%AM 开行形态变体：改前开行正则 %AM[^*\s]+\* 只认
无空格非空宏名+*，空格/空名（%AMFOO BAR*/%AM*）
与无 * 终结（%AMFOO%/%AMFOO 整行）不进前瞻，闭合
宏首行坐标泄漏幻影 via (3,4)、未闭合零计数，单行
空格名 % 注释余段整吞，无 *+同行余段坐标整吞。
现名段放宽至任意非 "*%" 字符（含空格/符号/空名，
符号名 -/./_/$ 此前已认），无 * 整行同走前瞻+未
闭合计數口径，无 *+余段计未闭合一、余段块首门
插回救援。

%AB/%AM 块内空行注释行：空行不扰深度/终结（两块
同 pin）。%AB 注释内开/闭 token 改前被当真 token
——误闭外层泄漏模板几何 (3,4)、误开嵌套计未闭合
且内层光圈入表；现 G04 注释至首个 "*" 不参与
token 扫描（吞噬与开块前瞻同口径），注释后真闭合
同行照常，仅注释闭合者判未闭合计 1、几何旧口径。
%AM G04 次行触发门+计数、首行注释豁免口径不变
（SD/SE 不可区分不猜，pin 住）。

钻孔选择行与同行坐标：改前 \bT(\d+)\b 只认裸选择，
T1F00S00/T1XYZ/T1Fabc/T1X3Y4 连写不切换沿用旧
直径静默错账，T1.5 误切换，坐标后 "X1Y2 T2" 提前
对本点生效。现行首选择参数须字母+有限数值序列，
合法参数/连写坐标切换，畸形选择降级 diameter=None
不沿用旧直径；定义行 T..C.. 不切换、同行坐标点沿
用当前工具且定义照常入表（与分行等价，pin 住）；
坐标后选择延至下一点。

追加三窄残留：C 后参数类排除 C（T1C0.5C0.6 第二
直径改前被当参数吞，现垃圾组移除降级）；空格分隔
纯数字/点号垃圾（T1C0.5 .5/123 改前空格兜底只认
字母起未降级，现任意非空 token、下一 T 编号定义
除外）；畸形重定义 T1C0.5.5（直径前瞻使整式不
匹配）与 T1GARBAGE（无 C 第二式不匹配）改前沿用
旧条目，现同畸形移除口径。合法选择参数 T1F00S00、
选择+坐标 T1X3Y4、空格下一定义不误移除。

新增 SF pin（check4 +1，66→67）：
test_sf_am_variants_drill_selection_and_block_comments，
覆盖六项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 67、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线、改后同法序列化 cmp：cli 四检查
好样本（剥路径字段、sort_keys）四文件逐字一致，
无 malformed 键、无 unclosed 键：check1 16B
6e96a492bc9f…、check2 2072B 070de4491138…、
check3 322B b70c1afcdc8f…、check4 4638B
48283e95da8d…（本轮剥路径口径，改前/改后同法；
与 SE 报告字节数口径不同、不可跨轮比）。

## 3. 下轮提案（SG，队列 H step 104）

%AM 名段含 "%" 形态（%AMFOO%BAR*）与开行后同行
体首行豁免边界；钻孔选择行多工具连写
（T1T2/T1 T2）与 G 码前缀选择（G90T1）口径；
%AB 开行同行注释后几何与 %AM 吞噬内 G04 注释
含 "*%" 终结边界。合成量化、pin + 计数对账，
两提交，no push。
