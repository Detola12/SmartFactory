"""
Module 1 Assignment — Task 3.2
AMQP Producer with Publisher Confirms

Complete all TODO sections.
"""

import json
import logging
import random
import time
from datetime import datetime, timezone

import pika

from src.amqp.topology import EXCHANGE_TELEMETRY, get_connection_params

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

CRITICAL_THRESHOLD = 85.0

SENSOR_CONFIG = {
    "temperature": {"unit": "C",    "base": 70.0, "noise": 3.0,  "persistent": True},
    "vibration":   {"unit": "mm/s", "base": 1.2,  "noise": 0.3,  "persistent": False},
    "power":       {"unit": "kW",   "base": 45.0, "noise": 5.0,  "persistent": True},
}
LINES = ["line1", "line2"]


class SmartFactoryProducer:

    def __init__(self):
        self._connection = None
        self._channel    = None
        self._published  = 0
        self._confirmed  = 0
        self._unconfirmed: set[int] = set()
        self._seq = 0

    def connect(self) -> None:
        params = get_connection_params()
        self._connection = pika.BlockingConnection(params)
        self._channel = self._connection.channel()
        self._channel.confirm_delivery(ack_nack_callback=self.on_delivery_confirmed)
        self._channel.add_on_return_callback(self.on_return)
        log.info("Producer connected with publisher confirms enabled")

    def disconnect(self) -> None:
        if self._connection and not self._connection.is_closed:
            self._connection.close()
        log.info(
            "Producer stats — published: %d  confirmed: %d  unconfirmed: %d",
            self._published, self._confirmed, len(self._unconfirmed),
        )

    def on_delivery_confirmed(self, method_frame) -> None:
        tag = method_frame.method.delivery_tag
        if method_frame.method.NAME == "Basic.Ack":
            log.info(f"CONFIRM ack delivery_tag={tag}")
            self._confirmed += 1
            self._unconfirmed.discard(tag)
        else:
            log.warning(f"CONFIRM nack (LOST) delivery_tag={tag}")
            self._unconfirmed.discard(tag)

    def on_return(self, channel, method, properties, body) -> None:
        log.warning(
            f"RETURNED (no route): routing_key={method.routing_key} "
            f"reply={method.reply_text}"
        )

    def _routing_key(self, line: str, sensor: str, value: float) -> str:
        if sensor == "temperature" and value > CRITICAL_THRESHOLD:
            return f"factory.{line}.temperature.critical"
        return f"factory.{line}.{sensor}"

    def publish_reading(self, line: str, sensor: str) -> dict:
        cfg = SENSOR_CONFIG[sensor]
        value = round(cfg["base"] + random.gauss(0, cfg["noise"]), 3)
        self._seq += 1
        payload = {
            "value": value,
            "unit": cfg["unit"],
            "line": line,
            "sensor": sensor,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "seq": self._seq,
        }
        routing_key = self._routing_key(line, sensor, value)
        delivery_mode = 2 if cfg["persistent"] else 1
        props = pika.BasicProperties(
            delivery_mode=delivery_mode,
            expiration="60000",
            content_type="application/json",
            timestamp=int(time.time()),
        )
        self._channel.basic_publish(
            exchange=EXCHANGE_TELEMETRY,
            routing_key=routing_key,
            body=json.dumps(payload).encode(),
            properties=props,
            mandatory=True,
        )
        self._published += 1
        log.info(
            f"[{routing_key}]  val={value:.2f} {cfg['unit']}  "
            f"delivery_mode={delivery_mode}"
        )
        return payload

    def run(self, interval_s: float = 1.0) -> None:
        self.connect()
        try:
            while True:
                for line in LINES:
                    for sensor in SENSOR_CONFIG:
                        self.publish_reading(line, sensor)
                self._connection.process_data_events()
                time.sleep(interval_s)
        except KeyboardInterrupt:
            log.info("Shutting down…")
        finally:
            self.disconnect()


if __name__ == "__main__":
    producer = SmartFactoryProducer()
    producer.run()
