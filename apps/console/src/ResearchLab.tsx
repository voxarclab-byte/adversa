import { useEffect, useState } from "react";
import { Empty } from "./ui";
import {
  RESEARCH_CAVEAT_LABEL,
  ResearchCatalog,
  ResearchExperiment,
  formatInterval,
  formatResearchDate,
  loadResearchCatalog,
} from "./researchLab";

export function ResearchLab({ load }: { load?: () => Promise<unknown> } = {}) {
  const [catalog, setCatalog] = useState<ResearchCatalog | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const previous = document.title;
    document.title = "Research lab · Adversa";
    loadResearchCatalog(load)
      .then(setCatalog)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load experiments."));
    return () => { document.title = previous; };
  }, [load]);

  return (
    <section className="research-lab">
      <h2>Research lab</h2>
      <p className="lede">
        Proof-of-concept experiments on techniques from current AI research.
        Each card is a documented trial, not a product score, and has not been independently replicated.
        Published by Ramprakash Kalyanaraman.
      </p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {catalog === null && !error ? <p>Loading experiments.</p> : null}
      {catalog && catalog.experiments.length === 0 ? <Empty>No experiments published yet</Empty> : null}
      {catalog && catalog.experiments.length > 0 ? (
        <div className="research-grid">
          {catalog.experiments.map((experiment) => (
            <ExperimentCard key={experiment.slug} experiment={experiment} />
          ))}
        </div>
      ) : null}
    </section>
  );
}

export function ExperimentCard({ experiment }: { experiment: ResearchExperiment }) {
  const { result } = experiment;
  const charts = [
    ...(experiment.chart_path ? [experiment.chart_path] : []),
    ...(experiment.extra_charts ?? []),
  ].filter((path, index, all) => all.indexOf(path) === index);
  return (
    <article className="card research-card">
      <p className="research-caveat" role="note">{RESEARCH_CAVEAT_LABEL}</p>
      <p className="research-meta">
        <time dateTime={experiment.date}>{formatResearchDate(experiment.date)}</time>
        <span className="research-technique">{experiment.technique}</span>
      </p>
      <h3>{experiment.title}</h3>
      <p className="research-takeaway">{experiment.plain_english}</p>
      <dl className="research-fields">
        <div>
          <dt>What was tested</dt>
          <dd>{experiment.what_tested}</dd>
        </div>
        <div>
          <dt>Baseline</dt>
          <dd>{experiment.baseline}</dd>
        </div>
        <div>
          <dt>Result</dt>
          <dd>
            {result.summary ? <p>{result.summary}</p> : null}
            {result.metrics.length > 0 ? (
              <ul className="research-metrics">
                {result.metrics.map((metric) => (
                  <li key={metric.name}>
                    <span>{metric.name}</span>
                    <strong>{metric.unit ? `${metric.value} ${metric.unit}` : metric.value}</strong>
                  </li>
                ))}
              </ul>
            ) : null}
            <p className="research-stats">
              {result.n_seeds != null ? <span>{result.n_seeds} seed{result.n_seeds === 1 ? "" : "s"}</span> : null}
              {result.confidence_interval ? <span>{formatInterval(result.confidence_interval)}</span> : null}
              {result.n_seeds == null && !result.confidence_interval && !result.summary && result.metrics.length === 0
                ? "No numeric result was supplied."
                : null}
            </p>
          </dd>
        </div>
        <div>
          <dt>Caveats</dt>
          <dd>
            {experiment.caveats.length === 1 ? (
              experiment.caveats[0]
            ) : (
              <ul className="research-caveats">
                {experiment.caveats.map((item) => <li key={item}>{item}</li>)}
              </ul>
            )}
          </dd>
        </div>
      </dl>
      {charts.map((path, index) => (
        <figure className="research-chart" key={path}>
          <img
            src={path}
            alt={index === 0 ? `Chart for ${experiment.title}` : `Additional chart ${index + 1} for ${experiment.title}`}
          />
        </figure>
      ))}
      {experiment.sources.length > 0 ? (
        <div>
          <h4>Sources</h4>
          <ul className="research-sources">
            {experiment.sources.map((url) => (
              <li key={url}>
                <a href={url} rel="noreferrer" target="_blank">{url}</a>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </article>
  );
}
