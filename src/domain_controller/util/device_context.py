import threading
from typing import Optional, List, Dict, Any
from collections import deque

# 仿真数据队列长度（太短导致仿真数据闪烁，太长导致融合的仿真数据时间滞后）
SIMULATION_QUEUE_LENGTH = 5


class DeviceContext:
    _instance: Optional['DeviceContext'] = None
    _init_lock = threading.Lock()

    def __new__(cls) -> 'DeviceContext':
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    # 每个字段独立的锁
                    instance._device_id: Optional[str] = None
                    instance._device_id_lock = threading.Lock()

                    # 3.1 下发的控制要求，供 4.2 上报读取；None 表示尚未下发
                    instance._requires_control: Optional[int] = None
                    instance._requires_control_lock = threading.Lock()

                    instance._waypoints: List[Dict[str, Any]] = []
                    instance._waypoints_lock = threading.Lock()

                    # 守估计：每条数据 ≈ 500 字节。
                    # 10Hz 运行 1 天432 MB内存
                    instance._main_queue: deque[Dict[str, Any]] = deque()
                    instance._main_queue_lock = threading.Lock()

                    instance._simulation_queue: deque[Dict[str, Any]] = deque(maxlen=SIMULATION_QUEUE_LENGTH)
                    instance._simulation_queue_lock = threading.Lock()

                    cls._instance = instance
        return cls._instance

    def set_device_id(self, device_id: str) -> None:
        with self._device_id_lock:
            self._device_id = device_id

    def get_device_id(self) -> Optional[str]:
        with self._device_id_lock:
            return self._device_id

    def set_requires_control(self, value: int) -> None:
        with self._requires_control_lock:
            self._requires_control = int(value)

    def get_requires_control(self) -> Optional[int]:
        with self._requires_control_lock:
            return self._requires_control

    def set_waypoints(self, waypoints: List[Dict[str, Any]]) -> None:
        with self._waypoints_lock:
            self._waypoints = [dict(wp) for wp in waypoints]

    def get_waypoints(self) -> List[Dict[str, Any]]:
        with self._waypoints_lock:
            return [dict(wp) for wp in self._waypoints]

    def clear_waypoints(self) -> None:
        with self._waypoints_lock:
            self._waypoints.clear()

    # ============ 仿真数据队列操作 ============
    def enqueue_simulation_data(self, data: Dict[str, Any]) -> None:
        if data is None:
            return
        if not isinstance(data, dict):
            return
        with self._simulation_queue_lock:
            self._simulation_queue.append(data)

    def dequeue_simulation_data(self) -> Optional[Dict[str, Any]]:
        with self._simulation_queue_lock:
            if self._simulation_queue:
                return self._simulation_queue.popleft()
            return None

    def get_simulation_queue_size(self) -> int:
        with self._simulation_queue_lock:
            if self._simulation_queue:
                return len(self._simulation_queue)
            return 0

    def clear_simulation_queue(self) -> None:
        with self._simulation_queue_lock:
            self._simulation_queue.clear()

    # ============ 主车数据队列操作 ============
    def enqueue_main_data(self, data: Dict[str, Any]) -> None:
        with self._main_queue_lock:
            self._main_queue.append(dict(data))

    def enqueue_main_batch(self, data_list: List[Dict[str, Any]]) -> None:
        with self._main_queue_lock:
            for item in data_list:
                self._main_queue.append(dict(item))

    def dequeue_main_data(self) -> Optional[Dict[str, Any]]:
        with self._main_queue_lock:
            if self._main_queue:
                return self._main_queue.popleft()
            return None

    def peek_main_data(self) -> Optional[Dict[str, Any]]:
        """返回主队列头部数据的副本（不移除）"""
        with self._main_queue_lock:
            if self._main_queue:
                return dict(self._main_queue[0])
            return None

    def is_main_queue_empty(self) -> bool:
        with self._main_queue_lock:
            return len(self._main_queue) == 0

    def get_main_queue_size(self) -> int:
        with self._main_queue_lock:
            return len(self._main_queue)

    def clear_main_queue(self) -> None:
        with self._main_queue_lock:
            self._main_queue.clear()

    # ============ 全局清理：按固定顺序加锁，避免死锁 ============
    def clear(self) -> None:
        # 按照字段声明顺序加锁，防止死锁（只要所有代码遵循相同顺序）
        with self._waypoints_lock:
            self._waypoints.clear()

        with self._main_queue_lock:
            self._main_queue.clear()

        with self._simulation_queue_lock:
            self._simulation_queue.clear()

        with self._requires_control_lock:
            self._requires_control = None


# 全局单例
device_context = DeviceContext()
