# Project Oasis – AI part (PM2.5 prediction)

This folder contains the AI part of Project Oasis: a model that **predicts PM2.5 (fine dust) for the next 1 to 6 hours**, a **warning model** for air above the WHO guideline, and the **charts for the website**.

The model is trained on open data from **Luchtmeetnet (RIVM)**, the Dutch national air quality network. The first version uses station **Veldhoven-Europalaan (NL10247)**, the closest station to Eindhoven that measures PM2.5.

---

## 1. Setup

1. Open the `oasis-ai` folder in PyCharm (or any Python IDE).
2. Create a virtual environment (`.venv`) with Python 3.11 or newer.
3. Install the libraries:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Make sure the **working directory** of every run is the `oasis-ai` folder
   (PyCharm: *Run → Edit Configurations → Working directory*). All paths in the scripts start from there.

## 2. Get the data (not on GitHub)

The data files are too big for GitHub, so they are listed in `.gitignore`. Download them yourself:

1. Go to <https://data.rivm.nl/data/luchtmeetnet/Vastgesteld-jaar/2025/>
2. Download `2025_PM25.csv` and `2025_PM10.csv`
3. Put both files in `data/raw/` (do **not** open and save them in Excel first)

The folders `data/`, `models/` and `.venv/` are created on your own computer and are never pushed.

## 3. Run the scripts in this order

| Script | What it does | Output |
|---|---|---|
| `step1_test_setup.py` | Checks that Python and the libraries work (fake data) | `charts/step1_test_chart.png` |
| `step2_load_data.py` | Loads and cleans the RIVM files (negative values → 0), joins PM2.5 and PM10, first chart | `data/processed/luchtmeetnet_2025_clean.csv`, `charts/step2_year_daily_mean.png` |
| `step3_features.py` | Builds the model inputs for Veldhoven (PM2.5 1/2/3/24 hours ago, PM10, hour, day of the week) | `data/processed/veldhoven_features_2025.csv` |
| `step4_model.py` | First model: Linear Regression vs the simple guess, 1 hour ahead | `charts/step4_measured_vs_predicted.png` |
| `step5_horizons.py` | One model per hour ahead (1–6), Linear Regression vs Random Forest; saves the best model per hour | `models/`, `models/best_models.csv`, `charts/step5_error_per_hour_ahead.png` |
| `step6_warning.py` | Warning model: will PM2.5 be above 15 µg/m³? | `charts/step6_warning_scores.png` |
| `step7_website_charts.py` | Interactive Plotly charts for the website | `charts/step7_website_node_chart.html`, `charts/step7_test_period_chart.html` |
| `step8_more_data.py` | Trains on **all** stations (and all years in `data/raw`) and compares | `charts/step8_more_data.png` (takes a few minutes) |

**Step 5 must run before steps 6 and 7**, because they use the models and predictions that step 5 saves.

`oasis_data.py` is a helper file with the loading and feature functions that steps 5–8 share. It is not run by itself.

## 4. How the model is tested

- **Train** = the oldest 80% of the hours (January – 12 October 2025)
- **Test** = the newest 20% (12 October – December 2025), hours the model has **never seen**
- The data is never mixed randomly, because then the model would learn from the future.
- **MAE** (mean absolute error) = how many µg/m³ the prediction is wrong on average. Lower = better.
- **Baseline** = the simple guess "later = now". A model is only useful if it beats this.

## 5. Results (Veldhoven-Europalaan, test period)

### Prediction error per hour ahead (MAE in µg/m³)

| Hours ahead | Baseline | Linear Regression | Random Forest | Best vs baseline |
|---|---|---|---|---|
| 1 | 2.07 | **1.96** | 2.01 | 5.3% less error |
| 2 | 2.57 | **2.39** | 2.52 | 6.7% |
| 3 | 2.92 | **2.64** | 2.92 | 9.8% |
| 4 | 3.15 | **2.82** | 3.22 | 10.4% |
| 5 | 3.41 | **3.07** | 3.54 | 10.0% |
| 6 | 3.63 | **3.27** | 3.82 | 9.9% |

- **Linear Regression is the chosen model** for all 6 hours. Random Forest was not more accurate (design rule: only switch to Random Forest if it is clearly better).
- Random Forest cannot predict values outside what it saw in training, and the test period (winter) was dirtier than most of the training period.
- The error grows the further ahead we predict, which is why the model stops at 6 hours.

### Warning for PM2.5 above 15 µg/m³ (Random Forest classifier)

| Hours ahead | Recall (unhealthy hours that got a warning) | Precision (warnings that were right) |
|---|---|---|
| 1 | 87% | 57% |
| 3 | 78% | 47% |
| 6 | 70% | 39% |

The classifier catches far more unhealthy hours than the baseline (66% at 1 hour ahead), but gives more false alarms. For a health warning, a missed unhealthy hour is worse than a false alarm.

### More training data (step 8)

Training on **all 56 stations** (about 350 000 rows instead of 5 400) did **not** make the Veldhoven predictions better. This suggests the limit is not the amount of data but the **inputs**: further ahead, PM2.5 depends on the weather, which the model does not know yet.

## 6. Limits

- One station and one year (2025); 603 hours (7%) of that year are missing.
- No weather inputs, so the model reacts about one hour late to sudden changes.
- Trained on official equipment; our own SPS30 sensors read slightly differently (calibration needed).
- Very high values (fireworks, fires) are rare in the data, so the model predicts them too low.

## 7. Next steps

1. Add **KNMI weather data** (wind, rain, temperature, humidity) as inputs.
2. Add **more years**: put e.g. `2024_PM25.csv` + `2024_PM10.csv` in `data/raw`; step 8 finds them automatically (in step 5, add the year to `YEARS`).
3. Connect to the **MySQL database**: read from `measurements`, write to `predictions` every hour.
4. **Train the model again** with the data of our own nodes, once they have measured for a few weeks.

## 8. Folder structure

```
oasis-ai/
├── data/
│   ├── raw/          ← RIVM files (download yourself, never changed)
│   └── processed/    ← cleaned data, features and results
├── charts/           ← all charts (.png and .html)
├── models/           ← saved models (.joblib)
├── oasis_data.py     ← shared helper functions
├── step1 ... step8   ← the scripts, run in order
├── requirements.txt
└── README.md
```
