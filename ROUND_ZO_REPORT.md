# Round ZO 报告（queue H step 294）

基线 `ee00491`，代码+测试+README 提交
`da4abd6`（4 文件 +475/−2），本报告为末
提交。提交版树为 `git archive da4abd6`。

## 1. footprint model 路径段首下划线形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首下划线为标识符字面
形态合法零计（`_a.step`、`dir/_a/b.step`、
`_hidden/a.step`、`__.step`、`_.step`、
`_CON/a.step` 保留名主干非段首下划线后段
同合法、`${FOO}/_a.step`），全角下划线字
面合法；不设段首字符账、不与段首合并账双
计（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/ZH/
ZI/ZJ/ZK/ZL/ZM/ZN），段首连字符/竖线/裸
$ 各入本账一不因下划线漂移。基名 `_` 无
扩展名账计一、尾随空格/首空格/尾随点照
计一，与绝对/UNC/盘符/scheme/%VAR%/
glob/保留名/空段/扩展名/内部点段/上跳/
8.3 别名逐项叠加，重复 model 逐个判。只
入披露账、非 finding。无代码改动（仅混合
分隔账处口径注释），既有期望无更新。README
账目枚举补段首下划线口径。

## 2. 板框标注 dimension 重复 render_cache 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 gr_text 重
复 render_cache 第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同形态一、三
重复二、重复空节点共三（重复一与内部畸形
二）、重复缺角度/畸形角度/多余槽共二、
重复空文本/非字符串文本共一（重复一、内
部合法不叠加）；单缺 render_cache 必备性
一、单空节点二、单畸形角度一对照，
dimension 直挂 render_cache 错挂逐个计
一，非 Edge.Cuts dimension 重复不计数不计
条数。顶层 gr_text 重复计一入板框账，
footprint 直挂 gr_text 重复计一入
footprint 账；footprint property 直挂
render_cache 本身入 footprint 账计一、重
复再计一共二。无代码改动，pin 防重复判定
漂移。既有期望无更新。

## 3. anchor oval × gr_rect NW 偏移

几何精确 pin（YO 同几何弱断言强化；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN 精确口径）：横胶囊
30x10 + NW 偏移矩 (-26.5,6.5)..(-16.5,
16.5) 描边宽 2 fill solid，实心外廓
-27.5..-15.5/5.5..17.5。内存元素精确二
（胶囊 Polygon + 矩 Polygon，type 序逐项
断言），北/西/南/东舌心、胶囊底/东端帽
舌心精确 0.5，块心实心精确 -2；fill none
腔心舌 2.0 对照；宽描边 4 北舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 北舌
1.5、块心 -2，旋转 90° 块随转至 SW（南
舌 0.5、块心 -2，胶囊转竖顶舌 0.5，旋转
后元素数/type 序/块包围盒
-17.5..-5.5/-27.5..-15.5 逐项断言）。包围
盒胶囊 -15..15/-5..5、矩
-27.5..-15.5/5.5..17.5 逐项断言，文件解析
同 mm 几何（size 0.762x0.254、矩
-0.6731/0.1651..-0.4191/0.4191、描边宽
0.0508）零 unknown、精确二元素并补北/西
舌与文件分支包围盒精确断言。

## 4. 追加残留

ZN 交叉验证窄残留：重复 model 双非法路径
逐个计数 pin（`dir/./b.step` 与
`dir/../c.step` 各非法一共二、`_a.xyz` 与
`_b` 各非法一共二，不只判首个或末个）。

## 5. 零案例对账与测试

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
check2 69 / check3 217→218 / check4 132 /
kicad 288→290，总函数 969→972。结案门：
提交版树 `git archive da4abd6` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZP 提案

KiCad footprint model 路径段首数字形态
（版本式段首，段首合并账口径）完整性披露
+ 板框标注 dimension 重复 format 节点内部
完整性披露 + check3 anchor oval 与 gr_poly
NW 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO 精确口径），三
面实质复核。
