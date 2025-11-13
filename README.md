# Domain Controller

一个基于 Python 的域控制器服务，可通过 Docker 快速部署。

## 快速开始

### 1. 准备配置与日志目录

在主机上创建用于存放配置文件和日志的目录，例如：

```
your-project/
├── config/
└── logs/
```

> 💡 **提示**：  
> - 请将项目中 [`config/app.toml.example`](config/app.toml.example) 复制为 `config/app.toml`，并根据你的实际需求修改配置项。  
> - `logs/` 目录无需预先创建文件，应用启动后会自动写入日志。

### 2. 运行容器

使用以下命令启动 `domain-controller` 容器：

```bash
docker run \
  -v /path/to/your/config:/app/config \
  -v /path/to/your/logs:/app/logs \
  domain-controller:TAG
```

- 将 `/path/to/your/config` 替换为你本地 `config` 目录的绝对路径（Windows 用户可使用如 `D:\workspace\python\domain-controller\config`）。
- 将 `TAG` 替换为实际镜像标签，例如 `v1.2.3` 或 `latest`。

> 📌 示例（Linux/macOS）：
> ```bash
> docker run -v $(pwd)/config:/app/config -v $(pwd)/logs:/app/logs domain-controller:v1.2.3
> ```
>
> 📌 示例（Windows PowerShell）：
> ```powershell
> docker run -v D:\workspace\python\domain-controller\config:/app/config -v D:\workspace\python\domain-controller\logs:/app/logs domain-controller:v1.2.3
> ```

### 3. 验证运行

容器启动后，服务将在前台运行：
- 自动加载 `/app/config/app.toml` 中的配置；
- 日志将输出到 `/app/logs` 目录（即你挂载的本地 `logs/` 目录）。

如需后台运行，可添加 `-d` 参数（detached 模式）：

```bash
docker run -d \
  -v /path/to/your/config:/app/config \
  -v /path/to/your/logs:/app/logs \
  domain-controller:TAG
```

---
> ✨ 提示：确保 `config/app.toml` 文件权限正确，且路径在容器内可读。