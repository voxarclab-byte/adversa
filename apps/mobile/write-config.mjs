import fs from "fs";

const hosted = process.env.HOSTED_CONSOLE_URL || "https://adversa-eight.vercel.app";
fs.writeFileSync(
  new URL("./www/config.js", import.meta.url),
  `window.ADVERSA_HOST = ${JSON.stringify(hosted)};\n`,
);
