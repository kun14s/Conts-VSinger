# Conts-VSinger

> `Conts-VSinger` — 一个开放、结构化、可机读的 VSinger 曲目资料库。

- 收录 VSinger 成员（洛天依、言和、乐正绫、乐正龙牙、徵羽摩柯、墨清弦……）的曲目基本信息与歌词，
- 以「成员 / 曲目」两级目录组织，数据全部为纯文本 + JSON，便于搜索、检索、二次开发。

> 本项目仅收录元数据与已获授权/合规来源的歌词。
> 歌词版权归原作者所有，详见 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md)。

---

## 目录结构

```text
members/
└── 洛天依/ # 成员目录 = 成员名
    ├── member.json # 成员基本信息
    └── songs/
        └── 人是猫/ # 曲目目录 = 曲目标题
            ├── Contents.json # 曲目基本信息（P主、发布日、链接等）
            └── Lyrics.txt # 歌词（可选，受版权约束）
```

- 目录名就是名字本身：不做拼音、不转小写，只允许**中文、A-Z a-z、0-9**，空格与符号会被去掉。
- 合唱 / 客串曲目只建一份目录，放在**归属成员**（`singers` 数组第 1 位）下，不重复建目录；字段写法见 [`docs/json-spec.md`](./docs/json-spec.md)。
- 命名规则见 [`docs/naming.md`](./docs/naming.md)。
- 字段规范见 [`docs/json-spec.md`](./docs/json-spec.md) 与 [`schema/`](./schema/)。
- 根目录的 `songs.py` 是本地 GUI 管理工具，可新建/编辑/删除成员与曲目。

---

## 快速开始

### 想浏览数据？

- 全量扁平索引：[`songs.json`](./songs.json)（由 [`tools/build_index.py`](./tools/build_index.py) 生成）
- 直接翻 [`members/`](./members/) 目录，每个曲目一个文件夹

### 想贡献一首歌？

#### 方式 A：本地 GUI（适合不想手写 JSON）

需要 Python 3 和自带的 `tkinter`，无需额外 `pip` 依赖。

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
python songs.py
```

GUI 支持：

- 新建/编辑成员，直接维护 `members/<成员>/member.json`
- 新建/编辑/删除曲目，维护 `Contents.json` 与 `Lyrics.txt`
- **多歌手（合唱 / 客串）**：元数据表单里 `singers` 是「一行一位歌手」的文本框，可随时增删歌手；新建曲目对话框先选归属成员（主唱），再在「合唱 / 客串成员」框里按住 Ctrl 多选
- **制作人员**：`producers` 不再是一个 JSON 大框，而是拆成每个子字段一个文本框，标签写成「英文键 / 中文名」——`lyricist / 作词`、`composer / 作曲`、`arranger / 编曲`、`tuner / 调教`、`mixer / 混音`、`illustrator / 曲绘`、`pv / PV 制作`，框内一行一位
- **字段标签**：元数据页所有字段都用「英文键 / 中文名」标注，如 `releaseDate / 发布日期`、`lyricsType / 歌词收录`、`source / 信息来源`；成员页同理（`engine / 声库引擎`、`debut / 出道日期`）
- 左侧树把合唱曲目挂在归属成员下并标注「（+乐正绫）」，同时在客串成员的「参演 · 合唱 / 客串」分组里再列一次，搜索框也能按歌手名搜
- 保存前检查 `lyricsType`、`copyright`、`id` 与目录一致性、`releaseDate`、`producers` 等字段；`singers` 第 1 位必须与曲目所在的成员目录一致
- 顶部“校验”按钮调用 `tools/validate.py`

> GUI 保存不会自动重建索引。提交前仍需执行：

```bash
python tools/validate.py --strict   # 与 CI 一致
python tools/build_index.py         # 重建 songs.json 与 members/index.md
python tools/build_index.py --check
```

#### 方式 B：命令行脚手架

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
pip install -r requirements.txt
python tools/new_song.py "乐正绫" "直到最后一天"

# 合唱 / 客串：第一个参数是归属成员（主唱），--singers 追加其他歌手，可重复
python tools/new_song.py "洛天依" "某首合唱曲" --singers "乐正绫" --singers "言和"

# 顺手带上时长（m:ss 或 h:mm:ss）；不填则 Contents.json 里留空串，validate.py 会提醒补
python tools/new_song.py "乐正绫" "直到最后一天" --duration 3:20
```

