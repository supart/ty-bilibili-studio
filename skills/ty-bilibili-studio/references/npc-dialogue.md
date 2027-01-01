# 让角色自己开口

先确认说话人。只有需要角色说话时才驱动该角色，普通旁白、背景音乐、其他角色的笑声都不接入嘴部。默认在运行时控制模型已有变形，不修改原模型、动作文件或贴图。具体模型、SDK、参数表、声线和台词只放项目里。

## 从声线到可播放的一句

1. 现有中文音色直接使用。新角色按[外语原声与中文母本](npc-voice.md)做同句对照，选干净的中文母本后，换句验证，再由固定母本制作每个事件的中文干声。识别用于核对台词，**嘴的开合取自最终要播的那条音频**，不按字幕字数猜时长。
2. 在工作目录准备 `lines.json`，路径相对清单。`ty` 取通过时间验收的 TY 目录和从 1 开始的分句编号；也可用 `audio` + `text` 指定单人干声。这里假设第一句长度至少 0.45 秒。不要自动打包所有试音。

```json
{
  "fps":30,
  "lines":[
    {"id":"guide01","actor":"guide","ty":"npc-take01","index":1,
     "cues":{"look":[[0,0],[0.12,1],[0.30,1],[0.45,0]],
             "turn":[[0.08,0],[0.26,1],[0.45,0]]}},
    {"id":"reply01","actor":"visitor","audio":"reply.wav","text":"等等我"}
  ]
}
```

3. 在 Skill 根目录执行 `python scripts/npc_dialogue.py 工作目录/lines.json --out 工作目录/pack`。使用 Python 3.10+、NumPy、FFmpeg（可用 `BILI_FFMPEG` 指定）。输出须为新目录。`pack/dialogue.json` 与所选音频一起交付；把 `scripts/npc_dialogue.mjs` 放入项目模块目录。游戏端不需要 Python、ASR 或实时 TTS。优先 PCM WAV，避免编码前导静音和设备解码差异。

## 先让角色听见，再让角色开口

- **开口轨**：48 kHz 单声道，每帧前后多看约 7、9 毫秒，取去直流后的能量幅度，扣底噪、压缩动态、三帧平滑，输出 0–1。`adaptive` 按分句第 95 百分位校准，`fixed` 适合同一录音电平的一组对白。轻声不动先检查原声，整句大张嘴先看电平与模型端点。它能跟随停顿和重音，不能区分每个音素的唇形。
- **表演轨**：`cues` 用 `[句内秒数, 0–1 强度]` 缓入缓出，首尾外保持最近值。先看向声源，再转头、挑眉，重音点给一个短动作，最后收回镜头。只在需要处安排眨眼，避免每个字都点头。想让反应早于发声，保留干声前的静音或在上一镜单独排动作；不要把一句台词提前播放。仅换声线时也要重新计算开合、复核动作落点。
- **模型校准**：分别试闭合、中间、最大三个值，确认嘴部轮廓、牙齿、口腔遮罩和表情切换。一套开合值可同时带多个参数；笑容、闭口偏置等联动在项目映射函数中处理。参数能写入不代表画面会变。没有嘴部变形的立绘需另行绑定或准备口型素材。

## 游戏运行时

下例由页面入口加载，`rig` 只作示例，须换成目标模型实测值。一个说话人一个实例，普通点击防重复，允许剧情跳过时显式 `stop()`。不同说话人分别取自己的音频时间。

