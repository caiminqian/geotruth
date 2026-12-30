# Round ZW 报告（queue H step 302）

基线 `0dfc6b7`，代码+测试+README 提交
`58b2dfd`（4 文件 +544/−2），本报告为末
提交。提交版树为 `git archive 58b2dfd`。

## 1. footprint model 路径段首希伯来形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首希伯来（字母/尾形/
表意形式）为标识符字面形态合法零计
（`מודל.step`、`dir/מודל/c.step`、单字基名
`מ.step`、`${FOO}/מודל.step`），尾形/表意
形式/组合记号后置字面合法；不设段首字符
账、不与段首合并账双计（口径同 YZ/ZA/ZB/
ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/ZM/ZN/
ZO/ZP/ZQ/ZR/ZS/ZT/ZU/ZV），段首连字符/竖
线/裸 $ 各入本账一不因希伯来漂移，希伯来
组合记号段首照孤儿账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名
`מודל`/`מ` 无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字 `מודלמו~1` 计一、七字 `מודלמוד~1` 合
法零计对照），重复 model 逐个判。只入披
露账、非 finding。无代码改动（仅混合分隔
账处口径注释），既有期望无更新。README
账目枚举补段首希伯来口径。

## 2. 板框标注 dimension 重复 height 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZG/ZS 重复 height 口径
的类型/错挂扩展面）。aligned/orthogonal
重复 height 只计重复一（必备槽在场，三重
复二）；radial/leader/diameter 的 height
为非专属槽逐节点计一、重复另计一（单挂
一、重复共三、三重复共五），center 在其单
基线一上同口径叠加（单挂共二、重复共
四）；重复内部照核叠加：空/畸形重复在错挂
与重复外另计一（共四/双畸形共五），字符串
数值重复只计错挂与重复共三（既有数值口
径）。非 Edge.Cuts dimension 重复 height
不计条数不计数。gr_text/fp_text 直挂
height 逐个计一入板框账、重复共二；
property 直挂入 footprint 账逐个计一；
footprint 内 dimension 本体入 footprint
账一、重复 height 不另计。无代码改动，pin
防仲裁判定漂移。既有期望无更新。

## 3. anchor rect × gr_rect SW 偏移

几何精确 pin（XT 同锚同图元 NE 偏移面双轴
镜像、WX 同几何弱断言强化面）：矩锚 30x10
+ SW 偏移矩 (-26.5,-16.5)..(-16.5,-6.5)
描边宽 2 fill solid，实心外廓
-27.5..-15.5/-17.5..-5.5。内存元素精确二
（锚 Polygon + 块 Polygon，type 序与包围
盒逐项断言），南/西/锚顶/锚东舌精确 0.5，
块心与锚角 (-15,-5) 精确 -2；fill none 腔
心舌 2.0 对照；宽描边 4 南舌外移精确
0.5、原舌精确 -0.5，零宽 solid 仍成块二
元素、南舌 1.5、块心 -2，旋转 90° 块随转
至 SE（外廓 x5.5..17.5/y-27.5..-15.5）、
东舌/锚顶舌精确 0.5、块心 -2。文件解析同
mm 几何（size 0.762x0.254、矩 start
(-0.6731,-0.4191) end (-0.4191,-0.1651)、
描边宽 0.0508）零 unknown、精确二元素，
包围盒与南/西舌、块心探针精确断言。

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
check2 69 / check3 225→226 / check4 132 /
kicad 304→306，总函数 993→996。结案门：
提交版树 `git archive 58b2dfd` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZX 提案

KiCad footprint model 路径段首阿拉伯形态
（阿拉伯标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复
orientation 节点内部完整性披露 + check3
anchor rect 与 gr_line SW 偏移舌形 gap 精
确 pin，三面实质复核。
