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
| ar | 演唱者 |
| by | 词作者 |
| lyrics | full / partial / external，与 Contents.json 的 lyricsType 对应 |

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