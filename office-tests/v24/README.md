# UI-Scout v24 · 离线 GUI 定位研究

**全量基线暂时停止。** 本次提交的 [断点摘要](checkpoint.json) 记录了底座 3,162/3,162、v3 1,530/3,162、GUI-Owl 52/3,162，共 4,744 条。每个模型含 52 条首轮复用记录，剩余 4,742 次推理。断点文件只存计数及 SHA-256，实际续跑依赖本地 eval-v24/full/raw-*.jsonl。恢复时从下方 full additional 命令开始，无需重新跑首轮。远端没有原始数据、适配器、逐题预测或可独立续跑的权重。

[六页评估报告](v24-evaluation.pdf) · [研究结论](RESEARCH_FINDINGS.md) · [分层指标](pro01/metrics.json) · [全量扩展协议](FULL_PROTOCOL.md)

首轮分层实验及两个次级集合已完成验证，共 1,148 条原始推理记录。全量扩展使用原有 A 参数，每个模型复用 52 题。最新成品范围见 progress.json 的 full_done。为保留实验环境，没有启动训练、操作桌面或切换默认模型。所有路径相对于 UI-Scout-Desktop。

- 查看 V24_PROTOCOL.md、FULL_PROTOCOL.md、progress.json、RESEARCH_FINDINGS.md 和 v24-evaluation.pdf。review.html 从 ../../eval-v24/ 读取本地截图，移动 HTML 时须保留相对路径。早期 493 条断点的文档在 interim493，原报告 v24-interim.pdf 不再更新。
- 主集 pro01/ 下有 results、metrics、groups、paired、matched 和 matched-pairs 两种格式。逐条原始记录在 eval-v24/pro01/raw-*.jsonl。F 复用 A 和 C，属于路由模拟。partial 为半行恢复备份。pro01-lock.json、v2-lock.json 和 venus-lock.json 保存冻结指纹。
- 运行时依赖和隔离见 LINUX_TRAINING.md。Windows 原生 8/8 通过。WSL2 Ubuntu 通过 5 项，跳过依赖相关的 3 项。日志保留在 eval-v24/tests.log 和 wsl.log。

## 恢复顺序

以下为恢复命令。每次只运行一个进程，并在前一条成功后继续。保持既有锁，不再执行 freeze。重新进入同一命令跳过已落盘的题目和条件。初次建立全量扩展时，在首轮完成后、执行 full 之前运行一次 python -m v24.expand freeze。

~~~powershell
.\run.cmd -m v24.run pro01 baseline research native
.\run.cmd -m v24.run v2 additional
.\run.cmd -m v24.run venus additional
.\run.cmd -m v24.run full additional
.\run.cmd -m v24.expand report
.\run.cmd -m v24.report
.\run.cmd -m v24.verify pro01 v2 venus full
.\run.cmd -m v24.publish --full
.\run.cmd -m unittest -v v24.test_v24
node v24/print.cjs
node v24/browser.cjs
~~~

生成和校验报告不加载视觉模型。只复现分层子集时可省去扩展步骤、verify 的 full 参数和 publish 的 --full。Node 导出依赖 Playwright 和 Chrome，可用 SCOUT_CHROME 配置可执行路径。最终报告根据已验证汇总生成，讨论文字对应本轮实际测量。更换权重或试验设计时应单独建锁和报告。完整主集的逐题和分组数据在 full 目录，coverage 另列全量及新增部分。下载完成不代表评测完成。

## 新环境重建

先提供原有 models/v3/base、models/v3/adapter、models/v3/infer.py 和 office-tests/v23/adapter，版本对照锁文件。仅在新目录使用 python -m v24.prepare 获取公开评测资源，需 curl。python -m v24.engine base v3 v23 owl 运行独立探测。新实验依次运行 python -m v24.freeze pro01 1、python -m v24.freeze v2 4、python -m v24.freeze venus 4，然后 python -m v24.integrity。对比新旧锁的权重、代码和数据摘要，版本差异需另行报告。公开评测的重复运行不构成新盲测。
