#!/usr/bin/env python3
"""
Conts-VSinger 索引生成器

功能：
  - 扫描 members/ 生成全量扁平索引 songs.json
      · singer 原样保留（字符串 / 数组）
      · singers 是拆好的名字数组，第 1 位是归属成员，其后为合唱 / 客串
  - 生成 members/index.md（成员 + 曲目一览，含「参与曲目（合唱 / 客串）」小节）
  - --check 模式：不写盘，而是比对“生成结果”与磁盘上的现有文件
      不一致（或文件缺失）→ 退出码 1，用于 CI 拦住忘记重建索引的 PR

用法：
  python tools/build_index.py            # 生成 songs.json 与 members/index.md
  python tools/build_index.py --check    # 校验索引是否与数据同步
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEMBERS_DIR = ROOT / "members"
SONGS_INDEX = ROOT / "songs.json"
MEMBERS_INDEX = MEMBERS_DIR / "index.md"

errors = []


def load_json(path):
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        errors.append(f"{path.relative_to(ROOT)}: {e}")
        return None


def singer_names(value):
    """singer 字段 → 名字列表（字符串或字符串数组都接受，顺序保留）。"""
    if isinstance(value, str):
        raw = [value]
    elif isinstance(value, (list, tuple)):
        raw = [v for v in value if isinstance(v, str)]
    else:
        return []
    return [s.strip() for s in raw if s.strip()]


def scan():
    members = []
    songs = []

    if not MEMBERS_DIR.exists():
        errors.append("缺少 members/ 目录")
        return members, songs

    for member_dir in sorted(p for p in MEMBERS_DIR.iterdir() if p.is_dir()):
        member_json = member_dir / "member.json"
        if member_json.exists():
            mdata = load_json(member_json)
            if mdata:
                members.append(mdata)

        songs_dir = member_dir / "songs"
        if not songs_dir.exists():
            continue

        for song_dir in sorted(p for p in songs_dir.iterdir() if p.is_dir()):
            contents = song_dir / "Contents.json"
            if not contents.exists():
                errors.append(
                    f"members/{member_dir.name}/songs/{song_dir.name}: 缺少 Contents.json"
                )
                continue
            sdata = load_json(contents)
            if sdata is None:
                continue
            singers = singer_names(sdata.get("singer"))
            # 精简索引条目：保留检索/展示需要的字段，去掉内部占位
            entry = {
                "id": sdata.get("id"),
                "title": sdata.get("title"),
                "titleAlt": sdata.get("titleAlt", []),
                # singer 保留原样（字符串 / 数组），singers 是拆好的数组，第 1 位为归属成员
                "singer": sdata.get("singer"),
                "singers": singers,
                "releaseDate": sdata.get("releaseDate"),
                "producers": sdata.get("producers", {}),
                "tags": sdata.get("tags", []),
                "links": sdata.get("links", {}),
                "lyricsType": sdata.get("lyricsType"),
                "copyright": sdata.get("copyright"),
                "path": f"members/{member_dir.name}/songs/{song_dir.name}",
            }
            # duration 是可选字段：有值才写进索引，避免出现 "duration": null
            if sdata.get("duration"):
                entry["duration"] = sdata["duration"]
            songs.append(entry)

    songs.sort(key=lambda s: (s.get("releaseDate") or "", s.get("id") or ""))
    return members, songs


def build_member_md(members, songs):
    # 归属成员 = singers[0]；其余歌手记「参与（合唱 / 客串）」
    by_owner = {}
    by_guest = {}
    for s in songs:
        singers = s.get("singers") or []
        owner = singers[0] if singers else None
        by_owner.setdefault(owner, []).append(s)
        for guest in singers[1:]:
            if guest != owner:
                by_guest.setdefault(guest, []).append(s)

    lines = ["# 成员与曲目索引", ""]
    lines.append("> 本文件由 tools/build_index.py 自动生成，请勿手工编辑。")
    lines.append("")

    for m in members:
        name = m.get("name")
        owned = by_owner.get(name, [])
        guest_songs = by_guest.get(name, [])
        lines.append(f"## {name}（{m.get('nameEn')}）")
        lines.append("")
        lines.append(f"- id: {m.get('id')}")
        lines.append(f"- 引擎: {m.get('engine')}")
        lines.append(f"- 曲目数: {len(owned)}")
        if guest_songs:
            lines.append(f"- 参与曲目数（合唱 / 客串）: {len(guest_songs)}")
        lines.append("")
        lines.append("| 曲目 | 演唱 | 日期 | 状态 |")
        lines.append("|---|---|---|---|")
        for s in owned:
            singers = "、".join(s.get("singers") or []) or str(s.get("singer") or "")
            lines.append(
                f"| {s.get('title')} | {singers} | "
                f"{s.get('releaseDate')} | {s.get('lyricsType')} |"
            )
        lines.append("")

        if guest_songs:
            lines.append("参与曲目（合唱 / 客串）：")
            lines.append("")
            lines.append("| 曲目 | 归属成员 | 日期 | 状态 |")
            lines.append("|---|---|---|---|")
            for s in guest_songs:
                singer_list = s.get("singers") or []
                owner = singer_list[0] if singer_list else ""
                lines.append(
                    f"| {s.get('title')} | {owner} | "
                    f"{s.get('releaseDate')} | {s.get('lyricsType')} |"
                )
            lines.append("")

    return "\n".join(lines) + "\n"


def diff_report(path, expected_text):
    """返回 None 表示一致，否则返回一句差异摘要。"""
    if not path.exists():
        return f"{path.relative_to(ROOT)}: 文件不存在"
    actual = path.read_text(encoding="utf-8")
    if actual == expected_text:
        return None
    return f"{path.relative_to(ROOT)}: 内容与当前数据不一致（需要重建）"


def main():
    check_only = "--check" in sys.argv

    members, songs = scan()

    if errors:
        print("扫描出错：")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    songs_payload = {
        "generatedBy": "tools/build_index.py",
        "count": len(songs),
        "songs": songs,
    }
    songs_json_text = json.dumps(songs_payload, ensure_ascii=False, indent=2) + "\n"
    members_md_text = build_member_md(members, songs)

    if check_only:
        problems = [
            d for d in (
                diff_report(SONGS_INDEX, songs_json_text),
                diff_report(MEMBERS_INDEX, members_md_text),
            ) if d
        ]
        if problems:
            print("索引与数据不同步：")
            for p in problems:
                print(f"  - {p}")
            print("\n请运行 python tools/build_index.py 并提交生成的索引文件。")
            sys.exit(1)
        print(f"索引已同步：{len(members)} 名成员，{len(songs)} 首曲目。")
        return

    # newline="\n"：避免 Windows 上把 \n 写成 CRLF，破坏仓库 LF 约定
    SONGS_INDEX.write_text(songs_json_text, encoding="utf-8", newline="\n")
    MEMBERS_INDEX.write_text(members_md_text, encoding="utf-8", newline="\n")
    print(f"已生成 {SONGS_INDEX.relative_to(ROOT)}（{len(songs)} 首）")
    print(f"已生成 {MEMBERS_INDEX.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
