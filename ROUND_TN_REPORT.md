# Round TN 报告（queue H step 137，实质面）

基线 `93e51e6`，代码+测试提交 `6b84101`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. check4 光圈宏图元几何面

合成证明改前坐实：宏光圈一律 `unknown_aperture_shape`
降级，宏定义矩形/圆焊盘尺寸错配不可检。现展开图元
包围盒判尺寸：

- 宏定义捕获：单行/多行 %AM 仅真终结 "*%" 闭合才注册
  （未闭合救援/注释链计未闭合者不注册，与未闭合计数
  口径一致）；%ADD 引用已定义宏时快照宏体进平行表
  `aperture_macro_bodies`（不进 summary schema），后
  定义不回溯、同号重定义同步覆盖/清除。
- 图元展开：1 圆 / 2·20 向量线 / 21 中心矩形 / 22
  左下矩形 / 4 轮廓多边形包围盒并集；变量 $n 由 %ADD
  参数代入，宏内 $n= 赋值与四则表达式（+ - x /、括号、
  一元负号）手写递归下降求值不 eval，未定义变量/除零/
  非有限/超长超深降级；旋转只认 90 度倍数（尺寸比较
  按排序维度，任意角包围盒与源焊盘宽高不可比）；单位
  同 %ADD 定义时口径。
- 降级边界 pin 住：未定义宏、曝光关闭图元（挖孔/切边
  改变外形语义）、5 正多边形 / 6 莫尔 / 7 热焊盘、
  非 90 度倍数旋转、参数缺失维持
  `unknown_aperture_shape` 计数口径。包围盒只判外形
  尺寸，图元中心偏移不判（与 R/C 中心假设同界）。

## 2. check1 层次图面

合成证明改前坐实：

- 标号连接点恒取实例原点：端口/标号符号引脚偏移
  （模板 (10,0)）时导线穿引脚点假报
  NET_FLAG_UNATTACHED+FLOATING_WIRE，导线只穿原点反
  假绿。现纯标号实例（无位号）逐引脚模板点变换为
  连接点，无模板回退原点；同时带位号的器件实例模板
  是器件引脚，标号点仍取原点（Round TJ 语义不变，
  既有 pin 全过）。
- 有位号无引脚模板：引脚整组静默跳过零 finding 假绿。
  现逐实例计 `check1_instances_without_pin_template`
  披露覆盖缺口，不猜引脚几何。
- 重复 COMPONENT head id 共用同一组 ATTR 标签、标签
  ATTR（Designator/Global Net Name）异值后写静默胜出：
  现分别计 `duplicate_check1_component_head_id_inputs`
  / `duplicate_check1_attr_inputs`（只计真实实例标签
  键异值覆盖，符号模板父 id 同名 ATTR 不计、同值重写
  不计）。
- Round TJ 退化线计数 `malformed_check1_degenerate_
  line_inputs` 此前未接 cli 动态键，cli 输出无披露；
  现接线，非零才带键。

## 3. extract 封装变体面

合成证明改前坐实：

- 同 partId/坐标/姿态但位号/封装不同的叠放器件/封装
  变体被计 `duplicate_placement_inputs` 误报。现去重
  键纳入 ATTR Designator/Footprint 标签（只认字符串
  parentId/key/value，标签先扫一遍不带 stats 防畸形
  行双计）；Placement 字段口径不变。
- `yAxisDirection` 非 "up" 此前无人读取静默按 up
  处理：语料恒 "up"，变体若翻转 Y 轴坐标/姿态语义
  随之改变。无语料证据不猜变换，逐放置计
  `unhandled_y_axis_direction_inputs` 披露，cli scan
  动态键接线。
- 已正确 pin 住不改：rotation 归一/镜像组合去重、
  空 partId 放置保留、810 度归一 90 度。

## 4. TM 交叉残留四项

- 重复候选 cause_id 登记移至完全重复去重判断后：
  此前被跳过的重复候选 id 已登记，后续不同候选复用
  该 id 被误判重复整份拒绝。pin 补在 attribute 既有
  TM 函数内。
- 同网豁免加非空守卫：两元素网名皆空/纯空白时
  `_net_identity` 同为 "" 此前被当同网豁免，未声明
  网络接触漏报；现非空且相等才豁免，照报
  FOREIGN_NET_SHORT。
- `os.fchmod` 平台守卫：Windows 无此函数，跳过权限
  恢复、报告照常产出；pin 以删 `os.fchmod` 模拟。
- 弧封顶精度注释限定：0.02 mil 弦高保证只在所需
  步数不超过 8192 封顶时成立，超大半径封顶绑定后
  弦高随半径回升；pin 断言采样点数不超封顶。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace
tmp_verify，先清 /tmp/gtverify）：check1 **34** /
check2 56 / check3 64 / check4 **98** / kicad 16 /
attribute 20 / report_html 26 / inject 16 PASS /
coverage audit rc=0。新增 pin：check4 宏展开、check1
层次/端口/变体各一函数；attribute/check3/report_html
残留 pin 并入既有 TM 函数。无旧 pin 期望更新。

零案例：改前抓基线与改后同法序列化（sort_keys、剥
fixture 路径前缀）cmp 四文件逐字一致，无
malformed/unclosed/discarded 键：check1 41B
`2ef5570d97fc…`、check2 2129B `0524635de254…`、
check3 354B `79ca6e3510b4…`、check4 5143B
`04c41f8b77b3…`（本轮口径，不可跨轮比）。

## 6. TO 提案（实质面）

check4 宏光圈 flash 几何面横扫（宏图元铜皮进
spacing/bbox、%AB 块光圈几何展开）+ check2 层次/
多图面横扫（同位号跨图、符号模板复用冲突）+
kicad 封装变体面横扫（footprint 旋转/镜像/焊盘
形状变体）。
