/**
 * Screenshot helper over the Chrome DevTools Protocol.
 *
 * Usage:
 *   node tools/shot.mjs <url> <out.png> [js-to-run-before-shot] [width] [height]
 *
 * Requires Chrome running with --remote-debugging-port=9222.
 * JS snippet is evaluated after the page settles, so you can click elements
 * and capture sheets, states and dialogs.
 */
import { writeFileSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';

const [, , url, out, snippet = '', width = '390', height = '844'] = process.argv;
if (!url || !out) {
  console.error('usage: node tools/shot.mjs <url> <out.png> [js] [width] [height]');
  process.exit(1);
}

const target = await (await fetch(`http://127.0.0.1:9222/json/new?${encodeURIComponent(url)}`, { method: 'PUT' })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true });
  ws.addEventListener('error', reject, { once: true });
});

let nextId = 1;
const pending = new Map();
const logs = [];

ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(JSON.stringify(msg.error)));
    else resolve(msg.result);
    return;
  }
  if (msg.method === 'Runtime.consoleAPICalled') {
    logs.push(msg.params.args.map((a) => a.value ?? a.description ?? '').join(' '));
  }
  if (msg.method === 'Runtime.exceptionThrown') {
    logs.push('EXCEPTION: ' + (msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text));
  }
});

const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = nextId++;
  pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ id, method, params }));
});

await send('Page.enable');
await send('Runtime.enable');
await send('Network.enable');
await send('Network.setCacheDisabled', { cacheDisabled: true });
await send('Emulation.setDeviceMetricsOverride', {
  width: Number(width), height: Number(height), deviceScaleFactor: 2, mobile: true,
});
await send('Page.navigate', { url });
await sleep(1200);
await send('Page.reload', { ignoreCache: true });
await sleep(3000);

if (snippet) {
  const result = await send('Runtime.evaluate', { expression: snippet, awaitPromise: true, returnByValue: true });
  if (result.result && result.result.value !== undefined) {
    console.log('eval:', JSON.stringify(result.result.value));
  }
  await sleep(900);
}

const shot = await send('Page.captureScreenshot', { format: 'png',  });
writeFileSync(out, Buffer.from(shot.data, 'base64'));
if (logs.length) console.log('console:', logs.slice(-8).join(' | '));
console.log(`saved ${out}`);
await fetch(`http://127.0.0.1:9222/json/close/${target.id}`);
ws.close();
process.exit(0);
