import redis
import json
import time
from typing import Dict, Any
from threading import Lock

from domain_controller.util.logger_setup import LoggerSetup


class RedisPublisher:
    def __init__(self, config: Dict[str, Any], max_retries: int = 3, retry_delay: float = 1.0):
        self.config = config
        self.logger = LoggerSetup.get_logger()
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._lock = Lock()
        self.redis_client = None
        self._connect()

    def _connect(self):
        """建立 Redis 连接"""
        self.redis_client = redis.StrictRedis(
            host=self.config["host"],
            port=self.config["port"],
            db=self.config.get("db", 0),
            password=self.config.get("password"),
            decode_responses=False,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
        )

    def _is_connected(self) -> bool:
        """检查是否能与 Redis 通信"""
        try:
            self.redis_client.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError, AttributeError):
            self.logger.info(f"✅ Redis 连接失败")
            return False

    def publish(self, channel: str, message: Dict[str, Any]):
        """发布消息到指定通道，支持自动重连"""
        payload = json.dumps(message, ensure_ascii=False)

        for attempt in range(self.max_retries + 1):
            try:
                if not self._is_connected():
                    with self._lock:
                        # 再次检查，防止多个线程重复重连
                        if not self._is_connected():
                            self._connect()
                self.redis_client.publish(channel, payload)
                return  # 成功则退出
            except (redis.ConnectionError, redis.TimeoutError) as e:
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay)
                    continue
                else:
                    raise RuntimeError(f"Failed to publish after {self.max_retries} retries: {e}")
