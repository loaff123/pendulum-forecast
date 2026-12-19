# Pendulum prediction

[Interactive demo](https://loaff123.github.io/pendulum-forecast/) · [Mobile screenshot](docs/mobile.png) · [简体中文](#简体中文)

**Can 20 seconds predict the next 40?** On trial 1, linear drag brought the average miss down from **24.77°** to **3.29°**. On the two independent repeats its error rose to **15.72°** and **9.39°**. A good fit on one run gives limited confidence about the timing of the next.

![Opening view of the sensor dot, model ring and the 20-second boundary](docs/desktop.png)

## Try it

The demo opens paused at 37.50 s in trial 1. Without drag, the model puts the bob on the wrong side of the pivot. Select **Linear** to see how much of the gap closes. **Predict the rest** starts playback at 20.00 s. Switching trials keeps the current time. Switch to 中文 without losing the model, playback position or chart settings.

- Drag the chart to seek. Use **Space** to play or pause when the chart has focus, **P** to replay the forecast and **R** to reset. Left and right step 0.01 s, or 1 s with Shift. Home and End jump to the ends of the focused slider.
- The solid dot shows a sensor reading. The ring shows a precomputed simulation. The instantaneous difference is absolute. **Show error** plots the signed difference, prediction minus measurement.
- Open **Amplitude decay & timing drift** to separate peak height from delay. Open **Data & method** and choose **Inspect this moment** for an example where both go wrong.

## What held up

Each cell gives **MAE / RMSE**, in degrees. For a common comparison, each row uses the 4,000 timestamps from 20.00 through 59.99 s. Only trial 1 contributed to training.

| Trial | No drag | Linear | Quadratic |
|---|---:|---:|---:|
| 1 · held-out tail | 24.77 / 27.89 | **3.29 / 3.83** | 5.26 / 6.24 |
| 2 · independent | 33.33 / 38.08 | 15.72 / 17.57 | **9.97 / 11.41** |
| 3 · independent | 26.11 / 29.72 | **9.39 / 10.54** | 10.18 / 11.51 |

The full independent runs exclude only the initial sample at t = 0. Each row below uses 5,999 timestamps.

| Trial | No drag | Linear | Quadratic |
|---|---:|---:|---:|
| 2 | 28.23 / 34.22 | 12.35 / 15.01 | 7.40 / 9.49 |
| 3 | 21.03 / 25.66 | 7.58 / 9.08 | 7.92 / 9.72 |

**A poor interval.** In trial 2 with linear drag, the worst nonoverlapping five-second block after the cutoff was [40, 45) s, with 16.81° MAE. The sensor marked a 17.07° peak at 39.78 s. The model reached 22.64° at 40.01 s. It lost too little amplitude and ran about 0.23 s late. At 40.12 s it predicted +17.18° while the sensor read −9.91°, a 27.09° miss. The peak chart pairs complete positive swings by cycle number and uses the midpoint of a flat maximum, which can differ slightly from the recorded peak flag.

**A counterexample.** Increase just the shared restoring coefficient by 1% without refitting. Linear drag's first-second MAE on trial 1 changes only from 1.33° to 1.54°, but the forecast error rises from 3.29° to 8.41°. That same change *improves* the other two forecasts to 3.57° and 3.62°. This sensitivity check never enters training or model selection. The evidence covers three runs, one pendulum length and one baffle.

<details>
<summary>How the model was fitted and checked</summary>

Work in seconds and radians. The ODE is θ′ = ω and ω′ = −k sin(θ) − D(ω), with D equal to 0, bω or c|ω|ω. The source lists L = 0.236 m and approximate local g = 9.799 m/s². The starting k = g/L is 41.52119 s⁻². A real pendulum's mass distribution affects its period. With g held fixed the fitted k implies a simple-pendulum equivalent length of 0.24648 m. The trajectory identifies the ratio, so it cannot determine both g and L independently.

1. Read the cleaned data unchanged. Every model takes the same initial angle and angular velocity from the first row of its own trial. There is no smoothing, offset correction or initialization window beyond that sample.
2. Fit only trial 1, 0 ≤ t < 20 s. Bounded [least squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html) minimizes the concatenated, equally weighted angular residuals of the linear and quadratic models. One k is shared and then used for the no-drag baseline. The search covers 80% to 120% of nominal k, and [0, 1] for both drag coefficients, starting at b = 0.05 and c = 0.02.
3. Freeze k = 39.75622848 s⁻², b = 0.03466677 s⁻¹ and c = 0.01275202 rad⁻¹. [SciPy solve_ivp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html) integrates each entire trial in a single DOP853 solve, without restarting at 20 s. The 100 Hz grid specifies output times. The integrator adapts its internal step.
4. For each scored window, MAE is the mean of |prediction − observation|. RMSE is the square root of the mean squared difference. Convert angles to degrees before reporting. A separate implementation reads the input CSVs, uses the fitted parameters with fixed-step RK4 at 1 ms, and verifies all 54,000 predicted angles and 15 score rows. It reproduces trial 1 linear MAE of 3.287362°, displayed as 3.29°.

Read the [validation notes](docs/VALIDATION.md), [diagnostics](results/diagnostics.json) and [full precision scores](results/metrics.csv). The [browser cache](web/trajectories.json) stores measured and predicted degrees to nine decimal places. Scores on screen are calculated from that cache.

</details>

## Run and test

Use Python 3.12 and a project virtual environment. Run these commands from the project root. The static build uses only the standard library. The numerical work and browser tests use [pinned packages](requirements.txt).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pendulum
python build.py
python -m pytest -q
python tests/test_artifact.py
python -m http.server 3000 --directory dist
```

Visit [the local demo](http://localhost:3000/). If system Chromium is available on the PATH, the browser tests can use it instead of downloading a browser. To view the cached results without SciPy, just run `python3 build.py` and the server command. The site loads only relative local files.

`python -m pendulum` regenerates the JSON cache, both summary files and `results/trajectories.csv`. The latter contains one row per trial, law and timestamp with measured angle, prediction and signed error. This 54,000-row export is reproducible and excluded from Git. [Publishing and signed-out checks](docs/DEPLOY.md) cover only the static `dist/` output.

## Data, changes and reuse

[Enze Xu and colleagues' Damped Pendulum Dataset](https://github.com/EnzeXu/Damped_Pendulum_Dataset/tree/cbf82673641ecd65e902ad5c38a048387649a2a0) supplies three repeated runs of air resistance plus a small paper baffle. The [length metadata](data/pendulum_length.json), [three cleaned CSVs](data/cleaned_data) and [Apache 2.0 license](data/LICENSE) are unchanged. The sensor is a PASCO PS-3220. The [upstream column names](https://github.com/EnzeXu/Damped_Pendulum_Dataset/blob/cbf82673641ecd65e902ad5c38a048387649a2a0/column_names.py) give seconds, radians and rad/s. The binary peak flags were computed upstream. Positive angles are drawn to the right, and positive velocity increases angle. The physical camera orientation is unspecified.

This project adds the audits, joint fit, three ODE forecasts, held-out scoring, sensitivity study, tests, degree conversion and bilingual SVG replay. See [NOTICE](NOTICE) for attribution and changes. Cite Xu, Tran, Zhao, Wang, Huai and Shao, [*Identifying Invariant Physical Dynamics Across Multiple Environments*](https://openreview.net/forum?id=xvQYvYEGhj), TMLR (2026). The local [DM Sans](web/fonts/dm-sans-OFL.txt) and [Newsreader](web/fonts/newsreader-OFL.txt) subsets use SIL OFL 1.1. The original project code and screenshots have no separate open-source license. Please ask the owner before redistributing them.

---

## 简体中文

[交互演示](https://loaff123.github.io/pendulum-forecast/) · [手机截图](docs/mobile.png) · [完整指标](results/metrics.csv)

**用 20 秒的数据，能预测接下来的 40 秒吗？** 在实验 1 中，线性阻力模型把平均绝对误差从 24.77° 降到 **3.29°**。但在两次独立实验中，误差分别为 15.72° 和 9.39°。实验 2 的二次阻力模型表现更好，误差为 9.97°。结论只适用于这里的摆长、挡板和三次实验。

页面默认暂停在实验 1 的 37.50 秒。实心点为传感器读数，圆环为预先算好的预测。点击 **Linear** 切换至线性阻力。选择 **中文** 会保留当前状态。点击 **预测后 40 秒** 从第 20 秒开始回放，拖动图表可定位。聚焦图表后按空格键播放或暂停，P 键回放，R 键重置，左右方向键每次移动 0.01 秒，按住 Shift 每次移动 1 秒。

**方法与验证。** 以秒和弧度计算，只用实验 1 的前 2,000 条记录（不含第 20 秒）拟合共享的 k 及两个非负阻力系数。每次实验只用自身首行的角度和角速度初始化，之后不再校正。假定 g = 9.799 米/秒²，拟合结果对应有效摆长 0.24648 米。仅凭轨迹无法分别确定 g 和 L。上方第一张表按 20.00 至 59.99 秒的 4,000 个采样点统计平均绝对误差和均方根误差，第二张表统计两次独立实验去掉首行后的 5,999 个采样点。独立的 RK4 积分复算得到实验 1 线性阻力模型误差 3.287362°。

**误差与反例。** 在实验 2 的第 40 至 45 秒，线性模型峰值偏高且滞后约 0.23 秒，区间平均绝对误差为 16.81°。展开“实验数据与预测方法”即可跳转至 40.12 秒。把 k 提高 1% 而不重新拟合，实验 1 的预测误差升至 8.41°，另外两次却降至 3.57° 和 3.62°。这项敏感性分析未用于选择参数。

**复现与使用。** 按上方 [Run and test](#run-and-test) 命令建立 Python 3.12 虚拟环境、生成数据、构建静态页面并运行测试。`python -m pendulum` 同时导出逐时刻的观测值、预测值和有符号误差。原始输入为Enze Xu 等人的[单摆数据集](https://github.com/EnzeXu/Damped_Pendulum_Dataset/tree/cbf82673641ecd65e902ad5c38a048387649a2a0)中摆长 0.236 米、带小纸挡板的三次实验。CSV 和摆长文件保持原样，遵循 Apache 2.0 许可。项目新增数据检查、模型拟合、预测、测试和双语可视化。字体遵循 SIL OFL 1.1。项目原创代码与截图未单独授予开源许可，重新发布前请联系所有者。详见 [NOTICE](NOTICE) 和[验证记录](docs/VALIDATION.md)。
