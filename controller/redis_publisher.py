import redis
from typing import Dict, Any


class RedisPublisher:
    def __init__(self, config: Dict[str, Any]):
        self.redis_client = redis.StrictRedis(
            host=config["host"],
            port=config["port"],
            db=config.get("db", 0),
            password=config.get("password"),
            decode_responses=False
        )
        # 如果你仍想支持旧的 type -> channel 映射，可保留
        # 但我们现在直接传 channel 名，所以不需要映射表

    def publish(self, channel: str, message: Dict[str, Any]):
        """直接发布到指定通道"""
        import json
        payload = json.dumps(message, ensure_ascii=False)
        self.redis_client.publish(channel, payload)
