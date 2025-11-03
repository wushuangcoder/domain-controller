import time
import threading
from typing import List

from domain_controller.constants.fusion_role_enum import FusionRole
from domain_controller.model.funsion_data import ParticipantTrajectory
from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup


class SimulationHandler:
    def __init__(self):
        self.receive_count = 0
        self.last_time = time.time()
        self.receive_fps = 0
        self.receive_fps_lock = threading.Lock()
        self.logger = LoggerSetup.get_logger()

    def handle_simulation_message(self, channel: str, message: str, parse_func) -> None:
        with self.receive_fps_lock:
            self.receive_count += 1

        data = parse_func(message)
        device_context.enqueue_simulation_data(data)

        current = time.time()
        if current - self.last_time >= 1.0:
            with self.receive_fps_lock:
                self.receive_fps = self.receive_count
                self.receive_count = 0
                self.last_time = current

    def get_receive_fps(self) -> int:
        with self.receive_fps_lock:
            return self.receive_fps

    def process_simulation_data(self, participant_trajectories: List[ParticipantTrajectory], main_merge_channel: str,
                                timestamp: str):
        data = device_context.dequeue_simulation_data()
        if not data:
            return

        value = data.get("value")
        if not value:
            return

        trajectory_list = value.get("value")
        obstacles = value.get("obstacles")
        traffic_light = value.get("trafficLight")

        if trajectory_list:
            participant_trajectories.append(ParticipantTrajectory(
                role=FusionRole.MV_SIMULATION.value,
                source=main_merge_channel,
                timestamp=timestamp,
                timestampType="",
                value=trajectory_list
            ))

        if obstacles:
            self.logger.info("⚠️ 仿真数据中包含障碍物")
            participant_trajectories.append(ParticipantTrajectory(
                role=FusionRole.OBSTACLES.value,
                source=main_merge_channel,
                timestamp=timestamp,
                timestampType="",
                value=obstacles
            ))

        if traffic_light:
            # 重新封装交通灯数据
            new_traffic_light = [
                {'id': d.get('id'), 'value': d.get('value')}
                for d in traffic_light
            ]
            participant_trajectories.append(ParticipantTrajectory(
                role=FusionRole.TRAFFIC_LIGHT.value,
                source=main_merge_channel,
                timestamp=timestamp,
                timestampType="",
                value=new_traffic_light
            ))
