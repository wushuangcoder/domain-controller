import tomllib
from pathlib import Path
import sys
from typing import Dict, Any


def get_config_dir() -> Path:
    """
    获取配置目录：
    - 如果是 PyInstaller 打包的 exe：config 在 exe 所在目录下
    - 如果是开发环境：config 在项目根目录（即 Git 根目录）
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包模式
        exe_dir = Path(sys.executable).parent
        return exe_dir / "config"
    else:
        # 开发模式：假设从项目根目录运行，或通过 -m 运行
        # 回退到项目根目录下的 config/
        # 通过查找 pyproject.toml 定位项目根
        current = Path(__file__).parent.parent.parent  # src/domain_controller/ -> 项目根
        if (current / "pyproject.toml").exists():
            return current / "config"
        else:
            # 或者使用当前工作目录（谨慎）
            return Path.cwd() / "config"


CONFIG_DIR = get_config_dir()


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
