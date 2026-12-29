# Round TK 报告（queue H step 134，实质面）

基线 `19cfb08`，代码+测试提交 `6f9e00a`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. extract 放置面

合成证明改前坐实：

- 完全重复放置行（同 partId/坐标/姿态）静默双记，scan
  放置表计数翻倍无披露。现保留行（不猜重复记录还是叠放
  器件）、计数 `duplicate_placement_inputs`，scan 动态键
  非零才出现。同 partId 不同坐标是多实例常态，不计数。
- rotation 450/-90 原样进表，与 90/270 同姿态不同值，
  下游按值分组会拆类。现归一到 [0, 360)；镜像组合口径
  不变（先镜像后旋转由消费方变换）。旧 pin 期望同步
  更新（-90 改 270，逐处注释）。

## 2. check3 层叠面

合成证明改前坐实：

- 铜层集合随记录流增补：LAYER 记录之前的 POUR 被入场门
  静默整层丢弃、VIA 只覆盖已见铜层（BOTTOM 定义前对底铜
  走线零 finding），异网重叠漏报 SHORT。现层表预扫，
  判定与记录顺序无关；主循环 LAYER 分支照常逐条计数。
- 同 id 重复定义后写显式非铜类型（TOP 改 TOP_SILK）此前
  copper_ids 只增不减仍按铜判定。现显式类型后写胜；
  畸形/未设不撤销既有资格（Round PN 口径不变）。
- 丝印等已知非铜层带网 LINE 此前经 layer 回退参与判定、
  同层异网假报 SHORT，与 POLY 入场门口径分裂。现已知
  非铜层 LINE 门控（width 已读计数、id 不读，同 POLY 门）；
  层表未知层（无 LAYER 表旧档）维持回退判定不整档丢铜。
- layerType 小写/空白变体（"top"/" TOP"）此前非铜：
  POUR 被门丢、LINE 却照常判定。现大小写/首尾空白归一。
  旧 pin 期望同步更新（显式非铜 LINE 门控、归一为铜，
  逐处注释）。

## 3. cli report 面

合成证明改前坐实：

- `-o` 指向输入文件本身 rc=0 直接覆盖源工程。现同文件
  拒绝（resolve + samefile 双判，含符号链接），rc=1，
  源文件逐字节不变。
- 重复 `-o` 静默后写胜；`-o -` 静默建名为 "-" 的文件。
  现均归用法错误 rc=2。
- 输出改原子写（同目录临时文件 + replace），中途失败不
  截断既有报告、不留 .tmp；编码恒 UTF-8；父目录自动
  创建与既有覆盖行为不变。

## 4. TJ 交叉残留四项

- cause_id falsy 非字符串（0/False/[]/{}/0.0，cause_id
  与 id 两键）此前被 or 跳过静默落默认 id；现拒绝整份，
  None/空串视为未设不变。
- UTF-16 救援整表缓冲设 64MiB 上限：超限含 NUL 文件按
  原编码流式（畸形行计数披露不变），上限内救援不变。
- $ 前缀自动网名 PIN_PAD_NET_MISMATCH 降级：同一未标号
  网络两侧自动编号可不同，任一侧 $ 名时 severity 降
  info 并 detail 披露 `auto_net_name`，两侧具名仍 error。
  swap/collapse 旧 pin 期望同步更新（错误数/info 数、
  severity/detail，逐处注释）。
- MODEL_MISMATCH 参照查找 casefold 统一：位号配对与型号
  比较已 casefold，参照查找此前精确匹配，型号大小写变体
  查不到参照、判定整组静默失效。现精确优先、casefold
  兜底，MODEL_MISMATCH 成员判定与参照取用同口径。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace
tmp_verify，先清 /tmp/gtverify）：check1 **31** /
check2 **54** / check3 **62** / check4 95 / kicad 16 /
attribute·report_html·inject PASS / coverage audit rc=0。
新增 pin：extract 重复/归一、UTF-16 缓冲上限、层叠顺序、
report 输出守卫、自动网名降级+型号 casefold、cause_id
falsy 各一；旧 pin 期望更新均为新口径，逐处注释注明。

零案例：改前抓基线与改后同法序列化（sort_keys）cmp
四文件逐字一致，无 malformed/unclosed/discarded 键：
check1 56B `a98f66e6aee5…`、check2 2159B `ec26bbc66d5d…`、
check3 369B `18d10b724994…`、check4 5233B `2e6a60f3364a…`。

## 6. TL 提案

check4 生产包层名/钻孔映射与 BOM 位号面新鲜横扫 +
check1 网络标号面横扫（同名异网/标号作用域）+ inject
注入面畸形横扫（注入参数/目标选择/回滚）。
