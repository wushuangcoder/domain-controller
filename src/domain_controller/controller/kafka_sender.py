import atexit
import json
from typing import Optional, Dict, Any
from confluent_kafka import Producer

from domain_controller.controller.config_loader import ConfigLoader
from domain_controller.util.logger_setup import LoggerSetup


class KafkaProducerSingleton:
    _instance: Optional["KafkaProducerSingleton"] = None
    _producer: Optional[Producer] = None
    _initialized: bool = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.logger = LoggerSetup.get_logger()
            config = self._load_config()
            self._producer = Producer(config)
            atexit.register(self._cleanup)
            self._initialized = True

            filtered_config = {k: v for k, v in config.items() if k != 'sasl.password'}
            self.logger.info("[Kafka] Producer connected successfully with config: %s", filtered_config)

    @staticmethod
    def _load_config() -> Dict[str, Any]:
        kafka_conf = ConfigLoader.get_kafka_config()

        mapping = {
            "bootstrap_servers": "bootstrap.servers"
        }

        return {
            mapping.get(k, k): v for k, v in kafka_conf.items()
            if k in mapping or k.replace("_", ".") in mapping.values()
        }

    def send(
            self,
            topic: str,
            value: str,
            key: Optional[str] = None,
            headers: Optional[Dict[str, str]] = None,
            flush: bool = False
    ):
        if self._producer is None:
            raise RuntimeError("Kafka producer has been closed or not initialized")

        def delivery_report(err, msg):
            if err:
                self.logger.error(
                    "[Kafka] Delivery failed for topic=%s: %s",
                    msg.topic(), err
                )
            else:
                self.logger.debug(
                    "[Kafka] Delivered to %s[%s] at offset %s",
                    msg.topic(), msg.partition(), msg.offset()
                )

        headers_formatted = [
            (k, v.encode("utf-8") if isinstance(v, str) else v) for k, v in headers.items()
        ] if headers else None

        try:
            data = json.dumps(value).encode("utf-8")
        except (TypeError, ValueError) as e:
            self.logger.error("[Kafka] Failed to serialize message value: %s", e)
            raise

        try:
            self._producer.produce(
                topic=topic,
                value=data,
                key=key.encode("utf-8") if key else None,
                headers=headers_formatted,
                on_delivery=delivery_report
            )
        except Exception as e:
            self.logger.error("[Kafka] Failed to produce message to topic=%s: %s", topic, e)
            raise

        if flush:
            self.flush()

    def flush(self, timeout: float = -1):
        if self._producer:
            self._producer.flush(timeout)

    def _cleanup(self):
        if self._producer:
            self.logger.info("[Kafka] Flushing remaining messages...")
            self._producer.flush(timeout=10)
            self.logger.info("[Kafka] Producer closed gracefully.")
            self._producer = None

    def close(self):
        self._cleanup()
