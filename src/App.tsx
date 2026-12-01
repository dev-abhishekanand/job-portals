import { useEffect, useMemo, useState } from "react";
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
  UserPlus,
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

const THINGS_TO_DO = [
  {
    id: "todo-gmail-drafts",
    tag: "Manual • Cold Email",
    title: "Review & Send Gmail Drafts (with Resume Attached)",
    desc: "Open Gmail → Drafts, review the 3-paragraph HTML drafts, and hit Send (15–20/day max).",
    url: "https://mail.google.com/mail/u/0/#drafts",
    btnText: "Open Gmail Drafts",
  },
  {
    id: "todo-referrals",
    tag: "Manual • 5–10x Callbacks",
    title: "Send 3–5 SDE-2 / Engineering Manager Referrals",
    desc: "Use the 'Find Referrer' button in the Applied Jobs table below—target SDE-2s/EMs (not HR) with Job ID + 1-Page PDF.",
    url: "https://www.linkedin.com/jobs/",
    btnText: "Open LinkedIn Jobs",
  },
  {
    id: "todo-vendor-calls",
    tag: "Manual • Phone Screening",
    title: "Answer Staffing & Vendor Recruiter Calls Fast",
    desc: "Use the Call Cheat-Sheet above: 3.5+ yrs React/Next.js/TS, 0-day notice, Current 7 LPA, Expected ~12 LPA (flexible).",
  },
  {
    id: "todo-linkedin-alert-toggle",
    tag: "One-Time • LinkedIn",
    title: "Click 'Get Job Alerts' Toggle on LinkedIn Search",
    desc: "Open the filtered React / Next.js / Frontend Past-Week India search and toggle Job Alerts ON.",
    url: "https://www.linkedin.com/jobs/search-results/?keywords=%22Next.js%20Developer%22%20OR%20%22Frontend%20Engineer%22%20OR%20%22React.js%20Developer%22&f_TPR=r604800",
    btnText: "Open Search & Toggle",
  },
  {
    id: "todo-github-readme",
    tag: "Weekend • Proof of Work",
    title: "Pin Top 3 Production Repos & Polish READMEs on GitHub",
    desc: "Add architecture overview, tech stack, and live demo links to your top 3 React/Next.js repos.",
    url: "https://github.com/dev-abhishekanand",
    btnText: "Open GitHub",
  },
  {
    id: "todo-github-profile",
    tag: "One-Time • 10-Sec Closer",
    title: "Add Bio, Portfolio & Location on GitHub Profile",
    desc: "Paste Bio: 'Frontend Engineer | React.js, Next.js, TypeScript | 3.5+ Yrs | Immediate Joiner' + Portfolio URL + Pin top 3 repos.",
    url: "https://github.com/settings/profile",
    btnText: "Open GitHub Settings",
  },
  {
    id: "todo-micro-audit",
    tag: "Weekly • 30%+ Reply Rate",
    title: "Send 5 Dream-Startup 'Micro-Audit' Cold Emails",
    desc: "Pick 5 target startups/week, spot 1 UI/CWV/UX improvement on their app, and include it in your 3-paragraph email.",
    url: "https://wellfound.com/jobs",
    btnText: "Browse Startups",
  },
  {
    id: "todo-machine-coding",
    tag: "Daily • 45 Mins",
    title: "Practice 1 No-AI Machine Coding / JS Internals Problem",
    desc: "Check off topics in the Interview Prep Hub below to convert interview calls into offers.",
  },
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
    title: "5-Comment Loop + Niche Post & Sync to GitHub",
    desc: "Leave 5 thoughtful comments on Indian EM/Founder posts, publish today's React/Next.js post, and click Sync & Push.",
  },
];

