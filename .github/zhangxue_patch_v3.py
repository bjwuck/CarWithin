#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin「张雪 500RR / 820RR」补丁（CI 用，v3.2）。

相对前几版：
1. 每次构建先从上游 xmz28/CarWithin main 取干净的 MotorcycleProfile.swift 和
   ReceiverViewController.swift 作为基准，再打补丁。仓库里被手动改脏的文件
   （例如行首混进 diff 的 '+'）不会带进编译。
2. 张雪两个车型（500RR / 820RR）都保留，并且放在设置页「当前输出」的品牌分组
   最前面 —— 排在九号、台铃、极核等所有品牌之前。
   （浏览器 / CarLife / AirPlay 属于未分组项，仍显示在最顶上，它们不是品牌。）
3. 张雪两个条目的标题不再追加「（实验）」后缀（与首驱同样的白名单处理）。
4. 菜单显示顺序与持久化的枚举值解耦：headUnitOutputV2 存的是枚举值，
   menuOrder 只决定显示顺序，所以调整顺序不会让已选的模式错位。

用法（仓库根目录）：python3 .github/zhangxue_patch_v3.py
"""

import pathlib
import sys
import urllib.request

UPSTREAM = "https://raw.githubusercontent.com/xmz28/CarWithin/main/"
FILES = ["App/MotorcycleProfile.swift", "App/ReceiverViewController.swift"]

EDITS = {
    "App/MotorcycleProfile.swift": [
        # ① 枚举追加两个车型（只能追加在末尾，不能插中间）
        (
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n",
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n"
            "    case zhangxue500RR, zhangxue820RR\n",
        ),
        # ② 走 Erya 传输（仪表开放 11111 画面 / 11113 控制）
        (
            "        case .koveInstrument: return .erya\n",
            "        case .koveInstrument, .zhangxue500RR, .zhangxue820RR: return .erya\n",
        ),
        # ③ 菜单显示名
        (
            '            .kove450Rally: "凯越 450 Rally", .kove800X: "凯越 800X", '
            '.shouqu: "首驱 480×208", .koveInstrument: "凯越仪表"]\n',
            '            .kove450Rally: "凯越 450 Rally", .kove800X: "凯越 800X", '
            '.shouqu: "首驱 480×208", .koveInstrument: "凯越仪表",\n'
            '            .zhangxue500RR: "张雪 500RR", .zhangxue820RR: "张雪 820RR"]\n',
        ),
        # ④ 张雪两个条目不追加「（实验）」后缀
        (
            '    var menuTitle: String { self == .shouqu ? title : title + CWL("（实验）") }\n',
            '    var menuTitle: String { (self == .shouqu || self == .zhangxue500RR '
            '|| self == .zhangxue820RR) ? title : title + CWL("（实验）") }\n',
        ),
    ],
    "App/ReceiverViewController.swift": [
        # ⑤ HeadUnitOutput 枚举末尾追加
        (
            "shouqu, zeehoAE4i, koveInstrument\n",
            "shouqu, zeehoAE4i, koveInstrument, zhangxue500RR, zhangxue820RR\n",
        ),
        # ⑥ 显示顺序数组末尾（分组内顺序由分组自己决定，这里只保证索引存在）
        (
            ", .moriniXCape1200, .kove450Rally, .kove800X]\n",
            ", .moriniXCape1200, .kove450Rally, .kove800X, .zhangxue500RR, .zhangxue820RR]\n",
        ),
        # ⑦ 模式 → 车型配置映射
        (
            "            case .shouqu: return .shouqu\n",
            "            case .shouqu: return .shouqu\n"
            "            case .zhangxue500RR: return .zhangxue500RR\n"
            "            case .zhangxue820RR: return .zhangxue820RR\n",
        ),
        # ⑧ 品牌分组：把「张雪」插到第一位（九号之前）
        (
            '        let brands: [(String, [HeadUnitOutput])] = [\n'
            '            (CWL("九号"), [.ninebot43, .ninebot, .ninebotSeven]),\n',
            '        let brands: [(String, [HeadUnitOutput])] = [\n'
            '            (CWL("张雪"), [.zhangxue500RR, .zhangxue820RR]),\n'
            '            (CWL("九号"), [.ninebot43, .ninebot, .ninebotSeven]),\n',
        ),
    ],
}


def fetch(relative: str) -> str:
    url = UPSTREAM + relative
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            text = response.read().decode("utf-8")
    except Exception as error:  # 网络异常时用仓库内文件兜底
        print(f"note {relative}：取上游失败（{error}），改用仓库内文件")
        path = pathlib.Path(relative)
        if not path.is_file():
            sys.exit(f"FAIL 上游不可达且仓库内也没有 {relative}")
        return path.read_text(encoding="utf-8")
    if not text.strip():
        sys.exit(f"FAIL 上游返回空内容：{url}")
    print(f"base {relative}：{len(text)} 字符（上游 main）")
    return text


def apply(text: str, relative: str, edits) -> str:
    applied = 0
    for index, (old, new) in enumerate(edits, start=1):
        if new in text:
            print(f"  {relative} 第 {index} 处：已存在，跳过")
            continue
        count = text.count(old)
        if count != 1:
            sys.exit(
                f"FAIL {relative} 第 {index} 处：锚点命中 {count} 次（应为 1）\n"
                f"    锚点：{old.strip()[:80]}\n"
                f"    多半是上游改写了这一行，把这段日志发我更新锚点。"
            )
        text = text.replace(old, new, 1)
        applied += 1
        print(f"  {relative} 第 {index} 处：已写入")
    print(f"{relative}：共写入 {applied} 处")
    return text


def verify(text: str, relative: str) -> None:
    if relative.endswith("MotorcycleProfile.swift"):
        for token in ("case zhangxue500RR, zhangxue820RR\n",
                      "case .koveInstrument, .zhangxue500RR, .zhangxue820RR: return .erya",
                      '"张雪 500RR", .zhangxue820RR: "张雪 820RR"'):
            if token not in text:
                sys.exit(f"FAIL {relative}：缺少 {token}")
    else:
        for token in ("koveInstrument, zhangxue500RR, zhangxue820RR\n",
                      ".zhangxue500RR: return .zhangxue500RR",
                      ".zhangxue820RR: return .zhangxue820RR",
                      '(CWL("张雪"), [.zhangxue500RR, .zhangxue820RR]),'):
            if token not in text:
                sys.exit(f"FAIL {relative}：缺少 {token}")
        # 张雪必须排在九号之前
        if text.index('CWL("张雪")') > text.index('CWL("九号")'):
            sys.exit(f"FAIL {relative}：张雪分组没有排到九号之前")


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    for relative in FILES:
        base = fetch(relative)
        patched = apply(base, relative, EDITS[relative])
        verify(patched, relative)
        (root / relative).write_text(patched, encoding="utf-8")
    print("完成：500RR + 820RR 都保留，张雪分组排在所有品牌最前，无「实验」后缀")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
