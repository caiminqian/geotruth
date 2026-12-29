# Round XN 报告（queue H step 241）

基线 `e7f521d`，代码提交 `21c87dc`（4 文件 +478/−108），
本报告为第二提交。提交版树为 `git archive 21c87dc`。

## 1. footprint model 路径控制/格式字符与非 ASCII 形态

合成证明改前真洞：XM 只计空白类控制字符（制表/换行
等），非空白 C0/DEL/C1 控制字符与零宽/BOM 等格式字符
与字面路径同零计数静默，模型文件声明不可见偏差无从
归因。

现逐字计 `footprint_unknown_count`：Unicode 类别
Cc/Cf 且非空白者逐个计（空白类控制字符已由 XM 空白
账计、不双计）；可打印非 ASCII（中文/café/emoji 文件
名）为合法 UTF-8 路径形态不收紧零计数，NBSP/全角空
格等非 ASCII 空白已由 XM 空白账计。与扩展名/变量/
目录/协议/百分号账逐项叠加不合并（尾控制字符污染扩
展名共二、控制+坏扩展名共二），路径畸形只计路径一，
重复 model 逐个判。只入披露账、非 finding。

## 2. dimension 嵌套 gr_text uuid 必备性

合成证明改前真洞：WE 只核在场 uuid 值槽，板框
dimension 嵌套 gr_text 缺 uuid 与 KiCad 写出全形态同
零计数静默，标注身份声明缺失无从归因。

现缺失计一入 `board_edge_unknown_count`（共享
gr_text/fp_text 口径同 WT at/effects，顶层同判；空/畸
形 uuid 在场只计值槽畸形不叠加缺失、重复计一且内部
照核、重复 gr_text 逐个判、显式非 Edge.Cuts 嵌套整
段不核、无 layer 继承照核）；旧版/第三方缺 uuid 只计
披露 unknown、非 finding。text_box uuid 必备性不在本
轮（WS 三节点口径不变）。

既有 fixture 更新注明：canonical 补 uuid 全形态 101
处保原计数（WA–XM 共 37 用例），空 gr_text 计三→四
（文本缺失 + at/effects/uuid 必备性，WS 残留用例）。

## 3. anchor circle × gr_circle fill solid NE 偏移

几何 sound pin（VD 为同锚同图元 fill none 面、XM 为
oval 锚同图元 NE 面、XL 为同锚 gr_rect NE 面，本轮
NE 镜像防方向符号漂移）：锚圆短边半径 5 + NE 偏移
圆盘 center (21.5,11.5) r5 描边宽 2 fill solid，盘
北/东舌尖、锚圆底/西舌尖精确 0.5，盘心负 gap
（fill none 环心舌 2.0 对照），宽描边/零宽成盘 r5/
旋转 90° 至 NW 锚圆不变，元素 type/圆心半径/包围盒
断言，文件解析零 unknown 二元素。

## 4. XM 交叉验证窄残留

三项全落地：%2520 双重编码 pin（只计首层 %25 一序
列）；seen/font_seen 不叠加注释（畸形 size/font 在场
只计值槽畸形、不叠加缺失，节点整体缺失才计必备性）；
hide/justify + 完整 font/size 并存零计数断言。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 164→165 / check4 132 / kicad
179→181，总函数 807→810，coverage audit rc=0。
结案门：提交版树 `git archive 21c87dc` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XO 提案

KiCad footprint model 路径私有区/未分配码点形态完整
性披露 + 板框 gr_text_box/fp_text_box uuid 必备性披
露 + check3 anchor rect 与 gr_circle fill solid NE
偏移舌形 gap，三面实质复核。
