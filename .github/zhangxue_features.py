#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin 功能补丁 v5（在 zhangxue_patch_v4.py 之后运行）。

内容：
0. 画面尺寸与帧率：张雪 800×400、Erya 30 FPS、JPEG 质量 0.75。
1. 自动回到导航：碰过画面后静置所选秒数，向 CarPlay 请求回到首页。
2. 骑行记录：投屏期间定位累计里程/时长/速度，本地保存，设置页可查看历史。
3. 打开 App 时自动启动投屏：默认开启（改默认值 + 改标题）。
4. Info.plist：补定位用途说明与 location 后台模式。

用法（仓库根目录）：
    python3 .github/zhangxue_features.py .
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


RIDE_RECORDER = r'''import Foundation
import CoreLocation

struct RidePoint: Codable {
    var time: Double
    var lat: Double
    var lon: Double
    var speed: Double
}

struct RideRecord: Codable {
    var id: String
    var start: Date
    var end: Date
    var distance: Double
    var maxSpeed: Double
    var points: [RidePoint]

    var duration: TimeInterval { return end.timeIntervalSince(start) }
    var averageSpeed: Double { return duration > 1 ? distance / duration : 0 }
}

enum RideStore {
    static var fileURL: URL {
        let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        return directory.appendingPathComponent("rides.json")
    }
    static func all() -> [RideRecord] {
        guard let data = try? Data(contentsOf: fileURL) else { return [] }
        return (try? JSONDecoder().decode([RideRecord].self, from: data)) ?? []
    }
    static func append(_ record: RideRecord) {
        var list = all()
        list.append(record)
        if list.count > 300 { list.removeFirst(list.count - 300) }
        if let data = try? JSONEncoder().encode(list) { try? data.write(to: fileURL) }
    }
    static func removeAll() { try? FileManager.default.removeItem(at: fileURL) }
    static func clock(_ interval: TimeInterval) -> String {
        let total = max(0, Int(interval.rounded()))
        return String(format: "%02d:%02d:%02d", total / 3600, (total % 3600) / 60, total % 60)
    }
    static func dateText(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "MM-dd HH:mm"
        return formatter.string(from: date)
    }
    static func summary(_ record: RideRecord) -> String {
        return String(format: "%.1f km · %@", record.distance / 1000, clock(record.duration))
    }
    static func detailText(_ record: RideRecord) -> String {
        return String(format: "里程 %.1f km\n时长 %@\n最高 %.0f km/h\n平均 %.0f km/h\n出发 %@",
                      record.distance / 1000, clock(record.duration),
                      record.maxSpeed * 3.6, record.averageSpeed * 3.6,
                      dateText(record.start))
    }
}

final class RideRecorder: NSObject, CLLocationManagerDelegate {
    static let shared = RideRecorder()
    private let manager = CLLocationManager()
    private var current: RideRecord?
    private var lastLocation: CLLocation?
    private(set) var isRecording = false
    var onChange: (() -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBestForNavigation
        manager.activityType = .automotiveNavigation
        manager.pausesLocationUpdatesAutomatically = false
        manager.allowsBackgroundLocationUpdates = true
    }

    func begin() {
        guard !isRecording else { return }
        if manager.authorizationStatus == .notDetermined { manager.requestWhenInUseAuthorization() }
        lastLocation = nil
        current = RideRecord(id: UUID().uuidString, start: Date(), end: Date(),
                             distance: 0, maxSpeed: 0, points: [])
        isRecording = true
        manager.startUpdatingLocation()
        onChange?()
    }

    func end() {
        guard isRecording else { return }
        manager.stopUpdatingLocation()
        isRecording = false
        lastLocation = nil
        guard let record = current else { return }
        current = nil
        guard record.points.count > 1 else { onChange?(); return }
        var finished = record
        finished.end = Date()
        RideStore.append(finished)
        onChange?()
    }

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard isRecording, var record = current else { return }
        for location in locations {
            guard location.horizontalAccuracy >= 0, location.horizontalAccuracy < 50 else { continue }
            if let previous = lastLocation {
                let delta = location.distance(from: previous)
                if delta > 0.5 && delta < 300 { record.distance += delta }
            }
            lastLocation = location
            if location.speed > record.maxSpeed { record.maxSpeed = location.speed }
            record.points.append(RidePoint(time: location.timestamp.timeIntervalSince1970,
                                           lat: location.coordinate.latitude,
                                           lon: location.coordinate.longitude,
                                           speed: max(0, location.speed)))
        }
        current = record
        onChange?()
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {}

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        guard isRecording else { return }
        let status = manager.authorizationStatus
        if status == .authorizedWhenInUse || status == .authorizedAlways {
            manager.startUpdatingLocation()
        }
    }
}
'''

