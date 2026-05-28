"""
Module 1 Assignment — Task 3.3
AMQP Consumer with Manual ACK and DLX Inspection

Complete all TODO sections.
"""

import json
import logging
import random
import time

import pika

from src.amqp.topology import QUEUE_ALL, QUEUE_DLX, get_connection_params

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

PREFETCH_COUNT   = 5
FAILURE_RATE     = 0.10
DLX_POLL_EVERY   = 30


class SmartFactoryConsumer:

    def __init__(self):
        self._connection    = None
        self._channel       = None
        self._processed     = 0
        self._failed        = 0
        self._alerts_seen   = 0
        self._last_dlx_poll = time.time()

    def connect(self) -> None:
        params = get_connection_params()
        self._connection = pika.BlockingConnection(params)
        self._channel = self._connection.channel()
        self._channel.basic_qos(prefetch_count=PREFETCH_COUNT, global_qos=False)
        self._channel.basic_consume(
            queue=QUEUE_ALL,
            on_message_callback=self.on_message,
            auto_ack=False,
        )

    def on_message(
        self,
        channel: pika.adapters.blocking_connection.BlockingChannel,
        method:  pika.spec.Basic.Deliver,
        props:   pika.spec.BasicProperties,
        body:    bytes,
    ) -> None:
        try:
            payload = json.loads(body.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return

        routing_key = method.routing_key

        if routing_key.endswith(".critical"):
            self._print_critical_alert(routing_key, payload)
            self._alerts_seen += 1
            channel.basic_ack(delivery_tag=method.delivery_tag)
            self._maybe_poll_dlx(channel)
            return

        if random.random() < FAILURE_RATE:
            log.warning(
                f"NACK (simulated failure) tag={method.delivery_tag} "
                f"key={routing_key}"
            )
            self._failed += 1
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        else:
            value = payload.get("value", "?")
            log.info(
                f"[PROCESSED] {routing_key}  val={value}  tag={method.delivery_tag}"
            )
            self._processed += 1
            channel.basic_ack(delivery_tag=method.delivery_tag)

        self._maybe_poll_dlx(channel)

    def _maybe_poll_dlx(self, channel) -> None:
        if time.time() - self._last_dlx_poll >= DLX_POLL_EVERY:
            self._poll_dlx(channel)
            self._last_dlx_poll = time.time()

    def _print_critical_alert(self, routing_key: str, payload: dict) -> None:
        value = payload.get("value", "?")
        ts = payload.get("timestamp", "")
        print(
            "╔══════════════════════════════════════╗\n"
            f"║  ⚠ CRITICAL ALERT — {routing_key}\n"
            f"║  Temperature: {value}°C\n"
            f"║  Timestamp:   {ts}\n"
            "╚══════════════════════════════════════╝"
        )

    def _poll_dlx(self, channel) -> None:
        count = 0
        while True:
            method, props, body = channel.basic_get(QUEUE_DLX, auto_ack=True)
            if method is None:
                break
            count += 1
            try:
                payload = json.loads(body.decode())
            except (json.JSONDecodeError, UnicodeDecodeError):
                payload = {}
            headers = props.headers or {} if props else {}
            x_death = headers.get("x-death", [{}])
            death = x_death[0] if x_death else {}
            print(
                f"[DEAD LETTER] routing_key={method.routing_key}\n"
                f"  Original queue: {death.get('queue', '?')}\n"
                f"  Death reason:   {death.get('reason', '?')}\n"
                f"  Death count:    {death.get('count', '?')}\n"
                f"  Value:          {payload.get('value', '?')}"
            )
        log.info(f"DLX poll complete — {count} dead-lettered messages inspected")

    def run(self) -> None:
        self.connect()
        log.info("Consumer ready. Consuming from %s (prefetch=%d)", QUEUE_ALL, PREFETCH_COUNT)
        try:
            self._channel.start_consuming()
        except KeyboardInterrupt:
            self._channel.stop_consuming()
        finally:
            if self._connection and not self._connection.is_closed:
                self._connection.close()
            log.info(
                "Final stats — processed: %d  failed(DLX): %d  alerts: %d",
                self._processed, self._failed, self._alerts_seen,
            )


if __name__ == "__main__":
    consumer = SmartFactoryConsumer()
    consumer.run()
