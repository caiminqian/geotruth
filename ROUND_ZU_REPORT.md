# Round ZU 报告（queue H step 300）

基线 `aec3ca6`，代码+测试+README 提交
`9e20899`（4 文件 +522/−2），本报告为末
提交。提交版树为 `git archive 9e20899`。

## 1. footprint model 路径段首西里尔形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首西里尔（俄文/乌克
兰文/扩展字母）为标识符字面形态合法零计
（`модель.step`、`dir/модель/c.step`、单字
基名 `м.step`、`${FOO}/модель.step`），扩
展字母字面合法；不设段首字符账、不与段首
合并账双计（口径同 YZ/ZA/ZB/ZC/ZD/ZE/
ZF/ZG/ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ/
ZR/ZS/ZT），段首连字符/竖线/裸 $ 各入本
账一不因西里尔漂移，西里尔组合记号段首照
孤儿账计一，全角空格 U+3000 与 NBSP 照
空白账计一。基名 `модель`/`м` 无扩展名账
计一、尾随空格/首空格/尾随点照计一，与绝
对/UNC/盘符/scheme/%VAR%/glob/保留名/
空段/扩展名/内部点段/上跳/8.3 别名逐项叠
加，重复 model 逐个判。只入披露账、非
finding。无代码改动（仅混合分隔账处口径
注释），既有期望无更新。README 账目枚举
补段首西里尔口径。

## 2. 板框标注 dimension 重复 leader_length 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZI 重复 leader_length
基础口径的仲裁扩展面）。首 leader_length
畸形时重复合法 leader_length 不救必备性：
首空/首畸形值/首零值/首负值/首多余
token/首嵌套 + 重复合共二（首必备性或内
部一与重复一）；重复 leader_length 内部照
核叠加：inf/nan/溢出指数/畸形字符串各共
二（重复一与内部一），字符串数值重复只计
重复一（既有数值口径）。双畸形重复共四，
orthogonal 错挂重复 leader_length 共三
（单错挂一对照），radial 缺 leader_length
必备性一对照。gr_text_box/fp_text_box 直
挂 leader_length 逐个计一入板框账、重复共
二，footprint 账不计。无代码改动，pin 防
仲裁判定漂移。既有期望无更新。

## 3. anchor rect × gr_circle SW 偏移

几何精确 pin（YU SE 纵轴镜像；rect×
gr_circle 四向闭合）：矩锚 30x10 + SW 偏移
圆盘 center (-21.5,-11.5) r5 描边宽 2 fill
solid，实心外缘 r6。内存元素精确二（矩锚
Polygon + 圆盘 Circle，包围盒/盘心/半径逐
项断言），南/西/对角舌心、锚顶/东舌心精
确 0.5，盘心实心精确 -2，矩判别探针锚角
(-15,-5) 精确 -2（oval 锚则正小量）；fill
none 环心舌 2.0 对照；宽描边 4 南舌外移精
确 0.5、原舌心精确 -0.5，零宽 solid 精确
二元素、南舌 1.5、盘心 -2，旋转 90° 盘随
转至 SE（南舌 0.5、盘心 -2，矩锚转竖顶舌
0.5，旋转后盘心/半径/锚包围盒逐项断
言）。文件解析同 mm 几何（size
0.762x0.254、盘心 -0.5461/-0.2921、端点
-0.6731/-0.2921、描边宽 0.0508）零
unknown、精确二元素并补南/西舌与文件分支
包围盒精确断言。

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
check2 69 / check3 223→224 / check4 132 /
kicad 300→302，总函数 987→990。结案门：
提交版树 `git archive 9e20899` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZV 提案

KiCad footprint model 路径段首希腊形态
（希腊标识符式段首，段首合并账口径）完整
性披露 + 板框标注 dimension 重复 pts 节点
内部完整性披露 + check3 anchor rect 与
gr_arc SW 偏移舌形 gap 精确 pin，三面实
质复核。
