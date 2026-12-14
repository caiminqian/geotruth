# T2 报告：六块真实板语料入册与 check3 首轮扫描

- 日期：2026-12-14
- 范围：把 6 块立创官网开源板的 `.epro2` 解包为 `.epru` 纳入本地语料区，登记进 `corpus/manifest.csv`，使用当前 `check3` 默认参数逐块扫描，并与 LogicPI FPGA G1 的残余结果作分类对照。
- 交付：本报告、`corpus/manifest.csv`、本地 commit。原始 `.epro2` 与解包文件均留在仓库外；没有执行 `git push`。

## 1. 结论摘要

六块样本全部完成解包、哈希登记和 `check3` 扫描，六次 CLI 均正常退出。本次扫描得到：

- 几何元素 **11,193** 个；发现 **4,547** 条；其中 **1,452 条 HARD**、**3,095 条 WARN**。
- HARD 内部分为 **1,059 条接触型**（`FOREIGN_NET_SHORT`）和 **393 条间距型**（`SPACING_VIOLATION`）。
- 六块板上反复出现的 HARD 类别集中在 `LINE-PAD`、`LINE-POUR`、`PAD-POUR`、`PAD-PAD` 和 `POUR-VIA`；没有出现只在某一块板上成立、能证明为单板特有偏差的新类别。
- 格式特殊的一块是 `gd32e230`：它带有两个 `docType=PCB` 的文档、近乎重复的线段与过孔记录；该行的数量适合作为合并上界，不能当作单份最终版图的独立计数。逐条证据与限制见第 7 节。
- 不把这次结果称为“零误报”。六块都是公开开发板，不存在编辑器 DRC 的独立 ground truth；`HARD` 是几何断言，不等于已证实的制造缺陷，也不能等价为“假阳性”。

需要特别区分 `WARN`：本轮 3,095 条 WARN 全部来自 POUR 层的 anti-pad 假设路径，即异网 PAD/VIA 或线段完整落在 `POUR` 多边形内，且外包络到 POUR 边框保留至少 `pour_clearance`。WARN 不是把发现改名为“无问题”，也不是本轮把阈值放宽后的结果。

## 2. 语料来源与解包

### 2.1 来源

六块原始文件位于 `~/workspace/browser_downloads/sess-1638767524/`。每一项是 zip 容器 `.epro2`，解包后只取其中的 `.epru` 文件；文件名改为稳定的英文标识，正文与原始压缩包成员逐字节一致。项目文件自身包含元件、符号、PCB 块与嵌入的封装定义，没有复制 `project2.json` 或空 `IMAGE/` 目录。

`corpus-files/`（本机路径为 `~/workspace/jlceda-ai-competition/corpus-files/`，仓库外）是本地可删除工作副本，不是本仓库的素材目录。原始 `.epro2` 仍保留在上述 `browser_downloads` 目录；本次没有把任何原始二进制加入 Git。

六个 `source_url` 是按项目标题拼出的 OSHWHub 候选路径。CSV schema 没有备注列，因此本报告将它们统一列为「待核」；本次没有在线逐条核验 HTTP 返回或页面内容，不能把它们当作已验证的公开抓取记录。若某条路径与实际项目页不符，应在后续单独窗口修正 URL；对六个 `.epru` 的 SHA-256 不会因此改变。

### 2.2 Manifest 登记

`corpus/manifest.csv` 是唯一登记表。原有 LogicPI 一行没有改动，六行追加如下：

```csv
stm32f103c8t6,2,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-di-kuo-xing-stm32f103c8t6-kai-fa-ban,https,b11710056c278d422ba9d6f5ee547e62d2cc37eb8ba6a614698aef01004214d5,2026-12-14,real
cooleasy-pico2,2,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-color-easypico2-kai-fa-ban,https,dd56af62896cc8619f1f025ad93861761ec4801f68aad572fd080c34fec9d9ae,2026-12-14,real
gd32e230,2,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-gd32e230-kai-fa-ban,https,ae1447f9a13077c8eaeab44e0576c7c0adc8cf6b3fae470da3a0ebac5769fac1,2026-12-14,real
liangshanpai,4,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-liang-shan-pai-kai-fa-ban,https,15e6f8dbd9fe89bebeb1d279a0abd2dae0bd09bfa38cf6af3d4975f46de71157,2026-12-14,real
liangshanpai-skystar,2,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-liang-shan-pai-tian-kong-xing-kai-fa-ban,https,bdf5e60c276b5dcf670cc0ac81c6f3520345aabac7816abbf68ea5c985a549c1,2026-12-14,real
esp32-s3,4,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-shi-zhan-pai-esp32-s3-kai-fa-ban,https,6e766b9afe867f94b777d627b573df6493fa3077a81ba4c10191c76c50150265,2026-12-14,real
```

