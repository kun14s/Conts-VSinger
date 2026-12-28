#!/usr/bin/env python3
"""
Conts-VSinger GUI 曲目/成员管理器

用法：
    python songs.py
    python songs.py --repo /path/to/Conts-VSinger

多歌手（合唱 / 客串）：
    曲目的演唱者由 Contents.json 的 singer 字段表达：
      - 单人：字符串             "singer": "洛天依"
      - 多人：字符串数组         "singer": ["洛天依", "乐正绫"]
    数组第 1 位是「归属成员」，决定曲目目录放在 members/<归属成员>/songs/ 下；
    其余为合唱 / 客串，顺序即演唱顺序。
    GUI 中的对应操作：
      - 元数据表单里 singer 是「一行一位歌手」的文本框，可直接增删歌手；
      - 新建曲目对话框先选归属成员（主唱），再在「合唱 / 客串成员」框里 Ctrl 多选；
      - 左侧树里，合唱曲目在归属成员下标注「（+乐正绫）」，
        同时在客串成员的「参演 · 合唱 / 客串」分组里出现一次；
      - 保存时校验第 1 位歌手必须等于曲目所在成员目录名（改归属成员需另建目录）。

producers（制作人员）：
    元数据表单里不再是一个 JSON 大框，而是每个子字段一行「英文键 / 中文名」+ 独立文本框：
    lyricist / 作词、composer / 作曲、arranger / 编曲、tuner / 调教、
    mixer / 混音、illustrator / 曲绘、pv / PV 制作；框内一行一位作者，可留空。

字段标签：
    元数据表单所有字段统一写成「英文键 / 中文名」（如 releaseDate / 发布日期、
    lyricsType / 歌词收录），中文名来自 SONG_FIELD_LABELS / MEMBER_FIELD_LABELS；
    映射表里没有的键只显示英文键，不会因为缺中文名而隐藏字段。
"""

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox

DEFAULT_SONG_TEMPLATE = {
    "schemaVersion": "1.0",
    "id": "",
    "title": "",
    "titleAlt": [],
    "singer": "",
    "releaseDate": "",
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
    # duration 与 schema 顺序一致，放在 language 之后。
    # 默认留空串（不是省略键）：这样元数据表单里一定会出现「时长」输入框，
    # 也不会再出现「新建的曲目根本没有这个键、表单无从填写」的情况。
    "duration": "",
    "links": {},
    "lyricsFile": "Lyrics.txt",
    "lyricsType": "external",
    "copyright": "all-rights-reserved",
    "source": "",
    "notes": "",
}

DEFAULT_MEMBER_TEMPLATE = {
    "id": "",
    "name": "",
    "nameEn": "",
    "aliases": [],
    "engine": "",
    "language": "zh-CN",
    "debut": "",
    "links": {},
}

SONG_ENUMS = {
    "lyricsType": ["full", "partial", "none", "external"],
    "copyright": ["all-rights-reserved", "cc-by", "public-domain", "authorized"],
}

# producers 子字段：英文键 → 中文名。字典顺序即表单里的展示顺序（与 schema 一致）。
# 元数据表单里 producers 不再是一个 JSON 大框，而是每个子字段一个文本框，
# 标签写成「英文键 / 中文名」，如 tuner / 调教。
PRODUCER_LABELS = {
    "lyricist": "作词",
    "composer": "作曲",
    "arranger": "编曲",
    "tuner": "调教",
    "mixer": "混音",
    "illustrator": "曲绘",
    "pv": "PV 制作",
}

# 元数据表单里所有字段标签统一写成「英文键 / 中文名」，如 tuner / 调教。
# 曲目与成员分开维护：language、name 这类键在两边含义不同（歌词语言 vs 主语言）。
SONG_FIELD_LABELS = {
    "schemaVersion": "架构版本",
    "id": "标识",
    "title": "标题",
    "titleAlt": "别名",
    "singer": "演唱",
    "releaseDate": "发布日期",
    "producers": "制作人员",
    "tags": "标签",
    "language": "语言",
    "duration": "时长",
    "links": "链接",
    "lyricsFile": "歌词文件名",
    "lyricsType": "歌词收录",
    "copyright": "版权",
    "source": "信息来源",
    "notes": "备注",
}

MEMBER_FIELD_LABELS = {
    "id": "标识",
    "name": "中文名",
    "nameEn": "英文名",
    "aliases": "别名",
    "engine": "声库引擎",
    "language": "主语言",
    "debut": "出道日期",
    "links": "链接",
}

# 标签列宽度（字符单位）：外层要放得下「schemaVersion / 架构版本」，producers 内层放得下「illustrator / 曲绘」
FIELD_LABEL_WIDTH = 26
PRODUCER_LABEL_WIDTH = 20

ID_PATTERN = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]+$")
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
# duration：m:ss 或 h:mm:ss，与 schema/song.schema.json 的 pattern 一致
DURATION_PATTERN = re.compile(r"^[0-9]{1,2}:[0-9]{2}(:[0-9]{2})?$")

# 历史曲目的 Contents.json 可能整键缺失（老模板不写 duration）。
# 这些键即使 JSON 里没有，也要在元数据表单里补一个空输入框，
# 否则「文件缺键 → 表单没有输入框 → 只能改原始 JSON」，缺失会被一路继承下去。
AUTO_FILL_KEYS = ("duration",)

# 歌手名之间的分隔符：顿号为主，兼容逗号、斜杠、& 等顺手写法
SINGER_SPLIT_PATTERN = re.compile(r"[、,，/&＋+]")

# 兜底模板：仅当拿不到 tools/new_song.py 的 lyrics_placeholder 时使用，
# 内容必须与 tools/new_song.py 中的标准模板逐字一致。
FALLBACK_LYRICS_PLACEHOLDER = (
    "[ti:{title}]\n"
    "[ar:{singer}]\n"
    "[lyrics:external]\n\n"
    "本曲歌词未获收录授权，请前往原始发布页查看：\n"
    "（待填写来源链接）\n"
)


