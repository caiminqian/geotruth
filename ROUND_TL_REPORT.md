# Round TL 报告（queue H step 135，实质面）

基线 `4335b72`，代码+测试提交 `e2d2816`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. check4 生产包层名/钻孔映射与 BOM 位号面

合成证明改前坐实：

- BOM/PnP 位号大小写变体（r1 对源 R1）精确集合差同时报
  MISSING + EXTRA 双假，与 check2 位号 casefold 配对口径
  分裂。现 `_match_designators` 精确优先、casefold 兜底
  （与 TK 参照查找同口径），源位号只消费一次，后到变体
  按 EXTRA；PnP 偏差判定走配对后的源位号。重复计数
  （BOM/PnP）同步 casefold，R1+r1 计重复一次。
- 空格分隔位号列表 "R1 R9" 此前整段当一个位号双假。
  现 `_split_designators` 按 [,;\s] 切分；范围形态
  "R1-R3" 不展开猜测，pin 住 MISSING+EXTRA 原口径。
- 重复铜层成员（copy_Gerber_TopLayer.GTL 与真顶层并存）
  此前静默入账、两层同映射源顶层无披露。现
  `duplicate_copper_layer_count` 进 coverage 动态键
  （身份键：Layer 头名归一优先，无头按 .gtl/.gbl/.g<数字>
  扩展名类；zip 与散装两分支同计数）。已知边界：内层
  通用 Layer 名（如多层同名 InnerLayer）会计入该披露
  计数——只披露不判 finding，不制造假阳性结论。

## 2. check1 网络标号面

合成证明改前坐实：

- 异名同岛：VCC 与 GND 标号同落一根导线零 finding，
  原理图级短路完全漏检。现报 `DIFFERENT_NETS_SAME_ISLAND`
  （detail nets + component）；$ 自动网名不参与冲突
  （与 TK 自动网名降级同口径），同名同岛零 finding 不变。
- 同名异岛大小写/空白变体漏报：GND/gnd、"GND "/"GND"
  分落两岛零 finding。现网名 strip 归一 + 分组 casefold
  （显示名取首见原样）；纯空白名此前是真值标号静默，
  现计 `malformed_check1_global_net_name_inputs` 披露并
  回退 None（合法空串不计数口径不变）。
- 重复标号同名同点未附着重复 finding，现去重只报一次
  （与 TJ 引脚去重同口径）。

## 3. inject 注入面

合成证明改前坐实：

- seed 畸形（str/None）在全部产物写完后才 TypeError
  崩溃、留半成品 workspace 无 manifest；bool/float seed
  静默接受进 manifest。现写盘前校验 seed 须 int 非 bool。
- workspace 与 fixture 重叠：等于 production 目录时
  自复制递归嵌套至 ENAMETOOLONG 并污染 fixture；落在
  fixture 树内产物 46 文件污染原件目录。现 workspace
  与任一 fixture 路径等同/祖先/后代一律 ValueError
  前置拒绝，fixture 不动。
- 重复注入同 workspace 在 copytree 处 FileExistsError
  崩溃，陈旧 manifest 仍声称旧 seed。现非空 workspace
  前置拒绝，首轮 manifest 完好；空目录照常可用。

## 4. TK 交叉残留四项

- 层表预扫 DOCHEAD 位置无关化：LAYER 在 PCB DOCHEAD
  之前此前被预扫跳过，丝印层经 layer 回退按铜假报
  SHORT。现首个 DOCHEAD 前与 PCB 文档内 LAYER 同收，
  显式非 PCB 文档内仍排除。
- rotation 归一边缘：-1e-16 % 360 == 360.0 逸出
  [0, 360)，现归一结果 >=360 置 0。
- cli report 临时名 mkstemp 唯一：固定 "<out>.tmp" 可被
  预置符号链接劫持写穿目标文件（合成证明 victim 被
  HTML 冲掉），现 mkstemp 同目录唯一名 + replace。
- casefold 参照冲突披露：参照表 KT-0603R 与 kt-0603r
  并存时 fold 查找静默后写胜。现
  `casefold_reference_model_conflicts` 计数进 coverage，
  冲突组变体型号不猜（NO_REFERENCE），精确命中不变。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace
tmp_verify，先清 /tmp/gtverify）：check1 **33** /
check2 **55** / check3 **63** / check4 **96** / kicad 16 /
attribute·report_html·inject PASS / coverage audit rc=0。
新增 pin：check1 标号面+rotation 边缘、check2 参照冲突、
check3 LAYER 前置、check4 位号大小写/空格/重复层、
inject 参数与 workspace 守卫、report_html tmp 符号链接
各一；无旧 pin 期望更新。

零案例：改前抓基线与改后同法序列化（sort_keys、剥
fixture 路径前缀）cmp 四文件逐字一致，无
malformed/unclosed/discarded 键：check1 45B
`47a40ce6029d…`、check2 1214B `f41d53123513…`、
check3 323B `ea452a7b7fc0…`、check4 6497B
`6f209c62469d…`（本轮口径，不可跨轮比）。

## 6. TM 提案（实质面）

check2 引脚功能面新鲜横扫（同名异号/角色冲突/对称器件
边界）+ check3 间距带面横扫（阈值边缘/同网豁免/弧线
包络）+ attribute 证据面横扫（证据引用完整性/候选排序
稳定性）。
