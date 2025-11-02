import threading
import time
from typing import Dict, Any, Callable
import redis
from domain_controller.util.logger_setup import LoggerSetup


class RedisSubscriber:
    def __init__(self, redis_config: Dict[str, Any]):
        self.logger = LoggerSetup.get_logger()

        # 动态通道回调映射：channel -> callback(channel: str, raw_message: str)
        self._channel_callbacks: Dict[str, Callable[[str, str], None]] = {}
        # 跟踪 Redis pubsub 实际已订阅的 channel，避免重复 subscribe()
        self._subscribed_channels: set = set()
        self._channel_lock = threading.Lock()

        # 控制监听循环
        self._stop_event = threading.Event()

        try:
            self.client = redis.Redis(
                host=redis_config["host"],
                port=redis_config["port"],
                password=redis_config["password"],
                db=redis_config["db"],
                socket_connect_timeout=3,
                # 避免 ping 卡死
                socket_timeout=3,
                decode_responses=True,
            )
            self.client.ping()
            self.logger.info(f"✅ Redis 订阅客户端连接成功: {redis_config['host']}:{redis_config['port']}")
        except redis.ConnectionError as e:
            self.logger.error(f"❌ Redis 订阅连接失败: {e}")
            raise

        self._pubsub = self.client.pubsub()

    def subscribe(self, channel: str, callback: Callable[[str, str], None]) -> None:
        """
        订阅一个通道，并绑定回调。
        回调签名: callback(channel: str, raw_message: str)
        """
        with self._channel_lock:
            if channel in self._channel_callbacks:
                self.logger.warning(f"⚠️ 通道 {channel} 已订阅，覆盖旧回调")
            else:
                # 仅当 Redis pubsub 尚未订阅该 channel 时才真正订阅
                if channel not in self._subscribed_channels:
                    self._pubsub.subscribe(channel)
                    self._subscribed_channels.add(channel)
                    self.logger.info(f"✅ 已订阅通道: {channel}")
                else:
                    self.logger.debug(f"ℹ️ 通道 {channel} 已在 Redis 中订阅，仅更新回调（理论上不应发生）")
            self._channel_callbacks[channel] = callback

    def unsubscribe(self, channel: str) -> None:
        """取消订阅指定通道"""
        with self._channel_lock:
            if channel in self._channel_callbacks:
                del self._channel_callbacks[channel]
                # 如果该 channel 不再有任何回调，且已被订阅，则取消 Redis 订阅
                if channel in self._subscribed_channels:
                    self._pubsub.unsubscribe(channel)
                    self._subscribed_channels.discard(channel)
                    self.logger.info(f"✅ 已取消订阅通道: {channel}")
            else:
                self.logger.warning(f"⚠️ 通道 {channel} 未订阅")

    def unsubscribe_all(self) -> None:
        """取消所有订阅"""
        with self._channel_lock:
            channels = list(self._channel_callbacks.keys())
            self._channel_callbacks.clear()
            if self._subscribed_channels:
                self._pubsub.unsubscribe(*self._subscribed_channels)
                unsubscribed = list(self._subscribed_channels)
                self._subscribed_channels.clear()
                self.logger.info(f"✅ 已取消所有订阅通道: {unsubscribed}")

    def get_subscribed_channels(self) -> list:
        with self._channel_lock:
            return list(self._channel_callbacks.keys())

    def start_listening(self, poll_timeout: float = 0.1) -> None:
        """
        开始监听所有已订阅通道。
        使用 get_message() 轮询，以便响应动态订阅/取消。
        """
        if not self._channel_callbacks:
            self.logger.warning("⚠️ 当前无订阅通道，start_listening 将立即退出")
            return

        self._stop_event.clear()
        self.logger.info(f"👂 开始监听通道: {self.get_subscribed_channels()}")

        try:
            while not self._stop_event.is_set():
                # 使用 get_message 非阻塞读取（带超时）
                message = self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=poll_timeout
                )

                if message and message["type"] == "message":
                    channel = message["channel"]
                    raw_data = message["data"]

                    # 确保是字符串
                    raw_str = str(raw_data) if raw_data is not None else ""

                    # 查找回调（加锁防止中途被删）
                    callback = None
                    with self._channel_lock:
                        if channel in self._channel_callbacks:
                            callback = self._channel_callbacks[channel]

                    if callback:
                        try:
                            callback(channel, raw_str)
                        except Exception:
                            self.logger.exception(f"💥 通道 {channel} 的消息处理出错")
                    else:
                        self.logger.debug(f"📥 收到消息但无回调（可能刚取消订阅）: {channel} -> {raw_str[:80]}")

        except KeyboardInterrupt:
            self.logger.info("🛑 收到中断信号，停止监听")
        finally:
            self._pubsub.close()
            self.logger.info("🔌 Redis pubsub 已关闭")

    def stop_listening(self) -> None:
        """请求停止监听（需在另一个线程调用）"""
        self._stop_event.set()
        self.logger.info("⏹️  请求停止监听")

    def ping_delay_ms(self) -> float:
        """
        测量当前 Redis 客户端的 PING 往返时延（Round-Trip Time）。

        Returns:
            float: 时延（单位：毫秒），若失败返回 float('inf')
        """
        try:
            start = time.perf_counter()
            self.client.ping()
            elapsed = time.perf_counter() - start
            delay_ms = elapsed * 1000.0
            return round(delay_ms, 2)
        except redis.RedisError as e:
            self.logger.warning(f"⚠️ Redis ping 失败: {e}")
            return float('inf')  # 表示不可达或异常
        except Exception as e:
            self.logger.error(f"💥 Redis ping 发生未预期错误: {e}")
            return float('inf')
