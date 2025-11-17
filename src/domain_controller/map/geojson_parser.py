import json
from typing import Tuple

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree

from domain_controller.constants.constant import DEFAULT_MERGE_TOLERANCE_M


class GeoJsonParser:
    def __init__(self, geojson_path: str, directed: bool = False, merge_tolerance_m: float = 1.0):
        """
        merge_tolerance_m: 多少米内的节点视为同一个点（推荐 0.5 ~ 2.0）
        """
        self.directed = directed
        self.G = nx.DiGraph() if directed else nx.Graph()
        self._node_coords = {}  # node_id -> (lon, lat)
        self._coord_to_node = {}  # (rounded) -> node_id （备用）

        # Step 1: 收集所有原始点
        all_points = []  # [(lon, lat), ...]
        point_to_lines = []  # 记录每个点属于哪条线段（用于重建边）
        self._line_strings = []

        with open(geojson_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for feature in data.get('features', []):
            geom = feature.get('geometry')
            if geom and geom['type'] == 'LineString':
                coords = geom['coordinates']  # [[lon, lat], ...]
                self._line_strings.append(coords)
                for i, coord in enumerate(coords):
                    all_points.append(tuple(coord))
                    point_to_lines.append((len(self._line_strings) - 1, i))

        # Step 2: 使用 KDTree 合并邻近点
        if not all_points:
            raise ValueError("No LineString found in GeoJSON")

        # 转为 numpy array (N, 2)
        points_array = np.array(all_points)
        # 构建 KDTree（注意：经纬度不能直接用欧氏距离！需投影或近似）
        # 这里用简单近似：在局部区域，1 deg lat ≈ 111km, 1 deg lon ≈ 111km * cos(lat)
        avg_lat = np.mean(points_array[:, 1])
        lat_km = 111.0
        lon_km = 111.0 * np.cos(np.radians(avg_lat))

        # 转换为“近似米”单位
        points_m = np.column_stack([
            points_array[:, 0] * lon_km * 1000,
            points_array[:, 1] * lat_km * 1000
        ])

        tree = cKDTree(points_m)
        merged_index = [-1] * len(all_points)  # 新节点 ID
        current_node_id = 0

        for i in range(len(all_points)):
            if merged_index[i] != -1:
                continue
            # 查询 tolerance 范围内的所有点
            indices = tree.query_ball_point(points_m[i], r=merge_tolerance_m)
            for idx in indices:
                if merged_index[idx] == -1:
                    merged_index[idx] = current_node_id
            self._node_coords[current_node_id] = all_points[i]  # 保留原始坐标
            current_node_id += 1

        total_nodes = current_node_id
        print(f"📍 Merged {len(all_points)} raw points into {total_nodes} graph nodes (tolerance={merge_tolerance_m}m)")

        # Step 3: 添加边（按原始 LineString 顺序）
        for line_idx, coords in enumerate(self._line_strings):
            node_ids = []
            for i in range(len(coords)):
                orig_idx = sum(len(ls) for ls in self._line_strings[:line_idx]) + i
                node_id = merged_index[orig_idx]
                node_ids.append(node_id)

            # 添加连续边
            for j in range(len(node_ids) - 1):
                u, v = node_ids[j], node_ids[j + 1]
                if u == v:
                    continue  # 跳过零长边
                dist = self._calculate_distance(self._node_coords[u], self._node_coords[v])
                if self.directed:
                    self.G.add_edge(u, v, weight=dist)
                else:
                    self.G.add_edge(u, v, weight=dist)
        self._post_connect_nearby_nodes(max_gap_m=DEFAULT_MERGE_TOLERANCE_M)

    def _post_connect_nearby_nodes(self, max_gap_m: float = 5.0):
        """连接距离小于 max_gap_m 但未连通的节点（修复断裂）"""
        print(f"🔗 Post-connecting nodes within {max_gap_m} meters...")

        # 获取所有节点坐标
        nodes = list(self._node_coords.keys())
        coords = [self._node_coords[n] for n in nodes]

        # 构建米制 KDTree（同前）
        points_array = np.array(coords)
        avg_lat = np.mean(points_array[:, 1])
        lat_km = 111.0
        lon_km = 111.0 * np.cos(np.radians(avg_lat))
        points_m = np.column_stack([
            points_array[:, 0] * lon_km * 1000,
            points_array[:, 1] * lat_km * 1000
        ])
        tree = cKDTree(points_m)

        added_edges = 0
        for i, node in enumerate(nodes):
            # 找附近节点
            indices = tree.query_ball_point(points_m[i], r=max_gap_m)
            for j in indices:
                if i == j:
                    continue
                neighbor = nodes[j]
                # 如果尚未连接，则添加边
                if not self.G.has_edge(node, neighbor):
                    dist = self._calculate_distance(self._node_coords[node], self._node_coords[neighbor])
                    if self.directed:
                        # 双向都加（保守策略）
                        self.G.add_edge(node, neighbor, weight=dist)
                        self.G.add_edge(neighbor, node, weight=dist)
                    else:
                        self.G.add_edge(node, neighbor, weight=dist)
                    added_edges += 1

        print(f"✅ Added {added_edges} edges to bridge gaps ≤{max_gap_m}m")

    @staticmethod
    def _calculate_distance(coord1, coord2):
        # 使用 Haversine 公式（返回米）
        from math import radians, cos, sin, sqrt, atan2
        R = 6371000  # Earth radius in meters
        lat1, lon1 = radians(coord1[1]), radians(coord1[0])
        lat2, lon2 = radians(coord2[1]), radians(coord2[0])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return R * c

    def get_nearest_node(self, lon: float, lat: float) -> int:
        # 简单实现：遍历找最近（可用 KDTree 优化）
        min_dist = float('inf')
        best_node = None
        query = (lon, lat)
        for node_id, coord in self._node_coords.items():
            dist = self._calculate_distance(query, coord)
            if dist < min_dist:
                min_dist = dist
                best_node = node_id
        return best_node

    def get_node_coordinate(self, node_id: int) -> Tuple[float, float]:
        return self._node_coords[node_id]

    def get_graph(self):
        return self.G
