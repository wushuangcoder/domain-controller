import json
import logging
from typing import Callable, Dict, Optional, List, Any, Union
import threading
import time

from domain_controller.controller.kafka_sender import KafkaProducerSingleton
from domain_controller.controller.redis_publisher import RedisPublisher
from domain_controller.util.logger_setup import LoggerSetup


# ========== 内部任务运行器：使用 send_func 解耦后端 ==========
class _TaskRunner:
    def __init__(
            self,
            task_id: str,
            interval: float,
            message_factory: Callable[[], Union[dict, Dict[str, dict]]],
            send_func: Callable[[str, Any], None],
            channel_type: Optional[str],
            logger: logging.Logger
    ):
        self.task_id = task_id
        self.interval = interval
        self.message_factory = message_factory
        self.send_func = send_func
        self.channel_type = channel_type  # None 表示多通道模式
        self.logger = logger
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def _loop(self):
        while self._running:
            try:
                msg_or_msgs = self.message_factory()
                if self.channel_type is not None:
                    # 单通道模式
                    if msg_or_msgs:
                        self.send_func(self.channel_type, msg_or_msgs)
                        self.log_message(self.channel_type, msg_or_msgs)
                else:
                    # 多通道模式
                    if not isinstance(msg_or_msgs, dict):
                        raise TypeError("多通道模式下 message_factory 必须返回 Dict[str, dict]")
                    for ch, msg in msg_or_msgs.items():
                        self.send_func(ch, msg)
                        self.log_message(ch, msg)
            except Exception:
                self.logger.exception(f"💥 {self.task_id} 发送异常")
            time.sleep(self.interval)

    def start(self):
        with self._lock:
            if not self._running:
                self._running = True
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()

    def stop(self):
        with self._lock:
            self._running = False

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def log_message(self, channel: str, msg_or_msgs):
        try:
            compact = json.dumps(msg_or_msgs, ensure_ascii=False, separators=(',', ':'))
        except Exception:
            compact = repr(msg_or_msgs)
        self.logger.info(f"📤 发送 {self.task_id} 消息到通道 {channel}, 内容: {compact}")

        if self.logger.isEnabledFor(logging.DEBUG):
            try:
                pretty = json.dumps(msg_or_msgs, ensure_ascii=False, indent=2)
                self.logger.debug(f"📤 [DEBUG] 发送 {self.task_id} 消息到通道 {channel}, 内容:\n{pretty}")
            except Exception:
                pass


class _SequenceTaskRunner:
    def __init__(
            self,
            task_id: str,
            interval: float,
            message_list: List[Union[Dict[str, Any], Dict[str, Dict[str, Any]]]],
            send_func: Callable[[str, Any], None],
            channel_type: Optional[str],
            logger: logging.Logger,
            loop: bool = False
    ):
        if not message_list:
            raise ValueError("message_list 不能为空")
        self.task_id = task_id
        self.interval = interval
        self.message_list = message_list
        self.send_func = send_func
        self.channel_type = channel_type
        self.logger = logger
        self.loop = loop
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._index = 0
        self._lock = threading.Lock()

    def _loop(self):
        while self._running:
            with self._lock:
                if self._index >= len(self.message_list):
                    if self.loop:
                        self._index = 0
                    else:
                        self._running = False
                        break
                if not self._running:
                    break
                msg_or_msgs = self.message_list[self._index]
                self._index += 1

            try:
                if self.channel_type is not None:
                    self.send_func(self.channel_type, msg_or_msgs)
                    self.logger.info(
                        f"📤 发送 {self.task_id} 消息 [{self._index}/{len(self.message_list)}] 到通道 {self.channel_type}, 内容: {msg_or_msgs}"
                    )
                else:
                    if not isinstance(msg_or_msgs, dict):
                        raise TypeError("多通道模式下 message_list 中的每个元素必须是 Dict[str, dict]")
                    for ch, msg in msg_or_msgs.items():
                        self.send_func(ch, msg)
                        self.logger.info(
                            f"📤 发送 {self.task_id} 消息 [{self._index}/{len(self.message_list)}] 到通道 {ch}, 内容: {msg}"
                        )
            except Exception:
                self.logger.exception(f"💥 {self.task_id} 发送异常")
            time.sleep(self.interval)

    def start(self):
        with self._lock:
            if not self._running:
                self._running = True
                self._index = 0
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()

    def stop(self):
        with self._lock:
            self._running = False

    def is_running(self) -> bool:
        with self._lock:
            return self._running


