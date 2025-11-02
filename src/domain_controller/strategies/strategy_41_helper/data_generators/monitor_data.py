import time
from typing import Dict, Any

from domain_controller.util.monitor_data_context import monitor_data_context
from domain_controller.util.utils import mock_implanter_monitor_data, build_monitor_message


def build_main_monitor_message(counter: int, last_state: dict, receive_fps: int, ping_delay: float) -> Dict[str, Any]:
    data = {
        "timestamp": int(time.time() * 1000),
        "frameId": counter,
        "receiveFPS": receive_fps,
        "uploadFPS": 10,
        "status": 0,
        "driveStatus": 0,
        "algorithmStatus": 1,
        "inRedisDelay": 10,
        "outRedisDelay": ping_delay,
    }
    if last_state:
        data.update({
            "longitude": last_state["longitude"],
            "latitude": last_state["latitude"],
            "speed": last_state["speed"]
        })
    return data


def build_injection_monitor_message(counter: int, task_id: int, record_id: int) -> Dict[str, Any]:
    av_monitor = monitor_data_context.dequeue_av_data()
    tessng_monitor = monitor_data_context.dequeue_tessng_data()
    implanter_monitor = mock_implanter_monitor_data(frame_id=counter)
    return build_monitor_message(counter, task_id, record_id, implanter_monitor, tessng_monitor, av_monitor)
