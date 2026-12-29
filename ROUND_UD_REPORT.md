# Round UD 报告（queue H step 153，实质面）

基线 `0adb439`，代码提交 `ed483fb`。合成证明先行，三面复核 + UB/UC 交叉残留。

## 1. Gerber %AM 宏变量表达式退化与 %AB bounds 组合复核

- 除零、溢出（`1e308x10`）、未定义变量自引用赋值（`$1=$1+1` 无参数）、未用赋值除零此前已整宏降级 `unknown_aperture_shape`，pin 锁定；已定义参数自引用赋值按旧值求值（`$1=2` 后 `$1=$1+1` 判 3×3），%AB 模板引用除零宏整块 unknown、bbox 只剩 flash 中心，引用正常宏照常展开。
- 真洞一：超长数字变量号/图元码（5000 位）`int()` 抛 ValueError，此前整层解析裸崩。现变量号/图元码限 9 位，超限整宏降级。
- 真洞二：`$0` 变量（规范变量自 $1 起）与下划线参数（`1_0` 被 `float()` 当 10）此前按合法尺寸判。现 $0 赋值/引用、参数非严格十进制一律降级。

## 2. KiCad zone 未知 outline/polygon 形态披露复核

- 真洞：未知 zone 子节点（如 `outline` 误拼 `polygon`，外框整区消失）、重复 polygon/pts（首胜）、polygon 多余子节点、畸形 xy 点（静默丢弃改写形状）、polygon/filled 环 <3 点、filled 缺 layer（回退 zone 首层）此前全静默，判定无从归因。
- 现逐项计数 `zone_unknown_polygon_count` 入 board 字段与 summary 动态键，判定口径不变（首 polygon 胜、畸形点丢弃、filled 层回退）；合法形态（uuid/name/hatch/priority/connect_pads/fill/filled_polygon 齐全）不计数，计数零时 summary schema 不变。

## 3. check3 环形圆与 LINE 舌形铜包络 margin 归因复核

- 合成探针全口径正确，无真洞，pin 锁定：线段舌形伸入钻孔按包络端帽距铜环内边计间隙（端点距心 10、宽 10 判 5，宽 24 包络压内边判 −2）、弦穿孔必穿铜环判 0、径向穿环判 0；POUR 内线段 margin 按中心线到铜边（含洞环）距减半宽（距洞边判 5、包络跨洞边判 −3），端点落洞内/整段穿洞 margin None 维持 HARD。

## 4. UB/UC 交叉残留

- UB 残留：connect_pads 缺模式（`(connect_pads)`、`(connect_pads (clearance 0.5))`）与 fill/connect 额外裸标量（`(fill yes bogus)`）此前静默，现逐项计数；UB 旧 pin 两形态（缺模式 + 畸形 clearance）计数 1→2 同步更新并注明。
- UC 残留：hatch style/pitch 此前 elif 双畸形只计一项，现独立逐项计数（双畸形计 2、pitch 后多余项逐项计）；island_removal_mode 合法集统一为 0/1/2（UC 报告合法形态只列 0/2 与实现不一致，1 同为合法不计数），代码注释与 pin 同步。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 75→76 / check4 114→115 / kicad 32→33，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UE 提案（实质面）

Gerber %AM 宏图元参数个数退化（多参/少参/曝光位错位）与 %AB bounds 组合复核 + KiCad zone 未知 net/layer 子节点形态（重复 net、layer 与 layers 并存）披露复核 + check3 环形圆与弧采样段舌形包络 margin 归因复核，各补 pin；交叉验证窄残留追加。