RIDE_HISTORY = r'''import UIKit

final class RideHistoryViewController: UITableViewController {
    private var records: [RideRecord] = []

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "骑行记录"
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: "ride")
        navigationItem.rightBarButtonItem = UIBarButtonItem(title: "清除", style: .plain,
                                                            target: self, action: #selector(clearAll))
        reload()
    }

    private func reload() {
        records = Array(RideStore.all().reversed())
        tableView.reloadData()
    }

    @objc private func clearAll() {
        let alert = UIAlertController(title: "清除全部骑行记录？", message: "清除后不可恢复。",
                                      preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "取消", style: .cancel))
        alert.addAction(UIAlertAction(title: "清除", style: .destructive) { [weak self] _ in
            RideStore.removeAll()
            self?.reload()
        })
        present(alert, animated: true)
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return records.count
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(withIdentifier: "ride", for: indexPath)
        let record = records[indexPath.row]
        var content = cell.defaultContentConfiguration()
        content.text = RideStore.dateText(record.start)
        content.secondaryText = RideStore.summary(record)
        cell.contentConfiguration = content
        cell.accessoryType = .disclosureIndicator
        return cell
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        let record = records[indexPath.row]
        let alert = UIAlertController(title: RideStore.dateText(record.start),
                                      message: RideStore.detailText(record), preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "好", style: .default))
        present(alert, animated: true)
    }
}
'''

print("v5 功能补丁开始")

# 0. 画面尺寸与帧率：张雪 800×400 / 30 FPS / JPEG 0.75
profile = APP / "MotorcycleProfile.swift"
replace(profile,
        "case .zhangxue500F, .zhangxue500RR, .zhangxue820RR: return 640",
        "case .zhangxue500F, .zhangxue500RR, .zhangxue820RR: return 800",
        "张雪画面宽度 800")
replace(profile,
        "case .zhangxue500F, .zhangxue500RR, .zhangxue820RR: return 480",
        "case .zhangxue500F, .zhangxue500RR, .zhangxue820RR: return 400",
        "张雪画面高度 400")
replace(profile,
        "var fps: Int { transport == .shouqu ? 5 : (transport == .yunmo || transport == .erya) ? 10 : 30 }",
        "var fps: Int { transport == .shouqu ? 5 : transport == .yunmo ? 10 : 30 }",
        "Erya 帧率 30")
replace(profile,
        'case .erya: return CWL("Erya · JPEG · 目标 10 FPS · 尺寸由仪表协商")',
        'case .erya: return CWL("Erya · JPEG · 目标 30 FPS · 800×400")',
        "Erya 说明文案")
replace(APP / "EryaProtocol.swift",
        "static func start(width: Int = 640, height: Int = 480) -> Data {",
        "static func start(width: Int = 800, height: Int = 400) -> Data {",
        "握手包默认尺寸 800×400")
replace(APP / "MotorcycleOutput.swift",
        "let qualities: [Double] = shouqu == nil ? [0.6] :",
        "let qualities: [Double] = shouqu == nil ? [0.75] :",
        "JPEG 质量 0.75")

# 1. 新文件
for name, body in (("RideRecorder.swift", RIDE_RECORDER),
                   ("RideHistoryViewController.swift", RIDE_HISTORY)):
    target = APP / name
    if target.exists() and target.read_text(encoding="utf-8") == body:
        print("  %s：已存在，跳过" % name)
    else:
        target.write_text(body, encoding="utf-8")
        print("  %s：已生成（%d 字符）" % (name, len(body)))

receiver = APP / "ReceiverViewController.swift"

# 2. 属性
replace(receiver,
        "    private let instrumentAutoStartSwitch = UISwitch()\n",
        "    private let instrumentAutoStartSwitch = UISwitch()\n"
        "    private let autoBackSwitch = UISwitch()\n"
        "    private let rideRecordSwitch = UISwitch()\n"
        "    private let autoBackSecondsControl = UISegmentedControl(items: [\"3\", \"5\", \"8\", \"15\"])\n"
        "    private var lastInteractionAt = Date()\n"
        "    private var autoBackTimer: Timer?\n"
        "    private var autoBackArmed = false\n"
        "    private var autoBackFiredAt = Date.distantPast\n",
        "属性：自动回导航与骑行记录")

# 3. 交互计时
replace(receiver,
        'self?.receiver.touches(source: "local", points)',
        'self?.noteInteraction()\n'
        '            self?.receiver.touches(source: "local", points)',
        "交互计时挂钩")

