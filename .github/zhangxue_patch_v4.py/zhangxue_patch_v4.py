#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin 车型库 + 张雪自动启动 补丁（CI 用，v3.10）。

每次构建都先从上游 main 取干净的 .swift 再打补丁，仓库里被改脏的文件会被忽略。
1. 「当前输出」只留摩托车：九号 / 台铃 / 极核 移出菜单。
2. 一级品牌 → 二级车型，顺序见 BRANDS，张雪排最前；共 10 品牌 49 车型。
3. 上游原有的 5 个车型沿用原参数，其余 44 个为新增，尚未实车验证。
4. 全部条目不再追加「（实验）」后缀。
5. 仪表自动启动：春风走 PXC 10930 探测，张雪 / 凯越走 Erya 11111 握手。
6. 摩托车仪表连接卡片的标题与说明跟着当前车型走，端口与默认地址按传输方式生成。
7. 打开 App 的文件共享，并把 Documents/IdentityImport 识别为待导入目录：
   把 certificate.p7b、leaf.cer、private.x963 放进该目录后重开 App，会自动导入 MFi 身份。
8. Documents 里的导入文件无效时回退到内置资源或 Keychain，不会因为一个坏文件把可用身份顶掉。

用法（仓库根目录）：python3 .github/zhangxue_patch_v3.py
"""

import pathlib
import plistlib
import re
import sys
import urllib.request

UP = "https://raw.githubusercontent.com/xmz28/CarWithin/main/"

BRANDS = [
    ("张雪", [("zhangxue500F", "张雪 500F"), ("zhangxue500RR", "张雪 500RR"), ("zhangxue820RR", "张雪 820RR")]),
    ("春风", [("cfmoto125AURA", "春风 125AURA"), ("cfmoto150SC", "春风 150SC"), ("cfmoto450CLC", "春风 450CLC"), ("cfmoto450SR", "春风 450SR"), ("cfmoto450SRS", "春风 450SRS"), ("cfmoto800MT", "春风 800MT"), ("cfmoto1000MTX", "春风 1000MT-X"), ("cfmoto1250TRG", "春风 1250TR-G")]),
    ("钱江", [("qjHong150RS", "钱江 鸿150RS"), ("qjHong250", "钱江 鸿250"), ("qjSai421", "钱江 赛421"), ("qjSai421S", "钱江 赛421S"), ("qjShan600", "钱江 闪600"), ("qjSai600", "钱江 赛600"), ("qjSai600RS", "钱江 赛600RS"), ("qjSai800", "钱江 赛800")]),
    ("无极", [("vogeCU250", "无极 CU250"), ("voge525R", "无极 525R"), ("voge525DSX", "无极 525DSX"), ("vogeCU625", "无极 CU625")]),
    ("奔达", [("bdJinjila450", "奔达 金吉拉450"), ("bdHuishi450", "奔达 灰石450"), ("bdHeiqi600", "奔达 黑旗600")]),
    ("豪爵", [("haojueADX125Plus", "豪爵 ADX125 Plus"), ("haojueUFR150A", "豪爵 UFR150A"), ("haojueTR300", "豪爵 TR300")]),
    ("贝纳利", [("benelliTornado550", "贝纳利 Tornado550"), ("benelliTRK552X", "贝纳利 TRK552X"), ("benelliTRK702", "贝纳利 TRK702"), ("benelliTRK702X", "贝纳利 TRK702X"), ("benelliTRK902X", "贝纳利 TRK902X")]),
    ("赛科龙", [("cyclonRT250", "赛科龙 RT250"), ("cyclonRC401", "赛科龙 RC401"), ("cyclonRX401", "赛科龙 RX401")]),
    ("凯越", [("kove450RR", "凯越 450RR"), ("kove525X", "凯越 525X"), ("kove625X", "凯越 625X"), ("kove800X", "凯越 800X")]),
    ("升仕", [("zontes150V", "升仕 150V"), ("zontes175V", "升仕 175V"), ("zontes350S", "升仕 350S"), ("zontes368D", "升仕 368D"), ("zontes368G", "升仕 368G"), ("zontes703R", "升仕 703R"), ("zontes703RR", "升仕 703RR"), ("zontes703F", "升仕 703F")]),
]

OLD = ["cfmoto700MT", "cfmoto800MT", "cfmoto675SRR", "benelliTRK", "vogeDS800X",
       "zontes368E", "zontes368G", "zontes703RR", "qjSRT550", "kove625X",
       "moriniXCape1200", "kove450Rally", "kove800X", "shouqu", "koveInstrument"]

HIDDEN = {"cfmoto700MT": "春风 700MT-ADV", "cfmoto675SRR": "春风 675SRR",
          "benelliTRK": "贝纳利 TRK 502/702/702X", "vogeDS800X": "无极 DS800X",
          "zontes368E": "升仕 368E", "qjSRT550": "钱江 SRT550",
          "moriniXCape1200": "摩托莫里尼 X-Cape 1200", "kove450Rally": "凯越 450 Rally",
          "shouqu": "首驱 480×208", "koveInstrument": "凯越仪表"}

CASES = [(c, t) for _, ms in BRANDS for c, t in ms]
NEW = [c for c, _ in CASES if c not in OLD]
ZX = ", ".join("." + c for c, _ in BRANDS[0][1])

PROFILE = r'''import Foundation

/// Stable IDs are saved independently of menu order. All added profiles await CarWithin road tests.
enum MotorcycleProfile: String, CaseIterable {
@@CASES@@

    enum Transport { case easyConn, yunmo, thinkerRide, shouqu, erya }
    var transport: Transport {
        switch self {
        case .koveInstrument, @@ZX@@: return .erya
        case .shouqu: return .shouqu
        case .kove625X, .moriniXCape1200: return .yunmo
        case .kove450Rally, .kove800X: return .thinkerRide
        default: return .easyConn
        }
    }
    var title: String {
        let names: [Self: String] = [
@@NAMES@@
        ]
        return CWL(names[self]!)
    }
    var menuTitle: String { title }
    var width: Int {
        switch self { case .shouqu: return 960; case .kove625X, .koveInstrument: return 640; case .moriniXCape1200: return 1024
        case @@ZX@@: return 640
        case .kove450Rally: return 1280; case .kove800X: return 600; default: return 1280 }
    }
    var height: Int {
        switch self { case .shouqu: return 416; case .kove625X, .koveInstrument: return 480; case .moriniXCape1200: return 464
        case @@ZX@@: return 480
        case .kove450Rally: return 640; case .kove800X: return 1024; default: return 720 }
    }
    var fps: Int { transport == .shouqu ? 5 : (transport == .yunmo || transport == .erya) ? 10 : 30 }
    var defaultAddress: String { transport == .yunmo ? "192.168.4.1" : "" }
    var byteCatBLE: Bool { self == .kove450Rally }
    var detail: String {
        switch transport {
        case .erya: return CWL("Erya · JPEG · 目标 10 FPS · 尺寸由仪表协商")
        case .shouqu: return CWL("480×208 · JPEG · 目标 5 FPS · 仪表逐帧拉取")
        case .easyConn: return CWL("EasyConn / PXC · H.264 · 尺寸由仪表协商")
        case .yunmo: return CWL("Yunmo · JPEG · 目标 10 FPS · 尺寸由仪表协商")
        case .thinkerRide: return "ThinkerRide · H.264 · \(width)×\(height) · 30 FPS"
        }
    }
    var instructions: String {
        var text = CWL("此车型尚未通过 CarWithin 实车验证。先让 iPhone 加入仪表 Wi-Fi，启动仪表互联页面，再在这里启动 CarPlay。声音沿用 iPhone 或蓝牙。")
        if transport == .erya {
            text += "\n" + CWL("仪表走 Wi-Fi 投屏：先手动加入仪表热点，IP 留空会自动试本机网段 .1；默认画面端口 11111、控制端口 11113。仅支持 JPEG 420。启动前把官方仪表 App 从后台清掉，避免抢会话。测试后请导出诊断日志反馈仪表固件。")
        }
        if self == .koveInstrument {
            text += "\n" + CWL("适用于官方凯越 App 的 Wi-Fi 仪表方案，尚未确认具体车型。IP 与端口按仪表二维码填写。暂不包含蓝牙配网、二维码扫描和车把控制。")
        }
        if self == .shouqu {
            text += "\n" + CWL("在系统设置加入 DIRECT-WJMT_ 开头的仪表 Wi-Fi，并核对 Wi-Fi 预设。IP 留空尝试本机网段 .1，失败时填写仪表实际地址。")
        }
        if transport == .thinkerRide { text += "\n" + CWL("先扫描并选择自己的仪表蓝牙。连接会执行配对和投屏启停，请按仪表提示确认。") }
        if self == .kove450Rally { text += "\n" + CWL("连接过程中，在仪表上长按向上键开启投屏。") }
        return text
    }
    var pxcProfile: CfmotoProfile {
        .init(width: width, height: height, fps: 30, bitrate: 3_500_000, label: title, discoversEasyConn: true)
    }
}
'''

PROBE = r'''
/// Opt-in foreground discovery for Erya-style instruments (ZXMOTO / KOVE).
/// Performs a real start handshake, so the instrument briefly enters casting state.
enum EryaAutoStartProbe {
    static func verify(localIP: String, targetIP: String, port: UInt16 = 11111) -> Bool {
        do {
            let socket = try TailingSocket.create()
            defer { socket.close() }
            try socket.connect(localIP: localIP, remoteIP: targetIP, port: port, timeout: 0.6)
            try socket.write(EryaProtocol.start())
            let reply = try EryaProtocol.read { count in
                guard count <= 64 else { throw TailingError.protocolFailure("Erya 探测应答过长") }
                return try socket.readExactly(count, timeout: 0.8)
            }
            if case .parameters(let parameters) = reply {
                return parameters.width >= 16 && parameters.height >= 16
            }
            return false
        } catch { return false }
    }
}
'''

EDITS = [
    ("⑥ 自动启动端点",
     r'''    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {
        guard outputMode.cfmoto, let local = ReceiverConfiguration.wifiIPv4Address() else { return nil }
        let typed = cfmotoAddressField.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        guard let target = typed.isEmpty ? PxcConnection.gateway(for: local) : typed else { return nil }
        return (local, target, "\(outputMode.rawValue):\(local):\(target)")
    }''',
     r'''    private func instrumentAutoStartEndpoint() -> (local: String, target: String, key: String)? {
        guard let local = ReceiverConfiguration.wifiIPv4Address() else { return nil }
        if outputMode.cfmoto {
            let typed = cfmotoAddressField.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard let target = typed.isEmpty ? PxcConnection.gateway(for: local) : typed else { return nil }
            return (local, target, "\(outputMode.rawValue):\(local):\(target)")
        }
        if outputMode.motorcycleProfile?.transport == .erya {
            let typed = motorcycleAddressField.text?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard let target = typed.isEmpty ? PxcConnection.gateway(for: local) : typed else { return nil }
            return (local, target, "\(outputMode.rawValue):\(local):\(target)")
        }
        return nil
    }'''),
    ("⑦ 探测分流",
     r'''        instrumentAutoStartProbing = true
        let generation = instrumentAutoStartGeneration
        DispatchQueue.global(qos: .utility).async { [weak self] in
            let verified = PxcAutoStartProbe.verify(localIP: endpoint.local, targetIP: endpoint.target)''',
     r'''        instrumentAutoStartProbing = true
        let generation = instrumentAutoStartGeneration
        let eryaAutoStart = outputMode.motorcycleProfile?.transport == .erya
        DispatchQueue.global(qos: .utility).async { [weak self] in
            let verified = eryaAutoStart
                ? EryaAutoStartProbe.verify(localIP: endpoint.local, targetIP: endpoint.target)
                : PxcAutoStartProbe.verify(localIP: endpoint.local, targetIP: endpoint.target)'''),
    ("⑧ 自动启动日志",
     r'''                self.log("实验自动启动：已核对春风 PXC 探测应答，启动本机 CarPlay")''',
     r'''                self.log(eryaAutoStart ? "实验自动启动：已核对张雪 Erya OK 参数，启动本机 CarPlay" : "实验自动启动：已核对春风 PXC 探测应答，启动本机 CarPlay")'''),
    ("⑨ 开关标题",
     r'''.control(CWL("检测到春风仪表自动启动"), icon: ("bolt.car.fill", .systemOrange), instrumentAutoStartSwitch)''',
     r'''.control(CWL("检测到春风 / 张雪仪表自动启动"), icon: ("bolt.car.fill", .systemOrange), instrumentAutoStartSwitch)'''),
    ("⑩ 说明文字",
     r'''CWL("默认关闭。当前仅支持春风 5/6.2 寸：App 在前台、未运行且不在设置页面时，核对 PXC 投屏探测应答后启动。''',
     r'''CWL("默认关闭。支持春风 5/6.2 寸（核对 PXC 10930 探测应答）与张雪 / 凯越 Erya 仪表（向 11111 发 start 并收到 OK 参数）：App 在前台、未运行且不在设置页面时探测，命中后启动。'''),
    ("⑫ 卡片属性",
     r'''    private let motorcycleCardStatus = UILabel()''',
     r'''    private let motorcycleCardStatus = UILabel()
    private weak var motorcycleCardTitleLabel: UILabel?
    private weak var motorcycleCardHelpLabel: UILabel?'''),
    ("⑬ 卡片文案与回调",
     r'''    @discardableResult
    private func configureConnectionCard(_ card: UIStackView, title: String, symbol: String, color: UIColor,
                                         instructions: String, status: UILabel) -> UILabel {
        configureOutputCard(card)''',
     r'''    private var motorcycleCardTitleText: String {
        guard let profile = outputMode.motorcycleProfile else { return CWL("摩托车仪表连接") }
        return profile.title + CWL(" 连接")
    }
    private var motorcycleCardGuideText: String {
        guard let profile = outputMode.motorcycleProfile else {
            return CWL("加入仪表 Wi-Fi 后启动本机 CarPlay。")
        }
        let full = profile.title
        let brand = full.components(separatedBy: " ").first ?? full
        var text = CWL("关闭") + brand + CWL("官方 App，让 iPhone 加入 ") + full + CWL(" 的仪表 Wi-Fi，再启动本机 CarPlay。")
        switch profile.transport {
        case .erya:
            text += CWL("画面经 TCP 11111 发到仪表，控制口 11113；仪表 IP 留空时自动取本机网段的 .1。")
        case .easyConn:
            text += CWL("画面走 EasyConn / PXC，尺寸由仪表协商。")
        case .yunmo:
            text += CWL("画面走 Yunmo，默认地址 192.168.4.1，尺寸由仪表协商。")
        case .thinkerRide:
            text += CWL("画面走 ThinkerRide（H.264），先扫描并选择仪表蓝牙。")
        case .shouqu:
            text += CWL("画面 480×208、仪表逐帧拉取，地址留空自动取本机网段 .1。")
        }
        return text
    }

    @discardableResult
    private func configureConnectionCard(_ card: UIStackView, title: String, symbol: String, color: UIColor,
                                         instructions: String, status: UILabel,
                                         titleLabelOut: ((UILabel) -> Void)? = nil) -> UILabel {
        configureOutputCard(card)'''),
    ("⑭ 卡片接入",
     r'''        configureConnectionCard(motorcycleCard, title: CWL("摩托车仪表连接"), symbol: "scooter", color: .systemTeal,
            instructions: CWL("新增车型待实测。加入仪表 Wi-Fi 后启动 CarPlay，连接前查看当前车型的输出设置。"), status: motorcycleCardStatus)''',
     r'''        motorcycleCardHelpLabel = configureConnectionCard(motorcycleCard, title: motorcycleCardTitleText, symbol: "scooter", color: .systemTeal,
            instructions: motorcycleCardGuideText, status: motorcycleCardStatus,
            titleLabelOut: { [weak self] label in self?.motorcycleCardTitleLabel = label })'''),
    ("⑮ 卡片刷新",
     r'''        motorcycleCard.isHidden = !showsLocalOutput || outputMode.motorcycleProfile == nil''',
     r'''        motorcycleCard.isHidden = !showsLocalOutput || outputMode.motorcycleProfile == nil
        motorcycleCardTitleLabel?.text = motorcycleCardTitleText
        motorcycleCardHelpLabel?.text = motorcycleCardGuideText'''),
    ("⑰ 身份自动导入",
     r'''    private func loadIdentity() {
        let importing = ProcessInfo.processInfo.arguments.contains("--import-mfi-identity")''',
     r'''    private static func stagedIdentityReady() -> Bool {
        guard let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else { return false }
        let directory = documents.appendingPathComponent("IdentityImport", isDirectory: true)
        return ["certificate.p7b", "leaf.cer", "private.x963"].allSatisfy {
            FileManager.default.fileExists(atPath: directory.appendingPathComponent($0).path)
        }
    }
    private func loadIdentity() {
        let importing = ProcessInfo.processInfo.arguments.contains("--import-mfi-identity") || Self.stagedIdentityReady()'''),
    ("⑲ 身份导入回退",
     r'''        } catch {
            identity = nil
            statusLabel.text = CWL("尚未导入有效的 MFi 身份"); startButton.isEnabled = false
            log(CWL("请通过 Documents/IdentityImport 导入 certificate.p7b、leaf.cer 和 private.x963。错误：{1}", [String(describing: error.localizedDescription)]))
            if importing { saveIdentityImportResult("failure: \(error.localizedDescription)") }
        }''',
     r'''        } catch {
            if let fallback = (try? AccessoryIdentityStore.load()) ?? (try? AccessoryIdentityStore.loadFromBundle()) {
                identity = fallback
                startButton.isEnabled = true
                statusLabel.text = CWL("可以开始连接")
                log(CWL("Documents 里的身份文件无效，已改用内置或已保存的身份"))
            } else {
                identity = nil
                statusLabel.text = CWL("尚未导入有效的 MFi 身份"); startButton.isEnabled = false
                log(CWL("请通过 Documents/IdentityImport 导入 certificate.p7b、leaf.cer 和 private.x963。错误：{1}", [String(describing: error.localizedDescription)]))
                if importing { saveIdentityImportResult("failure: \(error.localizedDescription)") }
            }
        }'''),
    ("⑯ 标题回调",
     r'''        let titleLabel = UILabel()
        titleLabel.text = title
        titleLabel.font = .preferredFont(forTextStyle: .headline)''',
     r'''        let titleLabel = UILabel()
        titleLabel.text = title
        titleLabel.font = .preferredFont(forTextStyle: .headline)
        titleLabelOut?(titleLabel)'''),
]


def gen_profile():
    rows = ["    // 上游原有车型（rawValue 必须保持不变）",
            "    case cfmoto700MT, cfmoto800MT, cfmoto675SRR, benelliTRK, vogeDS800X, zontes368E, zontes368G, zontes703RR, qjSRT550",
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument",
            "    // 摩托车型库扩展"]
    for brand, models in BRANDS:
        names = ", ".join(c for c, _ in models if c not in OLD)
        if names:
            rows += [f"    // {brand}", f"    case {names}"]
    titles = [(c, next((t for cc, t in CASES if cc == c), None) or HIDDEN[c]) for c in OLD]
    titles += [(c, t) for c, t in CASES if c not in OLD]
    entries = [f'.{c}: "{t}"' for c, t in titles]
    names_block = "\n".join("            " + ", ".join(entries[i:i + 3]) + "," for i in range(0, len(entries), 3))
    names_block = names_block.rstrip(",")
    return (PROFILE.replace("@@CASES@@", "\n".join(rows))
                   .replace("@@ZX@@", ZX)
                   .replace("@@NAMES@@", names_block))


def patch_receiver(text):
    m = re.search(r"^        case browser, carLife, airPlay,[^\n]*$", text, re.M)
    if not m:
        sys.exit("FAIL 找不到 HeadUnitOutput 的 case 行")
    if "zhangxue500F" not in m.group(0):
        text = text.replace(m.group(0), m.group(0) + "\n        case " + ", ".join(NEW), 1)
        print(f"  ① 枚举 case：追加 {len(NEW)} 个")

    m = re.search(r"^        static let menuOrder: \[Self\] = \[[^\n]*\]$", text, re.M)
    if not m:
        sys.exit("FAIL 找不到 menuOrder 行")
    rows = ["        static let menuOrder: [Self] = [.browser, .carLife, .airPlay,"]
    for brand, models in BRANDS:
        rows.append(f"            // {brand}")
        line = "            "
        for c, _ in models:
            piece = f".{c}, "
            if len(line) + len(piece) > 100:
                rows.append(line.rstrip())
                line = "            "
            line += piece
        rows.append(line.rstrip())
    rows[-1] = rows[-1].rstrip().rstrip(",")
    rows.append("        ]")
    new_menu = "\n".join(rows)
    if m.group(0) != new_menu:
        text = text.replace(m.group(0), new_menu, 1)
        print(f"  ② menuOrder：重排为 {len(CASES)} 个车型")

    old_idx = "        var menuIndex: Int { Self.menuOrder.firstIndex(of: self)! }"
    if old_idx in text:
        text = text.replace(old_idx, "        var menuIndex: Int { Self.menuOrder.firstIndex(of: self) ?? 0 }", 1)
        print("  ③ menuIndex：已加越界保护")

    pos = text.find("        var motorcycleProfile: MotorcycleProfile? {")
    if pos < 0:
        sys.exit("FAIL 找不到 motorcycleProfile")
    tail = text[pos:]
    d = tail.find("            default: return nil")
    if d < 0:
        sys.exit("FAIL motorcycleProfile 缺 default 分支")
    adds = [f"            case .{c}: return .{c}" for c in NEW if f"case .{c}: return .{c}" not in tail[:d]]
    if adds:
        text = text[:pos + d] + "\n".join(adds) + "\n" + text[pos + d:]
        print(f"  ④ motorcycleProfile：补齐 {len(adds)} 条映射")

    start = text.find("        let brands: [(String, [HeadUnitOutput])] = [")
    if start < 0:
        sys.exit("FAIL 找不到 brands 数组")
    end = text.find("\n        ]\n", start)
    if end < 0:
        sys.exit("FAIL brands 数组结尾不完整")
    rows = ["        let brands: [(String, [HeadUnitOutput])] = ["]
    bl = [f'            (CWL("{b}"), [{", ".join("." + c for c, _ in ms)}]),' for b, ms in BRANDS]
    bl[-1] = bl[-1].rstrip(",")
    rows += bl + ["        ]"]
    text = text[:start] + "\n".join(rows) + text[end + len("\n        ]"):]
    print(f"  ⑤ brands：写入 {len(BRANDS)} 个品牌 / {len(CASES)} 个车型")

    for label, old, new in EDITS:
        if new in text:
            print(f"  {label}：已存在，跳过")
            continue
        hits = text.count(old)
        if hits != 1:
            sys.exit(f"FAIL {label} 锚点命中 {hits} 次（应为 1）——上游源码又改动过，把这一行日志发给作者")
        text = text.replace(old, new, 1)
        print(f"  {label}：已写入")
    return text


def patch_probe(text):
    if "enum EryaAutoStartProbe" in text:
        print("  ⑪ Erya 探测：已存在，跳过")
        return text
    print("  ⑪ Erya 探测：已写入 EryaAutoStartProbe")
    return text.rstrip("\n") + "\n" + PROBE


def patch_plist(text):
    data = plistlib.loads(text.encode("utf-8"))
    changed = [key for key in ("UIFileSharingEnabled", "LSSupportsOpeningDocumentsInPlace") if not data.get(key)]
    for key in changed:
        data[key] = True
    if not changed:
        print("  ⑱ Info.plist：已存在，跳过")
        return text
    print(f"  ⑱ Info.plist：打开 {'、'.join(changed)}")
    return plistlib.dumps(data, fmt=plistlib.FMT_XML, sort_keys=False).decode("utf-8")


def fetch(relative, root, swift=True):
    # 不拼查询参数：带 ?v= 的地址在部分 CDN 节点会返回错误页，被当成源码用。
    try:
        request = urllib.request.Request(UP + relative,
                                         headers={"Cache-Control": "no-cache", "Pragma": "no-cache"})
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8", "replace")
        if len(body) < 500 or (swift and ("import" not in body or "<html" in body[:200].lower())):
            raise ValueError(f"内容不像 Swift 源码（{len(body)} 字符）")
        print(f"base {relative}：{len(body)} 字符（上游 main）")
        return body
    except Exception as e:
        print(f"note {relative}：取上游失败（{e}），改用仓库内文件")
    path = pathlib.Path(root) / relative
    if not path.is_file():
        sys.exit(f"FAIL 上游不可达，且仓库内也没有 {relative}")
    body = path.read_text(encoding="utf-8")
    print(f"base {relative}：{len(body)} 字符（仓库内）")
    return body


def verify(profile, receiver, probe):
    for c, _ in CASES:
        if f'.{c}: "' not in profile:
            sys.exit(f"FAIL {c} 缺少显示名")
        if f".{c}" not in receiver:
            sys.exit(f"FAIL {c} 缺少接收端映射")
    menu = re.search(r"static let menuOrder: \[Self\] = \[(.*?)\]", receiver, re.S)
    if not menu:
        sys.exit("FAIL 解析不到 menuOrder")
    for dead in (".ninebot", ".tailing", ".zeeho"):
        if dead in menu.group(1):
            sys.exit(f"FAIL {dead} 仍留在菜单里")
    data = [l.strip() for l in menu.group(1).split("\n") if l.strip() and not l.strip().startswith("//")]
    if [l for l in data[:-1] if not l.endswith(",")] or (data and data[-1].endswith(",")):
        sys.exit("FAIL menuOrder 逗号不规范")
    if 'CWL("张雪")' not in receiver or receiver.index('CWL("张雪")') > receiver.index('CWL("春风")'):
        sys.exit("FAIL 张雪没排在春风之前")
    if re.search(r"(?m)^    @(discardableResult|objc|MainActor|IBAction)\s*\n\s*private var", receiver):
        sys.exit("FAIL 函数前的 @属性 被落在属性声明上，会编译失败")
    if "titleLabelOut?(titleLabel)" not in receiver:
        sys.exit("FAIL 卡片标题回调没有接上，切换车型时标题不会刷新")
    if "titleLabelOut" not in receiver or "motorcycleCardTitleLabel?.text" not in receiver:
        sys.exit("FAIL 摩托车卡片标题/说明没有跟随车型刷新")
    if "stagedIdentityReady" not in receiver:
        sys.exit("FAIL 身份自动导入没有接上")
    if "eryaAutoStart" not in receiver or "EryaAutoStartProbe.verify" not in receiver:
        sys.exit("FAIL 自动启动没有接入 Erya 分支")
    if "enum EryaAutoStartProbe" not in probe or "EryaProtocol.start()" not in probe:
        sys.exit("FAIL Erya 探测器写入不完整")
    for body, name in ((profile, "MotorcycleProfile"), (receiver, "ReceiverViewController"),
                       (probe, "PxcAutoStartProbe")):
        if body.count("{") != body.count("}"):
            sys.exit(f"FAIL {name} 花括号不平衡")
        if body.count("(") != body.count(")"):
            sys.exit(f"FAIL {name} 圆括号不平衡")


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    fetch("App/MotorcycleProfile.swift", root)
    profile = gen_profile()
    receiver = patch_receiver(fetch("App/ReceiverViewController.swift", root))
    probe = patch_probe(fetch("App/PxcAutoStartProbe.swift", root))
    plist = patch_plist(fetch("App/Info.plist", root, swift=False))
    verify(profile, receiver, probe)
    (root / "App/MotorcycleProfile.swift").write_text(profile, encoding="utf-8")
    (root / "App/ReceiverViewController.swift").write_text(receiver, encoding="utf-8")
    (root / "App/PxcAutoStartProbe.swift").write_text(probe, encoding="utf-8")
    (root / "App/Info.plist").write_text(plist, encoding="utf-8")
    print(f"完成：{len(BRANDS)} 个品牌 / {len(CASES)} 个车型，九号·台铃·极核已移除，张雪置顶，自动启动含张雪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
