# self_data.py
import time
from typing import List, Dict, Any


class ReportBuilder:
    @staticmethod
    def build(
            msg_type: str,
            trajectory_list: List[Dict[str, Any]],
            timestamp_type: str = "CREATE_TIME",
            runtime_timestamp: str | None = None,
            *,
            requiresControl: int,
            controlled: int = 1,
    ) -> Dict[str, Any]:
        if runtime_timestamp is None:
            runtime_timestamp = str(int(time.time() * 1000))
        return {
            "type": msg_type,
            "value": {
                "timestampType": timestamp_type,
                "timestamp": runtime_timestamp,
                "requiresControl": int(requiresControl),
                "controlled": int(controlled),
                "value": trajectory_list,
            },
        }
