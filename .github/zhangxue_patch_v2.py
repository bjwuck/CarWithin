#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin「张雪 500RR / 820RR」补丁（CI 用，v2）。

v2 相对 v1 的三点变化：
1. 自动修复行首的 diff 标记：如果 .swift 里出现
       +           .zhangxue500RR: ...
   这种从聊天里复制时带出来的 '+'，脚本会把它规整成 12 个空格，
   这样即使手机上编辑不了这个文件，CI 也能把源码修成可编译状态。
2. 判断"是否已改"时忽略空白，手改缩进不标准也不会误判。
3. 锚点唯一命中才动手，否则立刻失败并给出提示。

用法（仓库根目录）：python3 .github/zhangxue_patch_v2.py
"""

import pathlib
import re
import sys

EDITS = {
    "App/MotorcycleProfile.swift": [
        # ① 枚举追加两个车型（rawValue 只能追加在末尾）
        (
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n",
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n"
            "    case zhangxue500RR, zhangxue820RR\n",
            "zhangxue500RR",
        ),
        # ② 走 Erya 传输（与仪表开放的 11111/11113 一致）
        (
            "        case .koveInstrument: return .erya\n",
            "        case .koveInstrument, .zhangxue500RR, .zhangxue820RR: return .erya\n",
            None,
        ),
        # ③ 菜单显示名（缺失会在打开菜单时因 names[self]! 崩溃，必须补）
        (
            '            .kove450Rally: "凯越 450 Rally", .kove800X: "凯越 800X", '
            '.shouqu: "首驱 480×208", .koveInstrument: "凯越仪表"]\n',
            '            .kove450Rally: "凯越 450 Rally", .kove800X: "凯越 800X", '
            '.shouqu: "首驱 480×208", .koveInstrument: "凯越仪表",\n'
            '            .zhangxue500RR: "张雪 500RR", .zhangxue820RR: "张雪 820RR"]\n',
            None,
        ),
    ],
    "App/ReceiverViewController.swift": [
        # ① HeadUnitOutput 枚举末尾追加
        (
            "shouqu, zeehoAE4i, koveInstrument\n",
            "shouqu, zeehoAE4i, koveInstrument, zhangxue500RR, zhangxue820RR\n",
            "zhangxue500RR",
        ),
        # ② 显示顺序数组末尾（缺了会让新条目不出现在菜单里）
        (
            ", .moriniXCape1200, .kove450Rally, .kove800X]\n",
            ", .moriniXCape1200, .kove450Rally, .kove800X, .zhangxue500RR, .zhangxue820RR]\n",
            None,
        ),
        # ③ 模式 → 车型配置映射
        (
            "            case .shouqu: return .shouqu\n",
            "            case .shouqu: return .shouqu\n"
            "            case .zhangxue500RR: return .zhangxue500RR\n"
            "            case .zhangxue820RR: return .zhangxue820RR\n",
            None,
        ),
        # ④ 设置页品牌分组（不做也能用：未分组的会排在菜单最上方）
        (
            '            (CWL("摩托莫里尼"), [.moriniXCape1200])\n',
            '            (CWL("摩托莫里尼"), [.moriniXCape1200]),\n'
            '            (CWL("张雪"), [.zhangxue500RR, .zhangxue820RR])\n',
            None,
        ),
    ],
}

DIFF_MARK = re.compile(r"^[-+]\s*(?=\.?zhangxue)")


def compact(text: str) -> str:
    """忽略所有空白后比对，容忍手改造成的缩进/换行差异。"""
    return re.sub(r"\s+", "", text)


def repair_diff_marks(text: str):
    """把行首从聊天里带出来的 '+' / '-' 标记规整成标准缩进。"""
    lines, fixed = [], 0
    for line in text.splitlines(keepends=True):
        match = DIFF_MARK.match(line)
        if match:
            line = "            " + line[match.end():]
            fixed += 1
        lines.append(line)
    return "".join(lines), fixed


def patch_file(root: pathlib.Path, relative: str, edits) -> str:
    path = root / relative
    if not path.is_file():
        sys.exit(f"FAIL 找不到文件：{path}")

    text = path.read_text(encoding="utf-8")
    text, repaired = repair_diff_marks(text)

    squeezed = compact(text)
    applied = skipped = 0

    for index, (old, new, marker) in enumerate(edits, start=1):
        target = marker if marker is not None else new
        if compact(target) in squeezed:
            skipped += 1
            continue
        count = text.count(old)
        if count != 1:
            sys.exit(
                f"FAIL {relative} 第 {index} 处：锚点命中 {count} 次（应为 1 次）\n"
                f"    锚点：{old.strip()[:80]}"
            )
        text = text.replace(old, new, 1)
        applied += 1

    if applied or repaired:
        path.write_text(text, encoding="utf-8")
    return (f"{relative}：修复 diff 标记 {repaired} 处，"
            f"新插入 {applied} 处，已存在跳过 {skipped} 处")


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    for relative, edits in EDITS.items():
        print(patch_file(root, relative, edits))
    print("张雪 500RR / 820RR 补丁流程结束")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
