# Round XP 报告（queue H step 243）

基线 `b027da2`，代码提交 `66bef32`（4 文件 +555/−114），
本报告为第二提交。提交版树为 `git archive 66bef32`。

## 1. footprint model 路径组合记号/变体选择符形态

合成证明改前真洞：孤儿组合记号（类别 Mn/Mc/Me
位于路径/段首、分隔符/点/空白后无基字）、变体
选择符（U+FE00..U+FE0F、U+E0100..U+E01EF）挂
ASCII 字母数字后或重叠 VS，与字面路径同零计数
静默——渲染不可见、跨机规范化（NFC/NFD）后与
字面路径不可区分，模型文件声明偏差无从归因。

现逐字计一入 `footprint_unknown_count`：记号前
字缺失/为 `/`、`\`、`.` 或空白计一，VS 前字为
ASCII 字母数字或 VS 本身计一（键帽序列数字/#/*
+VS16+U+20E3 豁免）。有基字组合序列合法零计不
收紧：分解式 café、天城文/泰文记号、emoji+VS16、
CJK+IVS、叠加音符。叠孤儿记号只首字计一；点后
孤儿污染扩展名逐项叠加共二；路径畸形只计路径
一，重复 model 逐个判。只入披露账、非 finding。

## 2. 板框图形图元 uuid 必备性

合成证明改前真洞：XN/XO 只扩标注，板框图形图元
（gr_line/gr_rect/gr_arc/gr_circle/gr_poly/
gr_curve 及 fp_ 同族）缺 uuid、空/数值 uuid 值槽
与 KiCad 写出全形态同零计数静默，图元身份声明
缺失无从归因。

现缺失计一入 `board_edge_unknown_count`，值槽同
WE 标注口径深核：只认单非空非数值字符串 token，
缺值/空/纯数值计一、多余逐个计、重复计一且内部
照核（空/畸形在场不叠加缺失）；非 Edge.Cuts 不
计数，段表不变；旧版/第三方缺 uuid 只计披露
unknown、非 finding。

既有 fixture 更新注明：canonical 全形态补 uuid
保原计数（VS/WJ/WN/WR/WV/WW/WX/WY/WZ/XA 共
45 处，占位值 "t-xp" 跨 fixture 复用——uuid 唯
一性不在判定口径内，只核在场与值槽形态）；裸/
畸形计数案期望 +缺 uuid 逐项注明（VT 7→11、
6→9，VU 5→7、2→3、6→8，VS 10→15，VX 3→8、
2→4，VY 7→10、4→6，VZ 4→6、4→5，VZ/VY 残留
1→2、2→3，WA/VZ 残留 9→10，WV 4→6、2→3、
5→8、2→3，WW 5→8 两案、3→6，WX 裸 curve
3→4、4→5、fp 裸 3→4）；SHT40 两 fixture 板框
gr_rect 缺 uuid 入 summary 披露一（原 fixture 不
改，期望更新）。

## 3. anchor rect × gr_arc fill solid NE 偏移

几何 sound pin（WZ 为同锚同图元 SW 面、XO 为同
锚 gr_circle NE 面，本轮 NE 镜像防方向符号漂
移）：矩锚 30x10（x-15..15/y-5..5）+ NE 偏移四
分之一弧 center (30,20) r10 描边宽 2 fill solid，
扇区在圆心 NW 象限。西/北端帽舌尖、对角外壁舌
尖、锚西/南舌尖精确 0.5，圆心与扇区内舌负 gap
（实心证据），宽描边 4 西舌外移、零宽 solid 仍
成扇区（西舌 1.5、圆心负 gap），旋转 90° 矩转
竖弧随转至 NW。舌探针为异网（VCC）半径 2 圆对
GND 铜最小 gap。元素 type/端帽/矩外廓逐项断
言，文件解析零 unknown 多元素。

## 4. XO 交叉验证窄残留

三项全落地：Cn 口径句明示（kicad.py 注释 +
README 畸形披露节：Cn 按运行时 Unicode 版本判
定，旧运行时未收录的新分配字符在旧运行时计披
露、新运行时合法零计，跨版本差异只入披露账；
非字符永不分配恒 Cn）；Cn 用例永 Cn 优先（非字
符 U+FFFF/U+FDD0/U+1FFFE 为主 pin，U+0378/
U+0530 版本相关 pin 在后并注版本口径）；尾私有
区污染扩展名叠加注释 + 异网 tongue 探针注释
（XO check3 用例头与本轮 §3 同口径）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 166→167 / check4 132 / kicad
183→185，总函数 813→816，coverage audit rc=0。
结案门：提交版树 `git archive 66bef32` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. XQ 提案

KiCad footprint model 路径 Windows 保留设备名/
尾随点形态完整性披露 + 板框标注 render_cache
必备性披露 + check3 anchor circle 与 gr_arc fill
solid NE 偏移舌形 gap，三面实质复核。
