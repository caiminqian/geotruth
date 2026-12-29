# Round SP 报告（队列 H step 113）

基线 HEAD 8f533c3（Round SO 报告）。代码提交 1048996
（本报告单独提交，no push）。任务三项（SO §3 提案）：
钻孔 G 码剥离与坐标段/槽孔段组合、定义参数空格序
与多定义 G 交错，%AM 纯 "0" 链后 %AB/%AM 嵌套
救援计数同族，%AB 余段纯 G04/0 链后 %SR/%FS 与
嵌套块纯段混合深度。合成证明先行，改前实测两洞
坐实（坐标段轴间模式码静默丢弃、R 偏移/槽端点轴
间 G 码截断段尾，定义参数字母后空格整段垃圾移除），
其余形态已正确 pin 住。

## 1. 改动（代码提交 1048996）

钻孔坐标段/槽孔段 G 码组合：此前轴 token 扫描忽略
轴间 G 码，X1G91Y1/Y1G91X1/X1G90Y1/X5G93Y5 及槽
孔基点/端点轴间 G91（X1G91Y1G85X5Y5/
X1Y1G85X5G91Y5）模式码静默丢弃，本点与次点模式
均不切换，与行首立即切换/坐标后尾段 pending 不
一致；R 偏移轴间 R2X5G91Y0 偏移段在 G 处截断、
Y 偏移丢失，R..G85X3G91Y3 槽端点 Y 同丢。现坐
标段轴间与 R 偏移/槽端点段内模式码（G90/G91/
G93）同尾段口径 pending 至本点之后（本点按原模
式入账，G93 零点为本点，序在尾段码之前），非模
式 G 码忽略，偏移/端点轴 token 间可交错 G 码
（G85 槽分隔除外）。

定义参数空格序与多定义 G 交错：此前参数字母与数
值间空格（T2F 00C1.1/T2C1.1S 100/选择 T2F 00）
整段作垃圾移除条目，与 C 值空格（T2C 1.1）/参数
间空格（T2 F00 C1.1）入表不一致。现参数字母后可
带空白再接数值（工具表/选择序列/尾段同口径），
字母后无数值（T2F XYZC1.1/T2F T3C1.1）仍垃圾
移除。多定义 G 交错（T2C0.9G05T3C1.1/
T2C0.9G91T3C1.1）此前已正确 pin 住。

%AM 纯 "0" 链后 %AB/%AM 嵌套救援计数同族：此前
已正确 pin 住（同行/分行纯链真终结零计数、嵌套
模板不泄漏、宏救援入表，链内含 G04 计未闭合一）。
%AB 余段纯 G04/0 链后 %SR/%FS 与嵌套块纯段混合
深度：此前已正确 pin 住（余段链后 SR 展开/FS 生
效，嵌套纯段混合注释假开/假闭不计深度）。

新增 SP pin（check4 +1，76→77）：
test_sp_drill_segment_g_param_space_and_pure_chain_rescue，
覆盖三项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 77、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 8f533c3）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 15B 9d0f2143c61c…、check2
1126B 85da32a09223…、check3 264B 3afc4d795be8…、
check4 5658B 6f715c445dc7…（本轮剥路径口径，改
前/改后同法；字节数与 SO 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SQ，队列 H step 114）

钻孔轴间多模式码序与 G93 轴间槽孔/R 组合、定义
参数空格负值指数边界，%AM 纯 "0" 链后 %SR/%FS
救援与同行纯链图元计数，%AB 余段纯链后 %AM/%AB
嵌套与嵌套块纯链假终结深度。合成量化、pin + 计数
对账，两提交，no push。
