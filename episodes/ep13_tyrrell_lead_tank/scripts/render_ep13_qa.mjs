import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const VIDEO_MONTAGE_DIR = "C:/Users/siham/OneDrive/Desktop/video_montage";
const QA_DIR = "C:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep13_tyrrell_lead_tank/qa";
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
  id: "DedaClipsEp13",
});

// 14 QA frames spanning Ep13 v2 (1112f): Shot 1 (0, 54, 142), Shot 2 (254, 320),
// Shot 3 (395, 485), Shot 4 (625, 686), Shot 5 (766, 788, 842), Shot 6 (945, 1068)
const QA_FRAMES = [0, 54, 142, 254, 320, 395, 485, 625, 686, 766, 788, 842, 945, 1068];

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
