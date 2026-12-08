import time

import paho.mqtt.client as mqtt
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from readings.models import Reading

import logging
logging.basicConfig(level=logging.DEBUG)


# last part of the MQTT topic -> column in the reading table
FIELDS = {
    'pm1': 'pm_1',
    'pm25': 'pm_2_5',
    'pm10': 'pm_10',
    'temperature': 'temperature',
    'humidity': 'humidity',
    'pressure': 'pressure',
}
MAX_WAIT = 30   # seconds to wait for the rest of a set of values


class Command(BaseCommand):
    help = "Listen to the MQTT broker and save sensor readings"

    def handle(self, *args, **options):
        pending = {}          # values of the set that is being collected
        first_seen = [0.0]    # when the first value of this set arrived

        def flush():
            if pending:
                Reading.objects.create(
                    device_id=settings.SENSOR_DEVICE_ID,
                    measured_at=timezone.now(),
                    **pending,
                )
                print('Saved', dict(pending))
            pending.clear()

        def on_connect(client, userdata, flags, reason_code, properties):
            print("Connected:", reason_code)
            client.subscribe(settings.MQTT_TOPIC)

        def on_message(client, userdata, msg):
            field = FIELDS.get(msg.topic.split('/')[-1])
            if field is None:
                return
            try:
                value = round(float(msg.payload))
            except (ValueError, OverflowError):
                return
            # a value that is already present, or a set that waited too long,
            # means a new set has started, so save the previous one first
            if pending and (field in pending or time.time() - first_seen[0] > MAX_WAIT):
                flush()
            if not pending:
                first_seen[0] = time.time()
            pending[field] = value
            if len(pending) == len(FIELDS):
                flush()

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="django-backend")
        client.enable_logger()
        client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD)
        client.on_connect = on_connect
        client.on_message = on_message
        print("Connecting to", settings.MQTT_HOST, settings.MQTT_PORT)
        
        if settings.MQTT_PORT == 8883:
            client.tls_set()
        client.connect(settings.MQTT_HOST, settings.MQTT_PORT)
        client.loop_forever()