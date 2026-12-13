# CongYou 独立人脸追踪

在 Windows 上打开 USB 摄像头，观察人脸位置及模拟云台输出。处理在本机内存中完成。首次安装需要访问依赖和模型下载地址。

## 启动

在仓库根目录执行以下 PowerShell 命令。已验证 Python 3.14.7 x64。

```powershell
py -3.14 -m venv face_tracking/.venv
$trackingPython = "face_tracking/.venv/Scripts/python.exe"
& $trackingPython -m pip install --only-binary=:all: -r face_tracking/requirements.txt
& $trackingPython -m face_tracking.setup_model
& $trackingPython -m face_tracking.main
```

默认摄像头为索引 0，默认设备为 Mock Servo。先居中，再向左、向右移动，观察人脸框、中心十字、偏差和 Pan/Tilt。模拟默认 Pan 减小表示向左，增大表示向右。回到死区内角度保持，离开画面约 0.8 秒进入 `lost`。终端会记录模拟指令。

| 键 | 操作 |
| --- | --- |
| 空格 | 紧急停止并解除追踪使能 |
| E | 显式重新启用追踪 |
| C | 循环切换配置中的摄像头来源 |
| Q 或 Esc | 退出并释放摄像头 |

无摄像头也可验证控制。可去掉 `--headless` 观察合成画面。

```powershell
& $trackingPython -m face_tracking.main --demo --headless --frames 110 --no-api
& $trackingPython -m unittest discover -s face_tracking/tests -v
```

## 配置

把 `config/config.example.toml` 复制到同目录的 `config.toml` 后使用 `--config face_tracking/config/config.toml`。可单次用 `--source 1` 切换 USB 索引，或用 `--source http://192.168.1.50:81/stream` 试用 MJPEG。正常运行会自动启动本机状态 API，`--no-api` 可关闭。

实体云台连接时填写 `device.url` 并把 `device.mode` 设为 `http`。开启后仍需按 E 或调用 localhost API 使能。首次上电使用台架和窄角度范围，分别核对左右、上下。通过 `direction` 更改机械方向。失败后需要恢复连接并显式重新使能。单独启动模拟 ESP32 可运行以下命令，并将测试配置的 `device.url` 指向该地址。

```powershell
& $trackingPython -m face_tracking.main --mock-device 8766
```

[项目审查](../docs/PROJECT_AUDIT.md) · [架构](docs/ARCHITECTURE.md) · [通信协议](docs/COMMUNICATION_PROTOCOL.md) · [样机硬件介绍](docs/HARDWARE_OVERVIEW.md) · [硬件清单](docs/HARDWARE_REQUIREMENTS.md) · [开发日志](docs/DEVELOPMENT_LOG.md) · [固件](firmware/README.md)