这里的 `sha256` 是提取后的 `.epru` 成员的 64 位 SHA-256，不是 `.epro2` 压缩容器本身的哈希；这一口径与仓库已有的 `logicpi-fpga-g1` 行一致，也正好对应后续直接交给 `check3` 的文件。两层板的 `layer_count` 来自 PCB 块 `LAYER` 记录中 `use=true` 的物理层：未启用的 `Inner1`…`Inner32` 占位记录不计入层数。若后续要审计原始压缩包本身，可对保留在 `~/workspace/browser_downloads/sess-1638767524/` 的 `.epro2` 单独重算哈希；本表刻意不把容器哈希和成员哈希混用。

### 2.3 项目与实际层数

| board_id | 项目文件中的标题 | 层数 | 实际参与计数的 `LAYER` |
|---|---|---:|---|
| `stm32f103c8t6` | 立创·地阔星STM32F103C8T6开发板 | 2 | `TOP` + `BOTTOM` |
| `cooleasy-pico2` | 立创·ColorEasyPico2开发板 | 2 | `TOP` + `BOTTOM` |
| `gd32e230` | 立创·GD32E230开发板 | 2 | `TOP` + `BOTTOM` |
| `liangshanpai` | 立创·梁山派开发板 | 4 | `TOP` + `BOTTOM` + `PLANE GND` + `PLANE 3V3` |
| `liangshanpai-skystar` | 立创梁山派·天空星开发板 | 2 | `TOP` + `BOTTOM` |
| `esp32-s3` | 立创·实战派ESP32-S3开发板 | 4 | `TOP` + `BOTTOM` + `SIGNAL Inner3` + `SIGNAL Inner4` |

`liangshanpai` 的四层结构是外层两层加两个平面层，不是四个连续 `SIGNAL`。因此不得把其余 32 条未启用的 `Inner*` 记录误算成铜层；本表也没有把 `PLANE` 简化成普通 `SIGNAL` 来报数。

## 3. 扫描方法与口径

所有扫描均在仓库根目录执行同一命令形态：

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 \
  /home/hatch/workspace/jlceda-ai-competition/corpus-files/<board_id>.epru
