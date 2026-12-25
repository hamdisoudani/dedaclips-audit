import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";

const ROOT_DIR = "C:\\Users\\siham\\OneDrive\\Desktop\\video_montage";
const require = createRequire(path.join(ROOT_DIR, "package.json"));
const { bundle } = require("@remotion/bundler");
const { renderStill, selectComposition } = require("@remotion/renderer");

const QA_DIR = "C:\\Users\\siham\\OneDrive\\Desktop\\DedaClips\\episodes\\ep10_iex_speed_bump\\qa";
const FRAMES = [0, 64, 174, 240, 382, 465, 580, 692, 770, 885, 945, 1025];

async function main() {
  fs.mkdirSync(QA_DIR, { recursive: true });
  const serveUrl = await bundle({
    entryPoint: path.join(ROOT_DIR, "src/index.ts"),
    publicDir: path.join(ROOT_DIR, "public"),
  });
  const composition = await selectComposition({
    serveUrl,
    id: "DedaClipsEp10",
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
