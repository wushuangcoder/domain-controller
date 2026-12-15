from dataclasses import dataclass, field
from typing import List, Any, Optional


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
    # None 表示该角色没有实际值，序列化时省略这两个 key
    requiresControl: Optional[int] = None
    controlled: Optional[int] = None
