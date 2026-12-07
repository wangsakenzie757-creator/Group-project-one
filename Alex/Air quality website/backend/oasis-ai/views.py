from django.http import JsonResponse
from django.core.cache import cache
from .predictor import predict_next_hours

def forecast(request):
    data = cache.get("forecast")
    if data is None:
        hourly = get_hourly_pm()          # reuse your history logic
        points = predict_next_hours(hourly) if hourly is not None else None
        if points:
            for p in points:
                p["aqi"] = sub_index(int(p["pm25"] * 10) / 10, PM25)
        data = {"points": points}
        cache.set("forecast", data, 600)   # recompute at most every 10 min
    return JsonResponse(data)