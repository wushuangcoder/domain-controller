from dataclasses import dataclass, field
from typing import List, Any


# ================ 1. 顶层消息实体 ================
@dataclass
class TrajectoryMessage:
    caseId: int
    taskId: int
    participantTrajectories: List["ParticipantTrajectory"]


# ================ 2. 参与者轨迹（泛化） ================
@dataclass
class ParticipantTrajectory:
    role: str  # "av", "mvSimulation", "trafficLight", "obstacles"
    source: str
    timestamp: str  # 融合时间戳，字符串格式如 "2025-10-22 08:57:09.944"
    timestampType: str  # 通常为 ""
    value: List[Any]
