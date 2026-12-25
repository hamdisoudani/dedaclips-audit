import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const ROOT_DIR = "C:\\Users\\siham\\OneDrive\\Desktop\\video_montage";
const require = createRequire(path.join(ROOT_DIR, "package.json"));
const { bundle } = require("@remotion/bundler");
const { renderStill, selectComposition } = require("@remotion/renderer");

const QA_DIR = "C:\\Users\\siham\\OneDrive\\Desktop\\DedaClips\\episodes\\ep09_disposable_ships\\qa";
const FRAMES = [0, 12, 72, 150, 202, 315, 440, 580, 685, 788, 850, 1015];

async function main() {
  fs.mkdirSync(QA_DIR, { recursive: true });
  const serveUrl = await bundle({
    entryPoint: path.join(ROOT_DIR, "src/index.ts"),
    publicDir: path.join(ROOT_DIR, "public"),
  });
  const composition = await selectComposition({
    serveUrl,
    id: "DedaClipsEp09",
  });
  for (const frame of FRAMES) {
    const output = path.join(QA_DIR, `remotion_f${String(frame).padStart(4, "0")}.png`);
    await renderStill({
      composition,
      serveUrl,
      output,
      frame,
      scale: 1,
    });
    console.log("Saved QA still:", output);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
