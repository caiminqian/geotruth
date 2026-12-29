# Round UI 报告（queue H step 158，实质面）

基线 `98014f3`，代码提交 `b5822ee`。合成证明先行，三面复核 + UH 交叉验证追加。

## 1. Gerber %ADD 光圈定义与 %FS 尾零省略/单位切换作用域 bounds 组合复核

- 真洞：region 语句内 `%ADD`/`%AM`（单行与多行）/`%ABD` 定义命令此前照常注册泄漏 region 后，其后 flash 按区域内定义判尺寸，零披露，与 region 内 `%MO`/`%FS`/`%LP` 计畸形 region 命令不应用口径不一致。
- 现三类定义在 region 内逐条计 `malformed_region_commands`、不入表不注册，宏/块体仍吞噬不污染环点，嵌套 `%ABD` 同抑制；其后引用按未定义/unknown 降级披露。
- `%AB` 模板定义时 `%FS` 尾零/`%MO` 单位快照在其后切换格式/单位时 bounds 不漂移（模板内 `X0001` 仍按尾零判 1.0、英制模板仍按 2.54mm 判），`%SR` 内英制定义光圈单位快照不随闭块单位恢复漂移，pin 锁定。

## 2. KiCad zone 未知 connect_pads thermal 子节点重复与嵌套形态披露复核

- 真洞：`thermal_gap`/`thermal_bridge_width`/`min_thickness` 在 `connect_pads`/`fill`/zone 直挂三父节点只认名字取首声明合法值，重复声明、缺值/多余项/嵌套列表/非数值全静默，畸形值使规则整段消失零披露；重复 `connect_pads` 子节点内的畸形 thermal 同样静默。
- 现逐声明验形态计数：connect 父计 `zone_unknown_connect_pads_count`、fill 父计 `zone_unknown_fill_count`（重复已由 UC 段计数，此处只计畸形/多余）、直挂 thermal 计 `zone_unknown_attr_count`（直挂 `min_thickness` 畸形已由 UF meta 段计数，此处只计重复不双计）。判定仍首声明合法值胜、冲突计数口径不变，合法形态不计数。

## 3. check3 环形圆与凹多边形 POUR 洞环舌形 margin 归因复核

- 真洞：包住判定只取环带单取样点 `(+mid,0)`，同一几何旋转后 margin 在负值/`None` 间跳变——小洞环恰盖住取样点、或凹洞环舌形自右侧伸入钻孔时，整环大部在铜内仍判未包住（`None`），转到顶部则判负半环宽。
- 现环带 72 点取样，过半在铜区才判包住返净距；净距为正时铜环连通、取样全同侧口径不变，铜舌自外伸入环带大部在铜外仍 `None` 维持 HARD（UG 口径不变）。UC 旧 pin 方洞半宽 25 随口径更新：环带全落方洞内（仅轴向切点）margin 由负值改 `None`，等级不变，已注明。

## 4. UH 交叉验证追加

- 无终止符 `%FS…` 行（`%FSLAX46Y46`/`%FSLAX46Y46*`/`%FS` 等）此前不进格式分支静默忽略、坐标按默认 5 位错位零披露，现同计 `malformed_format_commands` 不应用，pin 锁定。
- `decimal_places` 仅 X 轴小数位字段语义已在代码注释注明：X/Y 小数位不同时 Y 位只在解析期格式状态内生效，summary 字段不承载 Y 位；pin 锁定 X46Y45 时字段为 6、Y 仍按 5 位解码。
- 环带取样点落边界多点复核 pin：方洞半宽 25 轴向取样点落洞边、其余全在洞内 margin `None`；外框半宽 25 取样点全在铜区（含边界）margin 负半环宽。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 80→81 / check4 119→120 / kicad 37→38，coverage audit rc=0。
- 结案门：提交版树（`git archive b5822ee` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UJ 提案（实质面）

Gerber %SR 内 %ADD/%AM 定义作用域与 %AB bounds 组合复核 + KiCad zone 未知 fill thermal 与 connect clearance 组合冲突披露复核 + check3 环形圆与凹 POUR 外框舌形 margin 多点取样边界复核，各补 pin；交叉验证窄残留追加。
