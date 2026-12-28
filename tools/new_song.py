#!/usr/bin/env python3
"""
Conts-VSinger 曲目脚手架

用法：
  python tools/new_song.py "洛天依" "直到最后一天"
  python tools/new_song.py "洛天依" "66CCFF" --bv BV1xx411c7xx
  python tools/new_song.py "洛天依" "某首合唱曲" --singers "乐正绫" --singers "言和"
  python tools/new_song.py --member "言和"              # 仅创建/补齐成员
  python tools/new_song.py "洛天依" "某曲目" --dry-run  # 只打印将生成什么

命名规则：
  - 成员目录名 = 第一个参数原样（如 洛天依 → members/洛天依/）
  - 曲目目录名 = 第二个参数原样（如 直到最后一天 → songs/直到最后一天/）
  - 目录名只保留 中文、A-Z a-z 0-9；空格与其他符号会被去掉，其余原样保留
  - 不做拼音转换，不做大小写转换

多歌手（合唱 / 客串）：
  - 第一个参数是归属成员（主唱），曲目目录就建在它下面
  - --singers 追加合唱 / 客串成员，可重复多次，顺序即演唱顺序（旧写法 --singer 仍可用）
  - Contents.json 的 singers 恒为数组（单人也是 ["洛天依"]），第 1 位是归属成员
  - 客串成员目录若不存在，会顺带生成成员骨架（不覆盖已有文件）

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

# duration 格式：m:ss 或 h:mm:ss，与 schema/song.schema.json 的 pattern 一致
DURATION_RE = re.compile(r"^[0-9]{1,2}:[0-9]{2}(:[0-9]{2})?$")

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


def split_singer_args(raw):
    """--singer 参数列表 → 名字列表：支持重复传参，也支持逗号 / 顿号一次写多个。"""
    names = []
    for item in raw or []:
        for name in re.split(r"[、,，/&＋+]", str(item)):
            name = name.strip()
            if name and name not in names:
                names.append(name)
    return names


def lyrics_placeholder(title: str, singer) -> str:
    """external 占位 Lyrics.txt 的标准模板。

    singer 可以是单个名字，也可以是名字列表；多歌手时 [ar:] 写成「洛天依、乐正绫」。
    songs.py（GUI）新建曲目时也复用本函数，保证命令行与 GUI 两条入口
    写出的模板完全一致，改动只需改这一处。
    """
    if isinstance(singer, (list, tuple)):
        singer_text = "、".join(str(s) for s in singer if str(s).strip())
    else:
        singer_text = str(singer or "")
    return (
        f"[ti:{title}]\n"
        f"[ar:{singer_text}]\n"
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
    parser.add_argument("member", nargs="?", help="归属成员 / 主唱名（原样作为目录名）")
    parser.add_argument("title", nargs="?", help="曲目标题（原样作为目录名）")
    parser.add_argument("--member-only", action="store_true", help="仅创建成员目录")
    parser.add_argument(
        "--singers",
        "--singer",
        dest="singers",
        action="append",
        default=[],
        metavar="成员名",
        help="合唱 / 客串成员，可重复；也支持「乐正绫、言和」一次写多个。"
        "第一个位置参数是归属成员，顺序即演唱顺序（--singer 为旧写法，仍可用）",
    )
    parser.add_argument("--bv", default="", help="B站 BV 号")
    parser.add_argument("--date", default="", help="发布日期 YYYY-MM-DD")
    parser.add_argument(
        "--duration", default="", help="曲目时长 m:ss 或 h:mm:ss（如 3:20）；不填则留空串"
    )
    parser.add_argument("--dry-run", action="store_true", help="只打印不写文件")
    args = parser.parse_args()

    if args.duration.strip() and not DURATION_RE.match(args.duration.strip()):
        print(
            f"错误：--duration {args.duration!r} 格式应为 m:ss 或 h:mm:ss（如 3:20）",
            file=sys.stderr,
        )
        sys.exit(1)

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

    # 归属成员固定第 1 位，其后是 --singer 传入的合唱 / 客串，去重保序
    guests = [g for g in split_singer_args(args.singers) if g != args.member]
    singers = [args.member] + guests

    print(f"创建曲目：{args.member} / {args.title}")
    if guests:
        print(f"  演唱：{'、'.join(singers)}（归属成员 {args.member}，合唱 / 客串 {'、'.join(guests)}）")
    print(f"  id: {member_folder}/{song_folder}")

    for guest in guests:
        ensure_member(guest, args.dry_run)

    contents = {
        "schemaVersion": "1.0",
        "id": f"{member_folder}/{song_folder}",
        "title": args.title,
        "titleAlt": [],
        "singers": singers,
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
        # 保留该键（默认空串），新建后表单里直接能看到「时长」输入框；
        # 空串不算填过，validate.py 仍会警告要求补真实时长
        "duration": args.duration.strip(),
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

    placeholder = lyrics_placeholder(args.title, singers)
    write_if_absent(song_dir / "Lyrics.txt", placeholder, args.dry_run)

    duration_now = args.duration.strip() or "空串（待填）"
    print("\n注意：脚手架产出默认是不合格状态，validate.py 会报错，直到你补齐：")
    print("  - releaseDate（真实发布日期）")
    print("  - producers.lyricist / composer（作词、作曲）")
    print("  - source（信息来源链接）")
    print(f"  - duration（曲目时长，m:ss 或 h:mm:ss，如 3:20；键已生成，当前 {duration_now}）")
    print("  - Lyrics.txt 里的“待填写来源链接”替换为真实链接")
    if guests:
        print("  - 客串成员的 member.json 若 engine 为空，请补上声库引擎")
    print("\n下一步：")
    print(f"  1. 填写 members/{member_folder}/songs/{song_folder}/Contents.json")
    print("   2. 如确认歌词可收录，改 lyricsType 并写入 Lyrics.txt")
    print("   3. python tools/validate.py && python tools/build_index.py")


if __name__ == "__main__":
    main()
