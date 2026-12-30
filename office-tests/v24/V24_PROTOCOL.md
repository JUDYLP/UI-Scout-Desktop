# UI-Scout v24 预注册协议 · 01

冻结时点为开发探测结束、正式推理开始之前。每次运行由同目录的 *-lock.json 绑定代码、软件、权重、输入及答案文件 SHA-256。正式测量后禁止调参、重抽或删除失败。项目根目录下执行 run.cmd -m v24.freeze pro01 1，然后 run.cmd -m v24.run pro01 baseline research native。Linux 用 python 替换 run.cmd。

## 研究范围

仅限离线点定位。不操作真实界面，不用 OCR、检测器、系统树、外部 API 或裁判模型。保留桌面默认模型。开发图为程序绘制的 3456×2160 单张双语工具栏，仅供编码、解析、几何和显存探测。未向模型或其他数据工作区写入评测图、答案或训练样本。无法据此排除公开模型预训练污染。

- 主集 [ScreenSpot-Pro](https://huggingface.co/datasets/likaixin/ScreenSpot-Pro/tree/210e78d3844251110bff86c95835ebd37a6930fa) 有 1581 条记录。首轮按 26 个来源文件各自用 Python Random(2401) 洗牌，取第 1 条，每图配原 instruction 与 instruction_cn。26 张图、52 个任务，软件等额探索样本，非全榜复现。后续扩展依次取余下名次，不将已评样本重新宣称为首次盲测。图片缺失须补取原件，不替换。原始截图和问题仅由推理器读取，评分器晚绑定 gold.json。
- 第二优先级限定 [ScreenSpot-v2](https://huggingface.co/datasets/OS-Copilot/ScreenSpot-v2) 与 [VenusBench-GD](https://huggingface.co/datasets/inclusionAI/VenusBench-GD) 的 element_grounding。分别按 desktop、mobile、web 独立用同一种子洗牌各取前 4 条。前者英文 xywh，后者中英 xyxy。仅做三模型 A，分别报告，禁止合并为单一基准分数。
- 固定 RTX 单卡、BF16、batch 1、贪心解码、每次加载单独模型、同一开发题预热。base 是本地 Qwen3-VL-2B-Instruct，v3 和 v23 分别只加载对应单个 LoRA，owl 为 [iic/GUI-Owl-1.5-2B-Instruct](https://www.modelscope.cn/models/iic/GUI-Owl-1.5-2B-Instruct/summary)。对照 v23 与底座反映整体适配效应，无法隔离单轮训练贡献。

## 主实验与消融

1. 四模型 A。统一英文外层任务、原文请求、单点 0–1000、最多 32 个新 Token，允许方括号、圆括号或裸坐标。多点及附加文本无效。各用随权重发布的处理器和聊天模板。长边上限 960，原图不主动放大，各边舍入至最近 32 的倍数。检查 image_grid_thw 与实际图像占位符数，禁止隐式二次缩放。预算相同指输入视图和上限相同，实际 Token 与耗时另计。
2. v3 与 owl 的 mid 1400 和 B 1920 高清独立预测。开发探测含 1280、2560、原尺寸，基于时延仅选 960、1400、1920 进入全配对消融。
3. C 从原图按 A 初答居中裁剪半宽半高，边界整体平移，长边上限 960，独立定位。D 同时提供全图和同一局部，坐标相对最后一图。E 使用 C 和映射到裁剪坐标的初答提示。same 和 high 分别在 A 和 B 视图上加同一初答提示。无初答时相关复核记未执行、未命中。F 复用 A 与 C，A 有点且数字 Token 最低条件概率低于 0.30 或缺失时取 C，其余保留 A。置信度为启发式，未校准。有效且置信度至少 0.30 自动接受，仅做统计。
4. 原始配置分开计。v3 原系统提示、1280×800 缩略规则、默认处理器、11 Token、原像素取整。owl 对照 [官方评测实现](https://github.com/X-PLUG/MobileAgent/blob/89f32f36745ec3cb2d5b9ad85d617060d4343c41/Mobile-Agent-v3.5/grounding_and_kb/eval_grounding_benchmarks.py)，读取原系统提示、9800 视觉 Token 预算、2048 输出、最后坐标对。单卡 PIL、固定贪心、中文扩展与官方多卡环境存在差别，不称逐位复现。另报向外取整至千分位、解析失败回退原点的诊断成绩。工具调用只保存为文本。

## 统计与判据

- 主指标遵循 [官方基准](https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding/blob/main/eval_screenspot_pro.py) 的原图 xyxy 闭区间命中率。无效、显式拒答、OOM、异常均留在分母。只将明确的拒答标记计为拒答。首次预测和复核均使用同一评分逻辑，不因程序发现错误而回退。分开统计错误修正、原错不动、错改错（初错分母）、改坏（初对分母）、最终减初始准确率。无分母显示缺失。
- 主假设为 owl 与 v3 的 A 命中率差。按问题配对，软件层整簇自助法 10000 次 95% 百分位区间和双侧整簇符号翻转检验 20000 次，种子 2401。同图双语不拆簇。中文减英文按图配对。其余对比均为探索性，不据未校正的多重检验声称显著。分层报告语言、软件、种类、目标面积占比（0.01% 与 0.1% 分界）、截图长边（1920 和 3000 分界）。位置无法证明错误成因，默认 unknown，仅凭独立证据人工标注。
- 单题计时从已解码 PIL 截图开始，到 CUDA 同步且解析完成为止，包含缩放、编码和解码，不含读盘、冷启动、排队。峰值为 PyTorch 分配量 MiB，非整卡驻留。串行复核累加初答和复核时延及 Token，峰值取最大。吞吐按总用时，P95 取最近秩。程序触发与局部工具辅助单列，不推论内生自纠或真实环境反馈。
