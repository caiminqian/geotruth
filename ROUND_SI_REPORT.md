# Round SI 报告（队列 H step 106）

基线 HEAD 3703cb6（Round SH 报告）。代码提交 e8f49fd
（本报告单独提交，no push）。任务三项（SH §3 提案）
加 SH 交叉验证口径缺口一项：钻孔 G91 增量与 G93
无坐标行口径；%AM 同行 0 注释体段豁免；%AB 未闭合
G04 注释段边界；G93 设零后 G90 组合口径定版。合成
证明先行，改前实测前两项各洞坐实、第三项改前已
正确 pin 住。

## 1. 改动（代码提交 e8f49fd）

钻孔 G91/G93：改前 G91X1Y2 坐标当绝对点入账、后续
点不累加，G93 裸行不设零点（后续点不偏移）。现
G90/G91 为 modal 坐标模式：行首 G 码序列末个为准，
裸行/带选择行同切换，坐标后尾段 G 码延至下一点
（与尾随选择同口径）；增量坐标以当前点（初始原点）
为基累加后再减零点，累加超界整点跳过且当前点不
更新。G93 无坐标行以当前点为零点（无前点即原点
不变），单轴残坐标行不猜不设零；G93 坐标行增量
口径下零点为累加后当前点。

组合口径定版（SH 交叉验证缺口）：G93 设零后 G90
坐标行仍减零点——保留偏移、不清除。理由：G90/G91
（绝对/增量坐标模式）与 G93（零点设定）是正交
状态，G90 只切回绝对坐标、无清除零点语义；清除
须另有显式 G93 重设。G91 增量累加同减零点，两
组合均 pin 住。

%AM 同行 0 注释体段：改前 %AMFOO*0 note* 同行 0
注释段消耗首行豁免、次行坐标字样触发门计未闭合
泄漏幻影 via（同行 0+G04 混合、无 "*" 尾段同）。
现同行体段全为 G04/0 注释段（0 后空白或段尾）不
消耗豁免，含图元段照常消耗（SG 口径）。

%AB 未闭合 G04 注释段：改前已正确，pin 住——无
"*" 注释行、开行同行未闭合段内假闭 token、嵌套
块内未闭合注释均不计深度，块外三段注释后开块
照常，真闭合后几何照常。

新增 SI pin（check4 +1，69→70）：
test_si_drill_incremental_zero_and_comment_bounds，
覆盖四项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 70、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 3703cb6）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1149B 9535b934ae30…、check3 322B b70c1afcdc8f…、
check4 6018B e0c44000ce80…（本轮剥路径口径，改
前/改后同法；check2/check4 字节数与 SH 报告口径
不同、不可跨轮比）。

## 3. 下轮提案（SJ，队列 H step 107）

钻孔单轴坐标 modal 轴继承与 R 重复/G85 槽孔口径；
%AM 同行 0 注释含图元字样与次行 0 注释豁免边界；
%AB G04 注释段后真闭合余段几何与块内 0 注释段。
合成量化、pin + 计数对账，两提交，no push。
