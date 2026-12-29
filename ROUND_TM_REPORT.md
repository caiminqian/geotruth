# Round TM 报告（queue H step 136，实质面）

基线 `9fce92f`，代码+测试提交 `f598911`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. check2 引脚功能面

合成证明改前坐实：

- 对称器件只豁免编号置换、此前却整段跳过：pin 网
  {VCC,GND} 对 pad 网 {SIGA,SIGB} 的任意错配零 finding；
  同名异号（两脚同名 "1" 对参照 {1,2}）同样静默。现
  网名/功能名多重集（casefold）不一致各报一条汇总
  PIN_PAD_NET_MISMATCH / PIN_FUNCTION_MISMATCH（$ 自动名
  降级 info 同 TK 口径）；置换形态零 finding 不变，任一
  侧未知不猜。
- PIN_NET_COLLAPSE 大小写变体漏报：两焊盘 GND/gnd 此前
  精确相等才报，与 mismatch 的 casefold 口径分裂。现
  casefold 判定（_as_text 已 strip）。
- 角色冲突：参照同时标 symmetric 与 polarity_sensitive
  时此前仍按编号报两条 POLARITY_NET_SUSPECT；对称意味着
  对调等价、极性无从落脚，现对称优先跳过极性判定。
- 已知边界 pin 住不改：参照多出引脚（NC 省略）不报、
  三脚同网不报 collapse（两端旁路逻辑只适用两脚）、
  polarity_roles 未知角色值不猜。

## 2. check3 间距带面

合成证明改前坐实：

- 同网豁免精确字符串相等：GND 与 gnd / " GND" 接触假报
  FOREIGN_NET_SHORT，与 check1 标号分组、check2 网对账
  casefold 口径分裂。现 `_net_identity`（strip+casefold）
  统一同网豁免、铜岛标签计数与元素身份键；显示名原样。
- 弧线包络弦高误差：固定 5° 采样步长下弦高随半径放大，
  r=10000 mil 时每段约 9.5 mil——弧帽区真接触漏报
  （y=28 零 finding、y=24 只报间距 4.697，真值 SHORT）。
  现步长随半径自适应、弦高压到 0.02 mil、步数封顶
  8192；小半径弧采样点不变（既有精确 pin 全过）。
- 阈值参数面：min_spacing=inf 在网格分桶裸崩 ValueError
  （cannot convert float NaN）、nan 静默退化 0 阈值漏报
  间距、负值/bool/str 静默接受。直接调用 scan_elements
  不受 CLI 守卫保护，现 min_spacing/pour_clearance 统一
  校验有限非负数（bool 不算），违例 ValueError。
- 阈值边缘 pin 住：间距恰 6.0 不报、5.999 报
  SPACING_VIOLATION，阈值未调。

## 3. attribute 证据面

合成证明改前坐实：

- 候选 cause_id="finding-context" 与根节点 id 碰撞此前
  原样接受，下游按 id 引用歧义。现保留名整份拒绝、
  回退确定性树。
- 完全重复候选（claim+evidence+action 全同、仅 id 不同）
  此前双记占两席。现保留首条、其余顺序稳定不变。
- 证据数据不可序列化形态裸崩：set/bytes 使
  json.dumps(tree.to_dict()) TypeError、自引用容器
  RecursionError。现 `_json_safe` 补齐：set 按 repr 排序
  成 list、bytes UTF-8 replace 解码、循环引用/超深嵌套
  降级 None、非字符串键转字符串、未知类型降级 None。

## 4. TL 交叉残留三项

- 源位号 casefold 冲突披露+不猜：源工程 AB1/ab1 并存时
  外部 Ab1 此前经 setdefault 静默命中排序首个。现与
  check2 参照冲突同口径：冲突组 fold 查找不猜（外部按
  EXTRA、源按 MISSING 披露），精确命中不变；计数
  `source_designator_casefold_conflicts` 进 coverage
  动态键（语义：每冲突组超出首个的变体数）。
- cli 临时文件权限与 fd 清理：mkstemp 恒 0600，replace
  后报告权限此前被收紧；现按 umask 恢复 0666 & ~umask。
  fd 所有权移交 fdopen 前失败显式关闭，异常路径统一
  清理临时文件（BaseException 亦然）。
- casefold_reference_model_conflicts 计数语义文档化：
  每冲突组超出首个的不同型号数（同 fold 三型号计 2）；
  完全同名重复行计 duplicate_reference_models、不进
  本计数；载入即全表统计、与查没查到无关。pin 同步
  更新 TL 既有期望（1→2 并断言 duplicate=1）。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace
tmp_verify，先清 /tmp/gtverify）：check1 **33** /
check2 **56** / check3 **64** / check4 **97** / kicad 16 /
attribute 20 / report_html 26 / inject 16 PASS /
coverage audit rc=0。新增 pin：check2 对称多重集+
collapse 大小写+角色冲突、check3 同网变体+阈值边缘+
参数面+大半径弧帽、check4 源位号冲突、attribute 保留
名+重复候选+证据序列化、report_html umask 权限各一；
TL 既有冲突 pin 期望按新语义更新并注释。

零案例：改前抓基线与改后同法序列化（sort_keys、剥
fixture 路径前缀）cmp 四文件逐字一致，无
malformed/unclosed/discarded 键：check1 46B
`de2c0085e4c5…`、check2 2093B `213c4d963438…`、
check3 359B `ebd2f70da63d…`、check4 5173B
`c04afceb7985…`（本轮口径，不可跨轮比）。

## 6. TN 提案（实质面）

check4 光圈宏图元几何面横扫（宏 primitive 展开/旋转/
变量代入）+ check1 层次图面横扫（子图复用/端口映射/
同名标号作用域）+ extract 封装变体面横扫（同型号多
封装/引脚映射变体/镜像旋转组合坐标）。
