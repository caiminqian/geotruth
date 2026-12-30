# Round ACP 报告（step 373）

无既有断言删除。

## 三面结论

1. **model 路径段首巴厘文**：合成探针无静默洞，sound pin。字母 Lo U+1B05..U+1B33/U+1B45..U+1B4C、音乐符号 So U+1B61..U+1B6A/U+1B74..U+1B7C、数字 Nd U+1B50..U+1B59、标点 Po U+1B5A..U+1B60/U+1B7D..U+1B7E 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末 So 与标点及数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn/Mc 段首照孤儿账、块内未分配 U+1B4D..U+1B4F 与 U+1B7F 照未分配账（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped<=8`/`_ran>=40`，版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，巴厘文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ACM 强化）——十六重复=15、空好交替十四对双序各 41、十五裸原子双序各 15、十四仅 face=97、一好加八轮数值/引号/bogus=216、十四重复与 justify/hide 双畸形=19、缺尾=15、缺 hide/justify 各 14；leader/center/radial 16/42、17/92、17/99；非 Edge.Cuts 零计，gr_text/fp_text/property 九重复各计八。断言消息带 want。无判定改动。
3. **anchor circle×gr_line SE 旋转**：三十二分之一圈精确 pin（ACK 十六分之一圈强化，含 argmin 来源）——5.625°…320.625° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 168.75° 零 unknown、四元素、旋转端帽心精确。

## 网页席残差（ACK–ACN）

4. **Qwen NEEDS_WORK 残差：真洞修。** 嵌套 data 列表此前折叠计一，`(data ("a" "b" "c"))` 三 token 只计一，与逐 token 口径不符；现嵌套列表逐叶计（空嵌套列表计一、深嵌套递归逐叶、叶内容合法 base64 不豁免），三 token pin=3、混合 `"ab" ("cd" "ef")`=2。新增 `test_acp_ack_acn_web_residual_image_data_nested`。README 畸形披露补 image data 规则（引号 base64 字母表非空串加尾随至多两填充、引号数字形块零计、裸原子/引号垃圾/纯填充逐个计、空 data 计一、嵌套逐叶、单字母分块残片零计）。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 297 / check4 132 / kicad 483，函数合计 1244（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive e21eba2` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACQ 提案（step 374，实质面）

model 路径段首巽他文（Sundanese）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