# ========== 主管理器 ==========
class PeriodicTaskManager:
    def __init__(self, redis_publisher: RedisPublisher):
        self.redis_publisher = redis_publisher
        self.kafka_producer = KafkaProducerSingleton()
        self._tasks: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self.logger = LoggerSetup.get_logger()

    def _get_send_func(self, backend: str):
        if backend == "redis":
            return self.redis_publisher.publish
        elif backend == "kafka":
            return self.kafka_producer.send
        else:
            raise ValueError(f"不支持的 backend: {backend}，请选择 'redis' 或 'kafka'")

    def start_task(
            self,
            task_id: str,
            frequency_hz: float,
            message_factory: Callable[[], Union[dict, Dict[str, dict]]],
            channel_type: Optional[str] = "event",
            backend: str = "redis"
    ):
        """
        启动周期任务。
        - backend: "redis" 或 "kafka"
        - 若 channel_type 为 str：message_factory 返回单个 dict。
        - 若 channel_type 为 None：message_factory 返回 Dict[channel, message]。
        """
        with self._lock:
            if task_id in self._tasks and self._tasks[task_id].is_running():
                self.logger.warning(f"⚠️ 任务 {task_id} 已在运行")
                return

            send_func = self._get_send_func(backend)
            runner = _TaskRunner(
                task_id=task_id,
                interval=1.0 / frequency_hz,
                message_factory=message_factory,
                send_func=send_func,
                channel_type=channel_type,
                logger=self.logger
            )
            self._tasks[task_id] = runner
            runner.start()
            mode = "多通道" if channel_type is None else f"单通道({channel_type})"
            self.logger.info(f"✅ 启动周期任务 {task_id} ({frequency_hz}Hz, {mode}, backend={backend})")

    def start_sequence_task(
            self,
            task_id: str,
            frequency_hz: float,
            message_list: List[Union[Dict[str, Any], Dict[str, Dict[str, Any]]]],
            channel_type: Optional[str] = "event",
            loop: bool = False,
            backend: str = "redis"
    ):
        """
        启动序列任务。
        - backend: "redis" 或 "kafka"
        - 若 channel_type 为 str：message_list 中每个元素是单个 dict。
        - 若 channel_type 为 None：每个元素是 Dict[channel, message]。
        """
        with self._lock:
            if task_id in self._tasks and self._tasks[task_id].is_running():
                self.logger.warning(f"⚠️ 任务 {task_id} 已在运行")
                return

            send_func = self._get_send_func(backend)
            runner = _SequenceTaskRunner(
                task_id=task_id,
                interval=1.0 / frequency_hz,
                message_list=message_list,
                send_func=send_func,
                channel_type=channel_type,
                logger=self.logger,
                loop=loop
            )
            self._tasks[task_id] = runner
            runner.start()
            mode = "多通道" if channel_type is None else f"单通道({channel_type})"
            loop_str = "循环" if loop else "一次性"
            self.logger.info(
                f"✅ 启动序列任务 {task_id} ({frequency_hz}Hz, {mode}, {loop_str}, 共 {len(message_list)} 条, backend={backend})"
            )

    def stop_task(self, task_id: str):
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].stop()
                del self._tasks[task_id]
                self.logger.info(f"🛑 停止任务 {task_id}")
            else:
                self.logger.info(f"ℹ️ 任务 {task_id} 未运行")

    def stop_all(self):
        with self._lock:
            for runner in self._tasks.values():
                runner.stop()
            self._tasks.clear()
            self.logger.info("🛑 所有周期任务已停止")
