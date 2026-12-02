#!/usr/bin/env python3
"""内置字体切分: 拉丁子集 (小, 秒开) + 全量字体 (CJK, 按需)

为什么要有:
  src/assets/fonts 里的内置字体是**整包 CJK**, 每个字重 ~500KB。编辑器首屏要把工程用到的
  字体 `document.fonts.load()` 下来才能画对字 (回退字体量的字宽/字形是错的), 慢网下要等
  好几秒 —— 期间预览是"错误的字"。而绝大多数 LCD 界面只用到数字/字母/常用符号。

做法:
  同一 (family, weight) 声明两个 @font-face:
    · `<base>-latin.woff2`  只含常用拉丁/标点/符号 (~15KB), 带 unicode-range
    · `<base>.woff2`        原文件, unicode-range = 上面那些区间的**补集**
  两者区间不重叠 ⇒ 浏览器按字选面, 亚字符集只在一个文件里。纯数字界面只下载 15KB。

用法:
  python3 scripts/gen-font-subsets.py          # 生成/刷新 *-latin.woff2 + src/assets/fonts/fonts.css
  python3 scripts/gen-font-subsets.py --check  # 只检查文件是否齐全/过期 (CI 用)

依赖: fonttools + brotli (pip install fonttools brotli)
"""
import os
import sys
import argparse
from fontTools.ttLib import TTFont
from fontTools import subset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, 'src', 'assets', 'fonts')
CSS_OUT = os.path.join(FONT_DIR, 'fonts.css')

# 拉丁子集覆盖的码位区间 (常用字 + LCD 面板上常见的符号: ° × ÷ ± ≥ ≤ → ● ■ ★ ℃ ￥ 、。)
LATIN_RANGES = [
    (0x0020, 0x007E),   # Basic Latin (数字/字母/ASCII 标点)
    (0x00A0, 0x00FF),   # Latin-1 (© ° ± × ÷ 等)
    (0x0100, 0x017F),   # Latin Extended-A
    (0x2000, 0x206F),   # 通用标点 (— – ‘ ’ “ ” … ‰)
    (0x20A0, 0x20BF),   # 货币符号 (€ ₽)
    (0x2100, 0x214F),   # 字母式符号 (℃ ℉ № ™)
    (0x2190, 0x21FF),   # 箭头
    (0x2200, 0x22FF),   # 数学运算符 (≈ ≠ ≤ ≥ ∞)
    (0x2460, 0x24FF),   # 带圈数字/字母 ① ⒈
    (0x25A0, 0x25FF),   # 几何图形 ● ■ ▲
    (0x2600, 0x26FF),   # 杂项符号 ★ ☆ ☀
    (0x3000, 0x303F),   # CJK 标点 、。〈〉《》「」
    (0xFF00, 0xFFEF),   # 全角 ASCII (！？：；（）￥)
]

# (family, 文件前缀, 字重, 是否可变字体) —— 与 style.css 原来那批 @font-face 一一对应
FACES = [
    ('MiSans', 'misans', 300, False),
    ('MiSans', 'misans', 400, False),
    ('MiSans', 'misans', 500, False),
    ('MiSans', 'misans', 600, False),
    ('MiSans', 'misans', 700, False),
    ('HarmonyOS Sans SC', 'harmonyos-sc', 300, False),
    ('HarmonyOS Sans SC', 'harmonyos-sc', 400, False),
    ('HarmonyOS Sans SC', 'harmonyos-sc', 500, False),
    ('HarmonyOS Sans SC', 'harmonyos-sc', 700, False),
    ('OPPO Sans 4.0', 'oppo-sans-var', (100, 700), True),   # 可变字体: 文件名不带字重
]


def stem_of(base, weight, var):
    """字体文件名主体: 静态字重是 misans-400, 可变字体是 oppo-sans-var (不带字重)"""
    return base if var else '%s-%s' % (base, weight)


def ranges_str(ranges):
    return ', '.join('U+%04X-%04X' % (a, b) for a, b in ranges)


def complement(ranges):
    """0..0x10FFFF 里挖掉 ranges 剩下的区间 (给全量字体声明用, 与拉丁子集互补)"""
    out, cur = [], 0
    for a, b in ranges:
        if a > cur:
            out.append((cur, a - 1))
        cur = max(cur, b + 1)
    if cur <= 0x10FFFF:
        out.append((cur, 0x10FFFF))
    return out


