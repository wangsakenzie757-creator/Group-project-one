"""
Project Oasis - AI part
Step 6: the warning model - will PM2.5 be ABOVE the WHO guideline (15 µg/m³)?

This is not a number but a YES / NO question (classification instead of regression).
For every hour ahead (1-6) we compare 3 ways to warn:
  1. Baseline:            "it will be above 15 if it is above 15 now"
  2. From the step 5 model: predict the number, warn if the number is above 15
  3. Random Forest classifier: a model trained only on the question "above 15: yes or no?"

How we judge a warning system (on the test period):
  - recall    = of all hours that REALLY were above 15, how many did we warn for?  (missed = bad)
  - precision = of all warnings we gave, how many were right?                     (false alarm = bad)
  - F1        = one number that combines both (the higher, the better)
"""

import joblib
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import recall_score, precision_score, f1_score, confusion_matrix

from oasis_data import (load_clean_data, make_features, rows_for_horizon, find_test_start,
                        split_by_time, target_column, INPUT_COLUMNS, HORIZONS, WHO_LIMIT)

STATION_ID = "NL10247"
STATION_NAME = "Veldhoven-Europalaan"
YEARS = [2025]

data = load_clean_data(YEARS)
features = make_features(data, STATION_ID)
test_start = find_test_start(features)
best_models = pd.read_csv("./models/best_models.csv").set_index("hours_ahead")   # from step 5

results = []
for h in HORIZONS:
    rows = rows_for_horizon(features, h)
    train, test = split_by_time(rows, test_start)
    X_train, X_test = train[INPUT_COLUMNS], test[INPUT_COLUMNS]

    # the YES/NO answer: True when PM2.5 in h hours is above the WHO guideline
    y_train = train[target_column(h)] > WHO_LIMIT
    y_test = test[target_column(h)] > WHO_LIMIT

    # 1. baseline: above 15 now -> warn
    baseline_warn = X_test["pm25"] > WHO_LIMIT

    # 2. the number model from step 5: warn if the predicted number is above 15
    number_model = joblib.load(best_models.loc[h, "file"])
    number_warn = number_model.predict(X_test) > WHO_LIMIT

    # 3. Random Forest classifier
    #    class_weight="balanced": only about 1 in 5 hours is above 15, so the model would
    #    learn to just say "no" all the time; "balanced" makes the rare "yes" hours count more
    classifier = RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
                                        class_weight="balanced", random_state=42, n_jobs=-1)
    classifier.fit(X_train, y_train)
    classifier_warn = classifier.predict(X_test)
    joblib.dump(classifier, f"./models/warning_classifier_{STATION_ID}_{YEARS[0]}-{YEARS[-1]}_{h}h.joblib")

    for method, warn in [("baseline", baseline_warn), ("number_model", number_warn),
                         ("classifier", classifier_warn)]:
        results.append({"hours_ahead": h, "method": method,
                        "recall": recall_score(y_test, warn),
                        "precision": precision_score(y_test, warn),
                        "f1": f1_score(y_test, warn),
                        "hours_above_15": int(y_test.sum())})

    # confusion matrix for 3 hours ahead (a warning 3 hours before is useful for people)
    if h == 3:
        cm = confusion_matrix(y_test, classifier_warn)
        print("\nClassifier, 3 hours ahead - confusion matrix:")
        print(f"  correct 'no warning' : {cm[0, 0]:5d}    false alarms: {cm[0, 1]:5d}")
        print(f"  missed               : {cm[1, 0]:5d}    correct warnings: {cm[1, 1]:5d}")

results = pd.DataFrame(results)
results.round(3).to_csv("./data/processed/step6_results.csv", index=False)

pd.set_option("display.width", 120)
print("\nWarning results on the test period (higher = better):")
print(results.pivot(index="hours_ahead", columns="method", values="f1").round(2).add_prefix("F1_"))
print(results.pivot(index="hours_ahead", columns="method", values="recall").round(2).add_prefix("recall_"))

# ---------- Chart: recall and precision per hour ahead ----------
colors = {"baseline": "#bdc3c7", "number_model": "#5d8aa8", "classifier": "#1f4e79"}
labels = {"baseline": "Baseline (above 15 now)", "number_model": "Number model > 15",
          "classifier": "Random Forest classifier"}

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
for ax, metric, title in [(axes[0], "recall", "Recall: of the unhealthy hours, how many got a warning?"),
                          (axes[1], "precision", "Precision: of the warnings, how many were right?")]:
    for method in colors:
        part = results[results["method"] == method]
        ax.plot(part["hours_ahead"], part[metric], marker="o", color=colors[method],
                linewidth=2, label=labels[method])
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Hours ahead")
    ax.set_xticks(HORIZONS)
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.3)
axes[0].set_ylabel("Score (1 = perfect)")
axes[0].legend(loc="lower left")
fig.suptitle(f"Warning for PM2.5 above {WHO_LIMIT} µg/m³ - test period - {STATION_NAME}")
fig.tight_layout()
fig.savefig("./charts/step6_warning_scores.png", dpi=150)
plt.show()
