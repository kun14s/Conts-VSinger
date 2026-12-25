# 命名规范

本文件规定目录、slug、文件命名规则。CI 与 `tools/validate.py` 会强制校验，请勿偏离。

---

## 1. 总原则

- 全小写
- 仅允许 [a-z0-9-]
- 用 `-` 分隔，不用下划线、空格、中文
- slug 一旦合并，不可更改（外部链接会失效）

---

## 2. 成员 slug

成员 slug 固定，由 `tools/new_song.py` 的 `MEMBER_SLUGS` 登记表维护，不允许拼音自动生成。

当前保留名单：

| 中文名 | slug | 英文名 |
|---|---|---|
| 洛天依 | luo-tianyi | Luo Tianyi |
| 言和 | yan-he | Yan He |
| 乐正绫 | yuezheng-ling | Yuezheng Ling |
| 乐正龙牙 | yuezheng-longya | Yuezheng Longya |
| 徵羽摩柯 | zhiyu-moke | Zhiyu Moke |
| 墨清弦 | mo-qingxian | Mo Qingxian |

- 新增成员流程：
1. 在 `tools/new_song.py` 的 `MEMBER_SLUGS` / `MEMBER_EN` / `MEMBER_ENGINE` 中登记
2. 跑 `python tools/new_song.py --member "新成员名"`
3. 提交 `member.json`

- 未登记的成员，脚手架会临时生成 slug 并警告，但该 slug 不应合入 main。

---

## 3. 曲目 slug

- 由标题自动转拼音生成，规则：

- 中文片段逐字转拼音
- 英文/数字片段保留原样
- 非字母数字中文的分隔符统一转为 -
- 连续 - 合并为一个，首尾 - 去除

- 示例：

| 标题 | slug |
|---|---|
| 66CCFF | 66ccff |
| 直到最后一天 | zhi-dao-zui-hou-yi-tian |
| 权御天下 | quan-yu-tian-xia |
| 凉雨 | liang-yu |
| 世末歌者 | shi-mo-ge-zhe |

生成方式：`python tools/new_song.py "歌手" "标题"`

若自动生成的 slug 不理想（如多音字、英文缩写），可手工指定，但必须：

- 仍符合 [a-z0-9-]
- 在 PR 说明中写明理由
- 一旦合并不可再改

---

## 4. 目录结构

```text
members/<成员slug>/
  member.json
  songs/
    <曲目slug>/
      Contents.json
      Lyrics.txt
```

成员目录名必须等于 `member.json` 的 id。
曲目目录名必须等于 `Contents.json` 的 id 的后半段。
id 整体格式为 `<成员slug>/<曲目slug>`。

---

## 5. 文件名

- 固定文件名：`member.json`、`Contents.json`、`Lyrics.txt`
- 大小写敏感，必须完全一致（`Contents.json` 首字母大写）
- 不允许在曲目目录下放其他文件（未来如需附加资源，另开规范）

---

## 6. 不合规示例

- `Luo-Tianyi`（有大写）
- `luo_tianyi`（下划线）
- `洛天依`（中文目录）
- `66CCFF/Contents.json`（曲目目录大写）
- `contents.json`（首字母小写）