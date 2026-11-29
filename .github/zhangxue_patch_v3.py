#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin 车型库补丁（CI 用，v3.3 全量摩托版）。

1. 「当前输出」只保留摩托车品牌，九号 / 台铃 / 极核 全部从菜单移除。
2. 菜单按「一级品牌 → 二级车型」两层展示，顺序按 BRANDS 表，张雪最前。
3. 车型库 10 个品牌 49 个车型；上游原有的 5 个沿用上游参数，其余 44 个是新增。
4. 新增条目未实车验证，传输方式按同品牌既有实现归类，尺寸用该传输默认值。
5. 所有条目不再追加「（实验）」后缀。

用法（仓库根目录）：python3 .github/zhangxue_patch_v3.py
"""

import pathlib
import re
import sys
import urllib.request

UPSTREAM = "https://raw.githubusercontent.com/xmz28/CarWithin/main/"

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

UPSTREAM_CASES = [
    "cfmoto700MT", "cfmoto800MT", "cfmoto675SRR", "benelliTRK", "vogeDS800X",
    "zontes368E", "zontes368G", "zontes703RR", "qjSRT550", "kove625X",
    "moriniXCape1200", "kove450Rally", "kove800X", "shouqu", "koveInstrument",
]

HIDDEN_TITLES = {
    "cfmoto700MT": "春风 700MT-ADV", "cfmoto675SRR": "春风 675SRR",
    "benelliTRK": "贝纳利 TRK 502/702/702X", "vogeDS800X": "无极 DS800X",
    "zontes368E": "升仕 368E", "qjSRT550": "钱江 SRT550",
    "moriniXCape1200": "摩托莫里尼 X-Cape 1200", "kove450Rally": "凯越 450 Rally",
    "shouqu": "首驱 480×208", "koveInstrument": "凯越仪表",
}


def visible():
    return [(c, t) for _, models in BRANDS for (c, t) in models]


def new_cases():
    return [c for c, _ in visible() if c not in UPSTREAM_CASES]


def gen_profile():
    L = []
    L.append("import Foundation")
    L.append("")
    L.append("/// Stable IDs are saved independently of menu order. All added profiles await CarWithin road tests.")
    L.append("enum MotorcycleProfile: String, CaseIterable {")
    L.append("    // 上游原有车型（rawValue 必须保持不变）")
    L.append("    case cfmoto700MT, cfmoto800MT, cfmoto675SRR, benelliTRK, vogeDS800X, zontes368E, zontes368G, zontes703RR, qjSRT550")
    L.append("    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument")
    L.append("    // 摩托车型库扩展")
    for brand, models in BRANDS:
        names = ", ".join(c for (c, _) in models if c not in UPSTREAM_CASES)
        if names:
            L.append(f"    // {brand}")
            L.append(f"    case {names}")
    L.append("")
    L.append("    enum Transport { case easyConn, yunmo, thinkerRide, shouqu, erya }")
    L.append("    var transport: Transport {")
    L.append("        switch self {")
    zx = ", ".join("." + c for c, _ in BRANDS[0][1])
    L.append(f"        case .koveInstrument, {zx}: return .erya")
    L.append("        case .shouqu: return .shouqu")
    L.append("        case .kove625X, .moriniXCape1200: return .yunmo")
    L.append("        case .kove450Rally, .kove800X: return .thinkerRide")
    L.append("        default: return .easyConn")
    L.append("        }")
    L.append("    }")
    L.append("    var title: String {")
    L.append("        let names: [Self: String] = [")
    entries = []
    for c in UPSTREAM_CASES:
        t = next((tt for cc, tt in visible() if cc == c), None) or HIDDEN_TITLES[c]
        entries.append(f'.{c}: "{t}"')
    for c, t in visible():
        if c not in UPSTREAM_CASES:
            entries.append(f'.{c}: "{t}"')
    for i in range(0, len(entries), 3):
        L.append("            " + ", ".join(entries[i:i + 3]) + ",")
    L[-1] = L[-1].rstrip(",")
    L.append("        ]")
    L.append("        return CWL(names[self]!)")
    L.append("    }")
    L.append("    var menuTitle: String { title }")
    L.append("    var width: Int {")
    L.append("        switch self { case .shouqu: return 960; case .kove625X, .koveInstrument: return 640; case .moriniXCape1200: return 1024")
    L.append(f"        case {zx}: return 640")
    L.append("        case .kove450Rally: return 1280; case .kove800X: return 600; default: return 1280 }")
    L.append("    }")
    L.append("    var height: Int {")
    L.append("        switch self { case .shouqu: return 416; case .kove625X, .koveInstrument: return 480; case .moriniXCape1200: return 464")
    L.append(f"        case {zx}: return 480")
    L.append("        case .kove450Rally: return 640; case .kove800X: return 1024; default: return 720 }")
    L.append("    }")
    L.append("    var fps: Int { transport == .shouqu ? 5 : (transport == .yunmo || transport == .erya) ? 10 : 30 }")
    L.append('    var defaultAddress: String { transport == .yunmo ? "192.168.4.1" : "" }')
    L.append("    var byteCatBLE: Bool { self == .kove450Rally }")
    L.append("    var detail: String {")
    L.append("        switch transport {")
    L.append('        case .erya: return CWL("Erya · JPEG · 目标 10 FPS · 尺寸由仪表协商")')
    L.append('        case .shouqu: return CWL("480×208 · JPEG · 目标 5 FPS · 仪表逐帧拉取")')
    L.append('        case .easyConn: return CWL("EasyConn / PXC · H.264 · 尺寸由仪表协商")')
    L.append('        case .yunmo: return CWL("Yunmo · JPEG · 目标 10 FPS · 尺寸由仪表协商")')
    L.append('        case .thinkerRide: return "ThinkerRide · H.264 · \\(width)×\\(height) · 30 FPS"')
    L.append("        }")
    L.append("    }")
    L.append("    var instructions: String {")
    L.append('        var text = CWL("此车型尚未通过 CarWithin 实车验证。先让 iPhone 加入仪表 Wi-Fi，启动仪表互联页面，再在这里启动 CarPlay。声音沿用 iPhone 或蓝牙。")')
    L.append("        if transport == .erya {")
    L.append('            text += "\\n" + CWL("仪表走 Wi-Fi 投屏：先手动加入仪表热点，IP 留空会自动试本机网段 .1；默认画面端口 11111、控制端口 11113。仅支持 JPEG 420。启动前把官方仪表 App 从后台清掉，避免抢会话。测试后请导出诊断日志反馈仪表固件。")')
    L.append("        }")
    L.append("        if self == .koveInstrument {")
    L.append('            text += "\\n" + CWL("适用于官方凯越 App 的 Wi-Fi 仪表方案，尚未确认具体车型。IP 与端口按仪表二维码填写。暂不包含蓝牙配网、二维码扫描和车把控制。")')
    L.append("        }")
    L.append("        if self == .shouqu {")
    L.append('            text += "\\n" + CWL("在系统设置加入 DIRECT-WJMT_ 开头的仪表 Wi-Fi，并核对 Wi-Fi 预设。IP 留空尝试本机网段 .1，失败时填写仪表实际地址。")')
    L.append("        }")
    L.append('        if transport == .thinkerRide { text += "\\n" + CWL("先扫描并选择自己的仪表蓝牙。连接会执行配对和投屏启停，请按仪表提示确认。") }')
    L.append('        if self == .kove450Rally { text += "\\n" + CWL("连接过程中，在仪表上长按向上键开启投屏。") }')
    L.append("        return text")
    L.append("    }")
    L.append("    var pxcProfile: CfmotoProfile {")
    L.append("        .init(width: width, height: height, fps: 30, bitrate: 3_500_000, label: title, discoversEasyConn: true)")
    L.append("    }")
    L.append("}")
    L.append("")
    return "\n".join(L)


def patch_receiver(text):
    all_visible = [c for c, _ in visible()]

    m = re.search(r"^        case browser, carLife, airPlay,[^\n]*$", text, re.M)
    if not m:
        sys.exit("FAIL 找不到 HeadUnitOutput 的 case 行")
    if "zhangxue500F" not in m.group(0):
        text = text.replace(m.group(0), m.group(0) + "\n        case " + ", ".join(new_cases()), 1)
        print(f"  ① 枚举 case：追加 {len(new_cases())} 个")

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
        print(f"  ② menuOrder：重排为 {len(all_visible)} 个车型")

    old_idx = "        var menuIndex: Int { Self.menuOrder.firstIndex(of: self)! }"
    if old_idx in text:
        text = text.replace(old_idx, "        var menuIndex: Int { Self.menuOrder.firstIndex(of: self) ?? 0 }", 1)
        print("  ③ menuIndex：已加越界保护")

    anchor = "        var motorcycleProfile: MotorcycleProfile? {"
    pos = text.find(anchor)
    if pos < 0:
        sys.exit("FAIL 找不到 motorcycleProfile")
    tail = text[pos:]
    d = tail.find("            default: return nil")
    if d < 0:
        sys.exit("FAIL motorcycleProfile 缺 default 分支")
    adds = [f"            case .{c}: return .{c}" for c in new_cases()
            if f"case .{c}: return .{c}" not in tail[:d]]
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
    bl = [f'            (CWL("{b}"), [{", ".join("." + c for c, _ in models)}]),' for b, models in BRANDS]
    bl[-1] = bl[-1].rstrip(",")
    rows.extend(bl)
    rows.append("        ]")
    text = text[:start] + "\n".join(rows) + text[end + len("\n        ]"):]
    print(f"  ⑤ brands：写入 {len(BRANDS)} 个品牌 / {len(all_visible)} 个车型")
    return text


def fetch(relative, root):
    try:
        with urllib.request.urlopen(UPSTREAM + relative, timeout=30) as r:
            body = r.read().decode("utf-8")
        if body.strip():
            print(f"base {relative}：{len(body)} 字符（上游 main）")
            return body
    except Exception as e:
        print(f"note {relative}：取上游失败（{e}），改用仓库内文件")
    p = pathlib.Path(root) / relative
    if not p.is_file():
        sys.exit(f"FAIL 上游不可达且仓库内也没有 {relative}")
    return p.read_text(encoding="utf-8")


def verify(profile, receiver):
    for c, _ in visible():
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
    if [l for l in data[:-1] if not l.endswith(",")]:
        sys.exit("FAIL menuOrder 有分段缺逗号")
    if data and data[-1].endswith(","):
        sys.exit("FAIL menuOrder 尾逗号")
    if 'CWL("张雪")' not in receiver or receiver.index('CWL("张雪")') > receiver.index('CWL("春风")'):
        sys.exit("FAIL 张雪没排在春风之前")
    for body, name in ((profile, "MotorcycleProfile"), (receiver, "ReceiverViewController")):
        if body.count("{") != body.count("}"):
            sys.exit(f"FAIL {name} 花括号不平衡")
        if body.count("(") != body.count(")"):
            sys.exit(f"FAIL {name} 圆括号不平衡")


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    fetch("App/MotorcycleProfile.swift", root)
    receiver = patch_receiver(fetch("App/ReceiverViewController.swift", root))
    profile = gen_profile()
    verify(profile, receiver)
    (root / "App/MotorcycleProfile.swift").write_text(profile, encoding="utf-8")
    (root / "App/ReceiverViewController.swift").write_text(receiver, encoding="utf-8")
    print(f"完成：{len(BRANDS)} 个品牌 / {len(visible())} 个车型，九号·台铃·极核已移除，张雪置顶")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
