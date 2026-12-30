# Round ZT 报告（queue H step 299）

基线 `75d072b`，代码+测试+README 提交
`03ef33c`（4 文件 +565/−2），本报告为末
提交。提交版树为 `git archive 03ef33c`。

## 1. footprint model 路径段首谚文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首谚文（音节块/兼容
字母/分解字母）为标识符字面形态合法零计
（`모델.step`、`dir/모델/c.step`、单字基
名 `모.step`、`${FOO}/모델.step`），兼容
字母/分解字母字面合法；不设段首字符账、
不与段首合并账双计（口径同 YZ/ZA/ZB/ZC/
ZD/ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/
ZQ/ZR/ZS），段首连字符/竖线/裸 $ 各入本
账一不因谚文漂移，孤儿组合记号段首照孤儿
账计一，全角空格 U+3000 与 NBSP 照空白
账计一。基名 `모델`/`모` 无扩展名账计一、
尾随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠加，
重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径
注释），既有期望无更新。README 账目枚举
补段首谚文口径。

## 2. 板框标注 dimension 重复 orientation 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZH 重复 orientation 基
础口径的仲裁扩展面）。首 orientation 畸
形时重复合法 orientation 不救必备性：首
空/首畸形值/首超一整圈/首多余 token/首
嵌套 + 重复合共二（首必备性或内部一与重
复一）；重复 orientation 内部照核叠加：
inf/nan/溢出指数/畸形字符串/超一整圈各
共二（重复一与内部一），字符串数值/整圈
界重复只计重复一（既有数值/角度口径）。
三重复二，双畸形重复共四，aligned 型重复
orientation 错挂逐个计（单错挂一、重复共
三对照），orthogonal 缺 orientation 必备
性一对照。gr_text_box/fp_text_box 直挂
orientation 逐个计一入板框账、重复共二，
footprint 账不计。无代码改动，pin 防仲裁
判定漂移。既有期望无更新。

## 3. anchor rect × gr_poly SW 偏移

几何精确 pin（YS NW 纵轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/ZR/ZS 精
确口径；rect×gr_poly 四向闭合）：矩锚
30x10 + SW 偏移方块 gr_poly 四点
(-16.5,-6.5)..(-26.5,-16.5) 描边宽 2 fill
solid，实心外廓 -27.5..-15.5/-17.5..-5.5。
内存元素精确十（矩锚 Polygon + 方块面
Polygon + 四边描边 Polygon/Circle 交替，
type 序与逐元素包围盒逐项断言），南/西/
北/东舌心、锚顶/东舌心精确 0.5，块心实
心精确 -2，矩判别探针锚角 (-15,-5) 精确
-2（oval 锚则正小量）；fill none 精确九
元素、腔心舌 2.0 对照；宽描边 4 南舌外移
精确 0.5、原舌心精确 -0.5，零宽 solid 精
确二元素、南舌 1.5、块心 -2，旋转 90°
块随转至 SE（南舌 0.5、块心 -2，矩锚转
竖底舌 0.5，旋转后元素数/type 序/锚与块
面包围盒逐项断言）。文件解析同 mm 几何
（size 0.762x0.254、方块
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
check2 69 / check3 222→223 / check4 132 /
kicad 298→300，总函数 984→987。结案门：
提交版树 `git archive 03ef33c` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZU 提案

KiCad footprint model 路径段首西里尔形态
（西里尔标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复
leader_length 节点内部完整性披露 +
check3 anchor rect 与 gr_circle SW 偏移舌
形 gap 精确 pin（rect×gr_circle 四向闭
合），三面实质复核。
