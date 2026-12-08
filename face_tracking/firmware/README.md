# ESP32-S3 固件准备

## 只有开发板时

使用 [Wi-Fi 空载测试固件](wifi_bench/README.md) 验证电脑能读取状态和发送角度。它在板上模拟角度，不依赖摄像头、舵机或 GPIO 配置。

## 摄像头和双轴齐备后

`esp32_s3/esp32_s3.ino` 是 Arduino-ESP32 3.x 固件框架，使用 ArduinoJson 7 和核心自带的摄像头驱动。板型确定后，在 Arduino IDE 选择对应开发板及 PSRAM 类型，把 `board_config.example.h` 复制为 `board_config.h` 并填写实际接线和网络配置。配置文件被 Git 忽略。

控制在 80 端口，MJPEG 在独立 81 端口。舵机在接受第一条合法指令时启动，每 20 毫秒最多改变 0.25°，Wi-Fi 丢失或最后指令超过 1 秒则停在软件当前位置。配置中的初始中位是首次接通 PWM 的参考值，实际舵机首次上电可能自行找位。台架先不带机械负载并准备断电开关。

板型未定时验证可移植角度、限速和看门狗逻辑。

```powershell
g++ -std=c++11 face_tracking/firmware/test_pan_tilt.cpp -o face_tracking/.venv/pan-tilt-test.exe
& face_tracking/.venv/pan-tilt-test.exe
```

完整固件编译、摄像头初始化、PWM 通道配置和机械工作范围需用选定开发板验收。[硬件准备](../docs/HARDWARE_REQUIREMENTS.md)
