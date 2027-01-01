// 台词时间一律使用原音频的秒数。离线取样不依赖浏览器或音频设备。
const unit = value => Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : 0;

function mouthAt(samples, frame) {
  if (!samples?.length || !Number.isFinite(frame)) return 0;
  // i / fps 再乘 fps 有时差几个浮点末位，整数帧直接取原值。
  const nearest = Math.round(frame);
  if (Math.abs(frame - nearest) <= 4 * Number.EPSILON * Math.max(1, frame)) {
    frame = nearest;
  }
  const i = Math.min(Math.floor(frame), samples.length - 1);
  const a = unit(samples[i]);
  if (frame === i || i === samples.length - 1) return a;
  return a + (unit(samples[i + 1]) - a) * (frame - i);
}

function cueAt(keys, t) {
  // 导演曲线按时间严格递增；区间外保持最近的端点，空曲线归零。
  if (!keys?.length) return 0;
  let lo = 0, hi = keys.length - 1;
  if (t <= keys[lo][0]) return unit(keys[lo][1]);
  if (t >= keys[hi][0]) return unit(keys[hi][1]);
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (keys[mid][0] <= t) lo = mid;
    else hi = mid;
  }
  const [start, a] = keys[lo], [end, b] = keys[hi];
  const u = (t - start) / (end - start);
  return unit(a) + (unit(b) - unit(a)) * u * u * (3 - 2 * u);
}

/** 在 [0, duration) 取样；句外仍返回全部通道，防止上一帧的表情残留。 */
export function sampleLine(line, t) {
  const live = Number.isFinite(t) && t >= 0 && t < line.duration;
  const open = live && line.fps > 0 ? mouthAt(line.open, t * line.fps) : 0;
  const entries = [["open", open]];
  for (const [name, keys] of Object.entries(line.cues ?? {})) {
    if (name === "open") throw new Error("open 是口型采样专用通道");
    entries.push([name, live ? cueAt(keys, t) : 0]);
  }
  return Object.fromEntries(entries);
}

/** 只写调用方指定的角色和通道。参数 ID、闭合值与最大值需先在目标模型上实测。 */
export function applyPose(model, pose, bindings) {
  const set = typeof model === "function" ? model
    : model?.setParameterValueById ?? model?.setParamFloat;
  if (typeof set !== "function") throw new TypeError("缺少模型参数写入方法或 setter");
  for (const [channel, targets] of Object.entries(bindings)) {
    if (!Object.prototype.hasOwnProperty.call(pose, channel)) continue;
    const u = unit(pose[channel]);
    for (const [id, from, to] of targets) {
      if (!Number.isFinite(from) || !Number.isFinite(to)) {
        throw new TypeError(`通道 ${channel} 的映射端点必须是有限数值`);
      }
      // from、to 分别对应通道的 0、1，允许反向区间。
      set.call(model, id, u === 1 ? to : from + (to - from) * u);
    }
  }
}

/** 每个角色使用独立实例。播放由调用方控制；每帧在模型动作更新后、绘制前调用 update。 */
export function createSpeaker() {
  let active = null;

  function update() {
    if (!active) return null;
    const { line, audio, model, bindings, blocked } = active;
    const silent = blocked || audio.paused || audio.ended || audio.seeking || audio.error;
    const pose = sampleLine(line, silent ? -1 : audio.currentTime);
    applyPose(model, pose, bindings);
    return pose;
  }

  function stop() {
    if (!active) return;
    const previous = active;
    active = null;
    for (const [event, handler] of previous.listeners) {
      previous.audio.removeEventListener(event, handler);
    }
    applyPose(previous.model, sampleLine(previous.line, -1), previous.bindings);
    if (!previous.audio.paused) previous.audio.pause();
  }

  function bind(line, audio, model, bindings) {
    stop();
    const session = { line, audio, model, bindings, blocked: false, listeners: [] };
    active = session;
    function listen(events, blocked) {
      const handler = () => {
        // 即使此前的事件已排队，也不能让上一句控制当前角色。
        if (active !== session) return;
        session.blocked = blocked;
        update();
      };
      for (const event of events) {
        audio.addEventListener(event, handler);
        session.listeners.push([event, handler]);
      }
    }
    listen(["pause", "ended", "seeking", "waiting", "abort", "emptied", "error"], true);
    listen(["play", "playing", "seeked"], false);
    update();
  }

  return { bind, update, stop };
}
