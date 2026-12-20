'use strict';
const fs = require('node:fs');
const path = require('node:path');
const defaults = require('../defaults.json');
const read = filename => JSON.parse(fs.readFileSync(filename, 'utf8'));
const seconds = n => Math.round(n * 1e6) / 1e6;

// Build a separate clip, or append to a copy of the picture edit before the final mix.
function prepareOutro(opt, validate) {
  const template = read(path.resolve(__dirname, '..', defaults.outro_template));
  const { narration, lead, titles, cues, icons } = template;
  const spec = opt.config ? read(opt.config) : {
    width: 1920, height: 1080, fps: 30, duration: 0, scenes: [], titles: [], cues: [],
  };
  if (spec.outro) throw Error('This timeline already has an outro');
  spec.media ||= {};
  spec.fonts ||= {};
  if (opt.config) {
    validate(spec);
    const root = path.dirname(path.resolve(opt.config));
    for (const m of Object.values(spec.media)) m.src = path.resolve(root, m.src);
    for (const [key, value] of Object.entries(spec.fonts)) spec.fonts[key] = path.resolve(root, value);
    if (spec.audio) {
      console.warn('The original mix covers the body only. Set audio.src to the new full mix before delivery.');
      delete spec.audio;
    }
  }
  for (const key of ['width', 'height', 'fps', 'seed']) if (opt[key]) spec[key] = Number(opt[key]);
  const start = spec.duration;
  const voice = opt.voice || defaults.voice;
  if (opt.timing) {
    const report = read(opt.timing);
    if (report.conflicts?.length || report.lines?.length !== cues.length)
      throw Error('Use the conflict-free TY timing report for the outro alone');
    for (const [i, line] of report.lines.entries()) {
      if (line.voice !== voice || line.spoken !== narration.lines[i].spoken ||
          !Number.isFinite(line.start) || !Number.isFinite(line.end))
        throw Error(`Check the outro voice, script and timing at line ${i + 1}`);
      cues[i].start = seconds(lead + line.start);
      cues[i].end = seconds(lead + line.end);
    }
  }
  const duration = opt.duration ? Number(opt.duration) :
    Math.max(template.duration, seconds(cues.at(-1).end + defaults.outro_black_tail_seconds));
  if (duration < cues.at(-1).end + defaults.outro_black_tail_seconds)
    throw Error(`Leave at least ${defaults.outro_black_tail_seconds} seconds of black after the final caption`);
  const end = seconds(start + duration);
  const scene = { start, end, kind: 'title' };
  if (opt.background) {
    const offset = Number(opt.offset ?? 0);
    if (!Number.isFinite(offset) || offset < 0) throw Error('Invalid --offset');
    if (spec.media.ty_outro) throw Error('Media ID ty_outro is already in use');
    spec.media.ty_outro = { src: fs.realpathSync(opt.background), in: offset };
    Object.assign(scene, { kind: 'video', media: 'ty_outro' });
  } else if (opt.offset) throw Error('--offset requires --background');
  spec.duration = end;
  spec.scenes.push(scene);
  for (const c of cues) spec.cues.push({ ...c, start: seconds(start + c.start), end: seconds(start + c.end) });
  for (const title of titles) spec.titles.push({ ...title, start: seconds(start + title.start),
    end: seconds(end - (template.duration - title.end)) });
  spec.outro = { start, end, blackStart: seconds(end - defaults.outro_black_tail_seconds),
    position: opt.position || template.position, icons,
    voice, narrationStart: seconds(start + lead), timing: opt.timing ? 'ty' : 'draft' };
  validate(spec);
  const dest = path.resolve(opt['init-outro']);
  fs.mkdirSync(dest);
  for (const [file, data] of [['timeline.json', spec], ['outro.narration.json', { voice, ...narration }]])
    fs.writeFileSync(path.join(dest, file), JSON.stringify(data, null, 2) + '\n', { flag: 'wx' });
  console.log(path.join(dest, 'timeline.json'));
}

function validateOutro(spec) {
  const o = spec.outro;
  if (!o) return;
  if (!(Number.isFinite(o.start) && o.start >= 0 && o.start < o.end && o.end === spec.duration) ||
      !['left', 'center', 'right'].includes(o.position)) throw Error('Invalid outro timing or position');
  const blackTail = defaults.outro_black_tail_seconds;
  const lastCaption = spec.cues.filter(c => c.start >= o.start && c.start < o.end)
    .reduce((last, cue) => Math.max(last, cue.end), o.start);
  if (!Number.isFinite(o.blackStart) || o.blackStart < lastCaption - 1e-6 ||
      o.end - o.blackStart < blackTail - 1e-6)
    throw Error(`Outro needs at least ${blackTail} seconds of black after its final caption`);
  if (!Array.isArray(o.icons) || o.icons.map(a => a.label).join('/') !== '点赞/投币/收藏/关注')
    throw Error('Expected four outro icons in order');
  for (const [i, a] of o.icons.entries()) {
    if (![a.x, a.y, a.appear, a.hit].every(Number.isFinite) || !/^#[0-9a-f]{6}$/i.test(a.color) ||
        a.appear < 0 || a.hit <= a.appear || a.hit + .76 > o.end - o.start ||
        (i && a.hit <= o.icons[i - 1].hit)) throw Error(`Invalid outro icon ${a.label}`);
  }
}
module.exports = { prepareOutro, validateOutro };
