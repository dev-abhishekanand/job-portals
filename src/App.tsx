import { useEffect, useState } from "react";
import {
  Archive,
  CheckCircle2,
  Clock,
  Copy,
  ExternalLink,
  GitBranch,
  Inbox,
  Mail,
  RefreshCw,
  RotateCcw,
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
  completed_at?: string;
  follow_up_due?: string;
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
  followup_queue: ActionItem[];
  posts_queue: PostItem[];
  updated_at: string;
}

const JOB_STATUSES = [
  "Submitted",
  "HR Call",
  "Tech Round 1",
  "Tech Round 2",
  "Final Round",
  "Offer",
  "Rejected",
];

const DAILY_TASKS = [
  {
    id: "task-naukri-bump",
    time: "8:00 AM • Morning Peak",
    title: "Bump Naukri Profile & Apply (5–10 jobs)",
    desc: "Save headline on Naukri so you rank #1 in recruiter searches, then apply to 24h–7d React roles.",
  },
  {
    id: "task-instahyre-hirist",
    time: "8:30 AM • Morning Peak",
    title: "Run Instahyre & Hirist 1-Click Apply",
    desc: "Apply to fresh matching React.js / Next.js / Frontend roles (highest callback rate in India).",
  },
  {
    id: "task-linkedin-apply",
    time: "9:00 AM • Morning Peak",
    title: "LinkedIn Easy Apply (10–15/day max, Past Week)",
    desc: "Keep daily volume safe to avoid account restrictions; skip unverified custom questions.",
  },
  {
    id: "task-outreach",
    time: "2:00 PM • Midday Window",
    title: "Send 5–15 Direct Outreach DMs / Emails",
    desc: "Use the ≤200-char pitches below for Hiring Now / Immediate Joiner posts on LinkedIn.",
  },
  {
    id: "task-gmail-wellfound",
    time: "2:15 PM • Midday Window",
    title: "Review Gmail Job Section + Wellfound & Cutshort",
    desc: "Check 8AM/2PM/8PM Gmail-synced alerts, click Open & Apply, and paste tailored cover notes.",
  },
  {
    id: "task-post-sync",
    time: "8:00 PM • Evening Routine",
    title: "Publish Daily Niche Post & Sync to GitHub",
    desc: "Post today's React/Next.js insight on LinkedIn, review callbacks, and click Sync & Push to GitHub.",
  },
];

const FALLBACK_URLS: Record<string, string> = {
  open_naukri: "https://www.naukri.com/mnjuser/profile",
  open_linkedin_posts:
    "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22",
  open_linkedin_settings: "https://www.linkedin.com/jobs/application-settings/",
};

const STORAGE_KEY_FOLLOWUPS = "job_dashboard_followups_v1";
const STORAGE_KEY_CLOSED = "job_dashboard_closed_ids_v1";
const STORAGE_KEY_ROUTINE = "job_dashboard_routine_v1";
const STORAGE_KEY_STATUS = "job_dashboard_job_status_v1";

const isGmailItem = (item: ActionItem) =>
  item.portal.toLowerCase().includes("gmail") || item.id.startsWith("gmail-");

const addDays = (dateStr: string, days: number) => {
  const d = new Date(dateStr);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};

const buildFollowUpPitch = (item: ActionItem) => {
  const firstName = item.company.includes("—")
    ? item.company.split("—")[1].trim().split(" ")[0]
    : "there";
  return `Hi ${firstName}, following up on my application for ${item.title}. I have 3.5+ yrs in React/Next.js/TypeScript and 0-day notice. Happy to share my resume again!`;
};

