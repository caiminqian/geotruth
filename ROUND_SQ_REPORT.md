# Round SQ 报告（队列 H step 114）

基线 HEAD 7aa7c86（Round SP 报告）。代码提交 a2b287a
（本报告单独提交，no push）。任务三项（SP §3 提案）：
钻孔轴间多模式码序与 G93 轴间槽孔/R 组合、定义
参数空格负值指数边界，%AM 纯 "0" 链后 %SR/%FS
救援与同行纯链图元计数，%AB 余段纯链后 %AM/%AB
嵌套与嵌套块纯链假终结深度；追加 SP 交叉验证窄
残留（中段/R 段 pending 文本序）。合成证明先行，
改前实测三洞坐实（R 偏移/槽端点多 G 前缀截断、
参数指数符号空格拆参入表、中段/R 段 pending 序
倒置），其余形态已正确 pin 住。

## 1. 改动（代码提交 a2b287a）

钻孔轴间多模式码序与 G93 轴间槽孔/R 组合：坐标
段多码（X1G91G90Y1 末个为准、X5G91G93G90Y5
G93 与模式正交）与槽孔基点/端点轴间 G93 此前
已正确；唯 R 偏移/槽端点轴 token 只许单个 G 前
缀，R2X5G93G90Y0 多码使偏移段在第二码处截断
落入尾段，Y 偏移丢失且零点/模式 pending 一并
静默丢失（次点 (20,20) 应 (0,10)），
R..G85X3G93G90Y3 槽端点 Y 同丢（端点 (3,10)
应 (3,3)）。现轴 token 前可连写多个 G 码，序同
坐标段。追加残留：此前 segment_codes（坐标段+
R 段）整组排在中段+尾段码之前，
X10Y10G90R2X5G91Y0 中段 G90 与 R 段 G91 文本
序倒置、次点走绝对 (1,1) 应增量 (21,11)；现
坐标段/中段/R 段/尾段四组按文本位置合并排序。

定义参数空格负值指数边界：负值/正号/完整指数
空格形态（F -1/F +1/S 1e2/C 1e-1/S -1e-2）此
前已正确入表，符号空格（F - 1/C - 0.5）与不完
整指数（S 1e/S 1e999）移除；唯指数符号空格
S 1e -2/F 1e -2C1.1 被拆成参数 S=1+E=-2 入
表，与直径 C 1e -1 移除不一致。现参数数值后紧
跟 e/E 而非完整指数者整段畸形移除（工具表/选
择序列/尾段同口径），空格分隔 E 参数（S 1 E-2）
仍合法入表。

%AM 纯 "0" 链后 %SR/%FS 救援与同行纯链图元计
数：此前已正确 pin 住（纯链真终结零计数、SR
展开/FS 生效，链内含 G04 计未闭合一）。%AB 余
段纯链后 %AM/%AB 嵌套与嵌套块纯链假终结深度：
此前已正确 pin 住（嵌套模板不泄漏、假开/假闭
不计深度）。

新增 SQ pin（check4 +1，77→78）：
test_sq_drill_multi_mode_param_exponent_and_pure_chain，
覆盖三项+追加项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 78、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 7aa7c86）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 15B 9d0f2143c61c…、check2
1019B 75ad09b0a51e…、check3 264B 3afc4d795be8…、
check4 5598B b7c9fb893020…（本轮剥路径口径，改
前/改后同法；字节数与 SP 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SR 轮，队列 H step 115）

注：SR 为轮次字母，与 Gerber %SR（step-repeat）
无关。钻孔中段/尾段工具段与 G 码文本序、R 槽孔
多 G 尾段 pending 边界，定义参数指数边界尾段/
R 尾段同族与 E 参数序，%AM 纯 "0" 链后 %LP/%MO
救援与同行纯链 %SR 计数，%AB 余段纯链后 %ADD
与嵌套块纯链 %SR 深度。合成量化、pin + 计数对
账，两提交，no push。
