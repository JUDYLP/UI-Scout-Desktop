# 跨平台训练与评测

| 环境 | 已实际验证 | 尚未验证 |
| --- | --- | --- |
| Windows 11 原生 | 四模型单卡 BF16、开发探测、逐题输出、单元测试 8/8 | 长时间训练和 CUDA 恢复 |
| WSL2 Ubuntu | Python 3.14.4 通过几何、协议、输入隔离、路由、训练边界 5 项 | 缺 NumPy、Torch、PEFT，3 项跳过 |
| 原生 Ubuntu、ModelScope Notebook、Colab、Linux GPU 服务器 | 提供相同 Python 入口与配置 | 未部署或购买算力 |

## 环境

Windows 以 run.cmd 进入现有虚拟环境并让缓存落在 E 盘。Linux 在项目根创建独立虚拟环境，按 CUDA 和驱动选择匹配的 PyTorch 与 torchvision，随后安装 v24/requirements.txt。现有版本锁记录本次 Windows 实测环境，不保证所有 Linux 镜像都提供相同轮子。报告字体用 SCOUT_FONT 和 SCOUT_FONT_BOLD 指向支持中文的 TrueType 字体。开发图在 Linux 也需显式设置 SCOUT_FONT。

~~~bash
export HF_HOME="$PWD/.cache/hf" TORCH_HOME="$PWD/.cache/torch"
export XDG_CACHE_HOME="$PWD/.cache" TMPDIR="$PWD/.cache/tmp"
mkdir -p "$TMPDIR"
export SCOUT_EVAL=eval-v24 SCOUT_RESULTS=office-tests/v24 SCOUT_BASE=models/v3/base
python -B -m unittest -v v24.test_v24
python -m v24.train
~~~

最后一行只做显存探测。RTX 5070 Ti Laptop 可用 BF16，显存总量 12226 MiB。空闲值受驱动和并行应用影响。24/48 GiB 档仅供资源规划，未做性能承诺。当前推理依赖 CUDA，路径变更需要单独建立锁并复核摘要。网页默认使用仓库相对布局。

## 后续训练接口

v24/train.py 不依赖桌面执行器。样例为 v24/training.example.json。显式 fit 参数才会训练。manifest.jsonl 每行包含 split=train、image 相对路径、sha256、question 和 answer。拒绝指向评测目录、文件摘要不符或命中隔离表的样本。eval-v24/exclude.json 仅含开发图、Pro 全集和次级抽样的文件摘要。新开发集及其他测试集须先合并到独立拒绝清单。精确摘要不能检测重编码、裁剪与近似图，仍需来源审查和去重。

规划中的命令为 python -m v24.train fit v24/training.example.json。本轮未执行。只向语言层 q_proj/v_proj 注入 LoRA，单样本、BF16、梯度检查点和固定顺序。按步原子保存可训练参数、优化器、调度器、Python 与 Torch RNG、数据和权重指纹。重启时身份不匹配会拒绝恢复。CPU 线性层验证了下一步参数完全一致，尚未在真实 LoRA 与 CUDA 环境验证等价性。

未来云端只接收授权的训练数据、训练配置、基础权重和摘要拒绝清单。仅导出候选 adapter、哈希、环境及日志。回到本地另建评测记录，不直接修改桌面配置或历史适配器。
