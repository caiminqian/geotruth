"""检查②：符号引脚 ↔ 封装焊盘 ↔ 参照表引脚定义三方映射核验（v1，直解路）。

对同一工程的 ``.esch2``（原理图）与 ``.epcb2``（PCB）做逐器件对账：先把
符号引脚的编号/名称/网络、焊盘的编号/几何/网络对齐，再与仓内策展的
``pin_refs.json`` 比对，报告编号集合不一致、功能定义不一致或极性网络可疑等
发现。检查②只证明“实现是否符合所声明的引脚定义”；它不判断网络拓扑（检查①）
或异网几何间距（检查③），也不把“未找到参考表”当作错误。

格式盘点（2026-12-11，客户端 4.1.126，以下字段名均为实测值，不另造命名）：

符号侧（``tests/fixtures/demo/P1.esch2``）：

- ``PIN`` 记录即符号引脚模板：body 有 ``partId``、相对坐标 ``x``/``y``、
  ``rotation`` 与导线外观字段；**编号与名称不在 ``PIN`` body 里**。实测它们是
  ``ATTR`` 记录：``parentId`` 指向 ``PIN`` 的 head id，``key`` 分别为
  ``"Pin Number"`` 与 ``"Pin Name"``，``value`` 为字符串。``ATTR`` 还带
  ``partId``；同一文件中不同符号文档可能复用 head id（例如 ``e11`` 同时出现在
  LED 与电源符号），因此按 ``(partId, parentId)`` 关联，不能只按 parentId 关联。
- ``COMPONENT`` 实例 body 给出 ``partId``、画布绝对坐标 ``x``/``y``、
  ``rotation``、``isMirror``。实例的 ``Designator`` ATTR 为位号；型号不直接
  放在实例 body 上。本实现从同文件 ``SYMBOL`` 文档里的 ``ATTR key="Symbol"``
  （其 ``partId`` 为库内型号）取到型号；若缺失，则回退到 ``partId`` 中最后一个
  点号之前的部分（``0603WAF1002T5E.1`` → ``0603WAF1002T5E``）。
- PIN 所在网络不在 ``PIN`` 上。按几何推导：把 PIN 模板经实例
  ``(x,y,rotation,isMirror)`` 变换到画布后，若落在某条 ``LINE`` 上，再取这条
  线段上网络标号实例的 ``Global Net Name``。Demo 中只有 VCC/GND 两个网络标号，
  ``$1N1`` 线段没有标号，因此这条线的符号引脚网络保持 None（未知）；本工具
  不把 PCB 侧网络名回填到符号侧。

封装侧（``tests/fixtures/pcb_wired/PCB2.epcb2``）：

- PCB ``COMPONENT`` 记录的 body 有 ``x``/``y``/``angle``、``isMirror``，但**没有
  ``partId``**；型号在 ``attrs.DeviceName`` 的 JSON 字符串里（如
  ``{"name":"KT-0603R",...}``），位号另存于 ``Designator`` ATTR。
- ``PAD`` 几何位于 ``FOOTPRINT`` 文档：body 的 ``num`` 是焊盘编号（字符串），
  ``centerX``/``centerY`` 是相对器件原点的偏移；``PAD`` 自身的 ``netName``
  实测为空。
- 网络来自 PCB 文档的 ``PAD_NET``：head id 是组合串
  ``["PAD_NET", 元件 uuid, 焊盘编号, pad 图元 id]``，body 的 ``padNet`` 为网络
  名。本实现以第四段的 pad 图元 id 把网络关联到对应的 ``PAD``；第二段的编号在
  detail 中记录，不覆盖 ``PAD.num``。``PAD`` 的绝对中心按
  ``(centerX, centerY)`` 与 ``COMPONENT`` 的 ``x/y/angle`` 换算，在输出中给出；
  形状/面积不参与判定。
- 器件两侧以 ``Designator`` 精确配对（忽略大小写和首尾空白）。无位号的符号
  实例（如电源标号）与 PCB 器件不强配对；它们只计入 coverage，不产生错误。

覆盖边界（与本模块的输出保持一致）：

- BGA/异形封装没有专门分支：只要 ``PAD.num`` 与参照表键可读，就按编号集合
  对账；本语料没有 BGA。多单元符号没有按 unit 分组，匹配单位仍以
  ``Designator``/``partId`` 为准；本语料的器件均为单物理实例。
- PCB 侧的 ``isMirror`` 坐标分支没有独立语料实测：Demo 的 D1/R1 在两个
  fixture 中均为非镜像，因此绝对中心换算只在非镜像路径上与真实导出比对过。
  镜像分支仍按现有约定参与中心输出，本语料不把该分支的坐标结果当作已验证事实。
- 参照表不在线抓取 datasheet。``pin_refs.json`` 是仓内策展数据，每条显式写
  来源；没有条目时只给 ``NO_REFERENCE`` 信息级结果，绝不猜测引脚功能。
  参照表形态（Round NS 钉住）：编号/功能先经 ``_as_text`` 归一（去首尾空白、
  非字符串标量转文本、bool 视为缺失），功能名比对大小写不敏感；``01`` 与
  ``1``、``A1`` 与 ``1`` 是不同编号，不做数值/球栅位置猜测。
  ``symmetric`` / ``polarity_sensitive`` 只认 JSON 布尔 ``true``，字符串
  ``"false"`` 等畸形值不启用对应判定。畸形/缺失形态只计数披露、不猜：
  ``coverage`` 在非零时才带 ``reference_rows_rejected``（非 dict 行、无型号、
  ``pins`` 非 dict 或归一后为空）、``reference_pins_dropped``（编号/功能为空
  或归一后编号重复被后写覆盖）、``duplicate_reference_models``（同型号后写
  覆盖）、``reference_pins_unmatched``（已配对器件的参照编号不在符号∪焊盘
  编号中）、``symbol_pins_without_reference``（已配对且有参照时符号编号不在
  参照表中）；全零时不带这些键，基线输出逐字节不变。
- 变换输入形态（Round NT 钉住，RM 补超大 int）：``rotation``/
  ``angle`` 只认有限 JSON 数字，``isMirror`` 只认 JSON 布尔
  ``true``；``None`` 视为未设。字符串数字/``"false"``、bool 角、
  NaN/inf、溢出超大 int 等畸形值不猜
  几何，只计数披露（``coverage`` 非零才带
  ``malformed_rotation_inputs`` / ``malformed_mirror_inputs``），
  并回退既有默认（角 0.0、非镜像）。变换合成顺序为先镜像
  （只翻转 x）、后旋转、再平移；无缩放/剪切参数，不可表示。
- 原理图 LINE 端点形态（Round QS 钉住）：``_load_schematic`` 的
  LINE 分支读 ``startX``/``startY``/``endX``/``endY``；合法有限
  数字（int/float，排除 bool）与可 ``float()`` 解析为有限数的数字
  字符串（既有合法行为不变、不计数）构造线段；任一端点缺失/
  ``None``/bool/容器/非数字串/NaN/inf（含字符串形态）整条 LINE
  跳过一次并计数（``coverage`` 非零才带
  ``malformed_check2_line_endpoint_inputs``），线段不入几何；
  合法解析后 ``start == end`` 的退化线段照旧丢弃不计数。
- 原理图 PIN/COMPONENT 坐标形态（Round QU 钉住）：PIN 与
  COMPONENT 记录的 ``x``/``y`` 复用同一严格有限判定（有限
  int/float 非 bool 与可 ``float()`` 为有限数的数字字符串为
  合法、不计数）；缺失/``None``/bool/容器/非数字串/NaN/inf/
  溢出大整数整条记录跳过并逐记录计数一次（空 body 为删除
  墓碑、跳过不计数；``coverage`` 非零
  才带 ``malformed_check2_pin_coordinate_inputs`` /
  ``malformed_check2_component_coordinate_inputs``），不加入
  几何；合法输入字节不变。
- PCB PAD/COMPONENT 坐标形态（Round QV 钉住）：PAD
  ``centerX``/``centerY`` 与 PCB COMPONENT ``x``/``y`` 复用
  同一严格有限判定（合法形态同 QU）；缺失/``None``/bool/
  容器/非数字串/NaN/inf/溢出大整数整条跳过并计数一次
  （PAD 逐记录、COMPONENT 逐构造；空 body 为删除墓碑、
  跳过不计数；``coverage`` 非零才带
  ``malformed_check2_pad_coordinate_inputs`` /
  ``malformed_check2_pcb_component_coordinate_inputs``），
  不再默认 0.0、静默 skip 或 ``float()`` 崩溃；合法输入
  字节不变。
- PAD ``num`` 形态（Round PH 钉住）：只认字符串（沿 ``_as_text``
  去首尾空白、空串视为缺失）；缺失/``None`` 视为未设不计数。
  在场但非字符串（int/bool/float/list/dict 等）不猜编号，只计数
  披露（``coverage`` 非零才带 ``malformed_check2_pad_num_inputs``）
  并回退 ``None``；此前 int ``2`` 经 ``str()`` 误连编号 ``"2"``、
  bool 被静默吞掉，均无披露。
- 原理图 ATTR ``key`` 形态（Round PR 钉住）：只认字符串原样
  （与 ``"Symbol"``/``"Pin Number"``/``"Pin Name"`` 精确比较，
  不 strip/lower，兼作属性字典键）；缺失/``None`` 视为未设
  不计数。在场但非字符串（含 ``0``/``False``/``[]``）不猜键名，
  只计数披露（``coverage`` 非零才带
  ``malformed_check2_attr_key_inputs``）并回退 ``""``（不进
  属性字典、不覆盖合法同名属性）；此前 ``123``/``["Symbol"]``
  经 ``str()`` 静默强制后永不命中，符号/引脚链接静默丢失。
- PCB ATTR ``key`` 形态（Round PS 钉住）：与原理图侧同口径
  只认字符串原样（兼作属性字典键，下游按 ``Designator``/
  ``DeviceName`` 精确查表，不 strip/lower）；缺失/``None``
  视为未设不计数。在场但非字符串（含 ``0``/``False``/
  ``[]``）不猜键名，只计数披露（``coverage`` 非零才带
  ``malformed_check2_pcb_attr_key_inputs``，与原理图侧计数
  拆分以便定位到文件）并回退 ``""``（不进属性字典、不覆盖
  合法同名属性）；此前真值畸形经 ``str()`` 静默强制后永不
  命中、假值畸形被真值门跳过，位号/型号链接静默丢失。
- 原理图 DOCHEAD ``uuid`` 形态（Round PZ 钉住）：只认字符串
  （沿 ``_as_text`` 去首尾空白、空串视为未设）；缺失/``None``
  视为未设不计数。在场但非字符串（含 ``0``/``False``/
  ``[]``）不猜分桶键，只计数披露（``coverage`` 非零才带
  ``malformed_check2_doc_uuid_inputs``）并回退 ``None``
  （不建桶，符号型号只剩 partId 路径）；此前 ``123``/
  ``["u1"]``/``0`` 经 ``str()`` 误连元件 ``Symbol`` 属性的
  同字面字符串、bool 被静默吞掉，均无披露。PCB 加载器从不
  消费 ``uuid``（死存储已删），不读不计数。
- PCB COMPONENT/PAD ``id`` 形态（Round QA 钉住）：head
  只认非空字符串原样（不 strip）；head 缺失/``None``/``""``
  视为未设并回退 body ``id``（同口径判定）；在场但非字符串
  的畸形值（含 ``0``/``False``/``[]``，无论 head 还是被取用
  的 body）不猜身份，只计数披露（``coverage`` 非零才带
  ``malformed_check2_pcb_component_id_inputs`` /
  ``malformed_check2_pcb_pad_id_inputs``，按种类拆分）并
  回退 ``""``、不读另一处 id；此前 ``str(head or body or
  "")`` 使真值畸形 ``123``/``["c1"]`` 经 ``str()`` 误连
  ATTR ``parentId`` / PAD_NET 段的同字面字符串，假值畸形
  则塌缩进 body id，均无披露。回退 ``""`` 与合法空 id 同形：
  COMPONENT 不进 ``components``、PAD 跳过记录，不建匿名桶。
- 原理图 COMPONENT/PIN head ``id`` 形态（Round QB 钉住）：
  只认字符串原样（不 strip），无 body 回退（body ``id``
  从不读取）；缺失/``None``/``""`` 同为未设不计数。在场
  但非字符串的畸形值（含 ``0``/``False``/``[]``）不猜
  身份，只计数披露（``coverage`` 非零才带
  ``malformed_check2_component_id_inputs`` /
  ``malformed_check2_pin_id_inputs``，按种类拆分、与
  PCB 侧 ``pcb_`` 键区分）并回退 ``""``；此前
  ``str(head or "")`` 使真值畸形 ``123``/``["c1"]`` 经
  ``str()`` 误连 ATTR ``parentId`` 的同字面字符串，假值
  畸形塌缩为 ``""``，均无披露。回退 ``""`` 与合法空 id
  同形且记录保留（与 QA 丢弃相反）：COMPONENT 仍实例化
  并挂引脚，只是 ``attrs`` 无 ``""`` 键（空 ``parentId``
  被真值门挡下）故无位号/型号属性/网络标号 join；PIN
  仍保留，且 ``pin_attrs`` 接受空 ``parentId``，故与
  合法空 id 一样可命中空 parent 的 Pin Number/Name。
- 原理图 ATTR ``parentId`` 形态（Round QC 钉住）：只认
  字符串原样（不 strip，兼作 ``attrs`` 键与
  ``pin_attrs[(partId, parentId)]`` 键的第二元）；缺失/
  ``None`` 视为未设不计数，合法 ``""`` 只进
  ``pin_attrs``（空 id PIN 的桶）、不进 ``attrs``，既有
  分支不对称不变。在场但非字符串的畸形值（含
  ``0``/``False``/``[]``）不猜 parent，只计数披露
  （``coverage`` 非零才带
  ``malformed_check2_attr_parent_id_inputs``，单键：同一
  记录同一读点供两分支、Pin Number 本就双存，拆键会
  双计）并回退 ``None``（两分支都不存、不建桶：回退
  ``""`` 会伪造空 id PIN 的 join、且使 ``attrs`` 出现
  原本不可达的 ``""`` 键让空 id COMPONENT 可 join）；
  此前真值畸形 ``123``/``["c1"]`` 经 ``str()`` 误连合法
  字符串 id 的同字面，假值畸形被 ``attrs`` 真值门挡下
  却落入 ``pin_attrs`` 的 ``"0"``/``"False"``/``"[]"``
  桶，均无披露。
- PCB ATTR ``parentId`` 形态（Round QD 钉住）：与原理图
  侧同口径只认字符串原样（不 strip，兼作 ``attrs`` 键，
  下游按 PCB COMPONENT id 查 Designator/DeviceName）；
  缺失/``None`` 视为未设不计数，合法 ``""`` 被真值门
  挡下永不存入（本侧无活的空桶，空 id COMPONENT 本就
  被 QA 丢弃）。在场但非字符串的畸形值（含 ``0``/
  ``False``/``[]``）不猜 parent，只计数披露
  （``coverage`` 非零才带
  ``malformed_check2_pcb_attr_parent_id_inputs``，与
  原理图侧计数按 PS 先例拆分以便定位到文件）并回退
  ``None``（不存、不建桶，与未设同形；回退 ``""`` 在
  本侧虽同样被真值门挡下、存储结果相同，但会与合法
  空串混同且偏离 QC 的收敛形态，故不用）；此前真值
  畸形 ``123``/``["c1"]`` 经 ``str()`` 误连合法字符串
  PCB COMPONENT id 的同字面、后写可覆盖合法链接，
  假值畸形被真值门静默挡下，均无披露。
- 原理图元件 ``Symbol`` 属性查表形态（Round QE 钉住）：
  只认字符串原样（不 strip，查 ``symbol_models_by_doc``
  的 DOCHEAD ``uuid`` 桶；``_doc_uuid`` strip 而查表不
  strip 的既有不对称不变，合法 ``""`` 照常查表但无
  ``""`` 桶可命中）。缺失/显式 ``None`` 同为未设不计数
  （``value: None`` 本就不进属性字典，两者在查表处不可
  区分）并跳过 by-doc 查表、走既有回退链；此前两者经
  ``str(None)`` 查 ``"None"`` 桶，uuid 字面为 ``"None"``
  的文档即可伪造 join——这是缺失本身能伪造的唯一一站。
  在场但非字符串的畸形值（含 ``0``/``False``/``[]``，
  属性字典以 ``value is not None`` 为门、假值照常存入）
  不猜查表键，只计数披露（``coverage`` 非零才带
  ``malformed_check2_symbol_lookup_inputs``）并回退
  ``None`` 跳过 by-doc 查表（回退 ``""`` 虽同样无桶可
  命中，但会与合法空串混同、偏离 QD 的收敛形态，故
  不用），型号走 ``symbol_models[partId]`` /
  ``_component_model(partId)`` 既有回退链；此前真/假
  畸形均经 ``str()`` 误连同字面合法 uuid 的桶。计数
  按被消费的 COMPONENT 记录（实例化查表处）：值原样
  存入属性字典、只在实例化时读，孤儿 parent、被
  x/y/partId 门挡下的元件、被后写覆盖的畸形值都不
  计数，同 id 重复元件逐个查表逐个计数。
- 原理图元件 ``Designator`` 属性形态（Round QF 钉住）：
  只认字符串（沿 ``_as_text`` 去首尾空白、空串/纯
  空白 -> ``None``；与 QE 查表不 strip 不同，本站
  既有 strip 与配对 casefold 不变）。缺失/显式
  ``None``/``""`` 本就统一为 ``None`` 同为未设不
  计数（无 ``str(None)`` 伪造可拆）。在场但非
  字符串的畸形值（含 ``0``/``False``/``[]`` 与此前
  被 ``_as_text`` 静默吞为 ``None`` 的 bool）不猜
  位号，只计数披露（``coverage`` 非零才带
  ``malformed_check2_designator_inputs``，与 PCB 侧
  镜像按 PR/PS、QC/QD 先例拆分）并
  回退 ``None`` 无位号（回退 ``""`` 虽同样不进配对
  桶，但不是本站合法/未设输入能产生的形态，会与
  未设异形、偏离 QE/QD 收敛形态，故不用），元件
  落入 unmatched/coverage-only、无回退链；此前
  畸形经 ``str()`` 变同字面字符串、与 PCB 侧合法
  位号伪造配对。计数按被消费的 COMPONENT 记录
  （实例化读点，与 QE 同先例）：孤儿 parent、被
  x/y/partId 门挡下的元件、被后写覆盖的畸形值都
  不计数，同 id 重复元件逐个计数。
- PCB 元件 ``Designator`` 属性形态（Round QG 钉住）：
  与原理图侧同口径只认字符串（沿 ``_as_text`` 去
  首尾空白、空串/纯空白 -> ``None``，配对 casefold
  不变）。缺失/显式 ``None``/``""`` 本就统一为
  ``None`` 同为未设不计数。在场但非字符串的畸形
  值（含 ``0``/``False``/``[]`` 与此前被 ``_as_text``
  静默吞为 ``None`` 的 bool）不猜位号，只计数披露
  （``coverage`` 非零才带
  ``malformed_check2_pcb_designator_inputs``，与
  原理图侧按 PR/PS、QC/QD 先例拆分）并回退
  ``None`` 无位号（回退 ``""`` 同 QF 理由不用：
  不是本站合法/未设输入能产生的形态），元件落入
  unmatched/coverage-only、无回退链；此前畸形经
  ``str()`` 变同字面字符串、与原理图侧合法位号
  伪造配对。计数按被消费的 PCB COMPONENT 记录
  （实例化读点，与 QF/QE 同先例），但 PCB 门与
  原理图侧不同：无 x/y/partId 门，空/畸形 id 元件
  被 QA 丢弃不消费（head 空时回退 body id 照常
  消费），同 id 重复 COMPONENT 在 ``components``
  字典中塌缩为一条、只消费一次（与原理图侧逐个
  计数不同）；孤儿 parent、被后写覆盖的畸形值、
  body ``attrs`` 里的 ``Designator``（从不读取）
  都不计数。至此配对 join 两侧均已披露。
- 原理图网络标号 ``Global Net Name`` 属性形态（Round
  QH 钉住）：只认字符串（沿 ``_as_text`` 去首尾空白、
  空串/纯空白 -> ``None``，合法字符串除既有 strip 外
  逐字保留），此前 ``_as_text`` 把非字符串经 ``str()``
  强制成字面网名（``123`` -> ``"123"``、``0`` ->
  ``"0"``、``["GND"]`` -> ``"['GND']"``），被标线段
  及其引脚随之取到伪造网名，``True``/``False`` 则被
  静默吞为无标号。缺失/显式 ``None``/``""``/纯空白
  本就统一为 ``None`` 同为未设不计数；在场但非字符串
  的畸形值（含 ``0``/``False``/``[]`` 与此前被吞的
  bool）不猜网名，只计数披露（``coverage`` 非零才带
  ``malformed_check2_global_net_name_inputs``）并回退
  ``None`` 无标号（回退 ``""`` 同 QF/QG 理由不用：
  不是本站合法/未设输入能产生的形态，且 ``if
  net_name`` 下与 ``None`` 行为相同、会让畸形在输出
  中与未设异形），被标线段因标号集为空而保持无网、
  其下引脚 nets 为空 -> ``None``（无回退链；此前
  伪造网名随标号集参与 wire_net 唯一性判定）。计数
  按被消费的原理图实例化元件（实例化读点，与
  QF/QE 同先例）：孤儿 parent、被 x/y/partId 门挡下
  的元件、被后写覆盖的畸形值都不计数，同 id 重复
  元件逐个消费逐个计数；同记录其余门决定值是否
  在场：key 畸形（PR 计数）/parentId 畸形（QC 计数）/
  ``value: None`` 时值不存入，本站即未设、不另计数。
- 原理图 ``Symbol`` 型号属性形态（Round QI 钉住）：
  ``key == "Symbol"`` 且 ``partId`` 在场时只认字符串
  （沿 ``_as_text`` 去首尾空白、空串/纯空白 ->
  ``None``，合法字符串除既有 strip 外逐字保留），
  此前 ``_as_text`` 把非字符串经 ``str()`` 强制成
  字面型号（``123`` -> ``"123"``、``["X"]`` ->
  ``"['X']"``、``0`` -> ``"0"``、``[]`` -> ``"[]"``）
  写入 ``symbol_models``/``symbol_models_by_doc``
  伪造型号身份并覆盖先前合法条目，``True``/``False``
  则被静默吞为不存入。value 缺失/显式 ``None``/
  ``""``/纯空白同为未设不计数、不存入、不清先前
  合法条目（本站不受 parent 门控、只存真值结果，
  未设形态按本站重导）；在场但非字符串的畸形值
  （含 ``0``/``False``/``[]`` 与此前被吞的 bool）
  不猜型号，只计数披露（``coverage`` 非零才带
  ``malformed_check2_symbol_model_inputs``）并回退
  ``None`` 不存入，与未设同形：畸形在合法之后保留
  合法条目，型号解析落到回退链其余环节
  （``symbol_models[partId]`` 另一合法条目或
  ``_component_model(partId)``）。计数按进入分支的
  ATTR 记录（PR/QC 先例，本站在记录时读值写两
  字典）：每记录一次、两字典同写不双计、条目从未
  被查照常计数；``partId`` 缺失/``None`` 分支不
  进入不计数，``partId`` 畸形非 ``None`` 时字典键
  ``str(partId)`` 强制转换延后、value 独立判定；
  同记录原始值另存 ``attrs[parent]["Symbol"]`` 作
  QE 查表键，两站独立计数。
- 原理图 ``Pin Number`` 属性形态（Round QJ 钉住）：
  引脚构造时只认字符串（沿 ``_as_text`` 去首尾空白、
  空串/纯空白 -> ``None``，合法字符串除既有 strip 外
  逐字保留），此前 ``_as_text`` 把非字符串经 ``str()``
  强制成字面编号（``2`` -> ``"2"``、``["2"]`` ->
  ``"['2']"``、``0`` -> ``"0"``、``[]`` -> ``"[]"``），
  伪造编号随之与 PCB 焊盘、参照表行 join，``True``/
  ``False`` 则被静默吞为无编号。值取自
  ``pin_attrs[(partId, pin_id)]`` 桶（桶在场即整桶
  优先、``attrs[pin_id]`` 被遮蔽），无桶才回退
  ``attrs[pin_id]``；ATTR 分支原样存入含假值畸形，
  故缺失/显式 ``None``/``""``/纯空白同为未设不计数
  （``pin_attrs`` 桶存 ``None`` 亦然，且桶在场遮蔽
  ``attrs`` 合法值）；在场但非字符串的畸形值（含
  ``0``/``False``/``[]`` 与此前被吞的 bool）不猜
  编号，只计数披露（``coverage`` 非零才带
  ``malformed_check2_pin_number_inputs``）并回退
  ``None`` 无编号，引脚随之退出编号集合匹配
  （焊盘/参照行失去该编号的 join）。计数按原始
  PIN 记录的构造读点：每条过 x/y/partId 门的 PIN
  读一次，实例化拷贝不重读不重计；无元件实例化
  的孤儿 partId 引脚、重复 PIN 记录照常逐条计数，
  被后写覆盖的畸形值、被遮蔽来源里的畸形值不
  计数（只判被选来源的最终值）；PIN 门外记录
  （无 x/y、partId 缺失/假值）不构造不计数，
  partId 真值畸形的 ``str()`` 键强制转换延后、
  value 独立判定。
- 原理图 ``Pin Name`` 属性形态（Round QK 钉住）：
  引脚构造时只认字符串（沿 ``_as_text`` 去首尾空白、
  空串/纯空白 -> ``None``，合法字符串除既有 strip 外
  逐字保留），此前 ``_as_text`` 把非字符串经 ``str()``
  强制成字面名称（``2`` -> ``"2"``、``["A"]`` ->
  ``"['A']"``、``0`` -> ``"0"``、``[]`` -> ``"[]"``），
  伪造名称随之进入功能/极性匹配（``symbol_name`` 对
  参照行期望功能与极性角色），``True``/``False`` 则
  被静默吞为无名称。值与 Pin Number 同取
  ``pin_attrs[(partId, pin_id)]`` 桶（桶在场即整桶
  优先、``attrs[pin_id]`` 被遮蔽），无桶才回退
  ``attrs[pin_id]``；ATTR 分支原样存入含假值畸形，
  故缺失/显式 ``None``/``""``/纯空白同为未设不计数
  （``pin_attrs`` 桶存 ``None`` 亦然，且桶在场遮蔽
  ``attrs`` 合法值）；在场但非字符串的畸形值（含
  ``0``/``False``/``[]`` 与此前被吞的 bool）不猜
  名称，只计数披露（``coverage`` 非零才带
  ``malformed_check2_pin_name_inputs``）并回退
  ``None`` 无名称：功能不一致判定随之跳过、极性
  角色落到参照期望名称（静默化方向，与 QJ 拆除
  编号的断 join 方向不同）。计数按原始 PIN 记录的
  构造读点（同 QJ）：每条过 x/y/partId 门的 PIN
  读一次，实例化拷贝不重读不重计；编号未设或
  畸形的引脚名称照常读、照常计数（两值独立判定，
  无编号引脚不进功能/极性匹配亦然）；无元件
  实例化的孤儿 partId 引脚、重复 PIN 记录照常逐条
  计数，被后写覆盖的畸形值、被遮蔽来源里的畸形
  值不计数（只判被选来源的最终值）；PIN 门外记录
  （无 x/y、partId 缺失/假值）不构造不计数，
  partId 真值畸形的 ``str()`` 键强制转换延后、
  value 独立判定。
- PCB 元件 ``DeviceName`` 属性形态（Round QL 钉住）：
  ``_load_pcb_components`` 在构造每个 PCB COMPONENT（``components``
  字典按 id 去重后）时读一次，值取自
  ``body_attrs.get("DeviceName", attrs[component_id].get("DeviceName"))``
  （``body_attrs`` 键在场即优先，值为 ``None``/``""``/纯空白也
  遮蔽 ``attrs`` 回退；``attrs`` 的 ``value: None`` 不存入），
  成为 PCB 元件型号身份，供参照表查找在原理图型号未命中时兜底。
  合法形态逐字保留（除既有 strip）：纯字符串去首尾空白、空串/
  纯空白 -> ``None``，合法 ``"123"``/``"None"`` 是普通型号；
  JSON 对象字符串（以 ``"{"`` 开头且解析为 dict）与顶层 dict
  取内部 ``"name"``（夹具导出形态），内层合法字符串去首尾空白，
  缺失/``None``/``""``/纯空白同为未设不计数；以 ``"{"`` 开头但
  解析失败/非 dict 的字符串按普通字符串原样返回（既有行为）。
  顶层在场但非字符串非 dict 的畸形值（含 ``0``/``False``/``[]``
  与此前被 ``_as_text`` 静默吞为 ``None`` 的 bool）、以及容器内
  非字符串的畸形 ``name``（含 dict/JSON 字符串里的数字/列表/
  bool，此前被强制转换一层），均不猜型号，计一次披露
  （``coverage`` 非零才带 ``malformed_check2_device_name_inputs``，
  内外层共用一个键、每被构造组件至多计一次）并回退 ``None``。
  此前非字符串经 ``str()`` 变字面型号（``123`` -> ``"123"``、
  ``["X"]`` -> ``"['X']"``、``0`` -> ``"0"``、``[]`` -> ``"[]"``）
  伪造 PCB 型号身份，参照查找可在原理图型号未命中时误命中伪造
  型号；拆除后 PCB 侧无型号，参照查找只走原理图型号（仍未命中
  即 ``NO_REFERENCE``），组件摘要 ``pcb_model`` 与 unmatched 列表
  的 ``model`` 随之变 ``None``。计数按被构造的 PCB COMPONENT
  一次读值（实例化读点，同 QF/QG/QE 先例）：重复 COMPONENT id
  在 ``components`` 字典中后写覆盖、只构造最终记录一次；ATTR
  阶段同键后写覆盖只判最终值；孤儿 ``attrs[component_id]`` 无
  组件构造不读不计数；被后写覆盖的畸形值不计数；body ``attrs``
  非 dict 的既有清零回退不变（另案未计）。同一文件同时作两参数
  时原理图加载器不读 ``DeviceName``，只计 PCB 侧构造读点。
- PCB 焊盘网络名形态（Round QM 钉住）：``_load_pcb_components``
  两站各读一个源并合成一个焊盘网络字段——PAD body ``netName``
  （存 ``pad_defs``）与 PAD_NET body ``padNet``（存 ``pad_links``），
  消费处仍按 ``(link_net or pad_net or None)`` 既有真值链先
  PAD_NET 后 PAD。此前两站均经 ``_as_text``：非字符串强制
  ``str()`` 成伪造网络名（``123`` -> ``"123"``、``["GND"]`` ->
  ``"['GND']"``、``0`` -> ``"0"``、``[]`` -> ``"[]"``），bool 则
  被静默吞为未设，均无披露。现只认字符串（沿既有 ``_as_text``
  去首尾空白，纯字符串合法形态逐字节不变）：PAD ``netName``
  缺失/``None``/``""``/纯空白为未设不计数回退 ``None``；
  PAD_NET ``padNet`` 缺失/``None``/``""``/纯空白为未设不计数回退
  ``""``（消费处真值链照旧落到 PAD 网络，不遮蔽）。在场但非
  字符串的畸形值（含 ``0``/``False``/``True``/``[]``）不猜网络
  名，各按本站记录计数并回退各自未设形态：畸形 PAD ``netName``
  计 ``malformed_check2_pad_net_name_inputs`` 回退 ``None``；
  畸形 PAD_NET ``padNet`` 计 ``malformed_check2_padnet_pad_net_inputs``
  回退 ``""``（不伪造网络；消费处照既有回退链落到合法 PAD
  ``netName``，无 PAD 网络则 ``None``，与 ``_symbol_lookup_key``
  畸形收敛未设、走既有回退链同口径）。两键按记录类型/存储源
  拆分（同 Designator 两侧、COMPONENT/PAD id 拆分先例）。计数
  在各自摄入分支取用点逐记录：PAD 净名在 pad_id 非空且 center
  float 通过后读、入 ``pad_defs``（同 pad_id 后写覆盖先写仍
  计，未挂 PAD_NET 的孤儿 PAD 亦计，沿 PH 先例）；PAD_NET 在
  head id 为 ``[`` 开头合法 JSON 且段数 ``>= 4``、焊盘段非空
  后读（非法链接不读不计；component/pad 不存在的孤儿链接已
  取用仍计，沿 check3/check4 ``padNet`` 先例；同链接 id 后写
  覆盖先写仍计）。两源独立判定，PAD_NET 合法时畸形 PAD
  ``netName`` 仍计数（被遮蔽源照读），反之亦然。后果方向：
  焊盘网络喂 ``PIN_NET_COLLAPSE`` 相等比较（拆除伪造后不再
  因字面同串误报）、``POLARITY_NET_SUSPECT`` 网络分类（伪造
  字面可落电源/地类）、``pcb_pads`` 摘要 ``net``。
- PAD_NET 头 id 段强制形态（Round QN 钉住）：``_load_pcb_components``
  的 PAD_NET 分支此前以 ``str(link_parts[1])``（元件段）、
  ``str(link_parts[2])``（号段，None 才回退 ``""``）与
  ``str(link_parts[3])``（焊盘段，仅 strip 真值门）拼 join
  键，非字符串 JSON 段静默成字符串：``123`` -> ``"123"``
  可劫持合法 PAD/COMPONENT id，``True`` -> ``"True"``、
  ``0`` -> ``"0"`` 被当合法号段存储，``[]`` -> ``"[]"``
  通过门并造字面键。现三段各自只认字符串原样（不 strip，
  焊盘段仍沿用 strip 真值门但键逐字保留）；``None`` 各段
  视为未设回退 ``""`` 不计数（元件段相对改前 ``"None"``
  为已披露变化）；在场非字符串按段独立计数并回退 ``""``：
  焊盘段 ``malformed_check2_padnet_pad_id_inputs``、元件段
  ``malformed_check2_padnet_component_id_inputs``、号段
  ``malformed_check2_padnet_number_inputs``（动态键非零才
  出现，沿 check3 PI/PJ/PK 分段先例与 QM ``padnet_pad_net``
  命名）。读取序：结构门（``[`` 开头、合法 JSON list、段数
  ``>= 4``）先行跳过不计数；焊盘段先判，畸形计一次回退
  ``""`` 触发 strip 空门丢弃整条链接，同记录元件段/号段/
  ``padNet`` 不读不计数（同 check3 PJ 遮蔽）；焊盘段合法
  非空时元件段、号段与 ``padNet`` 各自独立判定、可同记录
  各计一次。重复同焊盘段键后写覆盖先写已读仍计数；孤儿
  链接（元件/焊盘不存在）照常计数。合法路径与零畸形输出
  逐字节不变。
- 不把焊盘几何图形与引用表联结；引脚功能/极性判断只使用编号、名称与网络名。
- 两焊脚器件的两个焊盘同接同一网络时单独报 ``PIN_NET_COLLAPSE``（HARD）；
  这是网络落点本身的旁路，不依赖功能名或极性，也不会用于对称电阻
  “1/2 对调”这类等价交换的判定。
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Mapping, Sequence

from .check1 import _kicad_at_entry_point, \
    _kicad_bus_prescan, _kicad_bus_virtual_segments, \
    _kicad_label_kind, _kicad_lib_pin_alternates, \
    _kicad_net_point_route, \
    _kicad_pin_alternate_selections, \
    _kicad_resolve_pin_alternates, \
    _kicad_flag_fallback, _kicad_property_fallback, \
    _kicad_symbol_flags, \
    _kicad_symbol_placement, _kicad_symbol_properties, \
    _kicad_unit_style, \
    _kicad_on_bus_not_wire, _kicad_virtual_real_connect, \
    _segments_bbox_disjoint, _segments_connect, \
    point_on_segment, segments_touch
from .parse import iter_records


DEFAULT_REFERENCE_PATH = Path(__file__).with_name("pin_refs.json")

_PIN_NUMBER_KEY = "Pin Number"
_PIN_NAME_KEY = "Pin Name"
_NET_NAME_ATTR = "Global Net Name"

# 网络名判据：只识别常见的电源/地类命名。判据覆盖不到时返回 None，绝不猜。
_SUPPLY_NET_RE = re.compile(
    r"^(?:VCC|VDD|VDDIO|AVCC|DVCC)(?:[_\-./].*)?$", re.IGNORECASE)
_GROUND_NET_RE = re.compile(
    r"^(?:GND|AGND|DGND|PGND|SGND|VSS|0V)(?:[_\-./].*)?$",
    re.IGNORECASE)


@dataclass
class Finding:
    kind: str
    message: str
    severity: str = "error"
    net: str | None = None
    x: float | None = None
    y: float | None = None
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "message": self.message,
            "net": self.net,
            "x": self.x,
            "y": self.y,
            "detail": self.detail,
        }


@dataclass
class _SchematicPin:
    pin_id: str
    part_id: str
    number: str | None
    name: str | None
    x: float
    y: float
    rotation: float
    net: str | None = None


@dataclass
class _SchematicComponent:
    component_id: str
    part_id: str
    model: str | None
    designator: str | None
    x: float
    y: float
    rotation: float
    mirror: bool
    pins: list[_SchematicPin]
    doc_scope: int = 0
    # KiCad 原理图 Footprint/Datasheet property
    # （Round VK）：此前只入 scan 放置表，check2
    # 型号仲裁只比 Value，原理图声明封装与 PCB
    # 实际封装不一致（0805 声明/0603 落板）静默
    # 假绿。现入组件供 FOOTPRINT_MISMATCH 对账，
    # Datasheet 入摘要披露；LCEDA 路径为 None
    # 不猜，零案例输出不变。
    footprint: str | None = None
    datasheet: str | None = None
    # Description（Round VL）：实例/lib 回退后
    # 入摘要动态披露，此前解析入表无出口。
    description: str | None = None
    # ki_keywords（Round VM）：KiCad 保留搜索
    # 关键词 property，此前解析入表无出口、实
    # 例省略时 lib 默认不回退。实例非空胜、空/
    # 缺失回退 lib，摘要动态披露。
    ki_keywords: str | None = None
    # ki_fp_filters/ki_locked/ki_description
    # （Round VN）：KiCad 保留 property 此前不
    # 在已知名集内，空白/大小写异写不归一、
    # 解析入表无出口，声明的封装过滤器与实际
    # 封装不匹配整段静默。现同 ki_keywords
    # 回退口径（实例非空胜、空/缺失回退
    # lib）；ki_locked 值恒空、存在即锁定，
    # 实例或 lib 任一侧声明即 True。
    ki_fp_filters: str | None = None
    ki_locked: bool = False
    ki_description: str | None = None
    # 符号标志（Round VP）：in_bom/on_board/
    # exclude_from_sim/dnp 实例/lib 回退后取
    # 值，默认 True/True/False/False。摘要只
    # 披露非默认值；on_board False 时封装三
    # 项对账不报（不上板无封装依据）。
    in_bom: bool = True
    on_board: bool = True
    exclude_from_sim: bool = False
    dnp: bool = False


@dataclass
class _PcbPad:
    pad_id: str
    number: str | None
    net: str | None
    local_x: float
    local_y: float
    center: tuple[float, float] | None


@dataclass
class _PcbComponent:
    component_id: str
    designator: str | None
    model: str | None
    x: float
    y: float
    angle: float
    mirror: bool
    pads: dict[str, _PcbPad]
    # PCB 实际封装名（Round VK，KiCad footprint
    # 节点名去首尾空白）；LCEDA 路径 None。
    footprint: str | None = None


@dataclass(frozen=True)
class _Reference:
    model: str
    pins: Mapping[str, str]
    symmetric: bool
    polarity_sensitive: bool
    polarity_roles: Mapping[str, str]
    lcsc_number: str | None
    source: str


def _as_text(value: object) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        # NaN/Infinity 此前 str() 成 "nan"/"inf" 当型号/功能名入账
        # （Round TH）；非有限数不是文本标识，按缺失降级计数。
        return None
    text = value if isinstance(value, str) else str(value)
    text = text.strip()
    return text or None


def _network_class(net: str | None) -> str | None:
    """把网络名归入 ``supply`` / ``ground``；无法判定返回 None。"""
    text = (net or "").strip()
    if not text:
        return None
    if _GROUND_NET_RE.match(text):
        return "ground"
    if _SUPPLY_NET_RE.match(text):
        return "supply"
    return None


def _component_model(part_id: str | None) -> str | None:
    if not part_id:
        return None
    return part_id.rsplit(".", 1)[0] if "." in part_id else part_id


def _transform(tx: float, ty: float, rotation: float, mirror: bool,
               cx: float, cy: float) -> tuple[float, float]:
    """符号模板相对坐标 → 画布绝对坐标（先镜像、后旋转、再平移）。"""
    if mirror:
        tx = -tx
    rad = math.radians(rotation)
    cosr, sinr = math.cos(rad), math.sin(rad)
    return (cx + tx * cosr - ty * sinr, cy + tx * sinr + ty * cosr)


def _transform_angle(value: object,
                     stats: dict[str, int] | None = None) -> float:
    """变换角只认有限 JSON 数字（int/float，非 bool）。

    ``None`` 视为未设（语料 ATTR rotation 有 null 形态），不计数；
    字符串数字、bool、NaN/inf 等畸形值不猜角度：计数披露并回退
    既有默认 0.0。此前 ``float()`` 会静默接受 ``"90"``，且 NaN/inf
    直接进几何产生 NaN 坐标。超大 int（``10**400``）的
    ``math.isfinite``/``float`` 均抛 ``OverflowError``（Round RM，
    与 check1 RL/check4 RF 同款）：先转换再判有限，按畸形计数
    回退，不让未捕获溢出中断整批。
    """
    if value is None:
        return 0.0
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = None
    if result is None or not math.isfinite(result):
        if stats is not None:
            stats["malformed_rotation_inputs"] = \
                stats.get("malformed_rotation_inputs", 0) + 1
        return 0.0
    return result


def _transform_mirror(value: object,
                      stats: dict[str, int] | None = None) -> bool:
    """镜像只认 JSON 布尔 ``true``（与参照表严格 bool 同口径）。

    ``None`` 视为未设，不计数；``"false"``/``"true"``/1/0 等畸形值
    不猜镜像：计数披露并按非镜像处理。此前 ``bool("false")`` 为
    True，会把非镜像器件误翻转。
    """
    if value is True:
        return True
    if value is False or value is None:
        return False
    if stats is not None:
        stats["malformed_mirror_inputs"] += 1
    return False


_COORDINATE_BOUND = 1e9


def _line_endpoint_coordinate(value: object) -> float | None:
    """LINE 端点坐标严格判定（Round QS）。

    合法：有限 JSON 数字（int/float，排除 bool）与可 ``float()``
    解析为有限数的字符串（数字字符串为既有合法接受行为，保持
    不变）。缺失/``None``/bool/list/dict/非数字串/NaN/inf 返回
    ``None``，由 LINE 分支整条跳过并计数一次。
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            return None
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number) or abs(number) > _COORDINATE_BOUND:
        # Round RP 入口钳制（与 check1 同口径）：超大有限坐标进
        # 几何溢出 inf 进 JSON、叉积 nan 误判；阈值 1e9 超界整条
        # 跳过、既有坐标计数键披露。
        return None
    return number


