from typing import List

from domain_controller.util.utils import generate_unique_random_numbers, to_bool


class Strategy41Utils:
    @staticmethod
    def init_random_numbers(config) -> List[int]:
        if config and to_bool(config.get("perception_flag")):
            return generate_unique_random_numbers(10000, 100000, 100)
        return []

    @staticmethod
    def should_enable_monitor(config) -> bool:
        return config and to_bool(config.get("monitor_flag"))

    @staticmethod
    def should_enable_perception(config) -> bool:
        return config and to_bool(config.get("perception_flag"))
