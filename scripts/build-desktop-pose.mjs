import { cp, copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const repository = new URL('../', import.meta.url);
const output = new URL('../desktop/CongYou/dist/pose-engine/', import.meta.url);
const cached = new URL('../desktop/CongYou/.build/efficientdet_lite0.tflite', import.meta.url);
const valid = (data) => createHash('sha256').update(data).digest('hex') ===
  '0720bf247bd76e6594ea28fa9c6f7c5242be774818997dbbeffc4da460c723bb';
let model = await readFile(cached).catch((error) => {
  if (error.code !== 'ENOENT') throw error;
});
if (!model || !valid(model)) {
  const response = await fetch(
    'https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite',
    { signal: AbortSignal.timeout(60_000) },
  );
  if (!response.ok) throw new Error(`Container model download failed: ${response.status}`);
  model = Buffer.from(await response.arrayBuffer());
  if (!valid(model)) throw new Error('Container model checksum mismatch');
  await mkdir(new URL('./', cached), { recursive: true });
  await writeFile(cached, model);
}
await build({
  root: fileURLToPath(repository),
  configFile: false,
  publicDir: false,
  base: './',
  build: {
    outDir: fileURLToPath(output),
    emptyOutDir: true,
    rollupOptions: {
      input: fileURLToPath(new URL('src/desktop-pose.ts', repository)),
      output: { entryFileNames: 'pose-engine.js' },
    },
  },
});
await Promise.all([
  copyFile(new URL('desktop/CongYou/engine/index.html', repository), new URL('index.html', output)),
  cp(new URL('public/pose/', repository), new URL('pose/', output), { recursive: true }),
]);
await writeFile(new URL('pose/efficientdet_lite0.tflite', output), model);
