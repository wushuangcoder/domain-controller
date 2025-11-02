import threading
from typing import Optional, List, Dict, Any
from collections import deque


class MonitorDataContext:
    _instance: Optional['MonitorDataContext'] = None
    _init_lock = threading.Lock()

    def __new__(cls) -> 'MonitorDataContext':
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._av_monitor_queue: deque[Dict[str, Any]] = deque(maxlen=10)
                    instance._av_monitor_queue_lock = threading.Lock()

                    instance._tessng_monitor_queue: deque[Dict[str, Any]] = deque(maxlen=10)
                    instance._tessng_monitor_queue_lock = threading.Lock()

                    cls._instance = instance
        return cls._instance

    def enqueue_tessng_data(self, data: Dict[str, Any]) -> None:
        with self._tessng_monitor_queue_lock:
            self._tessng_monitor_queue.append(dict(data))

    def dequeue_tessng_data(self) -> Optional[Dict[str, Any]]:
        with self._tessng_monitor_queue_lock:
            if self._tessng_monitor_queue:
                return self._tessng_monitor_queue.popleft()
            return None

    def get_tessng_monitor_queue_size(self) -> int:
        with self._tessng_monitor_queue_lock:
            if self._tessng_monitor_queue:
                return len(self._tessng_monitor_queue)
            return 0

    def clear_tessng_monitor_queue(self) -> None:
        with self._tessng_monitor_queue_lock:
            self._tessng_monitor_queue.clear()

    # ============ 主车数据队列操作 ============
    def enqueue_av_data(self, data: Dict[str, Any]) -> None:
        with self._av_monitor_queue_lock:
            self._av_monitor_queue.append(dict(data))

    def enqueue_av_batch(self, data_list: List[Dict[str, Any]]) -> None:
        with self._av_monitor_queue_lock:
            for item in data_list:
                self._av_monitor_queue.append(dict(item))

    def dequeue_av_data(self) -> Optional[Dict[str, Any]]:
        with self._av_monitor_queue_lock:
            if self._av_monitor_queue:
                return self._av_monitor_queue.popleft()
            return None

    def peek_av_data(self) -> Optional[Dict[str, Any]]:
        """返回主队列头部数据的副本（不移除）"""
        with self._av_monitor_queue_lock:
            if self._av_monitor_queue:
                return dict(self._av_monitor_queue[0])
            return None

    def is_av_monitor_queue_empty(self) -> bool:
        with self._av_monitor_queue_lock:
            return len(self._av_monitor_queue) == 0

    def get_av_monitor_queue_size(self) -> int:
        with self._av_monitor_queue_lock:
            return len(self._av_monitor_queue)

    def clear_av_monitor_queue(self) -> None:
        with self._av_monitor_queue_lock:
            self._av_monitor_queue.clear()

    # ============ 全局清理：按固定顺序加锁，避免死锁 ============
    def clear(self) -> None:
        with self._av_monitor_queue_lock:
            self._av_monitor_queue.clear()

        with self._tessng_monitor_queue_lock:
            self._tessng_monitor_queue.clear()


# 全局单例
monitor_data_context = MonitorDataContext()
