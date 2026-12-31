# Round ADL 报告（queue H step 395）

无既有断言删除。

## 三面结论

1. **model 路径段首欧甘文（Ogham）**：合成探针无静默洞，sound pin——字母 Lo U+1681..U+169A、羽饰 Ps U+169B、反羽饰 Pe U+169C 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/羽饰段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字，空格符 Zs U+1680 段首/词内/段尾照空白账计一、未分配 U+169D..U+169F 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 32、计数循环未分配两例可跳过预算二/最小运行六十一、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 95 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ADI 强化，期望值合成探针实测）——单挂引号 "yes" 零计，二十三重复=22、空好交替二十对双序各 39、二十二裸原子双序各 22、二十一仅 bogus=41、多余 token 递增二十一节点=230、数值+引号+十七 bogus=36、二十一重复与 justify 双畸形=23、缺 justify/font 各 21；leader/center/radial 23/40、43/24、24/24；非 Edge.Cuts 零计，gr_text/fp_text/property 十五重复各计十四。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：一千零二十四分之一圈精确 pin（ADG 五百一十二分之一圈强化，含 argmin 来源）——0.17578125°…315.17578125° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 319 / check4 132 / kicad 530，函数合计 1313（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive cb463d2` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADM 提案（step 396，实质面）

model 路径段首卢恩文（Runic）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
