from typing import Dict, Any, List

from .base_strategy import CommandStrategy
from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup
import time

from domain_controller.controller.config_loader import ConfigLoader
from ..algorithm_handler.engine import execute_handler
from ..constants.constant import DEFAULT_ALGORITHM, DEFAULT_SPEED


def parse_participant_trajectories(participant_trajectories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    解析轨迹，生成结构：List[List[waypoint]]
    - 外层列表：每个 participant（按输入顺序）
    - 内层列表：该 participant 的所有轨迹点
    - 每个 waypoint 是 dict，包含 longitude/latitude/siteType 等
    """
    logger = LoggerSetup.get_logger()
    all_participants_waypoints: List[Dict[str, Any]] = []

    for participant_index, participant in enumerate(participant_trajectories):
        value_list = participant.get("value")
        if not value_list or not isinstance(value_list, list):
            logger.warning(f"⚠️ participant[{participant_index}] 缺少有效的 'value'，跳过")
            continue

        for point_idx, point in enumerate(value_list):
            try:
                longitude = float(point["longitude"])
                latitude = float(point["latitude"])
                site_type = int(point["siteType"])

                waypoint = {
                    "longitude": longitude,
                    "latitude": latitude,
                    "siteType": site_type,
                }

                if "courseAngle" in point:
                    course_angle = point.get("courseAngle")
                    if course_angle:
                        waypoint["courseAngle"] = course_angle
                if "speed" in point:
                    speed = point.get("speed")
                    if speed:
                        if speed == 0:
                            waypoint["speed"] = DEFAULT_SPEED
                        else:
                            waypoint["speed"] = speed
                    else:
                        waypoint["speed"] = DEFAULT_SPEED

                all_participants_waypoints.append(waypoint)

            except (KeyError, ValueError, TypeError) as e:
                logger.error(
                    f"❌ participant[{participant_index}], point[{point_idx}]: {e}, 原始: {point}"
                )
                # 可选择跳过该点，或整个 participant（这里选择跳过点）
                continue

    return all_participants_waypoints


class Strategy31(CommandStrategy):
    channel_key = "status"  # 回复发到 data 通道
    algorithm_config = ConfigLoader.get_algorithm_config()

    def handle(self, parsed_json: Dict[str, Any]) -> None:
        logger = LoggerSetup.get_logger()
        logger.info(f"收到3.1协议: {parsed_json}")

        # 解析3.1协议获取必要字段
        params = parsed_json.get("params")
        # 轨迹详情
        participant_trajectories = params.get("participantTrajectories")
        # 测试类型
        type = params.get("type")
        logger.info(f"✅ 测试类型: {type}")

        # 解析轨迹详情
        trajectories = parse_participant_trajectories(participant_trajectories)

        total_points = sum(len(pts) for pts in trajectories)
        device_context.clear_waypoints()

        logger.info(f"✅ 解析完成: 共 {total_points} 个轨迹点")
        device_context.set_waypoints(trajectories)

        # 生成主车轨迹
        execute_handler(self.algorithm_config.get("name", DEFAULT_ALGORITHM))

        # 2. 构建 3.2 响应（单次 or 周期？根据需求）
        def build_message():
            return {
                "type": 1,
                "deviceId": device_context.get_device_id(),
                "state": 1,
                "timestamp": int(time.time() * 1000)
            }

        # 3. 启动周期任务（或只发一次）
        self.task_manager.start_task(
            task_id="3.2",
            frequency_hz=1.0,
            message_factory=build_message,
            channel_type=self.channel
        )
