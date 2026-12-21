# bridge/ — Phase 2 L2 实时联调桥接层与工业 Web HMI

本目录实现 **`S7-PLCSIM Advanced V9.0 (DB100, 84 B)` ↔ `SolidWorks 2026 COM (FiveFloorElevator.SLDASM)`** 实时联合仿真桥接，并提供零新增三方依赖的工业风格本地 Web 交互控制台。

## 架构概览

- [`protocol.py`](./protocol.py)：严格对齐 [`specs/io-map.md`](../specs/io-map.md) `v1.1.0` 的 `DB100`（84 B 非优化大端）编解码、`CmdState`/`ElevatorSnapshot` 模型及 5 条安全硬互锁实时校验。
- [`plc_client.py`](./plc_client.py)：
  - `Snap7PLCBackend`：通过 `python-snap7` 读写 S7-PLCSIM Advanced（实机 RTT 均值 **`0.28 ms`**）；
  - `MockPLCBackend`：1:1 还原 5 份 S7-1500 SCL 功能块（`FB_VirtualShaft`、`FB_CallQueue`、`FB_Dispatcher`、`FB_ElevatorFSM`、`Main`），离线通过 `TC-01 ~ TC-16` 全部 16 项用例。
- [`sw_driver.py`](./sw_driver.py)：独占 COM STA 线程（`pythoncom.CoInitialize()`），从 [`specs/dimensions.yaml`](../specs/dimensions.yaml) 读取 15 个驱动配合名与 2 组动态钢丝绳维度；启动时自动调用 `ModelViewManager.ActivateModelTab()` 退出运动算例锁定；具备 `0.25 mm` 静止死区抑制、`[0, 12000] mm` 越程安全限幅、`RPC_E_CALL_REJECTED` 忙重试及世界包围盒探测接口。
- [`engine.py`](./engine.py)：`25 Hz` PLC 轮询/写入线程与 SolidWorks COM 重建线程完全解耦（零帧堆积、急停 `< 20 ms` 响应），内置脉冲边沿发生器与 `1.5 s` 检修点动死人开关看门狗。
- [`web_server.py`](./web_server.py) & [`web/`](./web/index.html)：标准库 `ThreadingHTTPServer` + SSE 实时推流，三栏工业控制台（1:1 2D 井道实时剖面 + 不锈钢 COP/5 层 LOP + 黄色轿顶检修盒/红色 1F 消防盒/防夹/超载/急停复位/越程注入/LED 矩阵与事件日志）。

## 快速启动

```powershell
# 1. 完整真机 L2 闭环（S7-PLCSIM Advanced + SolidWorks 2026 COM + Web HMI）
.venv\Scripts\python.exe bridge\run_l2.py --host 192.168.0.1 --port 8765 --open-browser

# 2. 纯 PLC 实机 + Web HMI 调试（不连 SolidWorks，仅用 2D 井道实时视图）
.venv\Scripts\python.exe bridge\run_l2.py --host 192.168.0.1 --no-sw --open-browser

# 3. 无西门子仿真器离线体验（Mock S7-1500 + Web HMI）
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --no-sw --open-browser

# 4. 离线 Mock PLC 驱动本机 SolidWorks 2026 3D 装配体
.venv\Scripts\python.exe bridge\run_l2.py --mock-plc --open-browser
```

> **16 GB 内存运行提示**：程序下载进 `S7-PLCSIM Advanced` 并置为 `RUN` 后，可关闭 **TIA Portal 界面**（释放约 `3 GB+` 内存），仅保留 `S7-PLCSIM Advanced`（~530 MB）与 `SolidWorks 2026`（~370 MB）即可流畅长期联调。

## REST / SSE 接口

| 端点 | 方法 | 说明 |
| --- | --- | --- |
| `/api/state` | `GET` | 当前完整 PLC `DB100` 快照、通信 RTT、SW 帧率与最近事件日志 |
| `/api/events` | `GET` | Server-Sent Events (`text/event-stream`) 实时推送 |
| `/api/cmd/call` | `POST` | 脉冲呼梯 `{"kind": "car"|"hall_up"|"hall_down", "floor": 1..5}`（自动拒绝 `5F 上呼` 与 `1F 下呼`） |
| `/api/cmd/pulse` | `POST` | 边沿脉冲 `{"name": "door_open_btn"|"door_close_btn"|"sim_reset"|"fault_reset"|"door_safety_edge", "duration_ms": 250}` |
| `/api/cmd/toggle` | `POST` | 自锁开关切换 `{"name": "system_enable"|"overload"|"fire_recall"|"emergency_stop"|"inspection_mode"|"door_safety_edge", "value": true}` |
| `/api/cmd/jog` | `POST` | 检修点动死人开关 `{"direction": "up"|"down", "active": true|false}`（超 `1.5 s` 无保活自动安全归 `FALSE`） |
| `/api/cmd/scale` | `POST` | 仿真倍速 `{"scale": 0.5..3.0}` |
| `/api/cmd/overtravel` | `POST` | 越程极限故障注入 `{"mode": "upper"|"lower"|"clear"}` |
| `/api/sw/config` | `POST` | SolidWorks 运行期控制 `{"ropes_enabled": bool, "paused": bool}` |