```

本次没有修改阈值、网络名归一化、POUR 判定或元素过滤：默认保持 `min_spacing=6.0 mil`、`pour_clearance=6.0 mil`。每块的 JSON 完整输出先写入临时目录，再聚合成本报告；临时文件不入库。`wall` 为本次单轮 wall-clock，包含文件读取、解析、扫描和 JSON 序列化，不包含后续统计，也不是一组重复的稳态基准。

“主要类别”按发现记录的 `kind_a` 与 `kind_b` 排序，出现在 `detail` 中。一个物理短路可能在相邻 PAD 或重叠多于一处的线段下产生多条记录；表中的“条”是 finding 数，不是去重后的独立短路数。

## 4. 逐块结果

| board_id | 层数 | 元素数 | 元素构成 `LINE / VIA / PAD / POUR / FILL` | findings | HARD | WARN | wall |
|---|---:|---:|---|---:|---:|---:|---:|
| `stm32f103c8t6` | 2 | 667 | 464 / 85 / 114 / 4 / 0 | 183 | 69 | 114 | 0.419 s |
| `cooleasy-pico2` | 2 | 1,207 | 796 / 149 / 246 / 16 / 0 | 421 | 182 | 239 | 0.637 s |
| `gd32e230` | 2 | 1,062 | 745 / 79 / 234 / 4 / 0 | 788 | 404 | 384 | 0.661 s |
| `liangshanpai` | 4 | 3,093 | 2,438 / 429 / 213 / 9 / 4 | 969 | 191 | 778 | 1.687 s |
| `liangshanpai-skystar` | 2 | 2,839 | 1,800 / 686 / 338 / 3 / 12 | 785 | 123 | 662 | 0.951 s |
| `esp32-s3` | 4 | 2,325 | 1,532 / 216 / 552 / 11 / 14 | 1,401 | 483 | 918 | 0.800 s |
| **合计** | - | **11,193** | **7,775 / 1,644 / 1,697 / 47 / 30** | **4,547** | **1,452** | **3,095** | - |

### 4.1 HARD 的两类构成

| board_id | HARD 接触型 | HARD 间距型 | 合计 |
|---|---:|---:|---:|
| `stm32f103c8t6` | 54 | 15 | 69 |
| `cooleasy-pico2` | 102 | 80 | 182 |
| `gd32e230` | 316 | 88 | 404 |
| `liangshanpai` | 131 | 60 | 191 |
| `liangshanpai-skystar` | 101 | 22 | 123 |
| `esp32-s3` | 355 | 128 | 483 |
| **合计** | **1,059** | **393** | **1,452** |

上表的“接触型”是 `FOREIGN_NET_SHORT` 的 HARD 级；“间距型”是 `SPACING_VIOLATION`。没有一条 `SPACING_VIOLATION` 在 WARN，也没有用把间距型 finding 降级来取得结果；全部 393 条都低于当前 6 mil。

## 5. 主类分布与跨板共性

### 5.1 每块板的 HARD 主类

| board_id | HARD 数量最大的类别（按数量降序） |
|---|---:|
| `stm32f103c8t6` | `LINE-POUR` 31；`LINE-PAD` 23；`POUR-VIA` 7；`PAD-POUR` 7；`PAD-PAD` 1 |
| `cooleasy-pico2` | `PAD-POUR` 87；`LINE-POUR` 50；`LINE-PAD` 15；`POUR-VIA` 11；`POUR-POUR` 10；`PAD-PAD` 8 |
| `gd32e230` | `LINE-PAD` 288；`LINE-POUR` 72；`PAD-PAD` 24；`PAD-POUR` 12；`POUR-VIA` 8 |
| `liangshanpai` | `LINE-POUR` 80；`LINE-PAD` 64；`POUR-VIA` 14；`PAD-POUR` 10；`POUR-POUR` 6 |
| `liangshanpai-skystar` | `LINE-POUR` 59；`LINE-PAD` 36；`PAD-POUR` 11；`FILL-LINE` 6；`POUR-VIA` 4 |
| `esp32-s3` | `LINE-PAD` 208；`LINE-POUR` 125；`PAD-PAD` 106；`POUR-VIA` 18；`PAD-POUR` 14 |

六块中的五类共性可以直接看出：

- `LINE-PAD` HARD 在全部 6 块出现；其中 2 块超过 200 条。
- `LINE-POUR` HARD 在全部 6 块出现；其中 4 块超过 50 条。
- `PAD-POUR` HARD 在全部 6 块出现；`cooleasy-pico2` 达到 87 条。
- `POUR-VIA` HARD 在全部 6 块出现。
- `PAD-PAD` HARD 出现在 5/6 块；`liangshanpai` 本轮为 0 条。

### 5.2 六块合并后的类别合计

- `LINE-PAD`: 634 条 HARD（占 HARD 总数 43.6%）。
- `LINE-POUR`: 417 条 HARD。
- `PAD-POUR`: 141 条 HARD。
- `PAD-PAD`: 140 条 HARD。
- `POUR-VIA`: 62 条 HARD。
- 其余为 `POUR-POUR` 19、`FILL-LINE` 16、`FILL-VIA` 6、`FILL-POUR` 5、`FILL-PAD` 5、`PAD-VIA` 5、`VIA-VIA` 2，合计 58 条。

若只看 `WARN`，结构集中在三类：`LINE-POUR` 2,111、`POUR-VIA` 521、`PAD-POUR` 463，三者合计就是全部 3,095 条 WARN，且全部落在 POUR 的完整包络判定内。没有出现“为降低告警而压低阈值”的迹象；`min_spacing` 与 `pour_clearance` 仍为 6.0 mil。

### 5.3 与 LogicPI 的类别对照

LogicPI FPGA G1 的第三轮结果是单块六层板、11,309 个几何元素、5,267 条发现（1,346 HARD、3,921 WARN）。其 HARD 的主体是 LINE-PAD 522、PAD-PAD 224、LINE-POUR 197、VIA-POUR 143、POUR-PAD 55 等。T2 六块的 HARD 类别与这批结果来自同一套几何分类器；没有新的、独属于 T2 的类别。

不能据此把两组 finding 数直接相减。LogicPI 是单块六层密集板，T2 是 6 块不同板的混合汇总；`LINE-PAD` 在 T2 中占比更高、`LINE-POUR` 数量更多，主要反映样本组合不同，而不是本轮改了判定规则。跨板重复出现的同一类别也不等于误报：同一错误的多条几何断言可以同时出现在多块板上，但反过来，多块板上出现同一类别也不能作为“已证实是误报”的证据。

## 6. 对“误报类”的诚实口径

本次没有扩大或收紧阈值，也没有把某类发现从 HARD 改成 WARN 除既有 POUR 规则之外的任何规则。因此：

1. `PAD-PAD`、`LINE-PAD`、`LINE-POUR` 等 HARD 是几何扫描输出。没有编辑器 DRC、铜皮回读或实物测量作为外部基准时，它们可能是真实接触，也可能是模型/坐标语义误读；本报告不把任何一条自动判为“误报”。
2. `LINE-PAD` 里可能同时包含线端正好落在异网焊盘、线身横越焊盘铜环等不同子情形；`FOREIGN_NET_SHORT` 本身不区分这些子原因，也不表示 PAD_NET 网络一定与电气连通关系冲突。因此这批 finding 不能直接当作“引脚接反”或“短路”的最终裁决。
3. `PAD-PAD` 的不可判定性来自同层覆盖与焊盘近似：圆盘、矩形、电镀孔的模型都在；但若编辑器 DRC 已做 anti-pad/overlapping-pad 规则，几何重叠仍可能不是可制造短路。本轮没有删除它们。
4. 和 LogicPI 一样，`POUR` 只有铺铜意图，没有最终铜皮/anti-pad 记录。WARN 路径不是 `POUR` 下的“安全”结论；POUR 边缘切入 PAD 的 HARD 也不能粗暴降级。

所以“跨板共性”在本轮应表述为：**同一套判定器在不同几何上产生相同类别的候选，而不是同一批已验证的误报**。这正是为什么没有写 `0/6` 或 `0/n`，也没有把 1,452 条 HARD 换算成某种“准确率”。

## 7. 已知与未覆盖项

- **GD32 的双 PCB 文档**：`gd32e230.epru` 顶部有 2 个 `docType=PCB` 的 `DOCHEAD`，两者组件集合相同（各 36 个），但线段和过孔记录几乎重复：745 条 `LINE` 记录对应约 370 个不完全相同的几何线段，79 条 `VIA` 记录中有 40 个完全相同。当前 `check3` 会依次累积两份 PCB 文档的记录，因此该板的 `LINE`/VIA 数量及相互交叠的 finding 可能远高于单份数据；其绝对数不宜与其它单 PCB 板直接比。所以第 4 节的 GD32 行应视为“两份 PCB 文档合并后的上界”，不能当它是一份最终版图的逐次判定。是否应先做“同一次 PCB 多文档去重”属于后续扫描器问题，本轮不改 `check3`。
- **POUR 未最终铜皮**：与 LogicPI 相同，`POUR` 没有 `clearance`/`antipad`/最终 `POURED` 层。WARN 是几何可解析的保守标记，不是已确认无短路。
- **PLANE 层口径**：`liangshanpai` 的 PLANE 层不属于当前 `check3` 用作铜层的 `TOP` / `BOTTOM` / `SIGNAL` 集合；本轮该板的 PAD/POUR 记录实际落在外层或可识别的 SIGNAL 层，未发现因 PLANE 被直接丢弃的几何；但这仍意味着“4 层板的所有铜层都已由本轮几何覆盖”不能仅凭元素数推出。
- **线与线宽**：`LINE` 被当作 Segment，不把线宽展开成铜包络；间距型 finding 也没有替走线加半宽，所以它不是最终制板的最小线距口径。PAD 沿用既有圆形或矩形近似，本轮没有为异形焊盘新增猜测外形。
- **网名**：未做同名不同别名的自动合并；`$1N...` 等别名保持独立。也没有把 `GND` 与 `$1N...` 当作同一网络，除非源文件本身提供了等价关系。
- **未执行**：没有再调用编辑器 DRC，没有读取导出的 Gerber/制造包，也没有使用物理样品；因此本报告只回答“源记录几何上出现什么”，不回答“制造后是否真的短路”。
- **URL**：见第 2.1 节；六个 OSHWHub 路径仍待逐条核对，不能只凭 manifest 中的 URL 判定抓取成功。

## 8. 复现

```bash
cd /home/hatch/workspace/jlceda-ai-competition/geotruth
for b in stm32f103c8t6 cooleasy-pico2 gd32e230 liangshanpai liangshanpai-skystar esp32-s3; do
  PYTHONPATH=src python3 -m geotruth.cli check3 \
    "../corpus-files/$b.epru" > "/tmp/${b}.json"
done
```

逐块的 `HARD`、`WARN` 与时间不需要额外参数，但若要复核 JSON 中的 finding 字段，应保留 `detail` 中 `kind_a`、`kind_b`、`clearance`、`containment_margin`、`level` 等字段，不能只看计数而丢掉追溯信息。

## 9. 本地提交状态

- 本次变更只修改/新增 `corpus/manifest.csv` 与 `T2_REPORT.md`，没有改动 `src/`、测试或 `docs/`。
- 已按现有本地身份 `caiminqian <caiminqian@gmail.com>` 建立 commit；未执行 `git push`。
- 原始 `.epro2` 未进入仓库；`corpus-files/` 中的六份 `.epru` 是未跟踪的本地工作副本，不随这次 commit。
