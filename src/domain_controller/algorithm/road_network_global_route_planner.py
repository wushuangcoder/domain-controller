from typing import List, Dict, Any, Tuple
import networkx as nx
import numpy as np
from geopy.distance import geodesic


def road_network_global_route_planner(
        parser,
        waypoints: List[Dict[str, float]]
) -> List[Dict[str, Any]]:
    """
    全局路径规划器，支持 km/h 输入，输出 10Hz 轨迹，航向角为角度。

    参数:
        parser: 必须实现：
            - get_graph() -> networkx.Graph
            - get_nearest_node(lon, lat) -> node_id
            - get_node_coordinate(node_id) -> (lon, lat)
        waypoints: [{"longitude": xx, "latitude": yy, "speed": zz}, ...]
                   speed 单位：km/h（函数内部自动转为 m/s）

    返回:
        [{"longitude": xx, "latitude": yy, "speed": zz, "courseAngle": hh}, ...]
        - speed: 仍为 km/h（与输入单位一致）
        - courseAngle: degrees, [-180, 180)
    """
    if len(waypoints) < 2:
        raise ValueError("At least two waypoints (start and goal) are required.")

    # === Step 1: 将输入 speed 从 km/h 转为 m/s（用于内部计算）===
    waypoints_internal = []
    for wp in waypoints:
        waypoints_internal.append({
            "longitude": wp["longitude"],
            "latitude": wp["latitude"],
            "speed": wp["speed"] / 3.6  # km/h → m/s
        })

    G = parser.get_graph()
    full_node_path = []

    # 分段路径规划
    for i in range(len(waypoints_internal) - 1):
        start_wp = waypoints_internal[i]
        end_wp = waypoints_internal[i + 1]

        start_node = parser.get_nearest_node(start_wp['longitude'], start_wp['latitude'])
        end_node = parser.get_nearest_node(end_wp['longitude'], end_wp['latitude'])
        try:
            segment_path = nx.shortest_path(G, source=start_node, target=end_node, weight='weight')
        except nx.NetworkXNoPath:
            raise RuntimeError(f"No path found between waypoint {i} and {i + 1}")

        if full_node_path and segment_path[0] == full_node_path[-1]:
            full_node_path.extend(segment_path[1:])
        else:
            full_node_path.extend(segment_path)

    if not full_node_path:
        return []

    # 获取经纬度
    coords = [parser.get_node_coordinate(nid) for nid in full_node_path]
    # 只取每个点的前两个值（经度, 纬度）
    lon_lat_pairs = [(x[0], x[1]) for x in coords]
    lons, lats = zip(*lon_lat_pairs)

    # === Step 2: 正确计算航向角（ENU，输出为角度）===
    ref_lon, ref_lat = lons[0], lats[0]
    R = 6378137.0  # 地球半径（米）

    eastings = []
    northings = []
    for lon, lat in lon_lat_pairs:
        cos_lat = np.cos(np.radians(ref_lat))
        east = (lon - ref_lon) * (np.pi / 180.0) * R * cos_lat
        north = (lat - ref_lat) * (np.pi / 180.0) * R
        eastings.append(east)
        northings.append(north)

    headings_rad = []
    n = len(eastings)
    for i in range(n):
        if i == 0:
            de = eastings[1] - eastings[0]
            dn = northings[1] - northings[0]
        elif i == n - 1:
            de = eastings[i] - eastings[i - 1]
            dn = northings[i] - northings[i - 1]
        else:
            de = eastings[i + 1] - eastings[i - 1]
            dn = northings[i + 1] - northings[i - 1]
        heading = np.arctan2(de, dn)  # 北=0, 东=+π/2
        headings_rad.append(heading)

    headings_deg = [float(np.degrees(h)) for h in headings_rad]

    # === Step 3: 插值 speed（内部用 m/s）===
    speeds_mps = interpolate_speeds_along_path(lon_lat_pairs, waypoints_internal)

    # === Step 4: 10Hz 重采样（内部用 m/s 计算时间，但输出转回 km/h）===
    result_10hz = resample_trajectory_to_10hz(
        coords=list(zip(lons, lats)),
        speeds=speeds_mps,  # m/s
        headings=headings_deg,  # degrees
        target_freq=10.0
    )

    # 将输出 speed 从 m/s 转回 km/h（保持与输入单位一致）
    for pt in result_10hz:
        pt["speed"] = pt["speed"] * 3.6  # m/s → km/h

    return result_10hz


