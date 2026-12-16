from typing import Any, List

from domain_controller.util.utils import generate_unique_random_numbers, to_bool


class Strategy41Utils:
    @staticmethod
    def parse_flag(value: Any) -> int | None:
        """0/1 值统一转换；缺失或无法识别返回 None。"""
        if isinstance(value, bool):
            return 1 if value else 0
        if isinstance(value, (int, float)):
            return 1 if value else 0
        if isinstance(value, str):
            v = value.strip().lower()
            if v in ("1", "true", "yes", "on"):
                return 1
            if v in ("0", "false", "no", "off"):
                return 0
        return None

    @staticmethod
    def apply_control_flags(points: List[dict], requires_control: int, controlled: int) -> None:
        """
        把受控标识写到每个轨迹点（value[] 的每个元素）。
        主车点使用 3.1 下发的真实值，感知假数据标记为不受控/未控制。
        """
        for point in points:
            is_main = Strategy41Utils.parse_flag(point.get("isPerception")) != 1
            point["requiresControl"] = int(requires_control) if is_main else 0
            point["controlled"] = int(controlled) if is_main else 0

    @staticmethod
    def init_random_numbers(config) -> List[int]:
        if config and to_bool(config.get("perception_flag")):
            return generate_unique_random_numbers(10000, 100000, 100)
        return []

    @staticmethod
    def should_enable_monitor(config) -> bool:
        return config and to_bool(config.get("monitor_flag"))

    @staticmethod
    def should_enable_perception(config) -> bool:
        return config and to_bool(config.get("perception_flag"))

    @staticmethod
    def infer_indicator_status(course_angle: float, prev_course_angle: float, threshold_deg: float = 5.0) -> int:
        """
        根据当前和上一帧的航向角变化判断转向灯状态。

        Args:
            course_angle: 当前航向角 [0, 360)
            prev_course_angle: 上一帧航向角 [0, 360)
            threshold_deg: 判定转向的最小角度变化（默认 5 度）

        Returns:
            0: 关闭, 1: 左转, 2: 右转
        """
        # 归一化角度差到 [-180, 180)
        delta = (course_angle - prev_course_angle + 180) % 360 - 180

        if abs(delta) < threshold_deg:
            return 0  # 未明显转向
        elif delta > 0:
            return 2  # 右转（航向角增大，顺时针）
        else:
            return 1  # 左转（航向角减小，逆时针）