export default function App() {
  const [state, setState] = useState<DashboardState>({
    applied_jobs: [],
    action_queue: [],
    followup_queue: [],
    posts_queue: [],
    updated_at: "Loading...",
  });
  const [isLocalBackend, setIsLocalBackend] = useState(false);
  const [queueFilter, setQueueFilter] = useState<"all" | "outreach" | "apply" | "gmail">("all");
  const [jobSearch, setJobSearch] = useState("");
  const [portalFilter, setPortalFilter] = useState("All");
  const [toast, setToast] = useState<string | null>(null);
  const [routineDone, setRoutineDone] = useState<string[]>(() => {
    const today = new Date().toISOString().slice(0, 10);
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY_ROUTINE) || "{}");
    return saved.date === today ? saved.ids || [] : [];
  });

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
      try {
        const [appliedRes, queueRes, followRes, postsRes] = await Promise.all([
          fetch("./data/applied_jobs.json"),
          fetch("./data/action_queue.json"),
          fetch("./data/followup_queue.json"),
          fetch("./data/posts_queue.json"),
        ]);
        const rawApplied: AppliedJob[] = await appliedRes.json();
        const rawQueue: ActionItem[] = await queueRes.json();
        const rawFollowups: ActionItem[] = followRes.ok ? await followRes.json() : [];
        const posts_queue: PostItem[] = await postsRes.json();

        const localFollowups: ActionItem[] = JSON.parse(
          localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]"
        );
        const closedIds: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED) || "[]");
        const savedStatuses: Record<string, string> = JSON.parse(
          localStorage.getItem(STORAGE_KEY_STATUS) || "{}"
        );

        const movedIds = new Set([
          ...rawFollowups.map((f) => f.id),
          ...localFollowups.map((f) => f.id),
          ...closedIds,
        ]);

        const action_queue = rawQueue.filter((item) => !item.done && !movedIds.has(item.id));
        const mergedFollowups = [...rawFollowups];
        for (const lf of localFollowups) {
          if (!mergedFollowups.some((f) => f.id === lf.id)) mergedFollowups.push(lf);
        }
        const followup_queue = mergedFollowups.filter((f) => !closedIds.includes(f.id));
        const applied_jobs = rawApplied.map((job) => ({
          ...job,
          status: savedStatuses[`${job.url}::${job.title}`] || job.status,
        }));

        setState({
          applied_jobs,
          action_queue,
          followup_queue,
          posts_queue,
          updated_at: "GitHub Pages (Static + LocalStorage)",
        });
      } catch {
        setState((prev) => ({ ...prev, updated_at: "Offline / Data unavailable" }));
      }
    }
  };

  useEffect(() => {
    loadState();
  }, []);

  const toggleRoutine = (id: string) => {
    const today = new Date().toISOString().slice(0, 10);
    const next = routineDone.includes(id)
      ? routineDone.filter((x) => x !== id)
      : [...routineDone, id];
    setRoutineDone(next);
    localStorage.setItem(STORAGE_KEY_ROUTINE, JSON.stringify({ date: today, ids: next }));
  };

  const resetRoutine = () => {
    const today = new Date().toISOString().slice(0, 10);
    setRoutineDone([]);
    localStorage.setItem(STORAGE_KEY_ROUTINE, JSON.stringify({ date: today, ids: [] }));
    notify("Daily checklist reset for today!");
  };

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

    notify("Run start_dashboard.bat (or run_gmail_sync.bat) locally for CMD commands.");
  };

  const handleHiringPostsClick = () => {
    setQueueFilter("outreach");
    document.getElementById("outreach-section")?.scrollIntoView({ behavior: "smooth" });
    runCmd("open_linkedin_posts");
  };

  const markItemDone = async (id: string) => {
    if (isLocalBackend) {
      await fetch("/api/queue/toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      notify("Moved to Follow-Up Section (+3 days)");
      loadState();
      return;
    }

    const item = state.action_queue.find((i) => i.id === id);
    if (!item) return;
    const today = new Date().toISOString().slice(0, 10);
    const moved: ActionItem = {
      ...item,
      done: true,
      completed_at: today,
      follow_up_due: addDays(today, 3),
    };
    const localFollowups: ActionItem[] = JSON.parse(
      localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]"
    );
    localStorage.setItem(STORAGE_KEY_FOLLOWUPS, JSON.stringify([...localFollowups, moved]));

    setState((prev) => ({
      ...prev,
      action_queue: prev.action_queue.filter((i) => i.id !== id),
      followup_queue: [...prev.followup_queue, moved],
    }));
    notify("Moved to Follow-Up Section (+3 days)");
  };

  const closeFollowUp = async (id: string) => {
    if (isLocalBackend) {
      await fetch("/api/followup/close", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      notify("Follow-up archived!");
      loadState();
      return;
    }

    const closedIds: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED) || "[]");
    localStorage.setItem(STORAGE_KEY_CLOSED, JSON.stringify([...closedIds, id]));
    setState((prev) => ({
      ...prev,
      followup_queue: prev.followup_queue.filter((f) => f.id !== id),
    }));
    notify("Follow-up archived!");
  };

  const updateJobStatus = async (job: AppliedJob, status: string) => {
    if (isLocalBackend) {
      await fetch("/api/jobs/status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: job.url, title: job.title, status }),
      });
      loadState();
      notify(`Updated status → ${status}`);
      return;
    }

    const savedStatuses: Record<string, string> = JSON.parse(
      localStorage.getItem(STORAGE_KEY_STATUS) || "{}"
    );
    savedStatuses[`${job.url}::${job.title}`] = status;
    localStorage.setItem(STORAGE_KEY_STATUS, JSON.stringify(savedStatuses));
    setState((prev) => ({
      ...prev,
      applied_jobs: prev.applied_jobs.map((j) =>
        j.url === job.url && j.title === job.title ? { ...j, status } : j
      ),
    }));
    notify(`Updated status → ${status}`);
  };

  const todayStr = new Date().toISOString().slice(0, 10);
  const gmailItems = state.action_queue.filter(isGmailItem);
  const nonGmailItems = state.action_queue.filter((i) => !isGmailItem(i));
  const publishedPosts = state.posts_queue.filter((p) => p.status === "published").length;

  const filteredQueue = state.action_queue.filter((item) => {
    if (queueFilter === "gmail") return isGmailItem(item);
    if (queueFilter === "outreach") return item.type === "outreach";
    if (queueFilter === "apply") return item.type === "apply" && !isGmailItem(item);
    return !isGmailItem(item);
  });

  const portals = ["All", ...Array.from(new Set(state.applied_jobs.map((j) => j.portal)))];
  const filteredJobs = state.applied_jobs.filter((j) => {
    const matchesPortal = portalFilter === "All" || j.portal === portalFilter;
    const q = jobSearch.trim().toLowerCase();
    const matchesSearch =
      !q ||
      j.title.toLowerCase().includes(q) ||
      j.company.toLowerCase().includes(q) ||
      (j.location || "").toLowerCase().includes(q);
    return matchesPortal && matchesSearch;
  });

  const renderCard = (item: ActionItem) => {
    const pitchLen = item.pitch?.length || 0;
    const isOverLimit = item.type === "outreach" && pitchLen > 200;
    return (
      <div key={item.id} className="card">
        <div>
          <span className="badge">
            {item.portal} &bull; {item.type.toUpperCase()}
          </span>
          <div className="card-title">{item.title}</div>
          <div className="card-meta">
            {item.company}
            {item.location ? ` • ${item.location}` : ""}
          </div>
          <a className="card-link" href={item.url} target="_blank" rel="noreferrer">
            {item.url}
          </a>
        </div>
        {item.pitch && (
          <div>
            <div className="pitch-box">{item.pitch}</div>
            {item.type === "outreach" && (
              <div className={`char-count ${isOverLimit ? "over" : ""}`}>
                {pitchLen} / 200 chars (LinkedIn connection note limit)
              </div>
            )}
          </div>
        )}
        <div className="actions">
          <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
            <ExternalLink size={13} /> Open &amp; {item.type === "outreach" ? "DM" : "Apply"}
          </a>
          {item.pitch && (
            <button className="btn-ghost" onClick={() => copyText(item.pitch!)}>
              <Copy size={13} /> Copy Pitch
            </button>
          )}
          {item.email && (
            <a
              className="btn btn-amber"
              href={`mailto:${item.email}?subject=${encodeURIComponent(
                `Application for ${item.title} | Immediate Joiner (3.5+ Yrs React/Next.js)`
              )}&body=${encodeURIComponent(item.pitch || "")}`}
            >
              <Mail size={13} /> Email
            </a>
          )}
          <button className="btn-green" onClick={() => markItemDone(item.id)}>
            <CheckCircle2 size={13} /> Mark Done
          </button>
        </div>
      </div>
    );
  };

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
          <div className="stat-val">{gmailItems.length}</div>
          <div className="stat-lbl">Gmail Job Section Pending</div>
        </div>
        <div className="stat">
          <div className="stat-val">{state.action_queue.length}</div>
          <div className="stat-lbl">Total Pending Actions</div>
        </div>
        <div className="stat">
          <div className="stat-val">{state.followup_queue.length}</div>
          <div className="stat-lbl">Follow-Ups Tracked</div>
        </div>
        <div className="stat">
          <div className="stat-val">
            {routineDone.length} / {DAILY_TASKS.length}
          </div>
          <div className="stat-lbl">Today&apos;s Routine Done</div>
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
          <RefreshCw size={14} /> 1-Click Naukri Bump
        </button>
        <button className="btn-primary" onClick={handleHiringPostsClick}>
          <Search size={14} /> LinkedIn Hiring Posts
        </button>
        <button className="btn-amber" onClick={() => runCmd("gmail_sync")}>
          <Inbox size={14} /> Run Gmail Sync Now (CMD)
        </button>
        <button className="btn-ghost" onClick={() => runCmd("open_linkedin_settings")}>
          <Terminal size={14} /> LinkedIn Resume Settings
        </button>
        <button className="btn-purple" onClick={() => runCmd("git_sync")}>
          <GitBranch size={14} /> Sync &amp; Push to GitHub (CMD)
        </button>
      </div>

      <section>
        <div className="section-head">
          <h2>Day-to-Day Tasks (Daily Routine)</h2>
          <button className="btn-ghost" onClick={resetRoutine}>
            <RotateCcw size={13} /> Reset Today
          </button>
        </div>
        <div className="routine-list">
          {DAILY_TASKS.map((t) => {
            const checked = routineDone.includes(t.id);
            return (
              <label key={t.id} className={`routine-item ${checked ? "checked" : ""}`}>
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggleRoutine(t.id)}
                />
                <div>
                  <div className="routine-time">{t.time}</div>
                  <div className="card-title">{t.title}</div>
                  <div className="card-meta">{t.desc}</div>
                </div>
              </label>
            );
          })}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Follow-Up Section ({state.followup_queue.length})</h2>
          <div className="sub">Items marked Done move here automatically • Follow up after 3 days if no reply</div>
        </div>
        <div className="grid">
          {state.followup_queue.length === 0 ? (
            <div className="sub">No follow-ups queued yet—click Mark Done on any item to track it here.</div>
          ) : (
            state.followup_queue.map((item) => {
              const isDue = item.follow_up_due ? item.follow_up_due <= todayStr : false;
              const followPitch = buildFollowUpPitch(item);
              return (
                <div key={item.id} className="card">
                  <div>
                    <span className={`badge ${isDue ? "badge-due" : "badge-wait"}`}>
                      <Clock size={11} style={{ marginRight: 4, verticalAlign: "middle" }} />
                      {isDue ? "DUE FOR FOLLOW-UP" : `Follow-up: ${item.follow_up_due || "in 3 days"}`}
                    </span>
                    <div className="card-title">{item.title}</div>
                    <div className="card-meta">
                      {item.company} &bull; Sent: {item.completed_at || todayStr}
                    </div>
                    <a className="card-link" href={item.url} target="_blank" rel="noreferrer">
                      {item.url}
                    </a>
                  </div>
                  <div className="pitch-box">{followPitch}</div>
                  <div className="actions">
                    <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
                      <ExternalLink size={13} /> Open Profile / Job
                    </a>
                    <button className="btn-ghost" onClick={() => copyText(followPitch)}>
                      <Copy size={13} /> Copy Follow-Up
                    </button>
                    {item.email && (
                      <a
                        className="btn btn-amber"
                        href={`mailto:${item.email}?subject=${encodeURIComponent(
                          `Following up: ${item.title} | Abhishek Anand`
                        )}&body=${encodeURIComponent(followPitch)}`}
                      >
                        <Mail size={13} /> Follow-Up Email
                      </a>
                    )}
                    <button className="btn-green" onClick={() => closeFollowUp(item.id)}>
                      <Archive size={13} /> Replied / Archive
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Gmail Job Section ({gmailItems.length})</h2>
          <div className="sub">Auto-synced at 8:00 AM, 2:00 PM &amp; 8:00 PM from LinkedIn, Naukri &amp; Indeed alerts</div>
        </div>
        <div className="grid">
          {gmailItems.length === 0 ? (
            <div className="sub">No Gmail job alerts pending.</div>
          ) : (
            gmailItems.map(renderCard)
          )}
        </div>
      </section>

      <section id="outreach-section">
        <div className="section-head">
          <h2>Manual Outreach &amp; Portal Queue ({nonGmailItems.length})</h2>
          <div className="filters">
            {(["all", "outreach", "apply", "gmail"] as const).map((f) => (
              <button
                key={f}
                className={`btn-ghost ${queueFilter === f ? "active" : ""}`}
                onClick={() => setQueueFilter(f)}
              >
                {f === "all"
                  ? "Portals & Outreach"
                  : f === "outreach"
                  ? "Direct Outreach"
                  : f === "apply"
                  ? "Wellfound / Cutshort"
                  : "Gmail Alerts"}
              </button>
            ))}
          </div>
        </div>
        <div className="grid">
          {filteredQueue.length === 0 ? (
            <div className="sub">No pending items in this view.</div>
          ) : (
            filteredQueue.map(renderCard)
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
                {p.url && (
                  <a className="card-link" href={p.url} target="_blank" rel="noreferrer">
                    {p.url}
                  </a>
                )}
              </div>
              <div className="pitch-box">{p.content}</div>
              <div className="actions">
                {p.url && (
                  <a className="btn btn-primary" href={p.url} target="_blank" rel="noreferrer">
                    <ExternalLink size={13} /> View Post
                  </a>
                )}
                <button className="btn-ghost" onClick={() => copyText(p.content)}>
                  <Copy size={13} /> Copy Post
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Applied Jobs Tracker ({filteredJobs.length})</h2>
          <div className="filters">
            <input
              type="text"
              className="search-input"
              placeholder="Search role, company, location..."
              value={jobSearch}
              onChange={(e) => setJobSearch(e.target.value)}
            />
            {portals.map((p) => (
              <button
                key={p}
                className={`btn-ghost ${portalFilter === p ? "active" : ""}`}
                onClick={() => setPortalFilter(p)}
              >
                {p}
              </button>
            ))}
          </div>
        </div>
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
            {filteredJobs.map((j, idx) => (
              <tr key={`${j.url}-${idx}`}>
                <td>{j.portal}</td>
                <td>{j.title}</td>
                <td>{j.company}</td>
                <td>{j.location || "-"}</td>
                <td>
                  <select
                    className="status-select"
                    value={j.status}
                    onChange={(e) => updateJobStatus(j, e.target.value)}
                  >
                    {JOB_STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </td>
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
