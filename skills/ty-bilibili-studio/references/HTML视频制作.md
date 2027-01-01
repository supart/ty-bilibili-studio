# HTML 代码化视频制作

适用于已有素材讲解、项目复盘、版本对比和文字动效。使用 JSON 主时间轴组织真实素材，HTML Canvas 合成画面，JIZURA 生成文字层，FFmpeg 封装预混音轨。这个入口不调用图像或视频生成模型。

## 建立工程

```bash
node scripts/render_html_video.cjs --init 项目/介绍片工程
```

得到可编辑的 `timeline.json`。按实际素材填写字体、场景、关键词与字幕。模板文字明确为示例，引用作者反馈和源码时换成真实内容，并在对应对象附上 `evidence` 记录来源。`evidence` 供制作复核，不直接画到视频。

方汤圆新片先渲染正文和无叠字的尾镜头，按[固定漫画片尾](标准片尾.md)用 `scripts/render_comic_outro.py` 合成后接回一次，不填 `spec.outro`。只有明确重建[旧版水墨片尾](旧版水墨片尾.md)才调用 `--init-outro`。普通 `--init` 仅建正文示例，`--config` 渲染时严格按已有时间轴输出，便于重建和制作局部试样。

```bash
node scripts/render_html_video.cjs \
  --jizura 项目/第三方/JIZURA \
  --config 项目/介绍片工程/timeline.json \
  --font 项目/字体/正文字体.ttf \
  --display-font 项目/字体/标题字体.ttf \
  --brush-font assets/fonts/MaShanZheng-Regular.ttf \
  --mono-font 项目/字体/代码字体.ttf \
  --out 项目/渲染/第一版 --preview
```

如已在 JSON 配好各角色字体，省略命令行字体参数。`--font` 会覆盖各角色，示例额外用 `--brush-font` 为水墨标题指定内置字体。下载、授权和替换方法见[JIZURA 与中文字体](JIZURA与中文字体.md)。

Node.js 通过工作项目或技能目录的依赖寻找 Playwright，也支持 `BILI_PLAYWRIGHT_MODULE` 或 `--playwright` 指向模块目录。本机 Codex bundled runtime 作为可用时的后备。默认使用 Chrome，`--browser bundled` 使用 Playwright 的 Chromium。Python 的额外依赖见 `requirements.txt`，可用 `BILI_PYTHON` 指定解释器。实际渲染不请求远程字体或其他外网资源。

## 时间轴与图层

所有时间使用秒，区间为 `[start, end)`。`duration` 决定片长，输出帧数为 `ceil(duration*fps)`，报告区分请求时长和按帧取整后的编码时长。`scenes` 和 `cues` 各自不重叠，`titles` 可按需叠加。

| 字段 | 内容 |
|---|---|
| width、height、fps、duration | 输出尺寸、帧率和时长 |
| seed、background、transparent | 随机种子、底色及 PNG 透明输出 |
| fonts | body、display、brush、mono 对应本地字体文件 |
| media | 素材 ID 对应 src，视频可配置 in 指定源时间 |
| scenes | title、video、compare、quote 或 code 场景 |
| titles | JIZURA 标题，使用独立起止时间和模板 |
| cues | 已清洗的字幕文本和起止时间 |
| outro | 仅旧版水墨片尾区间、位置、图标、声线与旁白起点，见[旧版水墨片尾](旧版水墨片尾.md) |
| audio.src | 可选的已完成混音轨，编码时补齐尾部静音或裁到片长 |

场景示例可以替换示例工程中的 `media/scenes`。路径相对于 JSON，素材只读，音频在混音阶段处理。

```json
{
  "media": {
    "before": {"src": "../素材/第一版.mp4", "in": 12},
    "after": {"src": "../素材/第二版.mp4", "in": 14}
  },
  "scenes": [
    {
      "start": 0, "end": 4, "kind": "compare",
      "left": "before", "right": "after",
      "leftLabel": "第一版", "rightLabel": "第二版",
      "note": "对照时尽量选择同类动作或相近镜位",
      "evidence": "记录/作者反馈.md"
    }
  ]
}
```

`video` 使用 `media` 指定素材，`dim` 可适量压暗背景。`quote` 使用 `text`、`label` 和 `note`。`code` 使用 `lines` 和从 1 开始的 `highlightLines`，代码展示保持短小并保留上下文。`compare` 使用两路素材和各自标签。PNG/JPEG/WebP 可作为静态素材。`title` 场景提供章节标签，动态大标题放进 `titles`。舞台默认完整适配素材，不强行裁切。

## 渲染与复用

入口预先用 FFmpeg 按项目帧率抽取所选视频区间，保留源文件指纹、源起点和实际帧数。这样浏览器使用已确定的图像帧，无需靠实时播放或 seek 猜当前帧。源素材时长不足会报出缺少的帧数，不静默循环。输出帧率不代表源素材的原生帧率。

浏览器按 `n/fps` 调用舞台，逐帧输出 PNG。需要预览时用 FFmpeg 编码 H.264/yuv420p，可选封装 AAC 48 kHz。PNG 序列利于检查和后续合成，长片会占较多磁盘，已有 WebCodecs 工程可继续沿用其经过验证的流式编码入口。

本地服务器只发布显式登记的脚本、字体与素材，绑定回环地址，并阻止页面加载其他网络资源。输出目录保留媒体抽帧、PNG、样帧、字体结果、引擎指纹和时间轴。`timeline.source.json` 使用绝对素材路径，可传给 `--config` 在新目录重建。已合成的人声和预混音轨只读取，不触发重新生成。

## 验收与交付

新入口自动核对字体、JIZURA 最终计划、输出帧数与完整解码，生成 `render-report.json`。报告附每条字幕的实际像素宽度、自动换行情况和对应中间帧样图；先检查自动换行和溢出记录，再抽看字幕样图、开场、代码高亮及关键动效，留意文字是否遮住主体或引文。新字幕样式或关键动效先以代表性镜头做短样片，在真实输出尺寸和实际画面背景下检查字号、行距、位置、字体表现与对比度，再进行全片渲染。

字幕是否加底板按实际背景的可读性决定，可用描边、阴影、位置或底板解决对比不足，不固定套用黑底。强调音效字卡与常规对白字幕分开设计，不以普通字幕样式代替重点视觉。

定位线、尺寸辅助线和其他制作调试标记放在独立调试图层，正式渲染默认关闭。修改源动画、图片或预渲染素材后，重新生成依赖它的画面和合成结果；正式导出前核对 `render-report.json` 中媒体路径与 SHA-256，确保预览和成片都来自最新源文件。

`--transparent` 的 MP4 为有底色预览，不能当作含 alpha 的交付。

有音轨的正式成片继续使用 `inspect_video.py` 和响度检测，试听最终编码的 AAC。无声动效试样使用渲染报告检查，不要求它通过“必须有音轨”的成片预检。ASR 可帮助找漏字或异常，不证明音色一致，也不等于人工听审。报告中自动检查、人工看画和人工听审分开记录。

交付可播放成片、共用时间轴、导演稿、干声与混音、字幕、第三方字体授权及必要的验收资料。技术数据、历史过程和效果对比都对应可核实来源。不访问作者明确排除的版本和目录，素材不足时先完成有依据的章节。
