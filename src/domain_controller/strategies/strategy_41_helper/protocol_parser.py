import json
from typing import Dict, Any, Optional

from domain_controller.util.logger_setup import LoggerSetup


def parsing_the_protocol(protocols) -> Dict[int, Dict[str, Any]]:
    protocols_content: Dict[int, Dict[str, Any]] = {}

    for protocol in protocols:
        p_type = protocol.get("type")
        channel = protocol.get("channel")
        params = protocol.get("params")
        if p_type == 0:
            protocols_content[p_type] = {"channel": channel, "monitorChannel": params.get("monitorChannel")}
        elif p_type == 1:
            protocols_content[p_type] = {
                "channel": channel,
                "taskId": params.get("taskId"),
                "caseId": params.get("caseId"),
                "recordId": params.get("recordId"),
                "monitorChannel": params.get("monitorChannel"),
                "mergeDataChannel": params.get("mergeDataChannel")
            }
    return protocols_content


def parse_data(raw_str: str) -> Optional[Dict[str, Any]]:
    logger = LoggerSetup.get_logger()

    if not isinstance(raw_str, str):
        return None

    stripped = raw_str.strip()
    if not stripped:
        logger.warning("收到空消息")
        return None

    try:
        parsed = json.loads(stripped)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None
