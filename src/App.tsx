import { useEffect, useMemo, useState } from "react";
import {
  Archive,
  BarChart3,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Clock,
  Copy,
  ExternalLink,
  GitBranch,
  Inbox,
  LayoutDashboard,
  Mail,
  RefreshCw,
  RotateCcw,
  Search,
  Terminal,
  UserPlus,
  XCircle,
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
  closed_jobs: ActionItem[];
  posts_queue: PostItem[];
  updated_at: string;
}

type NavTab = "overview" | "queues" | "followups" | "applied" | "prep";

const JOB_STATUSES = [
  "Submitted",
  "Outreach Sent",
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

const DAILY_TASKS = [
  {
    id: "task-naukri-bump",
    time: "8:00 AM • Morning",
    title: "Bump Naukri Profile & Apply (5–10 jobs)",
    desc: "Save headline on Naukri so you rank #1 in recruiter searches.",
  },
  {
    id: "task-instahyre-hirist",
    time: "8:30 AM • Morning",
    title: "Run Instahyre & Hirist 1-Click Apply",
    desc: "Apply to fresh matching React.js / Next.js / Frontend roles.",
  },
  {
    id: "task-linkedin-apply",
    time: "9:00 AM • Morning",
    title: "LinkedIn Easy Apply (10–15/day max)",
    desc: "Filter Past Week; skip unverified custom questions.",
  },
  {
    id: "task-outreach",
    time: "2:00 PM • Midday",
    title: "Send Direct Outreach & Cold Emails",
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
    time: "8:00 PM • Evening",
    title: "5-Comment Loop + Niche Post & GitHub Sync",
    desc: "Comment on 5 EM/Founder posts, post today's insight, sync.",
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
    label: "Greenhouse (India)",
    url: "https://www.google.com/search?q=site:boards.greenhouse.io+%22React%22+(%22India%22+OR+%22Bengaluru%22+OR+%22Remote%22)",
  },
  {
    label: "Lever (India)",
    url: "https://www.google.com/search?q=site:jobs.lever.co+%22Frontend%22+%22React%22+(%22India%22+OR+%22Remote%22)",
  },
  {
    label: "Ashby (React)",
    url: "https://www.google.com/search?q=site:jobs.ashbyhq.com+(%22React%22+OR+%22Next.js%22)+%22India%22",
  },
  { label: "YC Startups", url: "https://www.workatastartup.com/jobs?query=React" },
  { label: "Himalayas", url: "https://himalayas.app/jobs/react" },
  { label: "RemoteOK", url: "https://remoteok.com/remote-react-jobs" },
  { label: "Arc.dev", url: "https://arc.dev/remote-jobs/reactjs" },
  {
    label: "5-Comment Loop",
    url: "https://www.linkedin.com/search/results/content/?keywords=%22Frontend%22%20OR%20%22React%22%20%22hiring%22&datePosted=%22past-24h%22",
  },
];

const STORAGE_KEY_FOLLOWUPS = "job_dashboard_followups_v1";
const STORAGE_KEY_APPLIED = "job_dashboard_applied_v1";
const STORAGE_KEY_CLOSED_JOBS = "job_dashboard_closed_jobs_v1";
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

const normalizeCompany = (company: string) =>
  (company || "")
    .split("—")[0]
    .split(" - ")[0]
    .toLowerCase()
    .replace(/\b(pvt\.?|private|ltd\.?|limited|inc\.?|llp|technologies|technology|solutions|services|india)\b/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

const normalizeTitle = (title: string) =>
  (title || "")
    .toLowerCase()
    .replace(/react\.js|reactjs/g, "react")
    .replace(/next\.js/g, "nextjs")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

const companyTitleKey = (company: string, title: string) =>
  `${normalizeCompany(company)}::${normalizeTitle(title)}`;

const LOCAL_API_BASE =
  typeof window !== "undefined" &&
  (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost")
    ? ""
    : "http://127.0.0.1:3847";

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

const buildOutreachEmail = (item: ActionItem) => {
  const firstName = item.company.includes("—")
    ? item.company.split("—")[1].trim().split(" ")[0]
    : "Hiring Team";
  const companyName = item.company.includes("—")
    ? item.company.split("—")[0].trim()
    : item.company;
  const plain = `Hi ${firstName},\n\nI saw your hiring post for ${item.title} at ${companyName}. I bring 3.5+ years of production experience in React.js, Next.js, TypeScript, Redux Toolkit, and TanStack Query.\n\nI am available immediately (0 days notice). My resume is attached below. Looking forward to hearing from you!\n\nBest regards,\nAbhishek Anand\n+91-8839617601 | abhishek.anand.7601@gmail.com\nPortfolio: https://dev-abhishekanand.github.io/\nLinkedIn: https://www.linkedin.com/in/abhishekreactdeveloper/`;
  const html = `<p>Hi ${firstName},</p>
<p>I saw your hiring post for <strong>${item.title}</strong> at ${companyName}. I bring <strong>3.5+ years of production experience</strong> in React.js, Next.js, TypeScript, Redux Toolkit, and TanStack Query.</p>
<p>I am available <strong>immediately (0 days notice)</strong>. My resume is attached below. Looking forward to hearing from you!</p>
<p>Best regards,<br>
<strong>Abhishek Anand</strong><br>
+91-8839617601 | <a href="mailto:abhishek.anand.7601@gmail.com">abhishek.anand.7601@gmail.com</a><br>
Portfolio: <a href="https://dev-abhishekanand.github.io/">https://dev-abhishekanand.github.io/</a><br>
LinkedIn: <a href="https://www.linkedin.com/in/abhishekreactdeveloper/">https://www.linkedin.com/in/abhishekreactdeveloper/</a></p>`;
  const subject = `Application for ${item.title} | Immediate Joiner (3.5+ Yrs React/Next.js)`;
  return { subject, plain, html };
};

const buildInterestAnswer = (item: ActionItem) =>
  `I'm excited about ${item.company}'s product-focused engineering culture and the opportunity to take high ownership on ${item.title}. I enjoy working in fast-paced teams where clean frontend architecture and great UX directly impact users, and I'm available to join immediately (0 days notice).`;

const buildGoodFitAnswer = (item: ActionItem) =>
  `I bring 3.5+ years of production experience building scalable SaaS and enterprise web apps with React.js, Next.js, TypeScript, Redux Toolkit, and TanStack Query. I've shipped apps for 10,000+ MAUs at 99.9% uptime, cut redundant API calls by 60%, improved Core Web Vitals from Poor to Good, and built real-time WebSocket dashboards—and I can join immediately (0 days notice).`;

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

function extractCompanyAndName(text: string, email: string) {
  let firstName = "Hiring Team";
  let company = "";

  if (email) {
    const [local, domain] = email.split("@");
    const genericLocals = /^(hr|jobs|careers|career|talent|recruitment|recruiting|techrecruiter|info|hello|contact|apply|admin|support)$/i;
    const cleanLocal = local.split(/[._-]/)[0];
    if (cleanLocal && !genericLocals.test(cleanLocal) && cleanLocal.length >= 2) {
      firstName = cleanLocal.charAt(0).toUpperCase() + cleanLocal.slice(1).toLowerCase();
    }
    const freeDomains = /^(gmail|yahoo|outlook|hotmail|icloud|protonmail|rediffmail)\./i;
    if (domain && !freeDomains.test(domain)) {
      const baseDomain = domain.split(".")[0];
      company = baseDomain.charAt(0).toUpperCase() + baseDomain.slice(1);
    }
  }

  const atMatch = text.match(/(?:at|@|company\s*[:|-])\s*([A-Z][A-Za-z0-9&.\s]{2,32})/i);
  if (atMatch && !atMatch[1].includes(".com")) {
    const cand = atMatch[1].split(/[,\n|•(]/)[0].trim();
    if (cand.length >= 2 && cand.length <= 35 && !/^(react|next|frontend|india|remote)/i.test(cand)) {
      company = cand;
    }
  }

  return { firstName, company: company || "your team" };
}

function extractCleanRole(text: string) {
  const roleRegex = /(?:Senior\s+|Jr\.?\s+|Lead\s+)?(?:React\.?js|Next\.?js|Frontend|Front-End|Front End|Full[- ]?Stack|MERN|UI)\s+(?:Developer|Engineer|Architect|Specialist)/i;
  const m = text.match(roleRegex);
  if (m) return m[0].trim();
  const firstLine = text.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || "React.js / Frontend Developer";
  const cleaned = firstLine.replace(/^(we are hiring|hiring|urgent requirement|looking for)[:\s-]*/i, "").trim();
  return cleaned.length > 60 ? cleaned.slice(0, 60) + "..." : cleaned;
}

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
  const roleGuess = extractCleanRole(text);

  const expMatch = text.match(/(\d+)\s*\+?\s*(?:years|yrs)/i);
  const minExp = expMatch ? parseInt(expMatch[1], 10) : null;
  const highExpWarning = minExp !== null && minExp >= 6;

  const primaryUrl = urlMatches[0] || "";
  const primaryEmail = emailMatches[0] || "";
  const isDuplicate = primaryUrl ? existingUrls.has(canonicalUrl(primaryUrl)) : false;

  const { firstName, company } = extractCompanyAndName(text, primaryEmail);
  const asksDetails = /(total\s*exp|relevant\s*exp|current\s*city|current\s*location|notice\s*period|ctc|preferred\s*location)/i.test(text);

  const stackText =
    matchedSkills.length > 0 ? matchedSkills.join(", ") : "React.js, Next.js, TypeScript";

  // Tailor 1-2 specific proof points directly to what the pasted JD emphasizes
  const highlights: string[] = [];
  if (/perf|cwv|core web vitals|lighthouse|optimi|speed|latency|bundle/i.test(text)) {
    highlights.push("cut redundant API calls by 60% with TanStack Query caching and improved Core Web Vitals from Poor to Good");
  }
  if (/websocket|real[- ]?time|live|stream|dashboard|iot|chart/i.test(text)) {
    highlights.push("built real-time WebSocket dashboards (500+ live devices) reducing load time by 32%");
  }
  if (/grid|table|excel|dataset|handsontable/i.test(text)) {
    highlights.push("engineered a 10,000+ cell Excel-like React data grid with debounced state and multi-user sync");
  }
  if (/storybook|design system|component librar|reusable|ui librar/i.test(text)) {
    highlights.push("created a 35+ component Storybook library adopted across 3 teams, speeding up delivery by 28%");
  }
  if (/next\.?js|ssr|ssg|app router|seo/i.test(text)) {
    highlights.push("shipped production Next.js (App Router, SSR/SSG) and React 18/19 apps serving 10,000+ MAUs");
  }
  if (/graphql|apollo|rbac|multi[- ]?tenant/i.test(text)) {
    highlights.push("implemented schema-first GraphQL/REST integrations and multi-tenant RBAC for 1,000+ live projects");
  }
  if (/test|jest|playwright|qa|ci\/cd|quality/i.test(text)) {
    highlights.push("reduced UI defects by 20% with Jest & React Testing Library and cut PR bug rates by 40%");
  }
  if (highlights.length === 0) {
    highlights.push("shipped production React.js/Next.js SaaS applications serving 10,000+ MAUs with clean, scalable architecture");
  }
  const tailoredProof = highlights.slice(0, 2).join(" and ");

  const locMatch = text.match(/\b(remote|bengaluru|bangalore|pune|hyderabad|noida|gurgaon|gurugram|delhi\s*ncr|mumbai)\b/i);
  const locNote = locMatch
    ? ` and am ready for ${locMatch[1]}`
    : "";

  const detailsPlain = asksDetails
    ? `\n\nCandidate Details:\n• Total Experience: 3.5+ years\n• Relevant React.js / Next.js Experience: 3.5+ years\n• Current City: Noida (Open to Remote / Relocate)\n• Notice Period: Immediate Joiner (0 days)\n• Current CTC: 7 LPA | Expected CTC: ~12 LPA (Negotiable)`
    : "";
  const detailsHtml = asksDetails
    ? `<p><strong>Candidate Details:</strong><br>• Total Experience: 3.5+ years<br>• Relevant React.js / Next.js Experience: 3.5+ years<br>• Current City: Noida (Open to Remote / Relocate)<br>• Notice Period: Immediate Joiner (0 days)<br>• Current CTC: 7 LPA | Expected CTC: ~12 LPA (Negotiable)</p>`
    : "";

  const htmlEmail = `<p>Hi ${firstName},</p>
<p>I saw your hiring post for <strong>${roleGuess}</strong>${company !== "your team" ? ` at ${company}` : ""}. With <strong>3.5+ years of production experience</strong> in ${stackText}, I recently ${tailoredProof}.</p>
<p>I am available <strong>immediately (0 days notice)</strong>${locNote}. My resume is attached below—would love to connect and discuss how I can contribute to your team!</p>${detailsHtml}
<p>Best regards,<br>
<strong>Abhishek Anand</strong><br>
+91-8839617601 | <a href="mailto:abhishek.anand.7601@gmail.com">abhishek.anand.7601@gmail.com</a><br>
Portfolio: <a href="https://dev-abhishekanand.github.io/">https://dev-abhishekanand.github.io/</a><br>
LinkedIn: <a href="https://www.linkedin.com/in/abhishekreactdeveloper/">https://www.linkedin.com/in/abhishekreactdeveloper/</a></p>`;

  const plainEmail = `Hi ${firstName},\n\nI saw your hiring post for ${roleGuess}${company !== "your team" ? ` at ${company}` : ""}. With 3.5+ years of production experience in ${stackText}, I recently ${tailoredProof}.\n\nI am available immediately (0 days notice)${locNote}. My resume is attached below—would love to connect and discuss how I can contribute to your team!${detailsPlain}\n\nBest regards,\nAbhishek Anand\n+91-8839617601 | abhishek.anand.7601@gmail.com\nPortfolio: https://dev-abhishekanand.github.io/\nLinkedIn: https://www.linkedin.com/in/abhishekreactdeveloper/`;

  const dmPitch = `Hi ${firstName === "Hiring Team" ? "there" : firstName}, saw your ${roleGuess.slice(0, 32)} post${company !== "your team" ? ` at ${company}` : ""}. 3.5+ yrs in ${stackText.slice(0, 35)} with 0-day notice. Let's connect!`.slice(0, 200);

  return {
    emails: emailMatches,
    urls: urlMatches,
    primaryEmail,
    primaryUrl,
    firstName,
    company,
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
    closed_jobs: [],
    posts_queue: [],
    updated_at: "Loading...",
  });
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [queueFilter, setQueueFilter] = useState<"gmail" | "outreach" | "apply" | "closed">("gmail");
  const [isLocalBackend, setIsLocalBackend] = useState(false);
  const [jobSearch, setJobSearch] = useState("");
  const [portalFilter, setPortalFilter] = useState("All");
  const [pasteText, setPasteText] = useState("");
  const [autoAddPaste, setAutoAddPaste] = useState(false);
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

        const localFollowups: ActionItem[] = JSON.parse(
          localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]"
        );
        const localApplied: AppliedJob[] = JSON.parse(
          localStorage.getItem(STORAGE_KEY_APPLIED) || "[]"
        );
        const localClosedJobs: ActionItem[] = JSON.parse(
          localStorage.getItem(STORAGE_KEY_CLOSED_JOBS) || "[]"
        );
        const closedIds: string[] = JSON.parse(localStorage.getItem(STORAGE_KEY_CLOSED) || "[]");
        const savedStatuses: Record<string, string> = JSON.parse(
          localStorage.getItem(STORAGE_KEY_STATUS) || "{}"
        );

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
          mergedApplied
            .map((a) => canonicalUrl(a.url))
            .filter((u) => u && !u.includes("instahyre.com/candidate/opportunities"))
        );
        const appliedKeys = new Set(
          mergedApplied.map((a) => companyTitleKey(a.company, a.title))
        );

        const action_queue = rawQueue.filter((item) => {
          if (item.done || movedIds.has(item.id)) return false;
          if (appliedUrls.has(canonicalUrl(item.url))) return false;
          return !appliedKeys.has(companyTitleKey(item.company, item.title));
        });
        const mergedFollowups = [...rawFollowups];
        for (const lf of localFollowups) {
          if (
            !mergedFollowups.some(
              (f) => f.id === lf.id || companyTitleKey(f.company, f.title) === companyTitleKey(lf.company, lf.title)
            )
          ) {
            mergedFollowups.push(lf);
          }
        }
        const followup_queue = mergedFollowups.filter((f) => !closedIds.includes(f.id));
        const applied_jobs = mergedApplied.map((job) => ({
          ...job,
          status: savedStatuses[`${job.url}::${job.title}`] || job.status,
        }));

        const mergedClosedJobs = [...rawClosedJobs];
        for (const lc of localClosedJobs) {
          if (!mergedClosedJobs.some((c) => c.id === lc.id)) mergedClosedJobs.push(lc);
        }

        setState({
          applied_jobs,
          action_queue,
          followup_queue,
          closed_jobs: mergedClosedJobs,
          posts_queue,
          updated_at: "GitHub Pages",
        });
      } catch {
        setState((prev) => ({ ...prev, updated_at: "Offline" }));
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

  const copyText = async (text: string) => {
    await navigator.clipboard.writeText(text);
    notify("Copied to clipboard!");
  };

  const runCmd = async (command: string) => {
    if (isLocalBackend) {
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
      return;
    }

    notify("Run start_dashboard.bat locally for CMD commands.");
  };

  const handleHiringPostsClick = () => {
    setActiveTab("queues");
    setQueueFilter("outreach");
    runCmd("open_linkedin_posts");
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
    const moved: ActionItem = {
      ...item,
      done: true,
      completed_at: today,
      follow_up_due: addDays(today, 3),
    };
    const newApplied: AppliedJob = {
      portal: item.type === "outreach" ? "Direct Outreach" : item.portal,
      title: item.title,
      company: item.company,
      location: item.location || "",
      url: canonicalUrl(item.url) || item.url,
      status: item.type === "outreach" ? "Outreach Sent" : "Submitted",
      date: today,
    };

    const localFollowups: ActionItem[] = JSON.parse(
      localStorage.getItem(STORAGE_KEY_FOLLOWUPS) || "[]"
    );
    localStorage.setItem(STORAGE_KEY_FOLLOWUPS, JSON.stringify([...localFollowups, moved]));

    const localApplied: AppliedJob[] = JSON.parse(
      localStorage.getItem(STORAGE_KEY_APPLIED) || "[]"
    );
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
    setState((prev) => ({
      ...prev,
      followup_queue: prev.followup_queue.filter((f) => f.id !== id),
    }));
    notify("Follow-up archived!");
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
    const localClosedJobs: ActionItem[] = JSON.parse(
      localStorage.getItem(STORAGE_KEY_CLOSED_JOBS) || "[]"
    );
    localStorage.setItem(STORAGE_KEY_CLOSED_JOBS, JSON.stringify([item, ...localClosedJobs]));
    setState((prev) => ({
      ...prev,
      action_queue: prev.action_queue.filter((i) => i.id !== id),
      closed_jobs: [item, ...prev.closed_jobs],
    }));
    notify("Moved to Not Accepting Applications");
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
    const res = await fetch(`${LOCAL_API_BASE}/api/draft/create`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        to: analyzed.primaryEmail,
        subject,
        html_body: analyzed.htmlEmail,
      }),
    });
    const data = await res.json();
    notify(
      data.ok
        ? `Gmail Draft created for ${analyzed.primaryEmail} (Resume attached)!`
        : `Error: ${data.output}`
    );
  };

  const handleAddAnalyzedToQueue = async (overrideText?: string) => {
    const target = overrideText ? analyzeHiringPost(overrideText, existingUrls) : analyzed;
    if (!target) return;
    const isOutreach = Boolean(target.primaryEmail) || !target.primaryUrl;
    const newItem: ActionItem = {
      id: `paste-${Date.now()}`,
      type: isOutreach ? "outreach" : "apply",
      portal: isOutreach ? "Direct Outreach (Pasted)" : "Pasted Apply Link",
      title: target.roleGuess,
      company:
        target.firstName !== "Hiring Team" && target.company !== "your team"
          ? `${target.company} — ${target.firstName}`
          : target.company,
      email: target.primaryEmail || null,
      url: target.primaryUrl || "https://www.linkedin.com/feed/",
      pitch: target.dmPitch,
      done: false,
    };
    if (isLocalBackend) {
      const res = await fetch(`${LOCAL_API_BASE}/api/queue/add`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item: newItem }),
      });
      const data = await res.json();
      notify(data.duplicate ? "Already in your tracker/queue!" : `Added to ${isOutreach ? "Direct Outreach" : "Portals & Links"}!`);
      loadState();
      setPasteText("");
      return;
    }
    setState((prev) => ({ ...prev, action_queue: [newItem, ...prev.action_queue] }));
    notify(`Added to ${isOutreach ? "Direct Outreach" : "Portals & Links"}!`);
    setPasteText("");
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

  const todayStr = new Date().toISOString().slice(0, 10);
  const dueFollowups = state.followup_queue.filter(
    (item) => !item.follow_up_due || item.follow_up_due <= todayStr
  );
  const scheduledFollowupsCount = state.followup_queue.length - dueFollowups.length;
  const visibleFollowups = showScheduledFollowups ? state.followup_queue : dueFollowups;

  const gmailItems = state.action_queue.filter(isGmailItem);
  const outreachItems = state.action_queue.filter((i) => i.type === "outreach");
  const portalItems = state.action_queue.filter((i) => i.type === "apply" && !isGmailItem(i));
  const activeQueueItems =
    queueFilter === "gmail"
      ? gmailItems
      : queueFilter === "outreach"
      ? outreachItems
      : queueFilter === "apply"
      ? portalItems
      : state.closed_jobs;

  const publishedPosts = state.posts_queue.filter((p) => p.status === "published").length;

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
    const isStartupPortal =
      item.portal.toLowerCase().includes("wellfound") ||
      item.portal.toLowerCase().includes("cutshort");
    const interestAnswer = isStartupPortal ? buildInterestAnswer(item) : "";
    const goodFitAnswer = isStartupPortal ? buildGoodFitAnswer(item) : "";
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
          <a className="card-link" href={item.url} target="_blank" rel="noreferrer" title={item.url}>
            {item.url}
          </a>
        </div>
        {isStartupPortal ? (
          <>
            <div>
              <div className="char-count" style={{ marginBottom: 3 }}>
                What interests you about {item.company}?
              </div>
              <div className="pitch-box">{interestAnswer}</div>
            </div>
            <div>
              <div className="char-count" style={{ marginBottom: 3 }}>
                Why I&apos;m a good fit for {item.title}:
              </div>
              <div className="pitch-box">{goodFitAnswer}</div>
            </div>
          </>
        ) : (
          item.pitch && (
            <div>
              <div className="pitch-box">{item.pitch}</div>
              {item.type === "outreach" && (
                <div className={`char-count ${isOverLimit ? "over" : ""}`}>
                  {pitchLen} / 200 chars (LinkedIn note limit)
                </div>
              )}
            </div>
          )
        )}
        <div className="actions">
          <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
            <ExternalLink size={13} /> Open &amp; {item.type === "outreach" ? "DM" : "Apply"}
          </a>
          {isStartupPortal ? (
            <>
              <button className="btn-ghost" onClick={() => copyText(interestAnswer)}>
                <Copy size={13} /> Copy Interest
              </button>
              <button className="btn-ghost" onClick={() => copyText(goodFitAnswer)}>
                <Copy size={13} /> Copy Good Fit
              </button>
            </>
          ) : (
            item.pitch && (
              <button className="btn-ghost" onClick={() => copyText(item.pitch!)}>
                <Copy size={13} /> Copy
              </button>
            )
          )}
          {item.email && (
            <button
              className="btn-amber"
              onClick={() => handleOpenOutreachGmail(item)}
              title="Creates Gmail Draft with Resume (Local) or opens formatted Gmail Compose"
            >
              <Mail size={13} /> Gmail
            </button>
          )}
          <button className="btn-green" onClick={() => markItemDone(item.id)}>
            <CheckCircle2 size={13} /> Done
          </button>
          <button className="btn-ghost" onClick={() => markNotAccepting(item.id)} title="Mark as no longer accepting applications">
            <XCircle size={13} /> Not Accepting
          </button>
        </div>
      </div>
    );
  };

  const TAB_TITLES: Record<NavTab, { title: string; sub: string }> = {
    overview: {
      title: "Overview & Daily Execution",
      sub: "Quick Paste analyzer, manual Things to Do, and your daily routine",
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

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <div className="brand">
            <div className="brand-title">
              <span className="brand-dot" />
              <span>CareerOS</span>
            </div>
            <div className="brand-sub">Abhishek Anand &bull; 0 Days Notice</div>
          </div>

          <nav className="nav-list">
            <button
              className={`nav-btn ${activeTab === "overview" ? "active" : ""}`}
              onClick={() => setActiveTab("overview")}
            >
              <span className="nav-btn-left">
                <LayoutDashboard size={16} /> Overview
              </span>
              <span className="nav-count">
                {routineDone.length}/{DAILY_TASKS.length}
              </span>
            </button>

            <button
              className={`nav-btn ${activeTab === "queues" ? "active" : ""}`}
              onClick={() => setActiveTab("queues")}
            >
              <span className="nav-btn-left">
                <Briefcase size={16} /> Job Queues
              </span>
              <span className="nav-count">{state.action_queue.length}</span>
            </button>

            <button
              className={`nav-btn ${activeTab === "followups" ? "active" : ""}`}
              onClick={() => setActiveTab("followups")}
            >
              <span className="nav-btn-left">
                <Clock size={16} /> Follow-Ups
              </span>
              <span className="nav-count">{dueFollowups.length}</span>
            </button>

            <button
              className={`nav-btn ${activeTab === "applied" ? "active" : ""}`}
              onClick={() => setActiveTab("applied")}
            >
              <span className="nav-btn-left">
                <BarChart3 size={16} /> Applied &amp; ROI
              </span>
              <span className="nav-count">{state.applied_jobs.length}</span>
            </button>

            <button
              className={`nav-btn ${activeTab === "prep" ? "active" : ""}`}
              onClick={() => setActiveTab("prep")}
            >
              <span className="nav-btn-left">
                <BookOpen size={16} /> Content &amp; Prep
              </span>
              <span className="nav-count">{prepDone.length}/12</span>
            </button>
          </nav>
        </div>

        <div className="sidebar-footer">
          <div>Mode: {isLocalBackend ? "Local (CMD Ready)" : state.updated_at}</div>
          <a href="https://dev-abhishekanand.github.io/" target="_blank" rel="noreferrer">
            Public Portfolio &rarr;
          </a>
        </div>
      </aside>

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
            <button className="btn-ghost" onClick={handleHiringPostsClick}>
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

        {activeTab === "overview" && (
          <>
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-val">{state.applied_jobs.length}</div>
                <div className="kpi-lbl">Total Jobs Applied</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-val">{gmailItems.length}</div>
                <div className="kpi-lbl">Gmail Alerts Pending</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-val">{dueFollowups.length}</div>
                <div className="kpi-lbl">
                  Follow-Ups Due ({scheduledFollowupsCount} scheduled)
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-val">
                  {routineDone.length} / {DAILY_TASKS.length}
                </div>
                <div className="kpi-lbl">Today&apos;s Routine</div>
              </div>
            </div>

            <div className="panel">
              <div className="section-head">
                <h2>Quick Paste &amp; Auto-Analyze Hiring Post</h2>
                <div className="filters">
                  <label className="sub" style={{ display: "flex", alignItems: "center", gap: 5, cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={autoAddPaste}
                      onChange={(e) => setAutoAddPaste(e.target.checked)}
                    />
                    Auto-Add to Queue on Paste
                  </label>
                  {pasteText && (
                    <button className="btn-ghost" onClick={() => setPasteText("")}>
                      Clear
                    </button>
                  )}
                </div>
              </div>
              <textarea
                className="paste-textarea"
                placeholder="Paste any LinkedIn post, WhatsApp/Telegram forward, company career link, or JD here..."
                value={pasteText}
                onChange={(e) => {
                  const val = e.target.value;
                  setPasteText(val);
                  if (autoAddPaste && val.trim().length > 20) {
                    const check = analyzeHiringPost(val, existingUrls);
                    if (check && !check.highExpWarning && !check.isDuplicate) {
                      handleAddAnalyzedToQueue(val);
                    }
                  }
                }}
              />
              {analyzed && (
                <div className="analysis-card">
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                    <span className="badge" style={{ marginBottom: 0 }}>
                      {analyzed.matchedSkills.length >= 2 ? "Strong Fit" : "Review Fit"} (
                      {analyzed.matchedSkills.length} skills)
                    </span>
                    {analyzed.highExpWarning && (
                      <span className="badge badge-due" style={{ marginBottom: 0 }}>
                        Asks {analyzed.minExp}+ yrs
                      </span>
                    )}
                    {analyzed.isDuplicate && (
                      <span className="badge badge-due" style={{ marginBottom: 0 }}>
                        Already Applied / Queued
                      </span>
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
                    {analyzed.primaryEmail
                      ? `Email: ${analyzed.emails.join(", ")}`
                      : "No email detected"}{" "}
                    &bull;{" "}
                    {analyzed.primaryUrl ? `Link: ${analyzed.primaryUrl}` : "No link detected"}
                  </div>
                  <div className="actions">
                    {analyzed.primaryUrl && (
                      <a
                        className="btn btn-primary"
                        href={analyzed.primaryUrl}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <ExternalLink size={13} /> Open &amp; Apply
                      </a>
                    )}
                    {analyzed.primaryEmail && (
                      <>
                        <button className="btn-amber" onClick={handleCreateGmailDraft}>
                          <Mail size={13} />{" "}
                          {isLocalBackend ? "Create Gmail Draft (with PDF)" : "Open Gmail Compose"}
                        </button>
                        <button className="btn-ghost" onClick={() => copyText(analyzed.plainEmail)}>
                          <Copy size={13} /> Copy Email
                        </button>
                      </>
                    )}
                    <button className="btn-green" onClick={() => handleAddAnalyzedToQueue()}>
                      <CheckCircle2 size={13} /> Add to Queue
                    </button>
                  </div>
                </div>
              )}
            </div>

            <div className="panel">
              <div className="section-head">
                <h2>Things to Do (Manual Actions)</h2>
                <span className="sub">
                  {todosDone.length} / {THINGS_TO_DO.length} done
                </span>
              </div>
              <div className="cheat-sheet">
                <div>
                  <strong>Call Cheat-Sheet:</strong> 3.5+ yrs React.js, Next.js, TypeScript &bull;{" "}
                  <strong>0 Days Notice</strong> &bull; Current: <strong>7 LPA</strong> &bull;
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
                      <div className="actions">
                        {t.url && (
                          <a className="btn btn-primary" href={t.url} target="_blank" rel="noreferrer">
                            <ExternalLink size={13} /> {t.btnText}
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="panel">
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
                    <label
                      key={t.id}
                      className={`row-item ${checked ? "done" : ""}`}
                      style={{ cursor: "pointer" }}
                    >
                      <div className="row-left">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleRoutine(t.id)}
                        />
                        <span className="routine-time">{t.time}</span>
                        <div className="row-text">
                          <span className="row-title">{t.title}</span>
                          <span className="row-desc">— {t.desc}</span>
                        </div>
                      </div>
                    </label>
                  );
                })}
              </div>
            </div>
          </>
        )}

        {activeTab === "queues" && (
          <>
            <div className="panel">
              <div className="section-head">
                <h2>Direct ATS &amp; Global Remote Boards</h2>
                <button
                  className="btn-ghost"
                  onClick={() => runCmd("open_linkedin_settings")}
                >
                  <Terminal size={13} /> LinkedIn Resume Settings
                </button>
              </div>
              <div className="toolbar">
                {ATS_LINKS.map((ats) => (
                  <a
                    key={ats.label}
                    className="btn btn-ghost"
                    href={ats.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <ExternalLink size={13} /> {ats.label}
                  </a>
                ))}
              </div>
            </div>

            <div className="section-head">
              <div className="filters">
                <button
                  className={`btn-ghost ${queueFilter === "gmail" ? "active" : ""}`}
                  onClick={() => setQueueFilter("gmail")}
                >
                  Gmail Job Section ({gmailItems.length})
                </button>
                <button
                  className={`btn-ghost ${queueFilter === "outreach" ? "active" : ""}`}
                  onClick={() => setQueueFilter("outreach")}
                >
                  Direct Outreach ({outreachItems.length})
                </button>
                <button
                  className={`btn-ghost ${queueFilter === "apply" ? "active" : ""}`}
                  onClick={() => setQueueFilter("apply")}
                >
                  Portals &amp; Links ({portalItems.length})
                </button>
                <button
                  className={`btn-ghost ${queueFilter === "closed" ? "active" : ""}`}
                  onClick={() => setQueueFilter("closed")}
                >
                  Not Accepting ({state.closed_jobs.length})
                </button>
              </div>
            </div>

            <div className="grid">
              {activeQueueItems.length === 0 ? (
                <div className="sub">No items in this section.</div>
              ) : queueFilter === "closed" ? (
                state.closed_jobs.map((item) => (
                  <div key={item.id} className="card done">
                    <div>
                      <span className="badge badge-due">{item.portal} &bull; NOT ACCEPTING</span>
                      <div className="card-title">{item.title}</div>
                      <div className="card-meta">{item.company}</div>
                      <a className="card-link" href={item.url} target="_blank" rel="noreferrer">
                        {item.url}
                      </a>
                    </div>
                  </div>
                ))
              ) : (
                activeQueueItems.map(renderCard)
              )}
            </div>
          </>
        )}

        {activeTab === "followups" && (
          <>
            <div className="section-head">
              <h2>
                {dueFollowups.length} Due Today &bull; {scheduledFollowupsCount} Scheduled (+3 Days)
              </h2>
              {scheduledFollowupsCount > 0 && (
                <button
                  className="btn-ghost"
                  onClick={() => setShowScheduledFollowups((v) => !v)}
                >
                  {showScheduledFollowups
                    ? "Show Due Only"
                    : `Show Scheduled (${scheduledFollowupsCount})`}
                </button>
              )}
            </div>
            <div className="grid">
              {visibleFollowups.length === 0 ? (
                <div className="panel sub">
                  {scheduledFollowupsCount > 0
                    ? `No follow-ups due today (${scheduledFollowupsCount} scheduled for +3 days).`
                    : "No follow-ups queued yet—click Done on any job or outreach card to track it here."}
                </div>
              ) : (
                visibleFollowups.map((item) => {
                  const isDue = item.follow_up_due ? item.follow_up_due <= todayStr : false;
                  const followPitch = buildFollowUpPitch(item);
                  return (
                    <div key={item.id} className="card">
                      <div>
                        <span className={`badge ${isDue ? "badge-due" : "badge-wait"}`}>
                          <Clock size={11} />
                          {isDue
                            ? "DUE FOR FOLLOW-UP"
                            : `Follow-up: ${item.follow_up_due || "in 3 days"}`}
                        </span>
                        <div className="card-title">{item.title}</div>
                        <div className="card-meta">
                          {item.company} &bull; Sent: {item.completed_at || todayStr}
                        </div>
                        <a
                          className="card-link"
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          title={item.url}
                        >
                          {item.url}
                        </a>
                      </div>
                      <div className="pitch-box">{followPitch}</div>
                      <div className="actions">
                        <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
                          <ExternalLink size={13} /> Open
                        </a>
                        <button className="btn-ghost" onClick={() => copyText(followPitch)}>
                          <Copy size={13} /> Copy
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
                            <Mail size={13} /> Gmail
                          </a>
                        )}
                        <button className="btn-green" onClick={() => closeFollowUp(item.id)}>
                          <Archive size={13} /> Archive
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}

        {activeTab === "applied" && (
          <>
            <div className="kpi-grid">
              {channelRoi.map((c) => (
                <div key={c.portal} className="kpi-card">
                  <div className="kpi-val">
                    {c.callbacks} / {c.total} ({c.rate}%)
                  </div>
                  <div className="kpi-lbl">{c.portal} Callbacks</div>
                </div>
              ))}
            </div>

            <div className="section-head">
              <input
                type="text"
                className="search-input"
                placeholder="Search role, company, location..."
                value={jobSearch}
                onChange={(e) => setJobSearch(e.target.value)}
              />
              <div className="filters">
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

            <div className="table-wrap">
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
                        <div className="actions">
                          <a
                            className="btn btn-ghost"
                            style={{ padding: "4px 8px", fontSize: "0.74rem" }}
                            href={buildReferralUrl(j.company)}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <UserPlus size={12} /> Find
                          </a>
                          <button
                            className="btn-ghost"
                            style={{ padding: "4px 8px", fontSize: "0.74rem" }}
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
            </div>
          </>
        )}

        {activeTab === "prep" && (
          <>
            <div className="panel">
              <div className="section-head">
                <h2>Interview Prep Hub ({prepDone.length} / 12)</h2>
                <span className="sub">3–4 YOE Indian Frontend Rounds</span>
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
            </div>

            <div className="section-head">
              <h2>
                7-Day Niche LinkedIn Posts ({publishedPosts} / {state.posts_queue.length} Published)
              </h2>
            </div>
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
          </>
        )}
      </main>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
