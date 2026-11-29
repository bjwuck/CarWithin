#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarWithin「张雪 500RR / 820RR」补丁（CI 用）。

1. 只改 7 处文本，不新增文件、不动协议实现。
2. 逐条判断，不是整份判断：某一条已经改过就跳过，没改过的才插入。
   所以"手改了一部分再跑脚本"也不会重复插入、也不会漏。
3. 锚点必须唯一命中，否则立刻退出（Actions 红叉），不会带着半截代码去编译。
4. 幂等：重复执行结果一致。

用法（仓库根目录）：python3 .github/zhangxue_patch.py
"""

import pathlib
import sys

# (旧文本, 新文本, 判定"已改"的特征串)。特征串为 None 时用新文本判断。
EDITS = {
    "App/MotorcycleProfile.swift": [
        # ① 枚举追加两个车型（rawValue 只能追加在末尾）
        (
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n",
            "    case kove625X, moriniXCape1200, kove450Rally, kove800X, shouqu, koveInstrument\n"
            "    case zhangxue500RR, zhangxue820RR\n",
            "zhangxue500RR",   # 手改成别的写法也算已改，避免重复声明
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


def patch_file(root: pathlib.Path, relative: str, edits) -> str:
    path = root / relative
    if not path.is_file():
        sys.exit(f"FAIL 找不到文件：{path}")

    text = path.read_text(encoding="utf-8")
    applied = skipped = 0

    for index, (old, new, marker) in enumerate(edits, start=1):
        if (marker if marker is not None else new) in text:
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

    if applied:
        path.write_text(text, encoding="utf-8")
    return f"{relative}：新插入 {applied} 处，已存在跳过 {skipped} 处"


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    for relative, edits in EDITS.items():
        print(patch_file(root, relative, edits))
    print("张雪 500RR / 820RR 补丁流程结束")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
