// 将台词在片中的位置和每句的局部时钟分开。帧号从零开始，区间左闭右开。
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { sampleLine } from "./npc_dialogue.mjs";

export function videoFrames(pack, { fps, frames, clips }) {
  if (pack.schema !== "npc-dialogue/1" || !Array.isArray(clips) || !clips.length ||
      !Number.isInteger(fps) || fps < 1 || !Number.isSafeInteger(frames) || frames < 1)
    throw new Error("需要台词包、正整数 fps 和总帧数 frames，以及非空 clips");
  const lines = new Map(pack.lines.map(line => [line.id, line]));
  const end = new Map(), shots = [];
  const result = Array.from({ length: frames }, () => Object.create(null));
  for (const { id, start } of [...clips].sort((a, b) => a.start - b.start)) {
    const line = lines.get(id);
    if (!line || !Number.isInteger(start) || start < 0 || !(line.duration > 0))
      throw new Error(`未知台词、无效时长或起始帧：${id}`);
    const { actor, audio, text } = line;
    const stop = start + Math.ceil(line.duration * fps - 1e-8);
    if (stop > frames) throw new Error(`镜头将截断 ${id}，请延长至 ${stop} 帧`);
    if (start < (end.get(actor) ?? 0)) throw new Error(`同一角色台词重叠：${actor} ${id}`);
    end.set(actor, stop);
    shots.push({ id, actor, start, stop, audio, text });
    for (let i = start; i < stop; i++) result[i][actor] = sampleLine(line, (i - start) / fps);
  }
  return { fps, shots, frames: result };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [pack, plan, out] = process.argv.slice(2);
  if (!out) throw new Error("node npc_video_frames.mjs pack/dialogue.json shots.json frames.json");
  const read = path => JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, ""));
  const data = videoFrames(read(pack), read(plan));
  writeFileSync(out, JSON.stringify(data), { flag: "wx" });
  console.log(`${data.shots.length} clips, ${data.frames.length} frames → ${out}`);
}
