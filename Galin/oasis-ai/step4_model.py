"""
Project Oasis - AI part
Step 4: the first model (Linear Regression) for Veldhoven-Europalaan (NL10247).

1. Split the data: oldest 80% = train, newest 20% = test (never mixed, because it is time data)
2. Baseline: the simple guess "next hour = now"
3. Linear Regression: learns one weight per input
4. Compare both with the MAE (mean absolute error, lower = better)
5. Chart: measured vs predicted for one week of the test period
"""

import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

#  1. Load the features from step 3
df = pd.read_csv('./data/processed/veldhoven_features_2025.csv', index_col="measured_at", parse_dates=["measured_at"])

# X = inputs (what we know NOW), y = target (what we want to predict)
input_columns = ["pm25", "pm25_1h_ago", "pm25_2h_ago", "pm25_3h_ago", "pm25_24h_ago", "pm10", "hour", "day_of_week"]
X = df[input_columns]
y = df["pm25_next_hour"]

#  2. Split: oldest 80% train, newest 20% test
split = int(len(df) * 0.8)

X_train = X.iloc[:split]
X_test = X.iloc[split:]
y_train = y.iloc[:split]
y_test = y.iloc[split:]

print("Train rows:", len(X_train))
print("Test rows:", len(X_test))
print("Train ends:", X_train.index[-1])
print("Test starts:", X_test.index[0])

#  3. Baseline: "next hour = now"
baseline_guess = X_test["pm25"]
baseline_mae = mean_absolute_error(y_test, baseline_guess)

#  4. Linear Regression
model = LinearRegression()              # make an empty model
model.fit(X_train, y_train)             # TRAIN: find the best weights on the training data
predictions = model.predict(X_test)     # TEST: predict hours it has never seen
model_mae = mean_absolute_error(y_test, predictions)

print("\nBaseline MAE:", round(baseline_mae, 2), "µg/m³")
print("Model MAE:   ", round(model_mae, 2), "µg/m³")
improvement = (baseline_mae - model_mae) / baseline_mae * 100
print("The model is", round(improvement, 1), "% better than the simple guess")

# The "recipe" of the model: one weight per input
print("\nWeights of the model:")
for name, weight in zip(X_train.columns, model.coef_):
    print(f"  {name:<15} {weight:7.3f}")
print(f"  {'starting number':<15} {model.intercept_:7.3f}")

#  5. Chart: one week of the test period
week_start, week_end = "2025-11-17", "2025-11-23"
# .asfreq("h") puts the removed hours back as NaN, so the chart shows a gap there
# instead of drawing a straight line over the missing hours
real_week = y_test.loc[week_start:week_end].asfreq("h")
pred_week = pd.Series(predictions, index=y_test.index).loc[week_start:week_end].asfreq("h")

fig, ax = plt.subplots(figsize=(11, 4.5))
ax.plot(real_week.index, real_week.values, color="#1f4e79", linewidth=1.6, label="Measured PM2.5")
ax.plot(pred_week.index, pred_week.values, color="#e67e22", linewidth=1.4, linestyle="--",
        label="Predicted PM2.5 (Linear Regression, 1 hour ahead)")
ax.axhline(15, color="#c0392b", linestyle=":", linewidth=1.2, label="WHO 24-hour guideline (15 µg/m³)")
ax.set_title("Measured vs predicted PM2.5, one test week (17-23 Nov 2025) - Veldhoven-Europalaan")
ax.set_ylabel("PM2.5 (µg/m³)")
ax.grid(alpha=0.3)
ax.legend(loc="upper left")
fig.tight_layout()
fig.savefig("./charts/step4_measured_vs_predicted.png", dpi=150)
plt.show()
