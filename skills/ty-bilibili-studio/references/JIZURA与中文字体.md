# JIZURA 与中文字体

适用于片头、章节词、数字重点、作者反馈和水墨标题。日常字幕仍以可读性和口播同步为主。作者只要文字试样时直接生成试样，不启动整片制作。

## 调用本地工具

现有适配器已在 JIZURA 0.14.0 验证，通过原生 `J.plan` 和 `J.Renderer.frame` 渲染。源码使用上游 `build.py` 的排序方式加载核心与扩展包，跳过编辑器界面。项目保存上游 `VERSION`、来源和源码指纹，升级后重新试渲染。复用已有项目副本，不改第三方源码。需要获取时可使用作者指定的仓库，保留 LICENSE 和 THIRD_PARTY_NOTICES。

```bash
git clone https://github.com/852wa/JIZURA.git 项目/第三方/JIZURA
node scripts/render_html_video.cjs --list-presets
node scripts/render_html_video.cjs --list-fonts
node scripts/render_html_video.cjs \
  --jizura 项目/第三方/JIZURA \
  --preset ink --text 代码造鲸 \
  --out 项目/动效/水墨试样 \
  --width 1280 --height 720 --fps 30 --duration 4 \
  --transparent --preview
```

以上水墨试样直接使用内置 Ma Shan Zheng。试用第二款时加 `--brush-font assets/fonts/ZhiMangXing-Regular.ttf`。完整视频可在时间轴里填 `fonts.body`、`fonts.display`、`fonts.mono`，省略 `fonts.brush` 即使用内置毛笔字。命令行的 `--font` 会覆盖时间轴中的所有字体，若用它指定正文，同时传 `--brush-font assets/fonts/MaShanZheng-Regular.ttf` 保持水墨字形。毛笔字的优先级为 `--brush-font`、`--font`、`fonts.brush`、内置默认。JSON 路径相对于 JSON 文件，命令行路径相对于工作目录。试样输出到空目录。

输出包括带 alpha 的 PNG 序列、每个标题的入场／停留／退场样帧、预览 MP4、字体与效果报告，以及可再次传给 `--config` 的 `timeline.source.json`。H.264 预览铺上配置背景，透明信息保留在 PNG 中。脚本不合成新配音。

## 选择与调整模板

[模板配置](../assets/jizura-presets.json)提供五款起点，按语义选用。可在标题的 `motion` 中覆盖参数，不必修改技能文件。

| preset | 常见用途 | 入场／停留／退场 | 字体角色 |
|---|---|---|---|
| tech | 模型名、片头 | 碎片集合／呼吸／切片退出 | display |
| step | 流程节点、技术术语 | 逐字输入／停留／擦除 | body |
| number | 少量关键数字 | 弹出／呼吸／缩小 | display |
| ink | 毛笔片名、情绪转折 | 波纹显现／墨色变化／晕染消散 | brush |
| feedback | 作者提出的修改意见 | 擦入／漂移／模糊退出 | brush |

标题可以配置 `start`、`end`、`text`、`preset`、`fontRole`、`seed`、`x`、`y`、`scale` 和 `motion`。`x/y` 为画布比例，默认中心在 `.5/.44`。`scale` 为动效层相对全画布的缩放，默认保留较大的文字。`motion` 可覆盖 `enter/hold/exit`、`inDur/outDur`、`motion`、`layout`、`track`、`treat/treatP`、`color/accent` 和 `scale`。直接使用引擎名称，脚本检查注册表及最终计划，不接受不存在的名称后静默降级。

```json
{
  "start": 0,
  "end": 4,
  "text": "代码造鲸",
  "preset": "ink",
  "fontRole": "brush",
  "motion": {"color": "#FFF4DF", "scale": 0.95}
}
```

固定 seed、字体文件、引擎版本、模板和时间轴后，按同一输出时间采样。保留足够时间让观众读完整。优先查看几秒钟试样和同一标题的多张样帧，再决定是否适合全片。已有制作授权时可直接迭代，无需新增确认流程。

## 动效字体从哪里下载

JIZURA 负责显现、晕染和消散，字形来自本地字体文件。先沿用作者指定或已定稿的字形。方汤圆默认用[立体漫画字](漫画字与动作节拍.md)与[固定漫画片尾](标准片尾.md)。明确选用水墨标题、反馈短句或旧版水墨「一键三连／加关注」时用《深海之上》对照图第一款 Ma Shan Zheng。下表三款均已随 Skill 保存，可离线调用，无需安装到系统或访问旧项目。

