from django.conf import settings
from datetime import timedelta
from pathlib import Path

import joblib
import pandas as pd
from django.core.management.base import BaseCommand
from django.utils import timezone

from readings.models import Reading, Prediction

MODEL_DIR = Path(__file__).resolve().parents[2] / "ai_models"
MODEL_FILE = "linear_regression_NL10247_2025-2025_{h}h.joblib"
# Same 8 inputs, same order as oasis_data.py
INPUT_COLUMNS = ["pm25", "pm25_1h_ago", "pm25_2h_ago", "pm25_3h_ago",
                 "pm25_24h_ago", "pm10", "hour", "day_of_week"]
# The model was trained on RIVM times that are always UTC+1 (no summer time)
TZ = "Etc/GMT-1"


class Command(BaseCommand):
    help = "Calculate the PM2.5 forecast for the next 6 hours and save it."

    def add_arguments(self, parser):
        parser.add_argument("--device", type=int, default=settings.SENSOR_DEVICE_ID)

    def handle(self, *args, **options):
        device = options["device"]
        since = timezone.now() - timedelta(hours=60)
        rows = Reading.objects.filter(device_id=device, measured_at__gte=since) \
                              .values("measured_at", "pm_2_5", "pm_10")
        df = pd.DataFrame(list(rows))
        if df.empty:
            self.stdout.write("No readings found for this device.")
            return

        # times -> UTC+1, like in the training data
        times = pd.to_datetime(df["measured_at"], utc=True).dt.tz_convert(TZ)
        df["measured_at"] = times.dt.tz_localize(None)

        # 1. average per hour; drop the current, unfinished hour
        hourly = (df.set_index("measured_at")[["pm_2_5", "pm_10"]]
                    .resample("1h").mean()
                    .rename(columns={"pm_2_5": "pm25", "pm_10": "pm10"}))
        now_hour = pd.Timestamp.now(tz=TZ).tz_localize(None).floor("h")
        hourly = hourly[hourly.index < now_hour].interpolate(limit=2)

        if len(hourly) < 25:
            self.stdout.write("Not enough data: need at least 25 hours.")
            return
        last = hourly.index[-1]
        if now_hour - last > timedelta(hours=2):
            self.stdout.write(f"Data is too old (last full hour: {last}).")
            return

        # 2. the 8 inputs, built like make_features in oasis_data.py
        pm25 = hourly["pm25"]
        values = {
            "pm25": pm25.iloc[-1],
            "pm25_1h_ago": pm25.iloc[-2],
            "pm25_2h_ago": pm25.iloc[-3],
            "pm25_3h_ago": pm25.iloc[-4],
            "pm25_24h_ago": pm25.iloc[-25],
            "pm10": hourly["pm10"].iloc[-1],
            "hour": last.hour,
            "day_of_week": last.dayofweek,
        }
        X = pd.DataFrame([values], columns=INPUT_COLUMNS)
        if X.isna().any().any():
            self.stdout.write("There are gaps in the data, no forecast made.")
            return

        # 3. one model per hour ahead
        for h in range(1, 7):
            model = joblib.load(MODEL_DIR / MODEL_FILE.format(h=h))
            predicted = max(0.0, float(model.predict(X)[0]))
            target = (last + timedelta(hours=h)).tz_localize(TZ).to_pydatetime()
            Prediction.objects.create(device_id=device, target_time=target,
                                      hours_ahead=h, pm_2_5=round(predicted, 1))

        self.stdout.write(f"Forecast saved, based on the hour {last}.")