const PREP_GROUPS = [
  {
    title: "JS & Browser Internals",
    items: [
      { id: "prep-js-1", label: "Event Loop, Microtasks vs Macrotasks, Call Stack" },
      { id: "prep-js-2", label: "Closures, Lexical Scope, `this` & bind/call/apply" },
      { id: "prep-js-3", label: "Polyfills: Promise.all, debounce, throttle, deepClone" },
    ],
  },
  {
    title: "Machine Coding (45–60m No-AI)",
    items: [
      { id: "prep-mc-1", label: "Paginated, Searchable & Sortable Data Table" },
      { id: "prep-mc-2", label: "Debounced Autocomplete / Typeahead Search" },
      { id: "prep-mc-3", label: "Nested Comments / Multi-column Kanban Board" },
    ],
  },
  {
    title: "React Architecture & Perf",
    items: [
      { id: "prep-ra-1", label: "React Fiber, Reconciliation & useEffect Cleanup" },
      { id: "prep-ra-2", label: "TanStack Query Caching vs Redux Toolkit" },
      { id: "prep-ra-3", label: "Core Web Vitals (INP, LCP), Code Splitting & Windowing" },
    ],
  },
  {
    title: "STAR Project Stories",
    items: [
      { id: "prep-st-1", label: "CoolAnt: RBAC & Dynamic Routing for 1,000+ Projects" },
      { id: "prep-st-2", label: "Sparke: 500+ EV Stations WebSocket Dashboard (32% faster)" },
      { id: "prep-st-3", label: "Plan Manager: 10,000+ Cell Grid Without Browser Freeze" },
    ],
  },
];

const FALLBACK_URLS: Record<string, string> = {
  open_naukri: "https://www.naukri.com/mnjuser/profile",
  open_linkedin_posts:
    "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22",
  open_linkedin_settings: "https://www.linkedin.com/jobs/application-settings/",
};

const ATS_LINKS = [
  {
    label: "Greenhouse (React India)",
    url: "https://www.google.com/search?q=site:boards.greenhouse.io+%22React%22+(%22India%22+OR+%22Bengaluru%22+OR+%22Remote%22)",
  },
  {
    label: "Lever (Frontend India)",
    url: "https://www.google.com/search?q=site:jobs.lever.co+%22Frontend%22+%22React%22+(%22India%22+OR+%22Remote%22)",
  },
  {
    label: "Ashby (Next.js / React)",
    url: "https://www.google.com/search?q=site:jobs.ashbyhq.com+(%22React%22+OR+%22Next.js%22)+%22India%22",
  },
  {
    label: "YC Work at a Startup",
    url: "https://www.workatastartup.com/jobs?query=React",
  },
  {
    label: "Himalayas (Remote React)",
    url: "https://himalayas.app/jobs/react",
  },
  {
    label: "RemoteOK (React)",
    url: "https://remoteok.com/remote-react-jobs",
  },
  {
    label: "Arc.dev (Remote)",
    url: "https://arc.dev/remote-jobs/reactjs",
  },
  {
    label: "5-Comment Loop (EMs)",
    url: "https://www.linkedin.com/search/results/content/?keywords=%22Frontend%22%20OR%20%22React%22%20%22hiring%22&datePosted=%22past-24h%22",
  },
];

const STORAGE_KEY_FOLLOWUPS = "job_dashboard_followups_v1";
const STORAGE_KEY_CLOSED = "job_dashboard_closed_ids_v1";
const STORAGE_KEY_ROUTINE = "job_dashboard_routine_v1";
const STORAGE_KEY_STATUS = "job_dashboard_job_status_v1";
const STORAGE_KEY_TODOS = "job_dashboard_todos_v1";
const STORAGE_KEY_PREP = "job_dashboard_prep_v1";

const isGmailItem = (item: ActionItem) =>
  item.portal.toLowerCase().includes("gmail") || item.id.startsWith("gmail-");

const canonicalUrl = (url: string) => {
  if (!url) return "";
  const li = url.match(/linkedin\.com\/(?:comm\/)?jobs\/view\/(\d+)/);
  if (li) return `https://www.linkedin.com/jobs/view/${li[1]}/`;
  const ind = url.match(/indeed\.com\/.*[?&]jk=([a-zA-Z0-9]+)/);
  if (ind) return `https://in.indeed.com/viewjob?jk=${ind[1]}`;
  return url.split("?")[0].replace(/\/+$/, "");
};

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

const buildReferralUrl = (company: string) =>
  `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(
    `${company} Frontend Engineering Manager OR SDE-2`
  )}`;

const buildReferralPitch = (job: AppliedJob) =>
  `Hi, I noticed an opening for ${job.title} at ${job.company}. I have 3.5+ yrs in React.js, Next.js & TypeScript (0-day notice). Would you be open to referring me?`;

