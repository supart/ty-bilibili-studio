#!/usr/bin/env node
/* Render local HTML/Canvas scenes and native JIZURA titles at exact output times. */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { createRequire } = require('node:module');
const { prepareOutro, validateOutro } = require('./outro.cjs');
const skill = path.resolve(__dirname, '..');
const assets = path.join(skill, 'assets');
const bank = JSON.parse(fs.readFileSync(path.join(assets, 'jizura-presets.json'), 'utf8'));

function options(argv) {
  const result = {};
  const flags = new Set(['help', 'list-presets', 'list-fonts', 'preview', 'transparent']);
  const values = new Set(['init-outro', 'background', 'offset', 'voice', 'timing', 'position',
    'init', 'config', 'jizura', 'out', 'preset', 'text', 'font', 'brush-font',
    'display-font', 'mono-font', 'duration', 'fps', 'width', 'height', 'seed', 'playwright', 'browser']);
  for (let i = 0; i < argv.length; i++) {
    const key = argv[i].replace(/^--/, '');
    if (!argv[i].startsWith('--') || !flags.has(key) && !values.has(key)) throw Error(`Unknown argument ${argv[i]}`);
    if (flags.has(key)) result[key] = true;
    else {
      if (!argv[i + 1] || argv[i + 1].startsWith('--')) throw Error(`Missing value for --${key}`);
      result[key] = argv[++i];
    }
  }
  return result;
}

function command(executable, args) {
  const r = spawnSync(executable, args, { encoding: 'utf8', maxBuffer: 12 * 1024 * 1024 });
  if (r.error || r.status !== 0) throw Error(`${executable} failed\n${r.error?.message || r.stderr || r.stdout}`);
  return r.stdout;
}
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const fingerprint = filename => hash(fs.readFileSync(filename));
const read = filename => JSON.parse(fs.readFileSync(filename, 'utf8'));
const pretty = (filename, value) => fs.writeFileSync(filename, JSON.stringify(value, null, 2) + '\n');
const fontDir = path.join(assets, 'fonts');
const fontCatalog = () => read(path.join(fontDir, 'catalog.json'));
function defaultBrush() {
  const catalog = fontCatalog();
  const entry = catalog.fonts[catalog.default_brush];
  const file = path.join(fontDir, entry.file);
  if (fingerprint(file) !== entry.sha256 ||
      fingerprint(path.join(fontDir, entry.license_file)) !== entry.license_sha256)
    throw Error('Bundled brush font or license differs from assets/fonts/catalog.json');
  return file;
}
const ffmpeg = process.env.BILI_FFMPEG || 'ffmpeg';
const ffprobe = process.env.BILI_FFPROBE || 'ffprobe';
const python = process.env.BILI_PYTHON || 'python3';

function playwright(opt) {
  const explicit = opt.playwright || process.env.BILI_PLAYWRIGHT_MODULE;
  if (explicit) return require(path.resolve(explicit));
  for (const root of [process.cwd(), skill,
    path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]) {
    try { return createRequire(path.join(root, 'package.json'))('playwright'); } catch {}
  }
  throw Error('Playwright is unavailable. Set BILI_PLAYWRIGHT_MODULE to its module directory or install playwright in the working project.');
}

