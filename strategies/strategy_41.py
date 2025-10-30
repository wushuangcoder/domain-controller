import json
import threading
import time
from dataclasses import asdict
from datetime import datetime
from typing import Dict, Any, List, Optional
from zoneinfo import ZoneInfo

from controller.config_loader import ConfigLoader
from controller.kafka_sender import KafkaProducerSingleton
from model.funsion_data import ParticipantTrajectory, TrajectoryMessage
from model.self_data import ReportBuilder
from model.trajectory import TrajectoryBuilder
from util.device_context import device_context
from util.logger_setup import LoggerSetup
from util.monitor_data_context import monitor_data_context
from util.utils import to_bool, mock_implanter_monitor_data, build_monitor_message, generate_unique_random_numbers, \
    split_list, perturb_coord
from .base_strategy import CommandStrategy


def mock_obstacles_data() -> List[dict[str, Any]]:
    return [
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
                {
                    "lat": 31.29251943398371,
                    "lng": 121.20329475862643
                },
                {
                    "lat": 31.29250022758187,
                    "lng": 121.20331821191553
                },
                {
                    "lat": 31.29252221752013,
                    "lng": 121.20334459686
                },
                {
                    "lat": 31.29254309404248,
                    "lng": 121.20332374949163
                }
            ]
        }]


def main_channel_monitor_handle(channel, message):
    logger = LoggerSetup.get_logger()
    try:
        # 尝试解析 JSON
        data_dict: dict = json.loads(message)
        monitor_data_context.enqueue_av_data(data_dict)
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON 解析失败 (channel={channel}): {message[:100]}... | 错误: {e}")
    except Exception as e:
        logger.exception(f"💥 处理 main 消息时发生异常 (channel={channel})")


def simulation_channel_monitor_handle(channel, message):
    logger = LoggerSetup.get_logger()
    try:
        # 尝试解析 JSON
        data_dict: dict = json.loads(message)
        monitor_data_context.enqueue_tessng_data(data_dict)
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON 解析失败 (channel={channel}): {message[:100]}... | 错误: {e}")
    except Exception as e:
        logger.exception(f"💥 处理 simulation 消息时发生异常 (channel={channel})")


def parsing_the_protocol(protocols) -> Dict[int, Dict[str, Any]]:
    protocols_content: Dict[int, Dict[str, Any]] = {}

    for index, protocol in enumerate(protocols):
        type = protocol.get("type")
        channel = protocol.get("channel")
        params = protocol.get("params")
        if type == 0:
            protocols_content[type] = {"channel": channel, "monitor_channel": params.get("monitorChannel")}
        elif type == 1:
            protocols_content[type] = {
                "channel": channel,
                "taskId": params.get("taskId"),
                "caseId": params.get("caseId"),
                "record_id": params.get("recordId"),
                "monitor_channel": params.get("monitorChannel"),
                "merge_data_channel": params.get("mergeDataChannel")
            }
    return protocols_content


