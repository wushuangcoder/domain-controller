import time
from typing import Dict, Any

from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup
from .base_strategy import CommandStrategy


class Strategy21(CommandStrategy):
    channel_key = "status"  # 回复发到 data 通道

    def handle(self, parsed_json: Dict[str, Any]) -> None:
        logger = LoggerSetup.get_logger()

        # 1. 从 2.1 请求中提取 deviceId 并更新全局上下文
        device_id = parsed_json.get("deviceId")
        if not device_id:
            logger.warning("⚠️ 2.1 指令缺少 deviceId，无法更新上下文")
            return

        device_context.set_device_id(device_id)
        logger.info(f"✅ 全局 deviceId 已更新为: {device_id}")

        # 2. 构建 2.2 响应
        #    deviceId 必须每帧从全局上下文读取：同名任务 2.2 已在运行时
        #    start_task 会直接返回（不会替换闭包），若闭包捕获首次的 device_id，
        #    后续 2.1 更新上下文后 2.2 仍会继续上报旧 ID。
        def build_message():
            return {
                "type": 0,
                "deviceId": device_context.get_device_id(),
                "state": 1,
                "timestamp": int(time.time() * 1000)
            }

        # 3. 启动周期任务（或只发一次）
        self.task_manager.start_task(
            task_id="2.2",
            frequency_hz=1.0,
            message_factory=build_message,
            channel_type=self.channel
        )