- 填写 `members/乐正绫/songs/直到最后一天/Contents.json`
- 合唱曲目只建一份目录，放在归属成员下；`singers` 写成 `["洛天依", "乐正绫", "言和"]`，第 1 位必须是归属成员（单人写 `["洛天依"]`，不写裸字符串）
- 如需收录歌词，确认版权状态后再填 `Lyrics.txt`

```bash
python tools/validate.py --strict   # CI 使用同一套严格模式
python tools/build_index.py         # 重建 songs.json 与 members/index.md
python tools/build_index.py --check
```

- 提 PR

#### 方式 C：完全不想碰本地仓库

直接开 [New Song Issue](../../issues/new?template=new-song.yml)，填表即可，维护者会帮你转成 PR。

---

## 数据字段速览

### `Contents.json` 核心字段：

| 字段 | 说明 |
|---|---|
| id | 成员名/曲目名，必须与路径一致 |
| title / titleAlt | 歌名 / 别名、译名、罗马音 |
| singers | 演唱的 VSinger 成员数组：`["洛天依"]`、`["洛天依", "乐正绫"]`，**第 1 位是归属成员**，单人也是数组 |
| releaseDate | YYYY-MM-DD |
| duration | 曲目时长 m:ss 或 h:mm:ss，如 `3:20`；新建时默认留空，需填真实时长 |
| producers | 作词、作曲、编曲、调教、混音、曲绘、PV（均为数组） |
| tags | 如 原创、翻唱、电子 |
| links | bilibili(BV号)、youtube、netease 等平台 ID |
| lyricsType | full / partial / none / external |
| copyright | all-rights-reserved / cc-by / public-domain / authorized |
| source | 信息来源链接 |

- 完整说明见 [`docs/json-spec.md`](./docs/json-spec.md)。

---

## 歌词格式

- `Lyrics.txt` 为 UTF-8 纯文本，轻量标签：

```text
[ti:66CCFF]
[ar:洛天依]
[by:杉田朗]

[verse 1]
……

[chorus]
……
```

规则见 [`docs/lyrics_format.md`](./docs/lyrics_format.md)。

- 版权红线（必读）：
- 未获授权 / 非 CC / 非公有领域的歌词，不要全文收录。
- 此类曲目请设 `"lyricsType": "external"`，`Lyrics.txt` 仅保留来源链接与空行占位。
- 详见 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md)。

---

## 贡献指南

- 提交前请阅读 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。
- PR 必须通过 CI 校验（JSON Schema、目录名规范、id 去重、索引同步）。
- 使用 `songs.py` 新建/修改后，请记得运行 `tools/validate.py --strict` 与 `tools/build_index.py`。
- 版权争议请走 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md) 中的移除流程，不要直接开 PR 删改。

---

## 路线图

- [x] 数据规范与 Schema
- [x] CI 校验 + 脚手架脚本
- [x] 本地 GUI 管理工具 `songs.py`
- [x] 合唱 / 客串多歌手（`singers` 数组，第 1 位为归属成员）
- [ ] 样板曲目 10 首
- [ ] 开放社区投稿
- [ ] `songs.json` 全量索引 + 检索前端
- [ ] 多语言 / 翻唱版本子条目 / 时间轴歌词

---

## 许可

- 代码与工具（`tools/`、`songs.py`、`.github/` 等）：[MIT](./LICENSE)
- 元数据（`Contents.json`、`member.json`）：[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/)
- 歌词（`Lyrics.txt`）：版权归原作者所有，不随本项目授权，详见 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md)

---

## 致谢

> 感谢所有 VSinger 创作者与贡献者。本项目与 Vsinger 官方及各 P 主无隶属关系。