export const RESEARCH_CAVEAT_LABEL = "Research experiment, not independently replicated";
export const RESEARCH_CATALOG_URL = "/research-lab/experiments.json";

export type ResearchMetric = {
  name: string;
  value: string;
  unit?: string;
};

export type ResearchInterval = {
  low: number;
  high: number;
  level?: number;
};

export type ResearchResult = {
  summary?: string;
  metrics: ResearchMetric[];
  n_seeds?: number;
  confidence_interval?: ResearchInterval;
};

export type ResearchExperiment = {
  slug: string;
  title: string;
  date: string;
  technique: string;
  what_tested: string;
  baseline: string;
  result: ResearchResult;
  caveats: string[];
  plain_english: string;
  chart_path?: string;
  extra_charts?: string[];
  sources: string[];
};

export type ResearchCatalog = {
  experiments: ResearchExperiment[];
};

function asString(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function asNumber(value: unknown): number | undefined {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() && Number.isFinite(Number(value))) return Number(value);
  return undefined;
}

function slugify(date: string, title: string): string {
  const stem = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48);
  return stem ? `${date}-${stem}` : date;
}

function parseSources(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const urls: string[] = [];
  for (const item of value) {
    if (typeof item === "string" && /^https?:\/\//i.test(item.trim())) {
      urls.push(item.trim());
    } else if (item && typeof item === "object") {
      const record = item as Record<string, unknown>;
      const url = asString(record.url) || asString(record.href);
      if (/^https?:\/\//i.test(url)) urls.push(url);
    }
  }
  return urls;
}

function humanizeKey(key: string): string {
  return key.replace(/_/g, " ");
}

function parseCaveats(value: unknown): string[] {
  if (typeof value === "string") {
    const text = value.trim();
    return text ? [text] : [];
  }
  if (Array.isArray(value)) {
    return value.map((item) => (typeof item === "string" ? item.trim() : "")).filter(Boolean);
  }
  return [];
}

function flattenMetrics(value: unknown, prefix = ""): ResearchMetric[] {
  if (value == null || value === "") return [];
  if (typeof value !== "object") {
    const name = prefix || "value";
    return [{ name, value: String(value).trim() }];
  }
  if (Array.isArray(value)) {
    const named = value.flatMap((item) => {
      if (!item || typeof item !== "object" || Array.isArray(item)) return [];
      const record = item as Record<string, unknown>;
      const name = asString(record.name) || asString(record.metric) || asString(record.key);
      if (!name) return [];
      const raw = record.value ?? record.score ?? record.result;
      const valueText = raw == null ? "" : String(raw).trim();
      if (!valueText) return [];
      const label = prefix ? `${prefix} · ${name}` : name;
      const unit = asString(record.unit) || undefined;
      return unit ? [{ name: label, value: valueText, unit }] : [{ name: label, value: valueText }];
    });
    if (named.length > 0 && named.length === value.length) return named;
    return value.flatMap((item, index) => flattenMetrics(item, prefix ? `${prefix} · ${index + 1}` : String(index + 1)));
  }
  return Object.entries(value as Record<string, unknown>).flatMap(([key, raw]) => {
    const label = prefix ? `${prefix} · ${humanizeKey(key)}` : humanizeKey(key);
    return flattenMetrics(raw, label);
  });
}

function parseMetrics(value: unknown): ResearchMetric[] {
  return flattenMetrics(value);
}

function parseInterval(value: unknown): ResearchInterval | undefined {
  if (!value || typeof value !== "object") return undefined;
  const record = value as Record<string, unknown>;
  const low = asNumber(record.low ?? record.lower ?? record.min);
  const high = asNumber(record.high ?? record.upper ?? record.max);
  if (low == null || high == null) return undefined;
  const level = asNumber(record.level ?? record.confidence);
  return level == null ? { low, high } : { low, high, level };
}

const RESULT_META = new Set([
  "summary",
  "text",
  "metrics",
  "key_metrics",
  "values",
  "n_seeds",
  "seeds",
  "n",
  "confidence_interval",
  "interval",
  "ci",
]);

function parseResult(value: unknown): ResearchResult {
  if (typeof value === "string") {
    return { summary: value.trim() || undefined, metrics: [] };
  }
  if (!value || typeof value !== "object") {
    return { metrics: [] };
  }
  const record = value as Record<string, unknown>;
  const summary = asString(record.summary) || asString(record.text) || undefined;
  const declared = record.metrics ?? record.key_metrics ?? record.values;
  const rest: Record<string, unknown> = {};
  for (const [key, raw] of Object.entries(record)) {
    if (!RESULT_META.has(key)) rest[key] = raw;
  }
  const metrics = [
    ...parseMetrics(declared),
    ...parseMetrics(rest),
  ];
  const nSeeds = asNumber(record.n_seeds ?? record.seeds ?? record.n);
  const interval = parseInterval(record.confidence_interval ?? record.interval ?? record.ci);
  const result: ResearchResult = { metrics };
  if (summary) result.summary = summary;
  if (nSeeds != null) result.n_seeds = nSeeds;
  if (interval) result.confidence_interval = interval;
  return result;
}

function parseChartPath(value: unknown): string | undefined {
  const path = asString(value);
  if (!path) return undefined;
  if (/^https?:\/\//i.test(path)) return path;
  if (path.startsWith("/research-lab/")) return path;
  if (path.startsWith("/workspace/") || path.startsWith("/home/") || path.startsWith("/tmp/")) {
    return undefined;
  }
  if (path.startsWith("/")) return path;
  return `/research-lab/${path.replace(/^\.\//, "")}`;
}

function parseChartList(value: unknown): string[] {
  const items = Array.isArray(value) ? value : value ? [value] : [];
  return items.map(parseChartPath).filter((item): item is string => Boolean(item));
}

export function parseResearchExperiment(raw: unknown): ResearchExperiment | null {
  if (!raw || typeof raw !== "object") return null;
  const record = raw as Record<string, unknown>;
  const title = asString(record.title);
  const date = asString(record.date);
  const technique = asString(record.technique);
  const whatTested = asString(record.what_tested);
  const baseline = asString(record.baseline);
  const caveats = parseCaveats(record.caveats);
  const plainEnglish = asString(record.plain_english);
  if (!title || !date || !technique || !whatTested || !baseline || caveats.length === 0 || !plainEnglish) {
    return null;
  }
  const slug = asString(record.slug) || slugify(date, title);
  const experiment: ResearchExperiment = {
    slug,
    title,
    date,
    technique,
    what_tested: whatTested,
    baseline,
    result: parseResult(record.result),
    caveats,
    plain_english: plainEnglish,
    sources: parseSources(record.sources),
  };
  const chart = parseChartPath(record.chart_path);
  if (chart) experiment.chart_path = chart;
  const extras = parseChartList(record.extra_charts);
  if (extras.length > 0) experiment.extra_charts = extras;
  return experiment;
}

export function parseResearchCatalog(data: unknown): ResearchCatalog {
  let rows: unknown[] = [];
  if (Array.isArray(data)) {
    rows = data;
  } else if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    if (Array.isArray(record.experiments)) rows = record.experiments;
    else if (asString(record.title)) rows = [record];
  }
  const experiments = rows
    .map(parseResearchExperiment)
    .filter((item): item is ResearchExperiment => item !== null)
    .sort((a, b) => b.date.localeCompare(a.date) || a.slug.localeCompare(b.slug));
  return { experiments };
}

export async function loadResearchCatalog(
  source: string | (() => Promise<unknown>) = RESEARCH_CATALOG_URL,
): Promise<ResearchCatalog> {
  const data = typeof source === "function"
    ? await source()
    : await (await fetch(source)).json();
  return parseResearchCatalog(data);
}

export function formatResearchDate(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!match) return iso;
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const month = months[Number(match[2]) - 1];
  if (!month) return iso;
  return `${Number(match[3])} ${month} ${match[1]}`;
}

export function formatInterval(interval: ResearchInterval): string {
  const range = `${interval.low}–${interval.high}`;
  if (interval.level == null) return `Interval ${range}`;
  const percent = interval.level <= 1 ? Math.round(interval.level * 100) : Math.round(interval.level);
  return `${percent}% interval ${range}`;
}
