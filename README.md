# PinWeave 0.7.1

[Download plugin ZIP](https://github.com/D-Lobster/PinWeave/releases/latest) | [MIT License](LICENSE)

为原理图与 PCB 设计审查提供八个可独立调用的模块。直接说明要实现的功能、要整理的范围或想核对的问题即可。GPT 负责读图、取舍方案和判断证据，脚本负责可重复的采集、比对和写入。

| 按需使用 | 实际能力 |
|---|---|
| [功能与电气审查](skills/pinweave-review/SKILL.md) | 从使用场景梳理信号链，按独立需求检查端点、IO 复用及固件映射 |
| [绘制](skills/pinweave-draw/SKILL.md) | 将逐脚表与路径转为局部正交导线，拆分分支，按需预查碰撞 |
| [PCB](skills/pinweave-pcb/SKILL.md) | 结合结构、芯片指南和板厂工艺，规划布局与布线，分层复核走线、地铜和装配风险 |
| [器件布局](skills/pinweave-placement/SKILL.md) | H08 布线前比较摆件、回流和装配空间 · [10 家原厂案例与 60 组自绘对照](skills/pinweave-pcb/references/PinWeave_Atlas.html#67) |
| [射频 PCB](skills/pinweave-rf-pcb/SKILL.md) | 沿焊盘核对匹配支路、馈线、参考地与天线净空，附[图 51–62](skills/pinweave-pcb/references/PinWeave_Atlas.html#51) |
| [排版](skills/pinweave-layout/SKILL.md) | 按截图安排紧凑分区、短直走线和文字，用实测外框检查遮挡，定位网络分支 |
| [桌面接口](skills/pinweave-easyeda/SKILL.md) | 在嘉立创 EDA 专业版核对目标、导出 PNG、网表与 DRC，按授权调整，保存重开 |
| [交付复核](skills/pinweave-verify/SKILL.md) | 核对整板引脚、NC、授权改动、符号与焊盘编号、可比较的物料标称值 |

## 先用离线示例

仓库根目录下运行，需 Python 3.10+，只用标准库。以下输入均为虚构样例，不连接编辑器。

```sh
python -B -X utf8 skills/pinweave-review/tools/intent.py skills/pinweave-review/tools/intent.json skills/pinweave-review/tools/demo.enet
python -B -X utf8 skills/pinweave-layout/tools/layout.py skills/pinweave-layout/tools/layout.json
```

[功能表](skills/pinweave-review/tools/intent.md)可先单独预检，再对照实际导出。其他 EDA 可将单板连接转换为 UTF-8 CSV，表头为 `ref,pin,net`。端口、有效电平、互斥阶段和共享关系按项目声明。固件映射需要从实际构建配置提取。缺少依据保留待核，无法由网表自动推断遗漏的需求。

## 在真实项目中使用

默认在原云端工程操作，先核实工作区、工程和目标板。修改前导出完整工程到本地 Git，保存后从云端重开核对并更新备份。离线工程未经授权不上传。

1. 明确原始要求和允许改动的范围。纯审查只读。改动前备份，保存改前网表与截图。仅调整版面时保持电气关系不变。
2. 按[实机说明](skills/pinweave-easyeda/references/native.md)核实工程、板与图页。先看全页分区，再放大接点和密集区域。按需要调整并复拍同一位置。页数、器件选择、网名和坐标由设计决定。
3. 保存重开后用[目标表与变更清单](skills/pinweave-verify/tools/pages.md)独立核对。普通空脚、明确 NC 和不贴装分别处理。按需运行[封装与物料检查](skills/pinweave-verify/tools/parts.md)，另核实每脚功能、器件方向与原生 DRC。

桌面实机适配嘉立创 EDA 专业版，需本机可调用客户端 CLI。其他软件可复用离线流程，尚无原生读写适配。脚本不内置云服务或模型。图像导出、几何检查、接线一致、固件运行与实板验证分别报告。PCB 操作直接复用客户端原生接口，未内置布线器。原理图脚本不用于 PCB 验收。

## 贡献与自检

运行 `python -B -X utf8 scripts/selftest.py`，另需 Node.js 18+ 执行接口模拟。此命令不启动 EDA，不打包。提交接口适配或缺陷修复时附最小合成用例，保留引脚前导零和独立设计依据。运行文件清单见 [runtime-files.txt](scripts/runtime-files.txt)。

真实工程、会话标识、固件、截图、采购数据和日志留在仓库外或本地忽略的 `work/` 目录。示例不得从私有设计直接复制。公开前检查文件、历史、作者信息和许可范围。[上游来源与许可](NOTICES.md)仅适用于其中注明的内容。

## PCB 原厂指南

按需参考 [Nordic 射频布局](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)、[TI 高速回流 §3.5](https://www.ti.com/lit/an/slla414a/slla414a.pdf)、[乐鑫双层板布局](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/pcb-layout-design.html)。

## 离线图册

打开 [PinWeave Atlas](skills/pinweave-pcb/references/PinWeave_Atlas.html)，按编号、主题或厂商查阅 126 张图。图 1 提供图层演示，图 67 提供同步 Buck 换流演示。原厂链接需联网。图层和电流路径仅用于教学。

维护图例时编辑 scripts/atlas-source 内的图注和 SVG，运行 python -B -X utf8 scripts/atlas.py 重建图册。运行 python -B -X utf8 scripts/package_plugin.py 自动重建、自检并打包。构建素材不随插件安装。

V0.7.1 保持 126 图。图 67–126 用自绘局部 PCB 展示布局取舍。修改几何后运行 python scripts/draw_h08.py，再运行 python scripts/atlas.py。图形不能作为生产封装或仿真依据。
