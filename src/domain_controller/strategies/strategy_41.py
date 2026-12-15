import json
from dataclasses import asdict
from datetime import datetime
from typing import Dict, Any
from zoneinfo import ZoneInfo

from domain_controller.constants.constant import INJECTION_MACHINE_MONITORS_CHANNEL
from domain_controller.controller.config_loader import ConfigLoader
from domain_controller.controller.periodic_task_manager import PeriodicTaskManager
from domain_controller.controller.redis_subscriber import RedisSubscriber
from domain_controller.model.funsion_data import TrajectoryMessage, ParticipantTrajectory
from domain_controller.model.self_data import ReportBuilder
from domain_controller.model.trajectory import TrajectoryBuilder
from domain_controller.util.device_context import device_context
from domain_controller.util.logger_setup import LoggerSetup
from domain_controller.util.utils import split_list
from domain_controller.util.utils_41 import Strategy41Utils
from .base_strategy import CommandStrategy
from .strategy_41_helper.data_generators.mock_simulation_data import MockSimulationData
from .strategy_41_helper.data_generators.monitor_data import build_main_monitor_message, build_injection_monitor_message
from .strategy_41_helper.data_generators.perception_data import generate_perception_cone_bucket_data, \
    generate_perception_car_data, generate_perception_unknown_data
from .strategy_41_helper.data_generators.simulation_handler import SimulationHandler
from .strategy_41_helper.protocol_parser import parsing_the_protocol, parse_data


# 通道处理函数（移到顶部或单独文件，这里简化）
def main_channel_monitor_handle(channel, message):
    logger = LoggerSetup.get_logger()
    try:
        data_dict = json.loads(message)
        from domain_controller.util.monitor_data_context import monitor_data_context
        monitor_data_context.enqueue_av_data(data_dict)
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON 解析失败 (channel={channel}): {message[:100]}... | 错误: {e}")


def simulation_channel_monitor_handle(channel, message):
    logger = LoggerSetup.get_logger()
    try:
        data_dict = json.loads(message)
        from domain_controller.util.monitor_data_context import monitor_data_context
        monitor_data_context.enqueue_tessng_data(data_dict)
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON 解析失败 (channel={channel}): {message[:100]}... | 错误: {e}")


