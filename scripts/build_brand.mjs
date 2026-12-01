import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(path.resolve("apps/console/package.json"));
const { Resvg } = require("@resvg/resvg-js");
const sharp = require("sharp");
const toIco = require("to-ico");

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const brand = path.join(root, "apps/console/public/brand");
const web = path.join(root, "apps/console/public");
const mobileAssets = path.join(root, "apps/mobile/assets");

async function svg(name) {
  return readFile(path.join(brand, name));
}

function raster(source, width, background) {
  const resvg = new Resvg(source, {
    fitTo: { mode: "width", value: width },
    background: background || "rgba(0,0,0,0)",
    font: { loadSystemFonts: true },
  });
  return Buffer.from(resvg.render().asPng());
}

async function plate(source, size, contentWidth, background = "#000000") {
  const mark = raster(source, contentWidth, "rgba(0,0,0,0)");
  return sharp({
    create: { width: size, height: size, channels: 4, background },
  })
    .composite([{ input: mark, gravity: "centre" }])
    .png()
    .toBuffer();
}

async function opaque(png) {
  return sharp(png).flatten({ background: "#000000" }).removeAlpha().png().toBuffer();
}

async function save(file, bytes) {
  await writeFile(file, bytes);
}

const simple = await svg("adversa-mark-simple.svg");
const full = await svg("adversa-mark.svg");
const logo = await svg("adversa-logo-on-black.svg");

const fav16 = await opaque(await plate(simple, 16, 16));
const fav32 = await opaque(await plate(full, 32, 32));
const fav48 = await opaque(await plate(full, 48, 48));
const ico = await toIco([fav16, fav32, fav48]);

const apple = await opaque(await plate(full, 180, 180));
const icon192 = await opaque(await plate(full, 192, 192));
const icon512 = await opaque(await plate(full, 512, 512));
const maskable = await opaque(await plate(full, 512, Math.round(512 * 0.8)));
const play = await opaque(await plate(full, 512, 512));
const ios = await opaque(await plate(full, 1024, 1024));
const adaptiveFg = await plate(full, 432, 264);
const adaptiveBg = await sharp({
  create: { width: 432, height: 432, channels: 4, background: "#000000" },
}).png().toBuffer();

const logoWidth = 560;
const logoPng = raster(logo, logoWidth);
const logoMeta = await sharp(logoPng).metadata();
const tagline = Buffer.from(
  `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="72">
    <text x="600" y="46" text-anchor="middle" fill="#F7F4EE" font-family="Georgia, Palatino, serif" font-size="32">AI red-teaming, evidence you can audit</text>
  </svg>`,
);
const taglinePng = raster(tagline, 1200);
const og = await sharp({
  create: { width: 1200, height: 630, channels: 4, background: "#000000" },
})
  .composite([
    { input: logoPng, left: Math.round((1200 - logoWidth) / 2), top: 36 },
    { input: taglinePng, left: 0, top: 36 + (logoMeta.height || 460) + 8 },
  ])
  .flatten({ background: "#000000" })
  .removeAlpha()
  .png()
  .toBuffer();

const splash = await plate(full, 2732, 900);
const splashDark = splash;

await mkdir(mobileAssets, { recursive: true });

const files = {
  "favicon.ico": ico,
  "apple-touch-icon.png": apple,
  "icon-192.png": icon192,
  "icon-512.png": icon512,
  "maskable-512.png": maskable,
  "og-image.png": og,
  "android-adaptive-foreground.png": adaptiveFg,
  "android-adaptive-background.png": adaptiveBg,
  "play-store-icon-512.png": play,
  "ios-app-store-1024.png": ios,
};

for (const [name, bytes] of Object.entries(files)) {
  await save(path.join(brand, name), bytes);
}

const webCopies = [
  "favicon.ico",
  "apple-touch-icon.png",
  "icon-192.png",
  "icon-512.png",
  "maskable-512.png",
  "og-image.png",
];
for (const name of webCopies) {
  await copyFile(path.join(brand, name), path.join(web, name));
}

await save(path.join(mobileAssets, "icon-only.png"), ios);
await save(path.join(mobileAssets, "icon-foreground.png"), await opaque(await plate(full, 1024, Math.round(1024 * 264 / 432))));
await save(path.join(mobileAssets, "icon-background.png"), await opaque(await plate(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8" fill="#000"/></svg>`), 1024, 1024)));
await save(path.join(mobileAssets, "splash.png"), splash);
await save(path.join(mobileAssets, "splash-dark.png"), splashDark);

console.log("brand assets written");
