import threading
from typing import Dict, Any, List

from .base_strategy import CommandStrategy
from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup
from domain_controller.util.utils_41 import Strategy41Utils
import time

from domain_controller.controller.config_loader import ConfigLoader
from ..algorithm_handler.engine import execute_handler
from ..constants.constant import DEFAULT_ALGORITHM, DEFAULT_SPEED


def parse_participant_trajectories(participant_trajectories: List[Dict[str, Any]], reference_speed) -> List[
    Dict[str, Any]]:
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
                            waypoint["speed"] = reference_speed
                        else:
                            waypoint["speed"] = speed
                    else:
                        waypoint["speed"] = reference_speed

                all_participants_waypoints.append(waypoint)

            except (KeyError, ValueError, TypeError) as e:
                logger.error(
                    f"❌ participant[{participant_index}], point[{point_idx}]: {e}, 原始: {point}"
                )
                # 可选择跳过该点，或整个 participant（这里选择跳过点）
                continue

    return all_participants_waypoints


_strategy31_lock = threading.Lock()


class Strategy31(CommandStrategy):
    channel_key = "status"  # 回复发到 data 通道
    algorithm_config = ConfigLoader.get_algorithm_config()
    config = ConfigLoader.get_test_config()

    def handle(self, parsed_json: Dict[str, Any]) -> None:
        logger = LoggerSetup.get_logger()
        logger.info(f"收到3.1协议: {parsed_json}")

        params = parsed_json.get("params") or {}
        participant_trajectories = params.get("participantTrajectories")
        test_type = params.get("type")
        logger.info(f"✅ 测试类型: {test_type}")

        # 3.1 下发控制要求，存入全局上下文供 4.2 上报使用
        raw_requires = params.get(
            "requiresControl",
            params.get(
                "requires_control",
                parsed_json.get("requiresControl", parsed_json.get("requires_control")),
            ),
        )
        requires_control = Strategy41Utils.parse_flag(raw_requires)
        if requires_control is None:
            logger.warning(
                f"⚠️ 3.1 缺少有效的 requiresControl（原始值: {raw_requires!r}），按 0 记录"
            )
            requires_control = 0
        device_context.set_requires_control(requires_control)
        logger.info(f"✅ requiresControl = {requires_control}")

        speed = self.config.get("reference_speed", DEFAULT_SPEED)
        trajectories = parse_participant_trajectories(participant_trajectories, speed)

        # ✅ 修正：trajectories 是扁平列表
        total_points = len(trajectories)
        logger.info(f"✅ 解析完成: 共 {total_points} 个轨迹点")

        # ✅ 将所有对 device_context 的操作放入锁内
        with _strategy31_lock:
            logger.info("开始运行算法")
            device_context.clear_waypoints()
            device_context.set_waypoints(trajectories)

            start_time = time.perf_counter()
            algo_name = self.algorithm_config.get("name", DEFAULT_ALGORITHM)
            execute_handler(algo_name)
            end_time = time.perf_counter()
            elapsed_ms = (end_time - start_time) * 1000

            device_id = device_context.get_device_id()
            logger.info(f"⏱️ 算法 '{algo_name}' 执行耗时: {elapsed_ms:.2f} ms")

        # 停止旧任务（注意：stop_task 是否线程安全？建议也在锁内或确保 task_manager 安全）
        self.task_manager.stop_task("3.2")

        def build_message():
            return {
                "type": 1,
                "deviceId": device_id,  # 使用缓存值，避免锁外读取 device_context
                "state": 1,
                "timestamp": int(time.time() * 1000)
            }

        self.task_manager.start_task(
            task_id="3.2",
            frequency_hz=1.0,
            message_factory=build_message,
            channel_type=self.channel
        )
