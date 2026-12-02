export const JOB_STATUSES = [
  "Submitted",
  "Outreach Sent",
  "HR Call",
  "Tech Round 1",
  "Tech Round 2",
  "Final Round",
  "Offer",
  "Rejected",
];

export const THINGS_TO_DO = [
  {
    id: "todo-gmail-drafts",
    tag: "Cold Email",
    title: "Review & Send Gmail Drafts (with Resume)",
    desc: "Open Gmail Drafts, review the 3-paragraph HTML emails, and hit Send (15–20/day).",
    url: "https://mail.google.com/mail/u/0/#drafts",
    btnText: "Open Drafts",
  },
  {
    id: "todo-referrals",
    tag: "Referrals",
    title: "Send 3–5 SDE-2 / EM Referrals",
    desc: "Use 'Find' in Applied & ROI tab to message SDE-2s/EMs with Job ID + 1-Page PDF.",
    url: "https://www.linkedin.com/jobs/",
    btnText: "LinkedIn",
  },
  {
    id: "todo-vendor-calls",
    tag: "Phone",
    title: "Answer Staffing & Vendor Calls Fast",
    desc: "Pitch: 3.5+ yrs React/Next.js/TS, 0-day notice, 7 LPA current, ~12 LPA negotiable.",
  },
  {
    id: "todo-linkedin-alert-toggle",
    tag: "One-Time",
    title: "Enable 'Get Job Alerts' Toggle on LinkedIn",
    desc: "Turn on alerts for React / Next.js / Frontend Past-Week India search.",
    url: "https://www.linkedin.com/jobs/search-results/?keywords=%22Next.js%20Developer%22%20OR%20%22Frontend%20Engineer%22%20OR%20%22React.js%20Developer%22&f_TPR=r604800",
    btnText: "Open Search",
  },
  {
    id: "todo-github-profile",
    tag: "10-Sec Closer",
    title: "Confirm GitHub Bio, Portfolio & Pins",
    desc: "Keep top 3–4 engineering repos pinned with live links & descriptions.",
    url: "https://github.com/dev-abhishekanand",
    btnText: "GitHub",
  },
  {
    id: "todo-micro-audit",
    tag: "Weekly",
    title: "Send 5 Dream-Startup 'Micro-Audit' Emails",
    desc: "Spot 1 UI/CWV fix on a target startup's app and include it in your 3-paragraph email.",
    url: "https://wellfound.com/jobs",
    btnText: "Wellfound",
  },
  {
    id: "todo-machine-coding",
    tag: "Daily 45m",
    title: "Practice 1 No-AI Machine Coding Problem",
    desc: "Track progress in the Content & Prep tab.",
  },
];

export const DAILY_TASKS = [
  {
    id: "task-naukri-bump",
    time: "8:30 AM • Wave 1",
    title: "Bump Naukri Profile & Apply (30 jobs)",
    desc: "Queries: React, Frontend Developer, Full Stack Developer, JavaScript Developer.",
  },
  {
    id: "task-instahyre-hirist",
    time: "9:00 AM • Morning",
    title: "Run Instahyre & Hirist 1-Click Apply",
    desc: "Apply to fresh matching React.js / Next.js / Frontend roles.",
  },
  {
    id: "task-linkedin-apply",
    time: "9:15 AM • Morning",
    title: "LinkedIn Easy Apply (10–15/day max)",
    desc: "Filter Past Week; skip unverified custom questions.",
  },
  {
    id: "task-outreach",
    time: "2:00 PM • Wave 2",
    title: "Naukri Wave 2 (10) + Direct Outreach & Cold Emails",
    desc: "Use ≤200-char LinkedIn notes & Gmail Drafts with resume.",
  },
  {
    id: "task-gmail-wellfound",
    time: "2:15 PM • Midday",
    title: "Clear Gmail Job Section & Startup Queue",
    desc: "Review 8AM/2PM/8PM Gmail alerts + Wellfound/Cutshort.",
  },
  {
    id: "task-post-sync",
    time: "8:00 PM • Wave 3",
    title: "Naukri Wave 3 (10) + 5-Comment Loop + Niche Post",
    desc: "Comment on 5 EM/Founder posts, post today's insight, sync.",
  },
];

export const PREP_GROUPS = [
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

export const FALLBACK_URLS: Record<string, string> = {
  open_naukri: "https://www.naukri.com/mnjuser/profile",
  open_linkedin_posts:
    "https://www.linkedin.com/search/results/content/?keywords=React%20%22Immediate%20Joiner%22&datePosted=%22past-week%22",
  open_linkedin_settings: "https://www.linkedin.com/jobs/application-settings/",
};

export const ATS_LINKS = [
  {
    key: "greenhouse",
    match: "Greenhouse",
    label: "Greenhouse (India)",
    url: "https://www.google.com/search?q=site:boards.greenhouse.io+%22React%22+(%22India%22+OR+%22Bengaluru%22+OR+%22Remote%22)",
  },
  {
    key: "lever",
    match: "Lever",
    label: "Lever (India)",
    url: "https://www.google.com/search?q=site:jobs.lever.co+%22Frontend%22+%22React%22+(%22India%22+OR+%22Remote%22)",
  },
  {
    key: "ashby",
    match: "Ashby",
    label: "Ashby (React)",
    url: "https://www.google.com/search?q=site:jobs.ashbyhq.com+(%22React%22+OR+%22Next.js%22)+%22India%22",
  },
  {
    key: "yc",
    match: "YC Startups",
    label: "YC Startups",
    url: "https://www.workatastartup.com/jobs?query=React",
  },
  {
    key: "himalayas",
    match: "Himalayas",
    label: "Himalayas",
    url: "https://himalayas.app/jobs/react",
  },
  {
    key: "remoteok",
    match: "RemoteOK",
    label: "RemoteOK",
    url: "https://remoteok.com/remote-react-jobs",
  },
  {
    key: "arc",
    match: "Arc.dev",
    label: "Arc.dev / Remote",
    url: "https://arc.dev/remote-jobs/reactjs",
  },
  {
    key: "",
    match: "Wellfound",
    label: "Wellfound",
    url: "https://wellfound.com/jobs",
  },
  {
    key: "",
    match: "Cutshort",
    label: "Cutshort",
    url: "https://cutshort.io/jobs/react-js-jobs",
  },
  {
    key: "",
    match: "Naukri",
    label: "Naukri External",
    url: "https://www.naukri.com/react-jobs",
  },
];

export const STORAGE_KEY_FOLLOWUPS = "job_dashboard_followups_v1";
export const STORAGE_KEY_APPLIED = "job_dashboard_applied_v1";
export const STORAGE_KEY_CLOSED_JOBS = "job_dashboard_closed_jobs_v1";
export const STORAGE_KEY_CLOSED = "job_dashboard_closed_ids_v1";
export const STORAGE_KEY_ROUTINE = "job_dashboard_routine_v1";
export const STORAGE_KEY_STATUS = "job_dashboard_job_status_v1";
export const STORAGE_KEY_TODOS = "job_dashboard_todos_v1";
export const STORAGE_KEY_PREP = "job_dashboard_prep_v1";
