import time

import paho.mqtt.client as mqtt
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from readings.models import Reading

import json
import hmac
import base64
import time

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
        def on_connect(client, userdata, flags, reason_code, properties):
            print("Connected:", reason_code)
            client.subscribe(settings.MQTT_TOPIC)

        def on_disconnect(client, userdata, flags, reason_code, properties):
            print("Disconnected:", reason_code)
        
        def on_message(client, userdata, msg):
            print(msg.topic, msg.payload)
            try:
                signed_payload = json.loads(msg.payload)
                if type(data := signed_payload["data"]) is not str:
                    return
                tag = base64.b64decode(signed_payload["auth"])
                expected = hmac.digest(settings.SENSOR_HMAC_KEY, data.encode("utf-8"), "SHA256")
                print(tag, expected)
                if not hmac.compare_digest(tag, expected):
                    return
                inner_payload = json.loads(data)
                print(inner_payload)
                if type(inner_payload) is not dict:
                    return
                if abs(time.time() - inner_payload["timestamp"]) > 60:
                    return
                Reading.objects.create(
                    device_id=settings.SENSOR_DEVICE_ID,
                    measured_at=timezone.now(),
                    pm_1=float(inner_payload["pm1"]) if "pm1" in inner_payload else None,
                    pm_2_5=float(inner_payload["pm25"]) if "pm25" in inner_payload else None,
                    pm_10=float(inner_payload["pm10"]) if "pm10" in inner_payload else None,
                    temperature=float(inner_payload["temperature"]) if "temperature" in inner_payload else None,
                    humidity=float(inner_payload["humidity"]) if "humidity" in inner_payload else None,
                    pressure=float(inner_payload["pressure"]) if "pressure" in inner_payload else None,
                )
            except:
                return

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="django-backend")
        client.enable_logger()
        client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD)
        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message
        print("Connecting to", settings.MQTT_HOST, settings.MQTT_PORT)
        
        if settings.MQTT_PORT == 8883:
            client.tls_set()
        client.connect(settings.MQTT_HOST, settings.MQTT_PORT)
        client.loop_forever()