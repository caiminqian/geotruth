# Round XR 报告（queue H step 245）

基线 `80cce90`，代码提交 `1b6dc6a`（6 文件
+532/−145），本报告为第二提交。提交版树为
`git archive 1b6dc6a`。

## 1. footprint model 路径段长/总长上限形态

合成证明改前真洞：单段 256 字节、总长 312 字
路径全零计数静默——常见文件系统单分量上限
255 字节、Win32 MAX_PATH 260（含终止符、可用
259 字）下模型文件声明不可落盘/打开，偏差无
从归因。

现逐项计一入 `footprint_unknown_count`：单段
UTF-8 字节数 >255 逐段计一（多字节文件名按字
节更早触限，é×125+.step=255 字节合法、é×126
计一），字面总长 >259 计一，逐项叠加不合并
（dir/ 超长尾段段账+总账共二，双超长段共
三）；界内（255 字节段、259 字总长）合法不收
紧，变量占位按字面长度计（展开长度不可知）。
只入披露账、非 finding。

## 2. 板框标注 effects font face/thickness 必备性

合成证明改前真洞：font 只挂 size、face+size、
size+thickness 全零计数静默（XM 只扩 size 必
备），字体名/笔画宽声明缺失无从归因。

现非空 font 缺 face/thickness 逐个计一入
`board_edge_unknown_count`（空 font 已计一不叠
加、畸形 face/thickness 在场只计值槽畸形不叠
加缺失、重复 font/effects 逐个判），非
Edge.Cuts 不计数，条数/段表不变；
bold/italic/line_spacing/color 可选不虚构。
旧版/第三方缺失只计披露 unknown、非 finding。

既有 fixture 更新注明：canonical 全形态补
face/thickness 保原计数（test_kicad 98 处
`(font (size 1 1))`、check1/check2 各一处
1.27 形态及 WB/WC/WG/WH/WI/WN 合法形态）；
裸/畸形计数案期望 +缺 face/thickness 逐项注
明（WB 14→15、WG/WH size 畸形案 3→5、XM
各案 1→2/1→3/2→4 与重复案 2→3）。

## 3. anchor oval × gr_arc fill solid NE 偏移

几何 sound pin 锁定（XE 为同锚同图元 SW 面、
XQ 为 circle 锚同图元 NE 面，本轮 NE 镜像防
方向符号漂移）：横胶囊 30x10 + NE 偏移四分
之一弧 center (30,20) r10 描边宽 2，实心扇
区填腔（扇区在圆心 NW 象限）。硬编码坐标推
导：端帽半径 1、舌探针半径 2，西端帽舌心
(16.5,20) 距帽心 (20,20) 为 3.5-1-2=0.5；
北端帽舌心 (30,33.5) 同理 0.5；对角外壁舌
心圆心 + (-13.5,+13.5)/sqrt2 距外缘 r11 为
13.5-11-2=0.5；胶囊底/西舌心
(0,-7.5)/(-17.5,0) 距胶囊边 0.5；圆心与扇
区内舌负 gap（实心证据，fill none 腔舌约
6.988 对照）。舌探针为异网（VCC）半径 2 圆
对 GND 铜最小 gap。宽描边 4 西舌外移、零宽
solid 仍成扇区，旋转 90° 弧随转至 NW。元素
type/端帽/胶囊包围盒逐项断言，文件解析零
unknown。

## 4. XQ 交叉验证窄残留

五项全落地：render_cache 写出条件核官方明示
（官方 writer/格式文档：可选节点、仅 outline
非 stroke 字体写字形轮廓缓存，默认 KiCad
stroke 字体缺失为官方合法形态；本账披露口径
宽于写出条件、缺失照计一，注释两处 + README
+ pin）；上标只认 ¹²³ 明示+pin（COM⁴ U+2074
不归一不计保留、COM³ 照计）；纯点段豁免明示
+pin（./.. 豁免尾随点、.. 上跳账不双计、...
三点段照计）；保留名集与上标归一表提模块级
常量 `_MODEL_RESERVED_SEGMENTS`/
`_MODEL_SUPERSCRIPT_DIGITS`；WJ 期望变更注释
（effects 内 hide 案 3→4 分解：hide 畸形+多余
二 + 缺 font 一 XM + 缺 render_cache 一 XQ）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 168→169 / check4 132 / kicad
187→189，总函数 819→822，coverage audit rc=0。
结案门：提交版树 `git archive 1b6dc6a` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. XS 提案

KiCad footprint model 路径 Windows 非法字符
（<>:"|?*）形态完整性披露 + 板框标注 effects
justify 必备性披露 + check3 anchor rect 与
gr_poly fill solid NE 偏移舌形 gap，三面实质
复核。