class Strategy41(CommandStrategy):
    config = ConfigLoader.get_test_config()
    channel_key = "data"
    simulation_channel = None
    main_channel = None
    main_channel_merge = None
    main_channel_monitor = None
    task_id = None
    case_id = None
    record_id = None
    last_state = {}

    def __init__(self, task_manager: PeriodicTaskManager, subscriber: RedisSubscriber):
        super().__init__(task_manager, subscriber)
        self.random_numbers = None
        self.sim_handler = SimulationHandler()
        self.mock_simulation_data = MockSimulationData()

    def handle(self, parsed_json: Dict[str, Any]) -> None:
        logger = LoggerSetup.get_logger()
        params = parsed_json.get("params")
        task_type = params.get("taskType")
        protocols = params.get("protocols")
        if task_type == 0:
            logger.info("✅ 平台发送任务结束")
            logger.info(parsed_json)
            self.stop_task()
        elif task_type == 1:
            logger.info("✅ 任务开始")
            self.task_manager.stop_task("3.2")
            self.start_task(protocols)
        else:
            logger.warning("⚠️ 未知的 type")

    def start_task(self, protocols):
        logger = LoggerSetup.get_logger()
        protocol = parsing_the_protocol(protocols)
        logger.info(f"✅ 解析完成，协议内容为：{protocol}")

        listen_info = protocol.get(0)
        if listen_info:
            self.simulation_channel = listen_info["channel"]
            self.subscriber.subscribe(self.simulation_channel, self._simulation_callback)

        main_info = protocol[1]
        self.main_channel = main_info["channel"]
        self.main_channel_merge = main_info.get("mergeDataChannel")
        self.main_channel_monitor = main_info.get("monitorChannel")
        self.task_id = main_info["taskId"]
        self.case_id = main_info["caseId"]
        self.record_id = main_info["recordId"]

        # 初始化随机数
        self.random_numbers = Strategy41Utils.init_random_numbers(self.config)

        if device_context.get_requires_control() is None:
            logger.warning("⚠️ 尚未收到 3.1 的 requiresControl，4.2 上报按 0 处理")

        # 启动轨迹上报任务
        self._start_trajectory_task()

        # 启动监控上报任务
        if self.main_channel_monitor:
            self._start_monitor_task()
        else:
            self.main_channel_monitor = self.main_channel + "_monitor"
            self._start_monitor_task()

        # 启动注入监控（如启用）
        if Strategy41Utils.should_enable_monitor(self.config):
            self._start_injection_monitor()

    def _simulation_callback(self, channel, message):
        self.sim_handler.handle_simulation_message(channel, message, parse_data)

    def _start_trajectory_task(self):
        counter = [0]

        def build_message():
            now = datetime.now(ZoneInfo("Asia/Shanghai"))
            timestamp = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            global_ts = str(int(now.timestamp() * 1000))
            counter[0] += 1

            car_data = device_context.dequeue_main_data()
            device_id = device_context.get_device_id()
            if not device_id:
                LoggerSetup.get_logger().error("❌ device_id 未设置")
                return None

            # 上一帧航向角
            prev_course_angle = self.last_state.get("courseAngle", 0)

            if car_data:
                try:
                    self.last_state = {
                        "device_id": device_id,
                        "longitude": float(car_data["longitude"]),
                        "latitude": float(car_data["latitude"]),
                        "courseAngle": float(car_data["courseAngle"]),
                        "speed": float(car_data["speed"]),
                    }
                except (TypeError, ValueError, KeyError) as e:
                    LoggerSetup.get_logger().error(f"❌ 车辆数据无效: {e}")
                    if not self.last_state:
                        return None
            elif not self.last_state:
                return None
            else:
                self.last_state["speed"] = 0

            # 当前航向角
            course_angle = self.last_state.get("courseAngle", 0)
            indicator_status = Strategy41Utils.infer_indicator_status(course_angle, prev_course_angle)
            # 如果速度为0，亮双闪灯(双闪灯状态（0：关闭 1：打开）)
            blinker_status = 0
            if self.last_state.get("speed", 0) < 1:
                blinker_status = 1

            trajectory = TrajectoryBuilder.build_minimal(
                id=self.last_state["device_id"],
                frameId=counter[0],
                timestamp=timestamp,
                globalTimeStamp=global_ts,
                longitude=self.last_state["longitude"],
                latitude=self.last_state["latitude"],
                courseAngle=self.last_state["courseAngle"],
                speed=self.last_state["speed"],
                indicatorStatus=indicator_status,
                blinkerStatus=blinker_status
            )

            trajectory_list = [trajectory]

            if Strategy41Utils.should_enable_perception(self.config):
                nums = self.random_numbers
                split_nums = split_list(nums, 3)
                trajectory_list.extend(generate_perception_cone_bucket_data(split_nums[0], trajectory))
                trajectory_list.extend(generate_perception_car_data(split_nums[1], trajectory))
                trajectory_list.extend(generate_perception_unknown_data(split_nums[2], trajectory))

            requires_control = device_context.get_requires_control()
            if requires_control is None:
                requires_control = 0
            controlled = 1

            self_data = ReportBuilder.build(
                "trajectory", trajectory_list,
                timestamp_type="CREATE_TIME",
                runtime_timestamp=global_ts,
                requiresControl=requires_control,
                controlled=controlled,
            )

            result = {self.main_channel: self_data}

            if self.main_channel_merge:
                parts = [
                    ParticipantTrajectory(
                        role="av",
                        source=self.main_channel_merge,
                        timestamp=global_ts,
                        timestampType="",
                        value=trajectory_list,
                        requiresControl=requires_control,
                        controlled=controlled,
                    )
                ]
                self.sim_handler.process_simulation_data(parts, self.main_channel_merge, global_ts)
                self.mock_simulation_data.mock_simulation_data(parts, self.main_channel_merge, global_ts)
                fusion = TrajectoryMessage(
                    taskId=self.task_id,
                    caseId=self.case_id,
                    participantTrajectories=parts
                )
                fusion_dict = asdict(fusion)
                # 没有实际值的角色不输出这两个 key（obstacles/trafficLight 等）
                for participant in fusion_dict.get("participantTrajectories", []):
                    for key in ("requiresControl", "controlled"):
                        if participant.get(key) is None:
                            participant.pop(key, None)
                result[self.main_channel_merge] = fusion_dict

            return result

        self.task_manager.start_task("4.2", 10.0, message_factory=build_message,
                                     channel_type=None)

    def _start_monitor_task(self):
        monitor_counter = [0]

        def build_msg():
            monitor_counter[0] += 1
            return build_main_monitor_message(
                monitor_counter[0],
                self.last_state,
                self.sim_handler.get_receive_fps(),
                self.subscriber.ping_delay_ms()
            )

        self.task_manager.start_task("4.3", 10.0, message_factory=build_msg,
                                     channel_type=self.main_channel_monitor)

    def _start_injection_monitor(self):
        self.subscriber.subscribe(self.main_channel_monitor, main_channel_monitor_handle)
        self.subscriber.subscribe(self.simulation_channel + "_monitor", simulation_channel_monitor_handle)

        inj_counter = [0]

        def build_inj_msg():
            inj_counter[0] += 1
            return build_injection_monitor_message(inj_counter[0], self.task_id, self.record_id)

        self.task_manager.start_task("4.4", 1.0, message_factory=build_inj_msg,
                                     channel_type=INJECTION_MACHINE_MONITORS_CHANNEL,
                                     backend="kafka")

    def stop_task(self):
        self.task_manager.stop_task("3.2")
        if self.simulation_channel:
            self.subscriber.unsubscribe(self.simulation_channel)
        self.task_manager.stop_task("4.2")
        self.task_manager.stop_task("4.3")
        device_context.clear()
        if Strategy41Utils.should_enable_monitor(self.config):
            self.task_manager.stop_task("4.4")
