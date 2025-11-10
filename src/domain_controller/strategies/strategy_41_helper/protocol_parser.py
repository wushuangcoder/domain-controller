import json
from typing import List, Dict, Any, Optional

from domain_controller.util.logger_setup import LoggerSetup


def parsing_the_protocol(protocols: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    logger = LoggerSetup.get_logger()
    protocols_content: Dict[int, Dict[str, Any]] = {}

    for idx, protocol in enumerate(protocols):
        # 检查必需字段 "type"
        p_type = protocol.get("type")
        if p_type is None:
            logger.warning(f"协议索引 {idx}: 缺少 'type' 字段，跳过该协议")
            continue
        if p_type not in (0, 1):
            logger.warning(f"协议索引 {idx}: 未知的协议类型: {p_type}，跳过")
            continue

        # 检查必需字段 "channel"
        channel = protocol.get("channel")
        if channel is None:
            logger.warning(f"协议索引 {idx} (type={p_type}): 缺少 'channel' 字段")

        params: Optional[Dict[str, Any]] = protocol.get("params")

        if p_type == 0:
            entry = {"channel": channel}
            if params is not None:
                monitor_ch = params.get("monitorChannel")
                if monitor_ch is None:
                    logger.debug(f"协议索引 {idx} (type=0): 'params.monitorChannel' 未设置")
                entry["monitorChannel"] = monitor_ch
            else:
                logger.debug(f"协议索引 {idx} (type=0): 无 'params' 字段")
            protocols_content[p_type] = entry

        elif p_type == 1:
            # 安全获取 params，即使为 None
            safe_params = params or {}

            # 定义 type=1 的关键字段（可根据业务调整）
            required_fields = ["taskId", "caseId", "recordId", "monitorChannel", "mergeDataChannel"]
            for field in required_fields:
                if field not in safe_params:
                    logger.warning(
                        f"协议索引 {idx} (type=1): 缺少关键参数 '{field}'，将设为 None"
                    )

            protocols_content[p_type] = {
                "channel": channel,
                "taskId": safe_params.get("taskId"),
                "caseId": safe_params.get("caseId"),
                "recordId": safe_params.get("recordId"),
                "monitorChannel": safe_params.get("monitorChannel"),
                "mergeDataChannel": safe_params.get("mergeDataChannel")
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
