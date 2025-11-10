import random
import threading
import time
from typing import Dict, Any, Callable
import redis
from domain_controller.util.logger_setup import LoggerSetup


class RedisSubscriber:
    def __init__(self, redis_config: Dict[str, Any]):
        self.redis_config = redis_config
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
                host=self.redis_config["host"],
                port=self.redis_config["port"],
                password=self.redis_config["password"],
                db=self.redis_config["db"],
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
            list(self._channel_callbacks.keys())
            self._channel_callbacks.clear()
            if self._subscribed_channels:
                self._pubsub.unsubscribe(*self._subscribed_channels)
                unsubscribed = list(self._subscribed_channels)
                self._subscribed_channels.clear()
                self.logger.info(f"✅ 已取消所有订阅通道: {unsubscribed}")

    def get_subscribed_channels(self) -> list:
        with self._channel_lock:
            return list(self._channel_callbacks.keys())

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

    def _reconnect_and_resubscribe(self) -> bool:
        """尝试重新连接 Redis 并恢复订阅状态"""
        max_retries = 5
        base_delay = 1.0  # 秒

        for attempt in range(1, max_retries + 1):
            try:
                self.logger.info(f"🔄 尝试重新连接 Redis (第 {attempt}/{max_retries} 次)...")

                # 关闭旧连接（如果存在）
                if hasattr(self, '_pubsub') and self._pubsub:
                    try:
                        self._pubsub.close()
                    except Exception:
                        pass

                # 重建 client
                self.client = redis.Redis(
                    host=self.redis_config["host"],
                    port=self.redis_config["port"],
                    password=self.redis_config["password"],
                    db=self.redis_config["db"],
                    socket_connect_timeout=3,
                    socket_timeout=3,
                    decode_responses=True,
                )
                self.client.ping()

                # 重建 pubsub
                self._pubsub = self.client.pubsub()

                # 重新订阅所有已注册的 channel
                with self._channel_lock:
                    channels_to_resub = list(self._channel_callbacks.keys())
                    if channels_to_resub:
                        self._pubsub.subscribe(*channels_to_resub)
                        self._subscribed_channels = set(channels_to_resub)
                        self.logger.info(f"✅ 重连成功，已恢复订阅: {channels_to_resub}")
                    else:
                        self._subscribed_channels.clear()
                        self.logger.info("✅ 重连成功，但当前无订阅通道")

                return True

            except redis.RedisError as e:
                self.logger.warning(f"⚠️ 重连失败 (第 {attempt} 次): {e}")
                if attempt < max_retries:
                    # 指数退避 + 随机抖动
                    delay = min(base_delay * (2 ** (attempt - 1)), 30.0)
                    jitter = random.uniform(0, 0.5)
                    time.sleep(delay + jitter)
                else:
                    self.logger.error("❌ 达到最大重试次数，放弃重连")
                    return False
            except Exception as e:
                self.logger.exception(f"💥 重连过程中发生未预期错误: {e}")
                return False

        return False

    def start_listening(self, poll_timeout: float = 0.1) -> None:
        """
        开始监听所有已订阅通道，支持自动断线重连。
        """
        with self._channel_lock:
            if not self._channel_callbacks:
                self.logger.warning("⚠️ 当前无订阅通道，start_listening 将立即退出")
                return

        self._stop_event.clear()
        self.logger.info(f"👂 开始监听通道: {self.get_subscribed_channels()}")

        while not self._stop_event.is_set():
            try:
                message = self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=poll_timeout
                )

                if message and message["type"] == "message":
                    channel = message["channel"]
                    raw_data = message["data"]
                    raw_str = str(raw_data) if raw_data is not None else ""

                    callback = None
                    with self._channel_lock:
                        callback = self._channel_callbacks.get(channel)

                    if callback:
                        try:
                            callback(channel, raw_str)
                        except Exception:
                            self.logger.exception(f"💥 通道 {channel} 的消息处理出错")
                    else:
                        self.logger.debug(f"📥 收到消息但无回调: {channel} -> {raw_str[:80]}")

            except (redis.ConnectionError, redis.TimeoutError, ConnectionResetError) as e:
                self.logger.error(f"🔌 Redis 连接断开: {e}")
                if self._stop_event.is_set():
                    break

                # 尝试重连
                if not self._reconnect_and_resubscribe():
                    self.logger.critical("🛑 无法恢复连接，退出监听循环")
                    break

            except KeyboardInterrupt:
                self.logger.info("🛑 收到中断信号，停止监听")
                break

            except Exception as e:
                self.logger.exception(f"💥 监听循环中发生未预期错误: {e}")
                # 可选择是否退出，这里保守处理：继续循环
                time.sleep(1)

        # 清理
        try:
            self._pubsub.close()
        except Exception:
            pass
        self.logger.info("🔌 Redis pubsub 已关闭")
