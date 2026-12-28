# 歌词文件格式

`Lyrics.txt` 为 UTF-8 纯文本，轻量标签，可读可机读。

---

## 1. 基本约定

- 编码：UTF-8，无 BOM
- 换行：LF
- 文件末尾：单个换行
- 行尾不留空格
- 一行一句

---

## 2. 头部标签

文件开头可放元信息标签，格式 [key:value]：

```text
[ti:66CCFF]
[ar:洛天依]
[by:杉田朗]
[lyrics:full]
```

| 标签 | 含义 |
|---|---|
| ti | 标题 |
| ar | 演唱者，多歌手用顿号连接，见下 |
| by | 词作者 |
| lyrics | full / partial / external，与 Contents.json 的 lyricsType 对应 |

### 多歌手的 [ar:] 写法

`[ar:]` 与 `Contents.json` 的 `singers` 对应：多歌手用顿号 `、` 连接，顺序与 `singers` 数组一致（第 1 位是归属成员）。

```text
# singers: ["洛天依", "乐正绫", "言和"]
[ti:某首合唱曲]
[ar:洛天依、乐正绫、言和]
[lyrics:external]
```

- 不要用逗号、斜杠或 `&` 连接，统一顿号，便于程序解析。
- 单人曲目就写单个名字，不加顿号。
- 脚手架和 GUI 新建曲目时会自动按这个格式生成占位文件。

---

## 3. 段落标签

用方括号标注段落，可带编号：

```text
[intro]
[verse 1]
[pre-chorus]
[chorus]
[bridge]
[outro]
```

段落标签单独成行，其后跟该段歌词。

---

## 4. 时间戳（可选）

如需同步歌词，可在每行前加 LRC 风格时间戳：

```text
[00:12.34]第一句歌词
[00:15.67]第二句歌词
```

时间戳格式 `[mm:ss.xx]`，与段落标签可共存：

```text
[chorus]
[00:45.00]副歌第一句
```

---

## 5. external 占位格式

`lyricsType=external` 时，`Lyrics.txt` 不含歌词正文，只放来源占位：

```text
[ti:某曲目]
[ar:洛天依]
[lyrics:external]
```

合唱 / 客串时 `[ar:]` 写全部歌手（顿号连接）：

```text
[ti:某首合唱曲]
[ar:洛天依、乐正绫]
[lyrics:external]
```

本曲歌词未获收录授权，请前往原始发布页查看：
https://www.bilibili.com/video/BVxxxxxxxxxx

必须包含来源链接，否则 `validate.py` 会警告。

---

## 6. none 格式

纯音乐等无歌词曲目，`Lyrics.txt` 可为空文件，或写：

```text
[lyrics:none]
```

---

## 7. 禁止事项

- 不要在 external 文件里放歌词正文
- 不要用 Markdown 语法（**加粗**、# 标题等）
- 不要混入注释性长段落，需要说明放 `Contents.json` 的 `notes`
- 不要用全角方括号【】代替半角 []

---

## 8. 示例（full）

```text
[ti:66CCFF]
[ar:洛天依]
[by:杉田朗]
[lyrics:full]

[verse 1]
（示例歌词行一）
（示例歌词行二）

[chorus]
（示例副歌行一）
（示例副歌行二）
```