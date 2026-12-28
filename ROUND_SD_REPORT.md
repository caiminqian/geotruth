# Round SD 报告（队列 H step 101）

基线 HEAD e5635bf（Round SC 报告）。代码提交 55b40b2
（本报告单独提交，no push）。任务三项（SC §3 提案）
+ 追加一项（SC 交叉验证 %AM 前瞻）：钻孔非数值重
定义一致性、%AB 无闭合块光圈 flash 边界、%AM 前
瞻门字行误判量化、闭合宏首个体行坐标强 pin。合成
证明先行，改前实测三洞坐实。

## 1. 改动（代码提交 55b40b2）

钻孔非数值重定义移除旧条目：改前 T1Cabc/T1C/T1C.
不匹配工具正则、重定义沿用旧直径 0.5，与 SC 畸形
（inf/超界/不完整指数）移除口径不一致。现工具正则
同匹配 C 后非数值起形态（捕获组为空），统一移除、
点 diameter=None 既有降级，其后正直径重定义恢复，
首定义非数值同降级，同行多定义按顺序处理。合法
Excellon 形态门：工具选择行 T1 无 C 不匹配不误移
除，注释内 T1Cabc 已剥离，T1C.5/T1C0.5F00S00 保
持入表。

%AB 无闭合块光圈 flash 边界（定义成立+未闭合披
露）：改前无闭合块光圈已入表（flash 判 unknown_
aperture_shape、via 入账）、块内几何按旧口径进板
上几何（如块内坐标 (3,4) 入账），且零披露，幻影
图元无从归因。现保留定义成立口径（不吞至 EOF、
不改 flash 判定），逐块计数进 unreconciled_counts
动态键 unclosed_aperture_blocks；闭合块不计数，嵌
套缺闭合按净未闭合块数计（同行多开拆行重处理防
重计数，pin 覆盖同行/分行嵌套与少闭合形态）。

%AM 前瞻门字行误判量化+窄修：改前 Xnote/Dnote/
Gnote 类非规范宏体行单字母即触发前瞻门判无闭合，
后续注释内几何字样泄漏幻影 via (3,4)。现门字须成
真命令形态（% 两字母、G/D/M 后随数字、X/Y/I/J 后
随数值）才触发，非规范宏体行不误判、吞噬至真终
结。量化边界：G04/X 数值类真命令形态宏体行（次
行起）与未闭合后真命令不可区分，仍触发门、注释
几何仍泄漏，pin 住明示，不猜。

追加（SC 交叉验证）：闭合宏首个体行即坐标行强
pin——体内 X300000Y400000D03 不入账、块后坐标
(1,2) 正常。机制注：line_index 读行后已自增，原
前瞻切片 logical_lines[line_index:] 本不含当前行；
实现为首个体行豁免门判定（首行含 "*%" 判闭合保
SA 注释行闭合+余段口径，首行 % 扩展命令仍触发门
保未闭合后 %ADD 救援，首行真坐标+次行真命令仍
判无闭合保 SC pin），而非字面切片 +1（字面 +1 会
跳过首行闭合判定、误伤 SA 注释行闭合形态，实测
坐实后改首行特殊判定）。

新增 SD pin（check4 +1，64→65）：
test_sd_drill_nonnumeric_ab_unclosed_and_am_gate，
覆盖四项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 65、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线、改后同法序列化 cmp：cli 四
检查好样本（剥路径字段、sort_keys）四文件逐字
一致，无 malformed 键：check1 16B
6e96a492bc9f…、check2 1135B 1fb690f46b9b…、
check3 322B b70c1afcdc8f…、check4 6090B
8cf113fa9d54…（本轮剥路径口径，改前/改后同法；
与 SC 报告字节数口径不同、不可跨轮比）。

## 3. 下轮提案（SE，队列 H step 102）

%AM 未闭合披露计数（与 SD %AB unclosed_aperture_
blocks 同口径，unclosed_macro_blocks 动态键，含
首行豁免后仍判无闭合的量化）；钻孔工具定义其余
参数（F/S 进给转速畸形、T..C 直径后尾随垃圾）边
界；%AM 次行起真命令形态宏体行泄漏的披露计数评
估。合成量化、pin + 计数对账，两提交，no push。
