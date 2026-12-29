# Round UG 报告（queue H step 156，实质面）

基线 `fb03331`，代码提交 `b410e7a`。合成证明先行，三面复核 + UF 交叉验证追加。

## 1. Gerber 标准光圈单位切换×孔径缩放与 %AB bounds 组合复核

- 英制定义孔径光圈（`C,0.1X0.05`）切回毫米后按定义时单位判 2.54mm、孔径吞铜边界（孔径=直径）同口径降级，pin 锁定。
- 真洞：畸形 %MO（`%MOINX*%`/`%MO IN*%`/`%moin*%`/`%MO*%`/`%MOCM*%`）此前静默忽略，其后光圈孔径与坐标按旧单位判（英制光圈误判小 25.4 倍）且零披露；region 语句内 %MO 照常生效使环点混缩放。现畸形 %MO 逐条计 `malformed_unit_commands` 入 unreconciled 动态键、不应用不猜单位，%AB 模板内畸形 %MO 整块 bounds 降级 unknown（bbox 只剩 flash 中心）、模板内规范 %MO 照常展开；region 内 %MO（规范形态亦然）按畸形 region 命令计数不应用，环点维持原单位口径。

## 2. KiCad zone 未知 filled_areas_thickness/attr/clearance 子节点形态披露复核

- 真洞：三子节点此前只认名字不验取值——重复首胜、缺值/多余项、filled_areas_thickness 非 yes/no、attr 裸标量/未知嵌套项、直挂 clearance 畸形全静默；直挂 clearance 合法值整段忽略，anti-pad 余量恒按全局口径假降 WARN。
- 现逐项计 `zone_unknown_attr_count` 入 board 字段与 summary 动态键（零计数 schema 不变）；attr 只验结构（teardrop/type 形态），不猜 type 取值集。直挂 clearance 合法值作 connect_pads 未声明有效值时的回退余量（声明 0.5mm、余量不足维持 HARD），与 connect 声明冲突计 `zone_rule_conflict_count`、connect 口径优先，同值不计数。

## 3. check3 环形圆与凹多边形 POUR 舌形铜 margin 归因复核

- 真洞：铜舌自外伸入钻孔、环形圆大部在 pour 外时此前返负 margin（圆心落舌形铜内兜底），与多边形/普通圆未完整包住返 None 口径不一致，detail 归因误导。现铜环带取样点在铜外返 None 维持 HARD、detail containment_margin 为 None；舌形穿环带但取样点仍在铜内时负 margin 口径不变。
- pin 锁定：L 形凹口内角 (25,25) 包住环形圆 margin 为内角距外边 √1250−30≈5.355；洞环舌形尖端 x=16 落钻孔内 margin 为 20−√260≈3.875。

## 4. UF 交叉验证追加

- 重复 meta 节点畸形取值逐项计数：此前只验首声明、重复节点畸形值只计重复一项；现 name/uuid/locked/min_thickness 与 filled_areas_thickness/attr/clearance 每个声明逐个验形态，重复与畸形分别计数（locked 重复畸形 + min_thickness 重复畸形计 4），判定仍首声明胜。
- arc 连续性近重合容差：arc 起点与链上前一点距 ≤1e-6mm 吸附为前一点、不计数照常采样；超容差（2e-6mm）仍计数丢弃不猜连接几何。
- 多重尾部空段口径 pin：标准光圈参数尾部空段全剥不计 extra、尺寸照常判（`C,1X0.5XXX`/`R,2X1X0.5XX`/`P,2X6X30X0.5XX`），空段前多余参数仍计 extra 一项（`C,1X0.5X9XX`）。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 78→79 / check4 117→118 / kicad 35→36，coverage audit rc=0。
- 结案门：提交版树（`git archive b410e7a` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 7526B `5462fb5fe220…`，无 malformed/unclosed/discarded 键。

## 6. UH 提案（实质面）

Gerber %FS 格式命令畸形/零省略模式与坐标小数位作用域复核 + KiCad zone 未知 priority/keepout 子节点重复与嵌套形态披露复核 + check3 环形圆与凹多边形元素舌形包络 margin 归因复核，各补 pin；交叉验证窄残留追加。
