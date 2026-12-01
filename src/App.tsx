import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Copy,
  ExternalLink,
  GitBranch,
  Mail,
  RefreshCw,
  Search,
  Terminal,
} from "lucide-react";

interface ActionItem {
  id: string;
  type: "outreach" | "apply";
  portal: string;
  title: string;
  company: string;
  location?: string;
  email?: string | null;
  url: string;
  pitch?: string;
  done?: boolean;
}

interface PostItem {
  day: number;
  topic: string;
  status: string;
  url?: string;
  content: string;
}

interface AppliedJob {
  portal: string;
  title: string;
  company: string;
  location?: string;
  url: string;
  status: string;
  date?: string;
}

interface DashboardState {
  applied_jobs: AppliedJob[];
  action_queue: ActionItem[];
  posts_queue: PostItem[];
  updated_at: string;
}

const FALLBACK_URLS: Record<string, string> = {
  open_naukri: "https://www.naukri.com/mnjuser/profile",
  open_linkedin_posts:
    "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22",
  open_linkedin_settings: "https://www.linkedin.com/jobs/application-settings/",
};

const STORAGE_KEY_DONE = "job_dashboard_done_ids_v1";

export default function App() {
  const [state, setState] = useState<DashboardState>({
    applied_jobs: [],
    action_queue: [],
    posts_queue: [],
    updated_at: "Loading...",
  });
  const [isLocalBackend, setIsLocalBackend] = useState(false);
  const [queueFilter, setQueueFilter] = useState<"all" | "outreach" | "apply">("all");
  const [toast, setToast] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2400);
  };

  const loadState = async () => {
    try {
      const res = await fetch("/api/state");
      if (!res.ok) throw new Error("Local API unavailable");
      const data: DashboardState = await res.json();
      setIsLocalBackend(true);
      setState(data);
    } catch {
      setIsLocalBackend(false);
      const [appliedRes, queueRes, postsRes] = await Promise.all([
        fetch("./data/applied_jobs.json"),
        fetch("./data/action_queue.json"),
        fetch("./data/posts_queue.json"),
      ]);
      const applied_jobs: AppliedJob[] = await appliedRes.json();
      const rawQueue: ActionItem[] = await queueRes.json();
      const posts_queue: PostItem[] = await postsRes.json();

      const savedDone: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_DONE) || "[]");
      const action_queue = rawQueue.map((item) => ({
        ...item,
        done: item.done || savedDone.includes(item.id),
      }));

      setState({
        applied_jobs,
        action_queue,
        posts_queue,
        updated_at: "GitHub Pages (Static + LocalStorage)",
      });
    }
  };

  useEffect(() => {
    loadState();
  }, []);

  const copyText = async (text: string) => {
    await navigator.clipboard.writeText(text);
    notify("Copied to clipboard!");
  };

  const runCmd = async (command: string) => {
    if (isLocalBackend) {
      const res = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command }),
      });
      const data = await res.json();
      notify(data.ok ? `Launched: ${command}` : `Error: ${data.error}`);
      return;
    }

    if (FALLBACK_URLS[command]) {
      window.open(FALLBACK_URLS[command], "_blank", "noopener,noreferrer");
      return;
    }

    if (command === "git_sync") {
      notify("Run start_dashboard.bat locally to use CMD Git Sync.");
    }
  };

  const toggleItem = async (id: string) => {
    if (isLocalBackend) {
      await fetch("/api/queue/toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      loadState();
      return;
    }

    const savedDone: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_DONE) || "[]");
    const nextDone = savedDone.includes(id)
      ? savedDone.filter((x) => x !== id)
      : [...savedDone, id];
    localStorage.setItem(STORAGE_KEY_DONE, JSON.stringify(nextDone));
    setState((prev) => ({
      ...prev,
      action_queue: prev.action_queue.map((item) =>
        item.id === id ? { ...item, done: !item.done } : item
      ),
    }));
  };

  const pendingCount = state.action_queue.filter((i) => !i.done).length;
  const publishedPosts = state.posts_queue.filter((p) => p.status === "published").length;
  const filteredQueue = state.action_queue.filter(
    (item) => queueFilter === "all" || item.type === queueFilter
  );

  return (
    <div className="container">
      <header>
        <div>
          <h1>One-Click Daily Action Dashboard</h1>
          <div className="sub">
            Abhishek Anand &bull; React.js / Next.js / TypeScript &bull; Immediate Joiner (0 Days Notice)
          </div>
        </div>
        <div className="sub">
          {isLocalBackend ? `Local Mode • Synced: ${state.updated_at}` : state.updated_at}
        </div>
      </header>

      <div className="stats">
        <div className="stat">
          <div className="stat-val">{state.applied_jobs.length}</div>
          <div className="stat-lbl">Jobs Applied</div>
        </div>
        <div className="stat">
          <div className="stat-val">{pendingCount}</div>
          <div className="stat-lbl">Pending Manual Actions</div>
        </div>
        <div className="stat">
          <div className="stat-val">
            {publishedPosts} / {state.posts_queue.length}
          </div>
          <div className="stat-lbl">Posts Published / 7</div>
        </div>
      </div>

      <div className="toolbar">
        <button className="btn-primary" onClick={() => runCmd("open_naukri")}>
          <RefreshCw size={15} /> 1-Click Naukri Profile Bump
        </button>
        <button className="btn-primary" onClick={() => runCmd("open_linkedin_posts")}>
          <Search size={15} /> Search LinkedIn Hiring Posts
        </button>
        <button className="btn-ghost" onClick={() => runCmd("open_linkedin_settings")}>
          <Terminal size={15} /> LinkedIn Resume Settings
        </button>
        <button className="btn-purple" onClick={() => runCmd("git_sync")}>
          <GitBranch size={15} /> Sync &amp; Push to GitHub (CMD)
        </button>
      </div>

      <section>
        <div className="section-head">
          <h2>Manual Outreach &amp; Apply Queue (One-Click Actions)</h2>
          <div className="filters">
            {(["all", "outreach", "apply"] as const).map((f) => (
              <button
                key={f}
                className={`btn-ghost ${queueFilter === f ? "active" : ""}`}
                onClick={() => setQueueFilter(f)}
              >
                {f === "all" ? "All" : f === "outreach" ? "Direct Outreach" : "Manual Apply"}
              </button>
            ))}
          </div>
        </div>
        <div className="grid">
          {filteredQueue.length === 0 ? (
            <div className="sub">No items in this view.</div>
          ) : (
            filteredQueue.map((item) => (
              <div key={item.id} className={`card ${item.done ? "done" : ""}`}>
                <div>
                  <span className="badge">
                    {item.portal} &bull; {item.type.toUpperCase()}
                  </span>
                  <div className="card-title">{item.title}</div>
                  <div className="card-meta">
                    {item.company}
                    {item.location ? ` • ${item.location}` : ""}
                  </div>
                </div>
                {item.pitch && <div className="pitch-box">{item.pitch}</div>}
                <div className="actions">
                  <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
                    <ExternalLink size={14} /> Open &amp; {item.type === "outreach" ? "DM" : "Apply"}
                  </a>
                  {item.pitch && (
                    <button className="btn-ghost" onClick={() => copyText(item.pitch!)}>
                      <Copy size={14} /> Copy Pitch
                    </button>
                  )}
                  {item.email && (
                    <a
                      className="btn btn-amber"
                      href={`mailto:${item.email}?subject=${encodeURIComponent(
                        `Application for ${item.title} | Immediate Joiner (3.5+ Yrs React/Next.js)`
                      )}&body=${encodeURIComponent(item.pitch || "")}`}
                    >
                      <Mail size={14} /> Email
                    </a>
                  )}
                  <button className="btn-green" onClick={() => toggleItem(item.id)}>
                    <CheckCircle2 size={14} /> {item.done ? "Undo" : "Mark Done"}
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </section>

      <section>
        <h2>7-Day Niche LinkedIn Posts Queue</h2>
        <div className="grid">
          {state.posts_queue.map((p) => (
            <div key={p.day} className={`card ${p.status === "published" ? "done" : ""}`}>
              <div>
                <span className="badge">
                  Day {p.day} &bull; {p.status.toUpperCase()}
                </span>
                <div className="card-title">{p.topic}</div>
              </div>
              <div className="pitch-box">{p.content}</div>
              <div className="actions">
                {p.url && (
                  <a className="btn btn-primary" href={p.url} target="_blank" rel="noreferrer">
                    <ExternalLink size={14} /> View Post
                  </a>
                )}
                <button className="btn-ghost" onClick={() => copyText(p.content)}>
                  <Copy size={14} /> Copy Post
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2>Applied Jobs Tracker ({state.applied_jobs.length})</h2>
        <table>
          <thead>
            <tr>
              <th>Portal</th>
              <th>Role</th>
              <th>Company</th>
              <th>Location</th>
              <th>Status</th>
              <th>Date</th>
              <th>Link</th>
            </tr>
          </thead>
          <tbody>
            {state.applied_jobs.map((j, idx) => (
              <tr key={`${j.url}-${idx}`}>
                <td>{j.portal}</td>
                <td>{j.title}</td>
                <td>{j.company}</td>
                <td>{j.location || "-"}</td>
                <td>{j.status}</td>
                <td>{j.date || "-"}</td>
                <td>
                  <a href={j.url} target="_blank" rel="noreferrer">
                    Open
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
