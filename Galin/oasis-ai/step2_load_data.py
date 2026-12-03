import pandas as pd
import matplotlib.pyplot as plt


def load_data(path, value_name):
    """Read one RIVM file and return: station_id, measured_at, <value_name>."""
    # 1. read only the 3 columns we need (skip the # info lines, columns split by ;)
    df = pd.read_csv(path,
                     sep=";",
                     comment="#",
                     usecols=["begindatumtijd", "meetlocatie_id", "waarde"])

    # 2. give the columns English names
    df = df.rename(
        columns={"meetlocatie_id": "station_id",
                 "begindatumtijd": "measured_at",
                 "waarde": value_name,          # FIX 1: was "pm25" -> now pm25 OR pm10
                 }
    )

    # 3. text -> real time; every row is +01:00 (winter time all year), so remove the zone
    df["measured_at"] = pd.to_datetime(df["measured_at"])
    df["measured_at"] = df["measured_at"].dt.tz_localize(None)

    # FIX 2: hours/weekdays removed here -> they are model inputs, we add them in step 3

    return df


# FIX 3: the real paths and file names of your files
pm25 = load_data("./data/raw/2025_PM25.csv", "pm25")
pm10 = load_data("./data/raw/2025_PM10.csv", "pm10")

# FIX 4: df only exists INSIDE the function -> outside it is called pm25 / pm10
print(pm25.head())
print(len(pm25), "rows,", pm25["station_id"].nunique(), "stations")
print(pm10.head())
print(len(pm10), "rows,", pm10["station_id"].nunique(), "stations")



print(pm25["pm25"].describe())
print("///////")
print((pm25["pm25"] < 0).sum())

print("////////")
print(pm25.loc[pm25["pm25"].idxmax()])

pm25["pm25"] = pm25["pm25"].clip(lower=0)
print("////////")
print(pm25.describe())


print(pm10["pm10"].describe())
print("//////")
print((pm10["pm10"] < 0).sum())
print("//////")

print(pm10.loc[pm10["pm10"].idxmax()])

pm10["pm10"] = pm10["pm10"].clip(lower=0)
print(pm10.describe())

#inplae=Thue change the table itself, don't give a new one
merged_tables = pd.merge(pm25, pm10, on=["station_id", "measured_at"], how="inner")

merged_tables = merged_tables.sort_values(by=["station_id", "measured_at"])
merged_tables = merged_tables.reset_index(drop=True)

print("//////")
print(merged_tables.head())
print(len(merged_tables))
print(merged_tables["station_id"].nunique())
print("//////")

merged_tables.to_csv("./data/processed/luchtmeetnet_2025_clean.csv", index=False)

station = merged_tables[merged_tables["station_id"] == "NL10247"]

print(station.head())
all_hours = (len(station))

hours_in_year = 365 * 24

missing_hours = hours_in_year - all_hours

print("Missing hours:", missing_hours)
print("/////////")
print(station["pm25"].describe())

# ---------- Step 2.8: first chart of real data ----------
# resample only works when the index is time -> make measured_at the index
station = station.set_index("measured_at")

# hourly -> daily: the MEAN of the 24 hours (adding up dust makes no sense)
daily = station["pm25"].resample("D").mean()

print("/////////")
print(daily.head())
print(len(daily), "days")

# draw the chart
fig, ax = plt.subplots(figsize=(11, 4.5))       # the image (fig) with one drawing area (ax)
ax.plot(daily.index, daily.values, color="#1f4e79", linewidth=1.3,
        label="PM2.5, daily mean")
ax.axhline(15, color="#c0392b", linestyle="--", linewidth=1.2,
           label="WHO 24-hour guideline (15 µg/m³)")  # red dashed line at 15
ax.set_title("PM2.5 in 2025 - Veldhoven-Europalaan (NL10247)")
ax.set_ylabel("PM2.5 (µg/m³)")
ax.grid(alpha=0.3)                              # light grid lines
ax.legend(loc="upper right")
fig.tight_layout()                              # stop text from being cut off
fig.savefig("./charts/step2_year_daily_mean.png", dpi=150)
plt.show()                                      # open the chart window
