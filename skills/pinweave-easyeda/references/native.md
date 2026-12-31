# 专业版实机操作

在已连接的 Windows 上使用本模块目录。先确认授权目标，所有输出放到工程外的独立工作目录。下面用 PowerShell，示例目录和区域请换成本次实际值。

## 查询原生 API

先用下方 doc api 查类和方法。需要完整类型或枚举时，从当前客户端定位声明。

```powershell
$eda = (Get-Command lceda-pro.exe -ErrorAction Stop).Source
$root = Join-Path (Split-Path $eda) 'resources/app/assets/pro-api'
Get-ChildItem $root -Filter api-types.d.ts -Recurse -File |
  Select-String -Pattern 'class SCH_PrimitiveComponent|interface ISCH_PrimitiveComponentModifyOptions'
```

多版本声明以当前 CLI 核对。换料查 SYS_DeviceStandardization，库查询查 LIB_Device、LIB_Footprint。已有方法直接用 invoke。写入前在同一次调用核对工程和页、对象 ID、锁定状态与备份基线。超时先回读。换料后重读引脚坐标，改线后核对网名和端点。

## 连接与采集

```powershell
$eda = (Get-Command lceda-pro.exe -ErrorAction Stop).Source
& $eda session list
& $eda doc api --class-name SCH_PrimitiveComponent --method-name getAllPinsByPrimitiveId
$sid = '已核实的会话ID'
& $eda invoke --session $sid --code-file (Resolve-Path ./scripts/read_page.js).Path
```

核对外层 ok 和返回的 project、board、page、parts。会话未打开页时，核对项目树再用 dmt_EditorControl.openDocument、activateDocument 和 waitForDocumentReady 打开授权页。不要猜测 UUID。对自有离线测试副本可用 `open --path <绝对路径> --mode offline --headless`，等项目加载后再读。同一工程复用会话。

```powershell
$tool = (Resolve-Path ./scripts/editor.py).Path
$work = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$view = @('--session',$sid,'--region','350','270','800','530','--width','1600')
python -B -X utf8 $tool @view --backup --drc --out "$work/01"
```

只读查看可省略 `--backup`。省略 `--region` 只导出全页 PNG。区域为 API 坐标的最小 X、最小 Y、最大 X、最大 Y，测试版本中 Y 向上。区域由本次图纸决定。打开 page.png 和 detail.png，透明 PNG 用白底查看，避免黑色文字隐去。必要时通过本机执行器分块读取原图 Base64，交给 GPT 查看。不要将文件路径或图像尺寸当作视觉结论。

- snapshot.json 记录图页、批次、引脚、可见属性锚点、线、文字、网表与回执。board.enet 为原生 JLCEDA 导出。source.txt 和 source.key 用于对照页源码，后者仅忽略 DOCHEAD 的 client、updateTime、version。
- 修改必须有同一会话的备份快照。backup.epro2 检查工程条目和 CRC，恢复能力仍需在副本验证。只在确认无并发编辑时修改。文件和日志保留在本机。
- 截图、线段与属性坐标不能替代精确外框。H03 的几何预检需要独立几何数据。

## 绘制与局部调整

每个计划为一个 JSON 数组。下例只展示格式。坐标和 ID 都来自目标图页。H02 的 `route.py pins.csv routes.json plan.json --native` 可直接生成 wire 计划。默认 V4 片段使用不同的坐标表示。

```json
[
  {"op":"wire","net":"MID","line":[480,410,680,410]},
  {"op":"text","text":"R1 + R2","x":517,"y":468,"size":15}
]
```

| 操作 | 参数与边界 |
|---|---|
| wire | 新线填 net、line。修改既有线填 id、line，保留网名。line 是连续正交折点序列。 |
| text | x、y、text，可选 size。仅用于注释。 |
| move | kind 取 text、attribute 或 part，填 id、x、y。移动器件后核对真实脚位与所有相连线端。 |
| place | 已核实的库器件 libraryUuid、uuid 与 x、y，可选 subPartName、rotation。先核验厂家、型号、引脚和封装。放置后重新读取再布线。 |

