# Round XQ 报告（queue H step 244）

基线 `a5d0ccf`，代码提交 `8473f20`（4 文件 +640/−164），
本报告为第二提交。提交版树为 `git archive 8473f20`。

## 1. footprint model 路径 Windows 保留设备名/尾随点形态

合成证明改前真洞：CON.step/NUL.wrl/COM1.step 等保留
设备名主干（任意扩展名、大小写不敏感）、dir/CON/a.step
目录段、dir./a.step 段尾随点与合法相对路径同零计数
静默——Win32 打开时保留名绑设备、段尾随点被剥离，
模型文件声明在 Windows 上不可复现、偏差无从归因。

现逐段计一入 `footprint_unknown_count`：段主干（首点
前、剥尾随点/空格后）大写在 CON/PRN/AUX/NUL/COM1-9/
LPT1-9 集内计一（上标数字 COM¹/LPT² 等 Win32 同认保
留、归一后判；COM10/console 等近名合法不收紧；
CONIN$/CONOUT$ 含裸 $ 已由变量账计一、不另设保留账
双计）；段以点结尾且非 ./.. 点段计一（尾段 a.step.
与扩展名账逐项叠加共二，CON. 保留+尾随点+扩展名共
三）。与既有各账逐项叠加不合并。只入披露账、非
finding。既有 fixture 更新注明：XK 合法例 a.../b.step
段尾随点入新账，改 a..b/b.step 保合法口径。

## 2. 板框标注 render_cache 必备性

合成证明改前真洞：gr_text/fp_text/gr_text_box/
fp_text_box 及 dimension 嵌套 gr_text 全形态缺
render_cache 零计数静默（WF 只核在场内部），标注字
形缓存声明缺失无从归因。

现缺失计一入 `board_edge_unknown_count`（空/畸形在场
只计内部畸形不叠加缺失、重复计一且内部照核），非
Edge.Cuts 不计数，条数/段表不变；旧版/第三方缺
render_cache 只计披露 unknown、非 finding（同 XN/XO
uuid 口径）。

既有 fixture 更新注明：canonical 全形态补 render_cache
保原计数（新增行 94 处含本轮新用例，property 内
effects 误插四处已 revert）；裸/畸形计数案期望 +缺
render_cache 逐项注明（WA 20→22、WA/VZ 10→11、
WB 13→14 与 9→13、WG/WH 4→5、7→8、3→4、2→3、
WI 2→3、WJ 3→4、WQ 1→2 三案与 3→5、WS 7→9、
WS/Kimi 1→2 与 4→5、WT 3→5 与 5→6、XN 裸案
2→3 与 3→4、XO 裸案 4→5）。

## 3. anchor circle × gr_arc fill solid NE 偏移

几何 sound pin 锁定（XD 为同锚同图元 SW 面、XP 为
rect 锚同图元 NE 面，本轮 NE 镜像防方向符号漂移）：
锚圆短边半径 5 + NE 偏移四分之一弧 center (30,20)
r10 描边宽 2，实心扇区填腔（扇区在圆心 NW 象限）。
硬编码坐标推导：端帽半径 1、舌探针半径 2，西端帽舌
心 (16.5,20) 距帽心 (20,20) 为 3.5-1-2=0.5；北端
帽舌心 (30,33.5) 同理 0.5；对角外壁舌心圆心 +
(-13.5,+13.5)/sqrt2 距外缘 r11 为 13.5-11-2=0.5；
锚圆底/西舌心 (0,-7.5)/(-7.5,0) 距锚圆边 0.5；圆
心与扇区内舌负 gap（实心证据，fill none 腔舌约
6.988 对照）。舌探针为异网（VCC）半径 2 圆对 GND
铜最小 gap。宽描边 4 西舌外移、零宽 solid 仍成扇
区，旋转 90° 弧随转至 NW。元素 type/端帽/锚圆逐项
断言，文件解析零 unknown。

## 4. XP 交叉验证窄残留

三项全落地：键帽豁免收窄只认 VS16（VS15/IVS 夹键帽
基字与 U+20E3 间照计一，pin 于 §1 用例）；Mc 基字口
径明示（间距组合记号同 Mn/Me 须基字，段首/点后孤儿
计一、叠 Mc 只首字计一、有基字合法，注释 + pin）；
uuid 深核重复路径注释（图形 uuid 重复不走跳过分支、
首/重复逐个深核，重复账与值槽账叠加，pin 于 §2
用例）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 167→168 / check4 132 / kicad
185→187，总函数 816→819，coverage audit rc=0。
结案门：提交版树 `git archive 8473f20` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. XR 提案

KiCad footprint model 路径段长/总长上限形态完整性披
露 + 板框标注 effects font face/thickness 必备性披
露 + check3 anchor oval 与 gr_arc fill solid NE 偏
移舌形 gap，三面实质复核。
