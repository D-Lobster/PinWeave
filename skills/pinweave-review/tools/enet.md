# 单板 JLCEDA 网表核对

在本目录用 Python 3.10+ 运行。第一条使用虚构样例，第二条需要同一块板、同一范围的两次独立导出。

```sh
python -B enet.py demo.enet --claims claims.csv
python -B enet.py before.enet --compare after.enet
```

输入为 UTF-8 JSON，`components` 按 UID 索引，每个器件有唯一的 `props.Designator` 和非空的 `pinInfoMap`。每脚的 `net` 为字符串，至少一个网名非空。保留大小写和脚号前导零。先核实工程、板、版本与导出范围，脚本本身无法确认归属。

- `--claims` 读取表头为 `uid,ref,pin,net` 的 UTF-8 CSV。UID 取自当前版本，期望网络来自独立依据。四列均非空。报告声明行数与导出脚数，`partial` 只覆盖所列引脚。
- `--compare` 按位号、脚号比较两个网名，允许 UID 不同。`None` 表示缺脚，`''` 表示空网名，是否标 NC 另查原生引脚。同文件比较仅作解析自检。
- 退出码 0 为范围内一致，1 为差异，2 为输入不足或不支持。两版以 `$` 开头的网名仅数字尾号变化且全部成员相同时，返回 3 待复核。显式改名或成员变化仍报差异。

H00 的 `snapshot.json` 含板级网表和页面信息，直接交 H09 核对。单独比较网表无法确认原理图页是否完整、封装是否匹配或 PCB 铜连接是否正确。
