import random
import time
from typing import Any, Optional, Dict


def to_bool(value: Any, default: bool = False) -> bool:
    """
    安全地将配置值转换为布尔类型。

    支持类型：
      - bool: 直接返回
      - str: 'true', '1', 'yes', 'on'（不区分大小写）→ True；其余 → False
      - int/float: 非零 → True；零 → False
      - None 或其他类型 → 返回 default（默认 False）

    Args:
        value: 待转换的值
        default: 转换失败时的默认值

    Returns:
        bool: 转换后的布尔值
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def get_current_timestamp_ms() -> int:
    """获取当前毫秒时间戳"""
    return int(time.time() * 1000)


def build_monitor_message(
        frame_id: int,
        task_id: int,
        record_id: int,
        implanter_monitor: Optional[Dict[str, Any]] = None,
        tessng_monitor: Optional[Dict[str, Any]] = None,
        av_monitor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    构造完整的监控消息结构。

    Args:
        frame_id: 当前帧号
        task_id: 任务ID
        record_id: 测试记录ID
        implanter_monitor: 注入机指标字典（如 None 则设为空对象 {}）
        tessng_monitor: TessNG 指标字典
        av_monitor: 车端指标字典

    Returns:
        符合规范的监控消息字典
    """
    return {
        "timestamp": get_current_timestamp_ms(),
        "frameId": frame_id,
        "taskId": task_id,
        "recordId": record_id,
        "implanterMonitor": implanter_monitor or {},
        "tessngMonitor": tessng_monitor or {},
        "avMonitor": av_monitor or {},
    }


def mock_implanter_monitor_data(
        frame_id: int,
        frame_rate: int = 10,
        main_vehicle_rate: int = 10,
        tessng_rate: int = 10,
        speed: float = 20.0,
        cpu_usage: float = 35.5,
        used_memory: float = 60.2,
        disk_usage: float = 70.0,
        outtx_rate: float = 10.5,
        intx_rate: float = 8.3,
        outrx_rate: float = 5.1,
        inrx_rate: float = 4.7,
        in_redis_delay: Optional[float] = None,  # 允许手动覆盖
        out_redis_delay: Optional[float] = None
) -> Dict[str, Any]:
    """
    构造 TessNG 监控指标的 mock 数据。
    inRedisDelay 和 outRedisDelay 默认在 [20, 200] ms 范围内随机生成。
    """
    # 如果未提供，则生成 20~200 之间的随机浮点数（保留2位小数）
    if in_redis_delay is None:
        in_redis_delay = round(random.uniform(20.0, 200.0), 2)
    if out_redis_delay is None:
        out_redis_delay = round(random.uniform(20.0, 200.0), 2)

    return {
        "timestamp": get_current_timestamp_ms(),
        "frameId": frame_id,
        "frameRate": frame_rate,
        "mainVehicleRate": main_vehicle_rate,
        "tessngRate": tessng_rate,
        "speed": round(speed, 2),
        "cpuUsage": round(cpu_usage, 2),
        "usedMemory": round(used_memory, 2),
        "diskUsage": round(disk_usage, 2),
        "inRedisDelay": in_redis_delay,
        "outRedisDelay": out_redis_delay,
        "outtxRate": round(outtx_rate, 2),
        "intxRate": round(intx_rate, 2),
        "outrxRate": round(outrx_rate, 2),
        "inrxRate": round(inrx_rate, 2),
    }


def perturb_coord(lat, lng, max_perturbation=5e-5):
    """
    在原始经纬度的小数第4~5位范围内（约±5米）添加随机扰动，
    返回扰动后的经纬度，保留原始精度（不主动截断）。

    参数:
        lat (float): 原始纬度
        lng (float): 原始经度
        max_perturbation (float): 最大扰动量，默认 0.00005（5e-5）

    返回:
        (new_lat, new_lng): 扰动后的经纬度（float，保持高精度）
    """
    # 生成 [-max_perturbation, +max_perturbation] 的随机偏移
    delta_lat = random.uniform(-max_perturbation, max_perturbation)
    delta_lng = random.uniform(-max_perturbation, max_perturbation)

    new_lat = lat + delta_lat
    new_lng = lng + delta_lng

    # 可选：确保不越界
    new_lat = max(-90.0, min(90.0, new_lat))
    new_lng = max(-180.0, min(180.0, new_lng))

    return new_lat, new_lng


def generate_unique_random_numbers(start, end, count):
    """
    在 [start, end] 范围内生成 count 个互不相同的随机整数。

    参数:
        start (int): 范围起始（包含）
        end (int): 范围结束（包含）
        count (int): 要生成的随机数个数

    返回:
        list[int]: 不重复的随机整数列表

    异常:
        ValueError: 如果 count > (end - start + 1)
    """
    if start > end:
        raise ValueError("start 不能大于 end")

    total_numbers = end - start + 1
    if count > total_numbers:
        raise ValueError(f"无法在 [{start}, {end}] 范围内生成 {count} 个不重复的数（最多 {total_numbers} 个）")

    return random.sample(range(start, end + 1), count)


def split_list(lst, n):
    """
    将列表分成 n 个子列表（长度尽可能相等）

    参数:
        lst: 原始列表
        n: 子列表数量（正整数）

    返回:
        list of lists
    """
    if n <= 0:
        raise ValueError("n 必须大于 0")
    if n >= len(lst):
        return [[x] for x in lst] + [[] for _ in range(n - len(lst))]

    k, m = divmod(len(lst), n)  # k=基础长度, m=前m个子列表多1个元素
    return [lst[i * k + min(i, m):(i + 1) * k + min(i + 1, m)] for i in range(n)]


# 示例使用
if __name__ == "__main__":
    original_lat = 31.291968618145873
    original_lng = 121.20371723792036

    print("原始坐标:")
    print(f"  {original_lat}, {original_lng}")

    print("\n扰动后（多次示例）:")
    for i in range(5):
        lat, lng = perturb_coord(original_lat, original_lng)
        print(f"  {lat}, {lng}")
