# 贡献指南

感谢你愿意为 `Conts-VSinger` 添砖加瓦。本文件说明贡献流程与规范，提交前请通读。

---

## 1. 你能贡献什么

- 新增曲目（最常见）
- 新增/修正成员信息（`member.json`）
- 修正已有曲目数据（P 主、日期、链接等）
- 补充已获授权的歌词
- 改进工具脚本、文档、CI

---

## 2. 提交方式

### 方式 A：本地 GUI（`songs.py`，推荐给不想手写 JSON 的贡献者）

需要 Python 3 和自带的 `tkinter`，无需额外 `pip` 依赖。

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
python songs.py
```

界面说明：

- 左侧树显示所有成员，即使该成员暂时没有曲目
- 点击成员节点：编辑 `members/<成员>/member.json`
- 点击曲目节点：编辑 `Contents.json` 与 `Lyrics.txt`
- 顶部可新建成员、新建曲目、删除当前选中项、保存、校验
- **多歌手（合唱 / 客串）**：元数据表单里 `singers` 是「一行一位歌手」的文本框；新建曲目时先选归属成员（主唱），再在「合唱 / 客串成员」框里按住 Ctrl 多选
- 左侧树会把合唱曲目在归属成员下标注「（+乐正绫）」，同时在客串成员的「参演 · 合唱 / 客串」分组里再列一次；搜索框也可以按歌手名搜
- 保存曲目时，若 `lyricsType` 为空或不在 `full / partial / none / external` 中，会阻止保存；`copyright` 为空/非法也会阻止保存
- 保存曲目时，`singers` 第 1 位必须等于曲目所在的成员目录名；改了归属成员会被拦下，需另建目录
- 保存成员时，检查 `id` 与目录名一致，以及 `name`、`nameEn`、`engine`、`language` 等必填项
- “校验”按钮调用 `tools/validate.py`

GUI 只负责编辑数据文件，**不会自动重建索引**。保存后提交前仍需执行：

```bash
python tools/validate.py --strict      # 与 CI 一致
python tools/build_index.py            # 重建 songs.json 与 members/index.md
python tools/build_index.py --check    # 确认索引已同步
```

然后创建分支、提交、开 PR：

```bash
git checkout -b add-song-zhidaozuihouyitian
git add .
git commit -m "feat: 新增 乐正绫 - 直到最后一天"
git push origin add-song-zhidaozuihouyitian
```

### 方式 B：命令行（`tools/new_song.py`，推荐给熟悉 CLI 的贡献者）

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
pip install -r requirements.txt

python tools/new_song.py "乐正绫" "直到最后一天"
# 生成 members/乐正绫/songs/直到最后一天/（目录名 = 参数原样，不转拼音）
# 脚手架产出默认不合格，validate.py 会逐条告诉你要补什么：
# 填 members/乐正绫/songs/直到最后一天/Contents.json
# 按需填写 Lyrics.txt（external 时把占位链接换成真实来源链接）

# 合唱 / 客串：第一个参数是归属成员（主唱），--singers 追加其他歌手，可重复，
# 也可以写成 --singers "乐正绫、言和"
python tools/new_song.py "洛天依" "某首合唱曲" --singers "乐正绫" --singers "言和"
```

```bash
python tools/validate.py --strict      # 与 CI 一致
python tools/build_index.py            # 重建 songs.json 与 members/index.md
python tools/build_index.py --check    # 确认索引已同步（CI 也跑这一步）

git checkout -b add-song-zhidaozuihouyitian
git add .
git commit -m "feat: 新增 乐正绫 - 直到最后一天"
git push origin add-song-zhidaozuihouyitian
```

然后开 PR。

### 方式 C：完全不想碰本地仓库

开一个 New Song Issue（`.github/ISSUE_TEMPLATE/new-song.yml`），填表即可。维护者会帮你转成 PR。

### 方式 D：修正数据 / 版权移除

开 Fix Issue（`.github/ISSUE_TEMPLATE/fix-data.yml`），说明目标曲目 id 与修正内容。

---

## 3. 新增曲目检查清单

