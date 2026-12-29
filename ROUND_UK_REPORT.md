# Round UK 报告（queue H step 160，实质面）

基线 `a336f5b`，代码提交 `1fabcc9`。合成证明先行，三面复核 + UJ 交叉验证追加。

## 1. Gerber %SR 内 %ABD 定义作用域与 %AB bounds 组合复核

- 真洞：%AB 模板内嵌套 %ABD 此前照常全局注册——同号覆盖模板外既有定义（如外层 D12=9 被模板内 D12 模板覆盖）、闭块后 flash 按模板内几何判，与模板内 %ADD/%AM 不泄漏口径分裂；含 %AB 模板 %SR 内定义、%SR 内 %AB 模板内嵌套两形态。
- 现嵌套定义只属外层模板体（展开子解析注册），不入全局表、不销毁既有同号定义；模板内引用（含 %SR 内引用展开判宽 21、%SR 后引用判 1）照常判。
- %SR 内顶层 %ABD 全局注册口径不变（同 %ADD/%AM）：块内 flash 展开、闭块后引用、同号覆盖外层、body 含 %SR 判宽 21，pin 锁定。既有 SB/SH/SK/SL/SM/SN 嵌套入表 pin 随口径更新（嵌套缺闭合维持旧口径、未闭合计数披露）。

## 2. KiCad netclass clearance 与 zone connect clearance 组合冲突披露复核

- 真洞：POUR 内异网元素余量重判只看 connect_pads 声明（无声明只看全局 pour_clearance 假设），两网 netclass 间隙更大时余量不足仍降 WARN 假绿——connect 0.05mm + netclass 0.2mm（任一网）、余量 3.9mil 此前 WARN；无 connect + netclass 0.5mm、余量 15.7mil 同假绿。
- 现余量要求取 connect（仅 PAD）/全局假设与两网 netclass 对阈值之大：余量不足恢复 HARD，netclass 占优但余量达标仍 WARN 且要求按 netclass 披露；detail 披露 `netclass_clearance` 与 `connect_pads_clearance` 两声明值。LINE 不受 connect 约束但受 netclass 约束（TT 口径不变）。
- clearance 两关系并存计数口径（UJ 交叉残留）：netclass 与 connect 声明值不同是两关系取大生效，不计 `zone_rule_conflict_count`，冲突披露只在 finding detail 两声明值，pin 锁定。

## 3. check3 环形圆与多边形元素凹舌 margin 取样边界复核

- 元素侧整环包住判定此前只取环带单取样点 (+mid,0)，与 POUR margin 72 点过半口径（UI/UJ）分裂；现同口径环带 72 点取样、边界点计半、过半在铜区才判包住返负半环宽。
- 合成探针既有形态全口径正确，旋转一致性 pin 锁定：整环包住（带洞半宽 10/19、偏心洞，scan 判 SHORT HARD）、扇形恰半环/过半/未过半、凹舌舌尖至钻孔内/环带中线/恰切外边、整块落钻孔正间隙。

## 4. UJ 交叉验证追加

- 尾随 %FS 拆行 G04 判定改末段命令判定：此前尾随段前任一处含 "G04" 即不拆——坐标段前有注释段（`G04 a*0 b*X..D03*%FS`）或坐标后注释段（`X..D03*G04 note*%FS`）尾随 %FS 漏拆零计数、规范形态亦不应用。%FS 恒在 * 块终结之后为独立命令，现照常拆行；注释内字样（G04 与 %FS 间无 * 分隔）不拆不计数，口径不变。
- 注释链 %FS 计数口径注明：链后规范 %FS 救援应用（dec 生效）、无终止符计 `malformed_format_commands` 不应用，pin 锁定。
- clearance 两关系并存计数口径见 §2。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 82→83 / check4 121→122 / kicad 39→40，coverage audit rc=0。
- 结案门：提交版树（`git archive 1fabcc9` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UL 提案（实质面）

Gerber %AB 模板内 %SR 定义作用域与 bounds 缓存失效组合复核 + KiCad netclass clearance 与 pad clearance 组合冲突披露复核 + check3 环形圆与弧采样元素凹舌 margin 取样边界复核，各补 pin；交叉验证窄残留追加。
