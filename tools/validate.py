#!/usr/bin/env python3
"""
Conts-VSinger 数据校验脚本

校验层级：
  1. JSON Schema 校验（song.schema.json / member.schema.json，含 format 校验）
  2. id 与目录路径一致（成员 id == 目录名；曲目 id == 成员slug/曲目slug）
  3. 目录名正则（只允许中文、A-Z a-z 0-9）
  4. 全局 id 去重
  5. 占位/空值检查（source 为空、releaseDate=1970-01-01、作词作曲为空、Lyrics.txt 留“待填写”）
  6. Lyrics.txt 存在性与 lyricsType 一致性
  7. singer 校验：字符串或字符串数组；数组第 1 位必须是归属成员（= 曲目所在成员），
     其余为合唱 / 客串，重复成员报错，未登记的成员给警告
  8. duration：schema 里是可选项，缺失（含留空串）只给警告（不阻塞），
     有值则由 schema 校验格式。新建脚手架会写出空串占位，等同「未填」。

用法：
  python tools/validate.py            # 校验全仓库，警告不阻塞
  python tools/validate.py --strict   # 警告也视为错误（CI 使用）
"""

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    print("缺少依赖：pip install -r requirements.txt", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
MEMBERS_DIR = ROOT / "members"
SCHEMA_DIR = ROOT / "schema"

# 目录名允许的字符：中文、A-Z a-z 0-9（与 tools/new_song.py 保持一致）
FOLDER_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]+$")
ID_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]+/[\u4e00-\u9fffA-Za-z0-9]+$")

# 脚手架留下、必须在上线前替换掉的占位值
PLACEHOLDER_DATE = "1970-01-01"
PLACEHOLDER_MARKS = ("待填写", "TODO", "FIXME", "xxxxxxx")



class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def emit(self, strict):
        if self.warnings:
            print(f"\n警告 {len(self.warnings)} 条：")
            for w in self.warnings:
                print(f"  - {w}")

        if self.errors:
            print(f"\n错误 {len(self.errors)} 条：")
            for e in self.errors:
                print(f"  - {e}")
            print("\n校验失败。")
            sys.exit(1)

        if strict and self.warnings:
            print("\n--strict：警告视为错误，校验失败。")
            sys.exit(1)

        print(f"\n校验通过。警告 {len(self.warnings)} 条。")


report = Report()


