from domain_controller.handlers.control_command_handler import ControlCommandHandler
from domain_controller.controller.periodic_task_manager import PeriodicTaskManager
from domain_controller.controller.config_loader import ConfigLoader
from domain_controller.controller.redis_subscriber import RedisSubscriber
from domain_controller.controller.redis_publisher import RedisPublisher
from domain_controller.util.logger_setup import LoggerSetup

import threading
import signal
import sys
import time


def main():
    LoggerSetup.configure_logger(ConfigLoader.get_logging_config())
    logger = LoggerSetup.get_logger()

    # 标志位：用于通知组件优雅关闭
    shutdown_event = threading.Event()

    # 1. 加载配置
    redis_base_config = ConfigLoader.get_redis_config()
    main_channels = ConfigLoader.get_main_channels()

    # 2. 初始化组件
    publisher = RedisPublisher(redis_base_config)
    task_manager = PeriodicTaskManager(publisher)
    subscriber = RedisSubscriber(redis_base_config)
    control_handler = ControlCommandHandler(task_manager, subscriber)

    # 3. 订阅控制通道
    subscriber.subscribe(main_channels["control"], control_handler.handle)

    # 4. 启动监听线程
    listener_thread = threading.Thread(target=subscriber.start_listening, daemon=True)
    listener_thread.start()

    logger.info("🚀 系统启动完成，等待指令...")

    # 5. 定义优雅关闭函数
    def graceful_shutdown(signum, frame):
        logger.info(f"🛑 收到信号 {signum}，开始优雅关闭...")
        shutdown_event.set()

        # 1. 停止所有周期任务
        task_manager.stop_all()

        # 2. 停止 Redis 订阅
        subscriber.stop_listening()

        # 3. 等待监听线程结束（最多 3 秒）
        listener_thread.join(timeout=3)
        if listener_thread.is_alive():
            logger.warning("⚠️ 监听线程未在 3 秒内退出")

        # 4. 关闭 publisher（如有需要）
        # publisher.close()  # 如果 RedisPublisher 有 close 方法

        logger.info("✅ 系统已安全关闭")
        sys.exit(0)

    # 6. 注册信号处理器（Linux/macOS 支持 SIGTERM；Windows 仅支持 SIGINT）
    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    # 7. 主线程阻塞等待 shutdown_event（优雅方式），并兜底监控监听线程存活
    max_listener_restarts = 5
    listener_restarts = 0
    try:
        while not shutdown_event.is_set():
            time.sleep(0.5)
            if listener_thread.is_alive():
                listener_restarts = 0
                continue
            if shutdown_event.is_set():
                break
            if listener_restarts >= max_listener_restarts:
                logger.critical(
                    f"🛑 监听线程连续退出 {listener_restarts} 次，退出进程以触发容器重启"
                )
                shutdown_event.set()
                sys.exit(1)
            listener_restarts += 1
            logger.error(
                f"⚠️ 监听线程已退出，重新启动监听线程 ({listener_restarts}/{max_listener_restarts})"
            )
            listener_thread = threading.Thread(target=subscriber.start_listening, daemon=True)
            listener_thread.start()
    except KeyboardInterrupt:
        # 双重保险：万一信号未触发
        graceful_shutdown(signal.SIGINT, None)


if __name__ == "__main__":
    main()
