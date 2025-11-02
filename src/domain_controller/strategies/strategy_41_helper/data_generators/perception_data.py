from typing import List, Dict, Any

from domain_controller.model.trajectory import TrajectoryBuilder
from domain_controller.util.device_context import device_context
from domain_controller.util.utils import perturb_coord

# 锥桶数量
CONE_BUCKET_COUNT = 2
# 小客车数据量
CAR_COUNT = 3
# 未知类型数量
UNKNOWN_TYPE_COUNT = 2


def generate_perception_cone_bucket_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    waypoints = device_context.get_waypoints()
    first_point = waypoints[0]
    result = []
    for i in range(CONE_BUCKET_COUNT):
        perturbation = (i + 1) / 10000.0
        longitude = first_point["longitude"] + perturbation
        latitude = first_point["latitude"] + perturbation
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
            name=f"锥桶-{i}",
            driveType=0,
        ))
    return result


def generate_perception_car_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    result = []
    for i in range(CAR_COUNT):
        lat, lng = perturb_coord(trajectory["latitude"], trajectory["longitude"])
        result.append(TrajectoryBuilder.build_minimal(
            id=str(random_numbers[i]),
            frameId=trajectory["frameId"],
            timestamp=trajectory["timestamp"],
            globalTimeStamp=trajectory["globalTimeStamp"],
            longitude=lng,
            latitude=lat,
            courseAngle=0,
            speed=0,
            isPerception=1,
            vehicleType=1,
            name=f"感知车-{i}",
            driveType=0,
        ))
    return result


def generate_perception_unknown_data(random_numbers: List[int], trajectory: Dict[str, Any]) -> List[Dict[str, Any]]:
    result = []
    for i in range(UNKNOWN_TYPE_COUNT):
        lat, lng = perturb_coord(trajectory["latitude"], trajectory["longitude"])
        result.append(TrajectoryBuilder.build_minimal(
            id=str(random_numbers[i]),
            frameId=trajectory["frameId"],
            timestamp=trajectory["timestamp"],
            globalTimeStamp=trajectory["globalTimeStamp"],
            longitude=lng,
            latitude=lat,
            courseAngle=0,
            speed=0,
            isPerception=1,
            vehicleType=10,
            name=f"未知类型-{i}",
            driveType=0,
        ))
    return result
