# 命名规范

本文件规定目录与文件命名规则。CI 与 `tools/validate.py` 会强制校验，请勿偏离。

---

## 1. 总原则

- **目录名就是名字本身**：不做拼音转换、不转小写、不加分隔符。
- 只允许三类字符：**中文、A-Z a-z、0-9**。
- 空格、连字符 `-`、下划线 `_`、括号、标点等一律**去掉**（不替换成 `-`）。
- 目录名一旦合并，不可更改（外部链接与 id 会失效）。

---

## 2. 成员目录

```text
members/<成员名>/
  member.json
  songs/
    <曲目名>/
      Contents.json
      Lyrics.txt
```

成员目录名 = `tools/new_song.py` 的第一个参数：

```bash
python tools/new_song.py "洛天依"        # → members/洛天依/
python tools/new_song.py "言和"          # → members/言和/
python tools/new_song.py "乐正绫"        # → members/乐正绫/
```

`member.json` 的 `id` 必须等于目录名，例如 `"id": "洛天依"`。

- 新成员不需要在脚本里登记；传入名字即可建目录。
- 引擎未知时脚手架把 `engine` 留空，`validate.py` 会报错提醒你补。

---

## 3. 曲目目录

曲目目录名 = `tools/new_song.py` 的第二个参数：

```bash
python tools/new_song.py "洛天依" "人是猫"        # → songs/人是猫/
python tools/new_song.py "洛天依" "66CCFF"        # → songs/66CCFF/
python tools/new_song.py "洛天依" "直到最后一天"   # → songs/直到最后一天/
```

| 传入标题 | 目录名 | 说明 |
|---|---|---|
| 人是猫 | 人是猫 | 原样 |
| 66CCFF | 66CCFF | 大小写保留 |
| 直到最后一天 | 直到最后一天 | 原样，不转拼音 |
| 某曲 (Live) | 某曲Live | 空格与括号被去掉 |
| 夏天的故事·上 | 夏天的故事上 | 间隔号被去掉 |

- **不做拼音化**：`直到最后一天` 就是 `直到最后一天`，不是 `zhi-dao-zui-hou-yi-tian`。
- 遇到日文假名、俄文等不在允许字符集内的写法，请在参数里改用中文或英文写法（如罗马音），否则字符会被整体丢弃。
- 同一成员下不允许两首同名曲目（id 去重会报错）。需要区分时把版本写进标题，如 `凉雨Remix`。

### 合唱 / 客串曲目放在谁名下

合唱、对唱、客串曲目**只建一份目录**，放在「归属成员」下：

- 归属成员 = `Contents.json` 的 `singers` 数组第 1 位，也等于 `id` 的前半段。
- 判断顺序：主唱 / 标注的第一位演唱者 → 该歌手就是归属成员；官方标注了「feat.」时，主唱在前。
- 其余歌手只写进 `singers` 数组，不为他们复制目录：

```text
members/洛天依/songs/某首合唱曲/Contents.json
  "id": "洛天依/某首合唱曲"
  "singers": ["洛天依", "乐正绫", "言和"]
```

- 归属成员一旦合并就不要再改：换归属成员等于换路径，`id` 会跟着变，外部链接失效。
- `members/index.md` 会自动在归属成员下列出该曲，并在其余歌手的「参与曲目（合唱 / 客串）」小节里各列一次。

---

## 4. id 规则

`Contents.json` 的 `id` 格式为 `<成员名>/<曲目名>`，且必须与路径完全一致：

```text
members/洛天依/songs/人是猫/Contents.json   →   "id": "洛天依/人是猫"
```

成员目录名必须等于 `member.json` 的 `id`；曲目目录名必须等于 `Contents.json` 的 `id` 的后半段。

合唱 / 客串曲目额外一条：`singers` 数组第 1 位必须等于 `id` 的前半段（归属成员），否则 `validate.py` 报错。

---

## 5. 文件名

- 固定文件名：`member.json`、`Contents.json`、`Lyrics.txt`
- 大小写敏感，必须完全一致（`Contents.json` 首字母大写）
- 不允许在曲目目录下放其他文件（未来如需附加资源，另开规范）

---

## 6. 不合规示例

| 写法 | 问题 |
|---|---|
| `members/luo-tianyi/` | 用了拼音，应为 `洛天依` |
| `members/洛天依·/` | 含不允许的符号 `·` |
| `members/洛 天依/` | 含空格 |
| `songs/zhi-dao-zui-hou-yi-tian/` | 用了拼音转写 |
| `songs/某曲(上)/` | 含括号 |
| `songs/ホシゾラ/` | 假名不在允许字符集内 |
| `contents.json` | 文件名首字母必须大写 |