def split_singers(text) -> list:
    """把各种歌手写法拆成名字列表：保留顺序、去空、去重。"""
    if text is None:
        return []
    raw = []
    if isinstance(text, str):
        raw = [text]
    elif isinstance(text, (list, tuple)):
        raw = [str(it) for it in text]
    else:
        raw = [str(text)]

    names = []
    for item in raw:
        for name in SINGER_SPLIT_PATTERN.split(item):
            name = name.strip()
            if name and name not in names:
                names.append(name)
    return names


def join_singers(singers) -> str:
    """歌手列表 → 展示 / 歌词标签用的顿号串。"""
    return "、".join(singers)


def singers_to_field(singers):
    """歌手列表 → Contents.json 里 singer 的取值：单人写字符串，多人写数组。"""
    names = split_singers(singers)
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return names


def load_new_song_module(repo_root: Path):
    """按文件路径加载 tools/new_song.py（不是包，用 importlib 直接取）。"""
    path = Path(repo_root) / "tools" / "new_song.py"
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("conts_vsinger_new_song", path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def build_lyrics_placeholder(repo_root: Path, title: str, singer) -> str:
    """新建曲目时的 external 占位 Lyrics.txt：复用 tools/new_song.py 的标准模板。

    singer 可以是单个名字，也可以是名字列表（多歌手时 [ar:] 写成「洛天依、乐正绫」）。
    """
    singers = split_singers(singer)
    singer_text = join_singers(singers)
    module = load_new_song_module(repo_root)
    builder = getattr(module, "lyrics_placeholder", None)
    if callable(builder):
        for arg in (singers, singer_text):
            try:
                return builder(title, arg)
            except Exception:
                continue
    return FALLBACK_LYRICS_PLACEHOLDER.format(title=title, singer=singer_text)


def safe_name(name: str) -> str:
    name = name.strip()
    for ch in '/\\:*?"<>|':
        name = name.replace(ch, "_")
    name = name.replace("..", "_")
    return name or "untitled"


def dump_list(items) -> str:
    lines = []
    for it in items or []:
        if isinstance(it, str):
            lines.append(it)
        else:
            lines.append(json.dumps(it, ensure_ascii=False))
    return "\n".join(lines)


def parse_list(text: str):
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            items.append(line)
    return items


def load_schema_fields(repo_root: Path, kind: str) -> dict:
    """kind: 'song' 或 'member'"""
    schema_dir = repo_root / "schema"
    if not schema_dir.is_dir():
        return {}

    candidates = []
    if kind == "song":
        candidates = [schema_dir / "song.schema.json"]
    elif kind == "member":
        candidates = [schema_dir / "member.schema.json"]
    candidates += sorted(schema_dir.glob(f"*{kind}*.json"))

    seen = set()
    for p in candidates:
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        props = data.get("properties")
        if isinstance(props, dict) and props:
            fields = {}
            for k, v in props.items():
                if not isinstance(v, dict):
                    continue
                fields[k] = {
                    "type": v.get("type", "string"),
                    "enum": v.get("enum"),
                    "default": v.get("default"),
                }
            return fields
    return {}


class Field:
    def __init__(self, parent, key, value, info=None):
        self.key = key
        self.info = info or {}
        self.choices = self.info.get("enum") or SONG_ENUMS.get(key)
        self.kind = self._kind(value)

        # singer 字段走专用编辑器：一行一位歌手，顺序有意义（第 1 位 = 归属成员）
        if key == "singer" and not self.choices:
            self.kind = "singers"

        self.var = None
        self.widget = None

        # producers 走专用编辑器：每个子字段一行「英文键 / 中文名」+ 独立文本框
        if key == "producers" and not self.choices and isinstance(value, dict):
            self.kind = "producers"
            self.sub_fields = {}
            self._build_producers(parent, value, self._cn_label())
            return

        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(
            row, text=self._label_text(), width=FIELD_LABEL_WIDTH, anchor="w"
        ).pack(side=tk.LEFT, anchor="n")
        body = ttk.Frame(row)
        body.pack(side=tk.LEFT, fill=tk.X, expand=True)

        if self.kind == "singers":
            self.widget = tk.Text(body, height=3, wrap="none")
            self.widget.pack(fill=tk.X, expand=True)
            self.widget.insert("1.0", dump_list(split_singers(value)))
            ttk.Label(
                body,
                text=(
                    "一行一位歌手，顺序即演唱顺序。第 1 位是归属成员（必须等于曲目所在"
                    "成员目录名），其后为合唱 / 客串；只有 1 位时自动写成字符串。"
                ),
                foreground="#666",
                wraplength=560,
                justify="left",
            ).pack(anchor="w", pady=(1, 2))
        elif self.kind == "bool":
            self.var = tk.BooleanVar(value=bool(value))
            ttk.Checkbutton(body, variable=self.var).pack(anchor="w")
        elif self.kind == "choice":
            self.var = tk.StringVar(value="" if value is None else str(value))
            ttk.Combobox(
                body, textvariable=self.var, values=self.choices or []
            ).pack(fill=tk.X)
        elif self.kind == "list":
            self.widget = tk.Text(body, height=3, wrap="none")
            self.widget.pack(fill=tk.X, expand=True)
            self.widget.insert("1.0", dump_list(value if isinstance(value, list) else []))
        elif self.kind == "json":
            self.widget = tk.Text(body, height=6, wrap="none")
            self.widget.pack(fill=tk.X, expand=True)
            self.widget.insert("1.0", json.dumps(value, ensure_ascii=False, indent=2))
        elif self.kind == "multiline":
            self.widget = tk.Text(body, height=4, wrap="word")
            self.widget.pack(fill=tk.X, expand=True)
            self.widget.insert("1.0", "" if value is None else str(value))
        elif self.kind == "number":
            self.var = tk.StringVar(value="" if value is None else str(value))
            ttk.Entry(body, textvariable=self.var).pack(fill=tk.X)
        else:
            self.var = tk.StringVar(value="" if value is None else str(value))
            ttk.Entry(body, textvariable=self.var).pack(fill=tk.X)

    def _kind(self, value):
        t = self.info.get("type")
        if self.choices:
            return "choice"
        if t == "boolean":
            return "bool"
        if t == "array":
            return "list"
        if t in ("integer", "number"):
            return "number"
        if t == "object":
            return "json"
        if isinstance(value, bool):
            return "bool"
        if isinstance(value, list):
            return "list"
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return "number"
        if isinstance(value, dict):
            return "json"
        if isinstance(value, str) and ("\n" in value or len(value) > 80):
            return "multiline"
        return "entry"

    def _cn_label(self):
        """字段的中文名；未知键返回空串。"""
        return self.info.get("label") or ""

    def _label_text(self):
        """标签文案：有中文名就写「英文键 / 中文名」，否则退回英文键本身。"""
        cn = self._cn_label()
        return f"{self.key} / {cn}" if cn else self.key

    def _build_producers(self, parent, value, cn_label=""):
        """producers → 每个子字段一行：`英文键 / 中文名` + 独立文本框（一行一位作者）。"""
        section = ttk.Frame(parent)
        section.pack(fill=tk.X, pady=(6, 2))

        ttk.Label(
            section, text=f"producers / {cn_label}" if cn_label else "producers / 制作人员"
        ).pack(anchor="w")

        # 已知子字段按 PRODUCER_LABELS 顺序排；数据里多出来的键也照样列出来，避免丢字段
        keys = list(PRODUCER_LABELS)
        for extra in value:
            if extra not in keys:
                keys.append(extra)

        self.sub_fields = {}
        for k in keys:
            items = value.get(k)
            if not isinstance(items, list):
                items = [] if items in (None, "") else [str(items)]

            row = ttk.Frame(section)
            row.pack(fill=tk.X, pady=1, padx=(10, 0))
            ttk.Label(
                row,
                text=f"{k} / {PRODUCER_LABELS.get(k, k)}",
                width=PRODUCER_LABEL_WIDTH,
                anchor="w",
            ).pack(side=tk.LEFT, anchor="n")

            widget = tk.Text(row, height=2, wrap="none")
            widget.pack(side=tk.LEFT, fill=tk.X, expand=True)
            widget.insert("1.0", dump_list(items))
            self.sub_fields[k] = widget

        ttk.Label(
            section,
            text="一行一位，可留空；lyricist（作词）与 composer（作曲）至少要各有一位。",
            foreground="#666",
        ).pack(anchor="w", padx=(10, 0), pady=(2, 0))

    def get(self):
        if self.kind == "producers":
            return {
                k: parse_list(w.get("1.0", "end-1c"))
                for k, w in self.sub_fields.items()
            }
        if self.kind == "singers":
            return singers_to_field(
                split_singers(self.widget.get("1.0", "end-1c").splitlines())
            )
        if self.kind == "bool":
            return bool(self.var.get())
        if self.kind in ("choice", "entry"):
            return self.var.get()
        if self.kind == "number":
            s = self.var.get().strip()
            if not s:
                return None
            try:
                return int(s)
            except ValueError:
                try:
                    return float(s)
                except ValueError:
                    return s
        if self.kind == "list":
            return parse_list(self.widget.get("1.0", "end-1c"))
        if self.kind == "json":
            txt = self.widget.get("1.0", "end-1c").strip()
            if not txt:
                return {}
            try:
                return json.loads(txt)
            except json.JSONDecodeError as e:
                raise ValueError(f"{self.key}: JSON 解析失败 - {e}")
        if self.kind == "multiline":
            return self.widget.get("1.0", "end-1c")
        return None


class NewSongDialog(tk.Toplevel):
    def __init__(self, parent, members):
        super().__init__(parent)
        self.title("新建曲目")
        self.resizable(False, False)
        self.result = None

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="归属成员(主唱):").grid(row=0, column=0, sticky="w", pady=4)
        self.member_var = tk.StringVar()
        ttk.Combobox(
            frm, textvariable=self.member_var, values=members, width=30, state="readonly"
        ).grid(row=0, column=1, pady=4)
        if members:
            self.member_var.set(members[0])

        ttk.Label(frm, text="合唱 / 客串成员:").grid(
            row=1, column=0, sticky="nw", pady=4
        )
        guest_box = ttk.Frame(frm)
        guest_box.grid(row=1, column=1, sticky="we", pady=4)
        self.guest_list = tk.Listbox(
            guest_box, selectmode=tk.EXTENDED, height=min(6, max(3, len(members))), width=28
        )
        self.guest_list.pack(side=tk.LEFT, fill=tk.X, expand=True)
        guest_scroll = ttk.Scrollbar(
            guest_box, orient="vertical", command=self.guest_list.yview
        )
        guest_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.guest_list.config(yscrollcommand=guest_scroll.set)
        for m in members:
            self.guest_list.insert(tk.END, m)
        ttk.Label(frm, text="按住 Ctrl 可多选，也可不选", foreground="#666").grid(
            row=2, column=1, sticky="w"
        )

        ttk.Label(frm, text="曲目目录名:").grid(row=3, column=0, sticky="w", pady=4)
        self.dir_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.dir_var, width=32).grid(row=3, column=1, pady=4)

        ttk.Label(frm, text="标题(可选):").grid(row=4, column=0, sticky="w", pady=4)
        self.title_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.title_var, width=32).grid(row=4, column=1, pady=4)

        ttk.Label(frm, text="时长(可选):").grid(row=5, column=0, sticky="w", pady=4)
        self.duration_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.duration_var, width=32).grid(row=5, column=1, pady=4)
        ttk.Label(frm, text="m:ss 或 h:mm:ss，如 3:20", foreground="#666").grid(
            row=6, column=1, sticky="w"
        )

        btns = ttk.Frame(frm)
        btns.grid(row=7, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(btns, text="确定", command=self.ok).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="取消", command=self.cancel).pack(side=tk.LEFT, padx=4)

        self.title_var.trace_add("write", self._sync_dir)
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.cancel())
        self.grab_set()

    def _sync_dir(self, *a):
        if not self.dir_var.get().strip():
            t = self.title_var.get().strip()
            if t:
                self.dir_var.set(safe_name(t))

    def ok(self):
        member = self.member_var.get().strip()
        dirname = self.dir_var.get().strip()
        title = self.title_var.get().strip()
        duration = self.duration_var.get().strip()
        guests = [self.guest_list.get(i) for i in self.guest_list.curselection()]
        guests = [g for g in guests if g != member]
        if not member or not dirname:
            messagebox.showerror("新建曲目", "成员名和曲目目录名不能为空", parent=self)
            return
        if not ID_PATTERN.match(dirname):
            messagebox.showerror(
                "新建曲目",
                "曲目目录名只能包含中文、字母和数字，不能有空格或特殊符号。",
                parent=self,
            )
            return
        if duration and not DURATION_PATTERN.match(duration):
            messagebox.showerror(
                "新建曲目",
                "时长格式应为 m:ss 或 h:mm:ss，如 3:20、1:02:33。",
                parent=self,
            )
            return
        self.result = (member, dirname, title, guests, duration)
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()


class NewMemberDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("新建成员")
        self.resizable(False, False)
        self.result = None

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)

        self.id_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.name_en_var = tk.StringVar()
        self.engine_var = tk.StringVar()
        self.lang_var = tk.StringVar(value="zh-CN")
        self.debut_var = tk.StringVar()

        rows = [
            ("成员 ID（目录名）:", self.id_var, ""),
            ("中文名:", self.name_var, ""),
            ("英文名:", self.name_en_var, ""),
            ("引擎:", self.engine_var, "如 VOCALOID 3/4、ACE、Synthesizer V"),
            ("语言:", self.lang_var, "默认 zh-CN"),
            ("出道日期:", self.debut_var, "YYYY-MM-DD，可空"),
        ]
        for i, (label, var, hint) in enumerate(rows):
            ttk.Label(frm, text=label).grid(row=i, column=0, sticky="w", pady=4)
            ttk.Entry(frm, textvariable=var, width=32).grid(row=i, column=1, pady=4)
            if hint:
                ttk.Label(frm, text=hint, foreground="#666").grid(
                    row=i, column=2, sticky="w", padx=(6, 0)
                )

        btns = ttk.Frame(frm)
        btns.grid(row=len(rows), column=0, columnspan=3, pady=(10, 0))
        ttk.Button(btns, text="确定", command=self.ok).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="取消", command=self.cancel).pack(side=tk.LEFT, padx=4)

        self.id_var.trace_add("write", self._sync_name)
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.cancel())
        self.grab_set()

    def _sync_name(self, *a):
        if not self.name_var.get().strip():
            self.name_var.set(self.id_var.get().strip())

    def ok(self):
        mid = self.id_var.get().strip()
        name = self.name_var.get().strip()
        name_en = self.name_en_var.get().strip()
        engine = self.engine_var.get().strip()
        language = self.lang_var.get().strip() or "zh-CN"
        debut = self.debut_var.get().strip()

        if not mid or not name or not name_en or not engine:
            messagebox.showerror(
                "新建成员",
                "ID、中文名、英文名、引擎不能为空。",
                parent=self,
            )
            return
        if not ID_PATTERN.match(mid):
            messagebox.showerror(
                "新建成员",
                "成员 ID 只能包含中文、字母和数字。",
                parent=self,
            )
            return
        if debut and not DATE_PATTERN.match(debut):
            messagebox.showerror(
                "新建成员", "出道日期格式应为 YYYY-MM-DD。", parent=self
            )
            return

        self.result = {
            "id": mid,
            "name": name,
            "nameEn": name_en,
            "aliases": [],
            "engine": engine,
            "language": language,
            "debut": debut,
            "links": {},
        }
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()


