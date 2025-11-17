from domain_controller.constants.constant import Algorithm, DEFAULT_ALGORITHM
from domain_controller.controller.config_loader import ConfigLoader
from domain_controller.map.geojson_parser import GeoJsonParser
from pathlib import Path


def init_map_data():
    config = ConfigLoader.get_algorithm_config()
    algorithm_name = config.get("name", DEFAULT_ALGORITHM)
    if algorithm_name == Algorithm.ROAD_NETWORK_GLOBAL_ROUTE_PLANNER:
        map_config = ConfigLoader.get_map_config()
        map_file = map_config.get("map_file")
        if map_file is None:
            raise Exception(f"地图文件为空")
        file_path = Path(map_file)
        if not file_path.is_file():
            raise Exception(f"地图文件不存在:{map_file}")
        parser = GeoJsonParser(map_file)
        print(f"地图文件: {map_file}")
        return parser
    return None


# 全局变量，在模块加载时初始化一次
MAP_DATA = init_map_data()
