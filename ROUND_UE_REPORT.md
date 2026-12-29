# Round UE 报告（queue H step 154，实质面）

基线 `c239887`，代码提交 `7a62e41`。合成证明先行，三面复核 + UD 交叉验证追加。

## 1. Gerber %AM 宏图元参数个数退化与 %AB bounds 组合复核

- 合成探针全口径正确，pin 锁定：图元 1/2/4/5/6/7/20/21/22 参数个数严格（可选旋转、莫尔 6 参无十字缺省除外），多一参少一参整宏降级 `unknown_aperture_shape`、与真图元混合亦然，空字段/尾逗号/轮廓顶点数不符同降级。
- 曝光位错位：省略曝光使尺寸落曝光位（`21,2,1,0,0,0`）、给无曝光字段的莫尔/热焊盘插入曝光（计数不符）一律降级不猜。
- %AB 模板引用多参宏整块 unknown、bbox 只剩 flash 中心；引用合法宏（旋转省略）照常展开判尺寸。

## 2. KiCad zone 未知 net/layer 子节点形态披露复核

- 真洞：重复 net/net_name/layer/layers（首胜吞第二声明）、net 与 net_name 名冲突、net id 不在网表/缺值/多余项/内联名与网表冲突、layer 与 layers 并存（合并扩层）、层名重复、layer/layers 缺值/空/多余项、无 net 无 layer 此前全静默，判定无从归因。
- 现逐项计数 `zone_unknown_net_layer_count` 入 board 字段与 summary 动态键，判定口径不变（首声明胜、layer+layers 合并、net 名优先）；正常 `(net id)` + `(net_name 同名)`、net 0 keepout、layers 多层不计数，计数零时 summary schema 不变。

## 3. check3 环形圆与弧采样段舌形包络 margin 归因复核

- 合成探针全口径正确，pin 锁定：弧舌形伸入钻孔逐采样段按包络距内边计间隙（半径 10 弧宽 10 判 5、宽 24 包络压内边判 −2），弧段落铜环带内判负；POUR 内弧采样段 margin 按中心线到铜边（含洞环）距减半宽，弧链逐段最小 margin 归因不漏段。

## 4. UD 交叉验证追加

- UD 提交版树 `test_kicad` 元组解包崩溃：UD 两处 case 元组少 hatch 值（4 元组对 5 解包），基线 `c239887` 树复跑坐实 ValueError，UD 报告「全绿」不实、产品代码无恙。UE 补齐两元组 hatch=0 并注明，UD pin 真跑通。
- pts 内 arc 合法形态：KiCad 弧形 zone 边 `(arc (start)(mid)(end))` 此前当畸形点丢弃（外框退化成弦、弧外凸铜区不可见、误计 `zone_unknown_polygon_count`，合成坐实异网焊盘落外凸区零 finding）。现三点采样入环（同 TQ 弧走线采样口径，outline/filled 同路），合法 arc 不计数、落外凸区焊盘判 FOREIGN_NET_SHORT HARD；畸形 arc（缺/重 start/mid/end、多余子节点、坐标畸形）逐项计数丢弃。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 76→77 / check4 115→116 / kicad 33→34，coverage audit rc=0。
- 结案门：提交版树（`git archive 7a62e41` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，逐脚本计数见协调方汇报；工作树全绿不作结案依据。注：解包路径长于仓库路径时 `test_report_html` 确定性字节数断言因报告内嵌绝对路径差 15 字节假 FAIL（132307 vs 132292），等长路径复跑 26 PASS 坐实为路径伪影、非产品回归。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 2159B `ec26bbc66d5d…`、check3 369B `18d10b724994…`、check4 5233B `2e6a60f3364a…`，无 malformed/unclosed/discarded 键。

## 6. UF 提案（实质面）

Gerber 标准光圈 R/C/O/P 参数个数/孔径退化与 %AB bounds 组合复核 + KiCad zone 未知 name/uuid/locked/min_thickness 子节点形态披露复核 + check3 环形圆与多边形舌形包络 margin 归因复核，各补 pin；交叉验证窄残留追加。
