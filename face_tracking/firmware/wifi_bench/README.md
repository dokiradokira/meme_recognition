# ESP32-S3 Wi-Fi 空载测试

这份固件用来检查电脑发出的 HTTP 指令有没有到达开发板。开发板记下角度并回传状态，不驱动任何 GPIO，也不使用摄像头。插一根 USB 数据线即可开始。

## 准备和上传

1. 安装 Arduino IDE，添加乐鑫 esp32 开发板支持。在 Arduino IDE 为本工作区已识别的 ESP32-S3 选择 `ESP32S3 Dev Module` 和当前 USB 端口 `COM5`。将 `USB CDC On Boot` 设为 `Enabled`，Flash Size 设为 `16MB`。空载程序不使用 PSRAM。[乐鑫 Arduino 安装说明](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html)
2. 在本目录把 `wifi_config.example.h` 复制为 `wifi_config.h`。在本地填写 ESP32 可连接的 2.4 GHz Wi-Fi 名称和密码。电脑须与开发板在同一可互访的局域网。密码文件由 Git 忽略。
3. 打开 `wifi_bench.ino`，在库管理器安装 ArduinoJson 7，点击上传。上传会替换板子现有的应用。串口监视器使用 `115200`，打开后可按一次板上的 RST，查看 `Open http://…/api/status` 输出。

## 从 Windows 验证

将下面示例的 IP 改成串口监视器显示的地址。

```powershell
$benchUrl = 'http://192.168.1.50'
Invoke-RestMethod "$benchUrl/api/status"
Invoke-RestMethod "$benchUrl/api/track" -Method Post -ContentType 'application/json' -Body '{"pan_deg":95,"tilt_deg":90}'
Invoke-RestMethod "$benchUrl/api/stop" -Method Post -ContentType 'application/json' -Body '{}'
```

成功时 `mode` 显示为 `wifi-bench`，设角后 `pan_deg` 回显 95，`accepted` 增加 1。`moving` 始终为 false。停止后以及超过 1 秒未收到有效指令时，`active` 恢复 false，最后接受的角度仍可读。空载角限与电脑示例配置一致，水平 35–145°，俯仰 45–135°。

可把人脸追踪配置中的 `device.mode` 改为 `http`，将 `device.url` 设为该地址，视频源仍用电脑摄像头。打开追踪程序后按 E 启用，移动人脸时在 `/api/status` 查看 `pan_deg` 和 `accepted`。串口用于查看启动时的 IP。

验证连续回包时，先关闭串口监视器和人脸追踪程序。在仓库根目录执行以下命令。用实际 IP 替换示例。测试会连续发送 60 条指令，每条限时 250 毫秒且不重试，最后核对自动停止和手动停止。只需在可信局域网运行。

```powershell
& .\face_tracking\.venv\Scripts\python.exe -m face_tracking.firmware.test_wifi_bench_http http://172.20.10.5
```

[电脑端启动与配置](../../README.md) · [通信协议](../../docs/COMMUNICATION_PROTOCOL.md)
