from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Reading
from .serializers import ReadingSerializer
from .aqi import calc_aqi, sub_index, PM25, PM10
from datetime import timedelta
from django.db.models import Avg
from django.db.models.functions import TruncHour
from django.utils import timezone

@api_view(['GET'])
def readings(request):
    rows = Reading.objects.order_by('-created_at')[:100]
    return Response(ReadingSerializer(rows, many=True).data)

@api_view(['GET'])
def latest(request):
    def last_row(metric):
        return Reading.objects.filter(topic__endswith='/' + metric) \
                              .order_by('-created_at').first()

    def last(metric):
        r = last_row(metric)
        return r.value if r else None

    pm25_row, pm10_row = last_row('pm25'), last_row('pm10')
    if not pm25_row or not pm10_row:
        return Response({'detail': 'no data'}, status=404)

    pm25, pm10 = pm25_row.value, pm10_row.value
    return Response({
        'pm25': pm25,
        'pm10': pm10,
        'pm1': last('pm1'),
        'humidity': last('humidity'),
        'temperature': last('temperature'),
        'pressure': last('pressure'),
        'aqi': calc_aqi(pm25, pm10),
        'pm25_aqi': sub_index(int(pm25 * 10) / 10, PM25),
        'pm10_aqi': sub_index(int(pm10), PM10),
        'updated': pm25_row.created_at,
    })

def dashboard(request):
    return render(request, 'index.html') 

def hourly_average(metric, since):
    rows = (Reading.objects
            .filter(topic__endswith='/' + metric, created_at__gte=since)
            .annotate(hour=TruncHour('created_at'))
            .values('hour')
            .annotate(avg=Avg('value')))
    return {row['hour']: row['avg'] for row in rows}

@api_view(['GET'])
def history(request):
    hours = 168 if request.GET.get('range') == '7d' else 24
    current_hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    slots = [current_hour - timedelta(hours=i) for i in range(hours - 1, -1, -1)]

    pm25 = hourly_average('pm25', slots[0])
    pm10 = hourly_average('pm10', slots[0])

    points = []
    for hour in slots:
        if hour in pm25 and hour in pm10:
            aqi = calc_aqi(pm25[hour], pm10[hour])
        else:
            aqi = None          # no data in that hour, so the chart shows a gap
        points.append({'time': hour.isoformat(), 'aqi': aqi})
    return Response(points)
# Create your views here.
