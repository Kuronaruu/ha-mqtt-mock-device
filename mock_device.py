import json
import random
import time
import uuid
from datetime import datetime

import paho.mqtt.client as mqtt


MQTT_HOST = "localhost"
MQTT_PORT = 1883
MQTT_USERNAME = "labuser"
MQTT_PASSWORD = "labpass123"


DISCOVERY_PREFIX = "homeassistant"  # default HA discovery prefix

DEVICE_NAME = "Mock Device (Lab)"
NODE_ID = "mocklab"
DEVICE_ID = "mock_" + uuid.uuid4().hex[:8]   # for a demo it's fine; for persistent device use a fixed value

STATE_TOPIC = f"{NODE_ID}/{DEVICE_ID}/state"
AVAIL_TOPIC = f"{NODE_ID}/{DEVICE_ID}/availability"

PUBLISH_INTERVAL_SECONDS = 5


def discovery_topic(component: str, object_id: str) -> str:
    # homeassistant/<component>/<node_id>/<object_id>/config
    return f"{DISCOVERY_PREFIX}/{component}/{NODE_ID}/{object_id}/config"


def sensor_config(object_id: str, name: str, unit: str, device_class: str | None, value_template: str):
    cfg = {
        "name": name,
        "unique_id": f"{DEVICE_ID}_{object_id}",
        "state_topic": STATE_TOPIC,
        "availability_topic": AVAIL_TOPIC,
        "payload_available": "online",
        "payload_not_available": "offline",
        "unit_of_measurement": unit,
        "value_template": value_template,
        "device": {
            "identifiers": [DEVICE_ID],
            "name": DEVICE_NAME,
            "manufacturer": "Lab",
            "model": "MQTT Mock v1",
        },
    }
    if device_class:
        cfg["device_class"] = device_class
    return cfg


def on_connect(client, userdata, flags, rc, properties=None):
    print("Connected to MQTT, rc =", rc)

    # Availability online (retained)
    client.publish(AVAIL_TOPIC, "online", retain=True)

    # Discovery configs (retain=True so HA sees them even if it restarts)
    configs = {
        "temperature": sensor_config(
            "temperature",
            "Temperature",
            "°C",
            "temperature",
            "{{ value_json.temperature }}",
        ),
        "humidity": sensor_config(
            "humidity",
            "Humidity",
            "%",
            "humidity",
            "{{ value_json.humidity }}",
        ),
        "pressure": sensor_config(
            "pressure",
            "Pressure",
            "hPa",
            "pressure",
            "{{ value_json.pressure }}",
        ),
    }

    for obj_id, cfg in configs.items():
        topic = discovery_topic("sensor", obj_id)
        client.publish(topic, json.dumps(cfg), retain=True)
        print("Published discovery:", topic)

    print("Discovery published. Sensors should appear in Home Assistant shortly.")


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{DEVICE_ID}_client")
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

    # If the script dies, broker sets device offline (retained)
    client.will_set(AVAIL_TOPIC, payload="offline", qos=0, retain=True)

    client.on_connect = on_connect

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()

    try:
        while True:
            payload = {
                "temperature": round(random.uniform(18.0, 28.0), 2),
                "humidity": round(random.uniform(30.0, 70.0), 2),
                "pressure": round(random.uniform(990.0, 1030.0), 2),
                "timestamp": datetime.now().isoformat(timespec="seconds"),
            }
            client.publish(STATE_TOPIC, json.dumps(payload), retain=False)
            print("Published state:", payload, "->", STATE_TOPIC)
            time.sleep(PUBLISH_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print("Stopping (Ctrl+C)...")

    finally:
        client.publish(AVAIL_TOPIC, "offline", retain=True)
        client.loop_stop()
        client.disconnect()
        print("Disconnected.")


if __name__ == "__main__":
    main()
