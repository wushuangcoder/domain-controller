from typing import List, Dict, Any

from domain_controller.constants.fusion_role_enum import FusionRole
from domain_controller.controller.config_loader import ConfigLoader
from domain_controller.model.funsion_data import ParticipantTrajectory
from domain_controller.util.logger_setup import LoggerSetup


class MockSimulationData:
    def __init__(self):
        self.logger = LoggerSetup.get_logger()
        self.config = ConfigLoader.get_test_config()

    def mock_simulation_data(self, participant_trajectories: List[ParticipantTrajectory], main_merge_channel: str,
                             timestamp: str):
        if self.config:
            if self.config.get("simulation_flag", False):
                self.logger.info("模拟仿真数据")
                # 获取队列中的仿真数据
                mv_trajectory_flag = True
                obstacles_flag = True
                traffic_light_flag = True
                for role_data in participant_trajectories:
                    if role_data.role == FusionRole.MV_SIMULATION.value:
                        mv_trajectory_flag = False
                        # 生成仿真车辆数据
                        trajectory_list = self.mock_mv_trajectory_data()
                        if role_data.value is None:
                            role_data.value = trajectory_list
                        else:
                            role_data.value.extend(trajectory_list)
                    if role_data.role == FusionRole.OBSTACLES.value:
                        obstacles_flag = False
                        obstacles_list = self.mock_obstacles_data()
                        if role_data.value is None:
                            role_data.value = obstacles_list
                        else:
                            role_data.value.extend(obstacles_list)
                    if role_data.role == FusionRole.TRAFFIC_LIGHT.value:
                        traffic_light_flag = False
                        traffic_light_list = self.mock_traffic_light_data()
                        if role_data.value is None:
                            role_data.value = traffic_light_list
                        else:
                            role_data.value.extend(traffic_light_list)

                if obstacles_flag:
                    data = self.mock_obstacles_data()
                    if data is not None and data != []:
                        participant_trajectories.append(ParticipantTrajectory(
                            role=FusionRole.OBSTACLES.value,
                            source=main_merge_channel,
                            timestamp=timestamp,
                            timestampType="",
                            value=data,
                            requiresControl=None,
                            controlled=None,
                        ))
                if mv_trajectory_flag:
                    data = self.mock_mv_trajectory_data()
                    if data is not None and data != []:
                        participant_trajectories.append(ParticipantTrajectory(
                            role=FusionRole.MV_SIMULATION.value,
                            source=main_merge_channel,
                            timestamp=timestamp,
                            timestampType="",
                            value=data,
                            requiresControl=0,
                            controlled=0,
                        ))
                if traffic_light_flag:
                    data = self.mock_traffic_light_data()
                    if data is not None and data != []:
                        participant_trajectories.append(ParticipantTrajectory(
                            role=FusionRole.TRAFFIC_LIGHT.value,
                            source=main_merge_channel,
                            timestamp=timestamp,
                            timestampType="",
                            value=data,
                            requiresControl=None,
                            controlled=None,
                        ))

    def mock_obstacles_data(self) -> List[Dict[str, Any]]:
        """
        模拟障碍物数据
        :return:
        """
        data = [
            {
                "id": 1000,
                "type": "broken_car",
                "lng": 121.20298714696075,
                "lat": 31.292374279235283
            },
            {
                "id": 2000,
                "type": "cone",
                "lng": 121.20304884112863,
                "lat": 31.29242457868109
            },
            {
                "id": 1500,
                "type": "construction",
                "lng": None,
                "lat": None,
                "area": [
                    {"lat": 31.29251943398371, "lng": 121.20329475862643},
                    {"lat": 31.29250022758187, "lng": 121.20331821191553},
                    {"lat": 31.29252221752013, "lng": 121.20334459686},
                    {"lat": 31.29254309404248, "lng": 121.20332374949163}
                ]
            }
        ]
        self.logger.info("模拟障碍物数据: %s条", len(data))
        return data

    def mock_mv_trajectory_data(self) -> List[Dict[str, Any]]:
        """
        模拟仿真车辆数据
        :return:
        """
        data = []
        self.logger.info("模拟仿真车辆数据: %s条", len(data))
        return data

    def mock_traffic_light_data(self) -> List[Dict[str, Any]]:
        """
        模拟交通灯数据
        :return:
        """
        data = []
        self.logger.info("模拟交通灯数据: %s条", len(data))
        return data
