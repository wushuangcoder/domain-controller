import json
from typing import Dict, Any, Optional

from domain_controller.handlers.heartbeat_handler import HeartbeatHandler
from domain_controller.util.logger_setup import LoggerSetup
from domain_controller.strategies import STRATEGY_REGISTRY


def parse_commod(raw_str: str) -> Optional[Dict[str, Any]]:
    """
    尝试将字符串解析为 JSON 字典。

    - 如果成功且结果是 dict：返回 Dict[str, Any]
    - 否则（非法 JSON / 非 dict）：视为心跳，打印日志，返回 None
    """
    logger = LoggerSetup.get_logger()

    if not isinstance(raw_str, str):
        heartbeat_handler = HeartbeatHandler()
        heartbeat_handler.handle(raw_str)
        return None

    # 去除首尾空白（避免因空格导致解析失败）
    stripped = raw_str.strip()
    if not stripped:
        logger.info("收到空消息")
        return None

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
        else:
            heartbeat_handler = HeartbeatHandler()
            heartbeat_handler.handle(raw_str)
            return None
    except json.JSONDecodeError:
        # 不是合法 JSON，视为心跳
        heartbeat_handler = HeartbeatHandler()
        heartbeat_handler.handle(raw_str)
        return None


class ControlCommandHandler:
    """
    控制指令处理器：根据消息 type 路由到对应策略类，
    由策略类自行处理 deviceId、响应构建、任务启动等逻辑。
    """

    def __init__(self, task_manager, subscriber):
        self.task_manager = task_manager
        self.logger = LoggerSetup.get_logger()
        self.subscriber = subscriber

    def handle(self, channel, command: str) -> None:
        """
        处理来自 control 通道的控制指令。

        :param command:
        """
        parsed_json = parse_commod(command)

        if parsed_json is None:
            return

        command_type = str(parsed_json.get("type", "")).strip()
        if not command_type:
            self.logger.error("❌ 控制指令缺少 'type' 字段")
            return

        if command_type not in STRATEGY_REGISTRY:
            self.logger.warning(f"⚠️ 未知的指令类型: '{command_type}'，已忽略")
            return

        try:
            # 实例化对应策略
            strategy_cls = STRATEGY_REGISTRY[command_type]
            strategy = strategy_cls(self.task_manager, self.subscriber)

            # 完全交由策略处理（包括 deviceId 更新、响应构建、任务启动等）
            strategy.handle(parsed_json)

        except Exception as e:
            self.logger.exception(f"💥 处理指令 type={command_type} 时发生异常: {e}")
