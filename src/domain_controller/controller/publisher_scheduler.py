import threading
import time
from typing import Callable, Any, Optional
from domain_controller.util.logger_setup import LoggerSetup


class PublisherScheduler:
    def __init__(
            self,
            publish_func: Callable[[Any], None],
            interval_sec: float = 0.1,  # 10Hz = 0.1s
            args: tuple = (),
            kwargs: dict = None,
    ):
        self.publish_func = publish_func
        self.interval_sec = interval_sec
        self.args = args
        self.kwargs = kwargs or {}
        self.logger = LoggerSetup.get_logger()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _run(self):
        """高精度定时循环"""
        next_time = time.perf_counter()
        while not self._stop_event.is_set():
            try:
                self.publish_func(*self.args, **self.kwargs)
            except Exception as e:
                self.logger.exception(f"💥 定时发布任务异常: {e}")

            # 计算下一次执行时间（补偿执行耗时）
            next_time += self.interval_sec
            sleep_time = max(0.0, next_time - time.perf_counter())
            if sleep_time > 0:
                # 使用 wait 支持中断
                if self._stop_event.wait(timeout=sleep_time):
                    break

    def start(self):
        """启动定时任务线程"""
        if self._thread is not None and self._thread.is_alive():
            self.logger.warning("⚠️ 定时任务已在运行，忽略重复启动")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="PublisherScheduler")
        self._thread.start()
        self.logger.info(f"⏱️ 定时发布任务已启动（{1 / self.interval_sec:.1f}Hz）")

    def stop(self):
        """停止定时任务"""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self.logger.info("⏹️ 定时发布任务已停止")