def rel(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def singer_names(value):
    """singer 字段 → 名字列表。字符串与字符串数组都接受，顺序原样保留。"""
    if isinstance(value, str):
        raw = [value]
    elif isinstance(value, (list, tuple)):
        raw = [v for v in value if isinstance(v, str)]
    else:
        return []
    return [s.strip() for s in raw if s.strip()]


def scan_member_names():
    """已登记的成员名集合（目录名 + member.json 的 name），用于校验合唱 / 客串。"""
    names = set()
    if not MEMBERS_DIR.exists():
        return names
    for member_dir in sorted(p for p in MEMBERS_DIR.iterdir() if p.is_dir()):
        names.add(member_dir.name)
        member_json = member_dir / "member.json"
        if not member_json.exists():
            continue
        try:
            data = json.loads(member_json.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        name = data.get("name")
        if isinstance(name, str) and name.strip():
            names.add(name.strip())
    return names


def load_json(path):
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        report.err(f"{rel(path)}: JSON 解析失败 — {e}")
    except OSError as e:
        report.err(f"{rel(path)}: 读取失败 — {e}")
    return None


def load_schema(name):
    path = SCHEMA_DIR / name
    if not path.exists():
        report.err(f"缺少 schema 文件：{rel(path)}")
        return None
    schema = load_json(path)
    if schema is None:
        return None
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as e:
        report.err(f"{rel(path)}: Schema 本身非法 - {e}")
        return None
    # FormatChecker 必须显式传入，否则 format: "uri" 之类完全不生效
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate_against(validator, data, path, label):
    if validator is None:
        return
    for e in sorted(validator.iter_errors(data), key=lambda x: list(x.absolute_path)):
        loc = "/".join(str(p) for p in e.absolute_path) or "(根)"
        report.err(f"{rel(path)} [{label}] 字段 {loc}: {e.message}")


def check_url(value, where, required=True):
    """jsonschema 的 format: uri 实际上什么都不拦，这里自己卡一遍。"""
    value = (value or "").strip()
    if not value:
        if required:
            report.err(f"{where}: 链接为空")
        return
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        report.err(f"{where}: {value!r} 不是完整的 http(s) 链接")


def check_placeholder_fields(data, path):
    """拦掉 schema 语法合法、但内容还是占位的条目。"""
    date = data.get("releaseDate")
    if date == PLACEHOLDER_DATE:
        report.err(
            f"{rel(path)}: releaseDate 仍是脚手架占位 {PLACEHOLDER_DATE}，请填真实发布日期"
        )

    source = (data.get("source") or "").strip()
    if not source:
        report.err(f"{rel(path)}: source 为空，必须填写信息来源链接")
    else:
        check_url(source, f"{rel(path)}: source")

    producers = data.get("producers") or {}
    for key, label in (("lyricist", "作词"), ("composer", "作曲")):
        values = producers.get(key) or []
        if not any(str(v).strip() for v in values):
            report.err(f"{rel(path)}: producers.{key}（{label}）为空，至少填一位作者")


def schema_view(data):
    """送进 JSON Schema 之前的视图：把「留空的 duration」当成「没有 duration」。

    脚手架和 GUI 现在都会写出 "duration": ""（保留键，表单才有输入框），
    但空串不满足 schema 的 pattern。若直接送校验，新曲目会同时收到
    「格式不符」和「缺 duration」两条提示，反而说不清要先做哪一步。
    这里只摘掉空的 duration，格式错误仍由 schema 负责，缺失由 check_duration 负责。
    """
    if not isinstance(data, dict):
        return data
    value = data.get("duration")
    if isinstance(value, str) and not value.strip():
        data = dict(data)
        data.pop("duration")
    return data


def check_duration(data, path):
    """duration 一致性检查。

    schema 里 duration 是可选的（不在 required 里），所以「没填」不阻塞；
    但历史上正是因为没有提示，后来的曲目一个个都把时长漏了，这里补一条警告。
    格式错（如 3:6、3分56秒）由 song.schema.json 的 pattern 报错，不在此重复报。
    """
    value = data.get("duration")
    if value is None or (isinstance(value, str) and not value.strip()):
        report.warn(
            f"{rel(path)}: 缺 duration，建议补上曲目时长（m:ss 或 h:mm:ss）"
        )
        return
    if isinstance(value, str) and value != value.strip():
        report.err(f"{rel(path)}: duration={value!r} 首尾有多余空白")


def check_lyrics(song_dir, data):
    """Lyrics.txt 存在性、与 lyricsType 的一致性、占位残留。"""
    lyrics_file = data.get("lyricsFile") or "Lyrics.txt"
    lyrics_path = song_dir / lyrics_file
    ltype = data.get("lyricsType")

    if ltype == "none":
        if lyrics_path.exists() and lyrics_path.stat().st_size > 0:
            report.warn(f"{rel(lyrics_path)}: lyricsType=none 但文件非空")
        return

    if not lyrics_path.exists():
        report.err(f"{rel(song_dir)}: lyricsType={ltype} 但缺少 {lyrics_file}")
        return

    text = lyrics_path.read_text(encoding="utf-8", errors="replace").strip()

    for mark in PLACEHOLDER_MARKS:
        if mark in text:
            report.warn(f"{rel(lyrics_path)}: 仍含占位标记 {mark!r}，请替换为真实内容")
            break

    if ltype == "external":
        if not text:
            report.err(f"{rel(lyrics_path)}: external 但内容为空，必须写来源链接")
        elif "http" not in text:
            report.err(f"{rel(lyrics_path)}: external 但未包含来源链接")
    elif ltype in ("full", "partial"):
        if not text:
            report.err(f"{rel(lyrics_path)}: lyricsType={ltype} 但歌词为空")
        if ltype == "full" and data.get("copyright") == "all-rights-reserved":
            report.warn(
                f"{rel(song_dir)}: lyricsType=full 但 copyright=all-rights-reserved，"
                "请确认已获授权并在 PR 中附证明"
            )


def main():
    strict = "--strict" in sys.argv

    member_validator = load_schema("member.schema.json")
    song_validator = load_schema("song.schema.json")

    if not MEMBERS_DIR.exists():
        report.err("缺少 members/ 目录")
        report.emit(strict)
        return

    seen_member_ids = {}
    seen_song_ids = {}
    known_members = scan_member_names()

    for member_dir in sorted(p for p in MEMBERS_DIR.iterdir() if p.is_dir()):
        slug = member_dir.name

        if not FOLDER_RE.match(slug):
            report.err(f"members/{slug}: 成员目录名含非法字符（只允许中文、A-Z a-z 0-9）")

        member_json = member_dir / "member.json"
        member_data = {}
        if not member_json.exists():
            report.err(f"members/{slug}: 缺少 member.json")
        else:
            member_data = load_json(member_json) or {}
            if member_data:
                validate_against(member_validator, member_data, member_json, "member")
                mid = member_data.get("id")
                if mid != slug:
                    report.err(f"{rel(member_json)}: id={mid!r} 与目录名 {slug!r} 不一致")
                if mid in seen_member_ids:
                    report.err(
                        f"{rel(member_json)}: 成员 id {mid!r} 重复，"
                        f"已出现于 {seen_member_ids[mid]}"
                    )
                else:
                    seen_member_ids[mid] = rel(member_json)

                for key in ("official", "bilibili"):
                    if key in (member_data.get("links") or {}):
                        check_url(
                            member_data["links"][key],
                            f"{rel(member_json)}: links.{key}",
                            required=False,
                        )

        songs_dir = member_dir / "songs"
        if not songs_dir.exists():
            report.warn(f"members/{slug}: 缺少 songs/ 目录")
            continue

        for song_dir in sorted(p for p in songs_dir.iterdir() if p.is_dir()):
            song_slug = song_dir.name

            if not FOLDER_RE.match(song_slug):
                report.err(f"members/{slug}/songs/{song_slug}: 曲目目录名含非法字符（只允许中文、A-Z a-z 0-9）")

            contents = song_dir / "Contents.json"
            if not contents.exists():
                report.err(f"members/{slug}/songs/{song_slug}: 缺少 Contents.json")
                continue

            sdata = load_json(contents)
            if sdata is None:
                continue

            validate_against(song_validator, schema_view(sdata), contents, "song")
            check_placeholder_fields(sdata, contents)
            check_duration(sdata, contents)

            expected_id = f"{slug}/{song_slug}"
            sid = sdata.get("id")
            if sid != expected_id:
                report.err(f"{rel(contents)}: id={sid!r} 与路径 {expected_id!r} 不一致")
            if sid and not ID_RE.match(sid):
                report.err(f"{rel(contents)}: id={sid!r} 不符合「成员名/曲目名」格式")

            if sid in seen_song_ids:
                report.err(
                    f"{rel(contents)}: 曲目 id {sid!r} 重复，已出现于 {seen_song_ids[sid]}"
                )
            else:
                seen_song_ids[sid] = rel(contents)

            mname = member_data.get("name")
            raw_singer = sdata.get("singer")
            singers = singer_names(raw_singer)

            if isinstance(raw_singer, list):
                if len(raw_singer) == 1:
                    report.warn(
                        f"{rel(contents)}: singer 是只有 1 个元素的数组，"
                        "单歌手请直接写字符串"
                    )
                if len(set(singers)) != len(singers):
                    report.err(f"{rel(contents)}: singer 数组里有重复成员")

            if not singers:
                report.err(f"{rel(contents)}: singer 为空，至少填写一位歌手")
            else:
                owner_ok = {x for x in (mname, slug) if x}
                if owner_ok and singers[0] not in owner_ok:
                    report.err(
                        f"{rel(contents)}: singer 第 1 位 {singers[0]!r} 不是归属成员，"
                        f"应为 {mname or slug!r}（合唱 / 客串成员放在其后）"
                    )
                for guest in singers[1:]:
                    if guest not in known_members:
                        report.warn(
                            f"{rel(contents)}: 合唱 / 客串成员 {guest!r} 尚未在 members/ 中登记"
                        )

            check_lyrics(song_dir, sdata)

    report.emit(strict)


if __name__ == "__main__":
    main()
