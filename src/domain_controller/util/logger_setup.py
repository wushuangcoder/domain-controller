import logging
import sys
from pathlib import Path
from typing import Optional, Dict, Any


class LoggerSetup:
    _logger: Optional[logging.Logger] = None

    @classmethod
    def _get_log_level(cls, level_str: str) -> int:
        level_map = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL,
        }
        return level_map.get(level_str.upper(), logging.INFO)

    @classmethod
    def configure_logger(cls, config: Dict[str, Any]) -> logging.Logger:
        if cls._logger is not None:
            return cls._logger

        level = cls._get_log_level(config["level"])
        log_to_file = config.get("log_to_file", False)
        log_file_path = config.get("log_file", "log/app.log")

        logger = logging.getLogger("TrajectoryReporter")
        logger.setLevel(level)

        if logger.hasHandlers():
            return logger

        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        # 控制台 handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # 文件 handler（自动创建目录）
        if log_to_file:
            log_path = Path(log_file_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)  # 👈 自动创建 log/ 目录

            file_handler = logging.FileHandler(log_path, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        cls._logger = logger
        return cls._logger

    @classmethod
    def get_logger(cls) -> logging.Logger:
        if cls._logger is None:
            raise RuntimeError("Logger 未初始化，请先调用 configure_logger()")
        return cls._logger
