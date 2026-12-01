import { ActionItem, AppliedJob } from "../types";

export const LOCAL_API_BASE =
  typeof window !== "undefined" &&
  (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost")
    ? ""
    : "http://127.0.0.1:3847";

export const isGmailItem = (item: ActionItem) =>
  item.portal.toLowerCase().includes("gmail") || item.id.startsWith("gmail-");

export const canonicalUrl = (url: string) => {
  if (!url) return "";
  const li = url.match(/linkedin\.com\/(?:comm\/)?jobs\/view\/(\d+)/);
  if (li) return `https://www.linkedin.com/jobs/view/${li[1]}/`;
  const ind = url.match(/indeed\.com\/.*[?&]jk=([a-zA-Z0-9]+)/);
  if (ind) return `https://in.indeed.com/viewjob?jk=${ind[1]}`;
  return url.split("?")[0].replace(/\/+$/, "");
};

export const normalizeCompany = (company: string) =>
  (company || "")
    .split("—")[0]
    .split(" - ")[0]
    .toLowerCase()
    .replace(/\b(pvt\.?|private|ltd\.?|limited|inc\.?|llp|technologies|technology|solutions|services|india)\b/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

export const normalizeTitle = (title: string) =>
  (title || "")
    .toLowerCase()
    .replace(/react\.js|reactjs/g, "react")
    .replace(/next\.js/g, "nextjs")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

export const companyTitleKey = (company: string, title: string) =>
  `${normalizeCompany(company)}::${normalizeTitle(title)}`;

export const addDays = (dateStr: string, days: number) => {
  const d = new Date(dateStr);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};

export const buildFollowUpPitch = (item: ActionItem) => {
  const firstName = item.company.includes("—")
    ? item.company.split("—")[1].trim().split(" ")[0]
    : "there";
  return `Hi ${firstName}, following up on my application for ${item.title}. I have 3.5+ yrs in React/Next.js/TypeScript and 0-day notice. Happy to share my resume again!`;
};

export const buildReferralUrl = (company: string) =>
  `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(
    `${company} Frontend Engineering Manager OR SDE-2`
  )}`;

export const buildReferralPitch = (job: AppliedJob) =>
  `Hi, I noticed an opening for ${job.title} at ${job.company}. I have 3.5+ yrs in React.js, Next.js & TypeScript (0-day notice). Would you be open to referring me?`;

export const buildGmailComposeUrl = (to: string, subject: string, body: string) =>
  `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(to)}&su=${encodeURIComponent(
    subject
  )}&body=${encodeURIComponent(body)}`;

export const buildOutreachEmail = (item: ActionItem) => {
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

export const buildInterestAnswer = (item: ActionItem) =>
  `I'm excited about ${item.company}'s product-focused engineering culture and the opportunity to take high ownership on ${item.title}. I enjoy working in fast-paced teams where clean frontend architecture and great UX directly impact users, and I'm available to join immediately (0 days notice).`;

export const buildGoodFitAnswer = (item: ActionItem) =>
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
  const roleRegex =
    /(?:Senior\s+|Jr\.?\s+|Lead\s+)?(?:React\.?js|Next\.?js|Frontend|Front-End|Front End|Full[- ]?Stack|MERN|UI)\s+(?:Developer|Engineer|Architect|Specialist)/i;
  const m = text.match(roleRegex);
  if (m) return m[0].trim();
  const firstLine = text.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || "React.js / Frontend Developer";
  const cleaned = firstLine.replace(/^(we are hiring|hiring|urgent requirement|looking for)[:\s-]*/i, "").trim();
  return cleaned.length > 60 ? cleaned.slice(0, 60) + "..." : cleaned;
}

export function analyzeHiringPost(raw: string, existingUrls: Set<string>) {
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
  const stackText = matchedSkills.length > 0 ? matchedSkills.join(", ") : "React.js, Next.js, TypeScript";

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
  const locNote = locMatch ? ` and am ready for ${locMatch[1]}` : "";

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
