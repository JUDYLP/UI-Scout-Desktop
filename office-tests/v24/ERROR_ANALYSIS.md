# 错误与未确定成因

分层子集报告。共保存 1148 条实际推理记录。F 为离线重放，不重复计数。

- android_studio_macos-000-cn · base/A，初答未命中，最终判分 invalid。
- android_studio_macos-000-cn · owl/E，初答未命中，最终判分 correct。
- eviews_windows-000-cn · owl/E，初答命中，最终判分 unknown。
- autocad_windows-000-cn · owl/B，初答未命中，最终判分 unknown。

相邻误选、语义误解、坐标精度不足需要额外证据。当前有效但未命中均标为 unknown，不能据距离分配原因。逐软件和逐配置明细见 pro01/groups.json。原始坐标仅在本地结果中提供。

| 维度 | 值 | 模型 | 命中 | 准确率 |
| --- | --- | --- | --- | --- |
| lang | cn | base | 2/26 | 7.7% |
| lang | cn | owl | 3/26 | 11.5% |
| lang | cn | v23 | 3/26 | 11.5% |
| lang | cn | v3 | 5/26 | 19.2% |
| lang | en | base | 3/26 | 11.5% |
| lang | en | owl | 2/26 | 7.7% |
| lang | en | v23 | 4/26 | 15.4% |
| lang | en | v3 | 4/26 | 15.4% |
| ui | icon | base | 0/24 | 0.0% |
| ui | icon | owl | 0/24 | 0.0% |
| ui | icon | v23 | 0/24 | 0.0% |
| ui | icon | v3 | 0/24 | 0.0% |
| ui | text | base | 5/28 | 17.9% |
| ui | text | owl | 5/28 | 17.9% |
| ui | text | v23 | 7/28 | 25.0% |
| ui | text | v3 | 9/28 | 32.1% |
| category | CAD | base | 0/8 | 0.0% |
| category | CAD | owl | 0/8 | 0.0% |
| category | CAD | v23 | 0/8 | 0.0% |
| category | CAD | v3 | 0/8 | 0.0% |
| category | Creative | base | 0/14 | 0.0% |
| category | Creative | owl | 0/14 | 0.0% |
| category | Creative | v23 | 0/14 | 0.0% |
| category | Creative | v3 | 0/14 | 0.0% |
| category | Dev | base | 4/10 | 40.0% |
| category | Dev | owl | 4/10 | 40.0% |
| category | Dev | v23 | 5/10 | 50.0% |
| category | Dev | v3 | 6/10 | 60.0% |
| category | OS | base | 1/6 | 16.7% |
| category | OS | owl | 0/6 | 0.0% |
| category | OS | v23 | 0/6 | 0.0% |
| category | OS | v3 | 1/6 | 16.7% |
| category | Office | base | 0/6 | 0.0% |
| category | Office | owl | 0/6 | 0.0% |
| category | Office | v23 | 2/6 | 33.3% |
| category | Office | v3 | 2/6 | 33.3% |
| category | Scientific | base | 0/8 | 0.0% |
| category | Scientific | owl | 1/8 | 12.5% |
| category | Scientific | v23 | 0/8 | 0.0% |
| category | Scientific | v3 | 0/8 | 0.0% |
| area_bin | larger | base | 2/4 | 50.0% |
| area_bin | larger | owl | 2/4 | 50.0% |
| area_bin | larger | v23 | 1/4 | 25.0% |
| area_bin | larger | v3 | 3/4 | 75.0% |
| area_bin | small | base | 3/36 | 8.3% |
| area_bin | small | owl | 3/36 | 8.3% |
| area_bin | small | v23 | 6/36 | 16.7% |
| area_bin | small | v3 | 6/36 | 16.7% |
| area_bin | tiny | base | 0/12 | 0.0% |
| area_bin | tiny | owl | 0/12 | 0.0% |
| area_bin | tiny | v23 | 0/12 | 0.0% |
| area_bin | tiny | v3 | 0/12 | 0.0% |
| display | 1921-3000 | base | 1/24 | 4.2% |
| display | 1921-3000 | owl | 3/24 | 12.5% |
| display | 1921-3000 | v23 | 3/24 | 12.5% |
| display | 1921-3000 | v3 | 4/24 | 16.7% |
| display | >3000 | base | 4/28 | 14.3% |
| display | >3000 | owl | 2/28 | 7.1% |
| display | >3000 | v23 | 4/28 | 14.3% |
| display | >3000 | v3 | 5/28 | 17.9% |

# 统一 960 配置的错误分解

| 模型 | 任务 | 命中 | 有效点未中 | 格式无效 | 其中四整数列表 | 拒答或其他 | 有效点内命中率 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3-VL-2B | 52 | 5 | 18 | 29 | 29 | 0 | 21.7% |
| UI-Scout v3 | 52 | 9 | 43 | 0 | 0 | 0 | 17.3% |
| GUI-Owl 2B | 52 | 5 | 47 | 0 | 0 | 0 | 9.6% |

四整数列表是格式无效的子集，未重新解码或重新评分。各模型有效输出的题目集合不同，有效点内命中率仅用于诊断。

人工对照原图确认，PyCharm 中文例的复核点位于另一处 Add new run configuration… 链接。无法确认功能等价，保持原标注与计分。Linux 清空垃圾箱例的首答在控件上方，不能仅凭几何距离断言错误原因。
