# Round TO 报告（step 138，实质面）

基线 `951676a`，代码+测试提交 `31dc606`。

## 1. check4 宏光圈 flash 几何与 %AB 展开

合成证明（改前）：偏移宏 `%AMOFF*21,1,2,2,10,0,0*%` flash 于原点，bbox 只有 `[0,0,0,0]`，宏铜皮 x∈[9,11] 不进 bbox；`%ABD10*%` 内含 2×2 矩形 flash 于 x=10，模板被吞，尺寸降级 `unknown_aperture_shape`、bbox 同样只有中心点。

修复：

1. 宏展开由尺寸升级为完整 bounds（含图元偏移），暗 flash 的展开铜皮角点进顶层 bbox，动态计数 `expanded_aperture_geometry_flashes`（非零才出现）。
2. %AB 模板体捕获并按定义时单位/小数位递归解析，flash/draw/region 几何并集为 bounds，进 bbox 与尺寸判定；嵌套 %AB、块内引用块外光圈、SR 展开实例均覆盖。
3. clear 模板、自引用/超深嵌套、未闭合、SR 多实例、弧 region 等一律降级不猜。
4. 边界：check4 无 Gerber 间距判定引擎，本轮不发明间距阈值/结论；展开铜皮进 bbox 与尺寸对账。标准 R/C flash bbox 仍为中心点口径（保零案例逐字一致）。

TN 交叉残留同批关闭：

1. 图元 2/20 斜线按方向法向精确 AABB（端点 ± 法向半宽），不再双轴方框低估；零长非零宽降级。
2. 图元 2/20、21、22、4 的 rotation 省略缺省 0。
3. 多余 ADD 参数计数披露 `extra_aperture_parameters`（宏超出最大引用 `$n`、R/C 超出孔径位）。
4. extract 同放置标签异值计数 `placement_label_conflicts`。
5. fchmod 测试改 `mock.patch.object(os, "fchmod", raising=False)`，无 fchmod 平台测试本身可运行；生产判定改 `callable(getattr(...))`。

## 2. check2 层次/多图面

合成证明（改前）：同 partId 两符号变体（pin 1/A 与 2/B）被并集，pin id 与 component id 跨文档复用互相覆盖 ATTR，跨页同坐标导线把 GND 误赋给第一页引脚。

修复：

1. ATTR/pin ATTR/导线/网络标号全部按文档作用域隔离；同全局网络名跨页仍同网，几何赋网只在本页。
2. 引脚模板按（文档，partId）分组，组件 `Symbol` 属性选定符号文档模板与型号；无选定且多模板/多型号异值时，有位号组件计数 `symbol_template_conflicts`/`symbol_model_conflicts` 并用空模板/回退型号，不并集不猜；同文档重复 Symbol 保持后写覆盖。
3. 同位号跨图仍走既有 `DUPLICATE_DESIGNATOR`，不静默配对。

## 3. KiCad 封装变体面

合成证明（改前）：非方 oval、roundrect、trapezoid、custom 铜皮全部静默消失；rect 忽略 footprint 旋转。

修复：

1. oval 体育场形、roundrect 圆角采样、trapezoid `rect_delta`、custom 锚点（rect/circle）+ `gr_line/gr_arc/gr_circle/gr_rect/gr_poly` 图元全部进 check3 几何并参与短路/间距判定。
2. 总角 = 封装角 + 焊盘角；footprint 在 `B.Cu` 时先镜像（y 取反）再旋转；解析 `roundrect_rratio`、`rect_delta`、`options/anchor`、`primitives` 与 footprint layer。
3. 边界：焊盘坐标仍按语料绝对坐标口径，不叠加 footprint 原点；`rect_delta` 采用 dx 上边内收/下边外扩各 dx/2、dy 右边内收/左边外扩各 dy/2 的约定，真实 KiCad 语义未经独立语料验证，报告明示不冒充全称。

## 4. 测试与零案例对账

1. 全套 20 脚本 plain runner（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，先 `rm -rf /tmp/gtverify`）全部 rc=0，含 coverage audit。
2. 测试数：check1 34、check2 57（+1）、check3 64、check4 99（+1）、kicad 17（+1）；attribute 20、report_html 26、inject 16 不变。
3. 零案例改前基线与改后同法序列化 `cmp` 四文件逐字一致：check1 47B `267e164a58c6`、check2 1146B `03bb09ec4eaa`、check3 298B `6feed8446fa5`、check4 6131B `bf7ea02ff772`；均无 `malformed`/`unclosed`/`discarded` 键。

## 5. TP 提案（实质面）

TP 做层次页间网络传播面横扫：sheet port/跨页同名全局网的连接语义与 check2 同位号跨图配对、Gerber O/P 光圈与宏图元 5/6/7 展开、KiCad zone 填充与 keepout 几何进间距判定，合成证明先行、真洞修+pin。