def _pad_num(value: object,
             stats: dict[str, int] | None = None) -> str | None:
    """PAD body ``num`` 严格判定（Round PH）。

    焊盘编号是符号引脚/参照表编号的连接键。此前
    ``_as_text(body.get("num"))`` 对非字符串走 ``str()``：
    int ``2`` -> ``"2"`` 可误连引脚/参照编号 ``"2"``，
    list/dict 亦成互异字符串；bool 则被静默吞为 ``None``，
    均无披露。现只认字符串（沿 ``_as_text`` 去首尾空白、
    空串 -> ``None``）；缺失/``None`` 视为未设，返回
    ``None`` 不计数。在场但非字符串的畸形值逐取用 PAD
    记录计数（``malformed_check2_pad_num_inputs``，动态键
    非零才出现）并回退 ``None``，不猜编号。PAD 分支无
    文档类型门：pad_id 为空或 center 不可 float 的记录
    先行跳过（既有读序不变），其 ``num`` 未取用不计数；
    同 pad_id 后写覆盖、同编号重复时先写/重复记录已取用
    仍逐条计数（``_pads_by_number`` 只保留其一）。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_pad_num_inputs"] = \
            stats.get("malformed_check2_pad_num_inputs", 0) + 1
    return None


def _pcb_pad_net_name(value: object,
                      stats: dict[str, int] | None = None
                      ) -> str | None:
    """PCB PAD body ``netName`` 严格判定（Round QM）。

    ``_load_pcb_components`` 的 PAD 分支在 pad_id 非空且
    centerX/centerY 可 float 后读本站一次，存入
    ``pad_defs[pad_id]["net"]``；消费处
    ``(link_net or pad_net or None)`` 在 PAD_NET 网络为空
    时回退到本站。此前 ``_as_text(body.get("netName"))``
    把非字符串经 ``str()`` 强制成伪造网络名（``123`` ->
    ``"123"``、``["GND"]`` -> ``"['GND']"``、``0`` ->
    ``"0"``、``[]`` -> ``"[]"``），bool 被静默吞为
    ``None``，均无披露。现只认字符串（沿 ``_as_text``
    去首尾空白、空串/纯空白 -> ``None``，合法字符串除
    既有 strip 外逐字保留）；缺失/``None`` 同为未设
    不计数回退 ``None``。在场但非字符串的畸形值（含
    ``0``/``False``/``True``/``[]``）不猜网络名，逐取用
    PAD 记录计数（``malformed_check2_pad_net_name_inputs``，
    动态键非零才出现）并回退 ``None``（未设形态；
    ``""`` 在消费真值链下同归未设，但会与合法空串混同，
    故不用，沿 QD/QE/QF 收敛口径）。计数在摄入分支读点：
    同 pad_id 后写覆盖先写记录已读仍逐条计数；未挂
    PAD_NET 的孤儿 PAD 照常计数（沿 PH ``num`` 先例）；
    pad_id 空或 center 不可 float 的记录先行跳过不读
    不计数；被 PAD_NET 合法网络遮蔽的 PAD 值照读照
    计数（两源独立判定）。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_pad_net_name_inputs"] = \
            stats.get("malformed_check2_pad_net_name_inputs", 0) + 1
    return None


