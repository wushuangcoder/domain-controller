from domain_controller.util.logger_setup import LoggerSetup


class HeartbeatHandler:

    def handle(self, raw_message: str) -> None:
        # 例如：收到 "ping"、"alive"、时间戳等
        logger = LoggerSetup.get_logger()
        logger.info(f"💓 心跳消息: {raw_message}")
        # 可选：回复 pong，或更新 last_seen 时间
