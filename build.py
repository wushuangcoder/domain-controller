#!/usr/bin/env python3
"""
打包脚本：使用 PyInstaller 构建 domain-controller 可执行文件
- config/ 不打包进可执行文件，而是作为外部目录放在发布包中
- 自动适配操作系统路径分隔符
- 依赖通过 uv 安装（需先激活虚拟环境或确保 uv 可用）
"""

import os
import sys
import platform
import subprocess
import shutil
from pathlib import Path

# ========================
# 配置区（按需修改）
# ========================
PROJECT_ROOT = Path(__file__).parent.resolve()
SRC_MAIN = PROJECT_ROOT / "src" / "domain_controller" / "main.py"
CONFIG_DIR = PROJECT_ROOT / "config"
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"

# 隐藏导入（根据你的依赖调整）
HIDDEN_IMPORTS = [
    "networkx.algorithms.isomorphism",
    "sklearn.utils._cython_blas",
    "scipy._lib._ccallback_c",
    "pyproj.datadir",
    "pyproj.exceptions",
]

# 需要 --collect-all 的包
COLLECT_ALL = [
    "osmnx",
    "scenariogeneration",
]


# ========================
# 工具函数
# ========================
def run(cmd: list[str], cwd=None):
    # 使用 ASCII 字符，避免 Windows 编码问题
    print(f"[RUN] {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=False)
    if result.returncode != 0:
        print("[ERROR] Command failed!")
        sys.exit(1)


def ensure_config_exists():
    if not CONFIG_DIR.exists():
        print(f"[WARN] {CONFIG_DIR} not found. Skipping config copy.")
        return False
    else:
        print(f"[INFO] Found config directory at {CONFIG_DIR}")
        return True


def get_executable_name():
    name = "domain-controller"
    if platform.system() == "Windows":
        name += ".exe"
    return name


# ========================
# 主流程
# ========================
def main():
    # ✅ 关键修复：避免使用 emoji（Windows CI 会崩溃）
    print("[BUILD] Starting build for domain-controller...\n")

    # 1. 检查 config 是否存在
    config_exists = ensure_config_exists()

    # 2. 清理旧构建
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)

    # 3. 构建命令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", "domain-controller",
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR),
        "--specpath", str(PROJECT_ROOT),
        "--clean",
        "--noconfirm",
    ]

    # 添加 collect-all
    for pkg in COLLECT_ALL:
        cmd.extend(["--collect-all", pkg])

    # 添加 hidden imports
    for imp in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", imp])

    # 主入口
    cmd.append(str(SRC_MAIN))

    # 4. 执行打包
    run(cmd)

    # 5. 验证输出
    exe_name = get_executable_name()
    exe_path = DIST_DIR / exe_name
    if not exe_path.exists():
        print(f"[ERROR] Build failed: {exe_path} not found!")
        sys.exit(1)

    print(f"\n[SUCCESS] Build succeeded! Executable at: {exe_path}")

    # 6. 如果 config 存在，复制到 dist/（与可执行文件同级）
    if config_exists:
        config_dst = DIST_DIR / "config"
        shutil.copytree(CONFIG_DIR, config_dst)
        print(f"[INFO] Copied config to {config_dst}")

    # 7. 创建部署包（tar.gz 或 zip）
    system = platform.system().lower()
    machine = platform.machine().lower()

    # 标准化架构名（Windows/macOS/Linux 常见命名）
    if machine in ("x86_64", "amd64"):
        arch = "x86_64"
    elif machine in ("arm64", "aarch64"):
        arch = "arm64"
    else:
        arch = machine  # fallback

    archive_name = f"domain-controller-{system}-{arch}"

    if system == "windows":
        shutil.make_archive(archive_name, 'zip', DIST_DIR)
        print(f"[ARCHIVE] Deployment package: {archive_name}.zip")
    else:
        shutil.make_archive(archive_name, 'gztar', DIST_DIR)
        print(f"[ARCHIVE] Deployment package: {archive_name}.tar.gz")

    print("\n[DONE] Build and packaging completed successfully!")


if __name__ == "__main__":
    main()