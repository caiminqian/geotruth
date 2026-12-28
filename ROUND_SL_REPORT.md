# Round SL 报告（队列 H step 109）

基线 HEAD ecdb5dc（Round SK 报告）。代码提交 ceab0ec
（本报告单独提交，no push）。任务三项（SK §3 提案）
加 SK 交叉验证追加三窄残留：钻孔 G04 注释与工具
定义行/选择行组合、R 中段畸形与 G93 中段口径；
%AM 注释链后 % 扩展命令救援与同行注释链豁免；
%AB 闭合余段注释链后 % 扩展命令与嵌套块空格注释
深度；T2G04note 连写选择直径 None、R 后 G85 序
重复点丢失、G040/G04X 注释边界。合成证明先行，
改前实测各洞坐实（注释内定义入表覆盖、T 后 G 码
被吞、R 中段垃圾重复照常、注释链同行 % 命令被吞
零计数、嵌套空格 0 注释假开计深度泄漏、R+G85
整段不认）。

## 1. 改动（代码提交 ceab0ec）

钻孔 G04/工具/R/G93：G04 注释先剥进单位判定与
工具表解析（注释内 T1C9.9 不入表、定义行尾 G04
不重定义、空格 G04 尾段不移除条目、G04 METRIC
不触发公制回退），与坐标扫描同口径；T2G04note
连写选择随之收口（改前工具表侧移除 T2 条目致
下一点直径 None，带空格形态本正常），坐标后
T2G04note pending 同 pin。选择段后 G90/G91/G93
单独认码（T1G93X10Y10 设零、T1G91 增量、T1G93
无坐标以当前点为零点，序列畸形整行降级不猜），
工具参数字母排除 G 与尾段同口径。R 中段畸形
（X10Y10 ZZ R2X5Y0）重复整段不猜、基点照常，
与无空格形态一致；R 中段/尾段 G93 pending 延至
下一点 pin 住，G93+R 无坐标行以当前点为零点、
重复段不执行。R 后 G85 槽孔序定版：X1Y1R2X2Y0
G85X3Y3 两端点整组逐轮同偏移，与 G85+R 序逐点
等价，尾随 T pending、单轴端点继承、无坐标
当前点为首端点，端点重复轴整槽跳过。G040/G04X
边界 pin：G04 后随数字非注释（G040 行后定义
照常入表），G04X 为注释至行尾。

%AM 注释链救援：注释链同行 % 扩展命令
（G04 note*0 note*%ADD..、0 note*%ADD..、开行
同行 %AMFOO*G04 note*0 note*%ADD..）此前被当
宏终结吞、未闭合零计数；现判未闭合计数一、
%ADD 入表/%LP 生效，与注释链后分行 % 命令同
口径。注释段尾 "*%" 后已知扩展命令码余段
（ADD/LP/FS/MO/SR/T[AFDO]/AM/AB 等）以 "%"+余段
救援，注释续文（more 类）不误判终结（SG pin
不变）。同行注释链后坐标行豁免、真终结余段
坐标不误计，pin 住。

%AB 空格注释深度：段首前导空白 0 注释同剥，
嵌套块内 " 0 note %ABD12*% fake*" 假开 token
不再计深度（改前深度前瞻对未 strip 原始行扫描
不剥，误判未闭合、模板几何 (5,6) 泄漏），假闭
同 pin、内外光圈入表；闭合余段注释链后
%ADD/%LP/%AM 照常救援。

新增 SL pin（check4 +1，72→73）：
test_sl_drill_g04_tool_repeat_and_comment_chain_rescue，
覆盖六项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 73、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 ecdb5dc）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1967B b920adc4a2cf…、check3 322B b70c1afcdc8f…、
check4 4511B 2c645e0a5198…（本轮剥路径口径，改
前/改后同法；字节数与 SK 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SM，队列 H step 110）

钻孔 G04 注释与 R/G85 段组合、T 后 G 码与定义段
连写边界；%AM 注释链后 %SR/%FS 救援与吞噬内
注释链 % 命令；%AB 余段注释链后嵌套开块与空格
G04 注释深度。合成量化、pin + 计数对账，两提交，
no push。
