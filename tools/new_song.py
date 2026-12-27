#!/usr/bin/env python3
"""
Conts-VSinger 曲目脚手架

用法：
  python tools/new_song.py "洛天依" "直到最后一天"
  python tools/new_song.py "洛天依" "66CCFF" --bv BV1xx411c7xx
  python tools/new_song.py --member "言和"              # 仅创建/补齐成员
  python tools/new_song.py "洛天依" "某曲目" --dry-run  # 只打印将生成什么

命名规则：
  - 成员目录名 = 第一个参数原样（如 洛天依 → members/洛天依/）
  - 曲目目录名 = 第二个参数原样（如 直到最后一天 → songs/直到最后一天/）
  - 目录名只保留 中文、A-Z a-z 0-9；空格与其他符号会被去掉，其余原样保留
  - 不做拼音转换，不做大小写转换

行为：
  - 成员目录不存在则创建，并生成 member.json 骨架
  - 已存在的文件不覆盖（幂等），只提示
  - 默认 lyricsType=external，生成占位 Lyrics.txt
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEMBERS_DIR = ROOT / "members"

# 目录名允许的字符：中文 + A-Z a-z 0-9
ALLOWED_CHARS = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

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


def to_folder_name(text: str) -> str:
    """把参数变成合法目录名：只保留中文、字母、数字，其余字符直接丢弃。"""
    return "".join(ALLOWED_CHARS.findall(text))


def write_if_absent(path: Path, content: str, dry_run: bool):
    if path.exists():
        print(f"  跳过（已存在）: {path.relative_to(ROOT)}")
        return
    if dry_run:
        print(f"  [dry-run] 将写入: {path.relative_to(ROOT)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # newline="\n"：保证在 Windows 上也写出 LF
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"  写入: {path.relative_to(ROOT)}")


def lyrics_placeholder(title: str, member: str) -> str:
    """external 占位 Lyrics.txt 的标准模板。

    songs.py（GUI）新建曲目时也复用本函数，保证命令行与 GUI 两条入口
    写出的模板完全一致，改动只需改这一处。
    """
    return (
        f"[ti:{title}]\n"
        f"[ar:{member}]\n"
        "[lyrics:external]\n\n"
        "本曲歌词未获收录授权，请前往原始发布页查看：\n"
        "（待填写来源链接）\n"
    )


def folder_of(name: str, kind: str) -> str:
    folder = to_folder_name(name)
    if folder != name:
        print(f"   提示：{kind}名 {name!r} 含不允许的字符，目录名取 {folder!r}")
    if not folder:
        print(f"错误：{kind}名 {name!r} 去掉非法字符后为空", file=sys.stderr)
        sys.exit(1)
    return folder


def ensure_member(name: str, dry_run: bool) -> str:
    folder = folder_of(name, "成员")

    member_dir = MEMBERS_DIR / folder
    member_json = member_dir / "member.json"

    member_data = {
        "id": folder,
        "name": name,
        "nameEn": MEMBER_EN.get(name, name),
        "aliases": [],
        "engine": MEMBER_ENGINE.get(name, ""),
        "language": "zh-CN",
        "links": {},
    }
    if not MEMBER_ENGINE.get(name):
        print(f"   提示：引擎未知，member.json 的 engine 需手工填写（当前为空）")
    write_if_absent(
        member_json,
        json.dumps(member_data, ensure_ascii=False, indent=2) + "\n",
        dry_run,
    )
    if not dry_run:
        (member_dir / "songs").mkdir(parents=True, exist_ok=True)
    return folder


def main():
    parser = argparse.ArgumentParser(description="Conts-VSinger 曲目脚手架")
    parser.add_argument("member", nargs="?", help="成员名（原样作为目录名）")
    parser.add_argument("title", nargs="?", help="曲目标题（原样作为目录名）")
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

    member_folder = ensure_member(args.member, args.dry_run)
    song_folder = folder_of(args.title, "曲目")
    song_dir = MEMBERS_DIR / member_folder / "songs" / song_folder

    print(f"创建曲目：{args.member} / {args.title}")
    print(f"  id: {member_folder}/{song_folder}")

    contents = {
        "schemaVersion": "1.0",
        "id": f"{member_folder}/{song_folder}",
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

    placeholder = lyrics_placeholder(args.title, args.member)
    write_if_absent(song_dir / "Lyrics.txt", placeholder, args.dry_run)

    print("\n注意：脚手架产出默认是不合格状态，validate.py 会报错，直到你补齐：")
    print("  - releaseDate（真实发布日期）")
    print("  - producers.lyricist / composer（作词、作曲）")
    print("  - source（信息来源链接）")
    print("  - Lyrics.txt 里的“待填写来源链接”替换为真实链接")
    print("\n下一步：")
    print(f"  1. 填写 members/{member_folder}/songs/{song_folder}/Contents.json")
    print("   2. 如确认歌词可收录，改 lyricsType 并写入 Lyrics.txt")
    print("   3. python tools/validate.py && python tools/build_index.py")


if __name__ == "__main__":
    main()
