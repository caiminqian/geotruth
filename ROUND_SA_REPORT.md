# Round SA 报告（队列 H step 98）

基线 HEAD 61a0b46（Round RZ 报告）。代码提交 bfbbf41
（本报告单独提交，no push）。任务三项（RZ §4 提案）：
多行 %AM 宏定义、其余未知 % 前缀+余段同行、宏 ADD
不入光圈表的下游口径。

## 1. 改动（代码提交 bfbbf41，协调方独立核验）

多行 %AM 宏体吞噬状态机：此前宏定义跨物理行无状态，
注释图元/变量赋值行含 X/Y/D/G 字样被当坐标/选光圈/
region 行误解析（幻影 via、D 码劫持、modal 轴污染、
G36 计数）。现开行（%AM 名* 且本行无 "*%"）后进吞噬
状态至首个 "*%"，闭合行余段过块首门（% G X Y D M I J *）
后插回逻辑行链式解析；体内 "%" 不影响终结判定。无
闭合 "*%" 在后（文件截断/畸形）不进状态，维持旧逐行
口径披露，不把其后真坐标整段吞掉。

%AB 光圈块同理：块内几何是光圈模板非板上图元，此前
计入 via；现 %ABDnn*% 开块吞至 %AB*%（含同行开闭），
块光圈入表判 unknown_aperture_shape，闭合余段同门插
回；无闭合不进状态维持旧口径，已入表条目保留。超长
编号同 ADD 口径跳过入表、块吞噬不变。

未知 % 前缀泛化拆行：弃用扩展命令（%IR/%IP/%OF/%IN/
%LN/%MI 等与未知代码）此前同行余段整吞、分行正常。
现两字母代码起、体内无 "%"、余段块首门同上者一律按
首个 "*%" 拆行，同行与分行等价；命令语义（旋转/极性/
偏移/镜像）仍不应用，与分行既有口径一致、不因拆行
新增猜测。%AM/%TF/%TA/%TD 排除在泛化外，保 RZ 体内
"%" 歧义门不被绕过。单字母/空代码不拆，维持披露。
无形状 "%ADD10*%" 由本泛化拆行救回余段、仍不入表。

宏 ADD 入表泛化：此前只有纯字母形状+逗号参数入表，
宏无参/宏名含数字符号/标准形状无参皆不入表，下游与
真未定义同判 undefined_aperture（已定义却报未定义，
口径不实；纯字母宏名又判 unknown_aperture_shape，同物
异判）。现形状/宏名（字母起，续字母数字 _.-）后参数
可缺省，一律入表：宏/O/P 判 unknown_aperture_shape，
C/R 无参判 unparsable_aperture_params，真未定义仍
undefined_aperture。无形状 "%ADD10*%" 不入表。

新增 SA pin（check4 +1，61→62）：
test_sa_multiline_macro_unknown_prefix_and_macro_add，
覆盖多行宏体误解析、%AB 块、同行开闭、无闭合维持
旧口径、未知前缀拆行、宏 ADD 入表判别。

## 2. 独立核验（协调方复跑，非自报）

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全 rc=0：
check1 26、check2 51、check3 60、check3_dedup 12、
check4 62、kicad 14、disposition 16、transform 8、
report_html/inject/attribute PASS、coverage audit rc=0，
其余 arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例与基线 61a0b46 同法序列化 cmp：git archive 基线
与当前树各跑 cli 四检查好样本（剥路径字段、sort_keys），
四文件逐字一致，无 malformed 键：check1 36B
6450e7e92915…、check2 1095B 75aeab6c6f98…、check3
344B 74c509188ae4…、check4 6365B f3ad7ac83809…
（本轮序列化口径，基线与当前同法，不跨轮比字节数）。

## 3. 下轮提案（SB，队列 H step 99）

弃用扩展命令语义评估：%IR/%IP/%OF/%IN/%MI 等拆行后
语义仍不应用（旋转/极性/偏移/镜像），合成量化其对
对账的影响，应用或维持披露给理由；%AB flash 几何
边界（块内图元与 flash 点的对账口径、嵌套 %AB、
%AB 内 SR/region）；单行 %AM 歧义（宏体同行含 "*%"
与余段链式、宏名含特殊字符）；顺带钻孔直径非正降级
（T1C0/T1C-0.5 现仍入工具表，RT 交叉验证残留，未做）：
diameter <= 0 不入表、点直径降级披露。合成量化、pin
+ 计数对账，两提交，no push。
