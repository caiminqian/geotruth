# Round VI 报告（queue H step 184）

基线 `87ef3fc`，代码+测试提交 `f5ab7eb`（check1/check2/cli/kicad + 三测试文件 + README，8 文件），未 push。

## 1. KiCad 电源符号 mirror/旋转与多 unit/style 选脚组合仲裁

合成证明先行：unit2+style2、mirror x/y、rot90、rot90+mirror x+style2 合法组合落点附着零计数 pin 锁定（变换口径：符号空间镜像 → Y 翻转 → 逆时针视觉旋转）。真洞：重复 `(mirror …)`/`(at …)`/`(lib_id …)` 节点只取首个静默（第二镜像翻转消失）；空 `(mirror)` 静默；at 角度畸形（bogus/nan/1e999）在 check1/check2 静默回退 0 度、scan 独计三路分裂；at 多余 token 静默；at 缺失/坐标畸形整符号在 check1/check2 静默消失。修复：新增共享 `_kicad_symbol_placement`（check1/check2 共用、去重两份变换代码），重复声明/畸形 lib_id token 计新键 `kicad_sch_malformed_symbol_declarations`（首胜，入 cli 白名单），空 mirror/未知 token 计 `kicad_sch_malformed_mirror_inputs`，角度畸形/at 多余 token 逐个计 `kicad_sch_malformed_symbol_angles`（回退 0 不变），at 缺失/坐标畸形计 `kicad_sch_malformed_symbol_positions` 跳过实例；scan 自有角度/位置计数删除改由 loader 同账，三路逐项一致。pin：`test_vi_kicad_sch_power_mirror_rotation_unit_style`。

## 2. KiCad zone priority 与 netclass add_net 差分对端大小写/空白归一未知逐区披露

合成证明先行：精确差分对绑 diff_pair_gap 零未知、add_net 空白 strip 绑+计数、大小写异名不绑逐区归因、priority detail 逐侧披露 pin 锁定。真洞：声明侧网表名带空白（`(net 1 " USB_P ")`）原样入表，zone/trace 网名带空白、差分对端识别与规则绑定静默失败且 unknown=0（VH 只归一 add_net 侧，声明侧未完）；重复 net id 静默覆盖改名、add_net 旧名绑幽灵；重复 net 名静默。修复：网表声明 strip 入表、空白形态计 unknown 并归因去空白网名；重复 id 首声明胜逐个计数归因现存网名（预扫 declared 集同口径首胜+strip）；同名不同 id 计数归因；缺失/非字符串名、非零 id 空名、多余 token、畸形 id 逐项计数。大小写仍敏感不绑（VH 口径）。pin：`test_vi_zone_priority_netclass_diff_pair_name_normalize`。

## 3. check3 anchor circle 与 gr_poly fill solid 凹多边形舌形 gap

合成证明先行：anchor circle 半径取短边半宽、凹 L 缺口舌尖正间隙 0.5、实心区负 gap、非方锚点、bowtie/狭缝/重复点/共线反射顶点/描边扩入/旋转口径 pin 锁定。真洞（解析层）：重复 `(pts …)` 静默首胜；pts 内非 xy 项（如 `(arc …)`）静默删除改写凹形；xy 多余 token 静默；`(width bogus)` 整图元静默丢；重复 width/stroke、width 多余 token 静默；缺/空 pts、单点/两点零宽图元静默消失；未知 gr_poly 子节点静默。修复：width/stroke 重复声明、width+stroke 并存、重复 stroke width、width 多余 token 逐项计 `custom_primitive_unknown_count`（首胜）；width 值畸形计 unknown 后丢图元不猜；重复 pts 计 unknown 首胜；未知子节点逐个计 unknown；非 xy pts 项计 `custom_primitive_malformed_point_count` 并整图元丢弃；xy 多余 token 逐个计 malformed_point、点几何保留；无铜退化计 unknown 丢弃。scan 同账。pin：`test_vi_annulus_custom_anchor_circle_gr_poly_concave_gap`。

## 4. VH 交叉验证窄残留四项

1. 空 lib 符号与选脚落空分开计数：lib 无 pin 节点计新键 `kicad_sch_empty_lib_symbols`（入 cli 白名单），有 pin 但组合选空/引脚全畸形计 `kicad_sch_symbol_without_selected_pins`，逐 lib 记 pin 节点数分账；普通符号选脚落空不再回退原点冒充引脚（同电源口径，lib 缺失原点回退不变）。
2. class_unknown 摊派归因限定 unknown 条目：同类大小写异名条目（gnd 归因 GND）与精确条目（GND）并存时此前两条目各摊派一遍 class_unknown 到同一声明网、by_net 双倍于板级计数；现归因目标去重，同一声明网每类只摊派一遍（精确+空白重复口径不变）。
3. circle 零锚点显式守卫+pin：任一维为 0 时锚点不产铜（此前靠 add_circle 半径>0 隐式跳过），图元照常入判定，同 rect 口径，并入 check3 VI pin。
4. 非法 unit/style 空选口径裁决：此前非法值计数后回退默认 (1,1) 继续选脚，畸形实例静默映射到合法引脚产生假连接/假网名点；现某维度只有非法声明（缺值/非数字/unit<1/style 不在 (1,2)）且无合法声明补位时该维度返回 None、选脚整组为空并计选脚落空，不猜默认；非法后有合法声明者首合法胜照常选（重复计数不变）。scan unit 显示仍回退 1（计数披露在场）。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 49→50、check2 62、check3 106→107、check4 131、kicad 63→64，含 coverage audit；测试函数 623→626，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive f5ab7eb` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VJ 提案（实质面）

1. KiCad 电源符号 property Reference/Value 重复/畸形声明与 fields 仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 与 netclass diff_pair_width/track_width 声明侧空白网名绑定未知逐区披露复核。
3. check3 anchor circle 与 gr_line 宽描边舌形 gap 复核。
