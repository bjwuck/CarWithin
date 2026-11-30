#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin 诊断补丁（在 zhangxue_patch_v4.py 与 zhangxue_features.py 之后运行）。

内容：
1. 「自检张雪仪表连通性」按钮：逐条测试 11111 / 11113 / 10930。
2. 点击启动时必留一行日志（模式 + 当前输出）。
3. 仪表自动启动改为默认开启。
4. Erya 握手失败提示补上「先关闭张雪 App」。
5. 放宽 encoding 校验：张雪仪表返回 2000 不再直接断开。
6. 全屏退出按钮始终显示。
7. 不再死等仪表 ACK，允许直接推帧。
8. 打印仪表 OK 应答的原始 11 字节与通道异常。

用法（仓库根目录）：
    python3 .github/zhangxue_diag.py .
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
APP = ROOT / "App"


def fail(message):
    print("失败：" + message)
    raise SystemExit(1)


def replace(path, old, new, label):
    p = pathlib.Path(path)
    text = p.read_text(encoding="utf-8")
    if old not in text:
        if new in text:
            print("  %s：已存在，跳过" % label)
            return
        fail("锚点缺失 -> " + label)
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("  %s：已写入" % label)


print("诊断补丁开始")

receiver = APP / "ReceiverViewController.swift"

# 1. 一键自检 + 启动留痕 + 自动启动默认开启
SELF_CHECK = r'''
    private func runInstrumentSelfCheck() {
        guard let local = ReceiverConfiguration.wifiIPv4Address() else {
            log("自检：没有拿到 Wi-Fi 地址，请确认 iPhone 已连上仪表热点")
            return
        }
        let typed = motorcycleAddressField.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        let target = typed.isEmpty ? (PxcConnection.gateway(for: local) ?? "") : typed
        log("自检：本机 \(local)，目标 \(target.isEmpty ? "未能推断" : target)")
        guard !target.isEmpty else { return }
        DispatchQueue.global(qos: .utility).async { [weak self] in
            for port in [UInt16(11111), 11113, 10930] {
                var line = "自检：端口 \(port) "
                do {
                    let socket = try TailingSocket.create()
                    defer { socket.close() }
                    try socket.connect(localIP: local, remoteIP: target, port: port, timeout: 0.8)
                    line += "TCP 已连通"
                    if port == 11111 {
                        try socket.write(EryaProtocol.start())
                        let reply = try EryaProtocol.read { count in
                            guard count <= 64 else { throw TailingError.protocolFailure("Erya 自检应答过长") }
                            return try socket.readExactly(count, timeout: 1.0)
                        }
                        if case .parameters(let p) = reply {
                            line += "，Erya 应答 \(p.width)×\(p.height) encoding=\(p.encoding)"
                        } else {
                            line += "，Erya 应答不是 OK 参数"
                        }
                    }
                } catch {
                    line += "失败：\(String(describing: error))"
                }
                self?.log(line)
            }
            self?.log("自检结束：11111 连不上就先在后台彻底关闭张雪 App，再点一次自检。")
        }
    }
'''
replace(receiver,
        "    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {",
        SELF_CHECK.strip("\n") + "\n\n    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {",
        "自检方法")

replace(receiver,
        '            .control(CWL("检测到春风 / 张雪仪表自动启动"), icon: ("bolt.car.fill", .systemOrange), instrumentAutoStartSwitch)\n        ])',
        '            .control(CWL("检测到春风 / 张雪仪表自动启动"), icon: ("bolt.car.fill", .systemOrange), instrumentAutoStartSwitch),\n'
        '            .action(CWL("自检张雪仪表连通性"), icon: ("stethoscope", .systemTeal), detail: { CWL("逐条测试 11111 / 11113 / 10930") }) { [unowned self] in\n'
        '                self.runInstrumentSelfCheck()\n'
        '            }\n'
        '        ])',
        "自检按钮")

replace(receiver,
        "    @objc private func toggleReceiver() {\n",
        "    @objc private func toggleReceiver() {\n"
        '        log("点击启动：模式 \\(modeControl.selectedSegmentIndex)，当前输出 \\(headUnitOutput.selectedTitle)")\n',
        "启动留痕")

replace(receiver,
        'instrumentAutoStartSwitch.isOn = UserDefaults.standard.bool(forKey: "experimentalInstrumentAutoStart")',
        'instrumentAutoStartSwitch.isOn = UserDefaults.standard.object(forKey: "experimentalInstrumentAutoStart") as? Bool ?? true',
        "自动启动默认开启")

replace(receiver,
        'footer: CWL("默认关闭。支持春风 5/6.2 寸',
        'footer: CWL("默认开启。支持春风 5/6.2 寸',
        "自动启动说明改为默认开启")

