import tomllib
from pathlib import Path
from typing import Dict, Any

CONFIG_DIR = Path("config")


class ConfigLoader:
    @staticmethod
    def _load_config(filename: str = "app.toml") -> Dict[str, Any]:
        config_path = CONFIG_DIR / filename
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件未找到: {config_path.resolve()}")
        with config_path.open("rb") as f:
            return tomllib.load(f)

    @classmethod
    def get_redis_config(cls) -> Dict[str, Any]:
        return cls._load_config()["redis"]

    @classmethod
    def get_logging_config(cls) -> Dict[str, Any]:
        return cls._load_config()["logging"]

    @classmethod
    def get_main_channels(cls) -> Dict[str, str]:
        """返回 { "data": "...", "status": "...", "control": "..." }"""
        return cls._load_config()["main"]

    @classmethod
    def get_test_config(cls) -> Dict[str, str]:
        """返回 """
        return cls._load_config()["test"]

    @classmethod
    def get_kafka_config(cls) -> Dict[str, str]:
        """返回 """
        return cls._load_config()["kafka"]
