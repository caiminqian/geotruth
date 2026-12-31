# Round ADJ 报告（queue H step 393）

无既有断言删除。

## 三面结论

1. **model 路径段首统一加拿大土著语音节扩展文（Unified Canadian Aboriginal Syllabics Extended）**：合成探针无静默洞，sound pin——字母 Lo U+18B0..U+18F5 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点，通用组合记号段首照孤儿账、未分配 U+18F6..U+18FF 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 32、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 97 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ADG 强化，期望值合成探针实测）——二十三重复=22、空好交替二十一对双序各 62、二十二裸原子双序各 22、二十一仅 face=146、一好加十五轮数值/引号/bogus=405、二十一重复与 justify/hide 双畸形=26、缺尾=22、缺 hide/justify 各 21；leader/center/radial 23/63、24/141、24/148；非 Edge.Cuts 零计，gr_text/fp_text/property 十六重复各计十五。无判定改动。
3. **anchor circle×gr_line SE 旋转**：五百一十二分之一圈精确 pin（ADE 二百五十六分之一圈强化，含 argmin 来源）——0.3515625°…315.3515625° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 174.375° 零 unknown、四元素、旋转端帽心与侧/锚顶舌精确且 argmin 来源在位。
4. **ADA–ADF 网页席残差**：Qwen——ACY/ACZ 去重前后 distinct 行集逐项比对无丢失（ACY 零 33→27/计数 65→58、ACZ 零 33→25/计数 67→58，重复形 0xAA7B/0xAA7C/0xAA7D 与 0xA9E5 等各存活一例，无需恢复），零循环守卫由 _zskipped<=5/_zran>=20 收紧为精确 _zskipped==0/_zran==27 与 ==25。书生——Tai Tham 标点 Po U+1AA0..U+1AA6/U+1AA8..U+1AAD 注释范围本已齐全、行为 pin 在位；梅泰扩展文组合记号 Mc U+AAEB/U+AAEE/U+AAF5 与 Mn U+AAEC..U+AAED/U+AAEF/U+AAF6 原仅泛称 Mc/Mn，显式范围已补入 kicad.py 与测试注释，U+AAF5/U+AAF6 词内零计/段首计一 pin 本在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 317 / check4 132 / kicad 526，函数合计 1307（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3dd5772` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADK 提案（step 394，实质面）

model 路径段首统一加拿大土著语音节扩展 A 文（Unified Canadian Aboriginal Syllabics Extended-A）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
