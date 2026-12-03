import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { GitBranch, Inbox, RefreshCw, Search } from "lucide-react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Sidebar } from "./components/Sidebar";
import {
  DAILY_TASKS,
  FALLBACK_URLS,
  STORAGE_KEY_APPLIED,
  STORAGE_KEY_CLOSED,
  STORAGE_KEY_CLOSED_JOBS,
  STORAGE_KEY_FOLLOWUPS,
  STORAGE_KEY_PREP,
  STORAGE_KEY_ROUTINE,
  STORAGE_KEY_STATUS,
  STORAGE_KEY_TODOS,
} from "./data/constants";
import { ActionItem, AppliedJob, DashboardState, NavTab, PostItem } from "./types";
import {
  addDays,
  buildGmailComposeUrl,
  buildOutreachEmail,
  canonicalUrl,
  companyTitleKey,
  isGmailItem,
  LOCAL_API_BASE,
} from "./utils/jobHelpers";

// [React Concept — Code Splitting with React.lazy()]
// Each tab is dynamically imported so Vite splits it into its own JS chunk.
// Users only download a tab's code when they actually click that tab.
const OverviewTab = lazy(() => import("./components/OverviewTab"));
const QueuesTab = lazy(() => import("./components/QueuesTab"));
const FollowUpsTab = lazy(() => import("./components/FollowUpsTab"));
const AppliedRoiTab = lazy(() => import("./components/AppliedRoiTab"));
const PrepContentTab = lazy(() => import("./components/PrepContentTab"));

// [TypeScript Concept — Record<Keys, Type>]
// Guarantees at compile time that every NavTab union member has a title and subtitle.
const TAB_TITLES: Record<NavTab, { title: string; sub: string }> = {
  overview: {
    title: "Overview & Daily Execution",
    sub: "Quick Paste analyzer, manual Things to Do, and your 50/day Naukri + outreach routine",
  },
  queues: {
    title: "Job Queues & Outreach",
    sub: "Gmail Job Alerts, LinkedIn Direct Outreach, Startup Portals & Direct ATS links",
  },
  followups: {
    title: "Follow-Up Tracker",
    sub: "Only items due today (+3 days) appear by default",
  },
  applied: {
    title: "Applied Jobs & Channel ROI",
    sub: "Track HR calls, find SDE-2/EM referrers, and measure portal conversion",
  },
  prep: {
    title: "Content & Interview Prep",
    sub: "7-day niche LinkedIn posts and 3–4 YOE Indian Frontend prep checklist",
  },
};

/**
 * [React Concept — Reconciliation & Fiber Architecture in This App]
 * 1. When state updates (e.g., `setActiveTab` or `setState`), React creates a new Virtual DOM tree
 *    and runs its Reconciliation (diffing) algorithm in the Fiber tree:
 *    - Same element type (`<div>` -> `<div>`): React keeps the DOM node and only updates changed attributes/props.
 *    - Different component/type (`OverviewTab` -> `QueuesTab` on tab switch): React unmounts the old subtree
 *      (cleaning up its local state/effects) and mounts the new subtree.
 *    - Lists (`.map` in QueuesTab / AppliedRoiTab): Stable `key={item.id}` tells React which specific card was
 *      removed on "Mark Done" or "Not Accepting" so React removes only that 1 DOM node instead of re-rendering all cards.
 *
 * [Frontend Interview Revision Guide — Core JS & React Concepts]
 * 1. Event Loop: Call Stack executes synchronous code -> Microtask Queue (Promises, queueMicrotask)
 *    drains completely before the next Macrotask (setTimeout, setInterval, I/O) runs.
 * 2. Closures & Lexical Scope: Inner functions retain access to variables from their outer scope even after
 *    the outer function returns (used in every event handler like `() => markItemDone(item.id)`).
 * 3. `this`, call, apply, bind:
 *    - `fn.call(obj, a, b)` invokes immediately with explicit `this` and comma args.
 *    - `fn.apply(obj, [a, b])` invokes immediately with explicit `this` and an array of args.
 *    - `const bound = fn.bind(obj)` returns a new function with `this` permanently bound.
 * 4. Polyfills (Machine Coding):
 *    - `debounce(fn, delay)`: resets timer on every call; runs only after `delay` ms of silence (search inputs).
 *    - `throttle(fn, limit)`: executes at most once every `limit` ms (scroll/resize listeners).
 *    - `Promise.all(promises)`: resolves when all resolve (in order) or rejects immediately on first rejection.
 * 5. State & Performance:
 *    - TanStack Query (Server State: caching, staleTime, background refetch, deduping) vs Redux Toolkit (Client State).
 *    - Core Web Vitals: LCP (<2.5s, SSR/preload), INP (<200ms, useTransition/debounce), CLS (<0.1, fixed dimensions).
 */
