# Round ZR 报告（queue H step 297）

基线 `df4b4fb`，代码+测试+README 提交
`938c642`（4 文件 +524/−2），本报告为末
提交。提交版树为 `git archive 938c642`。

## 1. footprint model 路径段首汉字形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首汉字为 CJK 标识符字
面形态合法零计（`模型.step`、
`dir/模型/c.step`、`中文模型.step`、单字基
名 `模.step`、`${FOO}/模型.step`），假名/
谚文/CJK 扩展 B 字面合法；不设段首字符
账、不与段首合并账双计（口径同 YZ/ZA/ZB/
ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/ZM/ZN/
ZO/ZP/ZQ），段首连字符/竖线/裸 $ 各入本账
一不因汉字漂移，全角空格 U+3000 与 NBSP
照空白账计一。基名 `模型`/`模` 无扩展名账
计一、尾随空格/首空格/尾随点照计一，与绝
对/UNC/盘符/scheme/%VAR%/glob/保留名/空
段/扩展名/内部点段/上跳/8.3 别名逐项叠
加，重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径注
释），既有期望无更新。README 账目枚举补段
首汉字口径。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZF 重复 pts 基础口径的
仲裁扩展面）。首 pts 畸形时重复合法 pts 不
救必备性：首空/首单点 + 重复合共二（首必
备性一与重复一），首畸形 xy + 重复合共三
（畸形一、必备性一、重复一），首未知子节
点/首三点过量 + 重复合共二；重复 pts 内部
照核叠加：xy 多余 token/嵌套 pts/裸标量/
三点过量/inf/溢出指数各共二（重复一与内
部一）。四重复三，orthogonal 型重复一（缺
orientation 另计一共二对照）。
gr_text_box/fp_text_box 直挂 pts 逐个计一入
板框账、重复共二，footprint 账不计。无代码
改动，pin 防仲裁判定漂移。既有期望无更新。

## 3. anchor oval × gr_poly NE 偏移

几何精确 pin（ZQ SE 纵轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ 精确口
径）：横胶囊 30x10 + NE 偏移方块 gr_poly
四点 (16.5,6.5)..(26.5,16.5) 描边宽 2 fill
solid，实心外廓 15.5..27.5/5.5..17.5。内存
元素精确十（胶囊 Polygon + 方块面 Polygon
+ 四边描边 Polygon/Circle 交替，type 序与
逐元素包围盒逐项断言），北/东/南/西舌心、
胶囊顶/西端帽舌心精确 0.5，块心实心精确
-2，oval 判别探针 (15,-5) 正小量；fill
none 精确九元素、腔心舌 2.0 对照；宽描边
4 北舌外移精确 0.5、原舌心精确 -0.5，零宽
solid 精确二元素、北舌 1.5、块心 -2，旋转
90° 块随转至 NW（北舌 0.5、块心 -2，胶囊
转竖底舌 0.5，旋转后元素数/type 序/胶囊与
块面包围盒逐项断言）。文件解析同 mm 几何
（size 0.762x0.254、方块
0.4191/0.1651..0.6731/0.4191、描边宽
0.0508）零 unknown、精确十元素并补北/东舌
与文件分支包围盒精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 220→221 / check4 132 /
kicad 294→296，总函数 978→981。结案门：
提交版树 `git archive 938c642` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZS 提案

KiCad footprint model 路径段首假名形态（假
名标识符式段首，段首合并账口径）完整性披
露 + 板框标注 dimension 重复 height 节点内
部完整性披露 + check3 anchor oval 与
gr_poly SW 偏移舌形 gap 精确 pin（oval×
gr_poly 四向闭合，同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR 精确
口径），三面实质复核。
