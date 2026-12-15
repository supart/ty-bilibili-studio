# B 站投稿与恢复

## 本地清单

为每期建立独立投稿目录。复制 [submission.example.json](../assets/submission.example.json) 为 UTF-8 `submission.json`，按本期情况替换所有示例字段。路径相对于清单。用 `inspect_video.py` 输出的 SHA-256 和 `inspect_video.inspect_cover(path, ratio)` 或系统文件哈希工具记录两张封面及视频的确认版本。预检不一致时找出变更原因，勿直接用新哈希掩盖错误。AI 声明按本期实际情况设置。`submitted` 和 `scheduled` 均为 `false`。

`normal` 模式不写 event。`specified_event` 写入已核实 event。`discover_event` 先写 event_candidates 路径和 `event_confirmed: false`，不能携带未选定的活动规则。作者选定后再改为已确认活动稿。

投稿标题最多 80 字，空格、标点和活动后缀计入总长。本地 `prepare_submission.py` 按 Unicode 字符数预检并报告 `title_chars` 与 `title_max_chars`，网页计数仍须回读核对。超过上限时保留原文并提供精简建议，修改作者标题须按其意见处理。

运行本地预检：

```powershell
python -X utf8 scripts/inspect_video.py "主片.mp4"
python -X utf8 scripts/prepare_submission.py "submission.json" --preview "本地预览.md"
python -X utf8 scripts/verify_submission.py "submission.json" "observed.json"
```

预检不控制网页。上传、存稿、恢复和人工审核分开记录。`submitted` 必须为 false，最终投稿由作者本人点击。

## 网页流程

上传新视频时，从新建上传入口进入空白投稿页，重新选择本期成片并填写资料。已有草稿保持原样，不打开、继续编辑、更换视频、覆盖、删除或丢弃。若页面提示存在未提交稿件，不点击“继续编辑”或会丢弃旧稿的选项，直接使用新建上传入口。若当前载入的是已保存草稿，保留原稿，另从新建上传进入本期任务。只有作者明确指定恢复或修改某条草稿时，才进入该草稿并按指定范围操作。

接续本次尚未存稿的新上传页面时，核对源文件名、标题和上传状态后继续，不重复上传。每次重读界面，不复用旧控件编号。上传完成要看到文件行的“上传完成”，100% 进度本身不够。

在创作声明中按实际情况选择 AI 内容声明，自制声明与 AI 声明独立处理。普通投稿确认无活动关联。活动投稿先选分区，等待官方参与话题刷新，再点选对应话题并核实专属图标。普通标签逐个确认，不能用文字标签代替官方关联。

简介使用页面可见编辑区，按段落回读。用户已修改标题时保留网页标题和作者原有空格、标点，不能用旧清单覆盖。作者选择的合集保留原样。平台要求的标题后缀与作者标题冲突时报告差异，等待作者处理。

封面默认 4:3 首页推荐和 16:9 个人空间分别上传，关闭双比例同步并目检两个预览。不同页面布局按页面比例提示适配。没有对应封面时把缺项列给人工审核。

存稿前在本期新上传页面回读完整标题、上传状态、简介、分区、话题、标签、声明、封面、合集和定时状态。仅点击独立的「存草稿」，等待当前标题的条目出现，核对时间和封面，记录该条目的草稿 ID。保留草稿列表，不自动通过编辑入口重新打开任何已保存草稿。将存稿前回读与保存后列表证据分别记录，不声称已验证保存后全部字段。没有独立存稿按钮时保留当前编辑页，明确说明是否有自动保存证据。

作者明确指定恢复某条草稿时，先核对指定草稿的身份。恢复后分 P 可能只显示稿件标题，需结合已有上传记录和同一草稿卡片核对来源。恢复授权不包含用另一支新视频覆盖该草稿。

## observed.json

按 [observed.example.json](../assets/observed.example.json) 记录网页实读结果。未知值保持 null。`video` 为含扩展名的本地选片文件名。`supported_covers` 为网页实际提供的比例列表。确认每个画布的图像和裁切后，`covers` 填入对应选图原件的 SHA-256，勿将原件哈希当作网页压缩图的哈希。`draft_status` 仅据实写 `saved`、`auto_saved`、`unavailable`。缺项或失败时单独报告，`review_ready` 仅表示所填记录通过核对。

存稿后页面进入草稿列表时，`editor_open` 记 false，`draft_list_open` 记 true。保存结果须有本期标题对应的列表条目证据，不为满足核验字段而重新打开草稿。

普通稿的 linked_topic 应为空字符串或 null。活动稿必须等于已选官方话题。核验脚本以 ai_note 判断是否需要 AI 声明，非 AI 稿不强制勾选。

不能存凭证、密钥、cookie 或会话链接。登录、验证码、新协议接受和平台无法回读的状态交由作者接管。
