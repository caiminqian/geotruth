# Round XJ 报告（queue H step 237）

基线 `ae24ee7`，代码提交 `f289107`（4 文件 +442/−146），
本报告为第二提交。提交版树为 `git archive f289107`。

## 1. footprint model 路径扩展名与变量形态

合成证明改前真洞：路径只认单非空非纯数值串，
`(model "a.txt")`、`(model "a")`、`(model ".step")`、
`${KICAD_3DMODEL_DIR}/a.step`（缺版本号）、
`${KICAD6_3DMODEL}/a.step`（截断）、`${KICAD6_3DMODEL_DIR/a.step`
（未闭合）、`${}/a.step`（空名）、`$KICAD6_3DMODEL_DIR/a.step`
（裸变量）与合法形态同零计数静默，模型文件声明偏差无从归因。

现路径合法时逐项计 `footprint_unknown_count`：基名须非空主干 +
扩展名 step/stp/wrl/iges/igs（大小写不敏感，KiCad 写出小写）；
每个 `$` 须为 `${NAME}` 形态，NAME 以 KICAD 开头且含 3DMODEL
时只认 `KICAD<数字>_3DMODEL_DIR`（旧式 KISYS3DMOD 与通用环境
变量 `${FOO}` 合法不收紧）；未闭合/空名/裸 `$` 逐个计，坏扩展名
与畸形变量叠加不合并（`${KICAD_3DMODEL_DIR}/a.txt` 共二）。
路径畸形只计路径一不叠加（同必备性门控），重复 model 逐个判。
只入披露账、非 finding。

## 2. dimension style extension 两槽必备性

合成证明改前真洞：XI 仍把 extension_height/extension_offset
列可选，style 缺延伸线高/偏移与 KiCad 写出全形态同零计数静默。

现非空 style 缺两槽逐个计 `board_edge_unknown_count`（空节点
已计一不叠加、畸形在场不叠加缺失、重复 style 逐个判），
style 七槽至此全必备，非板框不计数。只入披露账、非 finding。

既有 fixture 更新注明：canonical style 全形态补 extension 两槽
（31 处）；WC 9→11/8→10、WI 串槽 7→9、WU 缺 thickness 案
2→4、XF 单槽案各 +1、XH 各案 +2 且重复案 5→9、XI 各案 +2
且重复案 5→7；XD/XG dim 辅助补全形态保原计数。

## 3. anchor oval × gr_poly fill solid NE 偏移

几何 sound pin（XC 为同锚 SW 面、XI 为锚 circle NE 面，本轮
NE 镜像防方向符号漂移）：横胶囊 30x10 + NE 偏移方块
(16.5,6.5)..(26.5,16.5) 描边宽 2 fill solid，块北/东舌尖、
胶囊底/西端帽舌精确 0.5，块心负 gap（fill none 腔心舌 2.0
对照），宽描边/零宽/旋转 90° 至 NW，十元素 type 有序 +
包围盒断言，文件解析零 unknown。

## 4. XI 交叉验证窄残留

四项全落地：test_kicad 两处旧口径注释同步（XH/XI 的
extension 可选改 XJ 起必备）；style/model 注释块去重
（必备性逐轮注释合并为一段）；hide/opacity 节点版本来源
明示（新版 KiCad 写出节点，旧版/第三方可省略，缺失只计
披露）；XF full 展开收敛（第二 model 改 full.replace 变体）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调 demo/production
fixture，`json.dumps(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，四文件 sha256 改前
改后相同、cmp 逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，
TMPDIR 指定）：check1 51 / check2 69 / check3 160→161 /
check4 132 / kicad 171→173，总函数 795→798，coverage
audit rc=0。结案门：提交版树 `git archive f289107` 解包
52 字符等长路径复跑全套全 rc=0，验证树已清理。

## 6. XK 提案

KiCad footprint model 路径目录形态（绝对路径/`..` 段/空段）
完整性披露 + 板框 dimension format prefix/suffix/
suppress_zeroes 必备性披露 + check3 anchor oval 与 gr_rect
fill solid NE 偏移舌形 gap，三面实质复核。
