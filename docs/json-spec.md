# JSON 字段规范

本文件说明 `Contents.json` 与 `member.json` 各字段含义。权威结构以 `schema/` 下的 JSON Schema 为准，本文件为人类可读说明。

---

## 1. `Contents.json`

### 必填字段

| 字段 | 类型 | 说明 |
|---|---|---|
| schemaVersion | string | 固定 "1.0" |
| id | string | <成员名>/<曲目名>，必须与路径一致 |
| title | string | 曲目主标题 |
| singers | string[] | 演唱的成员中文名数组，须与成员目录的 name 一致；第 1 位是归属成员，其余为合唱 / 客串（单人也是长度为 1 的数组） |
| releaseDate | string | YYYY-MM-DD |
| producers | object | 至少含 lyricist 与 composer |
| lyricsType | string | full / partial / none / external |
| copyright | string | all-rights-reserved / cc-by / public-domain / authorized |
| source | string | 信息来源链接，URI |

### singers：单人 / 合唱 / 客串

`singers` 恒为字符串数组，Schema 只接受一种形态（单人也是长度为 1 的数组）：

```jsonc
// 单人曲目
"singers": ["洛天依"]

// 合唱 / 客串曲目，第 1 位是归属成员
"singers": ["洛天依", "乐正绫", "言和"]
```

规则：

| 规则 | 说明 |
|---|---|
| 第 1 位 = 归属成员 | 必须等于 `id` 前半段，也就是曲目目录所在的成员（`members/<归属成员>/songs/<曲目>/`） |
| 其余位置 = 合唱 / 客串 | 顺序即演唱顺序，排在归属成员之后 |
| 一份目录 | 合唱曲目只建一份目录，放在归属成员下；其他歌手不复制目录，靠 `singers` 数组体现 |
| 不重复 | 数组内成员不可重复；`uniqueItems: true` |
| 至少一位 | `minItems: 1`，空数组报错；单人必须写成 `["成员名"]`，不写裸字符串 |
| 成员须已登记 | 数组里的每个名字都应在 `members/` 下有对应成员（不存在时 `validate.py` 给警告） |

`songs.json` 索引用同名字段 `singers`，内容与 `Contents.json` 一致（第 1 位是归属成员），便于检索。

### 可选字段

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| titleAlt | string[] | [] | 别名、译名、罗马音 |
| tags | string[] | [] | 如 原创、翻唱、电子 |
| language | string | zh-CN | 歌词语言，BCP 47 |
| duration | string | "" | 时长 m:ss 或 h:mm:ss。脚手架 / GUI 都会生成这个键但默认留空，必须填真实时长；留空或缺失时 `validate.py` 给警告 |
| links | object | {} | bilibili(BV号)、youtube、netease |
| lyricsFile | string | `Lyrics.txt` | 歌词文件名 |
| notes | string | "" | 补充说明 |

### producers 子字段

| 字段 | 必填 | 说明 |
|---|---|---|
| lyricist | 是 | 作词 |
| composer | 是 | 作曲 |
| arranger | 否 | 编曲 |
| tuner | 否 | 调教 |
| mixer | 否 | 混音 |
| illustrator | 否 | 曲绘 |
| pv | 否 | PV 制作 |

均为字符串数组，多人用多个元素。纯音乐可将 lyricist 写为 ["(instrumental)"]。

### links 子字段

| 字段 | 说明 |
|---|---|
| bilibili | BV 号，形如 BV1xx411c7xx，不含 URL 前缀 |
| youtube | 视频 ID 或链接 |
| netease | 网易云 ID 或链接 |

### 枚举值

lyricsType：
- full：已获授权/CC/公有领域，可全文收录
- partial：仅收录片段
- none：纯音乐等无歌词
- external：不收录，仅指向来源（默认）

copyright：
- all-rights-reserved：版权方保留所有权利
- cc-by：CC-BY 类许可
- public-domain：公有领域
- authorized：已获明确授权

---

## 2. `member.json`

### 必填字段

| 字段 | 类型 | 说明 |
|---|---|---|
| id | string | 成员名，须与目录名一致 |
| name | string | 中文名 |
| nameEn | string | 英文名 |
| engine | string | 声库引擎，如 VOCALOID 3/4、ACE、Synthesizer V |
| language | string | 主语言，BCP 47 |

### 可选字段

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| aliases | string[] | [] | 别名、昵称 |
| debut | string | - | 出道日期 YYYY-MM-DD |
| links | object | {} | official、bilibili |

---

## 3. 校验

本地：`python tools/validate.py`（`--strict` 与 CI 同标准）
CI：`.github/workflows/validate.yml`

校验层级：
1. JSON Schema（含 `format` 校验，如 `source` 必须是合法 URI）
2. id 与路径一致
3. 目录名正则（只允许中文、A-Z a-z、0-9）
4. 全局 id 去重
5. 占位/空值拦截（`source` 为空、`releaseDate` 为 `1970-01-01`、`lyricist`/`composer` 为空、`Lyrics.txt` 残留“待填写”）
6. `Lyrics.txt` 与 lyricsType 一致性
7. singers 校验（必须是数组；第 1 位须为归属成员，详见下）
8. duration 校验（缺失或留空 → 警告；格式不符 → 错误）

> singers 专项：
> - 写成字符串而不是数组 → 错误（单人也要写 `["成员名"]`）
> - 数组第 1 位不是归属成员 → 错误
> - 数组里有重复成员、或数组为空 → 错误
> - 合唱 / 客串成员未在 `members/` 中登记 → 警告

索引同步由 `python tools/build_index.py --check` 单独把关：CI 会比对
`songs.json`、`members/index.md` 与当前数据是否一致，忘记重建索引的 PR 会失败。

Schema 文件：
- `schema/song.schema.json`
- `schema/member.schema.json`