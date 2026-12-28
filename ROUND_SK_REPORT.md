# Round SK 报告（队列 H step 108）

基线 HEAD 12a3338（Round SJ 报告）。代码提交 578dc55
（本报告单独提交，no push）。任务三项（SJ §3 提案）
加 SJ 交叉验证追加三项：钻孔 R/G85 组合与单轴尾段
pending 边界；%AM 0/G04 豁免链与未闭合救援；%AB
块内 0 注释嵌套与闭合余段混合注释；行内 G04 注释
扫描前剥离、R 尾随工具/G 码口径、R 步距重复轴
降级。合成证明先行，改前实测各洞坐实（R 后尾段
重复整段不认、槽孔重复丢首端点、G04 次行消耗
豁免泄漏计未闭合、空格 0 注释假闭泄漏/余段几何
整吞、注释内 G85/轴 token 幻影入账、R2T2 尾随
丢弃与 G91 中段丢失、R2X5X6 静默取末值）。

## 1. 改动（代码提交 578dc55）

钻孔 R/G85/尾段：R 段后可带 T 选择/G90/G91/G93
尾段，pending 延至下一点（单轴 X20R2Y5T2 同）；
R+G85 槽孔两端点整组逐轮同偏移（任一端点超界
整组止于界内末组），G91 基点增量解析、步距恒
增量组合 pin 住；单轴尾段 T/G91 改前已正确 pin。
追加三项：行内 G04 注释坐标扫描前先剥（首个独立
G04 至行尾，注释内 G85/轴 token 不入账，注释前
G91 尾段不丢）；R 无偏移（X10Y10R2T2）/重复轴
（R2X5X6、R2X5Y0X6）畸形重复整段跳过不猜，
尾随工具/G 码仍 pending；坐标与 R 段之间 G/T
中段（X10Y10G91R2X5Y0、T2 中段）与 R 后尾段
按序合并 pending，重复点本身不受影响。

%AM 豁免链：G04 注释行同 0 注释不触发门、不
消耗首行豁免（带 "*" 形态同，SH「带 * G04 次行
门不变」口径随豁免链定版更新，SG 一处旧 pin
语义更新注明）；0/G04 任意序注释链后图元/坐标
行仍享豁免，段内真终结判闭合，未闭合后 %ADD
救援与计数不变，图元行后 G04+坐标仍触发门。

%AB 混合注释：0 注释段首标记 "*"/"%" 后空白
同认剥离（开行同行 "%ABD10*% 0 note %AB*% fake*"
假闭不再误闭泄漏，嵌套块内同、内外光圈入表）；
闭合余段 G04/0 任意序混合注释（空格 0 同）几何
照常救回，不再整吞。

新增 SK pin（check4 +1，71→72）：
test_sk_drill_repeat_slot_tail_and_comment_chains，
覆盖六项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 72、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 12a3338）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1049B ce0821ef9932…、check3 292B 5ff4c2b1233f…、
check4 5899B f82e28a28927…（本轮剥路径口径，改
前/改后同法；check2/check4 字节数与 SJ 报告口径
不同、不可跨轮比）。

## 3. 下轮提案（SL，队列 H step 109）

钻孔 G04 注释与工具定义行/选择行组合、R 中段
畸形与 G93 中段口径；%AM 注释链后 % 扩展命令
救援与同行注释链豁免；%AB 闭合余段注释链后
% 扩展命令与嵌套块空格注释深度。合成量化、
pin + 计数对账，两提交，no push。
