from datetime import timedelta

from django.conf import settings
from django.db.models import Avg
from django.db.models.functions import TruncHour
from django.shortcuts import render
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .aqi import calc_aqi, sub_index, PM25, PM10
from .models import Reading, Prediction
from .serializers import ReadingSerializer


def device_readings():
    return Reading.objects.filter(device_id=settings.SENSOR_DEVICE_ID)


@api_view(['GET'])
def readings(request):
    rows = device_readings().order_by('-measured_at')[:100]
    return Response(ReadingSerializer(rows, many=True).data)


@api_view(['GET'])
def latest(request):
    r = device_readings().order_by('-measured_at').first()
    if not r or r.pm_2_5 is None or r.pm_10 is None:
        return Response({'detail': 'no data'}, status=404)
    return Response({
        'pm25': r.pm_2_5,
        'pm10': r.pm_10,
        'pm1': r.pm_1,
        'humidity': r.humidity,
        'temperature': r.temperature,
        'pressure': r.pressure,
        'aqi': calc_aqi(r.pm_2_5, r.pm_10),
        'pm25_aqi': sub_index(r.pm_2_5, PM25),
        'pm10_aqi': sub_index(r.pm_10, PM10),
        'updated': r.measured_at,
    })


def hourly_average(field, since):
    rows = (device_readings()
            .filter(measured_at__gte=since, **{field + '__isnull': False})
            .annotate(hour=TruncHour('measured_at'))
            .values('hour')
            .annotate(avg=Avg(field)))
    return {row['hour']: row['avg'] for row in rows}


@api_view(['GET'])
def history(request):
    hours = 168 if request.GET.get('range') == '7d' else 24
    current_hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    slots = [current_hour - timedelta(hours=i) for i in range(hours - 1, -1, -1)]

    pm25 = hourly_average('pm_2_5', slots[0])
    pm10 = hourly_average('pm_10', slots[0])

    points = []
    for hour in slots:
        if hour in pm25 and hour in pm10:
            aqi = calc_aqi(pm25[hour], pm10[hour])
        else:
            aqi = None
        points.append({'time': hour.isoformat(), 'aqi': aqi})
    return Response(points)

@api_view(['GET'])
def forecast(request):
    device = settings.SENSOR_DEVICE_ID
    newest = Prediction.objects.filter(device_id=device).order_by('-created_at').first()
    # no forecast, or one older than 3 hours: don't show outdated numbers
    if not newest or timezone.now() - newest.created_at > timedelta(hours=3):
        return Response({'detail': 'no forecast'}, status=404)

    rows = (Prediction.objects
            .filter(device_id=device, created_at__gte=newest.created_at - timedelta(minutes=5))
            .order_by('predicted_for', 'created_at'))
    by_time = {r.predicted_for: r for r in rows}      # if a run was done twice, the newest wins
    forecast_points = [
        {'time': t.isoformat(), 'pm25': r.pm_2_5, 'aqi': sub_index(r.pm_2_5, PM25)}
        for t, r in sorted(by_time.items())
    ]

    # the last 6 full hours that were measured, so the line continues into the forecast
    current_hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    slots = [current_hour - timedelta(hours=i) for i in range(6, 0, -1)]
    pm25 = hourly_average('pm_2_5', slots[0])
    history_points = [
        {'time': h.isoformat(),
         'pm25': pm25.get(h),
         'aqi': sub_index(pm25[h], PM25) if h in pm25 else None}
        for h in slots
    ]
    return Response({'history': history_points, 'forecast': forecast_points})

def dashboard(request):
    return render(request, 'index.html')