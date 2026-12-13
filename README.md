# AgeUI-Sim

AgeUI-Sim uses NumPy and offline Edge hit testing to estimate how hand tremor, target size and text contrast affect pointing errors. It compares the same interface before and after a generated CSS patch.

**Scope.** The timing coefficients, tremor amplitude and penalty weights are simulation assumptions. They have not been calibrated against human participants.

## Reproduce the benchmark

Use Python 3.14, Node.js 24 and Microsoft Edge. Run these PowerShell commands from the repository root. Installation requires network access unless the dependencies are already available. The benchmark runs offline.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install numpy==2.3.4 pytest==9.2.0
npm install --no-save --no-package-lock --no-audit --no-fund playwright@1.64.1

python -m pytest -q
python -O -m pytest -q
python ageui.py fixtures/high.html runs/high
python ageui.py fixtures/fixed.html runs/fixed
```

By default, Node resolves the project’s `playwright` package and Playwright opens the installed `msedge` channel. For a custom installation, set `AGEUI_PLAYWRIGHT` to the module entry or `AGEUI_EDGE` to the browser executable. For offline installation, add `--no-index --find-links ./wheels` to pip with local wheels and `--offline` to npm with a populated cache. See `python ageui.py --help` for seed, trial count, frequency, amplitude, noise, offsets and weights.

**Output protection.** Choose a new directory inside the repository for every run. Any existing destination, even an empty directory, raises `FileExistsError` before input loading or browser launch. Exclusive directory and file creation also guard against collisions during the run.

Each run writes a self-contained `report.html` with a screenshot and interactive click overlay, `metrics.json` with parameters, Edge version and per-control results, and `accessibility_patch.css`. The patch groups selectors for minimum dimensions, margins and black or white text. It is empty when no rules are needed. Retest constrained layouts and custom controls.

## Inputs and limits

- Use trusted static `.html` or `.htm` files inside the repository. Use inline styles or a sibling stylesheet linked as `<link rel="stylesheet" href="name.css">`. Page scripts, frames and external requests are blocked.
- Edge starts at 1000 × 560 CSS px and expands vertically to fit the initial document height. The main document is scanned once. `elementFromPoint` classifies virtual clicks without navigation or form submission. Review occlusion, nested scrolling, mixed text styles and dynamic content separately.
- Foreground and background colors are alpha-composited over a white base. Images, gradients and group opacity can leave contrast unknown. WCAG text contrast is `R = (L_light + 0.05)/(L_dark + 0.05)` using relative luminance. Threshold `T` is 4.5 for regular text and 3 for large text. A short side below 44 CSS px or a nearest rectangle gap below 8 CSS px triggers a project warning.

## Model

Keep DOM order fixed for paired runs. Each control has a random stream keyed by seed and DOM index. Let `C` be the target center, `D` its distance from the top-left origin, `W` its shorter side and `ws, wc` the size and contrast weights. Positions are in CSS px and time in seconds. Normal distributions below use standard deviation.

```text
I = log2(1 + D/W)
t = max(0.05, 0.10 + 0.09 I + Normal(0, 0.04))
s = max(0, 1 − W/44)
c = max(0, 1 − R/T)                       (0 if unknown)
σ = noise × √(1 + I/8) × (1 + ws × s + wc × c)
P_axis = C_axis + offset_axis + amplitude × sin(2π f t + φ_axis) + Normal(0, σ)
```

Each trial samples one uniform frequency `f` (default 4–8 Hz), independent uniform phases on [0, 2π) and independent axis noise. Random phases mean higher frequencies need not increase the aggregate miss rate.

A miss includes any click outside the intended control. A wrong-neighbor click hits another scanned control and counts as a miss. The page score averages control scores equally. Brackets denote binary indicators.

```text
friction = 100 × (miss_rate + wrong_neighbor_rate + ws × [s > 0] + wc × [c > 0])
               / (2 + ws + wc)
```

## Paired benchmark

The fixtures differ only by one stylesheet link. Tests compare the linked patch byte for byte with fresh output. With seed 20261212, 18 controls and 200 trials each, the reference run yielded 1,112 → 8 misses and 91 → 0 wrong-neighbor clicks. Tests require over 50% relative reduction in each outcome and a two-sided exact McNemar p < 0.001, paired by control and trial. These results apply only to this simulation. Browser and font differences can change geometry.

## 中文要点

仅审计仓库内可信静态页面。每次指定全新输出目录，已有空目录也会被拒绝。漏点包含误触，摩擦分对误触额外计权。模型参数未经真人标定，样例结果仅反映当前仿真条件。
