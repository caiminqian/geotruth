# Round SU 报告（队列 H step 118）

基线 HEAD ae04d61（Round ST 报告）。代码提交 0e7474d
（本报告单独提交，no push）。任务三项（ST §3 提
案）：钻孔 R 槽分隔前多段交错与第二槽前定义段/G93
组合边界、E 参数空格指数链与重复参数空格序同族，
%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数复核，%AB
余段纯链后 %SR/%FS 与嵌套块纯链 ADD 深度；追加
ST 交叉验证两窄残留（axis_seg 空指数、G085 前导
零判定不一致）。合成证明先行，改前实测一洞+两残留
坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 0e7474d）

钻孔 R 槽分隔前多段交错与第二槽前定义段/G93 组合
边界：此前已正确 pin 住（分隔前多段末个选择/模式
为准、定义段不切换，第二槽前模式码不 pending 而
工具/定义段照常，G93 零点为本行末点）。

E 参数空格指数链与重复参数空格序同族：改前一洞。
直径数字紧跟 e/E+空白（C1.1E -2/C1.1E +2/C1.1e 2）
被段解析当 E 参数（值 -2/+2/2）判合法定义段，
tool_re 已整段畸形移除条目、当前工具却不降级，与
其余畸形定义（T2XYZ/S1E 1e -2）降级 None 不一致；
尾段同形态次点不降级，R 分隔前同形态槽组照常执
行不清槽，第二槽前同形态不降级。现三处段正则
（parse_tool_sequence/尾段 segment_re/G 后续段）
直径指数缺席时紧跟小写 e+空白或大写 E+空白+符号
判无效段，定义行/尾段/分隔前/第二槽前同口径降
级清槽；E+空白+无符号（C1.1E 2，SR 口径）、空格
分隔 E 参数（C1.1 E -2）、完整指数后 E 参数
（C1.1E2E -3）仍合法。SR 一处旧 pin 语义更新注
明。其余链/重复空格序此前已正确 pin 住。

追加残留一（ST 交叉验证）：axis_seg 空指数
X3e/X3e+ 此前指数 \d* 认轴段、槽 token 值 "3e"
float 失败整组丢基点，与无轴段（基点+重复照常）
不一致。现指数改 \d+，空指数落单轴段救援、余段
畸形尾降级 None，基点不丢。

追加残留二（ST 交叉验证）：G085 前导零此前外层
G85(?!\d) 不认槽分隔（端点静默丢失）、内层 int
判定认第二槽，口径不一致；G090/91/93 前导零既已
生效。现槽分隔统一 G0*85(?!\d)（repeat 槽组/分
隔前记录/sep 搜索/轴间排除/段内剥除五处），
G850/G0850 非槽同 int 口径。

%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数复核：此
前已正确 pin 住（闭合纯链后 ADD 入表/AB 模板不
泄漏零计数，未闭合纯链救援计
unclosed_macro_blocks 一）。%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度：此前已正确 pin
住（余段 SR 展开/FS 格式生效，嵌套内 ADD/SR 不
生效不计深度）。

新增 SU pin（check4 +1，81→82）：
test_su_drill_slot_multi_e_chain_and_pure_chain，
覆盖三项+追加两残留全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 82、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 ae04d61）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1135B 1fb690f46b9b…、check3 322B b70c1afcdc8f…、
check4 4130B 69e5e1527a61…（本轮剥路径口径，改
前/改后同法；字节数与 ST 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SV 轮，队列 H step 119）

钻孔直径指数空格与槽孔分隔前定义段交错、G085 与
第二槽/G93 组合边界，E 参数空格指数链尾段同族，
%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核，%AB
余段纯链后 %ADD/%AB 嵌套与嵌套块纯链 SR 深度。
合成量化、pin + 计数对账，两提交，no push。
