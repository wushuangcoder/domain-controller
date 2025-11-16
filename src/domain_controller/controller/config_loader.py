import tomllib
import warnings
from pathlib import Path
import sys
from typing import Dict, Any, Set, Optional


def find_project_root(start_path: Path, markers: Set[str]) -> Optional[Path]:
    """
    从 start_path 开始向上搜索，直到找到包含任意一个 markers 中指定文件/目录的目录，
    该目录被视为项目根目录。

    Args:
        start_path (Path): 开始搜索的起始路径。
        markers (Set[str]): 用于标识项目根目录的文件或目录名称集合。

    Returns:
        Optional[Path]: 找到的项目根目录路径，如果未找到则返回 None。
    """
    current_path = start_path.resolve()  # 获取绝对路径以避免符号链接问题
    while True:
        # 检查当前目录下是否存在任何一个标记
        if any((current_path / marker).exists() for marker in markers):
            return current_path

        # 移动到父目录
        parent_path = current_path.parent

        # 如果已经到达文件系统根目录（父目录等于自身），则停止搜索
        if parent_path == current_path:
            break

        current_path = parent_path

    return None


def get_config_dir() -> Path:
    """
    获取配置目录：
    - 如果是 PyInstaller 打包的 exe：config 在 exe 所在目录下
    - 如果是开发环境：config 在项目根目录下。
      项目根目录通过向上搜索包含 pyproject.toml 等标志的目录来确定。
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包模式
        exe_dir = Path(sys.executable).parent
        return exe_dir / "config"
    else:
        # 开发模式
        # 定义项目根目录的标志
        project_markers = {"pyproject.toml"}

        # 从当前模块文件所在目录开始向上搜索
        start_search_path = Path(__file__).parent

        project_root = find_project_root(start_search_path, project_markers)

        if project_root is not None:
            return project_root / "config"
        else:
            # 如果未能找到项目根目录，则发出警告并回退到当前工作目录
            warnings.warn(
                f"无法通过向上搜索找到项目根目录 (搜索标记: {project_markers})。"
                f"当前模块路径: {start_search_path}。"
                f"将回退到当前工作目录: {Path.cwd()}。",
                UserWarning,
                stacklevel=2  # 指向调用 get_config_dir 的地方
            )
            return Path.cwd() / "config"


# CONFIG_DIR 和 ConfigLoader 类保持不变...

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

    @classmethod
    def get_map_config(cls) -> Dict[str, Any]:
        return cls._load_config()["map"]

    @classmethod
    def get_algorithm_config(cls) -> Dict[str, Any]:
        return cls._load_config()["algorithm"]
