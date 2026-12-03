"""
Project Oasis - AI part
Step 8: does MORE data make the model better?

Design document, section 7: "The model is not trained on our own nodes alone. It is trained on
the open data of many official stations over several years."

We test the same thing on Veldhoven (the same test period as step 5), but the model now learns from:
  A. only Veldhoven                    (like step 5)
  B. ALL Luchtmeetnet stations         (about 55x more rows)
and, when you put more years in data/raw (e.g. 2021_PM25.csv + 2021_PM10.csv), from all those years too.

The training data of every station only uses hours BEFORE the test period starts,
so the model never sees the test period (not even at another station).

This script takes a few minutes: the "all stations" forests learn from about 350 000 rows each.
"""

import time

import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

from oasis_data import (load_clean_data, available_years, make_features, make_features_all_stations,
                        rows_for_horizon, find_test_start, split_by_time, target_column,
                        INPUT_COLUMNS, HORIZONS)

STATION_ID = "NL10247"
STATION_NAME = "Veldhoven-Europalaan"

# ---------- 1. Data: every year that is in data/raw ----------
years = available_years()
years_label = str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"
print("Years found in data/raw:", years)
data = load_clean_data(years)

veldhoven = make_features(data, STATION_ID)
all_stations = make_features_all_stations(data)
print("Stations:", data["station_id"].nunique())

# the SAME test period as step 5: the newest 20% of the Veldhoven hours of the LAST year
last_year = veldhoven[veldhoven.index.year == years[-1]]
test_start = find_test_start(last_year)
print("Test period starts at:", test_start)

# ---------- 2. Train A (Veldhoven only) and B (all stations), test on Veldhoven ----------
results = []
for h in HORIZONS:
    target = target_column(h)

    # test = always Veldhoven, after test_start
    _, test = split_by_time(rows_for_horizon(veldhoven, h), test_start)
    X_test, y_test = test[INPUT_COLUMNS], test[target]

    row = {"hours_ahead": h, "baseline": mean_absolute_error(y_test, X_test["pm25"])}

    for name, source in [("veldhoven_only", veldhoven), ("all_stations", all_stations)]:
        train, _ = split_by_time(rows_for_horizon(source, h), test_start)
        X_train, y_train = train[INPUT_COLUMNS], train[target]

        linear = LinearRegression().fit(X_train, y_train)
        row[f"linear_{name}"] = mean_absolute_error(y_test, linear.predict(X_test))

        # with many rows the forest gets slow, so:
        # max_samples=0.3 -> every tree learns from a random 30% of the rows
        # min_samples_leaf=20 -> every final answer is based on at least 20 hours
        start = time.time()
        forest = RandomForestRegressor(n_estimators=150, min_samples_leaf=20, max_samples=0.3,
                                       random_state=42, n_jobs=-1)
        forest.fit(X_train, y_train)
        row[f"forest_{name}"] = mean_absolute_error(y_test, forest.predict(X_test))
        row[f"train_rows_{name}"] = len(train)

        # these forests are NOT saved: with 350 000 rows they are about 80 MB each,
        # and step 5 already saved the best model per hour
        print(f"{h}h ahead, {name}: {len(train):,} training rows, forest took {time.time() - start:.0f} s")

    results.append(row)

results = pd.DataFrame(results).set_index("hours_ahead")
results.round(3).to_csv("./data/processed/step8_results.csv")

pd.set_option("display.width", 160)
mae_columns = ["baseline", "linear_veldhoven_only", "forest_veldhoven_only",
               "linear_all_stations", "forest_all_stations"]
print("\nMAE on the Veldhoven test period (µg/m³, lower = better):")
print(results[mae_columns].round(2))
print("\nBest per hour ahead:")
print(results[mae_columns].idxmin(axis=1))

# ---------- 3. Chart ----------
fig, ax = plt.subplots(figsize=(10, 4.8))
styles = {"baseline": ("#bdc3c7", "Baseline (later = now)", "-"),
          "linear_veldhoven_only": ("#5d8aa8", "Linear Regression - Veldhoven only", "--"),
          "forest_veldhoven_only": ("#1f4e79", "Random Forest - Veldhoven only", "--"),
          "linear_all_stations": ("#5d8aa8", "Linear Regression - all stations", "-"),
          "forest_all_stations": ("#1f4e79", "Random Forest - all stations", "-")}
for column, (color, label, line) in styles.items():
    ax.plot(results.index, results[column], marker="o", color=color, linestyle=line,
            linewidth=2, label=label)
ax.set_xticks(HORIZONS)
ax.set_xlabel("Hours ahead")
ax.set_ylabel("Mean absolute error (µg/m³)")
ax.set_title(f"More training data: error on the {STATION_NAME} test period ({years_label} data)")
ax.grid(alpha=0.3)
ax.legend(loc="upper left", fontsize=9)
fig.tight_layout()
fig.savefig("./charts/step8_more_data.png", dpi=150)
plt.show()
