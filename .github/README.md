# UI-Scout Desktop v22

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