# 4. 方法体
METHODS = r'''
    private func noteInteraction() {
        lastInteractionAt = Date()
        autoBackArmed = true
    }

    private func ensureAutoBackTimer() {
        guard autoBackTimer == nil else { return }
        autoBackTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            self?.checkAutoBack()
        }
    }

    private func checkAutoBack() {
        guard autoBackSwitch.isOn, running, autoBackArmed else { return }
        let limit = TimeInterval(max(1, UserDefaults.standard.object(forKey: "autoBackSeconds") as? Int ?? 8))
        guard Date().timeIntervalSince(lastInteractionAt) >= limit else { return }
        guard Date().timeIntervalSince(autoBackFiredAt) > 120 else { return }
        autoBackArmed = false
        autoBackFiredAt = Date()
        receiver.press(.home)
        log("静置 \(Int(limit)) 秒，已请求回到 CarPlay 首页")
    }

    @objc private func autoBackChanged() {
        UserDefaults.standard.set(autoBackSwitch.isOn, forKey: "autoBackToNavigation")
    }

    @objc private func autoBackSecondsChanged() {
        let values = [3, 5, 8, 15]
        let index = max(0, min(values.count - 1, autoBackSecondsControl.selectedSegmentIndex))
        UserDefaults.standard.set(values[index], forKey: "autoBackSeconds")
    }

    @objc private func rideRecordChanged() {
        UserDefaults.standard.set(rideRecordSwitch.isOn, forKey: "rideRecording")
    }
'''
replace(receiver,
        "    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {",
        METHODS.strip("\n") + "\n\n    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {",
        "方法体：回导航与骑行开关")

# 5. 启动时（三处 running = true）挂上计时器与记录
replace(receiver,
        "\n            view.endEditing(true); running = true; modeControl.isEnabled = false; setEditing(false)\n",
        "\n            view.endEditing(true); running = true; modeControl.isEnabled = false; setEditing(false)\n"
        "            ensureAutoBackTimer()\n"
        "            lastInteractionAt = Date()\n"
        "            if rideRecordSwitch.isOn { RideRecorder.shared.begin() }\n",
        "投屏启动：计时器与骑行记录（前缀分支）")
replace(receiver,
        "\n            running = true; modeControl.isEnabled = false; setEditing(false)\n",
        "\n            running = true; modeControl.isEnabled = false; setEditing(false)\n"
        "            ensureAutoBackTimer()\n"
        "            lastInteractionAt = Date()\n"
        "            if rideRecordSwitch.isOn { RideRecorder.shared.begin() }\n",
        "投屏启动：计时器与骑行记录（12 空格分支）")
replace(receiver,
        "\n        running = true; modeControl.isEnabled = false; setEditing(false)\n",
        "\n        running = true; modeControl.isEnabled = false; setEditing(false)\n"
        "        ensureAutoBackTimer()\n"
        "        lastInteractionAt = Date()\n"
        "        if rideRecordSwitch.isOn { RideRecorder.shared.begin() }\n",
        "投屏启动：计时器与骑行记录（8 空格分支）")

# 6. 停止时收尾
replace(receiver,
        "        running = false\n        sessionHasVehicleButton = false",
        "        RideRecorder.shared.end()\n"
        "        running = false\n        sessionHasVehicleButton = false",
        "投屏停止：结束骑行记录")

# 7. 设置页：开关初始化与事件
replace(receiver,
        '        instrumentAutoStartSwitch.addTarget(self, action: #selector(instrumentAutoStartChanged), for: .valueChanged)',
        '        instrumentAutoStartSwitch.addTarget(self, action: #selector(instrumentAutoStartChanged), for: .valueChanged)\n'
        '        autoBackSwitch.isOn = UserDefaults.standard.object(forKey: "autoBackToNavigation") as? Bool ?? true\n'
        '        autoBackSwitch.addTarget(self, action: #selector(autoBackChanged), for: .valueChanged)\n'
        '        rideRecordSwitch.isOn = UserDefaults.standard.object(forKey: "rideRecording") as? Bool ?? true\n'
        '        rideRecordSwitch.addTarget(self, action: #selector(rideRecordChanged), for: .valueChanged)\n'
        '        autoBackSecondsControl.selectedSegmentIndex = [3, 5, 8, 15].firstIndex(of: UserDefaults.standard.object(forKey: "autoBackSeconds") as? Int ?? 8) ?? 2\n'
        '        autoBackSecondsControl.addTarget(self, action: #selector(autoBackSecondsChanged), for: .valueChanged)',
        "设置页：控件初始化")

