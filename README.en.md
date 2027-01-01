# TY Bilibili Studio

[简体中文](README.md) · **English** · [MIT](LICENSE)

A Codex skill by [方汤圆](https://github.com/supart) for producing videos and preparing Bilibili drafts. **You decide when to publish.**

## Live2D narration · Same voice, different performance

https://github.com/user-attachments/assets/7254d471-ce39-4c76-9da7-a76f6b6f2a81

`0:00` Mouth only → `0:03.73` Full performance → `0:07.47` Side by side

Both takes use the same Chinese voice track and mouth movement. Watch the eyes and head turn before the second take's first word. [Open the video separately](https://github.com/user-attachments/assets/7254d471-ce39-4c76-9da7-a76f6b6f2a81).

## Character narration and coded video

Start with your own isolated speech or the [optional TY voice workflow](skills/ty-bilibili-studio/references/npc-voice.md). The [dialogue tools](skills/ty-bilibili-studio/references/npc-dialogue.md) extract mouth opening from the audio and export frames for your own character rig. Direct gaze and gestures separately, then compare lip movement alone against the full performance at the same timestamp.

The [comic titles](skills/ty-bilibili-studio/references/漫画字与动作节拍.md) and [outro](skills/ty-bilibili-studio/references/标准片尾.md) are drawn in code. Supply the specified font locally. The [optional watermark guide](skills/ty-bilibili-studio/references/防伪水印.md) covers bouncing and collision checks. The [release archive](https://github.com/supart/ty-bilibili-studio/releases/latest) excludes character models, voice samples and the locked comic font.

## Install

Use Python 3.11 or newer. Make `ffmpeg` and `ffprobe` available on `PATH` or set `BILI_FFMPEG` and `BILI_FFPROBE` to their executable paths. Run these commands in your preferred Python environment.

```sh
git clone https://github.com/supart/ty-bilibili-studio.git
cd ty-bilibili-studio
python -m pip install -r skills/ty-bilibili-studio/requirements.txt
python tools/install.py
```

The installer copies the skill into `~/.agents/skills/ty-bilibili-studio`. It stops if it finds an existing installation. For a custom location, use `python tools/install.py --skills-dir "path/to/skills"`. You can also copy the [skill folder](skills/ty-bilibili-studio) manually. Open a new Codex session and invoke `$ty-bilibili-studio`.

## Try it offline

Run `python -X utf8 examples/offline_demo.py` from the repository root. Open `work/demo/preview.md` to inspect a two-second synthetic clip, two covers and a sample description. The example creates everything locally without signing in or uploading. For a second run, add `--out work/demo2`.

## Prepare a real draft

Sign in to Bilibili in a browser that your Codex environment can control. Replace the sample names with your files.

```text
$ty-bilibili-studio
Upload video.mp4 to Bilibili as a regular draft. Use home.jpg for the 4:3
home feed and space.jpg for the 16:9 profile. Use the copy in episode.md.
Keep my edits to the title and collection. Save and reopen the draft,
tell me what still needs review, and leave the editor open for me.
```

Choose regular submission, provide a campaign link, or ask for a shortlist of official campaigns. You choose the event before the skill associates a draft with it. Login, challenges, new terms, scheduling and final submission stay with you.

The [Python tools](skills/ty-bilibili-studio/scripts) work locally. They check file hashes and cover ratios, process SRT and ASS captions, adjust narration gain and compare observed draft fields with the plan. `review_ready` describes that comparison. It cannot establish platform approval or event eligibility. Without browser automation and local file selection, use the generated preview to fill in the form yourself.

The [production guides](skills/ty-bilibili-studio/references) are in Chinese. They cover shot selection, narration, editing and cover design. TY Voice and FHL are optional external tools. You can supply your own audio and artwork. The repository includes no voice models, private recordings or account data.

Run `python -X utf8 -m unittest discover -s tests -v` for the offline checks. Please remove personal paths, unpublished material and account details before [reporting issues](https://github.com/supart/ty-bilibili-studio/issues).

An independent project by 方汤圆. Unaffiliated with Bilibili.
