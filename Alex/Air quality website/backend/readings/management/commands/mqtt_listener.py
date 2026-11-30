import logging
import paho.mqtt.client as mqtt
from django.conf import settings
from django.core.management.base import BaseCommand
from readings.models import Reading

logging.basicConfig(level=logging.DEBUG)

class Command(BaseCommand):
    help = "Listen to the MQTT broker and save sensor readings"

    def handle(self, *args, **options):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="django-backend")
        client.enable_logger()
        client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD)

        if settings.MQTT_PORT == 8883:
            client.tls_set()

        def on_connect(client, userdata, flags, reason_code, properties):
            print("Connected:", reason_code)
            client.subscribe(settings.MQTT_TOPIC)

        def on_disconnect(client, userdata, flags, reason_code, properties):
            print("Disconnected:", reason_code)

        def on_message(client, userdata, msg):
            print(msg.topic, msg.payload)
            try:
                value = float(msg.payload)
            except ValueError:
                return
            Reading.objects.create(topic=msg.topic, value=value)

        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message

        print("Connecting to", settings.MQTT_HOST, settings.MQTT_PORT)
        client.connect(settings.MQTT_HOST, settings.MQTT_PORT)
        client.loop_forever()