def _pcb_padnet_pad_net(value: object,
                        stats: dict[str, int] | None = None
                        ) -> str:
    """PCB PAD_NET body ``padNet`` 严格判定（Round QM）。

    ``_load_pcb_components`` 的 PAD_NET 分支在 head id 为
    ``[`` 开头、解析为段数 ``>= 4`` 且焊盘段 strip 后
    非空的合法链接后读本站一次，存入 ``pad_links`` 第三
    项；消费处 ``(link_net or pad_net or None)`` 让非空
    PAD_NET 网络优先于 PAD ``netName``，空/未设则落到
    PAD 网络。此前 ``_as_text(body.get("padNet")) or ""``
    把非字符串经 ``str()`` 强制成伪造网络名（``123`` ->
    ``"123"``、``["GND"]`` -> ``"['GND']"``、``0`` ->
    ``"0"``、``[]`` -> ``"[]"``），bool 被静默吞为
    ``""``，均无披露。现只认字符串（沿既有 ``_as_text``
    去首尾空白、空串/纯空白 -> ``""``，合法字符串除既有
    strip 外逐字保留）；缺失/``None`` 同为未设不计数
    回退 ``""``（消费真值链照旧落到 PAD 网络，与空串
    同形不遮蔽）。在场但非字符串的畸形值（含 ``0``/
    ``False``/``True``/``[]``）不猜网络名，逐取用
    PAD_NET 记录计数
    （``malformed_check2_padnet_pad_net_inputs``，动态
    键非零才出现）并回退 ``""``：不伪造网络；消费处
    照既有回退链落到合法 PAD ``netName``，无 PAD 网络
    则 ``None``（与 ``_symbol_lookup_key`` 畸形回退未设
    形态、走既有回退链同口径，沿 check3/check4
    ``padNet`` 口径）。计数在摄入分支读点：链接结构
    非法（head id 非 ``[`` 开头、JSON 解析失败、段数
    ``< 4``、焊盘段 strip 为空）先行跳过不读不计数；
    已取用的孤儿链接（component/pad 不存在）照常计数；
    同链接 id 后写覆盖先写记录已读仍逐条计数；与 PAD
    ``netName`` 独立判定（被空回退遮蔽或遮蔽对侧均照
    读照计数）。
    """
    if isinstance(value, str):
        return _as_text(value) or ""
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check2_padnet_pad_net_inputs"] = \
            stats.get("malformed_check2_padnet_pad_net_inputs", 0) + 1
    return ""


