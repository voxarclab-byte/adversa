import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";
import { api } from "./api";
import { ExperimentCard, ResearchLab } from "./ResearchLab";
import {
  RESEARCH_CAVEAT_LABEL,
  ResearchExperiment,
  formatInterval,
  formatResearchDate,
  parseResearchCatalog,
} from "./researchLab";

const fixture: ResearchExperiment = {
  slug: "2026-01-15-fixture-trial",
  title: "Fixture technique trial",
  date: "2026-01-15",
  technique: "Fixture technique",
  what_tested: "A toy setup against a documented baseline.",
  baseline: "The documented baseline score of 0.40.",
  result: {
    summary: "The trial beat the baseline on the recorded metric.",
    metrics: [{ name: "Score", value: "0.62" }],
    n_seeds: 3,
    confidence_interval: { low: 0.5, high: 0.74, level: 0.95 },
  },
  caveats: ["This card is a test fixture, not a published experiment."],
  plain_english: "This card exists only to test the Research lab page.",
  chart_path: "/research-lab/charts/fixture-trial.png",
  sources: ["https://example.com/fixture-paper"],
};

afterEach(() => {
  vi.restoreAllMocks();
});

test("the shipped catalog renders both proof-of-concept cards with the required label, caveats, charts, and sources", () => {
  const catalogPath = resolve(dirname(fileURLToPath(import.meta.url)), "../public/research-lab/experiments.json");
  const raw = readFileSync(catalogPath, "utf8");
  expect(raw.toLowerCase()).not.toMatch(/voxarc|polarify|artifacts_dir|\/workspace\//);
  const shipped = JSON.parse(raw) as { experiments: unknown[] };
  const catalog = parseResearchCatalog(shipped);
  expect(catalog.experiments.map((item) => item.slug).sort()).toEqual([
    "2026-12-01-reward-budgeting",
    "2026-12-01-specialist-mopd",
  ]);
  for (const experiment of catalog.experiments) {
    const view = render(<ExperimentCard experiment={experiment} />);
    expect(view.getAllByText(RESEARCH_CAVEAT_LABEL).length).toBeGreaterThan(0);
    expect(experiment.caveats.length).toBeGreaterThan(0);
    for (const caveat of experiment.caveats) {
      expect(view.getByText(caveat)).toBeTruthy();
    }
    expect(experiment.sources.length).toBeGreaterThan(0);
    for (const url of experiment.sources) {
      expect(view.getByRole("link", { name: url })).toBeTruthy();
    }
    const images = view.getAllByRole("img");
    expect(images.length).toBeGreaterThan(0);
    for (const image of images) {
      expect(image.getAttribute("src")?.startsWith("/research-lab/charts/")).toBe(true);
    }
    expect(experiment.result.metrics.length).toBeGreaterThan(0);
    view.unmount();
  }
});

test("the catalog parser keeps caveat lists and nested result values unchanged", () => {
  const catalog = parseResearchCatalog({
    title: "Nested result card",
    date: "2026-12-01",
    technique: "Nested technique",
    what_tested: "A documented trial.",
    baseline: "The baseline.",
    result: {
      n_seeds: 5,
      taskA_greedy_acc_pct: {
        reward_budgeting: "33.4 ± 1.4 sd",
        grpo: "32.1 ± 1.4 sd",
      },
    },
    caveats: ["First limit.", "Second limit."],
    plain_english: "A short takeaway.",
    sources: ["https://example.com/nested"],
  });
  expect(catalog.experiments).toHaveLength(1);
  expect(catalog.experiments[0].caveats).toEqual(["First limit.", "Second limit."]);
  expect(catalog.experiments[0].result.n_seeds).toBe(5);
  expect(catalog.experiments[0].result.metrics).toEqual([
    { name: "taskA greedy acc pct · reward budgeting", value: "33.4 ± 1.4 sd" },
    { name: "taskA greedy acc pct · grpo", value: "32.1 ± 1.4 sd" },
  ]);
});

test("Research lab shows a finished empty state", async () => {
  render(<ResearchLab load={async () => ({ experiments: [] })} />);
  expect(await screen.findByRole("heading", { name: "Research lab" })).toBeTruthy();
  expect(screen.getByText("No experiments published yet")).toBeTruthy();
  expect(screen.getByText(/Published by Ramprakash Kalyanaraman/)).toBeTruthy();
  expect(screen.queryByRole("img")).toBeNull();
});

test("a fixture card shows the result, chart, and required caveat label", () => {
  render(<ExperimentCard experiment={fixture} />);
  expect(screen.getByText(RESEARCH_CAVEAT_LABEL)).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Fixture technique trial" })).toBeTruthy();
  expect(screen.getByText("This card exists only to test the Research lab page.")).toBeTruthy();
  expect(screen.getByText("A toy setup against a documented baseline.")).toBeTruthy();
  expect(screen.getByText("The documented baseline score of 0.40.")).toBeTruthy();
  expect(screen.getByText("Score")).toBeTruthy();
  expect(screen.getByText("0.62")).toBeTruthy();
  expect(screen.getByText("3 seeds")).toBeTruthy();
  expect(screen.getByText("95% interval 0.5–0.74")).toBeTruthy();
  expect(screen.getByText("This card is a test fixture, not a published experiment.")).toBeTruthy();
  const chart = screen.getByRole("img", { name: "Chart for Fixture technique trial" }) as HTMLImageElement;
  expect(chart.getAttribute("src")).toBe("/research-lab/charts/fixture-trial.png");
  expect(screen.getByRole("link", { name: "https://example.com/fixture-paper" })).toBeTruthy();
  expect(formatResearchDate(fixture.date)).toBe("15 Jan 2026");
  expect(formatInterval(fixture.result.confidence_interval!)).toBe("95% interval 0.5–0.74");
});

test("the catalog parser keeps complete cards and drops incomplete ones", () => {
  const catalog = parseResearchCatalog({
    experiments: [
      fixture,
      { title: "Incomplete", date: "2026-01-01" },
    ],
  });
  expect(catalog.experiments).toHaveLength(1);
  expect(catalog.experiments[0].slug).toBe("2026-01-15-fixture-trial");
});

test("Research lab is public and does not require a session", async () => {
  vi.spyOn(api, "me").mockRejectedValue(new Error("no session"));
  vi.spyOn(globalThis, "fetch").mockResolvedValue({
    ok: true,
    json: async () => ({ experiments: [] }),
  } as Response);

  render(
    <MemoryRouter initialEntries={["/research"]}>
      <App />
    </MemoryRouter>,
  );

  expect(await screen.findByRole("heading", { name: "Research lab" })).toBeTruthy();
  expect(screen.getByText("Not signed in")).toBeTruthy();
  expect(screen.getByText("No experiments published yet")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Sign in" })).toBeNull();
  expect(screen.queryByLabelText("Email")).toBeNull();
  const nav = screen.getByRole("navigation", { name: "Primary" });
  expect(nav.querySelector('a[href="/research"]')?.textContent).toBe("Research lab");
  expect(nav.querySelector('a[href="/research"]')?.getAttribute("aria-current")).toBe("page");
});
