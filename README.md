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
└── luo-tianyi/ # 成员 slug
    ├── member.json # 成员基本信息
    └── songs/
        └── 66ccff/ # 曲目 slug
            ├── Contents.json # 曲目基本信息（P主、发布日、链接等）
            └── Lyrics.txt # 歌词（可选，受版权约束）
```

- 成员与曲目 slug 全小写、- 分隔、仅 `a-z0-9-`，中文名转拼音。
- 命名规则见 [`docs/naming.md`](./docs/naming.md)。
- 字段规范见 [`docs/json-spec.md`](./docs/json-spec.md) 与 [`schema/`](./schema/)。

---

## 快速开始

### 想浏览数据？

- 全量扁平索引：[`songs.json`](./songs.json)（由 [`tools/build_index.py`](./tools/build_index.py) 生成）
- 直接翻 [`members/`](./members/) 目录，每个曲目一个文件夹

### 想贡献一首歌？

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
pip install -r requirements.txt
python tools/new_song.py "乐正绫" "直到最后一天"
```

- 填写 `members/yuezheng-ling/songs/zhi-dao-zui-hou-yi-tian/Contents.json`
- 如需收录歌词，确认版权状态后再填 `Lyrics.txt`

```bash
python tools/validate.py --strict   # CI 使用同一套严格模式
python tools/build_index.py         # 重建 songs.json 与 members/index.md
```

- 提 PR

- 不想碰命令行？直接开 [New Song Issue](../../issues/new?template=new-song.yml)，填表即可，维护者会帮你转成 PR。

---

## 数据字段速览

### `Contents.json` 核心字段：

| 字段 | 说明 |
|---|---|
| id | 成员slug/曲目slug，必须与路径一致 |
| title / titleAlt | 歌名 / 别名、译名、罗马音 |
| singer | 演唱的 VSinger 成员 |
| releaseDate | YYYY-MM-DD |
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
- 此类曲目请设 "lyricsType": "external"，Lyrics.txt 仅保留来源链接与空行占位。
- 详见 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md)。

---

## 贡献指南

- 提交前请阅读 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。
- PR 必须通过 CI 校验（JSON Schema、slug 规范、id 去重）。
- 版权争议请走 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md) 中的移除流程，不要直接开 PR 删改。

---

## 路线图

- [x] 数据规范与 Schema
- [x] CI 校验 + 脚手架脚本
- [ ] 样板曲目 10 首
- [ ] 开放社区投稿
- [ ] `songs.json` 全量索引 + 检索前端
- [ ] 多语言 / 翻唱版本子条目 / 时间轴歌词

---

## 许可

- 代码与工具（`tools/`、`.github`/ 等）：[MIT](./LICENSE)
- 元数据（`Contents.json`、`member.json`）：[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/)
- 歌词（`Lyrics.txt`）：版权归原作者所有，不随本项目授权，详见 [`LYRICS_LICENSE.md`](./LYRICS_LICENSE.md)

---

## 致谢

> 感谢所有 VSinger 创作者与贡献者。本项目与 Vsinger 官方及各P主无隶属关系。