def parse_data(raw_str: str) -> Optional[Dict[str, Any]]:
    """
    尝试将字符串解析为 JSON 字典。

    - 如果成功且结果是 dict：返回 Dict[str, Any]
    - 否则（非法 JSON / 非 dict）：视为心跳，打印日志，返回 None
    """
    logger = LoggerSetup.get_logger()

    if not isinstance(raw_str, str):
        return None

    # 去除首尾空白（避免因空格导致解析失败）
    stripped = raw_str.strip()
    if not stripped:
        logger.warning("收到空消息")
        return None

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
        else:
            return None
    except json.JSONDecodeError:
        # 不是合法 JSON，视为心跳
        return None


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

    # 计算仿真帧率
    receive_count = 0
    last_time = time.time()
    receive_fps = 0
    receive_fps_lock = threading.Lock()

    #  随机数
    random_numbers: List[int]

    # kafka
    producer = KafkaProducerSingleton()

    def handle(self, parsed_json: Dict[str, Any]) -> None:
        logger = LoggerSetup.get_logger()

        params = parsed_json.get("params")
        task_type = params.get("taskType")
        protocols = params.get("protocols")
        if task_type == 0:
            logger.info("✅ 任务结束")
            logger.info(parsed_json)
            self.stop_task()
        elif task_type == 1:
            logger.info("✅ 任务开始")
            self.start_task(protocols)
        else:
            logger.warning("⚠️ 未知的 type")

    def start_task(self, protocols):
        logger = LoggerSetup.get_logger()
        # 解析4.1
        protocol = parsing_the_protocol(protocols)
        logger.info("✅解析完成，协议内容为：{}".format(protocol))
        # 分解协议
        # 取出type为0的protocol
        listen_information = protocol.get(0)
        if listen_information:
            self.simulation_channel = listen_information.get("channel")
            # 监听通道
            self.subscriber.subscribe(self.simulation_channel, self.simulation_handle)

        self.main_channel = protocol.get(1).get("channel")
        self.main_channel_merge = protocol.get(1).get("merge_data_channel")
        self.main_channel_monitor = protocol.get(1).get("monitor_channel")
        self.task_id = protocol.get(1).get("taskId")
        self.case_id = protocol.get(1).get("caseId")
        self.record_id = protocol.get(1).get("record_id")

        # 启动任务，发送自身轨迹
        counter = [0]

        if self.config:
            if to_bool(self.config.get("perception_flag")):
                self.random_numbers = generate_unique_random_numbers(10000, 100000, 100)

        # 2. 构建 4.2 响应
        def build_message():
            now = datetime.now(ZoneInfo("Asia/Shanghai"))
            timestamp = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            global_time_stamp = str(int(now.timestamp() * 1000))
            counter[0] += 1
            current_count = counter[0]

            car_data = device_context.dequeue_main_data()

            # 尝试获取设备 ID（必须）
            device_id = device_context.get_device_id()
            if not device_id:
                logger.error("❌ device_id 未设置")
                return None

            # 如果有新数据，更新缓存的状态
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
                    logger.error(f"❌ 车辆数据无效: {e}")
                    if not hasattr(self, 'last_state'):
                        self.stop_task()
                        return None
            elif not hasattr(self, 'last_state'):
                # 无新数据且无历史状态
                logger.warning("⚠️ 无有效状态，无法构建轨迹")
                self.stop_task()
                return None
            else:
                self.last_state["speed"] = 0

            # 使用当前时间 + 最新有效状态 构建轨迹（关键！）
            trajectory = TrajectoryBuilder.build_minimal(
                id=self.last_state["device_id"],
                frameId=current_count,
                timestamp=timestamp,
                globalTimeStamp=global_time_stamp,
                longitude=self.last_state["longitude"],
                latitude=self.last_state["latitude"],
                courseAngle=self.last_state["courseAngle"],
                speed=self.last_state["speed"]
            )

            # 构造消息（统一逻辑）
            trajectory_list = [trajectory]

            # 感知车辆数据
            self.mock_perception_data(trajectory, trajectory_list)

            self_data = ReportBuilder.build(
                "trajectory",
                trajectory_list,
                timestamp_type="CREATE_TIME",
                runtime_timestamp=global_time_stamp
            )

            result = {self.main_channel: self_data}

            if self.main_channel_merge:
                participant_trajectories = []
                # 主车数据
                av_traj = ParticipantTrajectory(
                    role="av",
                    source=self.main_channel_merge,
                    timestamp=global_time_stamp,
                    timestampType="",
                    value=trajectory_list
                )
                participant_trajectories.append(av_traj)
                # 处理仿真数据
                if self.simulation_channel:
                    self.process_simulation_data(participant_trajectories)

                fusion_data = TrajectoryMessage(
                    taskId=self.task_id,
                    caseId=self.case_id,
                    participantTrajectories=participant_trajectories
                )
                result[self.main_channel_merge] = asdict(fusion_data)

            return result

        # 3. 启动周期任务（或只发一次）
        self.task_manager.start_task(
            task_id="4.2",
            frequency_hz=10.0,
            message_factory=build_message,
            channel_type=None
        )

        # 启动任务，发送自身轨迹
        monitor_counter = [0]

        def build_monitor_message() -> Dict[str, Any]:
            monitor_counter[0] += 1
            current_count = monitor_counter[0]
            data = {
                "timestamp": int(time.time() * 1000),
                "frameId": current_count,
                "receiveFPS": self.get_receive_fps(),
                "uploadFPS": 10,
                "status": 0,
                "driveStatus": 0,
                "algorithmStatus": 1,
                "inRedisDelay": 10,
                "outRedisDelay": self.subscriber.ping_delay_ms(),
            }

            # 可选字段，仅在提供时加入字典
            if self.last_state:
                data["longitude"] = self.last_state["longitude"]
                data["latitude"] = self.last_state["latitude"]
                data["speed"] = self.last_state["speed"]

            return data

        if self.main_channel_monitor:
            self.task_manager.start_task(
                task_id="4.3",
                frequency_hz=1.0,
                message_factory=build_monitor_message,
                channel_type=self.main_channel_monitor
            )

        # mock 数据
        self.test_data()

    def process_simulation_data(self, participant_trajectories):
        logger = LoggerSetup.get_logger()
        # 取一条仿真数据
        data = device_context.dequeue_simulation_data()
        # 打印队列长度
        # logger.info(f"⚠️ 仿真数据队列长度: {device_context.get_simulation_queue_size()}")
        if not data:
            return
        value = data.get("value")
        if value is not None:
            trajectory_list = value.get("value")
            traffic_light = value.get("trafficLight")
            obstacles = value.get("obstacles")
            timestamp = value.get("timestamp")
            if trajectory_list:
                mv_trajectory = ParticipantTrajectory(
                    role="mvSimulation",
                    source=self.main_channel_merge,
                    timestamp=timestamp,
                    timestampType="",
                    value=trajectory_list
                )
                participant_trajectories.append(mv_trajectory)
            if obstacles:
                logger.info(f"⚠️ 仿真数据中包含障碍物")
                ob_trajectory = ParticipantTrajectory(
                    role="obstacles",
                    source=self.main_channel_merge,
                    timestamp=timestamp,
                    timestampType="",
                    value=obstacles
                )
                participant_trajectories.append(ob_trajectory)
            # else:
            #     ob_trajectory = ParticipantTrajectory(
            #         role="obstacles",
            #         source=self.main_channel_merge,
            #         timestamp=timestamp,
            #         timestampType="",
            #         value=mock_obstacles_data()
            #     )
            #     participant_trajectories.append(ob_trajectory)
            if traffic_light:
                tl_trajectory = ParticipantTrajectory(
                    role="trafficLight",
                    source=self.main_channel_merge,
                    timestamp=timestamp,
                    timestampType="",
                    value=traffic_light
                )
                participant_trajectories.append(tl_trajectory)

    def stop_task(self):
        self.task_manager.stop_task(task_id="3.2")
        if self.simulation_channel:
            self.subscriber.unsubscribe(self.simulation_channel)
        self.task_manager.stop_task(task_id="4.2")
        self.task_manager.stop_task(task_id="4.3")
        device_context.clear()
        if self.config:
            if to_bool(self.config.get("monitor_flag")):
                self.task_manager.stop_task(task_id="4.4")

    def simulation_handle(self, channel, message):
        # 每收到一条消息，计数 +1
        with self.receive_fps_lock:
            self.receive_count += 1

        data = parse_data(message)
        device_context.enqueue_simulation_data(data)

        # 每隔 1 秒计算一次 FPS
        current_time = time.time()
        if current_time - self.last_time >= 1.0:
            with self.receive_fps_lock:
                self.receive_fps = self.receive_count
                self.receive_count = 0
                self.last_time = current_time

    def get_receive_fps(self):
        """获取当前帧率"""
        with self.receive_fps_lock:
            return self.receive_fps

    def test_data(self):
        if self.config:
            if to_bool(self.config.get("monitor_flag")):
                # 监听车端监控通道
                self.subscriber.subscribe(self.main_channel_monitor, main_channel_monitor_handle)
                # 监听仿真监控通道
                self.subscriber.subscribe(self.simulation_channel + "_monitor", simulation_channel_monitor_handle)

                # 启动任务，发送自身轨迹
                implanter_monitor_counter = [0]

                def build_injection_machine_message() -> Dict[str, Any]:
                    implanter_monitor_counter[0] += 1
                    current_count = implanter_monitor_counter[0]
                    av_monitor = monitor_data_context.dequeue_av_data()
                    tessng_monitor = monitor_data_context.dequeue_tessng_data()
                    implanter_monitor = mock_implanter_monitor_data(frame_id=current_count)
                    return build_monitor_message(current_count, self.task_id, self.record_id, implanter_monitor,
                                                 tessng_monitor, av_monitor)

                self.task_manager.start_task(
                    task_id="4.4",
                    frequency_hz=1.0,
                    message_factory=build_injection_machine_message,
                    channel_type="inject_start",
                    backend="kafka"
                )

    def mock_perception_data(self, trajectory: Dict[str, Any], trajectory_list: List[Dict[str, Any]]):
        if self.config:
            if to_bool(self.config.get("perception_flag")):
                device_id_number = split_list(self.random_numbers, 3)
                # 生成感知锥桶数据（ROAD_CONE-11）
                trajectory_list.extend(generate_perception_cone_bucket_data(device_id_number[0], trajectory))
                # 生成感知车数据（小客车-PASSENGER_CAR-1   大客车-BUS-3）
                trajectory_list.extend(generate_perception_car_data(device_id_number[1], trajectory))
                # 生成感知未知类型数据（UNKNOWN-10）
                trajectory_list.extend(generate_perception_unknown_data(device_id_number[2], trajectory))
                pass


