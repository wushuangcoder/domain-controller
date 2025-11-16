from enum import StrEnum
from typing import Final

# 基础常量
INJECTION_MACHINE_MONITORS_CHANNEL: Final = "inject_start"

# 默认算法
DEFAULT_ALGORITHM: Final = "geodesic_dynamic_trajectory"


# 默认速度
DEFAULT_SPEED: Final = 20.0

class Algorithm(StrEnum):
    """
    算法枚举类
    """
    ROAD_NETWORK_GLOBAL_ROUTE_PLANNER = "road_network_global_route_planner"
    GEODESIC_DYNAMIC_TRAJECTORY = "geodesic_dynamic_trajectory"