export default function App() {
  // [TypeScript Concept — Generic useState<T>] enforces shape of state across all updates.
  const [state, setState] = useState<DashboardState>({
    applied_jobs: [],
    action_queue: [],
    followup_queue: [],
    closed_jobs: [],
    posts_queue: [],
    updated_at: "Loading...",
  });
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [queueFilter, setQueueFilter] = useState<"gmail" | "outreach" | "apply" | "closed">("gmail");
  const [isLocalBackend, setIsLocalBackend] = useState(false);
  const [scrapingPortal, setScrapingPortal] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // [React Concept — Lazy State Initializer `useState(() => ...)`]
  // Passing a function to useState ensures `localStorage.getItem` + `JSON.parse` (synchronous I/O)
  // runs ONLY once on initial mount, rather than on every re-render.
  const [routineDone, setRoutineDone] = useState<string[]>(() => {
    const today = new Date().toISOString().slice(0, 10);
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY_ROUTINE) || "{}");
    return saved.date === today ? saved.ids || [] : [];
  });
  const [todosDone, setTodosDone] = useState<string[]>(() =>
    JSON.parse(localStorage.getItem(STORAGE_KEY_TODOS) || "[]")
  );
  const [prepDone, setPrepDone] = useState<string[]>(() =>
    JSON.parse(localStorage.getItem(STORAGE_KEY_PREP) || "[]")
  );

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2400);
  };

  const loadState = async () => {
    try {
      const res = await fetch(`${LOCAL_API_BASE}/api/state`);
      if (!res.ok) throw new Error("Local API unavailable");
      const data: DashboardState = await res.json();
      setIsLocalBackend(true);
      setState(data);
    } catch {
      setIsLocalBackend(false);
      try {
        const [appliedRes, queueRes, followRes, closedRes, postsRes] = await Promise.all([
          fetch("./data/applied_jobs.json"),
          fetch("./data/action_queue.json"),
          fetch("./data/followup_queue.json"),
          fetch("./data/closed_jobs.json"),
          fetch("./data/posts_queue.json"),
        ]);
        const rawApplied: AppliedJob[] = await appliedRes.json();
        const rawQueue: ActionItem[] = await queueRes.json();
        const rawFollowups: ActionItem[] = followRes.ok ? await followRes.json() : [];
        const rawClosedJobs: ActionItem[] = closedRes.ok ? await closedRes.json() : [];
        const posts_queue: PostItem[] = await postsRes.json();

        const localFollowups: ActionItem[] = JSON.parse(localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]");
        const localApplied: AppliedJob[] = JSON.parse(localStorage.getItem(STORAGE_KEY_APPLIED) || "[]");
        const localClosedJobs: ActionItem[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED_JOBS) || "[]");
        const closedIds: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED) || "[]");
        const savedStatuses: Record<string, string> = JSON.parse(localStorage.getItem(STORAGE_KEY_STATUS) || "{}");

        const mergedApplied = [...rawApplied];
        for (const la of localApplied) {
          if (
            !mergedApplied.some(
              (a) =>
                (canonicalUrl(a.url) && canonicalUrl(a.url) === canonicalUrl(la.url) && !a.url.includes("instahyre")) ||
                companyTitleKey(a.company, a.title) === companyTitleKey(la.company, la.title)
            )
          ) {
            mergedApplied.push(la);
          }
        }

        const movedIds = new Set([
          ...rawFollowups.map((f) => f.id),
          ...localFollowups.map((f) => f.id),
          ...rawClosedJobs.map((c) => c.id),
          ...localClosedJobs.map((c) => c.id),
          ...closedIds,
        ]);
        const appliedUrls = new Set(
          mergedApplied.map((a) => canonicalUrl(a.url)).filter((u) => u && !u.includes("instahyre.com/candidate/opportunities"))
        );
        const appliedKeys = new Set(mergedApplied.map((a) => companyTitleKey(a.company, a.title)));

        const action_queue = rawQueue.filter((item) => {
          if (item.done || movedIds.has(item.id)) return false;
          if (appliedUrls.has(canonicalUrl(item.url))) return false;
          return !appliedKeys.has(companyTitleKey(item.company, item.title));
        });

        const mergedFollowups = [...rawFollowups];
        for (const lf of localFollowups) {
          if (!mergedFollowups.some((f) => f.id === lf.id || companyTitleKey(f.company, f.title) === companyTitleKey(lf.company, lf.title))) {
            mergedFollowups.push(lf);
          }
        }
        const mergedClosedJobs = [...rawClosedJobs];
        for (const lc of localClosedJobs) {
          if (!mergedClosedJobs.some((c) => c.id === lc.id)) mergedClosedJobs.push(lc);
        }

        setState({
          applied_jobs: mergedApplied.map((job) => ({
            ...job,
            status: savedStatuses[`${job.url}::${job.title}`] || job.status,
          })),
          action_queue,
          followup_queue: mergedFollowups.filter((f) => !closedIds.includes(f.id)),
          closed_jobs: mergedClosedJobs,
          posts_queue,
          updated_at: "GitHub Pages",
        });
      } catch {
        setState((prev) => ({ ...prev, updated_at: "Offline" }));
      }
    }
  };

  // [React Concept — useEffect with empty dependency array `[]`]
  // Runs once after the initial render commits to the DOM to fetch data from local server.py
  // or fall back to static GitHub Pages JSON files.
  useEffect(() => {
    loadState();
  }, []);

  const probeLocalBackend = async (): Promise<boolean> => {
    try {
      const res = await fetch("http://127.0.0.1:3847/api/state");
      if (res.ok) {
        const data: DashboardState = await res.json();
        setIsLocalBackend(true);
        setState(data);
        return true;
      }
    } catch {
      // not running yet
    }
    return false;
  };

  const ensureLocalBackend = async (): Promise<boolean> => {
    if (isLocalBackend || (await probeLocalBackend())) return true;
    notify("Launching local server (careeros://start)...");
    window.location.href = "careeros://start";
    for (let i = 0; i < 6; i++) {
      await new Promise((r) => setTimeout(r, 850));
      if (await probeLocalBackend()) {
        notify("Connected to Local Backend!");
        return true;
      }
    }
    notify("Run `careeros` in Win+R (or start_dashboard.bat) once to start local server.");
    return false;
  };

  const copyText = async (text: string) => {
    await navigator.clipboard.writeText(text);
    notify("Copied to clipboard!");
  };

  const runCmd = async (command: string) => {
    if (await ensureLocalBackend()) {
      const res = await fetch(`${LOCAL_API_BASE}/api/run`, {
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
    }
  };

  const toggleRoutine = (id: string) => {
    const today = new Date().toISOString().slice(0, 10);
    const next = routineDone.includes(id) ? routineDone.filter((x) => x !== id) : [...routineDone, id];
    setRoutineDone(next);
    localStorage.setItem(STORAGE_KEY_ROUTINE, JSON.stringify({ date: today, ids: next }));
  };

  const resetRoutine = () => {
    const today = new Date().toISOString().slice(0, 10);
    setRoutineDone([]);
    localStorage.setItem(STORAGE_KEY_ROUTINE, JSON.stringify({ date: today, ids: [] }));
    notify("Daily checklist reset!");
  };

  const toggleTodo = (id: string) => {
    const next = todosDone.includes(id) ? todosDone.filter((x) => x !== id) : [...todosDone, id];
    setTodosDone(next);
    localStorage.setItem(STORAGE_KEY_TODOS, JSON.stringify(next));
  };

  const togglePrep = (id: string) => {
    const next = prepDone.includes(id) ? prepDone.filter((x) => x !== id) : [...prepDone, id];
    setPrepDone(next);
    localStorage.setItem(STORAGE_KEY_PREP, JSON.stringify(next));
  };

  const handleAddQueueItem = async (newItem: ActionItem, isOutreach: boolean) => {
    if (isLocalBackend) {
      const res = await fetch(`${LOCAL_API_BASE}/api/queue/add`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item: newItem }),
      });
      const data = await res.json();
      notify(data.duplicate ? "Already in your tracker/queue!" : `Added to ${isOutreach ? "Direct Outreach" : "Portals & Links"}!`);
      loadState();
      return;
    }
    setState((prev) => ({ ...prev, action_queue: [newItem, ...prev.action_queue] }));
    notify(`Added to ${isOutreach ? "Direct Outreach" : "Portals & Links"}!`);
  };

  const handleScrapePortals = async (portal: string) => {
    if (!(await ensureLocalBackend())) return;
    setScrapingPortal(portal);
    try {
      const res = await fetch(`${LOCAL_API_BASE}/api/scrape`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ portal }),
      });
      const data = await res.json();
      notify(`Fetched ${data.added_total || 0} new matching job(s) from ${portal}!`);
      await loadState();
    } catch {
      notify("Failed to scrape portals. Check local server.");
    } finally {
      setScrapingPortal(null);
    }
  };

  const handleDraftAllOutreach = async () => {
    if (!(await ensureLocalBackend())) return;
    const res = await fetch(`${LOCAL_API_BASE}/api/draft/all`, { method: "POST" });
    const data = await res.json();
    notify(`Created ${data.drafted || 0} Gmail draft(s) with Resume attached!`);
    await loadState();
  };

  const handleRunCatchup = async () => {
    if (!(await ensureLocalBackend())) return;
    notify("Running catch-up sync (Gmail + 7-Board Scraper + Outreach Drafts)...");
    await fetch(`${LOCAL_API_BASE}/api/catchup`, { method: "POST" });
    setState((prev) => ({ ...prev, catchup_running: true }));
    for (let i = 0; i < 25; i++) {
      await new Promise((r) => setTimeout(r, 2500));
      const res = await fetch(`${LOCAL_API_BASE}/api/state`);
      if (!res.ok) break;
      const data: DashboardState = await res.json();
      setState(data);
      if (!data.catchup_running) {
        const drafted = data.catchup_last_result?.drafted || 0;
        notify(`Catch-up complete! Drafted ${drafted} outreach email(s).`);
        return;
      }
    }
  };

  const handleOpenOutreachGmail = async (item: ActionItem) => {
    if (!item.email) return;
    const { subject, plain, html } = buildOutreachEmail(item);
    if (isLocalBackend) {
      const res = await fetch(`${LOCAL_API_BASE}/api/draft/create`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ to: item.email, subject, html_body: html }),
      });
      const data = await res.json();
      if (data.ok) {
        notify(`Draft with Resume created for ${item.email}! Opening Gmail Drafts...`);
        window.open("https://mail.google.com/mail/u/0/#drafts", "_blank", "noopener,noreferrer");
        return;
      }
    }
    window.open(buildGmailComposeUrl(item.email, subject, plain), "_blank", "noopener,noreferrer");
    notify("Opened formatted Gmail! Attach Abhishek_Anand_Frontend_Resume.pdf from Downloads.");
  };

  const markItemDone = async (id: string) => {
    if (isLocalBackend) {
      await fetch(`${LOCAL_API_BASE}/api/queue/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      notify("Moved to Applied & Follow-Ups (+3 days)");
      loadState();
      return;
    }
    const item = state.action_queue.find((i) => i.id === id);
    if (!item) return;
    const today = new Date().toISOString().slice(0, 10);
    const moved: ActionItem = { ...item, done: true, completed_at: today, follow_up_due: addDays(today, 3) };
    const newApplied: AppliedJob = {
      portal: item.type === "outreach" ? "Direct Outreach" : item.portal,
      title: item.title,
      company: item.company,
      location: item.location || "",
      url: canonicalUrl(item.url) || item.url,
      status: item.type === "outreach" ? "Outreach Sent" : "Submitted",
      date: today,
    };
    const localFollowups: ActionItem[] = JSON.parse(localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]");
    localStorage.setItem(STORAGE_KEY_FOLLOWUPS, JSON.stringify([...localFollowups, moved]));
    const localApplied: AppliedJob[] = JSON.parse(localStorage.getItem(STORAGE_KEY_APPLIED) || "[]");
    const isDupApplied = state.applied_jobs.some(
      (a) => canonicalUrl(a.url) === canonicalUrl(newApplied.url) && a.title === newApplied.title
    );
    if (!isDupApplied) {
      localStorage.setItem(STORAGE_KEY_APPLIED, JSON.stringify([...localApplied, newApplied]));
    }
    setState((prev) => ({
      ...prev,
      action_queue: prev.action_queue.filter((i) => i.id !== id),
      followup_queue: [...prev.followup_queue, moved],
      applied_jobs: isDupApplied ? prev.applied_jobs : [...prev.applied_jobs, newApplied],
    }));
    notify("Moved to Applied & Follow-Ups (+3 days)");
  };

  const markNotAccepting = async (id: string) => {
    if (isLocalBackend) {
      await fetch(`${LOCAL_API_BASE}/api/queue/close`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      notify("Moved to Not Accepting Applications");
      loadState();
      return;
    }
    const item = state.action_queue.find((i) => i.id === id);
    if (!item) return;
    const localClosedJobs: ActionItem[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED_JOBS) || "[]");
    localStorage.setItem(STORAGE_KEY_CLOSED_JOBS, JSON.stringify([item, ...localClosedJobs]));
    setState((prev) => ({
      ...prev,
      action_queue: prev.action_queue.filter((i) => i.id !== id),
      closed_jobs: [item, ...prev.closed_jobs],
    }));
    notify("Moved to Not Accepting Applications");
  };

  const closeFollowUp = async (id: string) => {
    if (isLocalBackend) {
      await fetch(`${LOCAL_API_BASE}/api/followup/close`, {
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
    setState((prev) => ({ ...prev, followup_queue: prev.followup_queue.filter((f) => f.id !== id) }));
    notify("Follow-up archived!");
  };

  const updateJobStatus = async (job: AppliedJob, status: string) => {
    if (isLocalBackend) {
      await fetch(`${LOCAL_API_BASE}/api/jobs/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: job.url, title: job.title, status }),
      });
      loadState();
      notify(`Updated status → ${status}`);
      return;
    }
    const savedStatuses: Record<string, string> = JSON.parse(localStorage.getItem(STORAGE_KEY_STATUS) || "{}");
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

  // [React Concept — useMemo]
  // Memoizes the deduplication Set so it only recalculates when one of the 4 arrays changes,
  // instead of rebuilding a Set on unrelated UI renders (like opening a toast or switching tabs).
  const existingUrls = useMemo(() => {
    const all = [
      ...state.applied_jobs.map((j) => canonicalUrl(j.url)),
      ...state.action_queue.map((q) => canonicalUrl(q.url)),
      ...state.followup_queue.map((f) => canonicalUrl(f.url)),
      ...state.closed_jobs.map((c) => canonicalUrl(c.url)),
    ];
    return new Set(all.filter((u) => u && !u.includes("instahyre.com/candidate/opportunities")));
  }, [state.applied_jobs, state.action_queue, state.followup_queue, state.closed_jobs]);

  const todayStr = new Date().toISOString().slice(0, 10);
  const dueFollowupsCount = state.followup_queue.filter(
    (item) => !item.follow_up_due || item.follow_up_due <= todayStr
  ).length;
  const scheduledFollowupsCount = state.followup_queue.length - dueFollowupsCount;
  const gmailCount = state.action_queue.filter(isGmailItem).length;

  return (
    <div className="app-shell">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        routineDoneCount={routineDone.length}
        dailyTasksTotal={DAILY_TASKS.length}
        queueCount={state.action_queue.length}
        dueFollowupsCount={dueFollowupsCount}
        appliedCount={state.applied_jobs.length}
        prepDoneCount={prepDone.length}
        isLocalBackend={isLocalBackend}
        updatedAt={state.updated_at}
        onStartLocal={() => void ensureLocalBackend()}
      />

      <main className="main">
        <div className="topbar">
          <div>
            <h1>{TAB_TITLES[activeTab].title}</h1>
            <div className="topbar-sub">{TAB_TITLES[activeTab].sub}</div>
          </div>
          <div className="toolbar">
            <button className="btn-primary" onClick={() => runCmd("open_naukri")}>
              <RefreshCw size={14} /> Naukri Bump
            </button>
            <button
              className="btn-ghost"
              onClick={() => {
                setActiveTab("queues");
                setQueueFilter("outreach");
                if (isLocalBackend) handleScrapePortals("yc");
              }}
            >
              <Search size={14} /> Hiring Posts
            </button>
            <button className="btn-amber" onClick={() => runCmd("gmail_sync")}>
              <Inbox size={14} /> Gmail Sync
            </button>
            {isLocalBackend && (
              <button className="btn-purple" onClick={() => runCmd("git_sync")}>
                <GitBranch size={14} /> GitHub Sync
              </button>
            )}
          </div>
        </div>

        {/* [React Concept — ErrorBoundary + Suspense]
            ErrorBoundary isolates runtime errors to the active tab;
            Suspense shows a fallback while a lazy-loaded tab chunk downloads. */}
        <ErrorBoundary fallbackTitle="This tab encountered an error">
          <Suspense fallback={<div className="panel sub">Loading module...</div>}>
            {/* [JS/JSX Concept — Short-circuit `&&`] renders the tab only when activeTab matches. */}
            {activeTab === "overview" && (
              <OverviewTab
                appliedCount={state.applied_jobs.length}
                gmailCount={gmailCount}
                dueFollowupsCount={dueFollowupsCount}
                scheduledFollowupsCount={scheduledFollowupsCount}
                routineDone={routineDone}
                todosDone={todosDone}
                existingUrls={existingUrls}
                isLocalBackend={isLocalBackend}
                catchupState={state.catchup_state}
                catchupRunning={state.catchup_running}
                onRunCatchup={handleRunCatchup}
                onRunCmd={runCmd}
                onToggleRoutine={toggleRoutine}
                onResetRoutine={resetRoutine}
                onToggleTodo={toggleTodo}
                onCopy={copyText}
                onNotify={notify}
                onAddQueueItem={handleAddQueueItem}
              />
            )}
            {activeTab === "queues" && (
              <QueuesTab
                actionQueue={state.action_queue}
                closedJobs={state.closed_jobs}
                queueFilter={queueFilter}
                isLocalBackend={isLocalBackend}
                scrapingPortal={scrapingPortal}
                onChangeFilter={setQueueFilter}
                onScrapePortals={handleScrapePortals}
                onDraftAllOutreach={handleDraftAllOutreach}
                onRunCmd={runCmd}
                onCopy={copyText}
                onOpenOutreachGmail={handleOpenOutreachGmail}
                onMarkDone={markItemDone}
                onMarkNotAccepting={markNotAccepting}
              />
            )}
            {activeTab === "followups" && (
              <FollowUpsTab
                followups={state.followup_queue}
                todayStr={todayStr}
                onCopy={copyText}
                onArchive={closeFollowUp}
              />
            )}
            {activeTab === "applied" && (
              <AppliedRoiTab
                appliedJobs={state.applied_jobs}
                onUpdateStatus={updateJobStatus}
                onCopy={copyText}
              />
            )}
            {activeTab === "prep" && (
              <PrepContentTab
                prepDone={prepDone}
                postsQueue={state.posts_queue}
                onTogglePrep={togglePrep}
                onCopy={copyText}
              />
            )}
          </Suspense>
        </ErrorBoundary>
      </main>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
