# Round SJ 报告（队列 H step 107）

基线 HEAD db3087d（Round SI 报告）。代码提交 37ead90
（本报告单独提交，no push）。任务三项（SI §3 提案）
加 SI 交叉验证三窄残留：钻孔单轴 modal 轴继承与
R 重复/G85 槽孔口径；%AM 同行/次行 0 注释含图元
字样边界；%AB G04 注释段后真闭合余段几何与块内
0 注释段；G93 裸轴不设零、尾段 T/G 任意序 pending、
G04 注释尾段不丢 pending。合成证明先行，改前实测
各洞坐实（单轴整点丢失、R 偏移当坐标点 (5,0)、
G85 第二端点丢失、次行 0 注释消耗豁免泄漏计未
闭合、块内 0 注释假闭泄漏、G93X 误设零、T 前 G
后与注释尾丢 pending）。

## 1. 改动（代码提交 37ead90）

钻孔单轴/R/G85：轴 token 逐个分组，单轴绝对口径
继承当前点另一轴（初始原点）、增量口径另一轴增量
零，YX 序同认，G93 单轴同继承设零（SI 单轴不设零
pin 语义更新注明）。行尾 R<count>X<dx>Y<dy> 为重复
步距（单轴步距另一轴零、恒增量与 G90/G91 无关），
以当前点为基逐个累加，次数超 10000/步距畸形整段
跳过不猜，累加超界止于界内末点。G85 分隔第二组
为槽孔另一端点，两端点同入账，任一端畸形整槽
跳过；无 G85 连写第二组维持旧口径忽略。指定轴
换算/有限/判界同成对口径（英制换算后判界、含界
合法、不完整指数整点跳过）。

SI 交叉三残留：G93X/G93Y- 裸轴无数字残坐标不设零
（此前判无坐标以当前点设零）。坐标后尾段 G04 注释
至行尾先剥，余段逐段认 G 码/工具段任意序连写，
全段消费才 pending 至下一点——X1Y2T1G91 与
X1Y2G91G04note 均不再丢 G91/工具切换，畸形尾段
不猜落回旧口径。尾段工具参数字母类排除 G，防
T2G91 的 G91 被当工具参数吞。

%AM 0 注释边界：次行 0 注释（0 后空白/段尾）不
消耗首行豁免，含图元字样同，段内真终结判闭合；
后续图元行仍享豁免、真命令仍触发门救援。同行
0 注释含图元字样此前已正确、pin 住。语义更新
三处旧 pin（SD/SE/SF）：0 注释后 G04 成首体行
豁免、宏闭合吞噬，不再泄漏 (3,4)/计未闭合。

%AB 注释边界：块内 0 注释段同 G04 剥离（段首/
"*"/"%" 后且后随空白，剥至首个 "*"），段内假闭
token 不误闭外层；G04 注释段后真闭合余段几何
此前已正确、pin 住；闭合余段 0 注释不吞几何。

新增 SJ pin（check4 +1，70→71）：
test_sj_drill_single_axis_repeat_slot_and_comment_bounds，
覆盖六项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 71、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 db3087d）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1149B 9535b934ae30…、check3 292B 5ff4c2b1233f…、
check4 5516B f4b628f3f41d…（本轮剥路径口径，改
前/改后同法；check3/check4 字节数与 SI 报告口径
不同、不可跨轮比）。

## 3. 下轮提案（SK，队列 H step 108）

钻孔 R 重复与 G85 组合/增量口径、单轴尾段 pending
边界；%AM 0 注释后 G04/G04 后 0 注释豁免链与
未闭合救援；%AB 块内 0 注释嵌套开块与闭合余段
G04/0 混合注释。合成量化、pin + 计数对账，
两提交，no push。