def interpolate_speeds_along_path(
        path_coords: List[Tuple[float, float]],
        waypoints: List[Dict[str, float]]  # speed in m/s
) -> List[float]:
    """按 waypoint 分段线性插值 speed（单位：m/s）"""
    if len(waypoints) == 1:
        return [waypoints[0]['speed']] * len(path_coords)

    speeds = [0.0] * len(path_coords)
    num_segments = len(waypoints) - 1
    total_nodes = len(path_coords)
    nodes_per_seg = total_nodes / num_segments

    for seg in range(num_segments):
        v0 = waypoints[seg]['speed']
        v1 = waypoints[seg + 1]['speed']
        start_i = int(seg * nodes_per_seg)
        end_i = int((seg + 1) * nodes_per_seg) if seg < num_segments - 1 else total_nodes
        end_i = min(end_i, total_nodes)

        for j in range(start_i, end_i):
            if end_i - start_i <= 1:
                t = 0.0
            else:
                t = (j - start_i) / (end_i - start_i - 1e-9)
            speeds[j] = v0 + t * (v1 - v0)

    return speeds


def resample_trajectory_to_10hz(
        coords: List[Tuple[float, float]],
        speeds: List[float],  # m/s
        headings: List[float],  # degrees
        target_freq: float = 10.0
) -> List[Dict[str, float]]:
    """重采样到指定频率，返回点中 speed 仍为 m/s（调用方负责单位转换）"""
    if len(coords) < 2:
        return []

    # 计算段距离（米）
    distances = []
    for i in range(len(coords) - 1):
        p1 = (coords[i][1], coords[i][0])  # (lat, lon)
        p2 = (coords[i + 1][1], coords[i + 1][0])
        try:
            d = geodesic(p1, p2).meters
        except Exception:
            d = 1e-6
        distances.append(max(d, 1e-6))

    # 积分时间戳
    timestamps = [0.0]
    current_time = 0.0
    for i in range(len(distances)):
        d = distances[i]
        v = max(speeds[i], 0.1)  # 防止除零
        dt = d / v
        current_time += dt
        timestamps.append(current_time)

    total_time = timestamps[-1]
    if total_time <= 0:
        return []

    # 目标时间轴
    dt_target = 1.0 / target_freq
    new_timestamps = np.arange(0, total_time + dt_target * 0.5, dt_target)

    # 插值
    lons = np.array([c[0] for c in coords])
    lats = np.array([c[1] for c in coords])
    speeds_arr = np.array(speeds)
    headings_arr = np.array(headings)

    new_lons = np.interp(new_timestamps, timestamps, lons)
    new_lats = np.interp(new_timestamps, timestamps, lats)
    new_speeds = np.interp(new_timestamps, timestamps, speeds_arr)

    headings_rad = np.radians(headings_arr)
    headings_unwrapped = np.unwrap(headings_rad)
    new_headings_rad = np.interp(new_timestamps, timestamps, headings_unwrapped)
    new_headings = np.degrees(new_headings_rad)
    # 归一化到 [-180, 180)
    new_headings = (new_headings + 180) % 360 - 180

    return [
        {
            "longitude": float(new_lons[i]),
            "latitude": float(new_lats[i]),
            "speed": float(new_speeds[i]),  # 注意：仍是 m/s
            "courseAngle": float(new_headings[i])  # degrees
        }
        for i in range(len(new_timestamps))
    ]
