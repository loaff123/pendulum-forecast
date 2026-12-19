# Validation notes

## Measurements and forecasts

The Git blob IDs of all three cleaned files, the length metadata and the accompanying license matched the [pinned upstream tree](https://github.com/EnzeXu/Damped_Pendulum_Dataset/tree/cbf82673641ecd65e902ad5c38a048387649a2a0). Each CSV has 6,000 finite rows at 100 Hz, from 0.00 through 59.99 s. No missing rows or duplicate times were found.

| Trial | Peak flags | Estimated zero (rad) | Correlation of dθ/dt with ω | Velocity RMSE (rad/s) |
|---|---:|---:|---:|---:|
| 1 | 118 | +0.0015 | 0.999438 | 0.05345 |
| 2 | 117 | −0.0015 | 0.999648 | 0.05266 |
| 3 | 118 | +0.0020 | 0.999421 | 0.05336 |

The zero estimate is the median midpoint of consecutive opposite extrema. A magnitude above 0.005 rad raises a flag. The velocity check uses centered angle differences divided by elapsed seconds at the 5,998 interior timestamps. These whole-record diagnostics serve quality control only. The input to the fit remains unchanged.

- Noiseless, single-law synthetic data recovered k within 10⁻⁶ relative tolerance and b or c within 10⁻⁵. Those cases check identifiability within each assumed family. On sensor data the two damped laws share one estimate of k.
- Replacing every angle, angular velocity and peak flag at or after t = 20 s on trial 1 and after t = 0 on the other trials with NaN left the fitted values and every simulated state exactly unchanged. Test the estimator directly because the separate data audit correctly rejects NaN.
- For E = ω²/2 + k(1 − cos θ), the maximum relative drift without drag was below 6 × 10⁻¹¹. With drag, final energies were 12.58% to 21.85% of the initial values. DOP853 relative and absolute tolerances were 10⁻¹¹ and 10⁻¹³. Reintegrating and refitting at 10⁻¹³ and 10⁻¹⁵ changed any predicted angle by less than 0.000002°.
- The independent [RK4 audit](../tests/test_artifact.py) starts at 0.050 rad and −3.508 rad/s from [trial 1](../data/cleaned_data/len1_cond2_1.csv). It takes ten 1 ms steps per sample with k and b frozen, converts each forecast to degrees and sums absolute differences against the converted CSV angles at indices 2000 through 5999. Dividing by 4,000 gives **3.287362°**, which rounds to the **3.29°** shown under Linear. Across all nine series the maximum disagreement with the cache is below 0.0000005°.
- Two complete numerical builds produced byte-identical summary, diagnostics, trajectory export and display files on the same environment. Floating point results may vary slightly across platforms.

## Demo checks

The local suite ran in a Python 3.12 virtual environment with Chromium. The [desktop](desktop.png) and [mobile](mobile.png) screenshots show actual browser output at 1440×900 and 390×844. The browser tests serve the static files under `/pendulum-forecast/` in new contexts with no sign-in.

The tests cover the first replay frame at 20.00 s, motion and pause, seeking across the boundary, keyboard steps, all nine trial and law combinations, translations, reset and the poor-forecast shortcut. They check the two arm rotations, numerical labels, forecast MAE and every vertex of the measured, simulated, signed error, peak and timing plots. Requests outside the site, failures and console errors fail the local checks.

An early inspection found an invalid negative SVG width when a previously closed plot opened before layout. The renderer now defers drawing at zero size and observes the expanded panel. The first mobile layout put most of the chart below the fold. The revised layout fits the plot and controls in 844 px. The full suite passed after both fixes. The test browser blocked direct `file://` navigation, so screenshots and checks used HTTP.

For deployment verification use the public URL mode in [the release guide](DEPLOY.md). The local test alone cannot establish public availability.

## Public release

The first [Actions run](https://github.com/loaff123/pendulum-forecast/actions/runs/50469734910) built the artifact but deployment returned HTTP 404 while Pages was disabled. The GitHub integration returned 403 for enabling Pages directly. Publishing only the reviewed static output to the dedicated gh-pages branch enabled branch-based deployment. The [Pages run](https://github.com/loaff123/pendulum-forecast/actions/runs/50469819029) succeeded at commit [e38959c](https://github.com/loaff123/pendulum-forecast/commit/e38959c04352a966e9226b105213bf2cca1c03c9). The main workflow now verifies the build and numerical cache separately.

GitHub reported the site public and built. Fresh signed-out Chromium contexts opened [the project URL](https://loaff123.github.io/pendulum-forecast/) at 1440×900 and at 390×844 with mobile and touch emulation. All three public test cases passed, including the demo-to-source and README-to-demo links. The screenshots above were captured again from the live site. Browser coverage is limited to Chromium, with no physical handset test. The final static build matched all 14 files in the deployed commit byte for byte.
