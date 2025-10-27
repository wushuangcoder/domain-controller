from datetime import datetime, timezone
from typing import Optional, Dict, Any, List


class TrajectoryBuilder:
    @staticmethod
    def build(
            globalTimeStamp: str,  # 毫秒级时间戳字符串，如 "1761094629944"
            frameId: int,
            id: str,
            name: str,
            longitude: float,
            latitude: float,
            courseAngle: float,
            speed: int,  # km/h
            lonAcc: float,  # m/s²
            latAcc: float,  # m/s²
            vehicleType: int,
            length: int,  # cm
            width: int,  # cm
            height: int,  # cm
            steeringWheelAngle: float,  # deg
            acceleratorPedal: float,  # %
            braking: float,  # %
            autoStatus: int,  # 0:人工, 1:自动
            indicatorStatus: int,  # 0:关, 1:左, 2:右
            blinkerStatus: int,  # 0:关, 1:开
            isPerception: int,  # 0:主车, 1:感知
            gear: float,  # 0-4
            wheelAngle: float,  # deg
            acceleration: float,  # m/s²
            # 可选字段（FALSE）
            timestamp: Optional[str] = None,  # 如 "2023-08-28 17:08:45.619"
            driveType: Optional[int] = None,  # 1:主车, 其他:背景车
            angularVelocityX: Optional[float] = None,  # 横摆角速度
            obuStatus: Optional[int] = None,  # 0:异常, 1:正常
            locationStatus: Optional[int] = None,  # 0:异常, 1:正常
            chassisStatus: Optional[int] = None,  # 0:异常, 1:正常
            futurePlanList: Optional[List[Dict]] = None,
            picLicense: Optional[str] = None,
            originalColor: Optional[int] = None,
            vehicleColor: Optional[int] = None,
    ) -> Dict[str, Any]:
        entry = {
            "globalTimeStamp": globalTimeStamp,
            "frameId": frameId,
            "id": id,
            "name": name,
            "longitude": longitude,
            "latitude": latitude,
            "courseAngle": courseAngle,
            "speed": speed,
            "lonAcc": lonAcc,
            "latAcc": latAcc,
            "vehicleType": vehicleType,
            "length": length,
            "width": width,
            "height": height,
            "steeringWheelAngle": steeringWheelAngle,
            "acceleratorPedal": acceleratorPedal,
            "braking": braking,
            "autoStatus": autoStatus,
            "indicatorStatus": indicatorStatus,
            "blinkerStatus": blinkerStatus,
            "isPerception": isPerception,
            "gear": gear,
            "wheelAngle": wheelAngle,
            "acceleration": acceleration,
        }

        # 添加可选字段（仅当非 None 时）
        if timestamp is not None:
            entry["timestamp"] = timestamp
        if driveType is not None:
            entry["driveType"] = driveType
        if angularVelocityX is not None:
            entry["angularVelocityX"] = angularVelocityX
        if obuStatus is not None:
            entry["obuStatus"] = obuStatus
        if locationStatus is not None:
            entry["locationStatus"] = locationStatus
        if chassisStatus is not None:
            entry["chassisStatus"] = chassisStatus
        if futurePlanList is not None:
            entry["futurePlanList"] = futurePlanList
        if picLicense is not None:
            entry["picLicense"] = picLicense
        if originalColor is not None:
            entry["originalColor"] = originalColor
        if vehicleColor is not None:
            entry["vehicleColor"] = vehicleColor

        return entry

    @staticmethod
    def build_minimal(
            id: str,
            frameId: int,
            longitude: float,
            latitude: float,
            courseAngle: float,
            speed: int,  # km/h
            globalTimeStamp,  # 若未提供，自动生成毫秒时间戳
            timestamp,
            # 必填字段已作为位置参数，其余必填字段使用合理默认值
            name: str = "测试车",
            vehicleType: int = 1,
            length: int = 500,
            width: int = 400,
            height: int = 200,
            steeringWheelAngle: float = 0.0,
            acceleratorPedal: float = 0.0,
            braking: float = 0.0,
            autoStatus: int = 1,
            indicatorStatus: int = 0,
            gear: float = 3.0,  # 默认 D 挡
            wheelAngle: float = 0.0,
            acceleration: float = 0.0,
            lonAcc: float = 0.0,
            latAcc: float = 0.0,
            driveType: int = 1,
            obuStatus: int = 1,
            locationStatus: int = 1,
            chassisStatus: int = 1,
            blinkerStatus: int = 0,
            isPerception: int = 1,
            # 可选字段
            angularVelocityX: Optional[float] = None,
            futurePlanList: Optional[List[Dict]] = None,
            picLicense: Optional[str] = None,
            originalColor: Optional[int] = None,
            vehicleColor: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        构建最小化轨迹点。
        必填字段（位置参数）: id, frameId, longitude, latitude, courseAngle, speed
        其余必填字段使用默认值，符合业务常见场景。
        """

        return TrajectoryBuilder.build(
            globalTimeStamp=globalTimeStamp,
            frameId=frameId,
            id=id,
            name=name,
            longitude=longitude,
            latitude=latitude,
            courseAngle=courseAngle,
            speed=speed,
            lonAcc=lonAcc,
            latAcc=latAcc,
            vehicleType=vehicleType,
            length=length,
            width=width,
            height=height,
            steeringWheelAngle=steeringWheelAngle,
            acceleratorPedal=acceleratorPedal,
            braking=braking,
            autoStatus=autoStatus,
            indicatorStatus=indicatorStatus,
            blinkerStatus=blinkerStatus,
            isPerception=isPerception,
            gear=gear,
            wheelAngle=wheelAngle,
            acceleration=acceleration,
            timestamp=timestamp,
            driveType=driveType,
            angularVelocityX=angularVelocityX,
            obuStatus=obuStatus,
            locationStatus=locationStatus,
            chassisStatus=chassisStatus,
            futurePlanList=futurePlanList,
            picLicense=picLicense,
            originalColor=originalColor,
            vehicleColor=vehicleColor,
        )
