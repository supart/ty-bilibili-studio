# 中文声线接入 NPC

已有听选通过的音色，直接按名配音。只有外语原声时，先做一次中文试音，再固定中文母本。每个说话人单独处理，不用游戏混音、多人重叠、带配乐或仅有笑声的片段克隆；已有的笑声和动作音效独立触发。

## 已有音色：按名配音

以下为 Windows PowerShell，使用已安装的 `ty-tts` 启动器。在项目独立工作目录执行，先将 `TY_TTS_SKILL` 环境变量指向该技能目录。下文文件名、音色名、样本名、语言和示例台词按实际替换；不要更改默认音色。

```powershell
$ty = Join-Path $env:TY_TTS_SKILL 'scripts/ty-tts.cmd'
$asr = Join-Path $env:TY_TTS_SKILL 'scripts/ty-asr.cmd'
& $ty voices
```

把 `voices` 返回的名称填入 `npc.json`。`voice` 可放顶层或逐句指定，**`sample` 必须逐句写**，不要依赖顶层继承。按名调用时删去所有显式参考字段，否则会绕过音色库。

```json
{
  "language":"zh","adapter":"base","voice":"向导","seed":42,"style":"",
  "lines":[
    {"sample":"中文原声","text":"这边走","spoken":"这边走！","pause":0},
    {"sample":"中文原声","text":"找到钥匙了吗","spoken":"找到钥匙了吗？","pause":0}
  ]
}
```

```powershell
& $ty render --input npc.json --out npc-take01
```

## 新声线：先用外语原声试中文

使用获授权的单人干声 `source.wav`，优先完整、自然的 5–12 秒。先核听原文，分清说话人、专名、否定和语气。ASR 只提供文字线索，不负责分人、翻译或精确定时。若启动器未定位识别组件，先把 `TY_ASR_ROOT` 指向已安装的 ASR 包。

```powershell
& $asr doctor
& $asr transcribe --input source.wav --language auto --format json --output source-auto.json
& $asr transcribe --input source.wav --language Korean --format json --output source-check.json
```

确认当前引擎支持显式参考后，保存 `bridge.json`。四个参考字段均可在顶层设定、逐句覆盖；音频相对路径以导演稿所在目录为准。下例假设录音确实说了这句韩文。固定中文读法、种子和音频，仅比较空稿与**准确外语原文**；拿不准原文就删掉第二条，不填中文译文。换语言时同步改 ASR 的语种和 `reference_language`。

```json
{
  "language":"zh","adapter":"base","style":"","seed":42,
  "reference_audio":"source.wav","reference_language":"ko",
  "allow_cross_language_reference":true,
  "lines":[
    {"text":"过了桥沿着河岸走就能看到村子","spoken":"过了桥，沿着河岸走，就能看到村子。","reference_transcript":""},
    {"text":"过了桥沿着河岸走就能看到村子","spoken":"过了桥，沿着河岸走，就能看到村子。","reference_transcript":"다리를 건너서 강을 따라가면 마을이 보여요."}
  ]
}
```

```powershell
& $ty render --input bridge.json --out bridge-take01
```

## 固定中文母本，换句验证

从 `bridge-take01/分句音频` 里选一条音色接近、普通话自然、无串读的原速干声，原样另存 `anchor.wav`。不选整轨、连听对照或处理后的混音。将它**实际说出的中文**逐字填入 `anchor.json`，关闭跨语言参考，用另一句验证：

```json
{
  "language":"zh","adapter":"base","style":"","seed":42,
  "reference_audio":"anchor.wav","reference_language":"zh",
  "reference_transcript":"过了桥，沿着河岸走，就能看到村子。",
  "allow_cross_language_reference":false,
  "lines":[{"text":"找到钥匙了吗","spoken":"找到钥匙了吗？"}]
}
```

```powershell
& $ty render --input anchor.json --out check-take01
& $asr transcribe --input check-take01/分句音频/001.wav --language Chinese --format json --output check-zh.json
```

只在用户要求长期保存、试听通过且名称和样本未占用时导入。随后用上面的 `npc.json` 按名复测。保留原速母本、逐字稿、来源与种子；不要把新成品反复当成母本。

```powershell
& $ty voices
& $ty import --language zh --name '向导' --sample '中文原声' --audio anchor.wav --transcript '过了桥，沿着河岸走，就能看到村子。' --seed 42
& $ty voices
```

## 验收与挂接

- 检查退出码、`ok`、`status`、`conflicts` 和实际选用的样本。不支持参考字段、找不到音色或样本就停下核对入口；不要退回默认声线。出现怪音、重复或吞字，换干声、断句或种子重试；回识正确也要核听。
- 每句保留事件 ID、角色、样本、字幕、实际读法、分句文件和实测时长。按事件触发分句，优先让正在说的话播完，重复点击去重；同场其他声音按需闪避。遇到 `needs_timing` 先改句或延长动作，禁止加速或截尾。游戏只带入选台词，不打包参考音和试音目录。
- 下一步使用[角色开口与表演](npc-dialogue.md)从最终中文分句提取口型。外语参考、中文母本都不进入口型计算。
