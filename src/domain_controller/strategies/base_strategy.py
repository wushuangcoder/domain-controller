from abc import ABC, abstractmethod
from typing import Dict, Any

from domain_controller.controller.redis_subscriber import RedisSubscriber
from domain_controller.controller.periodic_task_manager import PeriodicTaskManager
from domain_controller.controller.config_loader import ConfigLoader


class CommandStrategy(ABC):
    # 子类必须指定 channel_key，如 "data" 或 "status"
    channel_key: str

    def __init__(self, task_manager: PeriodicTaskManager, subscriber: RedisSubscriber):
        self.task_manager = task_manager
        self.subscriber = subscriber
        main_channels = ConfigLoader.get_main_channels()
        self._publish_channel = main_channels.get(self.channel_key)
        # if not self._publish_channel:
        #     raise ValueError(f"❌ 配置中缺少 [main] 下的 '{self.channel_key}' 字段")

    @property
    def channel(self) -> str:
        return self._publish_channel

    @abstractmethod
    def handle(self, parsed_json: Dict[str, Any]) -> None:
        """
        子类完全控制逻辑：
        - 是否更新 deviceId
        - 如何构建消息
        - 是否启动周期任务 / 发送单次响应
        """
        pass
