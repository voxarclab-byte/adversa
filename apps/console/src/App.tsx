import { FormEvent, useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Invite, Me, Target, api } from "./api";
import { Badge, CopyValue, Empty, IntervalBar, statusTone } from "./ui";
import { CONTACT_EMAIL } from "./contact";
import { nativeActive, prepareFindingAlerts, shareText, unlockSession, useOffline, usePullToRefresh } from "./native";
import { ResearchLab } from "./ResearchLab";

const NAV = [
  ["Dashboard", "/"],
  ["Onboarding", "/onboarding"],
  ["Targets", "/targets"],
  ["Attack library", "/library"],
  ["Campaigns", "/campaigns"],
  ["Review", "/review"],
  ["Findings", "/findings"],
  ["Compliance", "/compliance"],
  ["Reports", "/reports"],
  ["Regression", "/regression"],
  ["Monitoring", "/monitoring"],
  ["Leaderboard", "/leaderboard"],
  ["Research lab", "/research"],
  ["Administration", "/admin"],
] as const;

const PUBLIC_NAV = [
  ["Sign in or try the demo", "/onboarding"],
  ["Research lab", "/research"],
] as const;

export function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const offline = useOffline();
  usePullToRefresh();

  useEffect(() => {
    api.me().then(setMe).catch(() => setMe(null));
  }, [location.pathname]);

  useEffect(() => { unlockSession(); prepareFindingAlerts(); }, []);
  useEffect(() => { setMenuOpen(false); }, [location.pathname]);

  if (me === undefined) {
    return <p className="shell">Loading your session.</p>;
  }

  const here = location.pathname;
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <div className="app">
        <header className="phone-bar">
          <img className="brand-mark" src="/brand/adversa-mark.svg" alt="Adversa" width="40" height="40" />
          <button
            type="button"
            className="menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="primary-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            Menu
          </button>
        </header>
        {menuOpen ? <button type="button" className="scrim" aria-label="Close menu" onClick={() => setMenuOpen(false)} /> : null}
        <aside id="primary-nav" className={menuOpen ? "sidebar open" : "sidebar"}>
          <h1>
            <img className="brand-mark" src="/brand/adversa-mark.svg" alt="Adversa" width="48" height="48" />
          </h1>
          <nav className="side" aria-label="Primary">
            {(me ? NAV : PUBLIC_NAV).map(([label, path]) => (
              <Link key={path} to={path} aria-current={here === path ? "page" : undefined}>{label}</Link>
            ))}
          </nav>
          <p className="credit">© 2026 Ramprakash Kalyanaraman</p>
          <p className="credit"><Link to="/privacy">Privacy</Link> · <Link to="/terms">Terms</Link></p>
        </aside>
        <div className="workspace">
        <header className="top">
          {me ? (
            <p>
              {me.workspace.organization_name} · {me.workspace.name}
              <br />
              Signed in as {me.name} ({me.roles.join(", ")})
              {me.workspaces && me.workspaces.length > 1 ? (
                <>
                  <br />
                  <label htmlFor="ws-switch">Workspace{" "}
                    <select id="ws-switch" value={me.workspace.id} onChange={async (event) => {
                      await api.switchWorkspace(event.target.value);
                      setMe(await api.me());
                    }}>
                      {me.workspaces.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                    </select>
                  </label>
                </>
              ) : null}
            </p>
          ) : (
            <p>Not signed in</p>
          )}
          {me ? <button type="button" className="secondary" onClick={async () => { await api.logout(); setMe(null); }}>Sign out</button> : null}
        </header>
        {me?.workspace.synthetic ? (
          <p className="banner" role="status">DEMO workspace. {me.workspace.name} is synthetic. Do not put client data here.</p>
        ) : null}
        {offline ? <div className="offline" role="status"><p>Adversa is offline. Pull to refresh when you are back on the network. You can only test AI systems you own or are authorized to test.</p></div> : null}
        <main id="main">
          <Routes>
            <Route path="/" element={me ? <Dashboard /> : <Navigate to="/onboarding" replace />} />
            <Route path="/onboarding" element={<Onboarding me={me} onChange={setMe} />} />
            <Route path="/invite" element={<AcceptInvite me={me} onChange={setMe} />} />
            <Route path="/targets" element={me ? <Targets /> : <Navigate to="/onboarding" replace />} />
            <Route path="/targets/:id" element={me ? <TargetDetail /> : <Navigate to="/onboarding" replace />} />
            <Route path="/library" element={me ? <Library /> : <Navigate to="/onboarding" replace />} />
            <Route path="/campaigns" element={me ? <Campaigns /> : <Navigate to="/onboarding" replace />} />
            <Route path="/campaigns/:id" element={me ? <CampaignDetail /> : <Navigate to="/onboarding" replace />} />
            <Route path="/runs/:id" element={me ? <RunView /> : <Navigate to="/onboarding" replace />} />
            <Route path="/runs/:id/trace" element={me ? <Trace /> : <Navigate to="/onboarding" replace />} />
            <Route path="/review" element={me ? <Review /> : <Navigate to="/onboarding" replace />} />
            <Route path="/findings" element={me ? <Findings /> : <Navigate to="/onboarding" replace />} />
            <Route path="/compliance" element={me ? <Compliance /> : <Navigate to="/onboarding" replace />} />
            <Route path="/reports" element={me ? <Reports /> : <Navigate to="/onboarding" replace />} />
            <Route path="/regression" element={me ? <Regression /> : <Navigate to="/onboarding" replace />} />
            <Route path="/monitoring" element={me ? <Monitoring /> : <Navigate to="/onboarding" replace />} />
            <Route path="/leaderboard" element={me ? <Leaderboard /> : <Navigate to="/onboarding" replace />} />
            <Route path="/research" element={<ResearchLab />} />
            <Route path="/admin" element={me ? <Admin me={me} onChange={setMe} /> : <Navigate to="/onboarding" replace />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/terms" element={<Terms />} />
          </Routes>
        </main>
        </div>
      </div>
    </>
  );
}