- [ ] 成员目录名 = 成员名本身（只允许中文、A-Z a-z、0-9）
- [ ] 若新建成员，`members/<成员>/member.json` 的 `id` 与目录名一致，必填字段完整
- [ ] 曲目目录名 = 曲目标题本身，符合 `docs/naming.md`
- [ ] `Contents.json` 的 `id` 等于 `<成员名>/<曲目名>`，与路径一致
- [ ] `singers` 已填：恒为数组（单人写 `["洛天依"]`，不写裸字符串），且第 1 位等于归属成员（= 曲目所在成员目录名）
- [ ] 合唱 / 客串涉及的其他成员，都在 `members/` 下有对应目录（否则 `validate.py` 会警告）
- [ ] `releaseDate` 为真实日期，不是占位的 `1970-01-01`
- [ ] `duration` 已填曲目时长（`m:ss` 或 `h:mm:ss`，如 `3:20`）。命令行 `--duration 3:20` 或 GUI 新建对话框可直接填；两个模板都会生成这个键但默认留空，`validate.py` 对留空 / 缺失只给警告，`--strict` 下会失败
- [ ] `producers` 的 `lyricist` 与 `composer` 已填
- [ ] `source` 填了信息来源链接
- [ ] `lyricsType` 已填写且合法，并与 `Lyrics.txt` 实际内容一致
- [ ] `copyright` 已填写且合法
- [ ] 本地 `python tools/validate.py --strict` 通过（与 CI 同一标准）
- [ ] 本地 `python tools/build_index.py` 已更新 `songs.json` 与 `members/index.md`，且 `--check` 通过
- [ ] 若使用 `songs.py`，保存后已重新运行上述校验与索引脚本

### 多歌手（合唱 / 客串）怎么记

合唱曲目**只建一份目录**，避免同一首歌在多个成员下重复出现：

| 字段 | 单人曲目 | 合唱 / 客串曲目 |
|---|---|---|
| 目录位置 | `members/<成员>/songs/<曲目>/` | `members/<归属成员>/songs/<曲目>/` |
| `singers` | `["洛天依"]` | `["洛天依", "乐正绫", "言和"]` |
| 数组第 1 位 | — | 归属成员，必须等于曲目所在的成员目录名 |
| 其余位置 | — | 合唱 / 客串成员，顺序即演唱顺序 |
| `Lyrics.txt` 的 `[ar:]` | `[ar:洛天依]` | `[ar:洛天依、乐正绫、言和]` |

规则要点：

- **归属成员怎么定**：一般是主唱 / 首位演唱者；多人对唱难以判断时按发布时标注的第一位歌手。
- 数组里不要写重复成员；只排到一位歌手时，直接写字符串，别写成长度为 1 的数组。
- 合唱 / 客串成员必须在 `members/` 下有目录；脚手架会自动补齐成员骨架，GUI 会提示你补。
- 归属成员一旦定了就别改：`id` 与目录路径绑定，换归属成员等于换路径，需新建目录并删除旧目录。

---

## 4. 歌词收录规则（重点）

默认 `lyricsType` 为 `external`，不收录歌词正文。

只有满足以下任一条件，才可设 `full` 或 `partial`：

- 词作者/版权方明确书面授权
- 歌词以 CC-BY / CC-BY-SA / CC0 发布
- 歌词进入公有领域
- 版权方公开声明允许转载

提交 `full` / `partial` 时，PR 模板中必须勾选版权确认并附授权证明链接。
不确定时一律选 `external`。详见 `LYRICS_LICENSE.md`。

`lyricsType` 不允许留空；`songs.py` 保存时会直接拦截为空或非法枚举值的曲目。

---

## 5. 提交信息规范

建议用 Conventional Commits 前缀：

- feat: 新增曲目 / 新增成员
- fix: 修正数据
- docs: 文档
- chore: 工具、CI、依赖
- refactor: 脚本重构

示例：

```text
feat: 新增 乐正绫 - 直到最后一天
fix: 修正 言和/某曲目 的 composer
docs: 补充 lyrics_format 示例
```

---

## 6. PR 要求

- 标题清晰，说明改了什么
- 勾选 PR 模板中的自查项
- CI 必须通过（`validate.yml`）
- 不覆盖他人已填写的字段
- 一个 PR 只做一件事，避免大杂烩
- 若修改了曲目/成员数据，确认 `songs.json` 与 `members/index.md` 已同步

---

## 7. 不要做的事

- 不要手改 `songs.json` 或 `members/index.md`（它们由 `build_index.py` 生成）
- 不要在 `external` 的 `Lyrics.txt` 里放歌词正文
- 不要改已合并的目录名与 `id`（会导致外部链接失效）
- 不要用中文、大写、下划线做目录名
- 不要让 `lyricsType` 为空或使用非法值；`songs.py` 会阻止保存，手工编辑时也请自行检查
- 不要提交 `.env`、密钥、临时文件

---

## 8. 版权争议

如果你是版权方，认为仓库收录的歌词侵权，请走 `LYRICS_LICENSE.md` 第 5 节的移除流程，不要直接开 PR 删改。

---

## 9. 行为准则

- 尊重所有 P 主、创作者与贡献者
- 不争吵、不人身攻击
- 数据有争议时以可查证的来源为准
- 维护者有权回滚虚假声明版权状态的贡献