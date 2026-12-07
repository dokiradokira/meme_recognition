import { loadDetector } from './pose';
import { Recognizer } from './recognizer';
import { FilesetResolver, ObjectDetector } from '@mediapipe/tasks-vision';

type Frame = { id: number; time: number; jpeg: string };
const host = (window as unknown as {
  chrome: { webview: {
    postMessage(message: object): void;
    addEventListener(type: 'message', callback: (event: MessageEvent<Frame>) => void): void;
  } };
}).chrome.webview;

async function start() {
  const detector = await loadDetector();
  const recognizer = new Recognizer();
  let containers: ObjectDetector | undefined;
  let lastContainerScan = -Infinity;
  void (async () => {
    const files = await FilesetResolver.forVisionTasks('./pose/wasm');
    containers = await ObjectDetector.createFromOptions(files, {
      baseOptions: { modelAssetPath: './pose/efficientdet_lite0.tflite' },
      runningMode: 'VIDEO',
      categoryAllowlist: ['bottle', 'cup', 'wine glass'],
      scoreThreshold: 0.38,
      maxResults: 5,
    });
  })().catch((error: unknown) => console.error('Container detection unavailable', error));
  host.addEventListener('message', async ({ data: { id, time, jpeg } }) => {
    try {
      const bytes = Uint8Array.from(atob(jpeg), (byte) => byte.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' }));
      const width = bitmap.width;
      const height = bitmap.height;
      const started = performance.now();
      let points;
      let drinks;
      try {
        points = detector.detect(bitmap, time);
        if (containers && time - lastContainerScan >= 145) {
          lastContainerScan = time;
          try {
            drinks = containers.detectForVideo(bitmap, time).detections.flatMap(({ boundingBox: box }) => box ? [{
              x: box.originX / width, y: box.originY / height, width: box.width / width, height: box.height / height,
            }] : []);
          } catch (error) {
            drinks = [];
            console.error('Container frame failed', error);
          }
        }
      } finally {
        bitmap.close();
      }
      const result = recognizer.update(points, width, height, time);
      host.postMessage({ kind: 'frame', id, action: result?.action, points, drinks, inferenceMs: performance.now() - started });
    } catch (error) {
      host.postMessage({ kind: 'error', id, error: String(error) });
    }
  });
  host.postMessage({ kind: 'ready' });
}

void start().catch((error: unknown) => host.postMessage({ kind: 'error', error: String(error) }));