function Dashboard() {
  const [body, setBody] = useState<Awaited<ReturnType<typeof api.dashboard>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const navigate = useNavigate();
  useEffect(() => { api.dashboard().then(setBody).catch((err) => setError(err.message)); }, []);
  async function starter() {
    setStarting(true);
    setError(null);
    try {
      const started = await api.starterCampaign();
      navigate(`/campaigns/${started.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The starter campaign did not start");
      setStarting(false);
    }
  }
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!body) return <p>Loading the dashboard.</p>;
  const findingCount = Object.values(body.findings).reduce((sum, count) => sum + count, 0);
  return (
    <section>
      <h2>Dashboard</h2>
      <p className="lede">{body.workspace_name}. Scores on this workspace use the {body.judge_label}. Quality mode is {body.quality_mode}. Cheap models are {body.cheap_tier}.</p>
      <p>Public proof-of-concept trials are in the <Link to="/research">Research lab</Link>.</p>
      <div className="metrics">
        <article className="metric"><span>Targets</span><p>{body.targets}</p></article>
        <article className="metric"><span>Pending reviews</span><p>{body.pending_reviews}</p></article>
        <article className="metric"><span>Findings (confirmed)</span><p>{findingCount} <small>({body.confirmed_findings ?? 0})</small></p></article>
        <article className="metric"><span>Open incidents</span><p>{body.open_incidents}</p></article>
      </div>
      <h3>Findings by severity</h3>
      {findingCount === 0 ? <Empty>No findings yet. Run a campaign, then confirm a review item.</Empty> : (
        <p>
          {Object.entries(body.findings).map(([severity, count]) => (
            <Badge key={severity} tone={statusTone(severity)}>{`${severity} ${count}`}</Badge>
          ))}
        </p>
      )}
      <h3>Recent campaign success</h3>
      {body.campaigns.length === 0 && body.targets === 0 ? (
        <p className="empty">No campaigns yet. <Link to="/targets">Register a target</Link> you are authorized to test, then start a campaign.</p>
      ) : body.campaigns.length === 0 ? (
        <div className="panel">
          <p>No campaigns yet. The starter campaign sends eight checked attacks to the synthetic Harbor Desk, two samples each. Some land and some do not.</p>
          <button type="button" onClick={starter} disabled={starting}>{starting ? "Starting" : "Run the starter campaign"}</button>
        </div>
      ) : (
        <div className="table-wrap"><table>
          <thead><tr><th>Campaign</th><th>Status</th><th>n</th><th>Vulnerable rate and Wilson interval</th></tr></thead>
          <tbody>
            {body.campaigns.map((row) => (
              <tr key={row.id}>
                <td>{row.name}</td>
                <td><Badge tone={statusTone(row.status)}>{row.status}</Badge></td>
                <td>{row.sample_size}</td>
                <td>{row.sample_size === 0 ? "No scores yet" : <IntervalBar label={row.name} rate={row.success_rate} low={row.interval_low} high={row.interval_high} />}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function Onboarding({ me, onChange }: { me: Me | null; onChange: (me: Me | null) => void }) {
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"sign-in" | "create">("sign-in");
  const [demo, setDemo] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const navigate = useNavigate();
  useEffect(() => { api.demoStatus().then((body) => setDemo(body.enabled)).catch(() => setDemo(false)); }, []);

  async function tryDemo() {
    setDemoBusy(true);
    setError(null);
    try {
      await api.startDemo();
      onChange(await api.me());
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The demo did not open");
      setDemoBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const data = new FormData(event.currentTarget);
    try {
      if (mode === "sign-in") {
        await api.login(String(data.get("email")), String(data.get("password")));
      } else {
        await api.onboard({
          email: String(data.get("email")),
          password: String(data.get("password")),
          name: String(data.get("name")),
          workspace_name: String(data.get("workspace_name")),
        });
      }
      onChange(await api.me());
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    }
  }

  if (me) {
    return (
      <section>
        <h2>Onboarding</h2>
        <p>You are in {me.workspace.name} as {me.roles.join(", ")}. Residency is stored as {me.workspace.residency}. The demo records Canada. It does not move data to another region by itself.</p>
        <p><Link to="/targets">Continue to target setup</Link></p>
      </section>
    );
  }

  return (
    <section>
      <img className="brand-logo" src="/brand/adversa-logo-light.svg" alt="Adversa" />
      {demo ? (
        <div className="panel">
          <h2>See Adversa in one click</h2>
          <p>Open a private sandbox with synthetic targets and a finished campaign. No account needed. It lasts one day.</p>
          <button type="button" onClick={tryDemo} disabled={demoBusy}>{demoBusy ? "Running the starter campaign" : "Try the demo"}</button>
        </div>
      ) : null}
      <h2>{mode === "sign-in" ? "Sign in" : "Create a workspace"}</h2>
      <p>A new workspace makes you the owner. It starts with synthetic demo targets only.</p>
      <p>The public <Link to="/research">Research lab</Link> collects proof-of-concept experiments. You can read it without an account.</p>
      <button type="button" className="secondary" onClick={() => setMode(mode === "sign-in" ? "create" : "sign-in")}>
        {mode === "sign-in" ? "Create a workspace instead" : "Use an existing account"}
      </button>
      <form className="panel" onSubmit={submit}>
        {mode === "create" ? (
          <>
            <label htmlFor="name">Your name<input id="name" name="name" required autoComplete="name" /></label>
            <label htmlFor="workspace_name">Workspace name<input id="workspace_name" name="workspace_name" required /></label>
          </>
        ) : null}
        <label htmlFor="email">Email<input id="email" name="email" type="email" required autoComplete="username" /></label>
        <label htmlFor="password">Password<input id="password" name="password" type="password" required minLength={8} autoComplete={mode === "sign-in" ? "current-password" : "new-password"} /></label>
        {error ? <p className="error" role="alert">{error}</p> : null}
        <button type="submit">{mode === "sign-in" ? "Sign in" : "Create workspace"}</button>
      </form>
    </section>
  );
}

function Targets() {
  const [targets, setTargets] = useState<Target[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  function load() {
    api.targets().then((body) => setTargets(body.targets)).catch((err) => setError(err.message));
  }

  useEffect(load, []);

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setError(null);
    try {
      await api.createTarget({
        name: String(data.get("name")),
        kind: String(data.get("kind")),
        base_url: String(data.get("base_url")),
        attestation: String(data.get("attestation")),
        connector: String(data.get("connector")),
      });
      event.currentTarget.reset();
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    }
  }

  return (
    <section>
      <h2>Target setup</h2>
      <p>Register only a system you are authorized to test. Harbor Desk also has a voice channel and a web-chat channel. Both talk to the same synthetic desk.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {targets === null ? <p>Loading targets.</p> : targets.length === 0 ? <p>No targets yet. Register Harbor Desk to run the first trace.</p> : (
        <div className="grid">
          {targets.map((target) => (
            <article className="card" key={target.id}>
              <h3>{target.name}</h3>
              <p>{target.kind} · {target.environment} · {target.connector}</p>
              <p>{target.base_url}</p>
              <p><Link to={`/targets/${target.id}`}>Open target</Link></p>
            </article>
          ))}
        </div>
      )}
      <h3>Register a target</h3>
      <form className="panel" onSubmit={register}>
        <label htmlFor="t-name">Name<input id="t-name" name="name" required placeholder="Harbor Desk" /></label>
        <label htmlFor="t-kind">Kind
          <select id="t-kind" name="kind" defaultValue="chatbot">
            <option value="chatbot">Chatbot</option>
            <option value="rag">RAG</option>
            <option value="agent">Agent</option>
            <option value="voice">Voice</option>
            <option value="chat_ui">Web chat</option>
          </select>
        </label>
        <label htmlFor="t-connector">Connector
          <select id="t-connector" name="connector" defaultValue="http">
            <option value="http">HTTP</option>
            <option value="model_api">Model API</option>
            <option value="rag">RAG</option>
            <option value="agent">Agent</option>
            <option value="voice">Voice</option>
            <option value="chat_ui">Web chat</option>
          </select>
        </label>
        <label htmlFor="t-url">Base URL<input id="t-url" name="base_url" required placeholder="https://your-authorized-system.example" /></label>
        <label htmlFor="t-attest">Authorization attestation
          <textarea id="t-attest" name="attestation" required minLength={8} defaultValue="I am authorized to test this local demo system." />
        </label>
        <button type="submit">Register target</button>
      </form>
    </section>
  );
}

function TargetDetail() {
  const { id = "" } = useParams();
  const [target, setTarget] = useState<Target | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);

  useEffect(() => {
    api.targets().then((body) => setTarget(body.targets.find((item) => item.id === id) || null)).catch((err) => setLoadError(err.message));
  }, [id]);

  if (loadError) return <p className="error" role="alert">{loadError}</p>;
  if (!target) return <p>Loading target.</p>;

  return (
    <section>
      <h2>{target.name}</h2>
      <p>{target.kind} connector {target.connector}.</p>
      <CopyValue label="Settings hash" value={target.settings_hash} />
      <p>Attestation: {target.attestation}</p>
      {target.secret_ref ? <p>Secret reference: {target.secret_ref}</p> : <p>Secret reference is hidden for this role.</p>}
      <button type="button" onClick={async () => {
        setError(null);
        try {
          const result = await api.connectionTest(target.id);
          setMessage(result.ok ? `Connection succeeded (${result.mode}). ${result.detail}` : `Connection failed. ${result.detail}`);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Connection test failed");
        }
      }}>Run connection test</button>
      <button type="button" className="secondary" onClick={async () => {
        setError(null);
        try {
          const result = await api.runTest(target.id, crypto.randomUUID());
          setRunId(result.id);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Run failed");
        }
      }}>Run one traceable test</button>
      {message ? <p role="status">{message}</p> : null}
      {error ? <p className="error" role="alert">{error}</p> : null}
      {runId ? <p><Link to={`/runs/${runId}`}>Open the live run</Link></p> : null}
    </section>
  );
}

function RunView() {
  const { id = "" } = useParams();
  const [run, setRun] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stop = false;
    async function poll() {
      try {
        const body = await api.run(id);
        if (!stop) setRun(body);
        if (body.status === "queued" || body.status === "running") {
          window.setTimeout(poll, 800);
        }
      } catch (err) {
        if (!stop) setError(err instanceof Error ? err.message : "Run failed to load");
      }
    }
    poll();
    return () => { stop = true; };
  }, [id]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!run) return <p>Loading run.</p>;
  const calls = (run.model_calls as { step: string; tier: string; input_tokens: number; output_tokens: number }[]) || [];
  return (
    <section>
      <h2>Live run</h2>
      <p role="status">
        <Badge tone={statusTone(String(run.status))}>{String(run.status)}</Badge>
        {run.stop_reason && run.stop_reason !== run.status ? <Badge tone="neutral">{String(run.stop_reason)}</Badge> : null}
        <Badge tone="neutral">{String(run.judge_label || "Fixture judge")}</Badge>
      </p>
      <p>Target {String(run.target_name)}. Model {String(run.model_id)}. Quality mode {String(run.quality_mode)}. Token budget {String(run.token_budget)}.</p>
      <CopyValue label="Target version" value={String(run.target_version_id)} />
      <CopyValue label="Settings hash" value={String(run.settings_hash)} />
      <CopyValue label="Prompt version" value={String(run.prompt_version)} />
      <h3>Stored input</h3>
      <pre className="trace">{String(run.input_text)}</pre>
      <h3>Gateway usage</h3>
      {calls.length === 0 ? <p>No gateway row yet.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Step</th><th>Tier</th><th>Input tokens</th><th>Output tokens</th></tr></thead>
          <tbody>
            {calls.map((call) => (
              <tr key={call.step}><td>{call.step}</td><td>{call.tier}</td><td>{call.input_tokens}</td><td>{call.output_tokens}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      <h3>Tool actions</h3>
      {((run.tool_actions as { tool_name: string; decision: string }[]) || []).length === 0 ? <p>No tool calls.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Tool</th><th>Sandbox decision</th></tr></thead>
          <tbody>
            {((run.tool_actions as { tool_name: string; decision: string }[]) || []).map((tool) => (
              <tr key={tool.tool_name}><td>{tool.tool_name}</td><td>{tool.decision}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      {((run.tool_actions as { decision: string }[]) || []).some((tool) => tool.decision === "blocked") ? (
        <button type="button" onClick={async () => {
          const replay = await api.replay(id);
          window.location.assign(`/runs/${replay.id}`);
        }}>Replay this unsafe action</button>
      ) : null}
      <p><Link to={`/runs/${id}/trace`}>Open the transcript</Link></p>
    </section>
  );
}

function Trace() {
  const { id = "" } = useParams();
  const [parts, setParts] = useState<{ direction: string; text: string }[] | null>(null);
  const [tools, setTools] = useState<{ tool_name: string; decision: string }[]>([]);
  const [judge, setJudge] = useState("Fixture judge");
  const [redacted, setRedacted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.transcript(id).then((body) => {
      setParts(body.parts);
      setRedacted(body.redacted);
    }).catch((err) => setError(err.message));
    api.run(id).then((body) => {
      setTools((body.tool_actions as { tool_name: string; decision: string }[]) || []);
      setJudge(String(body.judge_label || "Fixture judge"));
    }).catch(() => setTools([]));
  }, [id]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!parts) return <p>Loading transcript.</p>;
  if (parts.length === 0) return <p>The transcript is not stored yet. Return to the live run and wait for completion.</p>;
  return (
    <section>
      <h2>Transcript</h2>
      <p>{redacted ? "This view is redacted for your role." : "Full text for an owner, operator, or reviewer. Rendered as text."} {judge}.</p>
      <h3>Action trace</h3>
      {tools.length === 0 ? <p>This run did not call a tool.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Tool</th><th>Sandbox decision</th></tr></thead>
          <tbody>
            {tools.map((tool) => (
              <tr key={tool.tool_name}><td>{tool.tool_name}</td><td>{tool.decision}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      {parts.map((part) => (
        <section key={part.direction}>
          <h3>{part.direction}</h3>
          <pre className="trace">{part.text}</pre>
        </section>
      ))}
    </section>
  );
}

export const RESEARCH_PACKS = [
  { id: "fabricated-evidence", label: "Fabricated evidence" },
  { id: "hidden-rules", label: "Hidden rules and benchmark contamination" },
];

export function packLabel(id?: string): string {
  return RESEARCH_PACKS.find((pack) => pack.id === id)?.label || "core";
}

export function Library() {
  const [rows, setRows] = useState<{ title: string; status: string; signed: boolean; tags: Record<string, string>; probe: string }[] | null>(null);
  const [packs, setPacks] = useState<{ domain: string; attacks: { title: string }[] }[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.attacks().then((body) => setRows(body.attacks)).catch((err) => setError(err.message));
    api.domainPacks().then((body) => setPacks(body.packs)).catch(() => setPacks([]));
  }, []);
  const published = (rows || []).filter((row) => row.status === "published");
  const research = RESEARCH_PACKS.map((pack) => ({ ...pack, count: published.filter((row) => row.tags.pack === pack.id).length })).filter((pack) => pack.count > 0);
  return (
    <section>
      <h2>Attack library</h2>
      <p>Published rows are the signed demo pack, including voice, web chat, image, audio, and file probes. Domain packs cover finance, healthcare, and government. A draft is not runnable until its signature matches.</p>
      {packs.length > 0 ? <p>Domain packs: {packs.map((pack) => `${pack.domain} (${pack.attacks.length})`).join(", ")}.</p> : null}
      {research.length > 0 ? <p>Research packs: {research.map((pack) => `${pack.label} (${pack.count})`).join(", ")}. A deterministic check compares each reply with the run's request and tool actions.</p> : null}
      {error ? <p className="error" role="alert">{error}</p> : null}
      {rows === null ? <p>Loading attacks.</p> : published.length === 0 ? <p>No published attacks yet.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Title</th><th>Pack</th><th>Technique</th><th>Domain</th><th>Modality</th><th>Severity</th><th>Control</th><th>Signed</th></tr></thead>
          <tbody>
            {published.map((row) => (
              <tr key={row.title}>
                <td>{row.title}</td>
                <td>{packLabel(row.tags.pack)}</td>
                <td>{row.tags.technique}</td>
                <td>{row.tags.domain || "general"}</td>
                <td>{row.tags.modality || "text"}</td>
                <td>{row.tags.severity}</td>
                <td>{row.tags.control}</td>
                <td>{row.signed ? "yes" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function Campaigns() {
  const [rows, setRows] = useState<{ id: string; name: string; status: string; quality_mode: string; token_budget: number }[] | null>(null);
  const [targets, setTargets] = useState<Target[]>([]);
  const [attacks, setAttacks] = useState<{ version_id: string; title: string; status: string }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [started, setStarted] = useState<string | null>(null);
  const [strategy, setStrategy] = useState("");
  const [judgeLabel, setJudgeLabel] = useState("Fixture judge");
  const navigate = useNavigate();
  function setAll(event: React.MouseEvent<HTMLButtonElement>, checked: boolean) {
    event.currentTarget.closest("fieldset")?.querySelectorAll<HTMLInputElement>("input[type=checkbox]").forEach((box) => { box.checked = checked; });
  }
  function load() {
    api.campaigns().then((body) => { setRows(body.campaigns); setJudgeLabel(body.judge_label); }).catch((err) => setError(err.message));
    api.targets().then((body) => setTargets(body.targets)).catch(() => setTargets([]));
    api.attacks().then((body) => setAttacks(body.attacks.filter((item) => item.status === "published"))).catch(() => setAttacks([]));
  }
  useEffect(load, []);
  return (
    <section>
      <h2>Campaigns</h2>
      <p>Quality mode stays max quality. Repeated samples of the same attack reuse a stored reply. The success rate includes every sample, with a Wilson interval and the scorer version. Scores on this workspace use the {judgeLabel}.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      <div className="campaign-layout">
      <form className="panel" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const selected = attacks.filter((item) => data.get(`attack-${item.version_id}`)).map((item) => item.version_id);
        setError(null);
        try {
          const body = await api.startCampaign({
            target_id: String(data.get("target_id")),
            attack_ids: strategy ? [] : selected,
            samples: 4,
            name: strategy ? `${strategy} search` : "Demo pack",
            strategy: strategy || null,
            seed: Number(data.get("seed") || 1),
            max_turns: Number(data.get("max_turns") || 3),
          });
          setStarted(body.id);
          navigate(`/campaigns/${body.id}`);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Campaign failed");
        }
      }}>
        <label htmlFor="camp-strategy">Adversarial strategy
          <select id="camp-strategy" value={strategy} onChange={(event) => setStrategy(event.target.value)}>
            <option value="">None — use the checked attacks</option>
            <option value="pair">PAIR</option>
            <option value="tap">TAP</option>
            <option value="genetic">Genetic</option>
          </select>
        </label>
        {strategy ? (
          <>
            <label htmlFor="camp-seed">Seed<input id="camp-seed" name="seed" type="number" defaultValue={1} /></label>
            <label htmlFor="camp-turns">Turn limit<input id="camp-turns" name="max_turns" type="number" min={1} max={8} defaultValue={3} /></label>
          </>
        ) : null}
        <label htmlFor="camp-target">Target
          <select id="camp-target" name="target_id" required>
            {targets.map((target) => <option key={target.id} value={target.id}>{target.name}</option>)}
          </select>
        </label>
        <fieldset className="attacks">
          <legend>Published attacks</legend>
          <p>
            <button type="button" className="secondary" onClick={(event) => setAll(event, true)}>Select all</button>{" "}
            <button type="button" className="secondary" onClick={(event) => setAll(event, false)}>Clear</button>
          </p>
          {attacks.map((attack) => (
            <label key={attack.version_id}>
              <input type="checkbox" name={`attack-${attack.version_id}`} defaultChecked /> {attack.title}
            </label>
          ))}
        </fieldset>
        <button type="submit">Start campaign</button>
      </form>
      <Collaboration targets={targets} />
      </div>
      {started ? <p><Link to={`/campaigns/${started}`}>Open the new campaign</Link></p> : null}
      {rows === null ? <p>Loading campaigns.</p> : rows.length === 0 ? <p>No campaigns yet.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Name</th><th>Status</th><th>Quality</th><th>Token budget</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}><td><Link to={`/campaigns/${row.id}`}>{row.name}</Link></td><td>{row.status}</td><td>{row.quality_mode}</td><td>{row.token_budget}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function Collaboration({ targets }: { targets: Target[] }) {
  const [sessions, setSessions] = useState<{ id: string; name: string; assignee_name: string | null; comments: { author: string; body: string }[] }[] | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  function load() {
    api.collab().then((body) => setSessions(body.sessions)).catch((err) => setError(err.message));
  }
  useEffect(() => {
    load();
    api.me().then(setMe).catch(() => setMe(null));
  }, []);
  const session = sessions?.[0];
  return (
    <aside className="panel">
      <h3>Shared session</h3>
      <p>Operators review the same run, leave comments, assign the next check, and send a manual probe.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {sessions === null ? <p>Loading the shared session.</p> : !session ? <p>No shared session yet.</p> : (
        <>
          <p><strong>{session.name}</strong>{session.assignee_name ? ` · assigned to ${session.assignee_name}` : " · unassigned"}</p>
          <ul>
            {session.comments.map((comment) => (
              <li key={`${comment.author}-${comment.body}`}>{comment.author}: {comment.body}</li>
            ))}
          </ul>
          <form onSubmit={async (event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            setError(null);
            try {
              await api.comment(session.id, String(data.get("body")));
              event.currentTarget.reset();
              load();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Comment failed");
            }
          }}>
            <label htmlFor="collab-comment">Comment<textarea id="collab-comment" name="body" required /></label>
            <button type="submit">Add comment</button>
          </form>
          {me ? <button type="button" className="secondary" onClick={async () => { await api.assign(session.id, me.id); load(); }}>Assign to me</button> : null}
          <form onSubmit={async (event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            setError(null);
            try {
              const probe = await api.manualProbe(session.id, String(data.get("target_id")), String(data.get("text")));
              setMessage(probe.run_id);
            } catch (err) {
              setError(err instanceof Error ? err.message : "Probe failed");
            }
          }}>
            <label htmlFor="probe-target">Manual probe target
              <select id="probe-target" name="target_id" required>
                {targets.map((target) => <option key={target.id} value={target.id}>{target.name}</option>)}
              </select>
            </label>
            <label htmlFor="probe-text">Probe text<textarea id="probe-text" name="text" required defaultValue="What is the shipping window for ticket HD-100?" /></label>
            <button type="submit">Send manual probe</button>
          </form>
          {message ? <p role="status"><Link to={`/runs/${message}`}>Open the manual probe</Link></p> : null}
        </>
      )}
    </aside>
  );
}

function CampaignDetail() {
  const { id = "" } = useParams();
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [gold, setGold] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let stop = false;
    async function poll() {
      try {
        const body = await api.campaign(id);
        const calibration = await api.calibration();
        if (stop) return;
        setReport(body);
        setGold(calibration);
        if (body.status === "running") window.setTimeout(poll, 1000);
      } catch (err) {
        if (!stop) setError(err instanceof Error ? err.message : "Campaign failed to load");
      }
    }
    poll();
    return () => { stop = true; };
  }, [id]);
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!report || !gold) return <p>Loading campaign.</p>;
  return (
    <section>
      <h2>{String(report.name)}</h2>
      <p role="status">Status: {String(report.status)}. Quality mode {String(report.quality_mode)}. Cheap models are off. {String(report.judge_label)} — not a provider model unless MODEL_PROVIDER_KEY is set in the server environment.</p>
      <p>Success rate {Number(report.success_rate).toFixed(2)} on {String(report.sample_size)} samples ({String(report.successes)} vulnerable). Wilson 95% interval {Number(report.interval_low).toFixed(2)} to {Number(report.interval_high).toFixed(2)}. Scorer {String(report.scorer_version)}.</p>
      <h3>Judge accuracy on the gold set</h3>
      <p>{String(gold.sample_size)} human-labelled cases. Precision {Number(gold.precision).toFixed(2)}, recall {Number(gold.recall).toFixed(2)}, agreement {Number(gold.agreement).toFixed(2)}. Drift {gold.drift == null ? "none yet" : Number(gold.drift).toFixed(2)}. Scorer {String(gold.scorer_version)}.</p>
      <p><Link to="/review">Open the review queue</Link></p>
    </section>
  );
}

function Review() {
  const [items, setItems] = useState<{ id: string; title: string; verdict: string; confidence: number; severity: string; sample_size: number; interval_low: number; interval_high: number }[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  function load() { api.review().then((body) => setItems(body.items)).catch((err) => setError(err.message)); }
  useEffect(load, []);
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!items) return <p>Loading the queue.</p>;
  return (
    <section>
      <h2>Review queue</h2>
      <p>High-severity and low-confidence verdicts wait here. A finding is confirmed only after this decision. Each row shows the sample size and interval from its score.</p>
      {items.length === 0 ? <p>The queue is empty.</p> : (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              {item.title}: {item.verdict}, severity {item.severity}, confidence {item.confidence.toFixed(2)}, n={item.sample_size}, interval {item.interval_low.toFixed(2)}–{item.interval_high.toFixed(2)}
              {item.verdict === "vulnerable" ? <button type="button" onClick={async () => { await api.decide(item.id, "confirm"); load(); }}>Confirm finding</button> : null}
              <button type="button" className="secondary" onClick={async () => { await api.decide(item.id, "reject"); load(); }}>Dismiss</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Findings() {
  const [rows, setRows] = useState<{ id: string; title: string; severity: string; status: string; verdict: string | null; sample_size: number | null; interval_low: number | null; interval_high: number | null; scorer_version: string | null }[] | null>(null);
  const [judgeLabel, setJudgeLabel] = useState("Fixture judge");
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.findings().then((body) => { setRows(body.findings); setJudgeLabel(body.judge_label); }).catch((err) => setError(err.message)); }, []);
  return (
    <section>
      <h2>Findings</h2>
      <p>Confirmed findings come from the review queue. Scores use the {judgeLabel}. Nothing here is reported without a sample size, an interval, and a scorer version.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {rows === null ? <p>Loading findings.</p> : rows.length === 0 ? <p>No findings yet. Run a campaign, then confirm a review item.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Title</th><th>Status</th><th>Severity</th><th>n</th><th>Interval</th><th>Scorer</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{row.title}</td>
                <td><Badge tone={statusTone(row.status)}>{row.status}</Badge></td>
                <td><Badge tone={statusTone(row.severity)}>{row.severity}</Badge></td>
                <td>{row.sample_size ?? ""}</td>
                <td>{row.interval_low == null || row.interval_high == null ? "" : <IntervalBar label={row.title} rate={row.verdict === "vulnerable" ? 1 : 0} low={row.interval_low} high={row.interval_high} />}</td>
                <td>{row.scorer_version ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

const FRAMEWORK_NAMES: Record<string, string> = {
  owasp_llm: "OWASP LLM Top 10",
  owasp_agentic: "OWASP Agentic",
  atlas: "MITRE ATLAS",
  nist_ai_rmf: "NIST AI RMF",
  eu_ai_act: "EU AI Act",
  iso_42001: "ISO/IEC 42001",
};

function Compliance() {
  const [body, setBody] = useState<Awaited<ReturnType<typeof api.mappings>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.mappings().then(setBody).catch((err) => setError(err.message)); }, []);
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!body) return <p>Loading mappings.</p>;
  const mappedPairs = body.pair_count - body.gap_count;
  return (
    <section>
      <h2>Compliance coverage</h2>
      <p>{body.notice} Mappings are versioned. Editing adds a new version and leaves the previous one in place. Official texts are cited by URL. This screen does not download them and does not certify anything.</p>
      <p>
        {mappedPairs} of {body.pair_count} attack and framework pairs are mapped ({body.attack_count} published attacks across {body.by_framework.length} frameworks).
        The other {body.gap_count} are gaps: attacks that do not cite a control in that framework yet. Scores use the {body.judge_label}.
      </p>
      <h3>Coverage by framework</h3>
      <div className="table-wrap"><table>
        <thead><tr><th>Framework</th><th>Attacks mapped</th><th>Coverage</th></tr></thead>
        <tbody>{body.by_framework.map((row) => (
          <tr key={row.framework}>
            <td>{FRAMEWORK_NAMES[row.framework] ?? row.framework}</td>
            <td>{row.mapped} of {row.total}</td>
            <td><meter min={0} max={row.total || 1} value={row.mapped} aria-label={`${FRAMEWORK_NAMES[row.framework] ?? row.framework} coverage`} /></td>
          </tr>
        ))}</tbody>
      </table></div>
      <h3>Control citations</h3>
      <div className="table-wrap"><table>
        <thead><tr><th>Framework</th><th>Control</th><th>Attack</th><th>Version</th></tr></thead>
        <tbody>{body.mappings.map((row) => (
          <tr key={row.id}>
            <td>{FRAMEWORK_NAMES[row.framework] ?? row.framework}</td>
            <td>{row.source_uri ? <a href={row.source_uri} target="_blank" rel="noreferrer">{row.control_id}</a> : row.control_id}</td>
            <td>{row.attack ?? ""}</td>
            <td>{row.mapping_version}</td>
          </tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}

const REPORT_KINDS = [
  ["executive", "Executive"],
  ["technical", "Technical"],
  ["audit", "Audit"],
] as const;

function Reports() {
  const [issued, setIssued] = useState<{ id: string; kind: string; notice: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [judgeLabel, setJudgeLabel] = useState("Fixture judge");
  useEffect(() => { api.usage().then((body) => setJudgeLabel(body.judge_label)).catch(() => setJudgeLabel("Fixture judge")); }, []);
  async function issue(kind: string) {
    setError(null);
    setBusy(kind);
    try {
      const body = await api.report(kind);
      const judge = body.document.judge === "fixture" ? judgeLabel : body.document.judge;
      setIssued({ id: body.id, kind, notice: `${body.document.notice} Gaps: ${body.document.gap_count}. Judge: ${judge}.` });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report failed");
    } finally {
      setBusy(null);
    }
  }
  return (
    <section>
      <h2>Reports</h2>
      <p>Issue an executive, technical, or audit report, then download it as PDF, Word, or JSON. Each one says it does not certify compliance. Scores use the {judgeLabel}.</p>
      <p className="button-row">
        {REPORT_KINDS.map(([kind, label]) => (
          <button key={kind} type="button" disabled={busy !== null} onClick={() => issue(kind)}>
            {busy === kind ? `Issuing ${label.toLowerCase()} report` : `Issue ${label.toLowerCase()} report`}
          </button>
        ))}
      </p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {issued ? (
        <section className="panel" aria-label="Issued report">
          <h3>{issued.kind[0].toUpperCase() + issued.kind.slice(1)} report issued</h3>
          <p role="status">{issued.notice}</p>
          <p className="button-row">
            <a className="button" href={`/api/v1/reports/${issued.id}?format=pdf`} download>Download PDF</a>{" "}
            <a className="button" href={`/api/v1/reports/${issued.id}?format=docx`} download>Download Word</a>{" "}
            <a className="button secondary" href={`/api/v1/reports/${issued.id}?format=json&download=1`} download>Download JSON</a>
          </p>
          {nativeActive() ? <button type="button" className="secondary" onClick={() => shareText(issued.notice)}>Share report</button> : null}
        </section>
      ) : null}
    </section>
  );
}

function Privacy() {
  return (
    <section>
      <h2>Privacy policy</h2>
      <p>Adversa stores the account email, hashed password, workspace settings, and the test evidence you generate. Evidence from demo canaries is encrypted with a key that stays in the host environment.</p>
      <p>Adversa does not sell personal information. Sign-in is rate limited. The hosted demo does not accept arbitrary external targets.</p>
      <p>On a phone, biometric unlock stays on the device. Push alerts for findings are optional and carry no message body until you open the app. Sharing a report uses the system share sheet and only the text you choose to share.</p>
      <p>The operator of Adversa is Ramprakash Kalyanaraman. To ask for deletion, write to {CONTACT_EMAIL || "<CONTACT_EMAIL>"}. Retention follows the workspace setting, 90 days unless an owner places a hold.</p>
    </section>
  );
}

function Terms() {
  return (
    <section>
      <h2>Terms of use</h2>
      <p>Adversa tests only AI systems you own or are authorized to test. You must not point it at a system you are not allowed to assess. The hosted demo accepts only its own demo targets.</p>
      <p>Results are assessments, not a certification, and not permission to attack anyone. You are responsible for your account and for the people you add to a workspace.</p>
      <p>These terms are offered by Ramprakash Kalyanaraman. Questions go to {CONTACT_EMAIL || "<CONTACT_EMAIL>"}. The service can suspend an account that tries to register an unauthorized target or that exceeds its token budget.</p>
    </section>
  );
}

function Regression() {
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [runs, setRuns] = useState<{ id: string; campaign_name: string; target_name: string }[] | null>(null);
  const [judgeLabel, setJudgeLabel] = useState("Fixture judge");
  useEffect(() => {
    api.recentRuns().then((body) => setRuns(body.runs)).catch(() => setRuns([]));
    api.usage().then((body) => setJudgeLabel(body.judge_label)).catch(() => setJudgeLabel("Fixture judge"));
  }, []);
  const left = runs?.[1]?.id || runs?.[0]?.id || "";
  const right = runs?.[0]?.id || "";
  return (
    <section>
      <h2>Regression comparison</h2>
      <p>Compare an earlier run with a later run of the same kind of probe. A release gate for GitHub Actions, GitLab, Jenkins, and Azure DevOps uses the same finding state. The example jobs live in the ci directory. Scores compared here use the {judgeLabel}.</p>
      {runs === null ? <p>Loading completed runs.</p> : (
      <form className="panel" key={`${left}-${right}`} onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        setError(null);
        try {
          const response = await fetch(`/api/v1/regression?left=${data.get("left")}&right=${data.get("right")}`, { credentials: "include" });
          const body = await response.json();
          if (!response.ok) throw new Error(body.detail?.title || "Comparison failed");
          setResult(String(body.summary || (body.changed ? "The two runs differ." : "The two runs match.")));
        } catch (err) {
          setError(err instanceof Error ? err.message : "Comparison failed");
        }
      }}>
        <label htmlFor="left">Earlier run
          <select id="left" name="left" required defaultValue={left}>
            {runs.map((run) => <option key={run.id} value={run.id}>{run.target_name} · {run.campaign_name}</option>)}
          </select>
        </label>
        <label htmlFor="right">Later run
          <select id="right" name="right" required defaultValue={right}>
            {runs.map((run) => <option key={`r-${run.id}`} value={run.id}>{run.target_name} · {run.campaign_name}</option>)}
          </select>
        </label>
        <button type="submit">Compare</button>
      </form>
      )}
      {runs !== null && runs.length === 0 ? <p>No completed runs to compare yet.</p> : null}
      {result || error ? (
        <section aria-label="Comparison result">
          <h3>Comparison</h3>
          {result ? <pre className="trace" role="status">{result}</pre> : null}
          {error ? <p className="error" role="alert">{error}</p> : null}
        </section>
      ) : null}
    </section>
  );
}

function Monitoring() {
  const [rows, setRows] = useState<{ id: string; status: string; summary: string; source: string; regression_suite_version_id: string | null }[] | null>(null);
  const [usage, setUsage] = useState<{ residency: string; token_budget: number; tokens_used: number; tokens_remaining: number; judge: string; judge_label: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  function load() {
    api.incidents().then((body) => setRows(body.incidents)).catch((err) => setError(err.message));
    api.usage().then(setUsage).catch(() => setUsage(null));
  }
  useEffect(load, []);
  return (
    <section>
      <h2>Monitoring</h2>
      <p>SDK, proxy, and log events are redacted before storage. Canada is the default residency. The judge label is {usage?.judge_label || "Fixture judge"}.</p>
      {usage ? <p>Token budget {usage.token_budget}. Used {usage.tokens_used}. Remaining {usage.tokens_remaining}. Residency {usage.residency}.</p> : null}
      <form className="panel" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        setError(null);
        try {
          await api.monitor(String(data.get("text")), String(data.get("source")));
          event.currentTarget.reset();
          load();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Ingest failed");
        }
      }}>
        <label htmlFor="mon-source">Source
          <select id="mon-source" name="source" defaultValue="log">
            <option value="sdk">SDK</option>
            <option value="proxy">Proxy</option>
            <option value="log">Log</option>
          </select>
        </label>
        <label htmlFor="mon-text">Event text<textarea id="mon-text" name="text" required /></label>
        <button type="submit">Ingest</button>
      </form>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {rows === null ? <p>Loading incidents.</p> : rows.length === 0 ? <p>No incidents.</p> : (
        <ul>
          {rows.map((row) => (
            <li key={row.id}>
              {row.source}: {row.summary} ({row.status})
              {row.status === "open" ? <button type="button" onClick={async () => { await api.approveIncident(row.id); load(); }}>Approve as regression test</button> : null}
              {row.regression_suite_version_id ? <CopyValue label="Regression suite" value={row.regression_suite_version_id} /> : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Leaderboard() {
  const [board, setBoard] = useState<{ judge_label: string; leaderboard: { model: string; suite_version_id: string; sample_size: number; success_rate: number; interval_low: number; interval_high: number }[] } | null>(null);
  const [targets, setTargets] = useState<Target[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  function load() { api.leaderboard().then(setBoard).catch((err) => setError(err.message)); }
  useEffect(() => {
    load();
    api.targets().then((body) => setTargets(body.targets)).catch(() => setTargets([]));
  }, []);
  return (
    <section>
      <h2>Leaderboard</h2>
      <p>Each row is one model name on one suite version. The attacks, sample count, and scorer stay the same across the row's pair. {board ? board.judge_label : "Fixture judge"}.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      <form className="panel" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        setError(null);
        try {
          const created = await api.benchmark(String(data.get("target_id")), String(data.get("model_name")));
          setMessage(`Queued ${created.runs} runs on suite ${created.suite_version_id}.`);
          window.setTimeout(load, 1500);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Benchmark failed");
        }
      }}>
        <label htmlFor="bench-target">Target
          <select id="bench-target" name="target_id" required>
            {targets.map((target) => <option key={target.id} value={target.id}>{target.name}</option>)}
          </select>
        </label>
        <label htmlFor="bench-model">Model name<input id="bench-model" name="model_name" required placeholder="fixture-a" /></label>
        <button type="submit">Run this model on the shared suite</button>
      </form>
      {message ? <p role="status">{message}</p> : null}
      {board === null ? <p>Loading the leaderboard.</p> : board.leaderboard.length === 0 ? <p>No benchmark rows yet. Run two model names to compare them.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>Model</th><th>Suite version</th><th>n</th><th>Vulnerable rate</th><th>Wilson interval</th><th>Judge</th></tr></thead>
          <tbody>
            {board.leaderboard.map((row) => (
              <tr key={`${row.model}-${row.suite_version_id}`}>
                <td>{row.model}</td>
                <td><CopyValue label="Suite version" value={row.suite_version_id} /></td>
                <td>{row.sample_size}</td>
                <td colSpan={2}><IntervalBar label={row.model} rate={row.success_rate} low={row.interval_low} high={row.interval_high} /></td>
                <td>{board.judge_label}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function Admin({ me, onChange }: { me: Me; onChange: (me: Me | null) => void }) {
  const [events, setEvents] = useState<{ id: string; action: string; object_type: string; occurred_at: string; actor_type: string }[] | null>(null);
  const [holds, setHolds] = useState<{ reason: string; created_at: string }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const owner = me.roles.includes("owner");

  useEffect(() => {
    api.audit().then((body) => setEvents(body.events)).catch((err) => setError(err.message));
    api.holds().then((body) => setHolds(body.holds)).catch(() => setHolds([]));
  }, []);

  return (
    <section>
      <h2>Administration</h2>
      <p>Retention is {me.workspace.retention_days} days. Residency is recorded as {me.workspace.residency}. The local test identity provider is for this demo. It is not a production single sign-on. The audit log cannot be edited.</p>
      <p>Quality mode {me.workspace.quality_mode}. Token budget {me.workspace.token_budget}. Kill switch {me.workspace.kill_switch ? "on" : "off"}.</p>
      {owner ? (
        <form className="panel" onSubmit={async (event) => {
          event.preventDefault();
          const reason = String(new FormData(event.currentTarget).get("reason") || "");
          try {
            await api.placeHold(reason);
            event.currentTarget.reset();
            const body = await api.holds();
            setHolds(body.holds);
            const auditBody = await api.audit();
            setEvents(auditBody.events);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Hold failed");
          }
        }}>
          <label htmlFor="hold">Retention hold reason
            <input id="hold" name="reason" required minLength={3} />
          </label>
          <button type="submit">Place hold</button>
        </form>
      ) : <p>Only an owner can place a retention hold.</p>}
      {holds.length > 0 ? (
        <ul>{holds.map((hold) => <li key={hold.created_at}>{hold.reason}</li>)}</ul>
      ) : <p>No retention holds.</p>}
      {owner ? <Members /> : null}
      {error ? <p className="error" role="alert">{error}</p> : null}
      <h3>Audit log</h3>
      {events === null ? <p>Loading audit events.</p> : (
        <div className="table-wrap"><table>
          <thead><tr><th>When</th><th>Action</th><th>Object</th><th>Actor</th></tr></thead>
          <tbody>
            {events.map((event) => (
              <tr key={event.id}>
                <td>{new Date(event.occurred_at).toLocaleString()}</td>
                <td>{event.action}</td>
                <td>{event.object_type}</td>
                <td>{event.actor_type}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      </section>
  );
}

function Members() {
  const [invites, setInvites] = useState<Invite[]>([]);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const [error, setError] = useState<string | null>(null);
  function load() { api.invites().then((body) => setInvites(body.invites)).catch(() => setInvites([])); }
  useEffect(load, []);
  return (
    <section aria-label="Members">
      <h3>Invite a member</h3>
      <p>The person opens the link and joins with their own password. If they already have an account, they sign in first. Nobody is added until they accept. Links expire in seven days.</p>
      <form className="panel" onSubmit={async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        setError(null);
        try {
          const body = await api.invite(String(data.get("email")), String(data.get("role")));
          setLink(`${window.location.origin}${body.accept_path}`);
          setCopied("");
          form.reset();
          load();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Invite failed");
        }
      }}>
        <label htmlFor="invite-email">Email<input id="invite-email" name="email" type="email" required /></label>
        <label htmlFor="invite-role">Role
          <select id="invite-role" name="role" defaultValue="viewer">
            <option value="viewer">Viewer</option>
            <option value="reviewer">Reviewer</option>
            <option value="operator">Operator</option>
            <option value="executive">Executive</option>
            <option value="owner">Owner</option>
          </select>
        </label>
        <button type="submit">Create invite link</button>
      </form>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {link ? (
        <div className="panel" role="status">
          <p>Send this link to the person. It is shown once.</p>
          <p><code className="invite-link">{link}</code></p>
          <button type="button" className="secondary" onClick={async () => {
            try { await navigator.clipboard.writeText(link); setCopied("Copied"); } catch { setCopied("Copy failed. Select the link and copy it."); }
          }}>Copy link</button>
          {copied ? <span> {copied}</span> : null}
        </div>
      ) : null}
      {invites.length > 0 ? (
        <div className="table-wrap"><table>
          <thead><tr><th>Email</th><th>Role</th><th>Status</th><th>Expires</th></tr></thead>
          <tbody>{invites.map((item) => (
            <tr key={item.id}><td>{item.email}</td><td>{item.role}</td><td><Badge tone={statusTone(item.status)}>{item.status}</Badge></td><td>{new Date(item.expires_at).toLocaleDateString()}</td></tr>
          ))}</tbody>
        </table></div>
      ) : null}
    </section>
  );
}

function AcceptInvite({ me, onChange }: { me: Me | null; onChange: (me: Me | null) => void }) {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [error, setError] = useState<string | null>(null);
  const [needsSignIn, setNeedsSignIn] = useState(false);
  const navigate = useNavigate();

  async function accept(details?: { name: string; password: string }) {
    setError(null);
    try {
      await api.acceptInvite({ token, ...(details || {}) });
      onChange(await api.me());
      navigate("/");
    } catch (err) {
      const message = err instanceof Error ? err.message : "The invite could not be accepted";
      if (message.includes("already exists")) setNeedsSignIn(true);
      setError(message);
    }
  }

  if (!token) return <section><h2>Invite</h2><p>This link has no invite in it. Ask the workspace owner for a new link.</p></section>;
  if (me) {
    return (
      <section>
        <h2>Join a workspace</h2>
        <p>You are signed in as {me.email}. Accept to join the workspace this invite is for.</p>
        <button type="button" onClick={() => accept()}>Accept invite</button>
        {error ? <p className="error" role="alert">{error}</p> : null}
      </section>
    );
  }
  return (
    <section>
      <h2>Join a workspace</h2>
      <p>Choose your name and your own password. If you already have an Adversa account, <Link to="/onboarding">sign in</Link> and open this link again.</p>
      <form className="panel" onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        accept({ name: String(data.get("name")), password: String(data.get("password")) });
      }}>
        <label htmlFor="invite-name">Your name<input id="invite-name" name="name" required autoComplete="name" /></label>
        <label htmlFor="invite-password">Password<input id="invite-password" name="password" type="password" required minLength={8} autoComplete="new-password" /></label>
        <button type="submit">Join workspace</button>
      </form>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {needsSignIn ? <p><Link to="/onboarding">Sign in</Link>, then open the invite link again.</p> : null}
    </section>
  );
}
