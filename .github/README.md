# UI-Scout Desktop v24

本轮研究离线截图定位、视觉分辨率和多轮纠错。已完成 1,148 次分层子集推理，全量三模型基线在 4,744 / 9,486 条处暂停，数字包含复用的 156 条首轮预测。当前报告只涵盖已验收的分层实验。未切换桌面默认模型。

[研究说明](../office-tests/v24/README.md) · [中文评估报告](../office-tests/v24/v24-evaluation.pdf) · [实验协议](../office-tests/v24/V24_PROTOCOL.md) · [全量断点](../office-tests/v24/checkpoint.json) · [评测代码](../v24/)

| ScreenSpot-Pro 分层子集 | 统一 960 | 统一 1400 | 统一 1920 |
|---|---:|---:|---:|
| UI-Scout v3 | 9/52 | 14/52 | 13/52 |
| GUI-Owl-1.5-2B | 5/52 | 9/52 | 16/52 |

同一组 26 张截图各配中英文指令。统一 960 下模型差异的置信区间包含零。单独的原配置对照使用不同模板和预算，详见报告。权重、原始截图和逐题日志保留在本地。

## UI-Scout Desktop v23

本地中文表格视觉模型与 PDF 办公任务实验。v23 在 v22 LoRA 上继续训练，增加了从自身错题学习的环节。首测仅通过 2/8 项，桌面默认模型保持不变。

[使用方法与训练记录](../office-tests/v23/README.md) · [中文评估报告](../office-tests/v23/v23-evaluation.pdf) · [验收协议](../office-tests/v23/protocol.md) · [指标](../office-tests/v23/first/metrics.json) · [复核记录](../office-tests/v23/first/integrity.json)

| 同题对照 | v22 | v23 | v23 目标 |
|---|---:|---:|---:|
| 真实文档首答 | 70/145 | 78/145（53.8%） | ≥90% |
| 其中多级列头 | 58/128 | 66/128（51.6%） | ≥85% |
| 密集模拟表 | 69/80 | 76/80（95.0%） | ≥85% |
| 旧数字区回归 | 117/120 | 115/120 | ≥117/120 |
| 真实页同图纠错 | 2/75 | 2/67（3.0%） | ≥40% |
| 完整 PDF 到工作簿 | 5/8 | 4/8（50.0%） | ≥85% |
| 放行项中出错 | 0/15 | 0/14 | ≤2% |
| 标记待查 | 9/24 | 10/24（41.7%） | ≤25% |

同图复核改对 2 个空白格，改坏 3 个正确答案。把输入长边上限提高至 1,400 像素，v23 独立直读达到 122/145。两次结果一致也可能有错，金额与单位需核对原页。对比升级效果请使用上表，v22 历史首测用了不同文档。

## v22 历史版本

面向中文扫描文档和多级表头的本地视觉模型实验。模型从 Qwen3-VL-2B-Instruct 和 v21 LoRA 继续训练。此仓库保存 v22 源码、必要的 v21 模块和汇总结果。桌面默认模型保持不变。

[评估简报](../office-tests/v22/v22-evaluation.pdf) · [验收协议](../office-tests/v22/protocol.md) · [分组指标](../office-tests/v22/first/metrics.json) · [独立核算](../office-tests/v22/first/integrity.json)

| 首测 | 底座 | v21 | v22 |
|---|---:|---:|---:|
| 中文公开文档，给定整页 | 80/160 | 105/160 | 128/160 |
| 其中多级列头 | 26/81 | 50/81 | 58/81 |
| 常规模拟合并行 | 127/160 | 136/160 | 159/160 |
| 密集模拟合并行 | 11/40 | 19/40 | 25/40 |
| 完整 PDF 到工作簿 | 未测 | 4/8 | 6/8 |

每份办公任务提取三格，模型匹配页面和读取数值，程序渲染、裁图、生成 Excel 并回读。v22 因误读计量单位错误放行了 3/23 格。对真实页强制复读使正确数从 128 降至 126，独立判错候选未通过开发集门槛。使用前请核对原页和单位。

## 使用范围

- 在 Windows 项目根目录运行下列命令。仅查看帮助无需模型文件。
- 实际推理需本地 Python 3.13 与 CUDA 环境，Torch 2.14.1、torchvision 0.29.1 和 requirements.txt 所列依赖。程序从 models/v3/base、models/v3/adapter 和 office-tests/v22/adapter 读取本地权重。版本对照还需要 office-tests/v21/adapter。
- run.cmd 使用项目 .venv。PDF 和工作簿子进程通过 SCOUT_DOC_PY 指定装有 pypdfium2、Pillow、openpyxl 的 Python。数据准备和简报另用 pdfplumber、NumPy 和 ReportLab。

~~~powershell
python -B scout22.py --help
.\run.cmd scout22.py .\sample.pdf --page 4 --row 铅 --col 限值
.\run.cmd scout22.py .\sample.pdf --title 支出预算总表 --version 2026 --row 基本工资 --row 津贴补贴 --row 绩效工资 --col 合计
~~~

## 本地材料与验证

训练集、开发与盲测标注、模型权重、原件、截图、工作簿和含原图的查看页均留在本机。仅克隆仓库无法复现全量训练或运行盲测。v22/real.json 是本地训练和开发标注，v22/sources.json 只列公开来源。完整实验在具有相应输入的独立目录运行。

仅有源码时，可在装有文档依赖的环境执行以下单元测试。

~~~powershell
python -B v22/tests.py TestTables.test_numbers TestTables.test_score
~~~

v22/model.py 负责训练，v22/lock.py 负责隔离检查和冻结，v22/bench.py 负责推理，v22/score.py 负责出分。unitcheck22.py 是首测后追加的表头单位复核，回放中需复核 10/24 格，不纳入首测成绩。