| 字体与用途 | Skill 内置文件 | Google Fonts 官方下载 | 对应授权 |
| --- | --- | --- | --- |
| ① Ma Shan Zheng，厚实的重点词与水墨片尾 | [MaShanZheng-Regular.ttf](../assets/fonts/MaShanZheng-Regular.ttf) | [下载 TTF](https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/MaShanZheng-Regular.ttf) | [OFL](https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/OFL.txt) |
| ② 钟齐志莽行书，流畅的片名与章节转场 | [ZhiMangXing-Regular.ttf](../assets/fonts/ZhiMangXing-Regular.ttf) | [下载 TTF](https://raw.githubusercontent.com/google/fonts/main/ofl/zhimangxing/ZhiMangXing-Regular.ttf) | [OFL](https://raw.githubusercontent.com/google/fonts/main/ofl/zhimangxing/OFL.txt) |
| ③ 有字库龙藏体，手写批注和修改意见 | [LongCang-Regular.ttf](../assets/fonts/LongCang-Regular.ttf) | [下载 TTF](https://raw.githubusercontent.com/google/fonts/main/ofl/longcang/LongCang-Regular.ttf) | [OFL](https://raw.githubusercontent.com/google/fonts/main/ofl/longcang/OFL.txt) |

正文和技术参数可用 [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 或 [Adobe 思源黑体](https://github.com/adobe-fonts/source-han-sans/releases)，注释可选[霞鹜文楷](https://github.com/lxgw/LxgwWenKai/releases)，出版风标题可选[思源宋体](https://github.com/adobe-fonts/source-han-serif/releases)。这些字体按需从官方目录或发布页获取，选支持简体中文的 TTF 或 OTF，保存该版本授权。

## 复用、补下载和验收

1. 从[字体目录清单](../assets/fonts/catalog.json)读取本地文件名、版本、TTF 和授权的下载地址与 SHA-256。跨机器交接时，把实际用到的字体及对应的 `名称-OFL.txt` 一起放到项目 `字体/`，在时间轴使用项目相对路径。不要让不同字体的同名 `OFL.txt` 相互覆盖。
2. 只有缺文件或选用新字体时才下载。用上表直链分别获取字体和授权，在新目录核对后使用。恢复旧版时两份文件的指纹都要与清单一致。若下载中断或上游 `main` 已更新，保留已验证副本。采用新版另记来源、版本和新指纹，重新检查字形。渲染阶段只读本地文件。
3. 按字体角色分别检查本期实际文案。指定原句或引文缺字时优先换用覆盖完整的字体，保留原文。样帧检查入场、停留、退场，防止笔画被裁切或遮住。

```bash
python3 scripts/inspect_font.py assets/fonts/MaShanZheng-Regular.ttf \
  --text '代码造鲸 一键三连 加关注' --report 项目/验收/字体.json
```

渲染器按角色检查 cmap，通过 `J.loadFontFile` 注册字体，再等待 `document.fonts.load` 并检查 `document.fonts.check`。在 `render-report.json` 核对 `fonts.brush.sha256` 和 `fonts.brush.missing`，确认毛笔标题的 `browser.titles[].font` 等于 `browser.fonts.brush.key`。仅凭 CSS 字体名或 `document.fonts.ready` 无法确认实际字形。

## 本次发现的问题

原关键词效果弱，来自同一黑体、近似居中排版、较低 motion、关闭额外效果和大量静止停留的组合，再把全高清动效层缩到约 590～770 像素宽。旧入口也没有显式载入目标字体。设计时同时观察字形、字重、尺寸、排版和运动，单换字体或 seed 往往不够。

水墨模板使用引擎原生 `wzSeigaiha`、`wzNotan`、`wzSumiNijimi`。枯笔纹理 `wzKasure` 的默认擦除较强，可能切断笔画，因此模板默认不叠加枯笔。需要时通过 `motion.treat` 和 `motion.treatP` 单独启用。0.14.0 中条纹数量为 `round(52 + 40*d)`，本次试样用过 `d=-1` 减少擦除，超出了该效果随机生成的常用范围，只作为可调试样参数，升级引擎后需重新观察。

持续可见且难以读清的笔画破碎、过短的停留、缩得过小的文字，都应在样帧与视频预览中调整。技术步骤可以克制，高潮标题可以更夸张，按本期节奏选择。
