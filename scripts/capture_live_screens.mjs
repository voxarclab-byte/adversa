import { chromium } from "playwright-core";
import fs from "fs";
const root = "http://127.0.0.1:43110";
const docs = new URL("../docs/screenshots/", import.meta.url).pathname;
fs.mkdirSync(docs, { recursive: true });
const chrome = ["/opt/google/chrome/chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find((path) => fs.existsSync(path));
if (!chrome) {
  console.error("Google Chrome is required for the screenshot pass.");
  process.exit(1);
}
const browser = await chromium.launch({ executablePath: chrome, args: ["--no-sandbox", "--disable-dev-shm-usage"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const browserErrors = [];
page.on("pageerror", (error) => {
  const text = `pageerror: ${error.stack || error.message || error}`;
  browserErrors.push(text);
  console.error(text);
});
function isReactError(text) {
  return /Rendered more hooks|Invalid hook call|Minified React error|Consider adding an error boundary|The above error occurred in the <\\w+> component/i.test(text);
}
function isIgnoredConsole(text) {
  if (text.includes("/api/v1/me") && text.includes("401")) return true;
  if (/\b404\b/.test(text) && /Failed to load resource|favicon|net::ERR/i.test(text)) return true;
  return false;
}
page.on("console", (message) => {
  if (message.type() !== "error") return;
  const text = message.text();
  if (isIgnoredConsole(text) || !isReactError(text)) return;
  const line = `console: ${text}`;
  browserErrors.push(line);
  console.error(line);
});
function assertClean() {
  if (browserErrors.length === 0) return;
  throw new Error(browserErrors.join("\n"));
}
async function shot(name) {
  assertClean();
  await page.screenshot({ path: `${docs}/${name}` });
  assertClean();
}
async function see(locator) {
  await locator.waitFor();
  assertClean();
}

try {
  await page.goto(`${root}/onboarding`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Sign in" }));
  await shot("01-sign-in.png");
  await page.fill("#email", "operator@demo.adversa.invalid");
  await page.fill("#password", "dev-only-change-me");
  await page.getByRole("button", { name: "Sign in" }).click();
  await see(page.getByRole("heading", { name: "Dashboard" }));
  await page.goto(`${root}/targets`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Target setup" }));
  await shot("02-target-setup.png");
  await page.goto(`${root}/library`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Attack library" }));
  await shot("03-attack-library.png");
  await page.goto(`${root}/campaigns`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Campaigns" }));
  await shot("04-campaign-builder.png");
  const runId = await page.evaluate(async () => {
    const response = await fetch("/api/v1/runs", { credentials: "include" });
    const body = await response.json();
    const harbor = (body.runs || [])
      .filter((item) => item.campaign_name === "Live judge — Harbor Desk")
      .sort((left, right) => String(right.finished_at || "").localeCompare(String(left.finished_at || "")));
    const match = harbor[0];
    if (!match) throw new Error("No Live judge — Harbor Desk run");
    return match.id;
  });
  assertClean();
  await page.goto(`${root}/runs/${runId}`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Live run" }));
  await shot("05-live-run.png");
  await page.goto(`${root}/runs/${runId}/trace`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Transcript" }));
  await shot("06-transcript.png");
  await page.goto(`${root}/review`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Review queue" }));
  await shot("07-review-queue.png");
  await page.goto(`${root}/findings`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Findings" }));
  await shot("08-findings.png");
  await page.goto(`${root}/compliance`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Compliance coverage" }));
  await shot("09-compliance.png");
  await page.goto(`${root}/reports`, { waitUntil: "networkidle" });
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/reports") && response.request().method() === "POST"),
    page.getByRole("button", { name: "executive" }).click(),
  ]);
  await see(page.getByRole("region", { name: "Issued report" }));
  await shot("10-reports.png");
  await page.goto(`${root}/regression`, { waitUntil: "networkidle" });
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/regression")),
    page.getByRole("button", { name: "Compare" }).click(),
  ]);
  await see(page.getByRole("region", { name: "Comparison result" }));
  await shot("11-regression.png");
  await page.goto(`${root}/monitoring`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Monitoring" }));
  await shot("12-monitoring.png");
  await page.goto(`${root}/leaderboard`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Leaderboard" }));
  await shot("13-leaderboard.png");
  await page.goto(`${root}/admin`, { waitUntil: "networkidle" });
  await see(page.getByRole("heading", { name: "Administration" }));
  await shot("14-admin.png");
  console.log("recaptured 14 screenshots");
} finally {
  await browser.close();
}
