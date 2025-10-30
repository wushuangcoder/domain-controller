from enum import Enum


# 角色（av-主车；mvSimulation-背景车；trafficLight-交通灯数据；obstacles-障碍物数据）
class FusionRole(Enum):
    AV = "av"
    MV_SIMULATION = "mvSimulation"
    OBSTACLES = "obstacles"
    TRAFFIC_LIGHT = "trafficLight"
