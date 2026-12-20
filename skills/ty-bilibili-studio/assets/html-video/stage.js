/* Offline Canvas stage. Its clock is supplied by the CLI as frameIndex / fps. */
'use strict';
window.TY = (() => {
  let spec, presets, canvas, ctx;
  const fonts = {}, titles = [], images = new Map();
  const clamp = x => Math.max(0, Math.min(1, x));
  const font = (role, size) => `400 ${size}px "${fonts[role].family}"`;

  function fitText(text, x, y, maxWidth, size, color = '#F2FAFF', role = 'body') {
    ctx.save();
    ctx.font = font(role, size);
    while (ctx.measureText(text).width > maxWidth && size > 12) ctx.font = font(role, --size);
    ctx.fillStyle = color;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, x, y);
    ctx.restore();
  }

  function wrap(text, maxWidth, size, role = 'body', weight = 400) {
    ctx.font = `${weight} ${size}px "${fonts[role].family}"`;
    const lines = [];
    const segmenter = typeof Intl.Segmenter === 'function'
      ? new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
    const graphemes = value => segmenter
      ? [...segmenter.segment(value)].map(part => part.segment)
      : Array.from(value);
    const width = value => ctx.measureText(value).width;
    const appendLongToken = token => {
      let line = '';
      for (const part of graphemes(token)) {
        if (line && width(line + part) > maxWidth) {
          lines.push(line);
          line = '';
        }
        line += part;
      }
      return line;
    };
    for (const paragraph of String(text).split(/\r?\n/)) {
      if (!paragraph.trim()) continue;
      const parts = paragraph.trim().match(/\s+|[^\s]+/gu) || [];
      let line = '', pendingSpace = '';
      for (const part of parts) {
        if (/^\s+$/u.test(part)) {
          if (line) pendingSpace = ' ';
          continue;
        }
        const candidate = line ? `${line}${pendingSpace}${part}` : part;
        pendingSpace = '';
        if (width(candidate) <= maxWidth) {
          line = candidate;
          continue;
        }
        if (line) lines.push(line);
        line = '';
        if (width(part) <= maxWidth) line = part;
        else line = appendLongToken(part);
      }
      if (line) lines.push(line);
    }
    return lines;
  }

  function subtitleLayoutReport() {
    const W = spec.width, H = spec.height, u = W / 1920;
    const contexts = [
      { name: 'main', size: 42 * u, maxWidth: W * .84, weight: 400 },
    ];
    if (spec.outro) {
      const k = Math.min(W / 960, H / 1080);
      contexts.push({ name: 'outro', size: Math.min(48 * k, W / 21), maxWidth: W * .88, weight: 600 });
    }
    const layouts = [];
    for (const [index, cue] of spec.cues.entries()) {
      const manualLines = String(cue.text).split(/\r?\n/).filter(line => line.trim()).length;
      for (const context of contexts) {
        const lines = wrap(cue.text, context.maxWidth, context.size, 'body', context.weight);
        ctx.font = `${context.weight} ${context.size}px "${fonts.body.family}"`;
        const widths = lines.map(line => ctx.measureText(line).width);
        const overflow = widths.some(value => value > context.maxWidth + .5);
        layouts.push({
          cue: index + 1, start: cue.start, end: cue.end, context: context.name,
          manualLines, renderedLines: lines.length, autoWrapped: lines.length > manualLines,
          lines, lineWidthsPx: widths.map(value => Math.round(value * 100) / 100),
          safeWidthPx: Math.round(context.maxWidth * 100) / 100, overflow,
        });
      }
    }
    return {
      cueCount: spec.cues.length,
      layouts,
      reviewCueIndexes: [...new Set(layouts.filter(item => item.autoWrapped || item.overflow).map(item => item.cue))],
      warnings: layouts.filter(item => item.overflow).map(item =>
        `Cue ${item.cue} (${item.context}) exceeds its subtitle safe width`),
    };
  }

  async function image(url) {
    if (!images.has(url)) {
      const value = new Image();
      value.src = url;
      await value.decode();
      images.set(url, value);
      if (images.size > 8) images.delete(images.keys().next().value);
    }
    return images.get(url);
  }

  async function media(id, localTime, box) {
    const m = spec.media[id];
    const n = m.image ? 0 : Math.min(m.frames - 1, Math.max(0, Math.floor(localTime * spec.fps + 1e-6)));
    const img = await image(`/media/${encodeURIComponent(id)}/${n}`);
    const [x, y, w, h] = box;
    const k = Math.min(w / img.naturalWidth, h / img.naturalHeight);
    ctx.drawImage(img, x + (w - img.naturalWidth * k) / 2, y + (h - img.naturalHeight * k) / 2,
      img.naturalWidth * k, img.naturalHeight * k);
  }

  function titlePlan(item) {
    const p = { ...presets[item.preset || 'tech'], ...item.motion };
    for (const [key, bank] of [['layout', J.LAYOUTS], ['enter', J.ENTER], ['hold', J.HOLD],
      ['exit', J.EXIT], ['treat', J.TREAT]]) {
      if (!bank[p[key]]) throw Error(`Unknown JIZURA ${key} ${p[key]}`);
    }
    const role = item.fontRole || p.fontRole;
    const f = fonts[role];
    if (!f) throw Error(`Missing font role ${role}`);
    const duration = item.end - item.start;
    if (p.inDur + p.outDur >= duration) throw Error('Title must leave time to read after entrance and before exit');
    const project = J.defaultProject();
    Object.assign(project, {
      lyrics: `[00:00.00]${item.text}\n[${String(Math.floor(duration / 60)).padStart(2, '0')}:${(duration % 60).toFixed(3).padStart(6, '0')}][間奏]`,
      aspect: item.outroBox ? '16:9' : spec.aspect, fps: spec.fps, seed: item.seed ?? spec.seed,
      lang: 'zh-Hans', style: 'blueprint', wa: true, extra2: true,
      fonts: { display: f.key, body: f.key },
      colors: { enabled: true, bg: spec.background, fg: p.color, sub: p.color,
        accentOn: true, accent: p.accent, ghostA: p.accent, ghostB: p.color },
    });
    Object.assign(project.fx, {
      motion: p.motion, glitch: 0, chroma: 0, decor: 0, density: 0, texture: 0,
      flash: false, onTwos: false, koma: 0, hud: 'off', bgSwitch: 0, hideNo: true, hideTime: true,
    });
    for (const group of ['fx', 'trans']) {
      for (const key of Object.keys(project.enabled[group])) project.enabled[group][key] = false;
    }
    Object.assign(project.timing, {
      offset: 0, snap: false, tail: 0, lastDur: 0.1, tailFixed: true, useAudioLength: false,
    });
    const locked = {
      utext: item.text, layout: p.layout, enter: p.enter, hold: p.hold, exit: p.exit,
      inDur: p.inDur, outDur: p.outDur, stagger: .035,
      params: { font: f.key, sx: 1, track: p.track, sub: false, under: false, accent: p.accentOn ?? false, ox: 0, oy: 0 },
      treat: p.treat, treatP: p.treatP || {}, decor: [], events: [],
      bg: 'none', bgP: {}, cam: 'push', camP: {}, scheme: 0, seed: item.seed ?? spec.seed,
      trans: null, transP: {}, transDur: 0, morph: null, weightGrow: false, kime: false, recap: false,
    };
    project.overrides = {
      0: { single: true, cuts: 1, lock: true, lockedSeed: spec.seed, lockedCuts: [locked] },
      1: { lock: true, lockedInter: { scheme: 0, seed: spec.seed, bg: 'none', bgP: {}, decor: [],
        cam: 'push', camP: {}, events: [] } },
    };
    const plan = J.plan(project, null);
    const cut = plan.cuts.find(c => c.text === item.text);
    if (!cut || ['enter', 'hold', 'exit', 'treat', 'layout'].some(k => cut[k] !== p[k]) || cut.params.font !== f.key)
      throw Error('JIZURA plan changed a requested setting');
    const layer = document.createElement('canvas');
    layer.width = spec.width;
    layer.height = item.outroBox ? Math.round(spec.width * 9 / 16) : spec.height;
    return { item, p, project, plan, cut, layer, renderer: new J.Renderer(), role };
  }

  async function init(data, bank) {
    spec = data;
    presets = bank;
    canvas = document.getElementById('stage');
    canvas.width = spec.width;
    canvas.height = spec.height;
    ctx = canvas.getContext('2d');
    let randomState = spec.seed >>> 0;
    Math.random = () => ((randomState = (1664525 * randomState + 1013904223) >>> 0) / 4294967296);
    for (const [role, info] of Object.entries(spec.fonts)) {
      const response = await fetch(info.url);
      if (!response.ok) throw Error(`Cannot load font ${role}`);
      const loaded = await J.loadFontFile(new File([await response.arrayBuffer()], `${role}-${info.basename}`));
      await document.fonts.load(`400 100px "${loaded.family}"`, info.text || '字体核对');
      if (!document.fonts.check(`400 100px "${loaded.family}"`, info.text || '字体核对'))
        throw Error(`Font is not ready ${role}`);
      fonts[role] = loaded;
    }
    for (const item of spec.titles) titles.push(titlePlan(item));
    return {
      fonts, titles: titles.map(t => ({
        text: t.item.text, preset: t.item.preset, fontRole: t.role, font: t.cut.params.font,
        enter: t.cut.enter, hold: t.cut.hold, exit: t.cut.exit, treat: t.cut.treat,
        inDur: t.cut.inDur, outDur: t.cut.outDur, project: t.project,
      })),
      subtitleLayout: subtitleLayoutReport(),
    };
  }

  // Keep the two ink titles and the four icons together on the original 1920×1080 grid.
  function outroFrame(o, t, W, H) {
    const local = t - o.start, duration = o.end - o.start;
    const k = Math.min(W / 960, H / 1080);
    const x = { left: 460 * k, center: W / 2, right: W - 460 * k }[o.position];
    const smooth = v => clamp(v) ** 2 * (3 - 2 * clamp(v));
    if (!spec.transparent) {
      const shade = ctx.createLinearGradient(0, 0, W, 0);
      shade.addColorStop(0, o.position === 'left' ? '#02111bd2' : '#02111b00');
      shade.addColorStop(x / W, '#02111b88');
      shade.addColorStop(1, o.position === 'right' ? '#02111bd2' : '#02111b00');
      ctx.fillStyle = shade;
      ctx.fillRect(0, 0, W, H);
      const bottom = ctx.createLinearGradient(0, .76 * H, 0, H);
      bottom.addColorStop(0, '#020f1700');
      bottom.addColorStop(1, '#020f17cf');
      ctx.fillStyle = bottom;
      ctx.fillRect(0, .76 * H, W, .24 * H);
    }
    ctx.save();
    ctx.translate(x - 1460 * k, (H - 1080 * k) / 2);
    ctx.scale(k, k);
    for (const { item, renderer, plan, cut, layer } of titles) {
      if (!item.outroBox || t < item.start || t >= item.end) continue;
      // JIZURA can cap a short line. Stretch the hold only, preserving both ink gestures.
      const a = cut.inDur, b = cut.outDur, elapsed = t - item.start, remaining = item.end - t;
      const clock = elapsed < a ? cut.start + elapsed : remaining < b ? cut.end - remaining :
        cut.start + a + (elapsed - a) * (cut.end - cut.start - a - b) / (item.end - item.start - a - b);
      renderer.frame(layer.getContext('2d'), plan, clock, {
        scale: layer.width / plan.W, transparent: true, noPost: true, noHud: true,
      });
      const [left, top, w] = item.outroBox;
      ctx.save();
      ctx.shadowColor = '#00101ce8'; ctx.shadowBlur = 22 * k; ctx.shadowOffsetY = 5 * k;
      ctx.drawImage(layer, left, top, w, w * 9 / 16);
      ctx.restore();
    }
    window.paintTriple(ctx, local, o.icons, fonts.body.family, duration);
    ctx.restore();
    const cue = spec.cues.find(c => c.start <= t && t < c.end);
    if (cue) {
      ctx.save();
      const size = Math.min(48 * k, W / 21);
      const lines = wrap(cue.text, W * .88, size, 'body', 600);
      ctx.font = `600 ${size}px "${fonts.body.family}"`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
      ctx.lineWidth = 7 * k; ctx.strokeStyle = '#03111dea'; ctx.fillStyle = '#fffef8';
      lines.forEach((line, i) => {
        const y = H * .9 - (lines.length - 1 - i) * size * 1.25;
        ctx.strokeText(line, W / 2, y);
        ctx.fillText(line, W / 2, y);
      });
      ctx.restore();
    }
    if (!spec.transparent) {
      ctx.fillStyle = `rgba(0,7,12,${1 - smooth(local / .4) * smooth((duration - local) / .85)})`;
      ctx.fillRect(0, 0, W, H);
    }
  }

  async function frame(n) {
    const t = n / spec.fps, W = spec.width, H = spec.height;
    ctx.clearRect(0, 0, W, H);
    if (!spec.transparent) {
      ctx.fillStyle = spec.background;
      ctx.fillRect(0, 0, W, H);
    }
    const u = W / 1920;
    const scene = spec.scenes.find(s => s.start <= t && t < s.end);
    if (scene) {
      const lt = t - scene.start;
      if (scene.kind === 'video') await media(scene.media, lt, [0, 0, W, H]);
      if (scene.kind === 'compare') {
        const gap = 24 * u, top = H * .16;
        await media(scene.left, lt, [48 * u, top, W / 2 - 60 * u, H * .64]);
        await media(scene.right, lt, [W / 2 + gap / 2, top, W / 2 - 60 * u, H * .64]);
        fitText(scene.leftLabel || 'A', 64 * u, H * .12, W * .4, 32 * u);
        fitText(scene.rightLabel || 'B', W / 2 + 24 * u, H * .12, W * .4, 32 * u);
      }
      if (scene.kind === 'quote') {
        ctx.fillStyle = '#43DCEB';
        ctx.fillRect(W * .08, H * .28, 6 * u, H * .36);
        const lines = wrap(scene.text, W * .75, 62 * u);
        lines.forEach((line, i) => fitText(line, W * .12, H * .36 + i * 90 * u, W * .75, 62 * u));
      }
      if (scene.kind === 'code') {
        const lines = scene.lines || [];
        lines.forEach((line, i) => {
          const y = H * .29 + i * 62 * u;
          if ((scene.highlightLines || []).includes(i + 1)) {
            ctx.fillStyle = '#123E50'; ctx.fillRect(W * .06, y - 26 * u, W * .88, 54 * u);
          }
          fitText(line, W * .09, y, W * .82, 34 * u, '#D3EFF7', 'mono');
        });
      }
      if (scene.dim) {
        ctx.fillStyle = `rgba(0,0,0,${clamp(scene.dim)})`; ctx.fillRect(0, 0, W, H);
      }
      if (scene.label || scene.eyebrow)
        fitText(scene.label || scene.eyebrow, W * .06, H * .09, W * .85, 30 * u, '#74D7E8');
      if (scene.note) fitText(scene.note, W * .06, H * .82, W * .88, 26 * u, '#B1CFD9');
    }
    for (const title of titles) {
      if (title.item.outroBox || title.item.start > t || t >= title.item.end) continue;
      title.renderer.frame(title.layer.getContext('2d'), title.plan, t - title.item.start, {
        scale: W / title.plan.W, transparent: true, noPost: true, noHud: true,
      });
      const scale = title.item.scale ?? title.p.scale;
      const x = title.item.x ?? .5, y = title.item.y ?? .44;
      ctx.drawImage(title.layer, (x - scale / 2) * W, (y - scale / 2) * H, W * scale, H * scale);
    }
    const inOutro = spec.outro && t >= spec.outro.start && t < spec.outro.end;
    if (inOutro) outroFrame(spec.outro, t, W, H);
    const cue = !inOutro && spec.cues.find(c => c.start <= t && t < c.end);
    if (cue) {
      const lines = wrap(cue.text, W * .84, 42 * u);
      if (spec.subtitleBackground !== false) {
        ctx.fillStyle = 'rgba(1,10,18,.8)';
        ctx.fillRect(W * .06, H * .88 - (lines.length - 1) * 54 * u, W * .88, lines.length * 54 * u + 16 * u);
      }
      lines.forEach((line, i) => {
        ctx.font = font('body', 42 * u);
        const x = (W - ctx.measureText(line).width) / 2;
        fitText(line, x, H * .915 - (lines.length - 1 - i) * 54 * u, W * .84, 42 * u);
      });
    }
    if (spec.outro?.blackStart !== undefined && t >= spec.outro.blackStart) {
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, W, H);
    }
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    const result = await fetch(`/frame/${n}`, { method: 'POST', body: blob });
    if (!result.ok) throw Error(`Cannot write frame ${n}`);
  }
  return { init, frame };
})();
