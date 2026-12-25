import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const VIDEO_MONTAGE_DIR = "C:/Users/siham/OneDrive/Desktop/video_montage";
const QA_DIR = "C:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep12_mclaren_third_pedal/qa";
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
  id: "DedaClipsEp12",
});

// 12 QA frames spanning v2 beats & cut boundaries:
// Shot 1 (0, 80, 135), Shot 2 start/curb/understeer (155, 205, 270), Shot 3 (385),
// Shot 4 85mm rotor zoom / DSLR flash / cockpit photo (576, 583, 600), Shot 5 ban (755), Shot 6 climax (930)
const QA_FRAMES = [0, 80, 135, 155, 205, 270, 385, 576, 583, 600, 755, 930];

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
