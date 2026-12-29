# Round SM 报告（队列 H step 110）

基线 HEAD 77e1d6c（Round SL 报告）。代码提交 2006595
（本报告单独提交，no push）。任务三项（SL §3 提案）
加 SL 交叉验证追加一窄残留：钻孔 G04 注释与 R/G85
段组合、T 后 G 码与定义段连写边界；%AM 注释链后
%SR/%FS 救援与吞噬内注释链 % 命令；%AB 余段注释链
后嵌套开块与空格 G04 注释深度；R 中段畸形+G85 槽
端点幻影入账。合成证明先行，改前实测两洞坐实
（尾段 T 后 G 码+定义段 pending 全丢、同行图元+
注释链+% 命令未闭合零计数），其余形态已正确 pin 住。

## 1. 改动（代码提交 2006595）

钻孔尾段 T 后 G 码定义连写：此前尾段
X1Y1T2G91C1.1 的 G91 后 C 定义段无段可归、整尾
不匹配，选择/增量 pending 一并静默丢弃（R 尾
X1Y1R2X2Y0T1G91C0.6、G85 尾同），与行首
T1G91C0.6（SL）不一致。现尾段工具段内
G90/G91/G93 逐个抽出 pending，其后参数/C 定义
续段并回工具段校验：定义段不切换、选择段切换
（T2G91F00 选 T2+增量），G85 等其余 G 码不抽、
整尾畸形不猜。G04 与 R/G85 组合 pin 住：注释内
R/G85/T 不生效，注释前 R/G85 照常入账，段中 G04
后坐标属注释不补全单轴（X1Y1G85X3G04Y3 槽端点
继承 Y=1）。追加残留：R 中段畸形 X10Y10 ZZ
R2X5Y0G85X3Y3 此前重复段跳过、槽第二端点 (3,3)
仍入账幻影点；现中段畸形清 slot_spec 整段不猜，
基点照常（R 无偏移变体同清）。

%AM 注释链 %SR/%FS 救援：注释链后 %FS 小数位、
%SR 展开此前分行/开行同行已救援生效，pin 住；
吞噬内（分行图元+注释链+% 命令）计未闭合一。
同行图元+注释链+%ADD/%FS/%SR 此前未闭合零计数、
与分行不一致，现体段尾随 G04/0 注释链（图元段
在前同）且余段为 % 扩展命令者计未闭合一；无注释
链真终结（1,1,1,0,0,0*%ADD）不计不变。

%AB 余段注释链后嵌套开块与空格 G04 深度此前已
正确，pin 住：余段链后 %ABD11 嵌套块模板几何
不泄漏、内外光圈入表，未闭合嵌套计一且几何按
旧口径入账；空格/Tab G04 注释内假开/假闭 token
不计深度（开行同行、嵌套块内同）。

新增 SM pin（check4 +1，73→74）：
test_sm_drill_g04_repeat_slot_and_comment_chain_sr_fs，
覆盖三项+追加残留全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 74、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 77e1d6c）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1184B 9674b92244c7…、check3 292B 5ff4c2b1233f…、
check4 7017B e2831abddad1…（本轮剥路径口径，改
前/改后同法；字节数与 SL 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SN，队列 H step 111）

钻孔尾段多工具段 G 码交错与 R 中段 T/G 组合
pending 边界，%AM 注释链后 %MO/%LP 救援与同行
图元注释链 % 命令计数同族审计，%AB 余段注释链
后 %SR/%FS 与嵌套块空格 0/G04 混合注释深度。
合成量化、pin + 计数对账，两提交，no push。
