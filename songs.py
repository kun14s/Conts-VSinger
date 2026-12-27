#!/usr/bin/env python3
"""
Conts-VSinger GUI 曲目/成员管理器

用法：
    python songs.py
    python songs.py --repo /path/to/Conts-VSinger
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

ID_PATTERN = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]+$")
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

# 兜底模板：仅当拿不到 tools/new_song.py 的 lyrics_placeholder 时使用，
# 内容必须与 tools/new_song.py 中的标准模板逐字一致。
FALLBACK_LYRICS_PLACEHOLDER = (
    "[ti:{title}]\n"
    "[ar:{member}]\n"
    "[lyrics:external]\n\n"
    "本曲歌词未获收录授权，请前往原始发布页查看：\n"
    "（待填写来源链接）\n"
)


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


def build_lyrics_placeholder(repo_root: Path, title: str, member: str) -> str:
    """新建曲目时的 external 占位 Lyrics.txt：复用 tools/new_song.py 的标准模板。"""
    module = load_new_song_module(repo_root)
    builder = getattr(module, "lyrics_placeholder", None)
    if callable(builder):
        try:
            return builder(title, member)
        except Exception:
            pass
    return FALLBACK_LYRICS_PLACEHOLDER.format(title=title, member=member)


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
        self.var = None
        self.widget = None

        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text=key, width=18, anchor="w").pack(side=tk.LEFT, anchor="n")
        body = ttk.Frame(row)
        body.pack(side=tk.LEFT, fill=tk.X, expand=True)

        if self.kind == "bool":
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

    def get(self):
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

        ttk.Label(frm, text="成员:").grid(row=0, column=0, sticky="w", pady=4)
        self.member_var = tk.StringVar()
        ttk.Combobox(
            frm, textvariable=self.member_var, values=members, width=30, state="readonly"
        ).grid(row=0, column=1, pady=4)
        if members:
            self.member_var.set(members[0])

        ttk.Label(frm, text="曲目目录名:").grid(row=1, column=0, sticky="w", pady=4)
        self.dir_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.dir_var, width=32).grid(row=1, column=1, pady=4)

        ttk.Label(frm, text="标题(可选):").grid(row=2, column=0, sticky="w", pady=4)
        self.title_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.title_var, width=32).grid(row=2, column=1, pady=4)

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, columnspan=2, pady=(10, 0))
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
        self.result = (member, dirname, title)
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

    def refresh_list(self):
        query = self.search_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self._nodes = {}

        total_songs = 0
        root = self.members_root()
        if not root.is_dir():
            self.status.set("未找到 members/ 目录")
            return

        for member_dir in sorted(root.iterdir()):
            if not member_dir.is_dir() or member_dir.name.startswith("."):
                continue

            songs_dir = member_dir / "songs"
            song_dirs = []
            if songs_dir.is_dir():
                for sd in sorted(songs_dir.iterdir()):
                    if sd.is_dir() and (sd / "Contents.json").is_file():
                        song_dirs.append(sd)

            member_match = (not query) or (query in member_dir.name.lower())
            matching_songs = []
            for sd in song_dirs:
                title = ""
                try:
                    data = json.loads((sd / "Contents.json").read_text(encoding="utf-8"))
                    title = str(data.get("title", ""))
                except Exception:
                    pass
                if (
                    not query
                    or member_match
                    or query in sd.name.lower()
                    or query in title.lower()
                ):
                    matching_songs.append(sd)

            if query and not member_match and not matching_songs:
                continue

            parent = self.tree.insert("", "end", text=member_dir.name, open=True)
            self._nodes[parent] = ("member", member_dir)

            for sd in matching_songs:
                node = self.tree.insert(parent, "end", text=sd.name)
                self._nodes[node] = ("song", sd)
                total_songs += 1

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
        if kind == "member":
            self.load_member(path)
        else:
            self.load_song(path)

    def clear_fields(self):
        for w in self.meta_inner.winfo_children():
            w.destroy()
        self.fields = []

    def render_meta(self, data, schema_fields):
        self.clear_fields()
        if not isinstance(data, dict):
            ttk.Label(self.meta_inner, text="JSON 顶层不是对象").pack(padx=8, pady=8)
            return
        for key, value in data.items():
            info = schema_fields.get(key)
            self.fields.append(Field(self.meta_inner, key, value, info))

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
        self.render_meta(data, self.song_schema)

        lyrics_path = song_dir / "Lyrics.txt"
        self.lyrics_text.config(state="normal")
        self.lyrics_text.delete("1.0", "end")
        if lyrics_path.is_file():
            self.lyrics_text.insert("1.0", lyrics_path.read_text(encoding="utf-8"))

        self.raw_text.delete("1.0", "end")
        self.raw_text.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))

        lt = str(data.get("lyricsType", "") or "").strip()
        if not lt:
            self.status.set("⚠ 当前曲目 lyricsType 为空，请选择 full/partial/none/external")
        elif lt not in SONG_ENUMS["lyricsType"]:
            self.status.set(f"⚠ lyricsType 非法: {lt}")
        else:
            self.status.set(f"已加载: {song_dir.parent.parent.name}/{song_dir.name}")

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

        self.render_meta(data, self.member_schema)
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

        if not str(data.get("singer", "")).strip():
            errors.append("singer 不能为空")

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
            self.render_meta(data, self.member_schema)
            self.status.set("已从原始 JSON 更新成员表单（尚未保存）")
        elif self.mode == "song":
            self.render_meta(data, self.song_schema)
            lt = str(data.get("lyricsType", "") or "").strip()
            if not lt:
                self.status.set("⚠ lyricsType 为空，请填写后再保存")
            else:
                self.status.set("已从原始 JSON 更新曲目表单（尚未保存）")

    # ---------------- 新建与删除 ----------------

    def write_song_skeleton(self, member: str, dirname: str, title: str) -> Path:
        """生成曲目骨架：Contents.json + 与 tools/new_song.py 一致的 Lyrics.txt 占位模板。"""
        song_dir = self.members_root() / member / "songs" / dirname
        song_dir.mkdir(parents=True)

        tpl = json.loads(json.dumps(DEFAULT_SONG_TEMPLATE, ensure_ascii=False))
        tpl["id"] = f"{member}/{dirname}"
        tpl["singer"] = member
        tpl["title"] = title
        tpl["lyricsType"] = "external"
        (song_dir / "Contents.json").write_text(
            json.dumps(tpl, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        # 换行固定 LF（Lyrics.txt 规范要求）
        (song_dir / "Lyrics.txt").write_text(
            build_lyrics_placeholder(self.repo_root, title, member),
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

        member, dirname, title = dlg.result
        member_dir = self.members_root() / member
        if not member_dir.is_dir():
            messagebox.showerror("新建曲目", f"成员目录不存在: {member}")
            return

        song_dir = member_dir / "songs" / dirname
        if song_dir.exists():
            messagebox.showerror("新建曲目", f"曲目已存在: {song_dir}")
            return

        try:
            self.write_song_skeleton(member, dirname, title or dirname)
        except Exception as e:
            messagebox.showerror("新建失败", str(e))
            return

        self.refresh_list()
        self.select_node("song", song_dir)
        self.status.set(f"已新建曲目: {member}/{dirname}（Lyrics.txt 已生成占位模板）")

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
