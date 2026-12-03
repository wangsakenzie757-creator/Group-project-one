import pandas as pd

df = pd.read_csv("./data/processed/luchtmeetnet_2025_clean.csv", parse_dates=["measured_at"])

df = df[df["station_id"] == "NL10247"]

df = df.set_index("measured_at")
df = df.asfreq("h")

print(len(df))
print(df["pm25"].isna().sum())

df["pm25_1h_ago"] = df["pm25"].shift(1)
df["pm25_2h_ago"] = df["pm25"].shift(2)
df["pm25_3h_ago"] = df["pm25"].shift(3)
df["pm25_24h_ago"] = df["pm25"].shift(24)

print(df[["pm25", "pm25_1h_ago", "pm25_2h_ago", "pm25_3h_ago"]].head(5))

df["pm25_next_hour"] =df["pm25"].shift(-1)
df["hour"] = df.index.hour
df["day_of_week"] = df.index.day_of_week

print(df[["pm25", "pm25_next_hour", "hour", "day_of_week"]].head(5))

print(len(df))
df = df.dropna()
print(len(df))
df.to_csv("./data/processed/veldhoven_features_2025.csv")