class ManagerApp(tk.Tk):
    def __init__(self, repo_root: Path):
        super().__init__()
        self.repo_root = Path(repo_root)
        self.title("Conts-VSinger 曲目/成员管理器")
        self.geometry("1200x780")

        self.mode = None  # "song" | "member"
        self.current_song_dir = None
        self.current_member_dir = None
        self.fields = []
        self._nodes = {}

        self.song_schema = load_schema_fields(self.repo_root, "song")
        self.member_schema = load_schema_fields(self.repo_root, "member")

        self._build_ui()
        self.refresh_list()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill=tk.X, padx=8, pady=6)

        ttk.Button(top, text="刷新", command=self.refresh_list).pack(side=tk.LEFT)
        ttk.Button(top, text="新建曲目", command=self.new_song).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="新建成员", command=self.new_member).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="删除", command=self.delete_current).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="保存", command=self.save_current).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="校验", command=self.run_validate).pack(side=tk.LEFT, padx=(4, 0))

        ttk.Label(top, text="搜索:").pack(side=tk.LEFT, padx=(16, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.refresh_list())
        ttk.Entry(top, textvariable=self.search_var, width=24).pack(side=tk.LEFT)

        body = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))

        left = ttk.Frame(body)
        body.add(left, weight=1)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        right = ttk.Frame(body)
        body.add(right, weight=2)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.meta_tab = ttk.Frame(self.notebook)
        self.lyrics_tab = ttk.Frame(self.notebook)
        self.raw_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.meta_tab, text="元数据")
        self.notebook.add(self.lyrics_tab, text="歌词")
        self.notebook.add(self.raw_tab, text="原始 JSON")

        self.meta_canvas = tk.Canvas(self.meta_tab, highlightthickness=0)
        self.meta_scroll = ttk.Scrollbar(
            self.meta_tab, orient="vertical", command=self.meta_canvas.yview
        )
        self.meta_inner = ttk.Frame(self.meta_canvas)
        self.meta_inner.bind(
            "<Configure>",
            lambda e: self.meta_canvas.configure(scrollregion=self.meta_canvas.bbox("all")),
        )
        self.meta_window = self.meta_canvas.create_window(
            (0, 0), window=self.meta_inner, anchor="nw"
        )
        self.meta_canvas.bind(
            "<Configure>",
            lambda e: self.meta_canvas.itemconfig(self.meta_window, width=e.width),
        )
        self.meta_canvas.configure(yscrollcommand=self.meta_scroll.set)
        self.meta_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.meta_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.lyrics_text = tk.Text(self.lyrics_tab, wrap="word")
        self.lyrics_text.pack(fill=tk.BOTH, expand=True)

        raw_frame = ttk.Frame(self.raw_tab)
        raw_frame.pack(fill=tk.BOTH, expand=True)
        self.raw_text = tk.Text(raw_frame, wrap="none")
        self.raw_text.pack(fill=tk.BOTH, expand=True)
        bar = ttk.Frame(raw_frame)
        bar.pack(fill=tk.X)
        ttk.Button(
            bar, text="应用原始 JSON 到表单", command=self.apply_raw
        ).pack(side=tk.RIGHT, padx=4, pady=4)

        self.status = tk.StringVar(value="就绪")
        ttk.Label(self, textvariable=self.status, anchor="w").pack(
            fill=tk.X, padx=8, pady=(0, 4)
        )

    # ---------------- 扫描 ----------------

    def members_root(self) -> Path:
        return self.repo_root / "members"

    def existing_members(self):
        root = self.members_root()
        if not root.is_dir():
            return []
        return [
            d.name
            for d in sorted(root.iterdir())
            if d.is_dir() and not d.name.startswith(".")
        ]

    def known_member_names(self) -> set:
        """已登记的成员标识：目录名 + member.json 的 name，用于校验合唱 / 客串。"""
        names = set()
        root = self.members_root()
        if not root.is_dir():
            return names
        for d in sorted(root.iterdir()):
            if not d.is_dir() or d.name.startswith("."):
                continue
            names.add(d.name)
            mj = d / "member.json"
            if mj.is_file():
                try:
                    data = json.loads(mj.read_text(encoding="utf-8"))
                except Exception:
                    continue
                n = data.get("name")
                if isinstance(n, str) and n.strip():
                    names.add(n.strip())
        return names

    def collect_songs(self):
        """扫描全仓库曲目：[{member, path, title, singers}]，singers 已拆成列表。"""
        rows = []
        root = self.members_root()
        if not root.is_dir():
            return rows
        for member_dir in sorted(root.iterdir()):
            if not member_dir.is_dir() or member_dir.name.startswith("."):
                continue
            songs_dir = member_dir / "songs"
            if not songs_dir.is_dir():
                continue
            for sd in sorted(songs_dir.iterdir()):
                if not (sd.is_dir() and (sd / "Contents.json").is_file()):
                    continue
                title, singers = "", []
                try:
                    data = json.loads((sd / "Contents.json").read_text(encoding="utf-8"))
                    title = str(data.get("title", "") or "")
                    singers = split_singers(data.get("singer"))
                except Exception:
                    pass
                rows.append(
                    {
                        "member": member_dir.name,
                        "path": sd,
                        "title": title,
                        "singers": singers,
                    }
                )
        return rows

    @staticmethod
    def song_label(row) -> str:
        """树上的曲目标签：多歌手时标出合唱 / 客串。"""
        singers = row["singers"]
        if len(singers) > 1:
            return f"{row['path'].name}（+{join_singers(singers[1:])}）"
        return row["path"].name

    def refresh_list(self):
        query = self.search_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self._nodes = {}

        root = self.members_root()
        if not root.is_dir():
            self.status.set("未找到 members/ 目录")
            return

        all_songs = self.collect_songs()
        total_songs = 0

        for member_dir in sorted(root.iterdir()):
            if not member_dir.is_dir() or member_dir.name.startswith("."):
                continue
            name = member_dir.name
            member_hit = bool(query) and query in name.lower()

            def hit(row, member_hit=member_hit, name=name):
                if not query or member_hit:
                    return True
                if query in row["path"].name.lower():
                    return True
                if query in row["title"].lower():
                    return True
                return any(query in s.lower() for s in row["singers"])

            owned = [r for r in all_songs if r["member"] == name and hit(r)]
            guest = [
                r
                for r in all_songs
                if r["member"] != name and name in r["singers"] and hit(r)
            ]

            # 无搜索词时总是显示成员节点（方便补录 member.json）；
            # 有搜索词时，成员名本身命中就保留，否则主唱 / 参演都没命中的隐藏
            if query and not member_hit and not owned and not guest:
                continue

            parent = self.tree.insert("", "end", text=name, open=True)
            self._nodes[parent] = ("member", member_dir)

            for row in owned:
                node = self.tree.insert(parent, "end", text=self.song_label(row))
                self._nodes[node] = ("song", row["path"])
                total_songs += 1

            if guest:
                group = self.tree.insert(
                    parent, "end", text=f"参演 · 合唱 / 客串（{len(guest)}）"
                )
                self._nodes[group] = ("group", None)
                for row in guest:
                    text = f"{row['member']}／{self.song_label(row)}"
                    node = self.tree.insert(group, "end", text=text)
                    self._nodes[node] = ("song", row["path"])

        self.status.set(f"{total_songs} 首曲目")

    # ---------------- 选择与加载 ----------------

    def on_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        item = self._nodes.get(sel[0])
        if not item:
            return
        kind, path = item
        if kind == "group" or path is None:
            return
        if kind == "member":
            self.load_member(path)
        else:
            self.load_song(path)

    def clear_fields(self):
        for w in self.meta_inner.winfo_children():
            w.destroy()
        self.fields = []

    def render_meta(self, data, schema_fields, labels=None):
        self.clear_fields()
        if not isinstance(data, dict):
            ttk.Label(self.meta_inner, text="JSON 顶层不是对象").pack(padx=8, pady=8)
            return

        def info_of(key):
            info = dict(schema_fields.get(key) or {})
            if labels and key in labels:
                info["label"] = labels[key]
            return info

        for key, value in data.items():
            self.fields.append(Field(self.meta_inner, key, value, info_of(key)))
        # 文件名里没有、但表单必须给出的键：只补 AUTO_FILL_KEYS。
        # 其余可选键仍按「缺省即默认」处理，避免自动塞入空串去撞 schema 的 pattern
        # （如 member.json 的 debut、曲目的 releaseDate 都有自己的格式要求）。
        for key in AUTO_FILL_KEYS:
            if key in data or key not in schema_fields:
                continue
            self.fields.append(Field(self.meta_inner, key, "", info_of(key)))

    def load_song(self, song_dir: Path):
        contents = song_dir / "Contents.json"
        try:
            data = json.loads(contents.read_text(encoding="utf-8"))
        except Exception as e:
            messagebox.showerror("读取失败", f"{contents}\n{e}")
            return

        self.mode = "song"
        self.current_song_dir = song_dir
        self.current_member_dir = None

        self.notebook.tab(self.lyrics_tab, state="normal")
        self.render_meta(data, self.song_schema, SONG_FIELD_LABELS)

        lyrics_path = song_dir / "Lyrics.txt"
        self.lyrics_text.config(state="normal")
        self.lyrics_text.delete("1.0", "end")
        if lyrics_path.is_file():
            self.lyrics_text.insert("1.0", lyrics_path.read_text(encoding="utf-8"))

        self.raw_text.delete("1.0", "end")
        self.raw_text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))

        lt = str(data.get("lyricsType", "") or "").strip()
        singers = split_singers(data.get("singer"))
        singer_note = f" ｜ 演唱: {join_singers(singers)}" if singers else ""
        if not lt:
            self.status.set(
                "⚠ 当前曲目 lyricsType 为空，请选择 full/partial/none/external" + singer_note
            )
        elif lt not in SONG_ENUMS["lyricsType"]:
            self.status.set(f"⚠ lyricsType 非法: {lt}" + singer_note)
        else:
            self.status.set(
                f"已加载: {song_dir.parent.parent.name}/{song_dir.name}" + singer_note
            )

    def load_member(self, member_dir: Path):
        member_json = member_dir / "member.json"
        if member_json.is_file():
            try:
                data = json.loads(member_json.read_text(encoding="utf-8"))
            except Exception as e:
                messagebox.showerror("读取失败", f"{member_json}\n{e}")
                return
        else:
            data = dict(DEFAULT_MEMBER_TEMPLATE)
            data["id"] = member_dir.name
            data["name"] = member_dir.name
            self.status.set("⚠ 缺少 member.json，保存后会创建")

        self.mode = "member"
        self.current_member_dir = member_dir
        self.current_song_dir = None

        self.notebook.tab(self.lyrics_tab, state="disabled")
        self.notebook.select(self.meta_tab)

        self.lyrics_text.config(state="normal")
        self.lyrics_text.delete("1.0", "end")
        self.lyrics_text.config(state="disabled")

        self.render_meta(data, self.member_schema, MEMBER_FIELD_LABELS)
        self.raw_text.delete("1.0", "end")
        self.raw_text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))
        self.status.set(f"成员: {member_dir.name}")

    # ---------------- 收集与保存 ----------------

    def collect_fields(self):
        data = {}
        for f in self.fields:
            data[f.key] = f.get()
        return data

    def validate_song(self, data: dict, song_dir: Path):
        errors = []
        warnings = []

        if str(data.get("schemaVersion", "")).strip() != "1.0":
            errors.append("schemaVersion 必须为 1.0")

        expected_id = f"{song_dir.parent.parent.name}/{song_dir.name}"
        if str(data.get("id", "")).strip() != expected_id:
            errors.append(f"id 必须与路径一致: {expected_id}")

        if not str(data.get("title", "")).strip():
            errors.append("title 不能为空")

        owner_dir = song_dir.parent.parent
        owner = owner_dir.name
        owner_ok = {owner}
        owner_json = owner_dir / "member.json"
        if owner_json.is_file():
            try:
                mdata = json.loads(owner_json.read_text(encoding="utf-8"))
                if isinstance(mdata.get("name"), str) and mdata["name"].strip():
                    owner_ok.add(mdata["name"].strip())
            except Exception:
                pass

        singers = split_singers(data.get("singer"))
        if not singers:
            errors.append("singer 不能为空，至少填写一位歌手（第 1 位是归属成员）")
        else:
            if singers[0] not in owner_ok:
                target = next(iter(owner_ok - {owner}), owner)
                errors.append(
                    f"singer 第 1 位必须是归属成员 {target!r}（当前为 {singers[0]!r}）。"
                    f"若首唱/归属成员要改，请新建到 members/{singers[0]}/songs/ 下并删除旧目录"
                )
            known = self.known_member_names()
            for name in singers:
                if name in owner_ok:
                    continue
                if name not in known:
                    warnings.append(
                        f"合唱 / 客串歌手 {name!r} 还不是已登记的成员目录，"
                        f"请先在 members/{name}/ 下创建成员"
                    )

        rd = str(data.get("releaseDate", "")).strip()
        if not rd:
            errors.append("releaseDate 不能为空")
        elif not DATE_PATTERN.match(rd):
            errors.append("releaseDate 格式应为 YYYY-MM-DD")

        producers = data.get("producers")
        if not isinstance(producers, dict):
            errors.append("producers 必须是对象")
        else:
            for k in ("lyricist", "composer"):
                if k not in producers:
                    errors.append(f"producers.{k} 缺失")
                elif not isinstance(producers[k], list):
                    errors.append(f"producers.{k} 必须是数组")

        lt = str(data.get("lyricsType", "") or "").strip()
        if not lt:
            errors.append("lyricsType 不能为空，必须为 full / partial / none / external")
        elif lt not in SONG_ENUMS["lyricsType"]:
            errors.append(f"lyricsType 非法: {lt}")

        cp = str(data.get("copyright", "") or "").strip()
        if not cp:
            errors.append("copyright 不能为空")
        elif cp not in SONG_ENUMS["copyright"]:
            errors.append(f"copyright 非法: {cp}")

        if not str(data.get("source", "")).strip():
            warnings.append("source 为空")

        # duration 是可选字段（schema 未 required）：缺失只提示，不拦保存
        duration = data.get("duration")
        if duration is None or not str(duration).strip():
            warnings.append("duration 为空，建议补上曲目时长（m:ss 或 h:mm:ss）")
        elif not DURATION_PATTERN.match(str(duration).strip()):
            errors.append(f"duration 格式应为 m:ss 或 h:mm:ss（当前 {duration!r}）")

        return errors, warnings

    def validate_member(self, data: dict, member_dir: Path):
        errors = []
        if str(data.get("id", "")).strip() != member_dir.name:
            errors.append(f"id 必须与成员目录名一致: {member_dir.name}")

        for k in ("name", "nameEn", "engine", "language"):
            if not str(data.get(k, "")).strip():
                errors.append(f"{k} 不能为空")

        debut = str(data.get("debut", "") or "").strip()
        if debut and not DATE_PATTERN.match(debut):
            errors.append("debut 格式应为 YYYY-MM-DD")

        return errors

    def save_current(self):
        if not self.mode:
            messagebox.showinfo("保存", "未选择曲目或成员")
            return

        try:
            data = self.collect_fields()
        except ValueError as e:
            messagebox.showerror("字段错误", str(e))
            return

        # singer 统一收口：单人写字符串，多人写数组，保证写盘格式稳定
        if self.mode == "song" and "singer" in data:
            data["singer"] = singers_to_field(data.get("singer"))

        if self.mode == "song":
            if not self.current_song_dir:
                return
            errors, warnings = self.validate_song(data, self.current_song_dir)
            if errors:
                messagebox.showwarning(
                    "保存被阻止",
                    "发现以下问题，未保存：\n\n- " + "\n- ".join(errors),
                )
                return
            if warnings:
                if not messagebox.askyesno(
                    "警告", "存在警告，仍要保存吗？\n\n- " + "\n- ".join(warnings)
                ):
                    return

            contents = self.current_song_dir / "Contents.json"
            contents.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )

            lyrics_path = self.current_song_dir / "Lyrics.txt"
            lyrics = self.lyrics_text.get("1.0", "end-1c")
            ltype = str(data.get("lyricsType", "") or "").strip()
            note = ""
            if lyrics.strip():
                lyrics_path.write_text(lyrics, encoding="utf-8", newline="\n")
            elif ltype == "none":
                # 纯音乐等无歌词曲目：允许不存在 Lyrics.txt
                if lyrics_path.exists():
                    lyrics_path.unlink()
            elif lyrics_path.exists():
                # 其他类型必须有歌词文件；歌词框被清空时保留磁盘上的原文件，避免误删
                note = "；歌词为空，已保留原 Lyrics.txt"

            self.raw_text.delete("1.0", "end")
            self.raw_text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))
            self.status.set(
                f"已保存: {self.current_song_dir.parent.parent.name}/"
                f"{self.current_song_dir.name}{note}"
            )

        elif self.mode == "member":
            if not self.current_member_dir:
                return
            errors = self.validate_member(data, self.current_member_dir)
            if errors:
                messagebox.showwarning(
                    "保存被阻止",
                    "发现以下问题，未保存：\n\n- " + "\n- ".join(errors),
                )
                return

            member_json = self.current_member_dir / "member.json"
            member_json.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            self.raw_text.delete("1.0", "end")
            self.raw_text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))
            self.status.set(f"已保存成员: {self.current_member_dir.name}")

    def apply_raw(self):
        txt = self.raw_text.get("1.0", "end-1c")
        try:
            data = json.loads(txt)
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON 错误", str(e))
            return
        if not isinstance(data, dict):
            messagebox.showerror("JSON 错误", "顶层必须是对象")
            return

        if self.mode == "member":
            self.render_meta(data, self.member_schema, MEMBER_FIELD_LABELS)
            self.status.set("已从原始 JSON 更新成员表单（尚未保存）")
        elif self.mode == "song":
            self.render_meta(data, self.song_schema, SONG_FIELD_LABELS)
            lt = str(data.get("lyricsType", "") or "").strip()
            if not lt:
                self.status.set("⚠ lyricsType 为空，请填写后再保存")
            else:
                self.status.set("已从原始 JSON 更新曲目表单（尚未保存）")

    # ---------------- 新建与删除 ----------------

    def write_song_skeleton(
        self, member: str, dirname: str, title: str, guests=None, duration: str = ""
    ) -> Path:
        """生成曲目骨架：Contents.json + 与 tools/new_song.py 一致的 Lyrics.txt 占位模板。

        member 是归属成员（决定目录位置，也是 singer 的第 1 位）；
        guests 是合唱 / 客串成员，按选择顺序追加到 singer 数组；
        duration 为空时写入空串（保留键，便于之后在表单里直接填）。
        """
        singers = [member] + [g for g in split_singers(guests) if g != member]
        song_dir = self.members_root() / member / "songs" / dirname
        song_dir.mkdir(parents=True)

        tpl = json.loads(json.dumps(DEFAULT_SONG_TEMPLATE, ensure_ascii=False))
        tpl["id"] = f"{member}/{dirname}"
        tpl["singer"] = singers_to_field(singers)
        tpl["title"] = title
        tpl["lyricsType"] = "external"
        tpl["duration"] = duration.strip()
        (song_dir / "Contents.json").write_text(
            json.dumps(tpl, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        # 换行固定 LF（Lyrics.txt 规范要求）
        (song_dir / "Lyrics.txt").write_text(
            build_lyrics_placeholder(self.repo_root, title, singers),
            encoding="utf-8",
            newline="\n",
        )
        return song_dir

    def new_song(self):
        members = self.existing_members()
        if not members:
            messagebox.showinfo("新建曲目", "尚无成员，请先点击“新建成员”。")
            return

        dlg = NewSongDialog(self, members)
        self.wait_window(dlg)
        if not dlg.result:
            return

        member, dirname, title, guests, duration = dlg.result
        member_dir = self.members_root() / member
        if not member_dir.is_dir():
            messagebox.showerror("新建曲目", f"成员目录不存在: {member}")
            return

        song_dir = member_dir / "songs" / dirname
        if song_dir.exists():
            messagebox.showerror("新建曲目", f"曲目已存在: {song_dir}")
            return

        try:
            self.write_song_skeleton(member, dirname, title or dirname, guests, duration)
        except Exception as e:
            messagebox.showerror("新建失败", str(e))
            return

        self.refresh_list()
        self.select_node("song", song_dir)
        singers = join_singers([member] + guests)
        note = f"，时长 {duration}" if duration else "，时长未填"
        self.status.set(
            f"已新建曲目: {member}/{dirname}（演唱: {singers}{note}，Lyrics.txt 已生成占位模板）"
        )

    def new_member(self):
        dlg = NewMemberDialog(self)
        self.wait_window(dlg)
        if not dlg.result:
            return

        data = dlg.result
        mid = data["id"]
        member_dir = self.members_root() / mid
        if member_dir.exists():
            messagebox.showerror("新建成员", f"成员已存在: {mid}")
            return

        try:
            (member_dir / "songs").mkdir(parents=True)
            (member_dir / "member.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        except Exception as e:
            messagebox.showerror("新建失败", str(e))
            return

        self.refresh_list()
        self.select_node("member", member_dir)
        self.status.set(f"已新建成员: {mid}")

    def select_node(self, kind: str, path: Path):
        for node, (k, p) in self._nodes.items():
            if k == kind and p == path:
                self.tree.selection_set(node)
                self.tree.see(node)
                return

    def delete_current(self):
        if not self.mode:
            messagebox.showinfo("删除", "未选择曲目或成员")
            return

        if self.mode == "song":
            if not self.current_song_dir:
                return
            name = f"{self.current_song_dir.parent.parent.name}/{self.current_song_dir.name}"
            if not messagebox.askyesno(
                "删除曲目", f"确定删除 {name} ?\n\n会删除整个曲目目录，不可恢复。"
            ):
                return
            try:
                shutil.rmtree(self.current_song_dir)
            except Exception as e:
                messagebox.showerror("删除失败", str(e))
                return
            self.current_song_dir = None
            self.mode = None
            self.clear_fields()
            self.lyrics_text.config(state="normal")
            self.lyrics_text.delete("1.0", "end")
            self.raw_text.delete("1.0", "end")
            self.refresh_list()
            self.status.set(f"已删除曲目: {name}")

        elif self.mode == "member":
            if not self.current_member_dir:
                return
            songs_dir = self.current_member_dir / "songs"
            if songs_dir.is_dir() and any(songs_dir.iterdir()):
                messagebox.showwarning(
                    "删除成员",
                    "该成员下还有曲目，请先删除曲目后再删除成员。",
                )
                return
            name = self.current_member_dir.name
            if not messagebox.askyesno(
                "删除成员", f"确定删除成员 {name} ?\n\n会删除整个成员目录，不可恢复。"
            ):
                return
            try:
                shutil.rmtree(self.current_member_dir)
            except Exception as e:
                messagebox.showerror("删除失败", str(e))
                return
            self.current_member_dir = None
            self.mode = None
            self.clear_fields()
            self.raw_text.delete("1.0", "end")
            self.refresh_list()
            self.status.set(f"已删除成员: {name}")

    # ---------------- 校验脚本 ----------------

    def run_validate(self):
        script = self.repo_root / "tools" / "validate.py"
        if not script.is_file():
            messagebox.showinfo("校验", "未找到 tools/validate.py")
            return
        try:
            p = subprocess.run(
                [sys.executable, str(script)],
                cwd=str(self.repo_root),
                capture_output=True,
                text=True,
                timeout=180,
            )
        except Exception as e:
            messagebox.showerror("校验", str(e))
            return

        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
        if p.returncode == 0:
            messagebox.showinfo("校验", "通过\n\n" + out)
        else:
            messagebox.showwarning("校验", "未通过\n\n" + out)


def main():
    parser = argparse.ArgumentParser(description="Conts-VSinger GUI 管理器")
    parser.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parent),
        help="Conts-VSinger 仓库根目录（默认脚本所在目录）",
    )
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"仓库目录不存在: {repo}", file=sys.stderr)
        sys.exit(1)

    app = ManagerApp(repo)
    app.mainloop()


if __name__ == "__main__":
    main()