function validate(spec) {
  for (const key of ['width', 'height', 'fps', 'duration']) {
    if (!Number.isFinite(spec[key]) || spec[key] <= 0) throw Error(`Invalid ${key}`);
  }
  if (spec.width % 2 || spec.height % 2) throw Error('Width and height must be even integers');
  const aspect = `${spec.width / gcd(spec.width, spec.height)}:${spec.height / gcd(spec.width, spec.height)}`;
  if (!['16:9', '9:16', '1:1', '4:5', '21:9', '4:3', '3:4'].includes(aspect))
    throw Error(`Unsupported JIZURA aspect ${aspect}`);
  spec.aspect = aspect;
  validateOutro(spec);
  for (const name of ['scenes', 'titles', 'cues']) {
    if (!Array.isArray(spec[name])) throw Error(`${name} must be an array`);
    for (const item of spec[name]) {
      if (!Number.isFinite(item.start) || !Number.isFinite(item.end) || item.start < 0 ||
        item.start >= item.end || item.end > spec.duration + 1e-6) throw Error(`Invalid ${name} timing`);
    }
  }
  for (const group of ['scenes', 'cues']) {
    const sorted = spec[group].slice().sort((a, b) => a.start - b.start);
    if (sorted.some((v, i) => i && v.start < sorted[i - 1].end - 1e-6))
      throw Error(`Overlapping ${group} are ambiguous`);
  }
  for (const scene of spec.scenes) {
    if (!['title', 'quote', 'code', 'compare', 'video'].includes(scene.kind)) throw Error(`Unknown scene ${scene.kind}`);
    if (scene.kind === 'quote' && typeof scene.text !== 'string') throw Error('Quote scene requires text');
    if (scene.kind === 'code' && (!Array.isArray(scene.lines) || scene.lines.some(x => typeof x !== 'string')))
      throw Error('Code scene requires a string array in lines');
    for (const id of [scene.media, scene.left, scene.right].filter(Boolean))
      if (!spec.media[id]) throw Error(`Missing media ${id}`);
    if (scene.kind === 'video' && !scene.media || scene.kind === 'compare' && (!scene.left || !scene.right))
      throw Error(`${scene.kind} scene is missing its media`);
  }
  for (const title of spec.titles) {
    if (!bank.presets[title.preset || 'tech']) throw Error(`Unknown preset ${title.preset}`);
    if (typeof title.text !== 'string' || !title.text.trim()) throw Error('Title text cannot be empty');
    // These are JIZURA lyric control characters. Refuse accidental interpretation.
    if (/[\n\r/|*\[\]]/.test(title.text) || /!$/.test(title.text))
      throw Error('Title contains JIZURA lyric control characters. Use ordinary text or edit the stage for literal handling.');
  }
}
function gcd(a, b) { return b ? gcd(b, a % b) : a; }

