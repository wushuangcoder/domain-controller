import atexit
import json
from typing import Optional, Dict, Any
from confluent_kafka import Producer

from controller.config_loader import ConfigLoader
from util.logger_setup import LoggerSetup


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
            config = self._load_config()
            self._producer = Producer(config)
            # 注册退出时自动 flush
            atexit.register(self._cleanup)
            self._initialized = True
            print("[Kafka] Producer connected successfully with config: %s",
                  {k: v for k, v in config.items() if k != 'sasl.password'})

    @staticmethod
    def _load_config() -> Dict[str, Any]:
        kafka_conf = ConfigLoader.get_kafka_config()

        # 映射到 confluent-kafka 配置键
        mapping = {
            "bootstrap_servers": "bootstrap.servers"
        }

        return {
            mapping.get(k, k): v for k, v in kafka_conf.items() if
            k in mapping or k.replace("_", ".") in mapping.values()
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
                print("[Kafka] Delivery failed for topic=%s: %s", msg.topic(), err)
            else:
                print("[Kafka] Delivered to %s[%s] at offset %s", msg.topic(), msg.partition(),
                      msg.offset())

        headers_formatted = [
            (k, v.encode("utf-8") if isinstance(v, str) else v) for k, v in headers.items()
        ] if headers else None

        data = json.dumps(value).encode("utf-8")

        self._producer.produce(
            topic=topic,
            value=data,
            key=key.encode("utf-8") if key else None,
            headers=headers_formatted,
            on_delivery=delivery_report
        )

        if flush:
            self.flush()

    def flush(self, timeout: float = -1):
        """手动刷新缓冲区"""
        if self._producer:
            self._producer.flush(timeout)

    def _cleanup(self):
        """优雅关闭：确保所有消息发送完成"""
        if self._producer:
            print("[Kafka] Flushing remaining messages...")
            self._producer.flush(timeout=10)  # 最多等待 10 秒
            print("[Kafka] Producer closed gracefully.")
            self._producer = None

    def close(self):
        """显式关闭（可选，atexit 已自动处理）"""
        self._cleanup()