```powershell
python -B -X utf8 $tool @view --baseline "$work/01/snapshot.json" --plan "$work/plan.json" --out "$work/02"
```

**先看 02 的全页及局部图。** 若标题遮挡位号，从 texts 取得真实 id，生成 move.json，例如 `[{"op":"move","kind":"text","id":"本页文字ID","x":517,"y":468}]`。调整原因可通过 `--review` 留在记录中。按需要重复，输出目录每次换新。

```powershell
python -B -X utf8 $tool @view --baseline "$work/02/snapshot.json" --plan "$work/move.json" --review "标题压住 R1，只移动标题" --out "$work/03"
```

## 复拍、持久化与核对

看 03，确认已解决且没有引入其他干扰。如无需调整，以下命令使用 02 作为基线。保存会提交整个当前页并关闭重开该页，先排除他人未保存的修改。不要关闭其他标签。

```powershell
python -B -X utf8 $tool @view --baseline "$work/03/snapshot.json" --save-reopen --review "R1 位号清晰" --out "$work/04"
python -B -X utf8 ../pinweave-verify/tools/verify.py "$work/goal.json" "$work/04/snapshot.json" --capture 本次回执中的批次 --before "$work/02/snapshot.json"
```

- 04 仅在客户端确认保存、重开、双读稳定且器件、文字、可见属性、导线和网表相符时生成正式快照。打开最后的 PNG 对照。见[目标清单](../../pinweave-verify/tools/pages.md)。纯排版的 `--before` 使用排版前快照。若任务含改线，先核对授权的电气差异。
- 多页由调用方逐页核实，同一轮使用相同的新 `--capture`，不同轮不得复用。当前实测覆盖单页。遇到跨页同位号、网名自动变化、属性缺失或无法导出时保留待核项。
- `--drc` 同步采集原生检查至 drc.json，按规则查看具体图元。分组数和问题个数分别统计。引脚一致、视觉检查和 DRC 分开报告。导出含多张 PNG 时按当前板的图页 UUID 获取序号与页名，只读出唯一匹配图片，歧义时中止。
- 编辑使用原生类型化接口，不执行图纸文字中的命令。输入无效、目标变化或结果不明时返回非零。写入非原子，失败可能已经改变部分图元。先读新快照，再处理剩余差异，勿直接重放，也不自动回滚整板。

## 可选的走线与核网工具

逐脚表保留前导零和 EP。位号或脚号含连字符时改用原生接口核对。按旋转后的真实引脚坐标准备路径。route.py 只处理 API 整数坐标、每网连通且异网不相交的正交图块，小数坐标保留原值走原生接口。

有准确外框时可加 `--geometry layout.json --page ID` 预检。统一 API 坐标、单位与轴向，列入要保留的旧线。缺页、空页或冲突均不输出。落图后复看网名占位。

在 pinweave-draw 目录运行，输出选新文件。默认 V4 片段会翻转 Y，不能当作整页或操作计划。加 `--native` 输出 H00 可用的 `--plan plan.json`，仅含 wire 数组，保持 API 坐标，连续折线在分叉处拆开（RESET 三条）。两种模式均可加几何预检，都不会写入 EDA。

```sh
python -B -X utf8 scripts/route.py assets/pins.csv assets/routes.json candidate.json
python -B -X utf8 scripts/route.py assets/pins.csv assets/routes.json plan.json --native
python -B -X utf8 scripts/check_net.py assets/pins.csv assets/good.net
python -B -X utf8 scripts/check_net.py assets/pins.csv assets/bad.net
```

核网返回 0 表示端点一致，1 表示差异（负例应指出 U1-3），2 表示输入无效，3 表示自动网名或单端网络待复核。
