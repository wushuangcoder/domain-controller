from domain_controller.strategies.strategy_21 import Strategy21
from domain_controller.strategies.strategy_31 import Strategy31
from domain_controller.strategies.strategy_41 import Strategy41

STRATEGY_REGISTRY = {
    "0": Strategy21,
    "1": Strategy31,
    "2": Strategy41,
}