replace(APP / "EryaConnection.swift",
        'throw TailingError.timeout("Erya 未返回 OK 参数，请核对仪表互联页面、IP 和端口")',
        'throw TailingError.timeout("Erya 未返回 OK 参数：请先在后台彻底关闭张雪 App，再核对仪表互联页面、IP 和端口")',
        "Erya 超时提示")

# 2. 放宽 Erya encoding 校验 + 全屏退出按钮
replace(APP / "EryaConnection.swift",
        r'''                    if p.encoding != 420 { failure = TailingError.protocolFailure("Erya 当前实验仅支持 JPEG 420，仪表返回 \(p.encoding)") }
                    else if let old = parameters, old != p { failure = TailingError.protocolFailure("Erya 参数改变，请重新连接") }
                    else { parameters = p }''',
        r'''                    log("Erya OK 参数 \(p.width)×\(p.height) encoding=\(p.encoding)")
                    if let old = parameters, old != p { failure = TailingError.protocolFailure("Erya 参数改变，请重新连接") }
                    else { parameters = p }''',
        "Erya 放宽 encoding 校验")

replace(receiver,
        "        if !sessionHasVehicleButton { addFullscreenExitButton(to: container) }",
        "        addFullscreenExitButton(to: container)",
        "全屏退出按钮始终显示")

# 3. Erya 深度诊断：原始 OK 字节 / 不再死等 ACK / 通道异常与关闭时机
replace(APP / "EryaProtocol.swift",
        "        let encoding: Int\n    }",
        "        let encoding: Int\n        let raw: String\n    }",
        "Erya 参数加 raw 字段")

replace(APP / "EryaProtocol.swift",
        r'''            return .parameters(Parameters(width: w, height: h, encoding: u16(9)))''',
        r'''            return .parameters(Parameters(width: w, height: h, encoding: u16(9),
                raw: b.map { String(format: "%02X", $0) }.joined(separator: " ")))''',
        "Erya 记录原始字节")

replace(APP / "EryaConnection.swift",
        r'''                    log("Erya negotiated \(ready.width)×\(ready.height) encoding=\(ready.encoding); JPEG ACK pacing")''',
        r'''                    log("Erya negotiated \(ready.width)×\(ready.height) encoding=\(ready.encoding) raw=[\(ready.raw)]; JPEG ACK pacing")''',
        "Erya 协商日志带 raw")

replace(APP / "EryaConnection.swift",
        r'''        let deadline = Date().addingTimeInterval(12)
        while !permit {
            try checkLocked()
            if !condition.wait(until: deadline) { throw TailingError.timeout("Erya 等待图片 ACK") }
        }''',
        r'''        let deadline = Date().addingTimeInterval(0.3)
        while !permit {
            try checkLocked()
            if !condition.wait(until: deadline) { break }
        }''',
        "Erya 不再死等 ACK")

replace(APP / "EryaConnection.swift",
        "        guard permit, let socket = video else { condition.unlock(); throw TailingError.protocolFailure(\"Erya 未取得发送许可\") }",
        "        guard let socket = video else { condition.unlock(); throw TailingError.protocolFailure(\"Erya 未取得发送许可\") }",
        "Erya 允许无 ACK 推帧")

replace(APP / "EryaConnection.swift",
        "        } catch { fail(error) }\n    }\n    private func receiveVideo",
        "        } catch { log(\"Erya 控制通道异常：\\(String(describing: error))\"); fail(error) }\n    }\n    private func receiveVideo",
        "Erya 控制通道异常日志")

replace(APP / "EryaConnection.swift",
        "        } catch { fail(error) }\n    }\n    private func fail",
        "        } catch { log(\"Erya 视频通道异常：\\(String(describing: error))\"); fail(error) }\n    }\n    private func fail",
        "Erya 视频通道异常日志")

replace(APP / "EryaConnection.swift",
        "        closed = true; let c = control, v = video; control = nil; video = nil; permit = false",
        "        log(\"Erya 关闭会话\")\n        closed = true; let c = control, v = video; control = nil; video = nil; permit = false",
        "Erya 关闭会话日志")

# 自检
source = receiver.read_text(encoding="utf-8")
balance = source.count("{") - source.count("}")
print("braces %d" % balance)
for key in ("runInstrumentSelfCheck", "自检张雪仪表连通性", "点击启动：模式"):
    if key not in source:
        fail("自检缺失 -> " + key)
if balance != 0:
    fail("花括号不平衡：%d" % balance)
print("完成：自检按钮 / 启动留痕 / 自动启动默认开启 已写入")