# 8. 设置页：新增「上车与骑行」分组
RIDING = '''        let riding = SettingsSection(CWL("上车与骑行"), footer: CWL("自动回到导航：只有你碰过 CarPlay 画面之后才开始计时，静置所选秒数就按一次 CarPlay 首页键；两次触发至少间隔 2 分钟。CarPlay 不告诉车机当前前台是哪个 App，所以在导航里点了地图、之后又静置，也可能被拉回首页。只碰了手机屏幕才计时，骑车全程不碰屏就不会触发。记录骑行：投屏期间用定位累计里程、时长与最高/平均速度，仅本机保存。"), [
            .control(CWL("自动回到导航"), icon: ("location.north.line.fill", .systemBlue), autoBackSwitch),
            .view(autoBackSecondsControl),
            .control(CWL("记录骑行"), icon: ("bicycle", .systemGreen), rideRecordSwitch),
            .page(CWL("骑行记录"), icon: ("list.bullet.rectangle", .systemIndigo)) { RideHistoryViewController() }
        ])
'''
replace(receiver,
        "        var sections = [automatic, SettingsSection(CWL(\"实验性功能\")",
        RIDING + "        var sections = [automatic, riding, SettingsSection(CWL(\"实验性功能\")",
        "设置页：上车与骑行分组")

# 9. 工程文件：把两个新文件登记进编译
PBX = ROOT / "TDSCarKit.xcodeproj" / "project.pbxproj"
pbx_text = PBX.read_text(encoding="utf-8")
NEW_FILES = (("RideRecorder.swift", "AA11BB22CC33DD44EE55FF01", "AA11BB22CC33DD44EE55FF02"),
             ("RideHistoryViewController.swift", "AA11BB22CC33DD44EE55FF03", "AA11BB22CC33DD44EE55FF04"))
if "AA11BB22CC33DD44EE55FF01" in pbx_text:
    print("  pbxproj：已包含，跳过")
else:
    entries = ""
    group_add = ""
    src_add = ""
    for name, ref, build in NEW_FILES:
        entries += ('%s = { isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "App/%s"; sourceTree = "<group>"; };\n' % (ref, name))
        entries += ("%s = { isa = PBXBuildFile; fileRef = %s; };\n" % (build, ref))
        group_add += ref + ","
        src_add += build + ","
    if "objects = {\n" not in pbx_text:
        fail("pbxproj 结构不符合预期（objects）")
    pbx_text = pbx_text.replace("objects = {\n", "objects = {\n" + entries, 1)
    if "isa = PBXGroup; children = (" not in pbx_text:
        fail("pbxproj 结构不符合预期（group）")
    pbx_text = pbx_text.replace("isa = PBXGroup; children = (", "isa = PBXGroup; children = (" + group_add, 1)
    phase = "BCE16DD0260827ECF338C787 = { isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ("
    if phase not in pbx_text:
        fail("pbxproj 结构不符合预期（sources phase）")
    pbx_text = pbx_text.replace(phase, phase + src_add, 1)
    PBX.write_text(pbx_text, encoding="utf-8")
    print("  pbxproj：两个新文件已登记")

# 10. Info.plist
plist = APP / "Info.plist"
replace(plist,
        "\t\t<string>bluetooth-central</string>",
        "\t\t<string>bluetooth-central</string>\n\t\t<string>location</string>",
        "Info.plist：location 后台模式")
replace(plist,
        "\t<key>UILaunchScreen</key>",
        "\t<key>NSLocationWhenInUseUsageDescription</key>\n"
        "\t<string>在投屏期间记录骑行里程、时长与速度。</string>\n"
        "\t<key>UILaunchScreen</key>",
        "Info.plist：定位用途说明")

# 11. 自检
source = receiver.read_text(encoding="utf-8")
balance = source.count("{") - source.count("}")
print("braces %d" % balance)
for key in ("noteInteraction", "checkAutoBack", "RideRecorder.shared.begin", "RideRecorder.shared.end",
            "RideHistoryViewController", "autoBackSwitch"):
    if key not in source:
        fail("自检缺失 -> " + key)
plist_text = plist.read_text(encoding="utf-8")
for key in ("<string>location</string>", "NSLocationWhenInUseUsageDescription"):
    if key not in plist_text:
        fail("plist 自检缺失 -> " + key)
profile_text = profile.read_text(encoding="utf-8")
for key in ("return 800", "return 400", "目标 30 FPS · 800×400"):
    if key not in profile_text:
        fail("尺寸自检缺失 -> " + key)
for path, key in ((APP / "EryaProtocol.swift", "width: Int = 800"),
                  (APP / "MotorcycleOutput.swift", "[0.75]")):
    if key not in path.read_text(encoding="utf-8"):
        fail("画质自检缺失 -> " + str(path))
if balance != 0:
    fail("花括号不平衡：%d" % balance)
print("完成：800×400 / 30FPS / 0.75 + 自动回导航 / 骑行记录 / 自动启动 已写入")
