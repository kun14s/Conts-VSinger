#!/usr/bin/env python3
"""
Conts-VSinger 曲目脚手架

用法：
  python tools/new_song.py "洛天依" "直到最后一天"
  python tools/new_song.py "洛天依" "66CCFF" --bv BV1xx411c7xx
  python tools/new_song.py --member "言和" "某曲目"     # 仅创建/补齐成员
  python tools/new_song.py "洛天依" "某曲目" --dry-run  # 只打印将生成什么

行为：
  - 成员目录不存在则创建，并生成 member.json 骨架
  - 曲目 slug 由标题自动转拼音（全小写、- 分隔）
  - 已存在的文件不覆盖（幂等），只提示
  - 默认 lyricsType=external，生成占位 Lyrics.txt
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from pypinyin import lazy_pinyin
except ImportError:
    print("缺少依赖：pip install pypinyin", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
MEMBERS_DIR = ROOT / "members"

# 成员中文名 → slug 的保留映射（新增成员请在此登记，保证 slug 稳定）
MEMBER_SLUGS = {
    "洛天依": "luo-tianyi",
    "言和": "yan-he",
    "乐正绫": "yuezheng-ling",
    "乐正龙牙": "yuezheng-longya",
    "徵羽摩柯": "zhiyu-moke",
    "墨清弦": "mo-qingxian",
}

MEMBER_ENGINE = {
    "洛天依": "VOCALOID 3/4",
    "言和": "VOCALOID 3/4",
    "乐正绫": "VOCALOID 3/4",
    "乐正龙牙": "VOCALOID 3/4",
    "徵羽摩柯": "VOCALOID 4",
    "墨清弦": "VOCALOID 4",
}

MEMBER_EN = {
    "洛天依": "Luo Tianyi",
    "言和": "Yan He",
    "乐正绫": "Yuezheng Ling",
    "乐正龙牙": "Yuezheng Longya",
    "徵羽摩柯": "Zhiyu Moke",
    "墨清弦": "Mo Qingxian",
}


def to_slug(text: str) -> str:
    """中文/英文混合标题 → slug：全小写、- 分隔、仅 [a-z0-9-]。"""
    # 先按非字母数字切分，保留中文片段给 pinyin
    parts = re.split(r"[^0-9A-Za-z\u4e00-\u9fff]+", text)
    tokens = []
    for part in parts:
        if not part:
            continue
        if re.search(r"[\u4e00-\u9fff]", part):
            tokens.extend(lazy_pinyin(part))
        else:
            tokens.append(part)
    slug = "-".join(t.lower() for t in tokens if t)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug


def write_if_absent(path: Path, content: str, dry_run: bool):
    if path.exists():
        print(f"  跳过（已存在）: {path.relative_to(ROOT)}")
        return
    if dry_run:
        print(f"  [dry-run] 将写入: {path.relative_to(ROOT)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  写入: {path.relative_to(ROOT)}")


def ensure_member(name: str, dry_run: bool) -> str:
    slug = MEMBER_SLUGS.get(name)
    if not slug:
        slug = to_slug(name)
        print(f"   成员 {name!r} 未在 MEMBER_SLUGS 登记，临时生成 slug={slug!r}")
        print("    请把该映射加入 tools/new_song.py 的 MEMBER_SLUGS 以固定 slug。")

    member_dir = MEMBERS_DIR / slug
    member_json = member_dir / "member.json"

    member_data = {
        "id": slug,
        "name": name,
        "nameEn": MEMBER_EN.get(name, name),
        "aliases": [],
        "engine": MEMBER_ENGINE.get(name, ""),
        "language": "zh-CN",
        "links": {},
    }
    write_if_absent(
        member_json,
        json.dumps(member_data, ensure_ascii=False, indent=2) + "\n",
        dry_run,
    )
    (member_dir / "songs").mkdir(parents=True, exist_ok=True)
    return slug


def main():
    parser = argparse.ArgumentParser(description="Conts-VSinger 曲目脚手架")
    parser.add_argument("member", nargs="?", help="成员中文名")
    parser.add_argument("title", nargs="?", help="曲目标题")
    parser.add_argument("--member-only", action="store_true", help="仅创建成员目录")
    parser.add_argument("--bv", default="", help="B站 BV 号")
    parser.add_argument("--date", default="", help="发布日期 YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="只打印不写文件")
    args = parser.parse_args()

    if not args.member:
        parser.print_help()
        sys.exit(1)

    if args.member_only or (args.member and not args.title):
        print(f"创建成员：{args.member}")
        ensure_member(args.member, args.dry_run)
        print("完成。")
        return

    if not args.title:
        parser.print_help()
        sys.exit(1)

    member_slug = ensure_member(args.member, args.dry_run)
    song_slug = to_slug(args.title)
    song_dir = MEMBERS_DIR / member_slug / "songs" / song_slug

    print(f"创建曲目：{args.member} / {args.title}")
    print(f"  slug: {member_slug}/{song_slug}")

    contents = {
        "schemaVersion": "1.0",
        "id": f"{member_slug}/{song_slug}",
        "title": args.title,
        "titleAlt": [],
        "singer": args.member,
        # 故意留空：validate.py 会报错，逼你填真实日期（不用 1970-01-01 这类占位）
        "releaseDate": args.date or "",
        "producers": {
            "lyricist": [],
            "composer": [],
            "arranger": [],
            "tuner": [],
            "mixer": [],
            "illustrator": [],
            "pv": [],
        },
        "tags": [],
        "language": "zh-CN",
        "links": {"bilibili": args.bv} if args.bv else {},
        "lyricsFile": "Lyrics.txt",
        "lyricsType": "external",
        "copyright": "all-rights-reserved",
        "source": "",
        "notes": "",
    }

    write_if_absent(
        song_dir / "Contents.json",
        json.dumps(contents, ensure_ascii=False, indent=2) + "\n",
        args.dry_run,
    )

    placeholder = (
        f"[ti:{args.title}]\n"
        f"[ar:{args.member}]\n"
        "[lyrics:external]\n\n"
        "本曲歌词未获收录授权，请前往原始发布页查看：\n"
        "（待填写来源链接）\n"
    )
    write_if_absent(song_dir / "Lyrics.txt", placeholder, args.dry_run)

    print("\n注意：脚手架产出默认是不合格状态，validate.py 会报错，直到你补齐：")
    print("  - releaseDate（真实发布日期）")
    print("  - producers.lyricist / composers（作词、作曲）")
    print("  - source（信息来源链接）")
    print("  - Lyrics.txt 里的“待填写来源链接”替换为真实链接")
    print("\n下一步：")
    print(f"  1. 填写 members/{member_slug}/songs/{song_slug}/Contents.json")
    print("   2. 如确认歌词可收录，改 lyricsType 并写入 Lyrics.txt")
    print("   3. python tools/validate.py && python tools/build_index.py")


if __name__ == "__main__":
    main()