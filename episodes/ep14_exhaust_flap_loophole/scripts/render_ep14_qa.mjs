import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const VIDEO_MONTAGE_DIR = "C:/Users/siham/OneDrive/Desktop/video_montage";
const QA_DIR = "C:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep14_exhaust_flap_loophole/qa";
fs.mkdirSync(QA_DIR, { recursive: true });

const require = createRequire(path.join(VIDEO_MONTAGE_DIR, "package.json"));
const { bundle } = require("@remotion/bundler");
const { selectComposition, renderStill } = require("@remotion/renderer");

const entryPoint = path.join(VIDEO_MONTAGE_DIR, "src/index.ts");
const serveUrl = await bundle({
  entryPoint,
  publicDir: path.join(VIDEO_MONTAGE_DIR, "public"),
});

const comp = await selectComposition({
  serveUrl,
  id: "DedaClipsEp14",
});

// 15 QA frames spanning all 13 beats + final loop frame of Ep 14 MiniMax master (844 frames)
const QA_FRAMES = [0, 20, 72, 136, 250, 326, 368, 435, 515, 584, 635, 690, 745, 810, 843];

for (const frame of QA_FRAMES) {
  const out = path.join(QA_DIR, `qa_f${String(frame).padStart(4, "0")}.png`);
  await renderStill({
    composition: comp,
    serveUrl,
    frame,
    output: out,
    scale: 1,
    imageFormat: "png",
  });
  console.log("QA_STILL_OK", frame, out);
}
