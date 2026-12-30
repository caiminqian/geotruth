# Round ZS 报告（queue H step 298）

基线 `49f1095`，代码+测试+README 提交
`573a362`（4 文件 +535/−2），本报告为末
提交。提交版树为 `git archive 573a362`。

## 1. footprint model 路径段首假名形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首假名（片假名/平假
名/半角假名）为标识符字面形态合法零计
（`モデル.step`、`dir/モデル/c.step`、单字基
名 `モ.step`、`${FOO}/モデル.step`），长音符/
中点字面合法；不设段首字符账、不与段首合
并账双计（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/
ZG/ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR），
段首连字符/竖线/裸 $ 各入本账一不因假名
漂移，孤儿组合记号段首照孤儿账计一，全角
空格 U+3000 与 NBSP 照空白账计一。基名
`モデル`/`モ` 无扩展名账计一、尾随空格/首
空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加，重复 model
逐个判。只入披露账、非 finding。无代码改
动（仅混合分隔账处口径注释），既有期望无
更新。README 账目枚举补段首假名口径。

## 2. 板框标注 dimension 重复 height 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZG 重复 height 基础口径
的仲裁扩展面）。首 height 畸形时重复合法
height 不救必备性：首空/首畸形值/首零值/
首多余 token/首嵌套 + 重复合共二（首必备
性或内部一与重复一）；重复 height 内部照
核叠加：inf/nan/溢出指数/畸形字符串/负零
各共二（重复一与内部一），字符串数值重复
只计重复一（既有数值口径）。四重复三，双
畸形重复共四，orthogonal 型重复一（缺
orientation 另计一共二对照）。
gr_text_box/fp_text_box 直挂 height 逐个计
一入板框账、重复共二，footprint 账不计。
无代码改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. anchor oval × gr_poly SW 偏移

几何精确 pin（ZR NE 双轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR 精确口
径；oval×gr_poly 四向闭合）：横胶囊 30x10
+ SW 偏移方块 gr_poly 四点
(-16.5,-6.5)..(-26.5,-16.5) 描边宽 2 fill
solid，实心外廓 -27.5..-15.5/-17.5..-5.5。
内存元素精确十（胶囊 Polygon + 方块面
Polygon + 四边描边 Polygon/Circle 交替，
type 序与逐元素包围盒逐项断言），南/西/
北/东舌心、胶囊底/东端帽舌心精确 0.5，块
心实心精确 -2，oval 判别探针 (-15,5) 正小
量；fill none 精确九元素、腔心舌 2.0 对
照；宽描边 4 南舌外移精确 0.5、原舌心精
确 -0.5，零宽 solid 精确二元素、南舌
1.5、块心 -2，旋转 90° 块随转至 SE（南舌
0.5、块心 -2，胶囊转竖底舌 0.5，旋转后元
素数/type 序/胶囊与块面包围盒逐项断
言）。文件解析同 mm 几何（size
0.762x0.254、方块
-0.6731/-0.4191..-0.4191/-0.1651、描边宽
0.0508）零 unknown、精确十元素并补南/西
舌与文件分支包围盒精确断言。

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
check2 69 / check3 221→222 / check4 132 /
kicad 296→298，总函数 981→984。结案门：
提交版树 `git archive 573a362` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZT 提案

KiCad footprint model 路径段首谚文形态（谚
文标识符式段首，段首合并账口径）完整性披
露 + 板框标注 dimension 重复 orientation 节
点内部完整性披露 + check3 anchor rect 与
gr_poly SW 偏移舌形 gap 精确 pin，三面实
质复核。
