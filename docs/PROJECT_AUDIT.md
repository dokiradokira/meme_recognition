# CongYou 视觉追踪项目审查

审查日期 2026-12-07，代码基线 `3580c6a`。当前仓库包含可构建的 CongYou 视觉放映桌面工程，可以开展独立追踪开发。当前能核实的源码范围是视觉放映应用，未找到更广泛的 AI 对话或语音助手源码。

| 位置 | 实际内容与技术栈 |
| --- | --- |
| `desktop/CongYou/src/` | C#、WinForms、.NET Framework 4.8。包括摄像头、Windows Runtime 人脸检测、放映状态、音效和窗口。 |
| `desktop/CongYou/build.ps1` | Windows x64 构建入口，管理 Windows SDK 元数据、WebView2 SDK 及本地模型。 |
| `src/` | TypeScript、Vite、MediaPipe Tasks Vision。包含原网页、五种姿势规则和桌面后台桥接。 |
| `tests/`、`desktop/CongYou/tests/` | Node.js、Playwright 和原生桌面回归。 |
| `face_tracking/` | 本轮独立实现。可脱离桌面应用运行。 |

已有镜像预览、摄像头选择、Windows 人脸定位、喝水和摘口罩效果、五种姿势、骨架及本人定格。可复用的经验是摄像头生命周期、背景识别、旧会话结果隔离。现有姿态模型做全身关键点，独立模块选用轻量人脸框检测，再通过位置连续性选择目标。工作区源码足够构建此视觉发行版，本轮基于源码审查，独立模块通过 localhost 对接未来宿主。

本机为 Windows x64（OS build 26200），设备管理器列出一台正常的 HD webcam。Python 3.14.7 可用，隔离环境已安装 MediaPipe 0.10.35、OpenCV 4.13.0.92 和 NumPy 2.4.6 的 Windows 二进制包。物理 ESP32、云台和经过校准的方向、角限与舵机供电尚缺。开发顺序为本地有效画面、模拟闭环输出、协议验证、确认硬件后台架联调。

建议架构为视频源 → 人脸框检测 → 目标连续性 → 比例控制 → 模拟或 HTTP 设备。OpenCV 画面和 localhost API 消费状态。未来 C# 宿主可通过进程启动与 HTTP 读取状态，避免复制视觉模块，也避免两个软件同时占用同一台 USB 摄像头。[架构](../face_tracking/docs/ARCHITECTURE.md) · [协议](../face_tracking/docs/COMMUNICATION_PROTOCOL.md)
