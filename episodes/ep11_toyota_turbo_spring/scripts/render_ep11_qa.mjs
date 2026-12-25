import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const VIDEO_MONTAGE_DIR = "C:/Users/siham/OneDrive/Desktop/video_montage";
const QA_DIR = "C:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep11_toyota_turbo_spring/qa";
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
  id: "DedaClipsEp11",
});

const QA_FRAMES = [0, 95, 165, 235, 310, 440, 565, 690, 762, 905, 945, 1075];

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
