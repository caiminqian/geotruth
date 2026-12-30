# Round ACO 报告（step 372）

无既有断言删除。

## 三面结论

1. **model 路径段首爪哇文**：合成探针无静默洞，sound pin。字母 Lo U+A984..U+A9B2、延长符 Lm U+A9CF、数字 Nd U+A9D0..U+A9D9、标点 Po U+A9C1..U+A9CD/U+A9DE..U+A9DF 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/Lm 段首词尾/首末标点与数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn/Mc 段首照孤儿账、块内未分配 U+A9CE 与 U+A9DA..U+A9DD 照未分配账（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped<=8`/`_ran>=40`，版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，爪哇文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ACL 强化）——单挂引号 "yes" 零计，十六重复=15、空好交替十三对双序各 25、十五裸原子双序各 15、十四仅 bogus=27、多余 token 递增十四节点=104、数值+引号+十 bogus=22、十四重复与 justify 双畸形=16、缺 justify/font 各 14；leader/center/radial 16/26、29/17、17/17；非 Edge.Cuts 零计，gr_text/fp_text/property 八重复各计七。断言消息带 want。无判定改动。
3. **anchor circle×gr_rect SE 旋转**：三十二分之一圈精确 pin（ACJ 十六分之一圈强化，含 argmin 来源）——5.625°…320.625° 八旋转四舌/锚顶/对角舌恒 0.5、南舌 argmin 恒元素 1/锚顶舌恒元素 0、SE 角探针恒 3√2−3、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、type 序与点数不变；文件解析 footprint 旋转 168.75° 零 unknown、二元素、旋转南/东舌精确。

## 网页席残差（ACK–ACN）

4. **DeepSeek PASS 残差：真洞修。** 空 `(data)` 零 token 已计一（pin 落地，重复 data 叠加计二）；纯填充 `(data "=")`/`(data "====")` 静默零计真洞修——data token 须为引号 base64 字母表非空串加尾随至多两填充，中置/超量填充逐个计；`(data "A")` 单字母作分块残片口径零计（既有 "ab"/"cd" 分块 pin 同口径，不要求单 token 长度为四的倍数）。新增 `test_aco_ack_acn_web_residual_image_data_empty_padding`。
5. **玻尔 NEEDS_WORK 残差：守卫预算修。** Yi 计数循环可跳过未分配例 8 个而预算 `_skipped<=5`，未来运行时全跳过将假红；预算改 8，爪哇文同形 8 例同改。data 畸形 padding 口径与 DeepSeek 残差合并（见上）。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 296 / check4 132 / kicad 480，函数合计 1240（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive d2e0d83` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACP 提案（step 373，实质面）

model 路径段首巴厘文（Balinese）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
