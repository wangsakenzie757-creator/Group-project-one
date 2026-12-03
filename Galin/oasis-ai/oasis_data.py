"""
Project Oasis - AI part
oasis_data.py: shared helper functions for steps 5 to 8.

Steps 2 and 3 did these things one by one for 2025 and one station.
This file puts the same steps in functions, so the next scripts can use them
for more years and more stations without copying code.

How to use it in another script:
    from oasis_data import load_clean_data, make_features, INPUT_COLUMNS
"""

from pathlib import Path

import pandas as pd

RAW_DIR = Path("./data/raw")
PROCESSED_DIR = Path("./data/processed")

# The 8 inputs of the model (from the design document, section 6)
INPUT_COLUMNS = ["pm25", "pm25_1h_ago", "pm25_2h_ago", "pm25_3h_ago",
                 "pm25_24h_ago", "pm10", "hour", "day_of_week"]

HORIZONS = [1, 2, 3, 4, 5, 6]          # predict 1 to 6 hours ahead (one model per hour)
WHO_LIMIT = 15                          # WHO 24-hour guideline for PM2.5 (µg/m³)


def target_column(hours_ahead):
    """Name of the target column, e.g. 3 -> 'pm25_in_3h'."""
    return f"pm25_in_{hours_ahead}h"


# ---------------------------------------------------------------------------
# 1. Loading (the same as step 2)
# ---------------------------------------------------------------------------
def load_rivm_file(path, value_name):
    """Read one RIVM file and return: station_id, measured_at, <value_name>."""
    df = pd.read_csv(path, sep=";", comment="#",
                     usecols=["begindatumtijd", "meetlocatie_id", "waarde"])
    df = df.rename(columns={"meetlocatie_id": "station_id",
                            "begindatumtijd": "measured_at",
                            "waarde": value_name})
    # every time in the file is +01:00 (winter time all year), so the zone adds nothing
    df["measured_at"] = pd.to_datetime(df["measured_at"]).dt.tz_localize(None)
    # small negative values are measuring noise -> 0 (dust can never be negative)
    # very high values (fireworks) are real and are kept
    df[value_name] = df[value_name].clip(lower=0)
    return df


def available_years():
    """All years that have BOTH a PM2.5 and a PM10 file in data/raw, e.g. [2023, 2024, 2025]."""
    years = []
    for pm25_file in sorted(RAW_DIR.glob("*_PM25.csv")):
        year = int(pm25_file.name[:4])
        if (RAW_DIR / f"{year}_PM10.csv").exists():
            years.append(year)
    return years


def load_clean_data(years=None):
    """
    Load and clean PM2.5 + PM10 for the given years (all available years if None).
    Returns one long table: station_id, measured_at, pm25, pm10.

    Loading takes about 10 seconds per year, so the result is saved once as a
    .pkl file (a fast Python format) and read from there the next time.
    """
    if years is None:
        years = available_years()
    if not years:
        raise FileNotFoundError("No <year>_PM25.csv + <year>_PM10.csv files found in data/raw")

    cache = PROCESSED_DIR / f"luchtmeetnet_clean_{years[0]}-{years[-1]}.pkl"
    if cache.exists():
        print(f"Reading saved clean data for {years[0]}-{years[-1]} ...")
        return pd.read_pickle(cache)

    parts = []
    for year in years:
        print(f"Loading {year} ...")
        pm25 = load_rivm_file(RAW_DIR / f"{year}_PM25.csv", "pm25")
        pm10 = load_rivm_file(RAW_DIR / f"{year}_PM10.csv", "pm10")
        # keep only station + hour combinations that have BOTH values
        parts.append(pd.merge(pm25, pm10, on=["station_id", "measured_at"], how="inner"))

    data = pd.concat(parts)                     # put the years under each other
    data = data.sort_values(["station_id", "measured_at"]).reset_index(drop=True)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    data.to_pickle(cache)
    return data


# ---------------------------------------------------------------------------
# 2. Features (the same as step 3, plus targets for 1 to 6 hours ahead)
# ---------------------------------------------------------------------------
def make_features(data, station_id):
    """
    Build the model table for ONE station.
    Every row = one hour, with the 8 inputs and 6 targets (1 to 6 hours ahead).
    Rows with missing values are NOT removed here, because each horizon
    needs different rows (that is done in rows_for_horizon).
    """
    df = data[data["station_id"] == station_id]
    df = df.set_index("measured_at").drop(columns=["station_id"])
    df = df.asfreq("h")                          # every hour gets a row, so shift(1) = exactly 1 hour

    # inputs: the past
    df["pm25_1h_ago"] = df["pm25"].shift(1)
    df["pm25_2h_ago"] = df["pm25"].shift(2)
    df["pm25_3h_ago"] = df["pm25"].shift(3)
    df["pm25_24h_ago"] = df["pm25"].shift(24)   # the same hour yesterday
    df["hour"] = df.index.hour
    df["day_of_week"] = df.index.day_of_week

    # targets: the future (minus = move UP)
    for h in HORIZONS:
        df[target_column(h)] = df["pm25"].shift(-h)

    df["station_id"] = station_id
    return df


def make_features_all_stations(data):
    """make_features for every station, put under each other in one table."""
    tables = [make_features(data, s) for s in data["station_id"].unique()]
    return pd.concat(tables)


def rows_for_horizon(features, hours_ahead):
    """Only the rows that have all 8 inputs AND the target for this horizon."""
    return features.dropna(subset=INPUT_COLUMNS + [target_column(hours_ahead)])


# ---------------------------------------------------------------------------
# 3. Train / test split by time
# ---------------------------------------------------------------------------
def find_test_start(features, train_fraction=0.8):
    """
    The moment where the newest 20% of the hours (with 1-hour-ahead data) starts.
    All horizons and all models use this same moment, so they are tested on the same period.
    """
    usable = rows_for_horizon(features, 1)
    split = int(len(usable) * train_fraction)
    return usable.index[split]


def split_by_time(rows, test_start):
    """Everything before test_start = train, from test_start on = test. Never mixed."""
    train = rows[rows.index < test_start]
    test = rows[rows.index >= test_start]
    return train, test
