# 器件、封装与物料复核

在插件根目录执行。仅需 Python 3.10+ 标准库。只读本地 EDA Pro V4 工程副本，不解压到磁盘，不联网。支持包内单个 UTF-8 `.epru` 记录流，解压后上限 64 MiB。

```sh
python -B -X utf8 skills/pinweave-verify/tools/parts.py example.epro2 --json
```

单板默认覆盖全部关联图页。多板用 `--board UUID`，指定页用 `--page UUID`。从已核实快照读取 ID，核对 scope、pages、excluded_pages。无 BOARD 时 unscoped 仅表示全包。追溯原始数据用 `--all-pages`，含脱离板的旧页，跨板重号需分板核实。

去掉 `--json` 可按页和位号查看问题。先看 `counts` 确认覆盖范围，再看 `issues`。不同供应商可用 `--spec-field "采购规格"` 指定有独立来源的工程属性。不要用标称值的副本充当物料证据。

- 按 UUID 关联实例、器件、符号和封装。优先采用实例非空属性，与库默认值冲突时提示复核。只有封装名时不猜 UUID。
- 对转 PCB 的器件逐字比较引脚号和焊盘号集合，保留前导零，允许同号多焊盘。缺封装或引脚无对应焊盘报错。多单元、额外焊盘、缺失编号及关联不清时需复核。明确排除 PCB 或 BOM 时标为 INFO。明确写有 TBD、待选或待定时单独标为 REVIEW。
- 对未明确排除 BOM 且位号为 R、C、L 加数字的实例，比较 `Value` 与 `LCSC Part Name` 中可唯一解析的标称值。支持常见 SI 前缀、µ、μ、u 和 4K7 等电阻写法。多值或单位不明时需复核。字段缺失或值为 NC、DNP、DNI 时仅计入 `values_unavailable`，不据此推断选型或装配状态。

退出码 0 表示已查范围未发现需处理项，1 表示存在 ERROR，2 表示输入无效或格式不支持，3 表示仅需复核。核对编号无法证明焊盘尺寸、方向、实际 PCB 连线、电气参数或生产可行性，仍需对照数据手册和 EDA 检查结果。