def _pcb_padnet_link_pad_id(value: object,
                            stats: dict[str, int] | None = None) -> str:
    """PCB PAD_NET head-id 焊盘段 ``parts[3]`` 严格判定（Round QN）。

    焊盘段落 ``pad_links`` 键，是 PAD_NET 链接挂到 PAD 的
    join 目标（消费处 ``pad_links.get(pad_id)``），且其
    strip 后非空本身是链接结构门。此前
    ``str(link_parts[3])`` 静默强制：int ``123`` ->
    ``"123"`` 可劫持合法 PAD id ``"123"`` 的网络，
    ``[]`` -> ``"[]"`` 通过真值门并伪造字面键，bool/
    dict/float 亦成互异字符串，均无披露。现只认字符串
    原样返回（含 ``""``/纯空白，不 strip；既有门只看
    ``strip()`` 真值，合法键除既有门控外逐字保留）；
    ``None`` 视为未设，返回 ``""`` 不计数（与 check3
    Round PJ 同口径）。在场但非字符串的畸形段逐条计数
    （``malformed_check2_padnet_pad_id_inputs``，动态键
    非零才出现）并回退 ``""``，不猜 id；回退 ``""``
    触发既有 strip 空门，整条链接被跳过——同一记录的
    元件段、号段与 ``padNet`` 均在本段之后才读，不计数
    （与 check3 PJ 遮蔽其余段同方向）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check2_padnet_pad_id_inputs"] = \
            stats.get("malformed_check2_padnet_pad_id_inputs", 0) + 1
    return ""


def _pcb_padnet_link_component_id(
        value: object, stats: dict[str, int] | None = None) -> str:
    """PCB PAD_NET head-id 元件段 ``parts[1]`` 严格判定（Round QN）。

    元件段落 ``pad_links`` 元组首项，是消费处
    ``link[0] != component_id`` 的归属比较键。此前
    ``str(link_parts[1])`` 静默强制：int ``123`` ->
    ``"123"``、``True`` -> ``"True"`` 可匹配合法
    COMPONENT id 并把焊盘挂到错误元件，``None`` ->
    ``"None"`` 可匹配字面 id ``"None"``，均无披露。
    现只认字符串原样返回（含 ``""``，不 strip）；
    ``None`` 视为未设，返回 ``""`` 不计数（与 check3
    Round PK 同口径；相对改前 ``"None"`` 是已披露的
    行为变化）。在场但非字符串的畸形段逐条计数
    （``malformed_check2_padnet_component_id_inputs``）
    并回退 ``""``，不猜 id；回退 ``""`` 不匹配任何
    合法空 component id（COMPONENT 空 id 本就不存），
    链接仍进 ``pad_links`` 但永不挂到元件（取舍同
    check3 PK）。只对实际读到本段的记录判定：结构门
    （head id ``[`` 开头、合法 JSON list、段数
    ``>= 4``、焊盘段 strip 非空）先行跳过不计数；同
    记录焊盘段畸形使链接先行丢弃，本段不计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check2_padnet_component_id_inputs"] = \
            stats.get("malformed_check2_padnet_component_id_inputs", 0) + 1
    return ""


def _pcb_padnet_link_number(value: object,
                            stats: dict[str, int] | None = None) -> str:
    """PCB PAD_NET head-id 号段 ``parts[2]`` 严格判定（Round QN）。

    号段落 ``pad_links`` 元组次项（网络编号存储位）。
    此前 ``str(link_parts[2]) if link_parts[2] is not None
    else ""`` 静默强制：int ``1`` -> ``"1"``、``0`` ->
    ``"0"`` 被当合法编号存储，bool/list/dict/float 亦
    成互异字符串，均无披露；夹具与 sixlayer 语料中
    四段均为字符串，无保留 ``str(...)`` 的合法数字
    实证（沿 check3 Round PI 只认字符串口径）。现只认
    字符串原样返回（含 ``""``，不 strip）；``None``
    视为未设，返回既有默认 ``""`` 不计数。在场但非
    字符串的畸形段逐条计数
    （``malformed_check2_padnet_number_inputs``）并
    回退 ``""``，不猜编号。只对实际读到本段的记录
    判定：结构门与焊盘段门先行跳过不计数；焊盘段畸形
    使链接先行丢弃，本段不计数；焊盘段合法非空时本段
    与元件段各自独立判定、互不遮蔽。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check2_padnet_number_inputs"] = \
            stats.get("malformed_check2_padnet_number_inputs", 0) + 1
    return ""


def _attr_key(value: object,
              stats: dict[str, int] | None = None,
              stats_key: str = "malformed_check2_attr_key_inputs") -> str:
    """ATTR body ``key`` 严格判定（原理图 Round PR、PCB Round PS）。

    ``_load_schematic`` 把 ``key`` 与 ``"Symbol"``（符号型号
    链接）、``"Pin Number"``/``"Pin Name"``（引脚属性链接）
    精确比较，并兼作属性字典键（下游按 ``Designator``/
    ``Symbol``/``Global Net Name``/引脚键查表）；
    ``_load_pcb_components`` 把 ``key`` 兼作属性字典键，
    下游按 ``Designator``（位号配对）/``DeviceName``（PCB
    型号）精确查表。此前两侧均静默强制：原理图
    ``str(body.get("key") or "")``、PCB 真值门后
    ``str(body["key"])``，int ``123`` -> ``"123"``、list
    ``["Symbol"]`` -> ``"['Symbol']"``，永不命中，链接静默
    丢失，均无披露；假值 ``0``/``False``/``[]`` 经 ``or``/
    真值门同样落空。无 JSON 非字符串能强制成上述键名，故
    畸形只能减链接、不能造链接，本修复纯披露、脏输出不变。
    现与 Round PL-PQ 同口径：只认字符串原样返回（既有精确
    比较不变，``" Symbol "``/``" Designator "`` 仍不命中）；
    ``None``/缺失视为未设，返回 ``""`` 不计数。在场但非
    字符串的畸形值（含 ``0``/``False``/``[]``）逐取用 ATTR
    记录计数并回退 ``""``，不猜键名；``""`` 不进属性字典，
    故畸形记录不覆盖合法同名属性。两侧计数拆分
    （``stats_key``：原理图 ``malformed_check2_attr_key_inputs``、
    PCB ``malformed_check2_pcb_attr_key_inputs``，动态键非零
    才出现），以便定位到文件且不改变 PR 键的既有语义；同一
    文件同时作两参数时两侧各计一次、互不双计。两侧 ATTR
    都在任何文档类型（乃至 DOCHEAD 之前）被取用、无文档
    类型门，``key`` 先于各消费者分支的 ``parentId``/
    ``partId``/``value`` 门读取，故这些门不门控计数；重复
    记录逐条计数、链接后写覆盖，畸形记录不撤销既有链接。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats[stats_key] = stats.get(stats_key, 0) + 1
    return ""


def _doc_uuid(value: object,
              stats: dict[str, int] | None = None) -> str | None:
    """原理图 DOCHEAD body ``uuid`` 严格判定（Round PZ）。

    ``_load_schematic`` 把返回值作 ``symbol_models_by_doc``
    的分桶键：同文档 ``ATTR key="Symbol"`` 的型号按此键
    存入，元件 ``Symbol`` 属性值（Round QE 起经
    ``_symbol_lookup_key`` 判定，不 strip）是 join 的
    另一半。此前
    ``_as_text(body.get("uuid"))`` 对非字符串走 ``str()``
    并 strip：真值畸形 ``123``/``["u1"]``/``0``/``1.5``/
    ``[]``/``{}`` 落入 ``"123"``/``"['u1']"``/``"0"`` 等
    字面桶，合法字符串 ``Symbol`` 属性同字面即可伪造
    文档→型号 join；bool 则被 ``_as_text`` 静默吞为
    ``None``，均无披露。现与 Round PH 同口径：只认字符串
    （沿 ``_as_text`` 去首尾空白、空串/纯空白 -> ``None``，
    合法带空白 uuid 仍 strip 后分桶、join 侧不 strip 的
    既有不对称不变）；缺失/``None`` 同为未设，返回
    ``None`` 不计数（``_as_text`` 本已统一两者）。在场但
    非字符串的畸形值（含 ``0``/``False``/``True``）逐
    DOCHEAD 记录计数（``malformed_check2_doc_uuid_inputs``，
    动态键非零才出现）并回退 ``None``，不猜 uuid、不建
    匿名桶：``""`` 桶会与空 ``Symbol`` 属性相撞伪造
    join，``None`` 则与未设同形，后续 ``Symbol`` ATTR
    只写 partId 路径（``symbol_models``），型号回退链
    其余部分不变。原理图加载器不读 ``docType``、无文档
    类型门，uuid 在 DOCHEAD 处即取用为当前文档状态，
    故任何 doc 头（乃至其后无 ``Symbol`` ATTR、或
    ``value`` 缺失/为空）都逐条计数，与 check3 PU 的
    FOOTPRINT 头计数同理；重复 DOCHEAD 逐条计数、状态
    后写覆盖，已存入的合法桶不被后写畸形头撤销。
    ``_load_pcb_components`` 从不消费 uuid（原为死存储，
    本轮删除）：不读不计数，与 check3 非 FOOTPRINT 文档
    不读 uuid 同口径，故只有原理图一键、不设 PCB 键；
    同一文件同时作两参数时只计原理图侧一次。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_doc_uuid_inputs"] = \
            stats.get("malformed_check2_doc_uuid_inputs", 0) + 1
    return None


def _pcb_record_id(head_id: object, body_id: object,
                   stats: dict[str, int] | None,
                   stats_key: str) -> str:
    """PCB COMPONENT/PAD head/body ``id`` 严格判定（Round QA）。

    ``_load_pcb_components`` 以返回值作 ``components`` /
    ``pad_defs`` 的键：COMPONENT 键是 ATTR ``parentId`` 与
    PAD_NET 元件段的 join 目标，PAD 键是 PAD_NET 焊盘段的
    join 目标。此前 ``str(head or body or "")`` 静默强制：
    真值畸形 ``123``/``["c1"]``/``True`` 落入字面键
    ``"123"``/``"['c1']"``/``"True"``，合法字符串
    ``parentId``/PAD_NET 段同字面即可伪造 join；假值畸形
    ``0``/``False``/``[]``/``{}`` 经 ``or`` 塌缩进 body
    id（body 合法则照常 join、body 缺失则落空跳过），
    均无披露。现只认字符串原样返回（不 strip，``" c1 "``
    仍只命中带空白 join；PAD ``" "`` 仍存入但 PAD_NET 段
    的 strip 门使其永不命中，既有行为不变）；head
    缺失/``None``/``""`` 同为未设（``or`` 链本已统一
    三者），回退 body ``id`` 并同口径判定（body
    缺失/``None``/``""`` 未设，返回 ``""`` 不计数）。
    在场但非字符串的畸形值，无论 head 还是被取用的
    body（含假值），逐取用记录计数（``stats_key``：
    COMPONENT ``malformed_check2_pcb_component_id_inputs``、
    PAD ``malformed_check2_pcb_pad_id_inputs``，动态键
    非零才出现）并回退 ``""``，不猜身份：畸形 head 不读
    body id（另一命名空间，check3 PX / check4 PE/PF
    先例），合法非空 head 下的畸形 body 未取用不计数，
    双畸形永不双计。两键拆分因记录、join 半边与后果
    不同，且 ``pcb_`` 前缀与原理图侧 COMPONENT/PIN id
    （后续轮次）不撞语义。回退 ``""`` 与合法空 id 同形，
    两处均不建匿名桶：COMPONENT 经既有 ``if component_id``
    门不进 ``components``（与 check3 PX 的 ``components[""]``
    收敛不同——check2 合法空 id 本就不存，建桶会造出可被
    空 ``parentId``/空 PAD_NET 段命中的幻影元件并改变
    合法行为），其 angle/mirror/x/y/DeviceName 随之不取用；
    PAD 经既有空 id ``continue`` 跳过，center/``num``
    不取用。加载器无文档类型门（不跟踪当前文档），
    COMPONENT/PAD 在任何 doc 下（乃至 DOCHEAD 之前）
    都逐条取用计数；PAD id 先于 center 门读取，center
    不可 float 的记录 id 仍计数、``num`` 不计数；重复
    记录逐条计数，畸形记录不覆盖合法同名记录、合法
    后写照常覆盖。
    """
    for value in (head_id, body_id):
        if isinstance(value, str):
            if value:
                return value
            continue
        if value is None:
            continue
        if stats is not None:
            stats[stats_key] = stats.get(stats_key, 0) + 1
        return ""
    return ""


def _schematic_record_id(value: object,
                         stats: dict[str, int] | None,
                         stats_key: str) -> str:
    """原理图 COMPONENT/PIN head ``id`` 严格判定（Round QB）。

    ``_load_schematic`` 以返回值作 join 键：COMPONENT id
    是 ATTR ``parentId`` 的目标（Designator/Symbol/Global
    Net Name 经 ``attrs`` 查表），PIN id 是 pin ATTR
    ``parentId`` 的目标（``pin_attrs[(partId, parentId)]``
    优先、``attrs[pin_id]`` 回退）。此前
    ``str(head or "")`` 静默强制：真值畸形 ``123``/
    ``["c1"]``/``True`` 落入字面键 ``"123"``/``"['c1']"``/
    ``"True"``，合法字符串 ``parentId`` 同字面即可伪造
    join；假值畸形 ``0``/``False``/``[]``/``{}`` 经
    ``or`` 塌缩为 ``""``，均无披露。无 body 回退：body
    ``id`` 从不读取，合法 body id 不救未设 head、畸形
    body id 不计数（与 QA 的 head/body 链不同，本加载器
    从无此链，不新造）。现只认字符串原样返回（不 strip，
    ``" c1 "`` 仍只命中带空白 ``parentId``）；缺失/
    ``None``/``""`` 同为未设（``or`` 本已统一三者），
    返回 ``""`` 不计数。在场但非字符串的畸形值（含
    假值）逐取用记录计数（``stats_key``：COMPONENT
    ``malformed_check2_component_id_inputs``、PIN
    ``malformed_check2_pin_id_inputs``，动态键非零才
    出现）并回退 ``""``，不猜身份。两键拆分因记录、
    join 半边与后果不同；不带 ``pcb_`` 前缀与原理图
    ATTR key（PR）同例，并与 QA 的 PCB 键区分定位到
    文件。回退 ``""`` 与合法空 id 同形、记录保留——
    与 QA 的丢弃相反，因本加载器合法空 id 本就保留
    （raw 列表只门控 x/y/partId，不门控 id），丢弃
    会改变合法行为并连带丢引脚/实例：COMPONENT ``""``
    仍实例化、按 partId 挂引脚、rotation/mirror 照常
    取用，只是 ``attrs`` 永无 ``""`` 键（空
    ``parentId`` 被 ATTR 真值门挡下），故无位号/型号
    属性/网络标号 join，与合法空 id 逐字相同；PIN
    ``""`` 仍保留、rotation 照常取用，且
    ``pin_attrs`` 接受空 ``parentId``（只查
    ``is not None``），故与合法空 id（及此前假值畸形）
    一样可命中空 parent 的 Pin Number/Name，同 part
    多个空 id 引脚共享该桶——真值畸形拆除字面 join 后
    若存在空 parent 属性会落入此桶，是收敛到合法空
    形态的披露代价，不另建匿名桶也不丢记录。计数
    只及被取用记录：id 在 x/y/partId 门内读取，门外
    记录（无 partId 的网络标号等）id 未读不计数；
    加载器无文档类型门，门内记录在任何 doc 下（乃至
    DOCHEAD 之前）逐条计数，重复 id 记录全保留、
    逐条计数、互不覆盖。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats[stats_key] = stats.get(stats_key, 0) + 1
    return ""


def _attr_parent_id(value: object,
                    stats: dict[str, int] | None = None,
                    stats_key: str =
                    "malformed_check2_attr_parent_id_inputs"
                    ) -> str | None:
    """ATTR body ``parentId`` 严格判定（原理图 QC、PCB QD）。

    ``_load_schematic`` 把返回值作两个 join 键：``attrs``
    键（COMPONENT id 的 Designator/Symbol/Global Net Name
    查表，PIN 无 partId 属性时亦作回退查表）与
    ``pin_attrs[(partId, parentId)]`` 第二元（PIN id 的
    Pin Number/Name 查表）——QB 两站的另一 join 半边。
    此前两分支均静默强制：``attrs`` 在真值门
    （``parent and key and value is not None``）后
    ``str(parent)``，``pin_attrs`` 在 ``parent is not
    None``（且 key 为 Pin Number/Name、partId 在场）后
    ``str(parent)``。真值畸形 ``123``/``["c1"]``/``True``/
    ``1.5`` 落入字面键，合法字符串 COMPONENT/PIN id 同
    字面即可伪造 join（QB 的镜像），且畸形记录后写可
    覆盖合法同字面链接；假值畸形 ``0``/``False``/``[]``/
    ``{}`` 分支分裂：永不进 ``attrs``（真值门），却落入
    ``pin_attrs`` 的 ``"0"``/``"False"``/``"[]"``/``"{}"``
    桶，合法 PIN id 同字面照常命中、后写亦可覆盖，均无
    披露。现只认字符串原样返回（不 strip，``" c1 "`` 仍
    只命中带空白 id）；缺失/``None`` 同为未设，返回
    ``None`` 不计数（两分支本就跳过：``attrs`` 真值门、
    ``pin_attrs`` 的 ``is not None`` 门）；合法 ``""``
    原样返回，既有不对称不变——``attrs`` 真值门挡下
    （永无 ``""`` 键、空 id COMPONENT 不可 join），
    ``pin_attrs`` 接受（空 id PIN 的活桶，QB 钉住）。
    在场但非字符串的畸形值（含假值）逐 ATTR 记录计数
    一次（``malformed_check2_attr_parent_id_inputs``，
    动态键非零才出现）并回退 ``None``，不猜 parent：
    单键而非按分支拆键，因同一记录同一读点供两分支
    （Pin Number 记录本就双存，拆键双计或任意归属），
    PR 原理图单键与 check3 的
    ``malformed_check3_attr_parent_id_inputs`` 单键同例；
    PS 的拆分是按加载器/文件，PCB 侧 ``parentId``
    （``_load_pcb_components``，Round QD）以 ``pcb_`` 键
    ``malformed_check2_pcb_attr_parent_id_inputs`` 拆分
    定位（``stats_key``，与 ``_attr_key`` 同式共享本
    helper）。回退 ``None`` 即两分支
    都不存、不建桶，与未设同形：回退 ``""`` 对
    ``pin_attrs`` 会伪造空 id PIN 的 join（该桶是活的），
    对 ``attrs`` 则造出原本不可达的 ``""`` 键、使空 id
    COMPONENT 变得可 join，两者都改变合法行为，故不用。
    计数只及取用：parentId 对每条 ATTR 都先于
    key/value/partId 门读取（两分支门都查它），故这些
    门不门控计数（同 PR 的 key、check3 的 parentId 先例；
    key 本身畸形时两计数各计一次、互不吞没）；同记录
    其余消费不变——``key="Symbol"`` 的 partId 型号链接
    不查 parentId，畸形 parent 下照常存入。加载器无
    文档类型门，ATTR 在任何 doc 下（乃至 DOCHEAD
    之前）逐条计数；重复记录逐条计数，畸形记录不存
    不覆盖、合法后写照常覆盖。

    PCB 侧（Round QD）是同一判定的单分支镜像：
    ``_load_pcb_components`` 只把返回值作 ``attrs`` 键
    （PCB COMPONENT id 的 Designator/DeviceName 查表，
    QA 两站的另一 join 半边），真值门
    （``parent and key and value is not None``）后此前
    ``str(parent)`` 静默强制：真值畸形 ``123``/``["c1"]``/
    ``True``/``1.5`` 落入字面键，合法字符串 COMPONENT
    id 同字面即可伪造位号/型号 join、后写可覆盖合法
    同字面链接；假值畸形 ``0``/``False``/``[]``/``{}``
    与合法 ``""`` 一样被真值门挡下、永不存入——本侧
    没有 ``pin_attrs`` 式的第二分支，故无活的空桶
    （空 id COMPONENT 本就被 QA 丢弃、不进
    ``components``）。判定与计数口径与原理图侧逐项
    相同（字符串原样不 strip、缺失/``None`` 未设不
    计数、在场非字符串含假值逐 ATTR 记录计数一次、
    key/value 门不门控计数、无文档类型门、重复逐条
    计数、畸形不覆盖合法），只换 ``stats_key`` 拆分
    定位到文件。回退仍取 ``None`` 而非 ``""``：本侧
    ``""`` 虽同样被真值门挡下、存储结果与 ``None``
    相同，但 ``""`` 是合法在场值（fixture 中确有），
    回退 ``""`` 会把畸形与合法空串混同，且偏离 QC
    已立的"畸形收敛到未设形态"；``None`` 与缺失/
    ``None`` 未设同形、不建桶，是两侧一致的收敛
    形态。同记录其余消费不变：COMPONENT body
    ``attrs.DeviceName`` 优先于 ATTR DeviceName 的
    既有遮蔽不查 parentId，畸形 parent 的
    DeviceName ATTR 照常计数、遮蔽照常生效。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return None
    if stats is not None:
        stats[stats_key] = stats.get(stats_key, 0) + 1
    return None


def _symbol_lookup_key(value: object,
                       stats: dict[str, int] | None = None
                       ) -> str | None:
    """元件 ``Symbol`` 属性值查表键严格判定（Round QE）。

    ``_load_schematic`` 实例化时以返回值查
    ``symbol_models_by_doc``（PZ 的 DOCHEAD ``uuid`` 桶，
    本站是 PZ 留下的 join 另一半）：命中则型号取桶内
    型号，否则走 ``symbol_models[partId]`` /
    ``_component_model(partId)`` 回退链。值由 ATTR 分支
    原样存入属性字典（门为 parent/key 真值且
    ``value is not None``），故假值畸形照常存入、显式
    ``None`` 永不存入。此前无任何门控直接
    ``str(a.get("Symbol"))`` 查表：真/假畸形 ``123``/
    ``["u1"]``/``0``/``False``/``[]``/``{}`` 全落入
    同字面键，合法字符串 uuid 同字面即可伪造型号
    join；连缺失/显式 ``None`` 都经 ``str(None)`` 查
    ``"None"`` 桶——缺失本身能伪造，是各站中唯一
    一例，均无披露。现只认字符串原样返回（不 strip，
    ``_doc_uuid`` strip 而查表不 strip 的既有不对称
    不变：带空白 uuid 只命中去空白查表键，带空白
    查表键永不命中；合法 ``"None"`` 字面照常命中
    同字面桶；合法 ``""`` 原样查表，无 ``""`` 桶
    可命中——``_doc_uuid`` 把空串映射为 ``None`` 且
    存入以真值 uuid 为门——照常落入回退链）。缺失/
    显式 ``None`` 同为未设（查表处不可区分），返回
    ``None`` 不计数。在场但非字符串的畸形值（含
    假值）逐被消费 COMPONENT 记录计数一次
    （``malformed_check2_symbol_lookup_inputs``，动态
    键非零才出现）并回退 ``None``，不猜查表键：
    ``symbol_models_by_doc`` 无 ``None`` 键（存入以
    真值 uuid 为门），回退即跳过 by-doc 查表、与
    未设同形走既有回退链；回退 ``""`` 虽同样无桶
    可命中、结果相同，但 ``""`` 是合法在场值，回退
    ``""`` 会把畸形与合法空串混同，且偏离 QD 已立
    的"畸形收敛到未设形态"，故不用（与 QD 同理：
    两回退结果等价时取未设形态）。计数单位是被
    消费的 COMPONENT 记录而非 ATTR 记录：值只在
    实例化时读，ATTR 分支无从知道它是否被消费——
    孤儿 parent（无此 id 元件）、元件被 x/y/partId
    门挡下不实例化、畸形值被后写合法值覆盖时都
    零消费不计数；同 id 重复 COMPONENT 各自查表、
    逐个计数（查表只读、无覆盖问题，覆盖只发生在
    属性字典的后写）。同记录其余门决定值是否在场：
    key 畸形（PR 计数）/parentId 畸形（QC 计数）/
    ``value: None`` 时值不存入，查表处即未设、不
    另计数；元件 id 畸形（QB 计数、回退 ``""``）时
    属性字典无 ``""`` 键，同样未设。PCB 加载器从不
    做此查表，不读不计数，故只有原理图一键；同一
    文件同时作两参数时只计原理图侧消费。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_symbol_lookup_inputs"] = \
            stats.get("malformed_check2_symbol_lookup_inputs", 0) + 1
    return None


def _schematic_designator(value: object,
                          stats: dict[str, int] | None = None
                          ) -> str | None:
    """原理图元件 ``Designator`` 属性值严格判定（Round QF）。

    ``_load_schematic`` 实例化时以返回值作与 PCB 侧
    配对的 join 键（``check_pin_mapping`` 对两侧
    designator 做 casefold 后精确配对，假值不进配对
    桶、只计 coverage）。值由 ATTR 分支原样存入属性
    字典（门为 parent/key 真值且 ``value is not None``），
    故假值畸形照常存入、显式 ``None`` 永不存入。此前
    无门控直接 ``_as_text(a.get("Designator"))``：
    非字符串经 ``str()`` 强制转换，畸形 ``123``/``0``/
    ``["R1"]`` 变 ``"123"``/``"0"``/``"['R1']"``，
    与 PCB 侧同字面合法位号即可伪造配对；bool 则被
    ``_as_text`` 静默吞为 ``None``（无位号），均无
    披露。现只认字符串（沿 ``_as_text`` 去首尾空白、
    空串/纯空白 -> ``None``，与 QE 查表不 strip 不同，
    本站既有 strip 与配对 casefold 均不变）。缺失/
    显式 ``None``/``""`` 本就被 ``_as_text`` 统一为
    ``None``（无 QE 的 ``str(None)`` 伪造可拆），同为
    未设不计数。在场但非字符串的畸形值（含
    ``0``/``False``/``[]`` 与此前被吞的 bool）逐被
    消费 COMPONENT 记录计数一次
    （``malformed_check2_designator_inputs``，动态键
    非零才出现）并回退 ``None``，不猜位号：配对桶
    只收真值 designator，回退即无位号、元件落入
    unmatched/coverage-only，无型号式回退链可走；
    回退 ``""`` 虽同样不进配对桶，但 ``""`` 不是本站
    任何合法/未设输入能产生的形态（合法 ``""`` 本就
    映射 ``None``），会使畸形在 unmatched 输出中与
    未设异形，偏离 QE/QD 已立的"畸形收敛到未设
    形态"，故不用。计数单位是被消费的 COMPONENT
    记录而非 ATTR 记录（与 QE 同读点、同先例）：值
    只在实例化时读，孤儿 parent、被 x/y/partId 门
    挡下的元件、被后写覆盖的畸形值都零消费不计数，
    同 id 重复 COMPONENT 各自消费逐个计数。同记录
    其余门决定值是否在场：key 畸形（PR 计数）/
    parentId 畸形（QC 计数）/``value: None`` 时值不
    存入，本站即未设、不另计数；元件 id 畸形（QB
    计数、回退 ``""``）时属性字典无 ``""`` 键，同样
    未设。PCB 侧镜像由 ``_pcb_designator`` 判定
    （Round QG，按 PR/PS、QC/QD 拆分先例另键），
    本站不读不计数；同一文件同时作两参数时两侧
    各计各的消费、单键内不双计。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_designator_inputs"] = \
            stats.get("malformed_check2_designator_inputs", 0) + 1
    return None


def _pcb_designator(value: object,
                    stats: dict[str, int] | None = None
                    ) -> str | None:
    """PCB 元件 ``Designator`` 属性值严格判定（Round QG）。

    ``_load_pcb_components`` 实例化时以返回值作与
    原理图侧配对的 join 键（``check_pin_mapping``
    对两侧 designator 做 casefold 后精确配对，假值
    不进配对桶、只计 coverage），是 QF 原理图侧
    ``_schematic_designator`` 的镜像。值由 ATTR
    分支原样存入属性字典（门为 parent/key 真值且
    ``value is not None``），故假值畸形照常存入、
    显式 ``None`` 永不存入；body ``attrs`` 里的
    ``Designator`` 从不读取（与 ``DeviceName`` 的
    body 回退不同）。此前无门控直接
    ``_as_text(a.get("Designator"))``：非字符串经
    ``str()`` 强制转换，畸形 ``123``/``0``/``["R1"]``
    变 ``"123"``/``"0"``/``"['R1']"``，与原理图侧
    同字面合法位号即可伪造配对；bool 则被
    ``_as_text`` 静默吞为 ``None``（无位号），均无
    披露。现与 QF 同口径只认字符串（沿 ``_as_text``
    去首尾空白、空串/纯空白 -> ``None``，既有 strip
    与配对 casefold 均不变）。缺失/显式 ``None``/
    ``""`` 本就被 ``_as_text`` 统一为 ``None``，同为
    未设不计数。在场但非字符串的畸形值（含
    ``0``/``False``/``[]`` 与此前被吞的 bool）逐被
    消费 PCB COMPONENT 记录计数一次
    （``malformed_check2_pcb_designator_inputs``，
    动态键非零才出现，与原理图侧按 PR/PS、QC/QD
    先例拆分以便定位到文件）并回退 ``None``，不猜
    位号：配对桶只收真值 designator，回退即无位号、
    元件落入 unmatched/coverage-only，无回退链可走；
    回退 ``""`` 同 QF 理由不用（``""`` 不是本站任何
    合法/未设输入能产生的形态，会使畸形在 unmatched
    输出中与未设异形，偏离 QE/QD/QF 已立的"畸形
    收敛到未设形态"）。计数单位是被消费的 PCB
    COMPONENT 记录而非 ATTR 记录（与 QF/QE 同读点、
    同先例）：值只在实例化时读，孤儿 parent、被
    后写覆盖的畸形值都零消费不计数。但 PCB 实例化
    门与原理图侧不同，须按本侧重导：无 x/y/partId
    门（缺 x/y 照常实例化、x/y 缺省 0.0），空/畸形
    id 元件被 QA 丢弃、永不实例化故不消费（head
    缺失/``None``/``""`` 时回退 body ``id``，取到
    合法 id 照常消费，body id 畸形则 QA 计数后
    丢弃）；同 id 重复 COMPONENT 记录在
    ``components`` 字典中后写覆盖、塌缩为一条，
    只实例化一次故只计数一次（与原理图侧同 id
    重复逐个计数不同）。同记录其余门决定值是否
    在场：key 畸形（PS 计数）/parentId 畸形（QD
    计数）/``value: None``/合法空 parentId（真值门
    挡下）时值不存入，本站即未设、不另计数。至此
    配对 join 两侧均已披露；同一文件同时作两参数
    时两侧各计各的消费、单键内不双计。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_pcb_designator_inputs"] = \
            stats.get("malformed_check2_pcb_designator_inputs", 0) + 1
    return None


def _schematic_global_net_name(value: object,
                               stats: dict[str, int] | None = None
                               ) -> str | None:
    """原理图网络标号 ``Global Net Name`` 属性值严格判定（Round QH）。

    ``_load_schematic`` 的 net-label pass 以返回值作
    ``net_points`` 的标号（``net_name``）：非空才成为
    一个网络标点，落在某条 LINE 线段上的标点网名唯一
    时该线段才有明确网络（``wire_net``），线段上引脚
    取该网名，否则无网。值由 ATTR 分支原样存入属性
    字典（门为 parent/key 真值且 ``value is not None``），
    故假值畸形照常存入、显式 ``None`` 永不存入。此前
    无门控直接
    ``_as_text(attrs.get(cid, {}).get(_NET_NAME_ATTR))``：
    非字符串经 ``str()`` 强制转换，畸形 ``123``/``0``/
    ``["GND"]`` 变 ``"123"``/``"0"``/``"['GND']"`` 并
    被线段与引脚当作真实网名（可伪造也可遮蔽网身份），
    bool 则被 ``_as_text`` 静默吞为 ``None``（无标号），
    均无披露。现只认字符串（沿 ``_as_text`` 去首尾空白、
    空串/纯空白 -> ``None``，与 QF/QG 同口径）：合法
    字符串除既有 strip 外逐字保留（``" GND "`` ->
    ``"GND"``），行为逐字节不变。缺失/显式 ``None``/
    ``""``/纯空白本就被 ``_as_text`` 统一为 ``None``，
    同为未设不计数。在场但非字符串的畸形值（含
    ``0``/``False``/``[]`` 与此前被吞的 bool）逐被
    消费的实例化元件计数一次
    （``malformed_check2_global_net_name_inputs``，动态
    键非零才出现）并回退 ``None``，不猜网名：无标点
    即该线段标号集为空、线段不入 ``wire_net``、其下
    引脚 nets 为空 -> ``None``，无回退链；回退 ``""``
    同 QF/QG 理由不用（``""`` 不是本站任何合法/未设
    输入能产生的形态，且 ``if net_name`` 下与 ``None``
    行为相同、只让畸形在输出中与未设异形，偏离
    QE/QD/QF/QG 已立的"畸形收敛到未设形态"）。bool
    的产出结果不变（此前已是无标号），只新增计数。
    计数单位是被消费的原理图实例化元件而非 ATTR 记录
    （与 QF/QE 同读点、同先例）：值只在 net-label pass
    逐元件读一次，孤儿 parent（parent 无对应实例化元件）、
    被 x/y/partId 门挡下而不实例化的元件、被后写覆盖
    的畸形值都零消费不计数，同 id 重复元件各自实例化、
    逐个消费逐个计数；同记录其余门决定值是否在场：
    key 畸形（PR 计数）/parentId 畸形（QC 计数）/
    ``value: None`` 时值不存入，本站即未设、不另计数；
    元件 id 畸形（QB 计数、回退 ``""``）时属性字典无
    ``""`` 键，同样未设。PCB 加载器不读此属性，只有
    原理图一键；同一文件同时作两参数时只计原理图侧
    消费。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_global_net_name_inputs"] = \
            stats.get("malformed_check2_global_net_name_inputs", 0) + 1
    return None


def _schematic_symbol_model(value: object,
                            stats: dict[str, int] | None = None
                            ) -> str | None:
    """原理图 ``Symbol`` 型号属性值严格判定（Round QI）。

    ``_load_schematic`` 的 ATTR 分支在 ``key == "Symbol"``
    且 ``partId`` 在场（非 ``None``）时读本站返回值，真值
    才写入 ``symbol_models[str(partId)]`` 与（有当前 doc
    uuid 时）``symbol_models_by_doc[current_doc_uuid]``；
    实例化时型号按 by-doc 查表、``symbol_models[partId]``、
    ``_component_model(partId)`` 回退链解析，型号串是与
    参照表 join 的身份。此分支不受 parent 门控：parent
    缺失/空/畸形都不影响本站读值（畸形 parent 另由 QC
    计数），同记录原始值另按通用门存入
    ``attrs[parent]["Symbol"]`` 作 QE 查表键，两站独立
    计数、互不吞没。此前无门控直接
    ``_as_text(body.get("value"))``：非字符串经 ``str()``
    强制转换，畸形 ``123``/``["X"]``/``0``/``[]`` 变
    ``"123"``/``"['X']"``/``"0"``/``"[]"``（``str()`` 后
    皆真值、照常存入）伪造型号身份，合法在先时还会
    覆盖合法条目；bool 则被 ``_as_text`` 静默吞为
    ``None``（不存入），均无披露。现只认字符串（沿
    ``_as_text`` 去首尾空白、空串/纯空白 -> ``None``，
    与 QF/QG/QH 同口径）：合法字符串除既有 strip 外
    逐字保留（``" MODEL "`` -> ``"MODEL"``，合法
    ``"123"``/``"None"`` 是普通型号），行为逐字节不变。
    未设形态须按本站重导：value 缺失与显式 ``None``
    在 ``body.get`` 处不可区分，``""``/纯空白经
    ``_as_text`` 同归 ``None``，四者同为未设不计数、
    不存入、且不清除先前合法条目。在场但非字符串的
    畸形值（含 ``0``/``False``/``[]`` 与此前被吞的
    bool）计数一次
    （``malformed_check2_symbol_model_inputs``，动态键
    非零才出现）并回退 ``None`` 不存入，不猜型号：
    与未设同形，故畸形在合法之后保留合法条目（此前
    伪造字面量会覆盖之），合法在畸形之后照常存入；
    型号解析随之落到回退链其余环节（另一合法条目或
    ``_component_model(partId)``）。bool 的产出结果不变
    （此前已是不存入），只新增计数。计数单位是进入
    本分支的 ATTR 记录（PR/QC 先例）：本站在记录时
    读值并写两个字典，消费端查表无从知道条目来自
    哪条记录，故每记录只计一次（两字典同写不双计，
    无 doc uuid 只写一字典也计一次），条目从未被查
    （孤儿 partId、被后写合法覆盖、doc uuid 无人引用）
    照常计数，两条畸形记录计两次。``partId`` 缺失/
    ``None`` 时分支不进入、值不读不计数（该记录不是
    型号记录，如元件侧 Symbol 查表键记录）；``partId``
    畸形但非 ``None``（``0``/``False``/``[]``/``""``）
    照常进入，字典键 ``str(partId)`` 的强制转换是
    延后轮次，本站只独立判定 value。key 畸形（PR
    计数、回退 ``""``）时不等于 ``"Symbol"``，本站
    不计数。PCB 加载器不读此分支，只有原理图一键；
    同一文件同时作两参数时只计原理图侧记录。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_symbol_model_inputs"] = \
            stats.get("malformed_check2_symbol_model_inputs", 0) + 1
    return None


def _schematic_pin_number(value: object,
                          stats: dict[str, int] | None = None
                          ) -> str | None:
    """原理图 ``Pin Number`` 属性值严格判定（Round QJ）。

    ``_load_schematic`` 在引脚构造遍对每条过 x/y/partId
    门的原始 PIN 记录读本站一次：值取自
    ``pin_attrs[(partId, pin_id)]`` 桶的 ``Pin Number``
    键，桶不存在时才取 ``attrs[pin_id]`` 同键（桶在场
    即整桶优先，``attrs`` 被遮蔽，连桶内只有
    ``Pin Name``、编号键缺失时亦然）。编号串是符号
    引脚与 PCB 焊盘、参照表行 join 的身份
    （``_pin_by_number``/编号集合匹配）。此前无门控
    直接 ``_as_text(values.get(_PIN_NUMBER_KEY))``：
    非字符串经 ``str()`` 强制转换，畸形 ``2``/
    ``["2"]``/``0``/``[]`` 变 ``"2"``/``"['2']"``/
    ``"0"``/``"[]"``（``str()`` 后皆真值）伪造编号
    身份并参与 join；bool 则被 ``_as_text`` 静默吞为
    ``None``（无编号），均无披露。现只认字符串（沿
    ``_as_text`` 去首尾空白、空串/纯空白 -> ``None``，
    与 QF-QI 同口径）：合法字符串除既有 strip 外
    逐字保留（``" 2 "`` -> ``"2"``，合法 ``"0"``/
    ``"None"`` 是普通编号），行为逐字节不变。未设
    形态须按本站重导：ATTR 分支原样存入含假值畸形
    （``pin_attrs`` 连 ``value`` 缺失/显式 ``None``
    也存 ``None`` 并建桶，``attrs`` 则不存 ``None``
    但存 ``""``/纯空白与假值畸形），故编号键缺失、
    显式 ``None``、``""``、纯空白在被选来源里同归
    ``None``，同为未设不计数；桶内存 ``None`` 仍
    遮蔽 ``attrs`` 的合法编号（既有来源选择不变，
    不因未设而回退另一来源）。在场但非字符串的
    畸形值（含 ``0``/``False``/``[]`` 与此前被吞的
    bool）计数一次
    （``malformed_check2_pin_number_inputs``，动态键
    非零才出现）并回退 ``None`` 无编号，不猜编号：
    与未设同形，引脚随之退出编号集合匹配（焊盘/
    参照行失去该编号 join，此前 ``2`` -> ``"2"``
    尚能 join 的脏文件亦然，是拆除伪造身份的披露
    代价）。回退不用 ``""``：合法 ``""`` 本就归
    ``None``，``""`` 不是本站合法/未设输入能产生的
    形态，且编号集合匹配本就滤掉假值、行为相同，
    只会让畸形在输出中与未设异形（同 QF-QI 理由）。
    bool 的产出结果不变（此前已是无编号），只新增
    计数。计数单位是原始 PIN 记录的构造读点：值在
    全部 ATTR 摄入后、实例化前逐原始引脚读一次，
    之后引脚对象按元件实例 ``replace()`` 拷贝，
    拷贝不重读，故同 partId 多实例只计一次（非
    QF/QG/QH 的逐实例消费），无元件实例化的孤儿
    partId 引脚照常计数（构造时无从知道是否被
    实例化），重复 PIN 记录逐条构造逐条计数。只判
    被选来源的最终值：同桶/同 ``attrs`` 键被后写
    覆盖的畸形值不计数（两条畸形记录只剩最终值、
    计一次，与 QI 的逐记录计数不同，因本站读点在
    摄入之后），被遮蔽来源（桶在场时的 ``attrs``）
    里的畸形值不计数；反之桶键 partId 不命中时
    同记录双写的 ``attrs`` 副本被消费，畸形照常
    计数。PIN 门外记录（无 x/y、partId 缺失/假值
    含 ``0``/``False``/``[]``/``""``）不构造、值
    不读不计数；PIN/ATTR ``partId`` 真值畸形
    （如 ``123``）的 ``str()`` 键强制转换是延后
    轮次（桶键与 PIN partId 同经 ``str()`` 仍可
    命中），本站只独立判定 value。key 畸形（PR
    计数）时不等于 ``Pin Number``、parent 畸形
    （QC 计数）或缺失/``None`` 时两来源都不存入，
    值不读不计数；parent 为 ``""`` 时只进
    ``pin_attrs`` 空 parent 桶，仅空 id 引脚消费
    （QB 活桶）。PCB 加载器不读此值（焊盘编号是
    PH 的 ``num``），只有原理图一键；同一文件同时
    作两参数时只计原理图侧构造读点。``Pin Name``
    同桶同来源选择，由 QK 的 ``_schematic_pin_name``
    独立判定计数。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_pin_number_inputs"] = \
            stats.get("malformed_check2_pin_number_inputs", 0) + 1
    return None


def _schematic_pin_name(value: object,
                        stats: dict[str, int] | None = None
                        ) -> str | None:
    """原理图 ``Pin Name`` 属性值严格判定（Round QK）。

    ``_load_schematic`` 在引脚构造遍对每条过 x/y/partId
    门的原始 PIN 记录读本站一次，与 QJ 的 Pin Number
    同遍同来源：值取自 ``pin_attrs[(partId, pin_id)]``
    桶的 ``Pin Name`` 键，桶不存在时才取
    ``attrs[pin_id]`` 同键（桶在场即整桶优先，``attrs``
    被遮蔽，连桶内只有 ``Pin Number``、名称键缺失时
    亦然）。名称串喂功能/极性匹配：``_detect_errors``
    以 ``symbol_name`` 对参照行期望功能判
    ``PIN_FUNCTION_MISMATCH``，并以之查极性角色
    （查不到才落到参照期望名称）。此前无门控直接
    ``_as_text(values.get(_PIN_NAME_KEY))``：非字符串
    经 ``str()`` 强制转换，畸形 ``2``/``["A"]``/``0``/
    ``[]`` 变 ``"2"``/``"['A']"``/``"0"``/``"[]"``
    （``str()`` 后皆真值）伪造功能名并参与匹配（对
    期望 ``"A"`` 即报功能不一致）；bool 则被
    ``_as_text`` 静默吞为 ``None``（无名称），均无
    披露。现只认字符串（沿 ``_as_text`` 去首尾空白、
    空串/纯空白 -> ``None``，与 QF-QJ 同口径）：合法
    字符串除既有 strip 外逐字保留（``" A "`` ->
    ``"A"``，合法 ``"0"``/``"None"`` 是普通名称），
    行为逐字节不变。未设形态按本站重导（与 QJ 同
    存储路径、非盲抄）：ATTR 分支原样存入含假值畸形
    （``pin_attrs`` 连 ``value`` 缺失/显式 ``None``
    也存 ``None`` 并建桶，``attrs`` 则不存 ``None``
    但存 ``""``/纯空白与假值畸形），故名称键缺失、
    显式 ``None``、``""``、纯空白在被选来源里同归
    ``None``，同为未设不计数；桶内存 ``None`` 仍
    遮蔽 ``attrs`` 的合法名称（既有来源选择不变，
    不因未设而回退另一来源）。在场但非字符串的
    畸形值（含 ``0``/``False``/``[]`` 与此前被吞的
    bool）计数一次
    （``malformed_check2_pin_name_inputs``，动态键
    非零才出现）并回退 ``None`` 无名称，不猜名称：
    与未设同形。后果方向与 QJ 相反（静默化）：拆除
    伪造名称后 ``symbol_name`` 为空，功能不一致判定
    跳过（此前 ``2`` -> ``"2"`` 对期望 ``"A"`` 的
    伪造不一致随之消失，脏文件亦然，是拆除伪造
    功能名的披露代价），极性角色落到参照期望名称
    （伪造字面量本就查不到 ``A``/``K`` 类角色时
    极性结果不变；参照角色键恰为字面量形态时，
    此前伪造名称可抢占角色、拆除后归期望名称），
    极性发现的 ``function`` 字段亦由字面量改报期望
    名称。回退不用 ``""``：合法 ``""`` 本就归
    ``None``，``""`` 不是本站合法/未设输入能产生的
    形态，且功能/极性判定本就以真值门控、行为相同，
    只会让畸形在输出中与未设异形（同 QF-QJ 理由）。
    bool 的产出结果不变（此前已是无名称），只新增
    计数。计数单位是原始 PIN 记录的构造读点（QJ
    先例）：值在全部 ATTR 摄入后、实例化前逐原始
    引脚读一次，之后引脚对象按元件实例 ``replace()``
    拷贝，拷贝不重读，故同 partId 多实例只计一次，
    无元件实例化的孤儿 partId 引脚照常计数（构造时
    无从知道是否被实例化），重复 PIN 记录逐条构造
    逐条计数。名称与编号独立判定：编号未设或畸形
    （QJ 计数）的引脚名称照常读、照常计数，即便
    无编号引脚不进 ``_pin_by_number``、其名称永不
    参与功能/极性匹配。只判被选来源的最终值：同桶/
    同 ``attrs`` 键被后写覆盖的畸形值不计数（两条
    畸形记录只剩最终值、计一次），被遮蔽来源（桶
    在场时的 ``attrs``）里的畸形值不计数；反之桶键
    partId 不命中时同记录双写的 ``attrs`` 副本被
    消费，畸形照常计数。PIN 门外记录（无 x/y、
    partId 缺失/假值含 ``0``/``False``/``[]``/``""``）
    不构造、值不读不计数；PIN/ATTR ``partId`` 真值
    畸形（如 ``123``）的 ``str()`` 键强制转换是延后
    轮次（桶键与 PIN partId 同经 ``str()`` 仍可
    命中），本站只独立判定 value。key 畸形（PR
    计数）时不等于 ``Pin Name``、parent 畸形
    （QC 计数）或缺失/``None`` 时两来源都不存入，
    值不读不计数；parent 为 ``""`` 时只进
    ``pin_attrs`` 空 parent 桶，仅空 id 引脚消费
    （QB 活桶）。PCB 加载器不读此值，只有原理图
    一键；同一文件同时作两参数时只计原理图侧构造
    读点。
    """
    if isinstance(value, str):
        return _as_text(value)
    if value is None:
        return None
    if stats is not None:
        stats["malformed_check2_pin_name_inputs"] = \
            stats.get("malformed_check2_pin_name_inputs", 0) + 1
    return None


def _schematic_part_id(value: object,
                       stats: dict[str, int] | None = None,
                       stats_key: str = "") -> str | None:
    """原理图 ``partId`` 严格判定（Round QR，四处共用）。

    原理图侧 ``partId`` 有四个读点：ATTR ``Symbol`` 型号表键
    （``symbol_models``）、ATTR ``Pin Number``/``Pin Name``
    属性桶键（``pin_attrs``）、PIN 模板 ``partId``、COMPONENT
    实例 ``partId``。此前四处均静默强制或门控吞值：两 ATTR
    读点直接 ``str(partId)`` 作字典键（``0`` -> ``"0"``、
    ``False`` -> ``"False"``、``123`` -> ``"123"``、
    ``["A"]`` -> ``"['A']"``、``{}`` -> ``"{}"``），可命中
    合法字符串 partId 的条目而伪造链接；PIN/COMPONENT 经
    ``body.get("partId")`` 真值门静默跳过假值畸形，真值再
    ``str()`` 强制造键。四处均无披露计数。现与 check1 Round
    QO 同口径：只认字符串原样返回（不 strip，合法空串保持
    原样）；缺失/``None`` 未设返回 ``None`` 不计数；在场但
    非字符串的畸形值（含 ``0``/``False``/``[]``/``{}``）逐
    该读点记录计数一次（``stats_key``：四处分别
    ``malformed_check2_attr_symbol_part_id_inputs``、
    ``malformed_check2_attr_pin_part_id_inputs``、
    ``malformed_check2_pin_part_id_inputs``、
    ``malformed_check2_component_part_id_inputs``，动态键
    非零才出现）并回退 ``None``（不猜 partId、不建键/不
    链接），输出对合法输入不变。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return None
    if stats is not None and stats_key:
        stats[stats_key] = stats.get(stats_key, 0) + 1
    return None


def _load_kicad_sch_components(
        path: str | Path,
        stats: dict[str, int] | None = None
        ) -> list[_SchematicComponent]:
    """KiCad 源原理图侧建模（Round UW）。

    check2 原理图侧此前对 .kicad_sch 落入 .esch2
    记录解析：器件静默为零、matched=0、只带
    malformed_record_lines 披露（合成证明：R1
    两脚网络与 PCB 焊盘全交换亦零 finding，
    PIN_PAD_NET_MISMATCH 整组不可见；check1
    UV 与 check2 PCB 侧 UU 已路由，命令面只
    剩原理图侧）。现直解 lib_symbols 引脚模板
    （编号/名称/unit/style 选择同 check1 UV
    口径）、symbol 实例（Reference 位号、Value
    型号、lib_id part_id）、wire 折线、label/
    global/hierarchical 标号与电源符号网名，
    建同一 _SchematicComponent；引脚逐实例预
    变换为绝对点后存相对实例原点偏移（组件
    rotation/mirror 归零，下游 _transform 恒
    等回绝对点）。网络沿导线连通分量传播同
    LCEDA 口径（具名唯一才赋网、异名冲突不
    猜、$ 自动名不参与冲突）；标号连接点为
    标号点/电源符号引脚点。bus 段不猜几何计
    kicad_sch_bus_segments；sheet 计
    kicad_sch_sheet_instances 且其 pin 子节点
    （Round UY）按标号点传播网名（此前整
    sheet 只计数、端口网名不入引脚对账）；
    总线标号（范围/组语法）计
    kicad_sch_bus_labels 不冒充单网，成员
    标号仍单网；成员/单网标号落 bus 段同计
    bus_labels、overbar 成员按单网（Round
    UZ，同 check1）；bus_entry 计
    kicad_sch_bus_entries、畸形计
    kicad_sch_malformed_bus_entries，两桩同
    名标号经同一 bus 虚拟连接（同 check1
    键与口径）；
    lib 对不上时实例无引脚入账
    （位号仍配对、编号集合不一致可见），不
    静默消失。根节点非 kicad_sch 抛
    ValueError（cli rc=1）。
    """
    from .kicad import _children, _first_child, \
        _parse_s_expressions, _tokenize_s_expression
    text = Path(path).read_text(encoding="utf-8")
    roots = _parse_s_expressions(_tokenize_s_expression(text))
    if not roots or not isinstance(roots[0], list) \
            or not roots[0] or roots[0][0] != "kicad_sch":
        raise ValueError(f"not a KiCad schematic: {path}")
    root = roots[0]

    def bump(key: str) -> None:
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1

    def at_point(node):
        if node is None or len(node) < 3:
            return None
        x = _line_endpoint_coordinate(node[1])
        y = _line_endpoint_coordinate(node[2])
        if x is None or y is None:
            return None
        angle = _line_endpoint_coordinate(node[3]) \
            if len(node) > 3 else 0.0
        return (x, y), (angle if angle is not None else 0.0)

    # lib_symbols: name -> [(unit, style, x, y,
    # number, name, alternates)]（VM）
    lib_pins: dict[str, list[tuple]] = {}
    lib_pin_nodes: dict[str, int] = {}
    # lib 模板 property 默认（Round VL，同
    # check1）：实例 Value/Footprint/Datasheet/
    # Description 空/缺失回退，畸形/重复同账。
    lib_properties: dict[str, dict[str, str]] = {}
    # lib 标志默认（Round VP，同 check1）。
    lib_flags: dict[str, dict[str, bool]] = {}
    for lib in _children(root, "lib_symbols"):
        for symbol in _children(lib, "symbol"):
            if len(symbol) < 2 or not isinstance(symbol[1], str):
                continue
            if symbol[1] in lib_pins:
                # 重复 lib 符号首胜计数（Round VH，
                # 同 check1）。
                bump("kicad_sch_duplicate_lib_symbols")
                continue
            pins: list[tuple] = []

            def collect(node, unit, style):
                for pin in _children(node, "pin"):
                    lib_pin_nodes[symbol[1]] = \
                        lib_pin_nodes.get(symbol[1], 0) + 1
                    alternates = _kicad_lib_pin_alternates(
                        pin, bump)
                    got = at_point(_first_child(pin, "at"))
                    if got is None:
                        bump("kicad_sch_malformed_lib_pins")
                        continue
                    (px, py), _ang = got
                    number = name = None
                    for token in ("number", "name"):
                        child = _first_child(pin, token)
                        if child is not None and len(child) >= 2 \
                                and isinstance(child[1], str):
                            if token == "number":
                                number = child[1].strip() or None
                            else:
                                name = child[1].strip() or None
                    pins.append((unit, style, px, py,
                                 number, name, alternates))
                for sub in _children(node, "symbol"):
                    sub_unit, sub_style = unit, style
                    if len(sub) >= 2 and isinstance(sub[1], str):
                        parts = sub[1].rsplit("_", 2)
                        if len(parts) == 3 and parts[1].isdigit() \
                                and parts[2].isdigit():
                            sub_unit = int(parts[1])
                            sub_style = int(parts[2])
                    collect(sub, sub_unit, sub_style)

            collect(symbol, 0, 0)
            lib_pins[symbol[1]] = pins
            lib_properties[symbol[1]] = \
                _kicad_symbol_properties(symbol, bump)
            lib_flags[symbol[1]] = \
                _kicad_symbol_flags(symbol, bump)

    components: list[_SchematicComponent] = []
    segments: list[tuple[tuple[float, float],
                         tuple[float, float]]] = []
    net_points: list[tuple[tuple[float, float], str]] = []
    # bus 几何 + entry 端点预扫（Round UZ/VD，
    # VE 共享辅助同 check1 同账防漂移）。
    (bus_geometry, wire_geometry,
     entry_wire_pts, entry_bus_pts) = \
        _kicad_bus_prescan(root, at_point)
    bus_entries: list[tuple[tuple[float, float],
                            tuple[float, float]]] = []
    junction_points: list[tuple[float, float]] = []
    # bus 侧直连标号（Round VB，同 check1）。
    bus_direct_label_points = []

    for node in root[1:]:
        if not isinstance(node, list) or not node:
            continue
        kind = node[0]
        if kind in ("wire", "bus"):
            # 畸形 xy 计数并断开折线（Round UW，UV
            # 交叉残留，同 check1 口径）：不跨畸
            # 形点直连伪造网络传播。
            pts_node = _first_child(node, "pts")
            prev = None
            if pts_node is None:
                bump("kicad_sch_malformed_wire_points")
            else:
                for xy in _children(pts_node, "xy"):
                    # xy 多余 token 计数（Round UX，
                    # UW 交叉残留）：(xy x y extra)
                    # 此前静默忽略多余 token。逐多
                    # 余 token 计 malformed wire
                    # points，点几何照常（不猜 token
                    # 语义、不跨点伪造连接）。
                    if len(xy) > 3:
                        for _extra in xy[3:]:
                            bump(
                                "kicad_sch_malformed_wire_points")
                    got = at_point(xy)
                    if got is None:
                        bump("kicad_sch_malformed_wire_points")
                        prev = None
                        continue
                    point = got[0]
                    if prev is not None and prev == point \
                            and kind == "bus":
                        bump("kicad_sch_bus_segments")
                    elif prev is not None and prev == point \
                            and kind == "wire":
                        # 退化点计数与 check1 对齐
                        # （Round UX，UW 交叉残留）：
                        # 同点重复此前静默跳过，check1
                        # 计 malformed_check1_
                        # degenerate_line_inputs。bus
                        # 退化段同 check1 不计。
                        bump(
                            "malformed_check1_degenerate_line_inputs")
                    elif prev is not None and prev != point:
                        if kind == "bus":
                            bump("kicad_sch_bus_segments")
                        else:
                            segments.append((prev, point))
                    prev = point
        elif kind in ("label", "global_label",
                      "hierarchical_label"):
            if len(node) < 2 or not isinstance(node[1], str):
                continue
            name = node[1].strip()
            got = at_point(_first_child(node, "at"))
            if name and got is not None:
                label_kind, name = _kicad_label_kind(name)
                if label_kind != "bus" and _kicad_at_entry_point(
                        got[0], entry_wire_pts):
                    # wire 点直连（Round VD，同
                    # check1）：bus 穿点不 divert。
                    if _kicad_at_entry_point(
                            got[0], entry_bus_pts):
                        bump("kicad_sch_bus_labels")
                        bus_direct_label_points.append(
                            (got[0], name))
                    net_points.append((got[0], name))
                elif label_kind == "bus" \
                        or _kicad_on_bus_not_wire(
                            got[0], bus_geometry,
                            wire_geometry):
                    # 总线标号（Round UY，同 check1）：
                    # 多网集合不冒充单网传播；成员
                    # 落 bus 段同计（Round UZ）。
                    bump("kicad_sch_bus_labels")
                    if label_kind != "bus":
                        # bus 侧直连候选（Round VB，
                        # 同 check1）。
                        bus_direct_label_points.append(
                            (got[0], name))
                else:
                    net_points.append((got[0], name))
        elif kind == "junction":
            # junction 连接点（Round VA，同 check1）：
            # 内部交叉无 junction 不传播网名；畸形
            # （无 at/不落 wire·bus）逐个计数。
            bump("kicad_sch_junctions")
            got = at_point(_first_child(node, "at"))
            if got is None or not (
                    any(point_on_segment(got[0], a, b)
                        for a, b in wire_geometry)
                    or any(point_on_segment(got[0], a, b)
                           for a, b in bus_geometry)):
                bump("kicad_sch_malformed_junctions")
            else:
                junction_points.append(got[0])
        elif kind == "bus_entry":
            bump("kicad_sch_bus_entries")
            # bus_entry 几何（Round UZ，同 check1）：
            # 畸形逐个计数不参与虚拟连接。
            entry_at = at_point(_first_child(node, "at"))
            size_node = _first_child(node, "size")
            size = at_point(size_node) \
                if size_node is not None else None
            if entry_at is None or size is None \
                    or size[0] == (0.0, 0.0):
                bump("kicad_sch_malformed_bus_entries")
            else:
                wire_point = entry_at[0]
                bus_point = (wire_point[0] + size[0][0],
                             wire_point[1] + size[0][1])
                if not any(point_on_segment(bus_point, a, b)
                           for a, b in bus_geometry):
                    bump("kicad_sch_malformed_bus_entries")
                else:
                    bus_entries.append((wire_point, bus_point))
        elif kind == "sheet":
            bump("kicad_sch_sheet_instances")
            # 层次 sheet pin（Round UY，同 check1）：
            # 端口名/at 按标号点传播；总线 pin
            # 计数不猜单网，畸形 pin 逐个计数。
            for pin in _children(node, "pin"):
                pin_name = pin[1].strip() \
                    if len(pin) >= 2 \
                    and isinstance(pin[1], str) else ""
                got = at_point(_first_child(pin, "at"))
                if not pin_name or got is None:
                    bump("kicad_sch_malformed_sheet_pins")
                    continue
                pin_kind, pin_name = _kicad_label_kind(
                    pin_name)
                if pin_kind != "bus" and _kicad_at_entry_point(
                        got[0], entry_wire_pts):
                    # sheet pin wire 点直连（Round
                    # VD，同 check1）。
                    if _kicad_at_entry_point(
                            got[0], entry_bus_pts):
                        bump("kicad_sch_bus_labels")
                        bus_direct_label_points.append(
                            (got[0], pin_name))
                elif pin_kind == "bus" \
                        or _kicad_on_bus_not_wire(
                            got[0], bus_geometry,
                            wire_geometry):
                    bump("kicad_sch_bus_labels")
                    if pin_kind != "bus":
                        bus_direct_label_points.append(
                            (got[0], pin_name))
                    continue
                net_points.append((got[0], pin_name))
        elif kind == "symbol":
            # 放置声明共享口径（Round VI，同
            # check1）：见 _kicad_symbol_placement。
            placement = _kicad_symbol_placement(node, bump)
            if placement is None:
                continue
            lib_id, cx, cy, angle, mirror_tokens = placement
            unit, style = _kicad_unit_style(node, bump)
            if lib_id not in lib_pins:
                # lib_id 未注册回退披露（VM，同
                # check1）：逐实例计数，无引脚组件
                # 不再静默；空/缺失 lib_id 同计
                # （VN，VM 交叉残留）。
                bump("kicad_sch_unregistered_lib_ids")
            selections = _kicad_pin_alternate_selections(
                node, bump)
            # property 重复畸形仲裁共享口径
            # （Round VJ，同 check1）：见
            # _kicad_symbol_properties。
            props = _kicad_symbol_properties(node, bump)
            # 符号标志仲裁（Round VP，同 check1
            # 同账）：实例标志缺失回退 lib。
            flags = _kicad_symbol_flags(node, bump)
            reference = props.get("Reference", "").strip()
            # Value 回退 lib 默认（Round VL，同
            # check1）：型号仲裁与电源网名同源。
            value = _kicad_property_fallback(
                props, lib_properties.get(lib_id), "Value")
            uuid_node = _first_child(node, "uuid")
            inst_id = uuid_node[1] if uuid_node is not None \
                and len(uuid_node) >= 2 \
                and isinstance(uuid_node[1], str) else reference
            rad = math.radians(angle)
            cosr, sinr = math.cos(rad), math.sin(rad)
            pins: list[_SchematicPin] = []
            abs_points: list[tuple[float, float]] = []
            selected_alternates: dict[str, tuple] = {}
            # alternate 候选预仲裁（Round VN）：先
            # 按所选 unit/style 建 alternate 表并
            # resolve 胜者（首选未知不阻断次选合
            # 法），主循环只用胜者改名；未知/多余
            # 候选计数同 check1。
            for pin_unit, pin_style, _px, _py, number, \
                    _pname, pin_alternates in \
                    lib_pins.get(lib_id, []):
                if unit is None or style is None \
                        or pin_unit not in (0, unit) \
                        or pin_style not in (0, style):
                    continue
                if number:
                    selected_alternates[number] = \
                        selected_alternates.get(
                            number, ()) + pin_alternates
            alternate_winners = \
                _kicad_resolve_pin_alternates(
                    selections, selected_alternates, bump)
            selected_alternates = {}
            for pin_unit, pin_style, px, py, number, \
                    pname, pin_alternates in \
                    lib_pins.get(lib_id, []):
                if unit is None or style is None \
                        or pin_unit not in (0, unit) \
                        or pin_style not in (0, style):
                    continue
                if number:
                    selected_alternates[number] = \
                        selected_alternates.get(
                            number, ()) + pin_alternates
                # alternate 功能选择（Round VM）：
                # 实例选定名在所选 unit/style 的
                # lib alternate 表内时替代基础名入
                # 功能对账；不在表内下方计数忽略。
                if number in alternate_winners and \
                        alternate_winners[number] \
                        in pin_alternates:
                    pname = alternate_winners[number]
                for token in mirror_tokens:
                    if token == "x":
                        py = -py
                    else:
                        px = -px
                ax = cx + px * cosr - py * sinr
                ay = cy - px * sinr - py * cosr
                abs_points.append((ax, ay))
                pins.append(_SchematicPin(
                    pin_id=f"kicad:{len(components)}:{len(pins)}",
                    part_id=lib_id, number=number, name=pname,
                    x=ax - cx, y=ay - cy, rotation=0.0))
            if lib_id in lib_pins and not pins:
                # 空 lib 与选脚落空分账（Round VI，
                # 同 check1）。
                if lib_pin_nodes.get(lib_id, 0) == 0:
                    bump("kicad_sch_empty_lib_symbols")
                else:
                    bump(
                        "kicad_sch_symbol_without_selected_pins")
            is_power = reference.startswith(("#PWR", "#FLG")) \
                or lib_id.startswith("power:")
            if is_power:
                if value:
                    # 电源网名点同标号路由（Round
                    # VF，同 check1）：此前无条件
                    # 入 net_points，落 bus 端点
                    # 时不入 bus 侧直连候选、虚拟
                    # 连接不建；现 wire/both 入
                    # net_points，bus/both 计
                    # bus_labels 入直连候选。
                    power_kind, power_name = \
                        _kicad_label_kind(value)
                    # 多引脚电源同坐标叠脚去重
                    # （Round VG，同 check1）：同一
                    # 网名点逐脚路由重复计
                    # bus_labels/net_points。
                    for point in dict.fromkeys(
                            abs_points
                            or ([] if lib_id in lib_pins
                                else [(cx, cy)])):
                        route = _kicad_net_point_route(
                            point, power_kind,
                            bus_geometry, wire_geometry,
                            entry_wire_pts, entry_bus_pts)
                        if route in ("wire", "both"):
                            net_points.append(
                                (point, power_name))
                        if route in ("bus", "both"):
                            bump("kicad_sch_bus_labels")
                            if power_kind != "bus":
                                bus_direct_label_points \
                                    .append(
                                        (point, power_name))
                else:
                    bump("kicad_sch_power_without_net_name")
            elif reference and not reference.startswith("#"):
                components.append(_SchematicComponent(
                    component_id=inst_id or
                    f"kicad:{len(components)}",
                    part_id=lib_id,
                    model=value or None,
                    designator=reference,
                    x=cx, y=cy, rotation=0.0, mirror=False,
                    pins=pins,
                    footprint=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "Footprint") or None,
                    datasheet=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "Datasheet") or None,
                    description=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "Description") or None,
                    ki_keywords=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "ki_keywords") or None,
                    ki_fp_filters=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "ki_fp_filters") or None,
                    ki_locked=(
                        "ki_locked" in props or "ki_locked"
                        in (lib_properties.get(lib_id)
                            or {})),
                    ki_description=_kicad_property_fallback(
                        props, lib_properties.get(lib_id),
                        "ki_description") or None,
                    in_bom=_kicad_flag_fallback(
                        flags, lib_flags.get(lib_id),
                        "in_bom"),
                    on_board=_kicad_flag_fallback(
                        flags, lib_flags.get(lib_id),
                        "on_board"),
                    exclude_from_sim=_kicad_flag_fallback(
                        flags, lib_flags.get(lib_id),
                        "exclude_from_sim"),
                    dnp=_kicad_flag_fallback(
                        flags, lib_flags.get(lib_id),
                        "dnp")))

    # 同名标号经 bus 虚拟连接（Round UZ，同
    # check1）：虚拟段入 segments 后再算连通
    # 分量，异成员/无标号侧不连。虚拟段只按
    # 端点并岛不作几何（Round VE）：此前直
    # 线段身穿过中间 entry 桩把异成员并岛、
    # 三桩网名全 None。
    virtual_segments = _kicad_bus_virtual_segments(
        segments, bus_geometry, bus_entries, net_points,
        junction_points, bus_direct_label_points,
        stats)
    real_count = len(segments)
    segments = segments + virtual_segments
    # 网络沿导线连通分量传播（同 LCEDA 口径）。
    parent = list(range(len(segments)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (start_i, end_i) in enumerate(segments):
        for j in range(i + 1, len(segments)):
            start_j, end_j = segments[j]
            if i >= real_count or j >= real_count:
                # 虚拟段端点并岛（Round VE，同
                # check1）：端点落真实段或两虚
                # 拟段共端点才 union，段身接触
                # 不连。包围盒预筛 + 虚拟-真实
                # 0.01mm 容差统一（Round VF，
                # 同 check1 共享判定）。
                if _segments_bbox_disjoint(
                        start_i, end_i, start_j, end_j,
                        0.01):
                    continue
                if i >= real_count and j >= real_count:
                    connect = any(
                        abs(p[0] - q[0]) <= 0.01
                        and abs(p[1] - q[1]) <= 0.01
                        for p in (start_i, end_i)
                        for q in (start_j, end_j))
                else:
                    virt = (start_i, end_i) \
                        if i >= real_count \
                        else (start_j, end_j)
                    real = (start_j, end_j) \
                        if i >= real_count \
                        else (start_i, end_i)
                    connect = _kicad_virtual_real_connect(
                        virt, real)
            else:
                if (max(start_i[0], end_i[0])
                        < min(start_j[0], end_j[0]) - 1e-6
                        or max(start_j[0], end_j[0])
                        < min(start_i[0], end_i[0]) - 1e-6
                        or max(start_i[1], end_i[1])
                        < min(start_j[1], end_j[1]) - 1e-6
                        or max(start_j[1], end_j[1])
                        < min(start_i[1], end_i[1]) - 1e-6):
                    continue
                connect = _segments_connect(
                    start_i, end_i, start_j, end_j,
                    junction_points)
            if connect:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri

    def point_attaches(point, idx: int) -> bool:
        # 虚拟段附着只认端点（Round VE）。
        start, end = segments[idx]
        if idx >= real_count:
            return any(
                abs(point[0] - q[0]) <= 0.01
                and abs(point[1] - q[1]) <= 0.01
                for q in (start, end))
        return point_on_segment(point, start, end)

    names_by_root: dict[int, dict[str, str]] = {}
    for point, net_name in net_points:
        for idx in range(len(segments)):
            if point_attaches(point, idx):
                names_by_root.setdefault(
                    find(idx), {}).setdefault(
                        net_name.casefold(), net_name)
    wire_net: dict[int, str] = {}
    for idx in range(len(segments)):
        names = names_by_root.get(find(idx), {})
        named = {key: val for key, val in names.items()
                 if not val.startswith("$")}
        chosen = named if named else names
        if len(chosen) == 1:
            wire_net[idx] = next(iter(chosen.values()))

    for component in components:
        for pin in component.pins:
            point = (component.x + pin.x, component.y + pin.y)
            nets = {wire_net[i]
                    for i in range(len(segments))
                    if i in wire_net
                    and point_attaches(point, i)}
            # 标号/电源点直接与引脚重合（无导线）同
            # check1 口径不算附着，不赋网。
            pin.net = next(iter(nets)) if len(nets) == 1 else None
    return components


def _load_schematic(path: str | Path,
                    stats: dict[str, int] | None = None
                    ) -> list[_SchematicComponent]:
    if Path(path).suffix.lower() == ".kicad_sch":
        return _load_kicad_sch_components(path, stats)
    # 文档作用域隔离（Round TO）：同 parentId/pin id/
    # component id 跨符号文档/原理图页复用时，ATTR、引脚
    # 模板、导线与网络标号只在同一文档内相连；此前全
    # 局键使后文档覆盖先文档、跨页同坐标误赋网络。
    attrs: dict[tuple[int, str], dict[str, object]] = {}
    pin_attrs: dict[tuple[int, str, str], dict[str, object]] = {}
    symbol_models: dict[str, dict[int, str]] = {}
    symbol_models_by_doc: dict[str, dict[int, str]] = {}
    current_doc_uuid: str | None = None
    current_scope = 0
    raw_components: list[tuple[int, str, str, float, float, dict]] = []
    raw_pins: list[
        tuple[int, str | None, str, str, float, float, dict]] = []
    segments: list[
        tuple[int, tuple[float, float], tuple[float, float]]] = []

    for rec in iter_records(path, stats):
        body = rec.body
        if rec.type == "DOCHEAD":
            current_scope += 1
            current_doc_uuid = _doc_uuid(body.get("uuid"), stats)
            continue
        if rec.type == "ATTR":
            key = _attr_key(body.get("key"), stats)
            parent = _attr_parent_id(body.get("parentId"), stats)
            if parent and key and body.get("value") is not None:
                attrs.setdefault((current_scope, parent), {})[key] = \
                    body["value"]
            if key == "Symbol" and body.get("partId") is not None:
                symbol_part = _schematic_part_id(
                    body.get("partId"), stats,
                    "malformed_check2_attr_symbol_part_id_inputs")
                value = _schematic_symbol_model(body.get("value"), stats)
                if value and symbol_part is not None:
                    # 同文档重复后写覆盖（既有口径）；跨
                    # 文档异值才构成变体冲突。
                    symbol_models.setdefault(
                        symbol_part, {})[current_scope] = value
                    if current_doc_uuid:
                        symbol_models_by_doc.setdefault(
                            current_doc_uuid, {})[
                                current_scope] = value
            if (key in (_PIN_NUMBER_KEY, _PIN_NAME_KEY) and parent is not None
                    and body.get("partId") is not None):
                pin_part = _schematic_part_id(
                    body.get("partId"), stats,
                    "malformed_check2_attr_pin_part_id_inputs")
                if pin_part is not None:
                    pin_attrs.setdefault(
                        (current_scope, pin_part, parent), {})[key] = \
                        body.get("value")
        elif rec.type == "PIN" and body:
            # 空 body 是删除墓碑（真实 fixture 有空 COMPONENT/ATTR），
            # 跳过不计数；非空 body 坐标畸形才计数披露（Round QU）。
            pin_x = _line_endpoint_coordinate(body.get("x"))
            pin_y = _line_endpoint_coordinate(body.get("y"))
            if pin_x is None or pin_y is None:
                if stats is not None:
                    stats["malformed_check2_pin_coordinate_inputs"] = \
                        stats.get(
                            "malformed_check2_pin_coordinate_inputs", 0) + 1
            else:
                pin_part = _schematic_part_id(
                    body.get("partId"), stats,
                    "malformed_check2_pin_part_id_inputs")
                if pin_part:
                    raw_pins.append((
                        current_scope,
                        current_doc_uuid,
                        _schematic_record_id(
                            rec.head.get("id"), stats,
                            "malformed_check2_pin_id_inputs"),
                        pin_part,
                        pin_x,
                        pin_y,
                        body,
                    ))
        elif rec.type == "COMPONENT" and body:
            # ATTR 与 COMPONENT 在文件中的先后不保证；实例化推迟到读完。
            comp_x = _line_endpoint_coordinate(body.get("x"))
            comp_y = _line_endpoint_coordinate(body.get("y"))
            if comp_x is None or comp_y is None:
                if stats is not None:
                    stats["malformed_check2_component_coordinate_inputs"] = \
                        stats.get(
                            "malformed_check2_component_coordinate_inputs",
                            0) + 1
            else:
                comp_part = _schematic_part_id(
                    body.get("partId"), stats,
                    "malformed_check2_component_part_id_inputs")
                if comp_part:
                    raw_components.append((
                        current_scope,
                        _schematic_record_id(
                            rec.head.get("id"), stats,
                            "malformed_check2_component_id_inputs"),
                        comp_part,
                        comp_x,
                        comp_y,
                        body))
        elif rec.type == "LINE":
            start_x = _line_endpoint_coordinate(body.get("startX"))
            start_y = _line_endpoint_coordinate(body.get("startY"))
            end_x = _line_endpoint_coordinate(body.get("endX"))
            end_y = _line_endpoint_coordinate(body.get("endY"))
            if (start_x is None or start_y is None
                    or end_x is None or end_y is None):
                if stats is not None:
                    stats["malformed_check2_line_endpoint_inputs"] = \
                        stats.get(
                            "malformed_check2_line_endpoint_inputs", 0) + 1
                continue
            start = (start_x, start_y)
            end = (end_x, end_y)
            if start != end:
                segments.append((current_scope, start, end))

    pins: list[tuple[int, str | None, _SchematicPin]] = []
    for scope, doc_uuid, pin_id, part_id, pin_x, pin_y, body \
            in raw_pins:
        values = pin_attrs.get((scope, part_id, pin_id))
        if values is None:
            values = attrs.get((scope, pin_id), {})
        rotation = _transform_angle(body.get("rotation", 0.0), stats)
        pins.append((scope, doc_uuid, _SchematicPin(
            pin_id=pin_id,
            part_id=part_id,
            number=_schematic_pin_number(values.get(_PIN_NUMBER_KEY),
                                         stats),
            name=_schematic_pin_name(values.get(_PIN_NAME_KEY),
                                     stats),
            x=pin_x,
            y=pin_y,
            rotation=rotation,
        )))

    # 模板按 (文档作用域, partId) 分组；同 partId 的
    # Power/Ground 等符号变体不再并集。组件 Symbol
    # 属性选定符号文档；无选定且多模板异值时冲突计数
    # 并用空模板，不猜（Round TO）。
    template_groups: dict[
        tuple[int, str], list[_SchematicPin]] = {}
    template_doc: dict[tuple[int, str], str | None] = {}
    for scope, doc_uuid, pin in pins:
        key = (scope, pin.part_id)
        template_groups.setdefault(key, []).append(pin)
        template_doc[key] = doc_uuid

    def template_signature(group: list[_SchematicPin]):
        return tuple(sorted(
            ((pin.number, pin.name, pin.x, pin.y, pin.rotation)
             for pin in group), key=repr))

    def select_template(part_id: str,
                        symbol_key: str | None,
                        disclose: bool = True
                        ) -> list[_SchematicPin]:
        groups = [
            group for (scope, part), group
            in template_groups.items()
            if part == part_id and (
                symbol_key is None
                or template_doc[(scope, part)] == symbol_key)]
        if symbol_key is not None and not groups:
            # Symbol 选定无匹配回退全部模板（Round TQ，
            # TO 交叉残留）：此前静默回退，选错符号与
            # 未选定不可区分；计数披露动态键。
            groups = [
                group for (scope, part), group
                in template_groups.items() if part == part_id]
            if groups and disclose and stats is not None:
                stats["symbol_template_fallbacks"] = \
                    stats.get("symbol_template_fallbacks", 0) + 1
        distinct: dict[tuple, list[_SchematicPin]] = {}
        for group in groups:
            distinct.setdefault(template_signature(group), group)
        if len(distinct) == 1:
            return next(iter(distinct.values()))
        if len(distinct) > 1 and disclose and stats is not None:
            stats["symbol_template_conflicts"] = \
                stats.get("symbol_template_conflicts", 0) + 1
        return []

    def select_model(part_id: str,
                     symbol_key: str | None,
                     disclose: bool = True) -> str:
        by_scope = symbol_models_by_doc.get(symbol_key, {}) \
            if symbol_key else {}
        if not by_scope:
            by_scope = symbol_models.get(part_id, {})
            if symbol_key and by_scope and disclose \
                    and stats is not None:
                stats["symbol_model_fallbacks"] = \
                    stats.get("symbol_model_fallbacks", 0) + 1
        candidates = set(by_scope.values())
        if len(candidates) == 1:
            return next(iter(candidates))
        if candidates and not disclose:
            # 无位号组件型号冲突任选（Round TQ，TO
            # 交叉残留）：不进逐器件对账仍任选一型，
            # 此前零披露；独立计数键不污染冲突口径。
            if stats is not None:
                stats["symbol_model_conflicts_undesignated"] = \
                    stats.get(
                        "symbol_model_conflicts_undesignated",
                        0) + 1
            return by_scope[max(by_scope)]
        if len(candidates) > 1 and disclose and stats is not None:
            stats["symbol_model_conflicts"] = \
                stats.get("symbol_model_conflicts", 0) + 1
        return _component_model(part_id)

    components: list[_SchematicComponent] = []
    for scope, component_id, part_id, comp_x, comp_y, body \
            in raw_components:
        a = attrs.get((scope, component_id), {})
        rotation = _transform_angle(body.get("rotation", 0.0), stats)
        symbol_key = _symbol_lookup_key(a.get("Symbol"), stats)
        designator = _schematic_designator(a.get("Designator"), stats)
        # 同一符号模板可被多个实例复用。网络是逐实例推导的，不能让各实例
        # 共用同一批可变 pin 对象，否则后一个实例的网络会覆盖前一个实例。
        # 无位号组件不进入逐器件对账，模板冲突不计数
        # （零案例口径不变）。
        instance_pins = [replace(pin) for pin in select_template(
            part_id, symbol_key, disclose=bool(designator))]
        components.append(_SchematicComponent(
            component_id=component_id,
            part_id=part_id,
            model=select_model(
                part_id, symbol_key, disclose=bool(designator)),
            designator=designator,
            x=comp_x,
            y=comp_y,
            rotation=rotation,
            mirror=_transform_mirror(body.get("isMirror", False), stats),
            pins=instance_pins,
            doc_scope=scope,
        ))

    net_points: list[tuple[_SchematicComponent, str]] = []
    for component in components:
        net_name = _schematic_global_net_name(
            attrs.get((component.doc_scope,
                       component.component_id), {}).get(
                           _NET_NAME_ATTR),
            stats)
        if net_name:
            net_points.append((component, net_name))

    # 网络沿导线连通分量传播（Round TP）：此前只认标号
    # 直接落上的线段，引脚落在相连的下一段上 pin.net
    # 静默为 None（链式导线/偏移端口/大小写变体三形态
    # 均漏赋网，下游 PIN_PAD_NET_MISMATCH 随之漏检）。
    # 标号连接点：纯标号实例取引脚模板点（与 check1
    # Round TN 同口径，偏移端口导线穿引脚点才算附着），
    # 无模板/带位号回退原点。分量内具名网唯一（casefold
    # 归一）才赋网；异名冲突不猜（check1 异名同岛另报），
    # $ 自动网名不参与冲突、具名优先。
    def label_points(component: _SchematicComponent):
        # 层次页端口（Round TR，与 check1 同口径）：
        # 纯标号取引脚模板点；带位号实例原点在导线上
        # 只取原点（器件引脚异网不被标号命名），原点
        # 未附着才取引脚模板点（层次符号引脚附着后备，
        # 此前 pin.net 静默 None、错配漏检）。
        pin_points = [_transform(
            pin.x, pin.y, component.rotation,
            component.mirror, component.x, component.y)
            for pin in component.pins]
        if not component.designator and pin_points:
            return pin_points
        origin = (component.x, component.y)
        if pin_points and not any(
                scope == component.doc_scope
                and point_on_segment(origin, start, end)
                for scope, start, end in segments):
            return pin_points
        return [origin]

    parent = list(range(len(segments)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (scope_i, start_i, end_i) in enumerate(segments):
        for j in range(i + 1, len(segments)):
            scope_j, start_j, end_j = segments[j]
            if scope_i != scope_j:
                continue
            if (max(start_i[0], end_i[0])
                    < min(start_j[0], end_j[0]) - 1e-6
                    or max(start_j[0], end_j[0])
                    < min(start_i[0], end_i[0]) - 1e-6
                    or max(start_i[1], end_i[1])
                    < min(start_j[1], end_j[1]) - 1e-6
                    or max(start_j[1], end_j[1])
                    < min(start_i[1], end_i[1]) - 1e-6):
                continue
            if segments_touch(start_i, end_i, start_j, end_j):
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri

    names_by_root: dict[int, dict[str, str]] = {}
    for component, net_name in net_points:
        for point in label_points(component):
            for idx, (scope, start, end) in enumerate(segments):
                if scope == component.doc_scope \
                        and point_on_segment(point, start, end):
                    names_by_root.setdefault(
                        find(idx), {}).setdefault(
                            net_name.casefold(), net_name)
    wire_net: dict[int, str] = {}
    for idx in range(len(segments)):
        names = names_by_root.get(find(idx), {})
        named = {key: value for key, value in names.items()
                 if not value.startswith("$")}
        chosen = named if named else names
        if len(chosen) == 1:
            wire_net[idx] = next(iter(chosen.values()))

    for component in components:
        for pin in component.pins:
            point = _transform(pin.x, pin.y, component.rotation, component.mirror,
                               component.x, component.y)
            attached = [i for i, (scope, start, end)
                        in enumerate(segments)
                        if scope == component.doc_scope
                        and point_on_segment(point, start, end)]
            nets = {wire_net[i] for i in attached if i in wire_net}
            pin.net = next(iter(nets)) if len(nets) == 1 else None

    return components


def _device_name_model_text(value: object,
                            stats: dict[str, int] | None = None
                            ) -> str | None:
    """``DeviceName`` 容器内 ``name`` 值的严格判定（Round QL 内部辅助）。"""
    if value is None:
        return None
    if isinstance(value, str):
        return _as_text(value)
    if stats is not None:
        stats["malformed_check2_device_name_inputs"] = \
            stats.get("malformed_check2_device_name_inputs", 0) + 1
    return None


def _model_from_device_name(value: object,
                            stats: dict[str, int] | None = None
                            ) -> str | None:
    """PCB ``DeviceName`` 属性值的严格判定（Round QL）。

    ``_load_pcb_components`` 在逐个构造 PCB COMPONENT（``components``
    字典按 id 去重后）时读本站一次：值取自
    ``body_attrs.get("DeviceName", attrs[component_id].get("DeviceName"))``
    （``body_attrs`` 键在场即优先，值为 ``None``/``""``/纯空白也
    遮蔽 ``attrs`` 回退），成为 PCB 元件型号身份，供参照表查找
    在原理图型号未命中时兜底。合法形态逐字保留（除既有 strip）：
    纯字符串去首尾空白、空串/纯空白 -> ``None``；JSON 对象字符串
    （``text`` 以 ``"{"`` 开头且 ``json.loads`` 为 dict）取内部
    ``"name"``；顶层 dict 取 ``"name"``（夹具实测导出形态为
    ``{"name":"...",...}`` 的 JSON 字符串）。容器内合法字符串
    去首尾空白，缺失/``None``/``""``/纯空白同为未设不计数；
    容器内非字符串畸形（含 bool、数字、列表、dict）不猜型号，
    计一次（``malformed_check2_device_name_inputs``，动态键非零
    才出现）并回退 ``None``，不再经 ``_as_text`` 向下一层强制
    转换。顶层在场但非字符串非 dict 的畸形（数字、列表、bool
    等，含此前被静默吞掉的 ``True``/``False``）同样计一次并回退
    ``None``，不猜型号。此前非字符串经 ``_as_text``/``str()``
    变字面型号（``123`` -> ``"123"``、``["X"]`` -> ``"['X']"``、
    ``0`` -> ``"0"``、``[]`` -> ``"[]"``），dict/JSON 的畸形
    ``name`` 也被强制一层（``{"name":123}`` -> ``"123"``），
    伪造型号身份参与参照查找/输出。以 ``"{"`` 开头但 JSON 解析
    失败/非 dict 的字符串按普通字符串原样返回。计数单位是被
    构造的 PCB COMPONENT 一次读值（同一组件 id 后写覆盖先写
    记录，只构造最终记录一次；ATTR 摄入阶段后写覆盖同理只判
    最终值；孤儿 ``attrs[component_id]`` 无 COMPONENT 构造不读
    不计数）；同一畸形内层 ``name`` 与外层共用一个计数、每
    组件至多计一次。dismantled 后 PCB 侧型号为 ``None``，
    参照查找只走原理图型号（未命中即 ``NO_REFERENCE``）。
    """
    if value is None:
        return None
    if isinstance(value, dict):
        return _device_name_model_text(value.get("name"), stats)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
            except (json.JSONDecodeError, TypeError):
                parsed = None
            if isinstance(parsed, dict):
                return _device_name_model_text(parsed.get("name"), stats)
        return text
    if stats is not None:
        stats["malformed_check2_device_name_inputs"] = \
            stats.get("malformed_check2_device_name_inputs", 0) + 1
    return None


def _load_kicad_pcb_components(
        path: str | Path,
        stats: dict[str, int] | None = None
        ) -> list[_PcbComponent]:
    """KiCad 源板 PCB 侧建模（Round UU）。

    check2 PCB 侧此前对 .kicad_pcb 落入 .epcb2
    记录解析：器件静默为零、matched=0、只带
    malformed_record_lines 披露（合成证明：事故
    板 U1/C1/J1 全不可见）。现走 kicad 直解建
    同一 _PcbComponent：逐 footprint 一器件
    （无焊盘/无位号亦入账，位号缺失不猜、进
    unmatched），焊盘按 footprint_index 归属
    实例（同位号多实例不并组，重复位号走既有
    DUPLICATE_DESIGNATOR），焊盘号为 pad id
    （空号回退 None，同 _pad_num 口径），网络
    为 pad net，型号为 footprint value（封装名
    不冒充）。坐标 mm（pad.at 为板面中心，同
    check3/check4 KiCad 口径），local 为板面偏移
    反旋转/反镜像后的 footprint 局部坐标（Round
    UV，UU 交叉残留：此前 local 为未反旋转的
    板面偏移，旋转封装 local_center 与 LCEDA
    模板坐标口径分裂；center 仍为板面中心）。
    board 畸形/冲突披露计数回填 stats（Round
    UV）：此前 KiCad 路径 board 计数（zone 未知
    /位号冲突等）不入 check2 coverage，畸形板
    对账零信号；现按 summarize_board 动态键
    非零回填，与 cli check3 同口径。
    """
    from .kicad import ZONE_DISCLOSURE_KEYS, \
        parse_kicad_pcb, summarize_board

    board = parse_kicad_pcb(path)
    if stats is not None:
        summary = summarize_board(board)
        for key in ZONE_DISCLOSURE_KEYS:
            if key in summary:
                stats[key] = stats.get(key, 0) + summary[key]
    pads_by_footprint: dict[int, dict[str, _PcbPad]] = {}
    for sequence, pad in enumerate(board.pads):
        index = pad.footprint_index
        if not 0 <= index < len(board.footprints):
            continue
        fp = board.footprints[index]
        pad_key = f"kicad:{index}:{sequence}"
        # local 反变换（Round UV）：板面偏移先反
        # 旋转 footprint 角、再反镜像（B.Cu y 翻
        # 转，与 to_check3_elements transform 逆
        # 序），得 footprint 局部坐标。
        dx, dy = pad.at.x - fp.at.x, pad.at.y - fp.at.y
        if fp.angle:
            rad = math.radians(fp.angle)
            cos_r, sin_r = math.cos(rad), math.sin(rad)
            dx, dy = (dx * cos_r + dy * sin_r,
                      -dx * sin_r + dy * cos_r)
        if fp.mirrored:
            dy = -dy
        pads_by_footprint.setdefault(index, {})[pad_key] = _PcbPad(
            pad_id=pad_key,
            number=_as_text(pad.id),
            net=_as_text(pad.net) if pad.net else None,
            local_x=dx,
            local_y=dy,
            center=(pad.at.x, pad.at.y),
        )
    return [
        _PcbComponent(
            component_id=f"kicad:{index}",
            designator=fp.reference,
            model=fp.value,
            x=fp.at.x,
            y=fp.at.y,
            angle=fp.angle,
            mirror=fp.mirrored,
            pads=pads_by_footprint.get(index, {}),
            footprint=fp.name.strip() or None,
        )
        for index, fp in enumerate(board.footprints)
    ]


def _load_pcb_components(path: str | Path,
                         stats: dict[str, int] | None = None
                         ) -> list[_PcbComponent]:
    if Path(path).suffix.lower() == ".kicad_pcb":
        return _load_kicad_pcb_components(path, stats)
    attrs: dict[str, dict[str, object]] = {}
    components: dict[str, dict] = {}
    pad_defs: dict[str, dict] = {}
    pad_links: dict[str, tuple[str, str, str]] = {}

    for rec in iter_records(path, stats):
        body = rec.body
        if rec.type == "DOCHEAD":
            # PCB 加载器不消费 uuid（无分桶/join，Round PZ
            # 删死存储）：不读不计数，畸形 uuid 在此无后果。
            continue
        if rec.type == "ATTR":
            # key 先于 parent/value 门读取：假值畸形（0/False/[]）
            # 也逐条计数（Round PS），与原理图侧同口径。
            key = _attr_key(body.get("key"), stats,
                            "malformed_check2_pcb_attr_key_inputs")
            # parentId 与 key 同式先于 value 门读取：假值
            # 畸形（0/False/[]）也逐条计数（Round QD），
            # 与原理图侧同口径、计数按侧拆分。
            parent = _attr_parent_id(
                body.get("parentId"), stats,
                "malformed_check2_pcb_attr_parent_id_inputs")
            if parent and key and body.get("value") is not None:
                attrs.setdefault(parent, {})[key] = body["value"]
        elif rec.type == "COMPONENT":
            component_id = _pcb_record_id(
                rec.head.get("id"), body.get("id"), stats,
                "malformed_check2_pcb_component_id_inputs")
            if component_id:
                components[component_id] = body
        elif rec.type == "PAD":
            pad_id = _pcb_record_id(
                rec.head.get("id"), body.get("id"), stats,
                "malformed_check2_pcb_pad_id_inputs")
            if not pad_id:
                continue
            if not body:
                # 空 body 是删除墓碑（Round QU 教训）：删去先前
                # 同 id 定义、跳过不计数，不再以默认 0,0 构造。
                pad_defs.pop(pad_id, None)
                continue
            # centerX/centerY 严格有限判定（Round QV，复用 QS
            # helper）：缺失/None/bool/容器/非数字串/NaN/inf/
            # 溢出大整数整条跳过并逐记录计数一次，不再默认
            # 0.0、静默 skip 或 OverflowError 崩溃。
            center_x = _line_endpoint_coordinate(body.get("centerX"))
            center_y = _line_endpoint_coordinate(body.get("centerY"))
            if center_x is None or center_y is None:
                if stats is not None:
                    stats["malformed_check2_pad_coordinate_inputs"] = \
                        stats.get(
                            "malformed_check2_pad_coordinate_inputs",
                            0) + 1
                continue
            pad_defs[pad_id] = {
                "center_x": center_x,
                "center_y": center_y,
                "number": _pad_num(body.get("num"), stats),
                "net": _pcb_pad_net_name(body.get("netName"), stats),
            }
        elif rec.type == "PAD_NET":
            raw_id = rec.head.get("id")
            if not isinstance(raw_id, str) or not raw_id.startswith("["):
                continue
            try:
                link_parts = json.loads(raw_id)
            except (json.JSONDecodeError, ValueError):
                continue
            if (isinstance(link_parts, list) and len(link_parts) >= 4):
                pad_id = _pcb_padnet_link_pad_id(link_parts[3], stats)
                if not pad_id.strip():
                    continue
                pad_links[pad_id] = (
                    _pcb_padnet_link_component_id(link_parts[1], stats),
                    _pcb_padnet_link_number(link_parts[2], stats),
                    _pcb_padnet_pad_net(body.get("padNet"), stats),
                )

    result: list[_PcbComponent] = []
    for component_id, body in components.items():
        if not body:
            # 空 body 是删除墓碑（Round QU 教训）：跳过不计数，
            # 不再以默认 0,0 构造组件。
            continue
        # x/y 严格有限判定（Round QV，复用 QS helper）：先于
        # angle/mirror/designator/model 读取判定，畸形整条
        # 跳过并逐构造计数一次，不再默认 0.0 或 float()
        # 崩溃/静默接受 bool/NaN/inf。
        x = _line_endpoint_coordinate(body.get("x"))
        y = _line_endpoint_coordinate(body.get("y"))
        if x is None or y is None:
            if stats is not None:
                stats["malformed_check2_pcb_component_coordinate_inputs"] = \
                    stats.get(
                        "malformed_check2_pcb_component_coordinate_inputs",
                        0) + 1
            continue
        a = attrs.get(component_id, {})
        body_attrs = body.get("attrs", {})
        if not isinstance(body_attrs, dict):
            body_attrs = {}
        device_name = body_attrs.get("DeviceName", a.get("DeviceName"))
        angle = _transform_angle(
            body.get("angle", body.get("rotation", 0.0)), stats)
        mirror = _transform_mirror(
            body.get("isMirror", body.get("mirror", False)), stats)
        rad = math.radians(angle)

        pads: dict[str, _PcbPad] = {}
        for pad_id, pad in pad_defs.items():
            link = pad_links.get(pad_id)
            if link is None or link[0] != component_id:
                continue
            net = (link[2] if link else None) or pad["net"] or None
            local_x = -pad["center_x"] if mirror else pad["center_x"]
            local_y = pad["center_y"]
            center = (
                x + local_x * math.cos(rad) - local_y * math.sin(rad),
                y + local_x * math.sin(rad) + local_y * math.cos(rad),
            )
            pads[pad_id] = _PcbPad(
                pad_id=pad_id,
                number=pad["number"],
                net=net,
                local_x=pad["center_x"],
                local_y=pad["center_y"],
                center=center,
            )

        result.append(_PcbComponent(
            component_id=component_id,
            designator=_pcb_designator(a.get("Designator"), stats),
            model=_model_from_device_name(device_name, stats),
            x=x,
            y=y,
            angle=angle,
            mirror=mirror,
            pads=pads,
        ))
    return result


def _reference_from_row(row: Mapping,
                        stats: dict[str, int] | None = None
                        ) -> _Reference | None:
    model = _as_text(row.get("model"))
    pins = row.get("pins")
    if not model or not isinstance(pins, dict):
        return None
    clean_pins: dict[str, str] = {}
    for number, function in pins.items():
        number_text = _as_text(number)
        function_text = _as_text(function)
        if not number_text or not function_text:
            if stats is not None:
                stats["reference_pins_dropped"] += 1
            continue
        if number_text in clean_pins and stats is not None:
            # 归一后编号重复（如 "1" 与 " 1 "）：后写覆盖，但计数披露。
            stats["reference_pins_dropped"] += 1
        clean_pins[number_text] = function_text
    if not clean_pins:
        return None

    roles = row.get("polarity_roles", {})
    clean_roles: dict[str, str] = {}
    if isinstance(roles, dict):
        for name, role in roles.items():
            name_text = _as_text(name)
            role_text = _as_text(role)
            if name_text and role_text:
                clean_roles[name_text] = role_text.casefold()

    return _Reference(
        model=model,
        pins=clean_pins,
        # 只认 JSON 布尔 true；"false" 字符串 truthy 曾误启用对称/极性判定。
        symmetric=row.get("symmetric") is True,
        polarity_sensitive=row.get("polarity_sensitive") is True,
        polarity_roles=clean_roles,
        lcsc_number=_as_text(row.get("lcsc_number")),
        source=str(row.get("source") or ""),
    )


def _load_references(path: str | Path = DEFAULT_REFERENCE_PATH,
                     stats: dict[str, int] | None = None
                     ) -> list[_Reference]:
    # 参照表本身畸形降级口径（Round TH）：UTF-8 BOM/UTF-16 BOM
    # 正常解码；重复 JSON 键后写为准但计数披露（此前 "parts"/
    # 引脚号重复键静默覆盖）；NaN/Infinity 常量、语法错误、超深
    # 嵌套、超长整数统一 ValueError 带路径，不裸抛解码/递归异常。
    data = Path(path).read_bytes()
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = data.decode("utf-16")
        else:
            text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: 参照表不是 UTF-8/UTF-16 文本") from exc

    def _pairs(pairs: list[tuple[str, object]]) -> dict:
        obj: dict[str, object] = {}
        for key, value in pairs:
            if key in obj and stats is not None:
                stats["reference_duplicate_keys"] = \
                    stats.get("reference_duplicate_keys", 0) + 1
            obj[key] = value
        return obj

    def _constant(name: str) -> object:
        raise ValueError(f"{path}: 参照表含非有限常量 {name}")

    try:
        raw = json.loads(text, object_pairs_hook=_pairs,
                         parse_constant=_constant)
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(path) in str(exc):
            raise
        raise ValueError(f"{path}: 参照表 JSON 畸形：{exc}") from exc
    rows = raw.get("parts") if isinstance(raw, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f"{path}: 参照表必须是带 'parts' 数组的 JSON")
    references = []
    for row in rows:
        if not isinstance(row, dict):
            if stats is not None:
                stats["reference_rows_rejected"] += 1
            continue
        reference = _reference_from_row(row, stats)
        if reference is None:
            if stats is not None:
                stats["reference_rows_rejected"] += 1
        else:
            references.append(reference)
    return references


def _reference_map(references: Sequence[_Reference]) -> dict[str, _Reference]:
    return {reference.model: reference for reference in references}


def _role_for_name(name: str | None, roles: Mapping[str, str]) -> str | None:
    if not name:
        return None
    key = name.strip()
    if key in roles:
        return roles[key]
    target = key.casefold()
    for candidate, role in roles.items():
        if candidate.strip().casefold() == target:
            return role
    return None


def _pin_by_number(pins: Sequence[_SchematicPin]) -> dict[str, _SchematicPin]:
    return {pin.number: pin for pin in pins if pin.number}


def _pads_by_number(pads: Mapping[str, _PcbPad]) -> dict[str, _PcbPad]:
    return {pad.number: pad for pad in pads.values() if pad.number}


def _detect_errors(sym: _SchematicComponent, pcb: _PcbComponent,
                   reference: _Reference | None,
                   findings: list[Finding]) -> None:
    pins = _pin_by_number(sym.pins)
    pads = _pads_by_number(pcb.pads)
    label = sym.designator or pcb.designator or sym.component_id

    # 同号引脚/焊盘此前在 _pin_by_number/_pads_by_number 里
    # 静默后写覆盖：两支同号引脚（异名/异网）对一支焊盘时
    # 编号集合仍相等、零 finding（Round TJ 合成证明）。重复
    # 本身即映射歧义，显式报告；后续判定仍用后写条目，但
    # 不再静默。
    for kind, numbers, side in (
            ("DUPLICATE_PIN_NUMBER",
             [pin.number for pin in sym.pins if pin.number], "符号引脚"),
            ("DUPLICATE_PAD_NUMBER",
             [pad.number for pad in pcb.pads.values() if pad.number],
             "焊盘")):
        counts: dict[str, int] = {}
        for number in numbers:
            counts[number] = counts.get(number, 0) + 1
        duplicates = {number: count for number, count in
                      sorted(counts.items()) if count > 1}
        if duplicates:
            findings.append(Finding(
                kind,
                f"器件 {label}：{side}编号重复 {duplicates}，"
                "同号条目无法唯一映射",
                detail={
                    "designator": sym.designator,
                    "duplicate_numbers": duplicates,
                },
            ))

    # 原理图引脚网络（标号线段推导）与 PCB 焊盘网络此前从不
    # 对账：两端网络互换（pin1=GND/pad1=VCC、pin2=VCC/
    # pad2=GND）零 finding（Round TJ 合成证明），只在 summary
    # 并排展示。两侧都已知且不一致（casefold 口径同位号
    # 配对）即报告；任一侧未知不猜。参照表标为对称的器件
    # （电阻类）编号对调电气等价、视为不可检（既有裁决，
    # 同功能名对照），跳过本判定不制造假阳性。
    # 对称器件只豁免编号置换，不豁免任意网错配（Round TM）：
    # 此前 symmetric 时整段 break，pin 网 {VCC,GND} 对 pad 网
    # {SIGA,SIGB} 这类非置换错配零 finding。现两侧已知网名
    # 多重集（casefold）不一致时报一条汇总 mismatch；任一侧
    # 未知不猜，置换形态多重集相等零 finding 不变。
    if reference is not None and reference.symmetric:
        common = sorted(set(pins) & set(pads))
        pin_nets = [_as_text(pins[number].net) for number in common]
        pad_nets = [_as_text(pads[number].net) for number in common]
        if (common and all(pin_nets) and all(pad_nets)
                and sorted(net.casefold() for net in pin_nets)
                != sorted(net.casefold() for net in pad_nets)):
            auto_net = any(net.startswith("$")
                           for net in pin_nets + pad_nets)
            findings.append(Finding(
                "PIN_PAD_NET_MISMATCH",
                f"器件 {label}：对称器件原理图网络 {pin_nets} 与焊盘"
                f"网络 {pad_nets} 不是编号置换关系",
                severity="info" if auto_net else "error",
                detail={
                    "designator": sym.designator,
                    "numbers": common,
                    "schematic_nets": pin_nets,
                    "pcb_nets": pad_nets,
                    "symmetric": True,
                    **({"auto_net_name": True} if auto_net else {}),
                },
            ))
    for number in sorted(set(pins) & set(pads)):
        if reference is not None and reference.symmetric:
            break
        pin_net = _as_text(pins[number].net)
        pad_net = _as_text(pads[number].net)
        if (pin_net and pad_net
                and pin_net.casefold() != pad_net.casefold()):
            # $ 前缀为 EDA 自动网名（$1N1 等）：同一未标号
            # 网络在原理图/PCB 两侧自动编号可不同，名异不
            # 证明接错（Round TK，TJ 交叉残留）。任一侧为
            # 自动名时降级 info 并在 detail 披露，不静默
            # 丢弃也不按 error 假报；两侧具名仍 error。
            auto_net = pin_net.startswith("$") \
                or pad_net.startswith("$")
            findings.append(Finding(
                "PIN_PAD_NET_MISMATCH",
                f"器件 {label}：引脚 {number} 原理图网络 {pin_net!r} "
                f"与焊盘网络 {pad_net!r} 不一致",
                severity="info" if auto_net else "error",
                net=pad_net,
                detail={
                    "designator": sym.designator,
                    "number": number,
                    "schematic_net": pin_net,
                    "pcb_net": pad_net,
                    **({"auto_net_name": True} if auto_net else {}),
                },
            ))

    if set(pins) != set(pads):
        only_pins = sorted(set(pins) - set(pads))
        only_pads = sorted(set(pads) - set(pins))
        findings.append(Finding(
            "PIN_PAD_NUMBER_MISMATCH",
            f"器件 {label}：符号引脚编号 {sorted(pins)} 与焊盘编号 "
            f"{sorted(pads)} 不一致；仅符号={only_pins}，仅焊盘={only_pads}",
            detail={
                "designator": sym.designator,
                "symbol_pins": sorted(pins),
                "pad_numbers": sorted(pads),
                "symbol_only": only_pins,
                "pad_only": only_pads,
            },
        ))

    # 两焊脚器件的两个焊盘落在同一网络时，器件被完全旁路（两端短接）；
    # 这是网络映射本身的偏差，与器件是否对称、是否有功能名都无关。
    common_nets = {
        number: _as_text(pads[number].net)
        for number in sorted(set(pins) & set(pads))
    }
    network_values = [net for net in common_nets.values() if net]
    # 大小写变体（GND/gnd）与 mismatch 的 casefold 口径一致
    # （Round TM）：此前精确相等才报 collapse，变体同网旁路
    # 漏报。_as_text 已 strip。
    if (len(common_nets) == 2 and len(network_values) == 2
            and network_values[0].casefold()
            == network_values[1].casefold()):
        findings.append(Finding(
            "PIN_NET_COLLAPSE",
            f"器件 {label}：焊盘 {sorted(common_nets)} 同接同一网络 "
            f"{network_values[0]!r}，两端被旁路",
            net=network_values[0],
            detail={
                "designator": sym.designator,
                "numbers": sorted(common_nets),
                "net": network_values[0],
            },
        ))

    # 对称器件功能名同理只豁免置换（Round TM）：符号名多重集
    # 与参照名多重集（casefold）不一致（如两脚同名 "1" 对参照
    # {1,2}）此前整段跳过零 finding，现报一条汇总 mismatch；
    # 任一侧缺名不猜。
    if reference is not None and reference.symmetric:
        common_numbers = sorted(set(pins) & set(pads)
                                & set(reference.pins))
        symbol_names = [_as_text(pins[number].name)
                        for number in common_numbers]
        reference_names = [_as_text(reference.pins.get(number))
                           for number in common_numbers]
        if (common_numbers and all(symbol_names)
                and all(reference_names)
                and sorted(name.casefold() for name in symbol_names)
                != sorted(name.casefold()
                          for name in reference_names)):
            findings.append(Finding(
                "PIN_FUNCTION_MISMATCH",
                f"器件 {label}：对称器件符号功能 {symbol_names} 与"
                f"参考定义 {reference_names} 不是编号置换关系",
                detail={
                    "designator": sym.designator,
                    "numbers": common_numbers,
                    "symbol_names": symbol_names,
                    "reference_names": reference_names,
                    "symmetric": True,
                },
            ))

    # 功能名对照只适用于非对称器件。电阻这类对称两端把引脚号对调视为不可检，
    # 不是错误；不能在这里制造一个假阳性。
    if reference is not None and not reference.symmetric:
        common_numbers = set(pins) & set(pads) & set(reference.pins)
        for number in sorted(common_numbers):
            symbol_name = _as_text(pins[number].name)
            expected = _as_text(reference.pins.get(number))
            if (symbol_name and expected
                    and symbol_name.casefold() != expected.casefold()):
                findings.append(Finding(
                    "PIN_FUNCTION_MISMATCH",
                    f"器件 {label}：焊盘 {number} 的符号功能 {symbol_name!r} "
                    f"与参考定义 {expected!r} 不一致",
                    net=pads[number].net,
                    detail={
                        "designator": sym.designator,
                        "number": number,
                        "symbol_name": symbol_name,
                        "reference": expected,
                    },
                ))

    # 极性只在参考表明确标为极性器件、且网络落在明确电源/地类时报告；
    # 判据覆盖不到的网络（例如 $1N1）不猜。参照同时标 symmetric
    # 与 polarity_sensitive 是角色冲突（Round TM）：对称意味着
    # 对调等价、极性判定无从落脚，此前仍按编号报两条 suspect；
    # 现对称优先跳过极性判定，不制造假阳性。
    if (reference is not None and reference.polarity_sensitive
            and not reference.symmetric):
        for number in sorted(set(pins) & set(pads)):
            pad = pads[number]
            symbol_name = _as_text(pins[number].name)
            expected = _as_text(reference.pins.get(number))
            role = _role_for_name(symbol_name, reference.polarity_roles)
            if role is None:
                role = _role_for_name(expected, reference.polarity_roles)
            net_class = _network_class(pad.net)
            if role == "anode" and net_class == "ground":
                findings.append(Finding(
                    "POLARITY_NET_SUSPECT",
                    f"极性器件 {label}：阳极引脚 {number} 接到 GND 类网络 "
                    f"{pad.net!r}",
                    net=pad.net,
                    detail={
                        "designator": sym.designator,
                        "number": number,
                        "function": symbol_name or expected or "",
                        "net": pad.net,
                        "reason": "anode_on_ground_like_net",
                    },
                ))
            elif role == "cathode" and net_class == "supply":
                findings.append(Finding(
                    "POLARITY_NET_SUSPECT",
                    f"极性器件 {label}：阴极引脚 {number} 接到 VCC 类网络 "
                    f"{pad.net!r}",
                    net=pad.net,
                    detail={
                        "designator": sym.designator,
                        "number": number,
                        "function": symbol_name or expected or "",
                        "net": pad.net,
                        "reason": "cathode_on_supply_like_net",
                    },
                ))


def _footprint_names_match(schematic: str, pcb: str) -> bool:
    """封装名对账口径（Round VK）：去首尾空白后
    精确比较（大小写敏感，KiCad 库名/封装名均
    大小写敏感）；一侧无 ``Lib:`` 前缀时只比
    封装名段（原理图常只写名、PCB 带库前缀，
    反之亦然），两侧都有前缀时全名比较（同名
    异库是不同封装，不放行）。"""
    left, right = schematic.strip(), pcb.strip()
    if ":" in left and ":" in right:
        return left == right
    return left.rsplit(":", 1)[-1] == right.rsplit(":", 1)[-1]


def _footprint_filter_matches(filters: str,
                              footprint: str) -> bool:
    """ki_fp_filters 匹配口径（Round VN）：空白
    分隔的通配模式逐个试，模式对封装全名或
    ``Lib:`` 后名段任一命中即通过（KiCad 过滤
    器按封装名匹配、模式可带库前缀）；大小写
    不敏感（同 CvPcb 通配口径）。空模式表不
    调用本函数（无声明不猜）。"""
    import fnmatch
    name = footprint.strip()
    segment = name.rsplit(":", 1)[-1]
    for pattern in filters.split():
        folded = pattern.casefold()
        if fnmatch.fnmatchcase(name.casefold(), folded) \
                or fnmatch.fnmatchcase(
                    segment.casefold(), folded):
            return True
    return False


def _component_summary(sym: _SchematicComponent, pcb: _PcbComponent,
                       reference: _Reference | None) -> dict:
    summary = {
        "designator": sym.designator,
        "model": sym.model or pcb.model,
        "schematic_model": sym.model,
        "pcb_model": pcb.model,
        "schematic_part_id": sym.part_id,
        "pcb_component_id": pcb.component_id,
        "reference_model": reference.model if reference else None,
        "symbol_pins": [
            {
                "number": pin.number,
                "name": pin.name,
                "net": pin.net,
                "position": _transform(pin.x, pin.y, sym.rotation,
                                      sym.mirror, sym.x, sym.y),
            }
            for pin in sym.pins
        ],
        "pcb_pads": [
            {
                "number": pad.number,
                "net": pad.net,
                "local_center": [round(pad.local_x, 6), round(pad.local_y, 6)],
                "center": ([round(pad.center[0], 6), round(pad.center[1], 6)]
                           if pad.center is not None else None),
            }
            for pad in pcb.pads.values()
        ],
    }
    # Footprint/Datasheet 动态披露（Round VK）：
    # 任一侧在场才入摘要，LCEDA 零案例不变。
    if sym.footprint or pcb.footprint:
        summary["schematic_footprint"] = sym.footprint
        summary["pcb_footprint"] = pcb.footprint
    if sym.datasheet:
        summary["datasheet"] = sym.datasheet
    if sym.description:
        summary["description"] = sym.description
    if sym.ki_keywords:
        summary["ki_keywords"] = sym.ki_keywords
    if sym.ki_fp_filters:
        summary["ki_fp_filters"] = sym.ki_fp_filters
    if sym.ki_locked:
        summary["ki_locked"] = True
    if sym.ki_description:
        summary["ki_description"] = sym.ki_description
    # 符号标志动态披露（Round VP）：非默认值
    # 才入摘要，默认形态零案例不变。
    if not sym.in_bom:
        summary["in_bom"] = False
    if not sym.on_board:
        summary["on_board"] = False
    if sym.exclude_from_sim:
        summary["exclude_from_sim"] = True
    if sym.dnp:
        summary["dnp"] = True
    return summary


def check_pin_mapping(schematic_path: str | Path, pcb_path: str | Path,
                      references: Sequence[Mapping] | None = None,
                      reference_path: str | Path = DEFAULT_REFERENCE_PATH
                      ) -> dict:
    """执行检查②；返回 JSON 可序列化的对账报告。

    ``references`` 可选。传入显式列表时按该列表比较（测试用例可构造空表），
    否则从 ``reference_path``（默认 ``pin_refs.json``）加载。
    """
    # 畸形/缺失参照形态只计数披露（非零才进 coverage），不猜引脚功能。
    reference_stats = {
        "reference_rows_rejected": 0,
        "reference_pins_dropped": 0,
        "reference_duplicate_keys": 0,
        "duplicate_reference_models": 0,
        "casefold_reference_model_conflicts": 0,
        "reference_pins_unmatched": 0,
        "symbol_pins_without_reference": 0,
    }
    if references is None:
        source_refs = _load_references(reference_path, reference_stats)
        reference_file = str(Path(reference_path))
    else:
        source_refs = []
        for row in references:
            if not isinstance(row, dict):
                reference_stats["reference_rows_rejected"] += 1
                continue
            reference = _reference_from_row(row, reference_stats)
            if reference is None:
                reference_stats["reference_rows_rejected"] += 1
            else:
                source_refs.append(reference)
        reference_file = None

    # 畸形输入（rotation/angle/isMirror/PAD num/两侧 ATTR
    # key、parentId 与 Designator/Global Net Name/原理图
    # DOCHEAD uuid 与 Symbol 查表/型号/Pin Number/Name/
    # PCB COMPONENT/PAD id 与 DeviceName）只计数披露、不猜：
    # 非零才进 coverage 动态键，基线逐字节不变。PAD num、
    # ATTR key/parentId、DOCHEAD uuid、Symbol 查表、
    # Designator、PCB id 与 DeviceName 键分别由 _pad_num/
    # _attr_key/_attr_parent_id/_doc_uuid/_symbol_lookup_key/
    # _schematic_designator/_pcb_designator/_pcb_record_id/
    # _schematic_global_net_name/_schematic_symbol_model/
    # _schematic_pin_number/_schematic_pin_name/
    # _model_from_device_name
    # 懒创建，零畸形时不出现；两侧文件各加载一次，ATTR
    # key、parentId 与 Designator 计数均按侧拆分（原理图/
    # PCB 各一键），同一文件作两参数时两侧各计一次、
    # 单键内不双计；Global Net Name、DOCHEAD uuid、
    # Symbol 查表/型号与 Pin Number/Name 只原理图侧消费，
    # PCB COMPONENT/PAD id 与 DeviceName 只 PCB 加载器消费，
    # 同一文件作两参数各只计一次。
    input_stats = {
        "malformed_rotation_inputs": 0,
        "malformed_mirror_inputs": 0,
    }
    symbol_components = _load_schematic(schematic_path, input_stats)
    pcb_components = _load_pcb_components(pcb_path, input_stats)
    references_by_model = _reference_map(source_refs)
    reference_stats["duplicate_reference_models"] = (
        len(source_refs) - len(references_by_model))
    # 参照查找 casefold 统一（Round TK，TJ 交叉残留）：
    # 位号配对与型号比较已 casefold，参照表查找却精确匹配，
    # 型号大小写变体（kt-0603r）查不到参照、MODEL_MISMATCH
    # 与功能判定整组静默失效。精确命中优先，casefold 兜底。
    # casefold 冲突披露（Round TL，TK 交叉残留）：参照表同时
    # 有 KT-0603R 与 kt-0603r 时 fold 字典此前静默后写胜，
    # 大小写变体型号任意命中其一。现冲突计数披露，冲突组
    # fold 查找不猜（返回 None 走 NO_REFERENCE），精确命中
    # 不受影响。计数语义（Round TM 文档化）：
    # casefold_reference_model_conflicts 按"每冲突组超出
    # 首个的不同型号数"计——同 fold 三型号计 2、两组各两
    # 型号计 2；完全同名重复行先经 _reference_map 去重、
    # 计 duplicate_reference_models，不进本计数；计数与
    # 实际查没查到该组无关，参照表载入即全表统计，非零
    # 才进 coverage。
    references_by_model_fold: dict[str, _Reference | None] = {}
    for model, reference in references_by_model.items():
        fold = model.casefold()
        if fold in references_by_model_fold:
            references_by_model_fold[fold] = None
            reference_stats["casefold_reference_model_conflicts"] += 1
        else:
            references_by_model_fold[fold] = reference

    def _lookup_reference(model: str | None) -> _Reference | None:
        if not model:
            return None
        return references_by_model.get(model) or \
            references_by_model_fold.get(model.casefold())

    symbol_by_designator: dict[str, list[_SchematicComponent]] = {}
    pcb_by_designator: dict[str, list[_PcbComponent]] = {}
    for entry in symbol_components:
        if entry.designator:
            symbol_by_designator.setdefault(entry.designator.casefold(),
                                            []).append(entry)
    for entry in pcb_components:
        if entry.designator:
            pcb_by_designator.setdefault(entry.designator.casefold(), []) \
                .append(entry)

    findings: list[Finding] = []
    components: list[dict] = []
    matched_symbol_ids: set[str] = set()
    matched_pcb_ids: set[str] = set()
    no_reference_count = 0

    for key in sorted(set(symbol_by_designator) | set(pcb_by_designator)):
        symbol_matches = symbol_by_designator.get(key, [])
        pcb_matches = pcb_by_designator.get(key, [])
        if len(symbol_matches) > 1 or len(pcb_matches) > 1:
            # 单侧重复位号此前只进 unmatched 列表、无 finding
            # （Round TJ）：重复本身即缺陷，不因另一侧缺失而
            # 静默。单侧单个仍是普通 unmatched，不报告。
            # 重复位号无法安全猜测一对一归属；必须显式报告，不能静默跳过。
            findings.append(Finding(
                "DUPLICATE_DESIGNATOR",
                f"位号 {key!r} 实例数量不唯一（符号侧 "
                f"{len(symbol_matches)} 个、PCB 侧 {len(pcb_matches)} 个），"
                "无法唯一配对，该位号不进入逐器件对账",
                detail={
                    "designator": key,
                    "schematic_count": len(symbol_matches),
                    "pcb_count": len(pcb_matches),
                    "schematic_component_ids":
                        [entry.component_id for entry in symbol_matches],
                    "pcb_component_ids":
                        [entry.component_id for entry in pcb_matches],
                },
            ))
            continue
        if len(symbol_matches) != 1 or len(pcb_matches) != 1:
            continue
        sym = symbol_matches[0]
        pcb = pcb_matches[0]
        matched_symbol_ids.add(sym.component_id)
        matched_pcb_ids.add(pcb.component_id)

        # 两侧型号都在参照表中且不一致：符号与封装指向两个
        # 已知器件，此前静默取原理图侧参照（Round TJ）。一侧
        # 不在参照表时型号形态差异（符号名 vs DeviceName）
        # 不可判，不报告。
        if (sym.model and pcb.model
                and sym.model.casefold() != pcb.model.casefold()
                and _lookup_reference(sym.model) is not None
                and _lookup_reference(pcb.model) is not None):
            findings.append(Finding(
                "MODEL_MISMATCH",
                f"器件 {sym.designator}：原理图型号 {sym.model!r} "
                f"与 PCB 型号 {pcb.model!r} 不一致（两者均在参照表）",
                detail={
                    "designator": sym.designator,
                    "schematic_model": sym.model,
                    "pcb_model": pcb.model,
                },
            ))

        # 封装对账（Round VK）：原理图 Footprint
        # property 与 PCB 实际封装名此前从未比对，
        # Value 一致时 0805 声明/0603 落板静默假
        # 绿。两侧都在场且归一后不一致报
        # FOOTPRINT_MISMATCH；一侧缺失不猜不报。
        # on_board no 不上板（Round VP）：封装
        # 三项对账（MISMATCH/MISSING/FILTER）
        # 无依据不报，摘要 on_board False 披露；
        # 引脚/焊盘对账照常。
        if (sym.on_board and sym.footprint
                and pcb.footprint
                and not _footprint_names_match(
                    sym.footprint, pcb.footprint)):
            findings.append(Finding(
                "FOOTPRINT_MISMATCH",
                f"器件 {sym.designator}：原理图封装 "
                f"{sym.footprint!r} 与 PCB 封装 "
                f"{pcb.footprint!r} 不一致",
                detail={
                    "designator": sym.designator,
                    "schematic_footprint": sym.footprint,
                    "pcb_footprint": pcb.footprint,
                    # 锁定冲突披露（Round VO）：封装
                    # 已锁定却与落板不一致时 detail
                    # 此前无 ki_locked，锁定语义下
                    # 的冲突与普通不一致不可区分
                    # （过滤器项 VN 已带、本项漏）。
                    **({"ki_locked": True}
                       if sym.ki_locked else {}),
                },
            ))

        # 封装空缺仲裁（Round VO）：ki_locked 锁
        # 定封装指派、或声明 ki_fp_filters 时，
        # 原理图封装空缺（实例/ lib 回退后仍空）
        # 此前整段静默——锁定一个空指派、过滤
        # 器无目标可判，两侧皆空与 PCB 已落封装
        # 均假绿（合成证明：locked+双空仅
        # NO_REFERENCE）。现报 FOOTPRINT_
        # MISSING；无锁定无过滤器声明的普通未指
        # 派不猜不报（check2 配对已在 PCB 侧，
        # 未指派属流程态）。PCB 侧有封装时同报
        # （锁定指派缺失、落板封装无原理图依据），
        # detail 带两侧封装与声明。
        if sym.on_board and (
                (sym.ki_locked and not sym.footprint) or (
                    sym.ki_fp_filters
                    and not (pcb.footprint
                             or sym.footprint))):
            findings.append(Finding(
                "FOOTPRINT_MISSING",
                f"器件 {sym.designator}："
                # 双声明并列提及（Round VP，VO 交
                # 叉残留）：锁定+过滤器双声明时消
                # 息此前只提锁定，过滤器声明只在
                # detail 不可见于消息。
                + ("封装指派已锁定（ki_locked）"
                   + ("且声明 ki_fp_filters，"
                      if sym.ki_fp_filters else "")
                   + "但原理图封装为空"
                   if sym.ki_locked
                   and not sym.footprint else
                   "声明 ki_fp_filters 但两侧封装"
                   "皆为空、过滤器无目标可判"),
                detail={
                    "designator": sym.designator,
                    "schematic_footprint": sym.footprint,
                    "pcb_footprint": pcb.footprint,
                    **({"ki_locked": True}
                       if sym.ki_locked else {}),
                    **({"ki_fp_filters": sym.ki_fp_filters}
                       if sym.ki_fp_filters else {}),
                },
            ))

        # 封装过滤器对账（Round VN）：lib/实例声
        # 明 ki_fp_filters 时，实际封装（PCB 侧
        # 优先、缺失回退原理图声明）不在任一通
        # 配模式内此前整段静默——原理图与 PCB
        # 封装一致但双双落在过滤器外、或原理图
        # 未声明封装而落板封装越界均假绿。现报
        # FOOTPRINT_FILTER_MISMATCH；无过滤器声
        # 明或两侧封装皆缺失不猜不报。
        if sym.on_board and sym.ki_fp_filters:
            target = pcb.footprint or sym.footprint
            if target and not _footprint_filter_matches(
                    sym.ki_fp_filters, target):
                findings.append(Finding(
                    "FOOTPRINT_FILTER_MISMATCH",
                    f"器件 {sym.designator}：封装 "
                    f"{target!r} 不在 ki_fp_filters "
                    f"{sym.ki_fp_filters!r} 任一模式内",
                    detail={
                        "designator": sym.designator,
                        "ki_fp_filters": sym.ki_fp_filters,
                        "footprint": target,
                        "footprint_source": (
                            "pcb" if pcb.footprint
                            else "schematic"),
                        **({"ki_locked": True}
                           if sym.ki_locked else {}),
                    },
                ))

        reference = _lookup_reference(sym.model)
        if reference is None:
            reference = _lookup_reference(pcb.model)
        if reference is None:
            no_reference_count += 1
            findings.append(Finding(
                "NO_REFERENCE",
                f"器件 {sym.designator}（型号 {sym.model or pcb.model or '?'}）"
                "不在 pins.json 参照表中，未启用功能/极性判定",
                severity="info",
                detail={
                    "designator": sym.designator,
                    "model": sym.model or pcb.model or "",
                    "schematic_part_id": sym.part_id,
                },
            ))

        if reference is not None:
            symbol_numbers = {pin.number for pin in sym.pins if pin.number}
            pad_numbers = {pad.number for pad in pcb.pads.values()
                           if pad.number}
            reference_stats["reference_pins_unmatched"] += len(
                set(reference.pins) - symbol_numbers - pad_numbers)
            reference_stats["symbol_pins_without_reference"] += len(
                symbol_numbers - set(reference.pins))

        _detect_errors(sym, pcb, reference, findings)
        components.append(_component_summary(sym, pcb, reference))

    unmatched_schematic = [
        {
            "designator": entry.designator,
            "model": entry.model,
            "part_id": entry.part_id,
            "reason": "no PCB component with this designator",
        }
        for entry in symbol_components if entry.component_id not in matched_symbol_ids
    ]
    unmatched_pcb = [
        {
            "designator": entry.designator,
            "model": entry.model,
            "component_id": entry.component_id,
            "reason": "no schematic component with this designator",
        }
        for entry in pcb_components if entry.component_id not in matched_pcb_ids
    ]

    by_kind: dict[str, int] = {}
    for finding in findings:
        by_kind[finding.kind] = by_kind.get(finding.kind, 0) + 1
    error_count = sum(1 for finding in findings if finding.severity == "error")
    info_count = sum(1 for finding in findings if finding.severity == "info")

    return {
        "schematic": str(Path(schematic_path)),
        "pcb": str(Path(pcb_path)),
        "reference_file": reference_file,
        "components": components,
        "matched": len(components),
        "unmatched_schematic": unmatched_schematic,
        "unmatched_pcb": unmatched_pcb,
        "findings": [finding.to_dict() for finding in findings],
        "summary": {
            "matched": len(components),
            "error_findings": error_count,
            "info_findings": info_count,
            "no_reference": no_reference_count,
            "by_kind": by_kind,
        },
        "coverage": {
            "schematic_instances": len(symbol_components),
            "physical_components_matched": len(components),
            "schematic_instances_without_pcb": len(unmatched_schematic),
            "pcb_components_without_schematic": len(unmatched_pcb),
            "reference_entries": len(source_refs),
            "matched_components_with_reference":
                len(components) - no_reference_count,
            # 动态键：畸形/缺失参照形态计数，非零才出现（基线逐字节不变）。
            **{key: value for key, value in reference_stats.items()
               if value},
            # 动态键：畸形输入计数（变换/PAD num/两侧 ATTR
            # key、parentId 与 Designator/Global Net Name/
            # DOCHEAD uuid/Symbol 查表/型号/Pin Number/Name/PCB
            # COMPONENT/PAD id/DeviceName），非零才出现（基线
            # 逐字节不变）。
            **{key: value for key, value in input_stats.items()
               if value},
        },
    }


def check_mapping(schematic_path: str | Path, pcb_path: str | Path,
                  references: Sequence[Mapping] | None = None) -> dict:
    """``check_pin_mapping`` 的短别名。"""
    return check_pin_mapping(schematic_path, pcb_path, references)