```js
import {createSpeaker} from "./npc_dialogue.mjs";
const url = new URL("./pack/dialogue.json", document.baseURI);
const {lines} = await (await fetch(url)).json();
const rig = {open:[["ParamMouthOpenY",0,1]], look:[["ParamEyeBallX",0,-0.6]],
             turn:[["ParamAngleX",0,-12]]};
const speaker = createSpeaker();
let current;
function leave() {
  speaker.stop();
  current = null;
}
async function speak(id, model) { // 在实际点击或已解锁音频的事件里调用
  if (current) return;
  const line = lines.find(l => l.id === id && l.actor === "guide");
  if (!line) throw new Error("没有匹配的台词");
  const audio = current = new Audio(new URL(line.audio, url).href);
  const finish = () => { if (current === audio) leave(); };
  speaker.bind(line, audio, model, rig);
  audio.onended = audio.onerror = finish;
  try { await audio.play(); } catch (e) { finish(); throw e; }
}
// 在已有逐帧循环中：待机 → 表情 → 触摸 → speaker.update() → model.update() → 绘制
// 退出、跳过、换角色前调用 leave()。不要新建第二套渲染循环。
```

运行时使用音频 `currentTime`；暂停、跳转、缓冲或结束时复位，恢复按当前进度取样。原引擎若使用其他播放器，用 `sampleLine(line, 播放秒数)` 配合 `applyPose(model, pose, rig)`；暂停时传 `-1`，结束后释放控制交还待机。模型支持 `setParameterValueById`、`setParamFloat` 或 `(id,value)` 回调。检查后续动作是否覆盖口型。

## 视频与验收

逐帧视频使用同一个 `sampleLine(line, (当前帧 - 音频起始帧) / 视频帧率)`，不使用渲染耗时。字幕按实际说话区间，音频与口型共用剪点；若裁掉静音，二者都从相同采样点开始。换镜不截尾。音量增益、背景音乐闪避在提取口型之后处理。

保留三组对照：同干声只动嘴与完整表演；其他角色单独出声时本角色闭嘴；长停顿、暂停跳转、连点、切人及自然结束能复位。逐帧对比只证明数值一致；还需实看嘴型和表情，听声复核首字、尾字、口音与重音。记录角色、事件、原速干声哈希、帧率、剪点、绑定和版本。

## 同一秒切换「只动嘴 / 完整表演」

对照时只用一个音频元素、同一副模型、相同机位和同一条口型。切模式只重画当前帧，不重播音频。以下示例放进项目预览页的模块中，传入项目自己的 `draw`：先恢复指定待机时刻，再按 `body` 设置表情，最后按 `mouth` 写入口腔、遮罩等参数，更新并绘制模型。

```js
import {sampleLine} from "./npc_dialogue.mjs";
function previewFrame(line, seconds, full, draw) {
  const {open, ...cues} = sampleLine(line, seconds);
  draw({
    idleTime: full ? seconds : 0,
    body: full ? cues : {},
    mouth: {open, smile: cues.smile ?? 0}
  });
}
```

`body: {}` 表示还原中性表情，不能让上一帧姿态残留。若微笑还会改变闭口值，两种模式都用同一 `smile` 计算嘴部偏置。预览页暂停保留画面，支持拖动、半速、循环和左右键逐帧；游戏中断则收口并交还待机。固定时刻切换两次，核对播放位置和嘴部参数不变、完整姿态能恢复。公开通用实现不包含项目模型、SDK、参考语音或演示工程。

## 离线输出镜头帧

在 Skill 根目录用 Node.js 执行 `node scripts/npc_video_frames.mjs 工作目录/pack/dialogue.json 工作目录/shots.json 工作目录/frames.json`。`shots.json` 示例（按实际配音修改总帧数和起始帧）：

```json
{"fps":30,"frames":180,"clips":[{"id":"guide01","start":6},{"id":"reply01","start":96}]}
```

第 0 帧是片头。音频文件头放在 `start / fps` 秒，保留前导静音。`shots` 返回每句的 `start` 和不含在内的 `stop`，音频相对台词包；`frames[i]` 用角色名索引开合值和表演通道。先恢复该帧原始待机和表情，存在 `frames[i][actor]` 时执行 `applyPose(model, frames[i][actor], rig)`，再更新并画模型。空帧由待机接管。同一人台词重叠或画面早于音频结束会报错。不同角色允许同时反应。该命令只导出数据；原声混音和画面渲染使用同一个时间轴。
