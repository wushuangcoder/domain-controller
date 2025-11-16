from .handlers import _HANDLERS


def execute_handler(name: str, *args, **kwargs):
    """根据名称调用处理器"""
    handler = _HANDLERS.get(name)
    if handler is None:
        raise ValueError(f"Handler '{name}' not found. Available: {list(_HANDLERS.keys())}")
    return handler(*args, **kwargs)