const buildGmailComposeUrl = (to: string, subject: string, body: string) =>
  `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(to)}&su=${encodeURIComponent(
    subject
  )}&body=${encodeURIComponent(body)}`;

const SKILL_LIST = [
  "React",
  "Next.js",
  "TypeScript",
  "JavaScript",
  "Redux",
  "TanStack Query",
  "GraphQL",
  "WebSockets",
  "Tailwind",
  "Node.js",
  "Jest",
];

function analyzeHiringPost(raw: string, existingUrls: Set<string>) {
  const text = raw.trim();
  if (!text) return null;

  const emailMatches = Array.from(
    new Set(
      (text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || []).filter(
        (e) => !/noreply|no-reply|unsubscribe|example\.com/i.test(e)
      )
    )
  );
  const urlMatches = Array.from(
    new Set((text.match(/https?:\/\/[^\s<>"')\]]+/g) || []).map((u) => u.replace(/[.,;!?]+$/, "")))
  );

  const matchedSkills = SKILL_LIST.filter((s) => new RegExp(s.replace(".", "\\."), "i").test(text));
  const firstLine = text.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || "Frontend / React Role";
  const roleGuess = firstLine.length > 72 ? firstLine.slice(0, 72) + "..." : firstLine;

  const expMatch = text.match(/(\d+)\s*\+?\s*(?:years|yrs)/i);
  const minExp = expMatch ? parseInt(expMatch[1], 10) : null;
  const highExpWarning = minExp !== null && minExp >= 6;

  const primaryUrl = urlMatches[0] || "";
  const primaryEmail = emailMatches[0] || "";
  const isDuplicate = primaryUrl ? existingUrls.has(canonicalUrl(primaryUrl)) : false;

  const stackText = matchedSkills.length > 0 ? matchedSkills.join(", ") : "React.js, Next.js, TypeScript";
  const htmlEmail = `<p>Hi Hiring Team,</p>
<p>I saw your hiring post for <strong>${roleGuess}</strong>. I bring <strong>3.5+ years of production experience</strong> in ${stackText}.</p>
<p>I am available <strong>immediately (0 days notice)</strong>. My resume is attached below. Looking forward to hearing from you!</p>
<p>Best regards,<br>
<strong>Abhishek Anand</strong><br>
+91-8839617601 | <a href="mailto:abhishek.anand.7601@gmail.com">abhishek.anand.7601@gmail.com</a><br>
Portfolio: <a href="https://dev-abhishekanand.github.io/">https://dev-abhishekanand.github.io/</a><br>
LinkedIn: <a href="https://www.linkedin.com/in/abhishekreactdeveloper/">https://www.linkedin.com/in/abhishekreactdeveloper/</a></p>`;

  const plainEmail = `Hi Hiring Team,\n\nI saw your hiring post for ${roleGuess}. I bring 3.5+ years of production experience in ${stackText}.\n\nI am available immediately (0 days notice). My resume is attached below. Looking forward to hearing from you!\n\nBest regards,\nAbhishek Anand\n+91-8839617601 | abhishek.anand.7601@gmail.com\nPortfolio: https://dev-abhishekanand.github.io/\nLinkedIn: https://www.linkedin.com/in/abhishekreactdeveloper/`;

  const dmPitch = `Hi, saw your ${roleGuess.slice(0, 35)} post. I have 3.5+ yrs in ${stackText.slice(0, 40)} with 0-day notice. Would love to connect!`.slice(0, 200);

  return {
    emails: emailMatches,
    urls: urlMatches,
    primaryEmail,
    primaryUrl,
    matchedSkills,
    roleGuess,
    highExpWarning,
    minExp,
    isDuplicate,
    htmlEmail,
    plainEmail,
    dmPitch,
  };
}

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
  const [pasteText, setPasteText] = useState("");
  const [showScheduledFollowups, setShowScheduledFollowups] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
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
        const appliedUrls = new Set(
          rawApplied.map((a) => canonicalUrl(a.url)).filter((u) => u && !u.includes("instahyre.com/candidate/opportunities"))
        );
        const appliedKeys = new Set(
          rawApplied.map((a) => `${a.company.trim().toLowerCase()}::${a.title.trim().toLowerCase()}`)
        );

        const action_queue = rawQueue.filter((item) => {
          if (item.done || movedIds.has(item.id)) return false;
          if (appliedUrls.has(canonicalUrl(item.url))) return false;
          const key = `${item.company.trim().toLowerCase()}::${item.title.trim().toLowerCase()}`;
          return !appliedKeys.has(key);
        });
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

  const existingUrls = useMemo(() => {
    const all = [
      ...state.applied_jobs.map((j) => canonicalUrl(j.url)),
      ...state.action_queue.map((q) => canonicalUrl(q.url)),
      ...state.followup_queue.map((f) => canonicalUrl(f.url)),
    ];
    return new Set(all.filter((u) => u && !u.includes("instahyre.com/candidate/opportunities")));
  }, [state.applied_jobs, state.action_queue, state.followup_queue]);

  const analyzed = useMemo(() => analyzeHiringPost(pasteText, existingUrls), [pasteText, existingUrls]);

  const handleCreateGmailDraft = async () => {
    if (!analyzed?.primaryEmail) return;
    const subject = `Application for ${analyzed.roleGuess} | Immediate Joiner (3.5+ Yrs React/Next.js)`;
    if (!isLocalBackend) {
      window.open(
        buildGmailComposeUrl(analyzed.primaryEmail, subject, analyzed.plainEmail),
        "_blank",
        "noopener,noreferrer"
      );
      notify("Opened Gmail Compose! Attach Abhishek_Anand_Frontend_Resume.pdf from Downloads.");
      return;
    }
    const res = await fetch("/api/draft/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        to: analyzed.primaryEmail,
        subject,
        html_body: analyzed.htmlEmail,
      }),
    });
    const data = await res.json();
    notify(data.ok ? `Gmail Draft created for ${analyzed.primaryEmail} (Resume attached)!` : `Error: ${data.output}`);
  };

  const handleAddAnalyzedToQueue = async () => {
    if (!analyzed) return;
    const newItem: ActionItem = {
      id: `paste-${Date.now()}`,
      type: analyzed.primaryEmail && !analyzed.primaryUrl ? "outreach" : "apply",
      portal: analyzed.primaryUrl ? "Pasted Link" : "Pasted Post",
      title: analyzed.roleGuess,
      company: analyzed.primaryEmail || "Direct Post",
      email: analyzed.primaryEmail || null,
      url: analyzed.primaryUrl || "https://www.linkedin.com/feed/",
      pitch: analyzed.dmPitch,
      done: false,
    };
    if (isLocalBackend) {
      const res = await fetch("/api/queue/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item: newItem }),
      });
      const data = await res.json();
      notify(data.duplicate ? "Already in your tracker/queue!" : "Added to queue!");
      loadState();
      setPasteText("");
      return;
    }
    setState((prev) => ({ ...prev, action_queue: [newItem, ...prev.action_queue] }));
    notify("Added to session queue!");
    setPasteText("");
  };

  const todayStr = new Date().toISOString().slice(0, 10);
  const dueFollowups = state.followup_queue.filter(
    (item) => !item.follow_up_due || item.follow_up_due <= todayStr
  );
  const scheduledFollowupsCount = state.followup_queue.length - dueFollowups.length;
  const visibleFollowups = showScheduledFollowups ? state.followup_queue : dueFollowups;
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
  const channelRoi = Array.from(new Set(state.applied_jobs.map((j) => j.portal))).map((portal) => {
    const rows = state.applied_jobs.filter((j) => j.portal === portal);
    const callbacks = rows.filter((j) =>
      ["HR Call", "Tech Round 1", "Tech Round 2", "Final Round", "Offer"].includes(j.status)
    ).length;
    const rate = rows.length ? Math.round((callbacks / rows.length) * 100) : 0;
    return { portal, total: rows.length, callbacks, rate };
  });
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
              href={buildGmailComposeUrl(
                item.email,
                `Application for ${item.title} | Immediate Joiner (3.5+ Yrs React/Next.js)`,
                item.pitch || ""
              )}
              target="_blank"
              rel="noreferrer"
            >
              <Mail size={13} /> Gmail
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
        {ATS_LINKS.map((ats) => (
          <a key={ats.label} className="btn btn-ghost" href={ats.url} target="_blank" rel="noreferrer">
            <ExternalLink size={13} /> {ats.label}
          </a>
        ))}
      </div>

      <section>
        <div className="section-head">
          <h2>Quick Paste &amp; Auto-Analyze Hiring Post</h2>
          {pasteText && (
            <button className="btn-ghost" onClick={() => setPasteText("")}>
              Clear
            </button>
          )}
        </div>
        <div className="paste-box">
          <textarea
            className="paste-textarea"
            placeholder="Paste any LinkedIn hiring post, WhatsApp/Telegram forward, company career link, or JD here—auto-analyzes skills, emails & apply links instantly..."
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
          />
          {analyzed && (
            <div className="analysis-card">
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                <span className="badge">
                  {analyzed.matchedSkills.length >= 2 ? "Strong Fit" : "Review Fit"} ({analyzed.matchedSkills.length} skills)
                </span>
                {analyzed.highExpWarning && (
                  <span className="badge badge-due">Warning: Asks {analyzed.minExp}+ yrs</span>
                )}
                {analyzed.isDuplicate && (
                  <span className="badge badge-due">Already in Applied / Queue</span>
                )}
                <strong>{analyzed.roleGuess}</strong>
              </div>
              {analyzed.matchedSkills.length > 0 && (
                <div className="skill-pills">
                  {analyzed.matchedSkills.map((s) => (
                    <span key={s} className="skill-pill">
                      {s}
                    </span>
                  ))}
                </div>
              )}
              <div className="card-meta">
                {analyzed.primaryEmail ? `Email: ${analyzed.emails.join(", ")}` : "No email detected"} &bull;{" "}
                {analyzed.primaryUrl ? `Link: ${analyzed.primaryUrl}` : "No apply link detected"}
              </div>
              <div className="actions">
                {analyzed.primaryUrl && (
                  <a className="btn btn-primary" href={analyzed.primaryUrl} target="_blank" rel="noreferrer">
                    <ExternalLink size={13} /> Open &amp; Apply
                  </a>
                )}
                {analyzed.primaryEmail && (
                  <>
                    <button className="btn-amber" onClick={handleCreateGmailDraft}>
                      <Mail size={13} /> {isLocalBackend ? "Create Gmail Draft (with Resume)" : "Open Gmail Compose"}
                    </button>
                    <a
                      className="btn btn-ghost"
                      href={buildGmailComposeUrl(
                        analyzed.primaryEmail,
                        `Application for ${analyzed.roleGuess} | Immediate Joiner (3.5+ Yrs React/Next.js)`,
                        analyzed.plainEmail
                      )}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <Mail size={13} /> Gmail Web
                    </a>
                    <button className="btn-ghost" onClick={() => copyText(analyzed.plainEmail)}>
                      <Copy size={13} /> Copy Email
                    </button>
                  </>
                )}
                <button className="btn-green" onClick={handleAddAnalyzedToQueue}>
                  <CheckCircle2 size={13} /> Add to Queue
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Things to Do (Manual Actions That Cannot Be Automated)</h2>
          <div className="sub">
            {todosDone.length} / {THINGS_TO_DO.length} completed
          </div>
        </div>
        <div className="cheat-sheet">
          <div>
            <strong>Recruiter Call Cheat-Sheet:</strong> 3.5+ yrs React.js, Next.js, TypeScript &bull;{" "}
            <strong>0 Days Notice (Immediate Joiner)</strong> &bull; Current: <strong>7 LPA</strong> &bull;
            Expected: <strong>~12 LPA (Negotiable)</strong>
          </div>
          <button
            className="btn-ghost"
            onClick={() =>
              copyText(
                "3.5+ yrs in React.js, Next.js, TypeScript | Immediate Joiner (0 days notice) | Current: 7 LPA | Expected: ~12 LPA (Negotiable)"
              )
            }
          >
            <Copy size={13} /> Copy Pitch
          </button>
        </div>
        <div className="vertical-list">
          {THINGS_TO_DO.map((t) => {
            const done = todosDone.includes(t.id);
            return (
              <div key={t.id} className={`row-item ${done ? "done" : ""}`}>
                <label className="row-left" style={{ cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={done}
                    onChange={() => toggleTodo(t.id)}
                  />
                  <span className="badge badge-due" style={{ marginBottom: 0 }}>
                    {t.tag}
                  </span>
                  <div className="row-text">
                    <span className="row-title">{t.title}</span>
                    <span className="row-desc">— {t.desc}</span>
                  </div>
                </label>
                <div className="row-actions">
                  {t.url && (
                    <a className="btn btn-primary" href={t.url} target="_blank" rel="noreferrer">
                      <ExternalLink size={13} /> {t.btnText}
                    </a>
                  )}
                  <button className="btn-green" onClick={() => toggleTodo(t.id)}>
                    <CheckCircle2 size={13} /> {done ? "Undo" : "Done"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>Day-to-Day Tasks (Daily Routine)</h2>
          <button className="btn-ghost" onClick={resetRoutine}>
            <RotateCcw size={13} /> Reset Today
          </button>
        </div>
        <div className="vertical-list">
          {DAILY_TASKS.map((t) => {
            const checked = routineDone.includes(t.id);
            return (
              <label key={t.id} className={`row-item ${checked ? "done" : ""}`} style={{ cursor: "pointer" }}>
                <div className="row-left">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleRoutine(t.id)}
                  />
                  <span className="routine-time" style={{ minWidth: 165 }}>
                    {t.time}
                  </span>
                  <div className="row-text">
                    <span className="row-title">{t.title}</span>
                    <span className="row-desc">— {t.desc}</span>
                  </div>
                </div>
              </label>
            );
          })}
        </div>
      </section>

      <section>
        <div className="section-head">
          <h2>
            Follow-Up Section ({dueFollowups.length} due today
            {scheduledFollowupsCount > 0 ? ` • ${scheduledFollowupsCount} scheduled` : ""})
          </h2>
          {scheduledFollowupsCount > 0 && (
            <button
              className="btn-ghost"
              onClick={() => setShowScheduledFollowups((v) => !v)}
            >
              {showScheduledFollowups ? "Show Due Only" : `Show Scheduled (${scheduledFollowupsCount})`}
            </button>
          )}
        </div>
        <div className="grid">
          {visibleFollowups.length === 0 ? (
            <div className="sub">
              {scheduledFollowupsCount > 0
                ? `No follow-ups due today (${scheduledFollowupsCount} scheduled for +3 days).`
                : "No follow-ups queued yet—click Mark Done on any item to track it here."}
            </div>
          ) : (
            visibleFollowups.map((item) => {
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
                        href={buildGmailComposeUrl(
                          item.email,
                          `Following up: ${item.title} | Abhishek Anand`,
                          followPitch
                        )}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Mail size={13} /> Follow-Up Gmail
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
        <div className="section-head">
          <h2>Interview Prep Hub ({prepDone.length} / 12)</h2>
          <div className="sub">3–4 YOE Indian Frontend Rounds (JS Internals + Machine Coding + Architecture)</div>
        </div>
        <div className="prep-grid">
          {PREP_GROUPS.map((grp) => (
            <div key={grp.title} className="prep-card">
              <h3>{grp.title}</h3>
              {grp.items.map((item) => {
                const done = prepDone.includes(item.id);
                return (
                  <label key={item.id} className={`prep-item ${done ? "done" : ""}`}>
                    <input
                      type="checkbox"
                      checked={done}
                      onChange={() => togglePrep(item.id)}
                    />
                    <span>{item.label}</span>
                  </label>
                );
              })}
            </div>
          ))}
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
          <h2>Channel ROI Breakdown (Track After 7 Days)</h2>
          <div className="sub">Update Status below as HR Calls arrive to see which portal converts best</div>
        </div>
        <div className="stats" style={{ marginBottom: 18 }}>
          {channelRoi.map((c) => (
            <div key={c.portal} className="stat">
              <div className="stat-val">
                {c.callbacks} / {c.total} ({c.rate}%)
              </div>
              <div className="stat-lbl">{c.portal} Callbacks</div>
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
              <th>Referral</th>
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
                <td>
                  <div style={{ display: "flex", gap: 4 }}>
                    <a
                      className="btn btn-ghost"
                      style={{ padding: "3px 7px", fontSize: "0.74rem" }}
                      href={buildReferralUrl(j.company)}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <UserPlus size={12} /> Find
                    </a>
                    <button
                      className="btn-ghost"
                      style={{ padding: "3px 7px", fontSize: "0.74rem" }}
                      onClick={() => copyText(buildReferralPitch(j))}
                    >
                      <Copy size={12} />
                    </button>
                  </div>
                </td>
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
