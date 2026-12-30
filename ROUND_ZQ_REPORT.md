# Round ZQ 报告（queue H step 296）

基线 `5e5dc03`，代码+测试+README 提交
`080a4ee`（4 文件 +584/−2），本报告为末
提交。提交版树为 `git archive 080a4ee`。

## 1. footprint model 路径段首字母形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首字母为标识符字面形
态合法零计（`Ab.step`、`dir/Ab/c.step`、
`ABC/a.step`、`a.step/b.step`、`Zz.step`、
`CONa/a.step`、`${FOO}/Ab.step`），全角字
母字面合法；不设段首字符账、不与段首合并
账双计（口径同 YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP），段首连字符/
竖线/裸 $ 各入本账一不因字母漂移。基名
`a`/`Ab` 无扩展名账计一、尾随空格/首空格/
尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点段/
上跳/8.3 别名逐项叠加，重复 model 逐个
判。只入披露账、非 finding。无代码改动
（仅混合分隔账处口径注释），既有期望无更
新。README 账目枚举补段首字母口径。

## 2. 板框标注 dimension 重复 style 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 style 重
复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复同形态一、三
重复二、重复空节点共二（重复一与空节点
一，空节点不逐槽叠加）、重复仅 thickness
共七（重复一与缺六槽）、重复 thickness 畸
形共八（重复一、缺六槽、畸形一）、重复缺
thickness/畸形 arrow_direction/
text_position_mode/keep_text_aligned/多余
槽/嵌套 style/重复 thickness 槽共二，重复
异 thickness 合法槽共一；单缺 style 必备
性一、单空节点一、单仅 thickness 缺六槽
六对照，非 Edge.Cuts dimension 重复不计数
不计条数。dimension 内 gr_text 直挂 style
错挂计一，顶层 gr_text 内 style 逐个计一
入板框账，footprint 直挂 gr_text 内 style
只入 footprint 账（gr_text 错挂一），
footprint property 直挂 style 本身计一、重
复再计一共二。无代码改动，pin 防重复判定
漂移。既有期望无更新。

## 3. anchor oval × gr_poly SE 偏移

几何精确 pin（ZP NW 双轴镜像；同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP 精确口径）：横
胶囊 30x10 + SE 偏移方块 gr_poly 四点
(16.5,-16.5)..(26.5,-6.5) 描边宽 2 fill
solid，实心外廓 15.5..27.5/-17.5..-5.5。
内存元素精确十（胶囊 Polygon + 方块面
Polygon + 四边描边 Polygon/Circle 交替，
type 序与逐元素包围盒逐项断言），南/东/
北/西舌心、胶囊顶/西端帽舌心精确 0.5，
块心实心精确 -2，oval 判别探针 (15,5) 正
小量；fill none 精确九元素、腔心舌 2.0
对照；宽描边 4 南舌外移精确 0.5、原舌心
精确 -0.5，零宽 solid 精确二元素、南舌
1.5、块心 -2，旋转 90° 块随转至 NE（北
舌 0.5、块心 -2，胶囊转竖底舌 0.5，旋转
后元素数/type 序/胶囊与块面包围盒逐项断
言）。文件解析同 mm 几何（size
0.762x0.254、方块 0.4191/-0.4191..
0.6731/-0.1651、描边宽 0.0508）零
unknown、精确十元素并补南/东舌与文件分
支包围盒精确断言。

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
check2 69 / check3 219→220 / check4 132 /
kicad 292→294，总函数 975→978。结案门：
提交版树 `git archive 080a4ee` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. ZR 提案

KiCad footprint model 路径段首汉字形态
（CJK 标识符式段首，段首合并账口径）完整
性披露 + 板框标注 dimension 重复 pts 节点
内部完整性披露 + check3 anchor oval 与
gr_poly NE 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG/
ZH/ZI/ZJ/ZK/ZL/ZM/ZN/ZO/ZP/ZQ 精确口
径），三面实质复核。