def sub_file(src, dst, cps, hints):
    font = TTFont(src)
    opts = subset.Options()
    opts.layout_features = ['*']
    opts.name_IDs = ['*']
    opts.name_legacy = True
    opts.name_languages = ['*']
    opts.hinting = hints
    sub = subset.Subsetter(options=opts)
    sub.populate(unicodes=sorted(cps))
    sub.subset(font)
    font.flavor = 'woff2'
    font.save(dst)
    return os.path.getsize(dst)


def css_block():
    lat = ranges_str(LATIN_RANGES)
    rest = ranges_str(complement(LATIN_RANGES))
    lines = [
        '/* 本文件由 scripts/gen-font-subsets.py 生成, 请勿手改。',
        ' *',
        ' * 每个字重两条 @font-face, unicode-range 互补:',
        ' *   · <base>-latin.woff2  数字/字母/常用符号, ~15KB, 首屏秒开;',
        ' *   · <base>.woff2        全量 CJK, 只有画到生僻/中文时才下载。',
        ' *',
        ' * 没有 unicode-range 时浏览器会把两个面当成"同一区间"随机挑一个,',
        ' * 纯数字界面照样可能去拉 500KB —— 所以两个面都必须显式声明。 */',
    ]
    for family, base, weight, var in FACES:
        w = ('%d %d' % weight) if var else str(weight)
        stem = stem_of(base, weight, var)
        src_latin = './%s-latin.woff2' % stem
        src_full = './%s.woff2' % stem
        lines.append("@font-face { font-family: '%s'; font-weight: %s; font-display: swap;"
                     " src: url('%s') format('woff2'); unicode-range: %s; }" % (family, w, src_latin, lat))
        lines.append("@font-face { font-family: '%s'; font-weight: %s; font-display: swap;"
                     " src: url('%s') format('woff2'); unicode-range: %s; }" % (family, w, src_full, rest))
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只检查, 不写文件')
    args = ap.parse_args()

    if not os.path.isdir(FONT_DIR):
        print('字体目录不存在:', FONT_DIR, file=sys.stderr)
        return 1

    missing, stale = [], []
    for family, base, weight, var in FACES:
        name = stem_of(base, weight, var)
        src = os.path.join(FONT_DIR, name + '.woff2')
        dst = os.path.join(FONT_DIR, name + '-latin.woff2')
        if not os.path.exists(src):
            missing.append(os.path.basename(src))
            continue
        if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
            continue
        stale.append(os.path.basename(dst))

    if args.check:
        ok = not missing and not stale
        if missing:
            print('缺少原字体:', ', '.join(missing))
        if stale:
            print('拉丁子集缺失/过期:', ', '.join(stale))
        print('PASS  拉丁子集齐全' if ok else 'FAIL  先跑 python3 scripts/gen-font-subsets.py')
        return 0 if ok else 1

    total_before = total_after = 0
    for family, base, weight, var in FACES:
        name = stem_of(base, weight, var)
        src = os.path.join(FONT_DIR, name + '.woff2')
        dst = os.path.join(FONT_DIR, name + '-latin.woff2')
        if not os.path.exists(src):
            print('跳过 (缺原文件):', os.path.basename(src), file=sys.stderr)
            continue
        font = TTFont(src)
        try:
            cmap = set(font.getBestCmap().keys())
        finally:
            font.close()
        keep = [cp for cp in cmap if any(a <= cp <= b for a, b in LATIN_RANGES)]
        size = sub_file(src, dst, keep, hints=not var)
        before = os.path.getsize(src)
        total_before += before
        total_after += size
        print('%-28s %6d 字形  %7d B  (原 %7d B, %.1f%%)'
              % (os.path.basename(dst), len(keep), size, before, 100.0 * size / before))

    with open(CSS_OUT, 'w', encoding='utf-8') as f:
        f.write(css_block())
    print('写入', os.path.relpath(CSS_OUT, ROOT))
    print('拉丁子集合计 %.0f KB (原全量 %.1f MB)' % (total_after / 1024.0, total_before / 1048576.0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
