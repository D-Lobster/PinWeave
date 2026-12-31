# 目标页、逐脚网络与 NC

在本目录用 Python 3.10+ 运行。每块板单独准备 `goal.json`，依据设计要求填写全部图页与引脚。下面是虚构的格式示例。

```json
{
  "project": "P", "board": "B",
  "pages": [{"page": "p1", "parts": [{"ref": "U1", "pins": [
    {"number": "1", "nc": false, "net": "VDD"},
    {"number": "2", "nc": true, "net": ""},
    {"number": "3", "nc": false, "net": ""}
  ]}]}]
}
```

工程、板、页使用实际标识。脚号为字符串，NC 为布尔值。示例中 1 脚有连接，2 脚明确标 NC，3 脚为未标 NC 的空脚（OPEN）。两种空脚都用空字符串表示网名。普通空脚列为待核，不能为了通过脚本自动补 NC。不要将 OPEN、NC、UNKNOWN、问号或待确认填作网名。缺少网名字段代表资料不完整。NC 与器件不贴装（DNP）分别核实。跨页重复位号、空页或缺脚信息需另行复核。

```sh
python -B verify.py goal.json snapshot.json --capture run2
python -B verify.py goal.json after/snapshot.json --capture run2 --before before/snapshot.json
```

- 使用 H00 保存重开后的原始 `snapshot.json`。多页依次追加路径，要求同一批次、同一板级网表、每页摘要有效。用本次采集记录填写 `--capture` 或目标的 `capture`，两者同时提供时须一致。摘要无法证明文件是最新版本，勿从待验结果反推目标或批次。
- 仅排版时按第二条提供调整前的另一批快照，可为 `live` 或 `reopened`。前后均核对同一目标，另比对已导出的型号、值、封装、DNP、锁定等字段。缺失的属性标为未验证。
- 退出码 0 为逐脚范围一致，1 为差异，2 为输入不足或不支持，3 为普通空脚或疑似自动网名重编号待核。另查实际截图、保存记录和原生 DRC。
- 旧样例 `python -B pages.py expected.json page.json` 仅检查工程、页、位号、脚号和 NC，不能验证网表或批次。

## 已授权的电路改动

有完整改前快照时，用 [delta.py](delta.py) 检查实际改动是否与事先列出的变更一致。独立列明两批工程、板、批次和完整页表，按需求填写差异。多页在每侧逐个列出文件，改后须是保存重开快照。相同工程同一块板要用不同采集批次。工程副本可以有独立的工程标识。

```sh
python -B delta.py change.json --before old/snapshot.json --after new/snapshot.json
```

以下虚构示例将 U1 的空脚接到新增的测试点。每个引脚的变化精确写成 `[网名, NC 布尔值]`。引脚或元件不存在时才用 `null`。

```json
{
  "before": {"project":"P","board":"B","capture":"old","pages":["p1"]},
  "after": {"project":"P","board":"B","capture":"new","pages":["p1"]},
  "pins": [
    {"ref":"U1","pin":"3","before":["",false],"after":["SENSE",false]},
    {"ref":"TP1","pin":"1","before":null,"after":["SENSE",false]}
  ],
  "parts": [
    {"ref":"TP1","before":null,"after":{"page":"p1","attrs":{"part.value":"Probe","props.Footprint":"pad-id"}}}
  ]
}
```

- `parts` 和 `pins` 无变化时分别用空数组。增删元件须另列全部引脚。改动既有元件的属性或所在页时，按两侧实际字段名写出旧值、新值和页标识。未批准的换页、端点、NC 或已采集的受保护字段变化均报差异。这里连自动网名变化也需明列。
- `part.` 来自图页元件，`props.` 来自板级网表。受保护字段见 [verify.py](verify.py) 的 `PROTECTED`。新建或删除元件至少列一项属性，其余已采集的受保护属性列为待核。未采集字段、未声明设计需求、原有电路是否正确都不能靠差异检查证明。
- 退出码 0 为变更一致，1 为差异，2 为输入不足或不支持，3 为仍有普通空脚或待核属性。不要根据改后网表自动生成许可清单。只重排版面时仍用 `verify.py --before` 对照同一目标。