def generate_perception_cone_bucket_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    waypoints = device_context.get_waypoints()
    # 获取起点经纬度
    first_point = waypoints[0]
    result: List[Dict[str, Any]] = []
    # 最大9
    for i in range(2):
        perturbation_value = i + 1 / 10000.0
        longitude = first_point.get("longitude") + perturbation_value
        latitude = first_point.get("latitude") + perturbation_value
        result.append(TrajectoryBuilder.build_minimal(
            id=str(random_numbers[i]),
            frameId=trajectory["frameId"],
            timestamp=trajectory["timestamp"],
            globalTimeStamp=trajectory["globalTimeStamp"],
            longitude=longitude,
            latitude=latitude,
            courseAngle=0,
            speed=0,
            isPerception=1,
            vehicleType=11,
            name=f"锥桶-" + str(i),
            driveType=0,
        ))
    return result


def generate_perception_car_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    # 最大10
    for i in range(3):
        latitude, longitude = perturb_coord(trajectory["latitude"], trajectory["longitude"])
        result.append(TrajectoryBuilder.build_minimal(
            id=str(random_numbers[i]),
            frameId=trajectory["frameId"],
            timestamp=trajectory["timestamp"],
            globalTimeStamp=trajectory["globalTimeStamp"],
            longitude=longitude,
            latitude=latitude,
            courseAngle=0,
            speed=0,
            isPerception=1,
            vehicleType=1,
            name=f"感知车-" + str(i),
            driveType=0,
        ))
    return result


def generate_perception_unknown_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    # 最大10
    for i in range(2):
        latitude, longitude = perturb_coord(trajectory["latitude"], trajectory["longitude"])
        result.append(TrajectoryBuilder.build_minimal(
            id=str(random_numbers[i]),
            frameId=trajectory["frameId"],
            timestamp=trajectory["timestamp"],
            globalTimeStamp=trajectory["globalTimeStamp"],
            longitude=longitude,
            latitude=latitude,
            courseAngle=0,
            speed=0,
            isPerception=1,
            vehicleType=10,
            name=f"未知类型-" + str(i),
            driveType=0,
        ))
    return result
