# Round TJ 报告（queue H step 133，实质面）

基线 `11387f3`，代码+测试提交 `d5f03b1`，本报告随后提交。no push，
stage 按文件名，无关报告改动（EQ/ES/EX/FL/HS/IA/JE 等）未碰。

## 1. check1 原理图几何面

合成证明改前坐实：

- 退化零长 LINE 落在引脚/标号重合点上，同时压掉
  NET_FLAG_UNATTACHED 与 PIN_UNCONNECTED——绕过"仅坐标重合
  不构成连接"的核心判据。现与 check2 同口径排除出几何并
  计数 `malformed_check1_degenerate_line_inputs`（旧 pin
  期望同步更新，逐处注释）。
- 同时带 Designator 与 Global Net Name 的实例只当标号、
  引脚整组漏检；现两者都检。重复引脚模板同坐标重复
  finding；现同实例同坐标只报一次。
- `point_on_segment` 叉积绝对 EPS 容差在长段上误判精确
  共线点未附着（1e9 量级随机共线点约 35% 被拒）；现垂距
  容差随段长缩放。`segments_touch` 内部交叉改叉积精确
  符号判定。
- 共线重叠、T 形接触、共线间隙、镜像旋转组合（先镜像
  后旋转）此前已正确，pin 住。导线十字交叉按接触判连通
  维持不变：fixture 无 junction 连接点记录可区分"交叉
  不连接"，改判会对以交叉段表达的连接点制造假分岛，
  已在模块 docstring 披露为已知限制并 pin 住。

## 2. check2 符号-封装映射面

合成证明改前坐实：

- 原理图引脚网络与 PCB 焊盘网络从不对比：两端网络互换
  （pin1=GND/pad1=VCC、pin2=VCC/pad2=GND）零 finding，
  只在 summary 并排展示。现两侧都已知且不一致报
  `PIN_PAD_NET_MISMATCH`（casefold 口径同一侧未知不猜；
  参照表标为对称的器件编号对调电气等价、视为不可检，
  跳过本判定，沿既有裁决不制造假阳性）。既有 swap/
  collapse/cathode/string-boolean 案例期望随新 finding
  同步更新（错误数各 +1，逐处注释）。
- 同号引脚/焊盘在编号字典里静默后写覆盖，编号集合仍
  相等零 finding；现报 `DUPLICATE_PIN_NUMBER` /
  `DUPLICATE_PAD_NUMBER`。
- 两侧型号都在参照表中且不一致此前静默取原理图侧参照；
  现报 `MODEL_MISMATCH`。一侧不在参照表时型号形态差异
  （符号名 vs DeviceName）不可判，不报告。
- 单侧重复位号此前只进 unmatched 列表无 finding；现
  任一侧重复即报 `DUPLICATE_DESIGNATOR`，单侧单个仍是
  普通 unmatched。
- 引脚号形态 `"01"` 与 `"1"` 不猜规范化，编号不一致
  披露，pin 住。

## 3. attribute 归因面

合成证明改前坐实：

- 构造参数：`api_key=123` 被 str() 强制成密钥、
  `base_url=123` 裸抛 AttributeError、`timeout<=0` 照常
  接受、`max_tokens="abc"` 裸抛 ValueError、True 变 1、
  负数进 payload；现统一 `AttributionModelConfigError`。
- 请求/解析：URLError/超时裸抛（propose 只包装
  HTTPError）、`choices` 为 dict 时 KeyError、深嵌套
  JSON RecursionError、重复 JSON 键静默后值覆盖；现
  统一 `AttributionModelError`，回退确定性树不变。
- 模型输出形态：重复 cause_id 原样保留、evidence id
  非字符串 str() 伪造命中、候选/claim 无界；现拒绝
  整份（候选 <=64、claim <=4000、cause_id <=128）。
- `detail` 非映射时顶层几何/网络字段整表丢弃、归因
  降级无证据升级；现回退顶层字段。证据非有限浮点
  （NaN clearance）原样进 data 序列化出非法 JSON；
  现递归清洗为 None（tuple 形态保留）。
  `island_n_labels=2.0` 此前不认、多标签候选静默丢失；
  现认整数值浮点、bool 不算计数。空候选拒绝回退
  此前已正确，pin 住。

## 4. TI 交叉残留两项

- hook 计数行级回滚：重复键+截断同行此前双计
  （duplicate_keys + malformed_lines）；现畸形行只计
  `malformed_record_lines`，该行 hook 计数回滚到行首
  快照，成功行照常计数。非 dict head/body 行同口径。
- UTF-16 无 BOM 首部中文为主：NUL 奇偶嗅探失效整文件
  零记录；现含 NUL 的可疑 UTF-8 文件零记录时二次尝试
  UTF-16LE/BE（LE/BE 中文首部均救援），仍零记录则
  恢复原畸形行计数披露，不静默。正常 UTF-8 流式不变。

## 5. 测试与零案例

20 脚本 plain runner 全 rc=0（TMPDIR 指向 workspace
tmp_verify，先清 /tmp/gtverify）：check1 **29** /
check2 **53** / check3 61 / check4 95 / kicad 16 /
attribute 18 PASS / report_html·inject PASS /
coverage audit rc=0。新增 pin：check1 几何+TI 残留、
check2 映射、attribute 畸形各一；旧 pin 期望更新均为
新 finding/新几何口径，逐处注释注明。

零案例：改前抓基线与改后同法序列化（sort_keys、剥基线
路径）cmp 四文件逐字一致，无 malformed/unclosed/
discarded 键：check1 63B `f1526b192434…`、check2 1204B
`142f32167c9c…`、check3 341B `f33d84e708a1…`、check4
6605B `c008740369df…`（本轮口径，不可跨轮比字节数）。

## 6. TK 提案

extract 放置面新鲜横扫（重复位号/同名多封装/旋转镜像
组合坐标）+ check3 层叠面横扫（同层异网间距/内层铜皮
映射）+ cli report 面畸形横扫（输出路径/覆盖/编码）。
