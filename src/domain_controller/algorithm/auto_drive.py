import math
from typing import List, Dict, Any

# ======================
# 常量
# ======================
R = 6378137.0  # WGS84 地球半径 (米)
DT = 0.1  # 时间步长 (秒)
MAX_STEP_DISTANCE = 1.0  # 最大步长 (米)
PRE_DISTANCE = 5.0  # 反向延伸距离 (米)
MIN_SPEED_KMH = 10  # 最小仿真速度（km/h），用于 speed=0 的情况
KMH_TO_MPS = 1000.0 / 3600.0  # km/h → m/s


# ======================
# 工具函数（保持不变）
# ======================

def deg2rad(deg):
    return deg * math.pi / 180.0


def rad2deg(rad):
    return rad * 180.0 / math.pi


def haversine_distance(lat1, lon1, lat2, lon2):
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def destination_point(lat, lon, bearing_rad, distance):
    ang_dist = distance / R
    lat2 = math.asin(math.sin(lat) * math.cos(ang_dist) +
                     math.cos(lat) * math.sin(ang_dist) * math.cos(bearing_rad))
    lon2 = lon + math.atan2(math.sin(bearing_rad) * math.sin(ang_dist) * math.cos(lat),
                            math.cos(ang_dist) - math.sin(lat) * math.sin(lat2))
    lon2 = (lon2 + 3 * math.pi) % (2 * math.pi) - math.pi
    return lat2, lon2


def interpolate_great_circle(lat1, lon1, lat2, lon2, fraction):
    if fraction <= 0:
        return lat1, lon1
    if fraction >= 1:
        return lat2, lon2
    d = haversine_distance(lat1, lon1, lat2, lon2) / R
    if d < 1e-12:
        return lat1, lon1
    A = math.sin((1 - fraction) * d) / math.sin(d)
    B = math.sin(fraction * d) / math.sin(d)
    x = A * math.cos(lat1) * math.cos(lon1) + B * math.cos(lat2) * math.cos(lon2)
    y = A * math.cos(lat1) * math.sin(lon1) + B * math.cos(lat2) * math.sin(lon2)
    z = A * math.sin(lat1) + B * math.sin(lat2)
    lat = math.atan2(z, math.sqrt(x * x + y * y))
    lon = math.atan2(y, x)
    return lat, lon


# ======================
# 主函数：返回 List[Dict[str, Any]]
# ======================

