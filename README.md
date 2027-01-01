# TY Bilibili Studio

**简体中文** · [English](README.en.md) · [离线试跑](#离线试跑) · [直接用成片投稿](#直接用成片投稿) · [MIT](LICENSE)

## Live2D 角色解说 · 同一句台词，为什么第二遍更像在说话？

https://github.com/user-attachments/assets/7254d471-ce39-4c76-9da7-a76f6b6f2a81

**10 秒有声对照**　`0:00` 只动嘴 → `0:03.73` 完整表演 → `0:07.47` 左右同屏

先看嘴，再看眼睛。前两遍用同一段中文配音，嘴巴跟着声音自动开合。第二遍让角色先瞥一眼、再转头接话。最后左右同屏，听同一句致谢。

[用自己的角色试一遍](skills/ty-bilibili-studio/references/npc-dialogue.md) · [从外语参考到中文配音](skills/ty-bilibili-studio/references/npc-voice.md) · [单独打开视频](https://github.com/user-attachments/assets/7254d471-ce39-4c76-9da7-a76f6b6f2a81)

这里展示的是录制视频。角色模型、贴图和音色样本不随工具分发。想看怎样把一次操作剪成几个镜头，可以读[角色试玩与技术拆解](skills/ty-bilibili-studio/references/角色试玩与技术拆解.md)。

## 从视频制作到投稿

把成片、两张封面和文案交给 Codex，让它核对文件，在 B 站创作中心上传、填表、保存草稿，再把编辑页交还给你。**最终发布由你亲自点击。**

我是独立开发者方汤圆。第一次做游戏宣传片时，我在上传过程中改了标题，还要给首页和个人空间分别换封面。第二次，我把这些操作做成了一个 Skill，拿它上传了介绍这个 Skill 的视频。这个仓库保留了我最在意的几个细节。

- **你改过的标题优先。** 草稿恢复后按网页上的完整标题核对，连空格和标点一起保留。
- **封面分开检查。** 4:3 给首页推荐，16:9 给个人空间。支持独立构图时，分别选图再看预览。
- **存完核对。** 先在草稿列表核对保存结果。你明确要求复查时，再打开指定稿件核对简介、话题、封面和声明。
- **制作和投稿分开。** 可以只做策划、HTML 逐帧画面、JIZURA 文字动效、配音字幕、混音和封面，最终发布仍由你亲自点击。

## 用自己的角色做解说

从 [下载页](https://github.com/supart/ty-bilibili-studio/releases/latest) 获取完整 Skill，或者直接读下面的源码。可以只做本地视频，不登录 B 站。

| 想实现的效果 | 入口 |
| --- | --- |
| 让角色说中文 | 用自己的单人干声或 [TY 中文母本工作流](skills/ty-bilibili-studio/references/npc-voice.md)。逐句确定音色和读法。 |
| 看同一段话只动嘴和完整表演的差别 | [口型与表演](skills/ty-bilibili-studio/references/npc-dialogue.md)从声音自动提取开合，另外编排转头、视线和眉眼。[导出帧表](skills/ty-bilibili-studio/scripts/npc_video_frames.mjs)供视频逐帧渲染。自备模型及其参数映射。 |
| 做立体标题、三连动画和渐黑片尾 | [漫画字](skills/ty-bilibili-studio/references/漫画字与动作节拍.md)与[三连片尾](skills/ty-bilibili-studio/references/标准片尾.md)由源码绘制。需自备指定版本的字体。 |
| 做 DVD 式滑动署名 | [可选防伪水印规则](skills/ty-bilibili-studio/references/防伪水印.md)含多点碰撞、反弹和逐帧验收方法。 |

```text
$ty-bilibili-studio
用目录里的角色模型和中文干声做一句解说。先确认嘴部参数，
给我一份能在同一时刻切换「只动嘴」和「完整表演」的本地预览。
```

## 直接用成片投稿

安装后，把下面这段发给 Codex。文件名替换成你自己的，先在可供 Codex 操作的浏览器里登录 B 站。

```text
$ty-bilibili-studio
请把本期目录里的 成片.mp4 上传到 B 站，按普通投稿准备。
首页用 首页.jpg，个人空间用 横版.jpg，标题、简介、标签见 投稿文案.md。
保留我在网页上改过的标题和合集。保存草稿后重新打开，列出需要我核对的地方。
最后由我手动发布。
```

要换一种投稿方式，只需改第一句。没指定时，助手会先问一次。续接同一稿件会沿用本期选择。

| 你想做什么 | 可以直接说 |
| --- | --- |
| 仅本地检查 | `只检查视频、双封面和章节时间，生成预览，不上传。` |
| 普通投稿 | `按普通稿准备，检查有没有带入上期活动。` |
| 指定活动 | `参加我给的活动，先看官方细则，再核对标题后缀和官方话题。` |
| 找活动 | `帮我找适合这条开发实录的 B 站活动，列出截止时间、参赛要求和原文，等我选。` |
| 断点恢复 | `从草稿箱找回上一条，保留我改的标题，检查是否漏了个人空间封面，不要重传。` |

遇到登录、验证码或新协议，由你在浏览器里处理。活动有自动化限制时，相关操作交给作者。工具不会代发评论、私信、开通推广或设置定时发布。

## 安装

本地工具使用 **Python 3.11+**。请先准备 `ffmpeg` 和 `ffprobe`，确保终端能运行这两个命令。建议在独立 Python 环境内安装依赖。以下命令从你放置项目的位置开始运行。

也可以从 [Releases](https://github.com/supart/ty-bilibili-studio/releases/latest) 下载指定版本的 Skill 压缩包。解压后，将 `ty-bilibili-studio` 文件夹复制到你的 skills 目录。版本号、更新内容和校验文件都随对应 Release 提供。

```sh
git clone https://github.com/supart/ty-bilibili-studio.git
cd ty-bilibili-studio
python -m pip install -r skills/ty-bilibili-studio/requirements.txt
python tools/install.py
```

安装器只复制 [Skill 目录](skills/ty-bilibili-studio) 到 `~/.agents/skills/ty-bilibili-studio`，遇到已有安装会停下。使用自定义目录时运行 `python tools/install.py --skills-dir "你的 skills 目录"`。也可直接复制整个 `skills/ty-bilibili-studio` 文件夹。打开新会话，输入 `$ty-bilibili-studio` 调用。

如果 Python 命令在你的系统中叫 `python3`，请相应替换。FFmpeg 未加入 PATH 时可用环境变量 `BILI_FFMPEG`、`BILI_FFPROBE` 指向可执行文件。让运行 Skill 的终端使用同一个 Python 环境。

## 离线试跑

在仓库根目录运行以下命令，无需安装 Skill、登录 B 站或提供自己的素材。

```sh
python -X utf8 examples/offline_demo.py
```

打开 `work/demo/preview.md`。你会看到一个 2 秒测试片的文件名、画幅、帧率、两张封面、文案和章节。演示同时生成 `submission.json`，可以对照它学习如何填写清单。再次试跑可指定新目录 `--out work/demo2`。

试着把 `home.jpg` 换成一张横图，再运行下面的命令。预检会指出画幅或文件指纹发生了变化。

```sh
python -X utf8 skills/ty-bilibili-studio/scripts/prepare_submission.py work/demo/submission.json
```

## 从录屏开始制作

```text
$ty-bilibili-studio
从我的产品录屏剪一条 80 秒横屏演示。开头先给结果，中间保留一段完整操作。
帮我写分镜和旁白，字幕用空格表示停顿，导出 SRT 和 ASS。
交付两个比例的封面、成片和投稿文案。这次只做本地交付。
```

| 阶段 | 工作方式 |
| --- | --- |
| [策划与分镜](skills/ty-bilibili-studio/references/视频策划与分镜.md) | 围绕一个能在实录中看见的结果安排开场、实操和片尾 |
| [录制与剪辑](skills/ty-bilibili-studio/references/自动录制与剪辑.md) | 根据已有工程和素材编排录制、选镜和渲染，保留原始文件 |
| [旁白与字幕](skills/ty-bilibili-studio/references/配音字幕与混音.md) | 默认给原始旁白加 10% 振幅，检查峰值及原声留白。字幕去句读，保留 `4:3`、`app.js` 等技术符号 |
| [封面](skills/ty-bilibili-studio/references/封面制作规范.md) | 分别构图，缩到小图检查标题、人物和边缘 |
| [HTML 视频与 JIZURA](skills/ty-bilibili-studio/references/HTML视频制作.md) | 用 JSON 时间轴组织真实素材，逐帧生成 HTML 画面，按字体角色和固定 seed 验收文字动效 |
| [配乐与标准片尾](skills/ty-bilibili-studio/references/背景音乐选用.md) | 先查已有分轨和授权，再按旁白避让；完整视频默认预留一次四项片尾 |
| [项目复盘与 Skill 协作](skills/ty-bilibili-studio/references/项目复盘与Skill协作.md) | 从源码、素材和验收记录提炼可复用方法，区分通用规则和本期参数 |
| [活动](skills/ty-bilibili-studio/references/活动投稿检查.md) | 查官方细则、时长、首发要求和指定话题，等作者选择 |
| [投稿与恢复](skills/ty-bilibili-studio/references/B站投稿实操.md) | 核对文件行的上传完成状态，保存后回读网页，再交给作者 |

## 运行边界

仓库包含 [Skill 指令](skills/ty-bilibili-studio/SKILL.md)、[制作偏好](skills/ty-bilibili-studio/defaults.json)、[本地脚本](skills/ty-bilibili-studio/scripts) 和 [清单模板](skills/ty-bilibili-studio/assets)。Python 脚本负责媒体检查、字幕处理、旁白增益和核对记录。具体影片的镜头、剪辑和渲染由 Codex 根据你的素材与可用工具完成。

网页操作需要支持浏览器控制和本地选文件的环境，以及你的授权和登录状态。只有本地脚本时，可以生成预览并手工填表。`review_ready` 表示提供的网页记录与计划相符，平台转码、审核和活动资格需分别确认。

TY Voice 的 `ty-tts` 与 FHL 图片生成是可选工具，需另行安装和授权。已有配音和封面可直接复用。仓库不含这些服务、模型、账号信息或原始影片。请把每期材料放在单独的目录中，分享问题时去掉私人路径、草稿链接和未公开文案。

## 开发与反馈

在仓库根目录使用 Python 3.11+ 运行：

```sh
PYTHONPATH=".:skills/ty-bilibili-studio/scripts" \
  python -X utf8 -m unittest discover -s tests -v
```

测试使用临时合成素材，覆盖旁白实际解码、字幕往返转换、文件错配、活动话题和草稿状态。欢迎在 [Issues](https://github.com/supart/ty-bilibili-studio/issues) 提供脱敏的复现步骤和实际结果。

维护者发布步骤见 [RELEASING.md](RELEASING.md)。

方汤圆 · [@supart](https://github.com/supart) · [MIT License](LICENSE) · 独立开发，与哔哩哔哩官方无隶属关系。