async function main() {
  const opt = options(process.argv.slice(2));
  if (opt.help) {
    console.log(`Usage
  node scripts/render_html_video.cjs --list-presets
  node scripts/render_html_video.cjs --list-fonts
  node scripts/render_html_video.cjs --init PROJECT
  node scripts/render_html_video.cjs --init-outro NEW_DIR [--config BODY.json] [--background CLIP --offset 0]
    [--voice VOICE --timing OUTRO_TY_REPORT.json] [--position left|center|right] [--duration SECONDS]
  node scripts/render_html_video.cjs --jizura REPO --preset ink --text 代码造鲸 --out NEW_DIR --preview
  node scripts/render_html_video.cjs --jizura REPO --config timeline.json --out NEW_DIR --preview

Options
  --font sets all roles. --display-font, --brush-font and --mono-font override individual roles
  Brush titles default to bundled Ma Shan Zheng if no brush or all-role font is provided
  --transparent preserves PNG alpha. H.264 preview always has the configured background
  and the standard outro requires three seconds of black after its final caption.
  --width 1920 --height 1080 --fps 30 --duration 4 --seed 42
  --playwright MODULE_PATH --browser chrome|bundled

The output contains PNG frames, three sample frames per title, a midpoint sample per subtitle cue, a resolved timeline and a render report.
Media paths in JSON are relative to the JSON file. Audio is an optional pre-mixed track in audio.src.
No TTS or image/video generation is invoked by this renderer.`);
    return;
  }
  if (opt['list-presets']) {
    console.log(JSON.stringify(bank, null, 2));
    return;
  }
  if (opt['list-fonts']) {
    console.log(JSON.stringify({ directory: fontDir, ...fontCatalog() }, null, 2));
    return;
  }
  if (opt['init-outro']) return prepareOutro(opt, validate);
  if (['background', 'offset', 'voice', 'timing', 'position'].some(key => key in opt))
    throw Error('Outro options require --init-outro NEW_DIR');
  if (opt.init) {
    const target = path.resolve(opt.init);
    fs.mkdirSync(target); // An existing project must be edited explicitly.
    fs.copyFileSync(path.join(assets, 'html-video/timeline.example.json'), path.join(target, 'timeline.json'));
    console.log(path.join(target, 'timeline.json'));
    return;
  }
  if (!opt.out || !opt.jizura) throw Error('--out and --jizura are required');
  const base = opt.config ? path.dirname(path.resolve(opt.config)) : process.cwd();
  const spec = opt.config ? read(path.resolve(opt.config)) : {
    duration: 4, width: 1920, height: 1080, fps: 30, seed: 42,
    fonts: {}, media: {}, scenes: [], titles: [{ start: 0, end: 4, text: opt.text || '代码变成画面',
      preset: opt.preset || 'tech' }], cues: [],
  };
  for (const key of ['width', 'height', 'fps', 'duration', 'seed']) if (opt[key]) spec[key] = Number(opt[key]);
  if (!opt.config) spec.titles[0].end = spec.duration;
  spec.background ||= '#061827';
  spec.seed ??= 42;
  spec.media ||= {};
  spec.fonts ||= {};
  spec.transparent = opt.transparent || spec.transparent || false;
  validate(spec);
  if (spec.audio && typeof spec.audio.src !== 'string') throw Error('audio.src must identify a pre-mixed local audio file');
  const out = path.resolve(opt.out);
  if (fs.existsSync(out) && fs.readdirSync(out).length) throw Error('Output is not empty. Select a new output directory.');
  fs.mkdirSync(out, { recursive: true });
  const frames = path.join(out, 'frames'), samples = path.join(out, 'samples'), cache = path.join(out, 'media');
  for (const d of [frames, samples, cache]) fs.mkdirSync(d, { recursive: true });
  const repo = path.resolve(opt.jizura);
  const scriptNames = fs.readdirSync(path.join(repo, 'src'))
    .filter(n => /^(0[1-9]|10_|11[_pq])/.test(n) && n.endsWith('.js')).sort();
  if (!scriptNames.includes('08_planner.js') || !scriptNames.includes('09_render.js'))
    throw Error('JIZURA source tree is incompatible');
  const routes = new Map();
  for (const name of scriptNames) routes.set('/jizura/' + name, path.join(repo, 'src', name));
  const fontReports = {};
  const selectedFonts = { ...spec.fonts };
  const titleRole = title => title.fontRole || title.motion?.fontRole || bank.presets[title.preset || 'tech'].fontRole;
  if (!opt.font && !opt['brush-font'] && !selectedFonts.brush && spec.titles.some(t => titleRole(t) === 'brush'))
    selectedFonts.brush = defaultBrush();
  // A single brush preview has no body, code or caption text to typeset.
  if (!opt.config && titleRole(spec.titles[0]) === 'brush' && !opt.font)
    selectedFonts.body = opt['brush-font'] ? path.resolve(opt['brush-font']) : selectedFonts.brush;
  const rebuild = structuredClone(spec);
  for (const role of ['body', 'display', 'brush', 'mono']) {
    const selected = opt[role + '-font'] || opt.font || selectedFonts[role] || selectedFonts.body;
    if (typeof selected !== 'string') throw Error(`Provide a local font file for ${role} with --font or fonts.${role}`);
    const file = path.resolve(opt[role + '-font'] || opt.font ? process.cwd() : base, selected);
    const texts = [];
    if (role === 'body') for (const scene of spec.scenes)
      texts.push(scene.eyebrow, scene.label, scene.text, scene.note, scene.leftLabel, scene.rightLabel);
    if (role === 'body') texts.push(...spec.cues.map(c => c.text));
    if (role === 'body' && spec.outro) texts.push(...spec.outro.icons.map(a => a.label));
    if (role === 'mono') for (const scene of spec.scenes) texts.push(...(scene.lines || []));
    for (const title of spec.titles) if (titleRole(title) === role) texts.push(title.text);
    const text = texts.filter(Boolean).join('\n');
    const checked = JSON.parse(command(python, [path.join(__dirname, 'inspect_font.py'), file, '--text', text]));
    fontReports[role] = checked;
    rebuild.fonts[role] = file;
    spec.fonts[role] = { url: '/font/' + role, basename: path.basename(file), text };
    routes.set('/font/' + role, file);
  }
  const mediaReport = {};
  for (const [id, value] of Object.entries(spec.media)) {
    if (!/^[A-Za-z0-9_-]+$/.test(id)) throw Error('Media identifiers must use letters, digits, underscores or hyphens');
    const uses = spec.scenes.filter(s => [s.media, s.left, s.right].includes(id));
    if (!uses.length) continue;
    const duration = Math.max(...uses.map(s => s.end - s.start));
    const file = path.resolve(base, value.src);
    rebuild.media[id].src = file;
    const isImage = /\.(png|jpe?g|webp)$/i.test(file);
    const inputHash = fingerprint(file);
    const count = Math.ceil(duration * spec.fps - 1e-7);
    const folder = path.join(cache, id);
    fs.mkdirSync(folder, { recursive: true });
    if (isImage) routes.set(`/media/${id}/0`, file);
    else {
      command(ffmpeg, ['-v', 'error', '-nostdin', '-ss', String(value.in || 0), '-i', file, '-an', '-sn',
        '-t', String(count / spec.fps), '-vf',
        `fps=${spec.fps}:start_time=0,scale=${spec.width}:${spec.height}:force_original_aspect_ratio=decrease,setsar=1`,
        '-frames:v', String(count), '-q:v', '2', '-start_number', '0', path.join(folder, '%06d.jpg')]);
      const actual = fs.readdirSync(folder).filter(n => n.endsWith('.jpg')).length;
      if (actual !== count) throw Error(`Source ${id} supplied ${actual} frames, expected ${count}. Shorten its scene or select a longer source segment.`);
      for (let n = 0; n < count; n++) routes.set(`/media/${id}/${n}`, path.join(folder, String(n).padStart(6, '0') + '.jpg'));
    }
    spec.media[id] = { image: isImage, frames: isImage ? 1 : count };
    mediaReport[id] = { src: file, sha256: inputHash, sourceStart: value.in || 0,
      duration, frames: isImage ? 1 : count, resampledFps: spec.fps };
  }
  if (rebuild.audio?.src) rebuild.audio.src = path.resolve(base, rebuild.audio.src);
  const audioReport = rebuild.audio?.src ? {
    src: rebuild.audio.src, sha256: fingerprint(rebuild.audio.src),
    treatment: 'Existing mix, padded or trimmed to the output duration. No extra gain or TTS.',
  } : null;
  pretty(path.join(out, 'timeline.source.json'), rebuild);
  const frameCount = Math.ceil(spec.duration * spec.fps - 1e-7);
  const sampleAt = new Map();
  spec.titles.forEach((title, i) => {
    for (const [part, time] of [['enter', title.start + Math.min(.2, (title.end - title.start) / 5)],
      ['hold', (title.start + title.end) / 2], ['exit', title.end - .25]]) {
      const n = Math.max(0, Math.min(frameCount - 1, Math.floor(time * spec.fps)));
      if (!sampleAt.has(n)) sampleAt.set(n, []);
      sampleAt.get(n).push(`${String(i + 1).padStart(2, '0')}-${title.preset || 'tech'}-${part}.png`);
    }
  });
  spec.cues.forEach((cue, i) => {
    const time = (cue.start + cue.end) / 2;
    const n = Math.max(0, Math.min(frameCount - 1, Math.floor(time * spec.fps)));
    if (!sampleAt.has(n)) sampleAt.set(n, []);
    sampleAt.get(n).push(`cue-${String(i + 1).padStart(3, '0')}-mid.png`);
  });
  const html = fs.readFileSync(path.join(assets, 'html-video/stage.html'), 'utf8')
    .replace('<!-- JIZURA_SCRIPTS -->', scriptNames.map(n => `<script src="/jizura/${n}"></script>`).join('\n'));
  routes.set('/stage.js', path.join(assets, 'html-video/stage.js'));
  routes.set('/outro-icons.js', path.join(assets, 'html-video/outro-icons.js'));
  let nextFrame = 0;
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      if (req.method === 'POST' && /^\/frame\/\d+$/.test(url.pathname)) {
        const n = Number(url.pathname.slice(7));
        if (n !== nextFrame || n >= frameCount) { res.writeHead(409); res.end(); return; }
        const chunks = [];
        let length = 0;
        for await (const b of req) {
          length += b.length;
          if (length > spec.width * spec.height * 5 + 65536) throw Error('Frame upload too large');
          chunks.push(b);
        }
        const buffer = Buffer.concat(chunks);
        if (!buffer.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))) throw Error('Invalid PNG frame');
        fs.writeFileSync(path.join(frames, `${String(n).padStart(6, '0')}.png`), buffer);
        for (const name of sampleAt.get(n) || []) fs.writeFileSync(path.join(samples, name), buffer);
        nextFrame++;
        res.end('ok'); return;
      }
      if (req.method !== 'GET') { res.writeHead(405); res.end(); return; }
      if (url.pathname === '/') { res.setHeader('Content-Type', 'text/html; charset=utf-8'); res.end(html); return; }
      const file = routes.get(url.pathname);
      if (!file) { res.writeHead(404); res.end(); return; }
      res.setHeader('Content-Type', ({ '.js': 'text/javascript', '.jpg': 'image/jpeg', '.png': 'image/png' })[path.extname(file)] || 'application/octet-stream');
      fs.createReadStream(file).pipe(res);
    } catch (error) { res.writeHead(500); res.end(error.message); }
  });
  const errors = [], blocked = new Set();
  let browser, result;
  try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const origin = `http://127.0.0.1:${server.address().port}`;
    browser = await playwright(opt).chromium.launch({
      headless: true, ...(opt.browser === 'bundled' ? {} : { channel: opt.browser || process.env.BILI_BROWSER_CHANNEL || 'chrome' }),
    });
    const page = await browser.newPage({ viewport: { width: spec.width, height: spec.height }, deviceScaleFactor: 1 });
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.text()); });
    await page.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(origin + '/')) return route.continue();
      blocked.add(url); return route.abort();
    });
    await page.goto(origin);
    result = await page.evaluate(({ spec, presets }) => TY.init(spec, presets), { spec, presets: bank.presets });
    for (let n = 0; n < frameCount; n++) {
      await page.evaluate(index => TY.frame(index), n);
      if ((n + 1) % spec.fps === 0) console.log(`Rendered ${n + 1}/${frameCount}`);
    }
    if (errors.length) throw Error(errors.join('\n'));
  } finally {
    await browser?.close();
    await new Promise(resolve => server.close(resolve));
  }
  if (nextFrame !== frameCount) throw Error('Frame output is incomplete');
  let video = null;
  if (opt.preview) {
    const target = path.join(out, 'preview.mp4');
    const args = ['-v', 'error', '-nostdin', '-framerate', String(spec.fps), '-i', path.join(frames, '%06d.png')];
    if (spec.transparent) {
      args.push('-f', 'lavfi', '-i', `color=c=${spec.background}:s=${spec.width}x${spec.height}:r=${spec.fps}`,
        '-filter_complex', '[1:v][0:v]overlay=shortest=1:format=auto,format=yuv420p[v]', '-map', '[v]');
    } else args.push('-map', '0:v');
    if (spec.audio?.src) {
      const index = spec.transparent ? 2 : 1;
      args.splice(args.indexOf(spec.transparent ? '-filter_complex' : '-map'), 0,
        '-i', path.resolve(base, spec.audio.src));
      args.push('-map', `${index}:a:0`, '-af', 'apad', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k');
    }
    args.push('-frames:v', String(frameCount), '-t', String(frameCount / spec.fps),
      '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', target);
    command(ffmpeg, args);
    command(ffmpeg, ['-v', 'error', '-xerror', '-i', target, '-f', 'null', '-']);
    video = JSON.parse(command(ffprobe, ['-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', target]));
    const stream = video.streams.find(s => s.codec_type === 'video');
    if (Number(stream.nb_read_frames) !== frameCount) throw Error('Encoded frame count differs from timeline');
    if (audioReport && !video.streams.some(s => s.codec_type === 'audio')) throw Error('Encoded audio track is missing');
    video.path = target;
    video.sha256 = fingerprint(target);
  }
  const sourceHash = hash(scriptNames.map(n => n + ':' + fingerprint(path.join(repo, 'src', n))).join('\n'));
  const report = {
    ok: true, width: spec.width, height: spec.height, fps: spec.fps, frames: frameCount,
    requestedDuration: spec.duration, encodedDuration: frameCount / spec.fps, pngAlpha: Boolean(spec.transparent),
    jizura: { repo, version: fs.readFileSync(path.join(repo, 'VERSION'), 'utf8').trim(), sourceHash, scriptNames },
    fonts: fontReports, browser: result, media: mediaReport, audio: audioReport, video,
    subtitleLayout: result.subtitleLayout,
    blockedNetworkRequests: [...blocked], sampleFiles: fs.readdirSync(samples), errors,
    verification: { completeFrameSequence: true, completeVideoDecode: Boolean(video), humanVisualReview: 'pending', humanListeningReview: 'pending' },
  };
  pretty(path.join(out, 'timeline.resolved.json'), spec);
  pretty(path.join(out, 'render-report.json'), report);
  console.log(path.join(out, 'render-report.json'));
}
main().catch(error => { console.error(error.stack || error.message); process.exitCode = 1; });
