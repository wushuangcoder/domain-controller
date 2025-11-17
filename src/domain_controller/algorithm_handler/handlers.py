from typing import Callable, Dict

from domain_controller.algorithm.geodesic_dynamic_trajectory import geodesic_dynamic_trajectory
from domain_controller.algorithm.road_network_global_route_planner import road_network_global_route_planner
from domain_controller.map.init_map import MAP_DATA
from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup

# ===== 全局可变注册表（核心）=====
_HANDLERS: Dict[str, Callable] = {}


# ===== 统一后处理函数 =====
def standardize(result):
    device_context.clear_simulation_queue()
    logging = LoggerSetup.get_logger()
    logging.info(f"✅ 算法处理完成,共生成: {len(result)}个轨迹点")
    device_context.enqueue_main_batch(result)


# ===== 装饰器：注册并自动包装后处理 =====
def register_handler(name: str):
    """
    装饰器：注册一个处理器，并自动应用 standardize
    """

    def decorator(func):
        def wrapped(*args, **kwargs):
            raw = func(*args, **kwargs)
            return standardize(raw)

        _HANDLERS[name] = wrapped
        return wrapped

    return decorator


def list_handlers() -> list:
    """列出当前所有处理器名"""
    return list(_HANDLERS.keys())


@register_handler("road_network_global_route_planner")
def handle_geodesic_dynamic_trajectory():
    return geodesic_dynamic_trajectory(device_context.get_waypoints())


@register_handler("road_network_global_route_planner")
def handle_road_network_global_route_planner():
    return road_network_global_route_planner(MAP_DATA, device_context.get_waypoints())
