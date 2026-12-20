'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const context = {
  font: '',
  measureText(text) {
    const width = Array.from(text).reduce((sum, char) => sum + (/^[\x20-\x7e]$/.test(char) ? 8 : 16), 0);
    return { width };
  },
};
const canvas = { getContext: () => context };
const sandbox = {
  window: {},
  document: {
    getElementById: () => canvas,
    fonts: { load: async () => [], check: () => true },
  },
  fetch: async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) }),
  File: class File {},
  J: { loadFontFile: async () => ({ family: 'Probe Font', key: 'probe-font' }) },
};

vm.runInNewContext(
  fs.readFileSync(require.resolve('../assets/html-video/stage.js'), 'utf8'),
  sandbox,
  { filename: 'stage.js' },
);

async function main() {
  const result = await sandbox.window.TY.init({
    width: 640,
    height: 360,
    fps: 30,
    seed: 1,
    background: '#000000',
    fonts: { body: { url: '/body', basename: 'body.ttf', text: '字幕检查' } },
    titles: [],
    cues: [
      { start: 0, end: 1, text: '第一行\n第二行' },
      { start: 1, end: 3, text: '这里介绍 GPT 6.3 Astra 然后解释建筑信息模型如何把平立剖对应起来并转化成真实三维空间' },
    ],
  }, {});
  const [manual, long] = result.subtitleLayout.layouts;
  assert.equal(manual.manualLines, 2);
  assert.equal(manual.renderedLines, 2);
  assert.equal(manual.autoWrapped, false);
  assert.equal(long.autoWrapped, true);
  assert(long.lines.some(line => line.includes('6.3')), 'technical version number stays intact');
  assert.equal(long.overflow, false);
  assert.deepEqual(Array.from(result.subtitleLayout.reviewCueIndexes), [2]);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
