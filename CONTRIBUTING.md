# 贡献指南

感谢你愿意为 `Conts-VSinger` 添砖加瓦。本文件说明贡献流程与规范，提交前请通读。

---

## 1. 你能贡献什么

- 新增曲目（最常见）
- 修正已有数据（P主、日期、链接等）
- 补充已获授权的歌词
- 改进工具脚本、文档、CI

---

## 2. 三种提交方式

### 方式 A：会命令行（推荐）

```bash
git clone https://github.com/kun14s/Conts-VSinger.git
cd Conts-VSinger
pip install -r requirements.txt

python tools/new_song.py "乐正绫" "直到最后一天"
# 脚手架产出默认不合格，validate.py 会逐条告诉你要补什么：
# 填 members/yuezheng-ling/songs/zhi-dao-zui-hou-yi-tian/Contents.json
# 按需填写 Lyrics.txt（external 时把占位链接换成真实来源链接）
```

```bash
python tools/validate.py --strict      # 与 CI 一致
python tools/build_index.py            # 重建 songs.json 与 members/index.md
python tools/build_index.py --check    # 确认索引已同步（CI 也跑这一步）

git checkout -b add-song-zhi-dao-zui-hou-yi-tian
git add .
git commit -m "feat: 新增 乐正绫 - 直到最后一天"
git push origin add-song-zhi-dao-zui-hou-yi-tian
```

然后开 PR。

### 方式 B：不想碰命令行

开一个 New Song Issue（`.github/ISSUE_TEMPLATE/new-song.yml`），填表即可。维护者会帮你转成 PR。

### 方式 C：修正数据 / 版权移除

开 Fix Issue（`.github/ISSUE_TEMPLATE/fix-data.yml`），说明目标曲目 id 与修正内容。

---

## 3. 新增曲目检查清单

- [ ] 成员 slug 已在 `tools/new_song.py` 的 `MEMBER_SLUGS` 登记
- [ ] 曲目目录 slug 符合 `docs/naming.md`
- [ ] `Contents.json` 的 id 等于 `<成员slug>/<曲目slug>`，与路径一致
- [ ] `releaseDate` 为真实日期，不是占位的 `1970-01-01`
- [ ] `producers` 的 `lyricist` 与 `composer` 已填
- [ ] `source` 填了信息来源链接
- [ ] `lyricsType` 与 `Lyrics.txt` 实际内容一致
- [ ] 本地 `python tools/validate.py --strict` 通过（与 CI 同一标准）
- [ ] 本地 `python tools/build_index.py` 已更新 `songs.json` 与 `members/index.md`，且 `--check` 通过

---

## 4. 歌词收录规则（重点）

默认 lyricsType 为 external，不收录歌词正文。

只有满足以下任一条件，才可设 full 或 partial：

- 词作者/版权方明确书面授权
- 歌词以 CC-BY / CC-BY-SA / CC0 发布
- 歌词进入公有领域
- 版权方公开声明允许转载

提交 full/partial 时，PR 模板中必须勾选版权确认并附授权证明链接。
不确定时一律选 external。详见 `LYRICS_LICENSE.md`。

---

## 5. 提交信息规范

建议用 Conventional Commits 前缀：

- feat: 新增曲目
- fix: 修正数据
- docs: 文档
- chore: 工具、CI、依赖
- refactor: 脚本重构

示例：

feat: 新增 乐正绫 - 直到最后一天
fix: 修正 言和/某曲目 的 composer
docs: 补充 lyrics_format 示例

---

## 6. PR 要求

- 标题清晰，说明改了什么
- 勾选 PR 模板中的自查项
- CI 必须通过（`validate.yml`）
- 不覆盖他人已填写的字段
- 一个 PR 只做一件事，避免大杂烩

---

## 7. 不要做的事

- 不要手改 `songs.json` 或 `members/index.md`（它们由 `build_index.py` 生成）
- 不要在 external 的 `Lyrics.txt` 里放歌词正文
- 不要改已合并的 slug（会导致外部链接失效）
- 不要用中文、大写、下划线做目录名
- 不要提交 `.env`、密钥、临时文件

---

## 8. 版权争议

如果你是版权方，认为仓库收录的歌词侵权，请走 `LYRICS_LICENSE.md` 第 5 节的移除流程，不要直接开 PR 删改。

---

## 9. 行为准则

- 尊重所有 P主、创作者与贡献者
- 不争吵、不人身攻击
- 数据有争议时以可查证的来源为准
- 维护者有权回滚虚假声明版权状态的贡献