def simulate_from_waypoint_objects(waypoints: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    输入 waypoints: 每个元素为 dict，包含：
        - "longitude": float (度)
        - "latitude": float (度)
        - "courseAngle": float (度, 忽略！)
        - "speed": float (km/h, 用于输出和仿真速度)

    返回轨迹点列表，每个点为 dict：
        - "timestamp": float (秒)
        - "latitude": float (度)
        - "longitude": float (度)
        - "courseAngle": float (度, **真实运动方向**)
        - "speed": float (km/h, 原始值)
    """
    if len(waypoints) < 2:
        raise ValueError("At least two waypoints required.")

    # 转为弧度，仅用 lat/lon
    wp_rad = []
    speeds_kmh = []
    for wp in waypoints:
        lat = deg2rad(wp["latitude"])
        lon = deg2rad(wp["longitude"])
        wp_rad.append((lat, lon))
        speed = wp.get("speed")
        if not speed:
            speeds_kmh.append(MIN_SPEED_KMH)
        else:
            speeds_kmh.append(float(speed))

    # === 计算起点 P₋₁：用 P0→P1 的真实航向反向 5 米 ===
    bearing_0_to_1 = math.atan2(
        math.sin(wp_rad[1][1] - wp_rad[0][1]) * math.cos(wp_rad[1][0]),
        math.cos(wp_rad[0][0]) * math.sin(wp_rad[1][0]) -
        math.sin(wp_rad[0][0]) * math.cos(wp_rad[1][0]) * math.cos(wp_rad[1][1] - wp_rad[0][1])
    )
    bearing_back = (bearing_0_to_1 + math.pi) % (2 * math.pi)
    P_minus1 = destination_point(wp_rad[0][0], wp_rad[0][1], bearing_back, PRE_DISTANCE)

    # === 计算终点 Pₙ₊₁：用 Pₙ₋₁→Pₙ 的真实航向正向 5 米 ===
    n = len(wp_rad) - 1
    bearing_n_minus1_to_n = math.atan2(
        math.sin(wp_rad[n][1] - wp_rad[n - 1][1]) * math.cos(wp_rad[n][0]),
        math.cos(wp_rad[n - 1][0]) * math.sin(wp_rad[n][0]) -
        math.sin(wp_rad[n - 1][0]) * math.cos(wp_rad[n][0]) * math.cos(wp_rad[n][1] - wp_rad[n - 1][1])
    )
    P_plus1 = destination_point(wp_rad[n][0], wp_rad[n][1], bearing_n_minus1_to_n, PRE_DISTANCE)

    # === 构建完整路径 ===
    full_path = [P_minus1] + wp_rad + [P_plus1]  # [P₋₁, P0, ..., Pn, Pₙ₊₁]

    # === 为每一段分配原始 speed（用于输出和仿真）===
    # 段: P₋₁→P0 使用 P0 的 speed
    # 段: P0→P1 使用 P0 的 speed
    # ...
    # 段: Pₙ→Pₙ₊₁ 使用 Pₙ 的 speed
    full_speed_kmh = [speeds_kmh[0]] + speeds_kmh + [speeds_kmh[-1]]

    output: List[Dict[str, Any]] = []

    for i in range(len(full_path) - 1):
        A = full_path[i]
        B = full_path[i + 1]
        seg_speed_kmh = full_speed_kmh[i]

        # 仿真速度（防0）
        sim_speed_kmh = seg_speed_kmh if seg_speed_kmh > 0 else MIN_SPEED_KMH
        sim_speed_mps = sim_speed_kmh * KMH_TO_MPS

        # === 计算本段的真实航向（A → B）===
        dlon = B[1] - A[1]
        y = math.sin(dlon) * math.cos(B[0])
        x = math.cos(A[0]) * math.sin(B[0]) - math.sin(A[0]) * math.cos(B[0]) * math.cos(dlon)
        true_bearing_rad = math.atan2(y, x)
        true_bearing_deg = (rad2deg(true_bearing_rad) + 360.0) % 360.0

        # 输出起点
        if i == 0:
            t = 0.0
            lat_out = rad2deg(A[0])
            lon_out = rad2deg(A[1])
            point = {
                "timestamp": round(t, 1),
                "latitude": round(lat_out, 8),
                "longitude": round(lon_out, 8),
                "courseAngle": round(true_bearing_deg, 2),
                "speed": round(seg_speed_kmh, 2)
            }
            output.append(point)

        D = haversine_distance(A[0], A[1], B[0], B[1])
        if D < 1e-3:
            continue

        n_time = max(1, int(round(D / (sim_speed_mps * DT))))
        n_dist = max(1, int(math.ceil(D / MAX_STEP_DISTANCE)))
        n_steps = max(n_time, n_dist)

        for step in range(1, n_steps + 1):
            frac = step / n_steps
            lat_rad, lon_rad = interpolate_great_circle(A[0], A[1], B[0], B[1], frac)
            lat_out = rad2deg(lat_rad)
            lon_out = rad2deg(lon_rad)
            t = len(output) * DT

            # 注意：每个插值点的航向仍为本段方向（匀速直线段）
            point = {
                "timestamp": round(t, 1),
                "latitude": round(lat_out, 8),
                "longitude": round(lon_out, 8),
                "courseAngle": round(true_bearing_deg, 2),
                "speed": round(seg_speed_kmh, 2)
            }
            output.append(point)

    return output


if __name__ == "__main__":
    input_waypoints = [

        {
            "longitude": 116.407400,
            "latitude": 39.904200,
            "courseAngle": 92.5,
            "speed": 30.0
        },
        {
            "longitude": 116.420000,
            "latitude": 39.905000,
            "courseAngle": 85.0,
            "speed": 18.0
        }
    ]

    trajectory = simulate_from_waypoint_objects(input_waypoints)
    print("\n返回的轨迹点（前3个）:")
    for pt in trajectory[:3]:
        print(pt)
    print("\n返回后三个轨迹点：")
    for pt in trajectory[-3:]:
        print(pt)
