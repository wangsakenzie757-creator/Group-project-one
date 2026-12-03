"""
Project Oasis - AI part
Step 1: test that the setup works.

What this script does:
1. Makes FAKE hourly PM2.5 data for one week (no real data yet!)
2. Puts it in a pandas DataFrame (a table with a time column)
3. Gives every hour a WHO category (Good, Moderate, ...)
4. Draws a chart and saves it in the folder "charts"

If this runs without errors, Python, pandas, numpy and matplotlib work.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ---------- 1. Folders ----------
# Path(__file__).parent = the folder where this script is
PROJECT_DIR = Path(__file__).parent
CHARTS_DIR = PROJECT_DIR / "charts"
CHARTS_DIR.mkdir(exist_ok=True)          # make the folder if it does not exist

# ---------- 2. Fake data ----------
rng = np.random.default_rng(42)          # fixed seed -> same "random" numbers every run

# One timestamp per hour for 7 days = 168 hours
hours = pd.date_range(start="2026-11-01 00:00", periods=24 * 7, freq="h")

# A daily rhythm: more dust in the morning and evening rush hour
hour_of_day = hours.hour.to_numpy()
daily_pattern = 8 * np.sin((hour_of_day - 2) / 12 * np.pi) ** 2   # peaks at 08:00 and 20:00

# Base level + daily rhythm + random noise
pm25 = 12 + daily_pattern + rng.normal(0, 3, len(hours))
pm25 = np.clip(pm25, 0, None)            # PM2.5 can never be below 0

df = pd.DataFrame({"measured_at": hours, "pm25": pm25.round(1)})

# ---------- 3. WHO categories (from the design document) ----------
bins = [0, 15, 25, 37.5, 50, 75, np.inf]
labels = ["Good", "Moderate", "Unhealthy for sensitive groups",
          "Unhealthy", "Very unhealthy", "Hazardous"]
df["category"] = pd.cut(df["pm25"], bins=bins, labels=labels, include_lowest=True)

# ---------- 4. Look at the data ----------
print(df.head(10))                       # first 10 rows
print("\nNumber of rows:", len(df))
print("Mean PM2.5:", round(df["pm25"].mean(), 1), "µg/m³")
print("\nHours per category:")
print(df["category"].value_counts())

# ---------- 5. Chart ----------
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.plot(df["measured_at"], df["pm25"], color="#1f4e79", linewidth=1.6,
        label="PM2.5 (fake test data)")
ax.axhline(15, color="#c0392b", linestyle="--", linewidth=1.2,
           label="WHO 24-hour guideline (15 µg/m³)")

ax.set_title("Step 1 test: one week of hourly PM2.5 (fake data)")
ax.set_xlabel("Time")
ax.set_ylabel("PM2.5 (µg/m³)")
ax.grid(alpha=0.3)
ax.legend(loc="upper right")
fig.tight_layout()

chart_path = CHARTS_DIR / "step1_test_chart.png"
fig.savefig(chart_path, dpi=150)
print("\nChart saved to:", chart_path)
plt.show()                               # opens the chart window in PyCharm
