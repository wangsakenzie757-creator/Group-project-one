"""
Project Oasis - AI part
Step 5: predict 1 to 6 hours ahead, and compare 3 ways of predicting.

For every hour ahead (1, 2, ... 6) we train a separate model (design document, section 6:
"one model for each hour ahead, so six models for six hours"), and compare:
  1. Baseline:          "PM2.5 later = PM2.5 now" (no AI)
  2. Linear Regression: one weight per input (simple, easy to explain)
  3. Random Forest:     many decision trees that vote (can learn curves and combinations)

The best model per hour (lowest error on the test period) is saved in models/,
and models/best_models.csv says which file belongs to which hour.
Design rule: Random Forest is only used if it is MORE accurate than Linear Regression.
"""

import joblib
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

from oasis_data import (load_clean_data, make_features, rows_for_horizon, find_test_start,
                        split_by_time, target_column, INPUT_COLUMNS, HORIZONS)

STATION_ID = "NL10247"                 # Veldhoven-Europalaan
STATION_NAME = "Veldhoven-Europalaan"
YEARS = [2025]                         # step 8: add more years here when their files are in data/raw
DATA_VERSION = f"{STATION_ID}_{YEARS[0]}-{YEARS[-1]}"   # which data the models learned from

# ---------- 1. Data ----------
data = load_clean_data(YEARS)
features = make_features(data, STATION_ID)
test_start = find_test_start(features)
print("Test period starts at:", test_start)

# ---------- 2. Train and test every horizon ----------
results = []                           # one row per horizon with the 3 errors
test_predictions = {}                  # predictions of the best model, used for the charts
best_models = []                       # which model file is used for which hour

for h in HORIZONS:
    target = target_column(h)
    rows = rows_for_horizon(features, h)
    train, test = split_by_time(rows, test_start)

    X_train, y_train = train[INPUT_COLUMNS], train[target]
    X_test, y_test = test[INPUT_COLUMNS], test[target]

    # 1. baseline: "later = now"
    baseline_mae = mean_absolute_error(y_test, X_test["pm25"])

    # 2. Linear Regression
    linear = LinearRegression()
    linear.fit(X_train, y_train)
    linear_mae = mean_absolute_error(y_test, linear.predict(X_test))

    # 3. Random Forest
    #    n_estimators=300   -> 300 trees vote together
    #    min_samples_leaf=5 -> every final answer is based on at least 5 hours (less overfitting)
    #    random_state=42    -> the same result every run
    #    n_jobs=-1          -> use all processor cores (faster)
    forest = RandomForestRegressor(n_estimators=300, min_samples_leaf=5,
                                   random_state=42, n_jobs=-1)
    forest.fit(X_train, y_train)
    forest_pred = forest.predict(X_test)
    forest_mae = mean_absolute_error(y_test, forest_pred)
    linear_pred = linear.predict(X_test)

    results.append({"hours_ahead": h, "baseline": baseline_mae,
                    "linear_regression": linear_mae, "random_forest": forest_mae,
                    "train_rows": len(train), "test_rows": len(test)})

    # pick the best model for this horizon
    if forest_mae < linear_mae:
        best_name, best_model, best_pred = "random_forest", forest, forest_pred
    else:
        best_name, best_model, best_pred = "linear_regression", linear, linear_pred

    # keep the predictions of the best model (index = the moment the prediction is MADE)
    test_predictions[f"predicted_in_{h}h"] = pd.Series(best_pred, index=test.index)

    # save the best model; the file name says the method, the data and the hour ahead
    model_file = f"./models/{best_name}_{DATA_VERSION}_{h}h.joblib"
    joblib.dump(best_model, model_file)
    best_models.append({"hours_ahead": h, "method": best_name, "file": model_file})
    print(f"{h} hour(s) ahead: best = {best_name}")

# ---------- 3. Results table ----------
results = pd.DataFrame(results).set_index("hours_ahead")
pd.set_option("display.width", 120)
print("\nMAE per hour ahead (µg/m³, lower = better):")
print(results.round(2))

improvement = (results["baseline"] - results[["linear_regression", "random_forest"]].min(axis=1)) \
    / results["baseline"] * 100
print("\nBest model vs baseline (% less error):")
print(improvement.round(1))

results.round(3).to_csv("./data/processed/step5_results.csv")
pd.DataFrame(best_models).to_csv("./models/best_models.csv", index=False)

# Save the test period (measured + predicted) for the charts in step 7
test_table = features.loc[features.index >= test_start, ["pm25"]].copy()
for name, series in test_predictions.items():
    test_table[name] = series
test_table.to_csv("./data/processed/step5_test_predictions.csv")

# ---------- 4. Chart: error per hour ahead ----------
fig, ax = plt.subplots(figsize=(9, 4.8))
width = 0.27
x = results.index.to_numpy()
ax.bar(x - width, results["baseline"], width, color="#bdc3c7", label="Baseline (later = now)")
ax.bar(x, results["linear_regression"], width, color="#5d8aa8", label="Linear Regression")
ax.bar(x + width, results["random_forest"], width, color="#1f4e79", label="Random Forest")
ax.set_xticks(x)
ax.set_xticklabels([f"{h} h" for h in x])
ax.set_xlabel("Hours ahead")
ax.set_ylabel("Mean absolute error (µg/m³)")
ax.set_title(f"Prediction error per hour ahead - test period - {STATION_NAME}")
ax.grid(alpha=0.3, axis="y")
ax.legend(loc="upper left")
fig.tight_layout()
fig.savefig("./charts/step5_error_per_hour_ahead.png", dpi=150)
plt.show()
