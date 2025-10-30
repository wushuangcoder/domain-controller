import tomllib
from pathlib import Path
import sys
from typing import Dict, Any

def get_project_root() -> Path:
    """获取程序根目录（兼容开发环境和 PyInstaller 打包环境）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后的环境
        return Path(sys.executable).parent
    else:
        # 开发环境：config_loader.py 在 controller/ 下，根目录是 parent.parent
        return Path(__file__).parent.parent

CONFIG_DIR = get_project_root() / "config"


class ConfigLoader:
    _cached_config: Dict[str, Any] = None

    @classmethod
    def _load_config(cls, filename: str = "app.toml") -> Dict[str, Any]:
        if cls._cached_config is not None:
            return cls._cached_config

        config_path = CONFIG_DIR / filename
        if not config_path.exists():
            raise FileNotFoundError(
                f"配置文件未找到: {config_path.resolve()}\n"
                f"请在程序目录下创建 'config/app.toml' 文件。\n"
                f"当前查找路径: {CONFIG_DIR}"
            )
        with config_path.open("rb") as f:
            cls._cached_config = tomllib.load(f)
        return cls._cached_config

    # ... 其他方法保持不变 ...
    @classmethod
    def get_redis_config(cls) -> Dict[str, Any]:
        return cls._load_config()["redis"]

    @classmethod
    def get_logging_config(cls) -> Dict[str, Any]:
        return cls._load_config()["logging"]

    @classmethod
    def get_main_channels(cls) -> Dict[str, str]:
        return cls._load_config()["main"]

    @classmethod
    def get_test_config(cls) -> Dict[str, Any]:
        return cls._load_config()["test"]

    @classmethod
    def get_kafka_config(cls) -> Dict[str, Any]:
        return cls._load_config()["kafka"]