# Round XO 报告（queue H step 242）

基线 `1531d8b`，代码提交 `d744ec7`（4 文件 +377/−33），
本报告为第二提交。提交版树为 `git archive d744ec7`。

## 1. footprint model 路径私有区/未分配码点形态

合成证明改前真洞：XN 只计 Cc/Cf，私有区字符（类别
Co，U+E000/U+F8FF 及补充私有区平面 U+F0000/
U+10FFFD）与未分配码点/非字符（类别 Cn，U+0378/
U+0530/U+FFFF/U+FDD0/U+1FFFE）与字面路径同零计数
静默，无标准字形/语义的路径声明跨机不可复现、偏差
无从归因。

现同账逐字计 `footprint_unknown_count`（类别扩
Cc/Cf/Co/Cn 且非空白；Cn 按本机 Unicode 版本判定，
新版新分配字符只计披露不误判非法）；可打印已分配
非 ASCII（中文/café/emoji/希腊字母）仍合法零计，
与扩展名/百分号/控制字符账逐项叠加不合并（尾私有
区污染扩展名共二、私有区+坏扩展名共二），路径畸形
只计路径一，重复 model 逐个判。只入披露账、非
finding。

## 2. gr_text_box/fp_text_box uuid 必备性

合成证明改前真洞：XN 只扩 gr_text/fp_text，板框
gr_text_box/fp_text_box 全形态缺 uuid 与 KiCad 写出
全形态同零计数静默，标注身份声明缺失无从归因。

现缺失计一入 `board_edge_unknown_count`（WS
start/end/effects 必备集扩 uuid；空/畸形 uuid 在场
只计值槽畸形不叠加缺失、重复计一且内部照核、重复
text_box 逐个判、非 Edge.Cuts/无 layer 不计数）；
旧版/第三方缺 uuid 只计披露 unknown、非 finding。

既有 fixture 更新注明：canonical 补 uuid 全形态
15 处保原计数（WI/WM/WN/WR/WS，占位值 "t-xo" 跨
fixture 复用——uuid 唯一性不在判定口径内，只核在场
与值槽形态）；WG/WH 畸形案各 +缺 uuid 一（3→4/
6→7/2→3/1→2）；WS 必备性案 gr 缺四/fp 缺三共五
→七、空/重复案六→八。

## 3. anchor rect × gr_circle fill solid NE 偏移

几何 sound pin（WY 为同锚同图元 SW 面、XN 为
circle 锚同图元 NE 面、XK 为 oval 锚 gr_rect NE
面，本轮 NE 镜像防方向符号漂移）：矩锚 30x10
（x-15..15/y-5..5）+ NE 偏移圆盘 center
(21.5,11.5) r5 描边宽 2 fill solid，盘北/东舌尖、
矩底/西舌尖精确 0.5，盘心负 gap（fill none 环心
舌 2.0 对照），宽描边/零宽成盘 r5/旋转 90° 矩转竖
盘随转至 NW，元素 type/盘心半径/矩外廓极值断言，
文件解析零 unknown 二元素。

## 4. XN 交叉验证窄残留

四项全落地：ZWJ（U+200D，Cf）emoji 序列文件名不
豁免 pin（连接符逐个计披露、emoji 本体合法零计）；
Cc/Cf 覆盖边界与 isspace 耦合注释（非空白门控只为
避免与 XM 空白账双计，Cs 代理项 UTF-8 解码不可
达）；README 畸形披露节同步 uuid 必备性口径；
fixture 复用 uuid 占位说明（见 §2）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 165→166 / check4 132 / kicad
181→183，总函数 810→813，coverage audit rc=0。
结案门：提交版树 `git archive d744ec7` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XP 提案

KiCad footprint model 路径组合记号/变体选择符形态
完整性披露 + 板框图形图元（gr_line/gr_arc/gr_circle
等）uuid 必备性披露 + check3 anchor rect 与 gr_arc
fill solid NE 偏移舌形 gap，三面实质复核。
