import { useMemo, useState } from "react";
import { CheckCircle2, Copy, ExternalLink, Mail, RefreshCw, RotateCcw } from "lucide-react";
import { DAILY_TASKS, THINGS_TO_DO } from "../data/constants";
import { ActionItem, CatchUpState } from "../types";
import { analyzeHiringPost, buildGmailComposeUrl, LOCAL_API_BASE } from "../utils/jobHelpers";

interface OverviewTabProps {
  appliedCount: number;
  gmailCount: number;
  dueFollowupsCount: number;
  scheduledFollowupsCount: number;
  routineDone: string[];
  todosDone: string[];
  existingUrls: Set<string>;
  isLocalBackend: boolean;
  catchupState?: CatchUpState;
  catchupRunning?: boolean;
  onRunCatchup: () => void;
  onRunCmd: (cmd: string) => void;
  onToggleRoutine: (id: string) => void;
  onResetRoutine: () => void;
  onToggleTodo: (id: string) => void;
  onCopy: (text: string) => void;
  onNotify: (msg: string) => void;
  onAddQueueItem: (item: ActionItem, isOutreach: boolean) => Promise<void>;
}

export default function OverviewTab({
  appliedCount,
  gmailCount,
  dueFollowupsCount,
  scheduledFollowupsCount,
  routineDone,
  todosDone,
  existingUrls,
  isLocalBackend,
  catchupState,
  catchupRunning,
  onRunCatchup,
  onRunCmd,
  onToggleRoutine,
  onResetRoutine,
  onToggleTodo,
  onCopy,
  onNotify,
  onAddQueueItem,
}: OverviewTabProps) {
  const [pasteText, setPasteText] = useState("");
  const [autoAddPaste, setAutoAddPaste] = useState(false);

  // [React Concept — useMemo]
  // Runs regex/NLP JD analysis only when `pasteText` or `existingUrls` changes,
  // avoiding re-running regex matching when checkboxes or unrelated props update.
  const analyzed = useMemo(
    () => analyzeHiringPost(pasteText, existingUrls),
    [pasteText, existingUrls]
  );

  const handleCreateGmailDraft = async () => {
    if (!analyzed?.primaryEmail) return;
    const subject = `Application for ${analyzed.roleGuess} | Immediate Joiner (3.5+ Yrs React/Next.js)`;
    if (!isLocalBackend) {
      window.open(
        buildGmailComposeUrl(analyzed.primaryEmail, subject, analyzed.plainEmail),
        "_blank",
        "noopener,noreferrer"
      );
      onNotify("Opened Gmail Compose! Attach Abhishek_Anand_Frontend_Resume.pdf from Downloads.");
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
    onNotify(
      data.ok
        ? `Gmail Draft created for ${analyzed.primaryEmail} (Resume attached)!`
        : `Error: ${data.output}`
    );
  };

  const handleAdd = async (overrideText?: string) => {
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
    await onAddQueueItem(newItem, isOutreach);
    setPasteText("");
  };

  return (
    <>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-val">{appliedCount}</div>
          <div className="kpi-lbl">Total Jobs Applied</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-val">{gmailCount}</div>
          <div className="kpi-lbl">Gmail Alerts Pending</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-val">{dueFollowupsCount}</div>
          <div className="kpi-lbl">Follow-Ups Due ({scheduledFollowupsCount} scheduled)</div>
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
          <h2>Auto Catch-Up &amp; Missed Wave Runner</h2>
          <div className="actions">
            {catchupState?.pending_browser_waves && catchupState.pending_browser_waves.length > 0 && (
              <button className="btn-amber" onClick={() => onRunCmd("open_overdue_portals")}>
                <ExternalLink size={13} /> Open Overdue Portals
              </button>
            )}
            <button className="btn-primary" disabled={Boolean(catchupRunning)} onClick={onRunCatchup}>
              <RefreshCw size={13} /> {catchupRunning ? "Running Catch-Up..." : "Run Catch-Up Now"}
            </button>
          </div>
        </div>
        <div className="sub">
          {catchupState?.pending_browser_waves && catchupState.pending_browser_waves.length > 0
            ? `Overdue browser waves: ${catchupState.pending_browser_waves
                .map((w) => `${w.time} (${w.label})`)
                .join(" • ")}. Click "Run Catch-Up Now" for Gmail sync, 7-board scraping & cold-email drafts, or "Open Overdue Portals" to apply.`
            : `Last catch-up check: ${catchupState?.last_checked || "Ready"} • Runs automatically on startup or click.`}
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
                handleAdd(val);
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
              {analyzed.primaryEmail ? `Email: ${analyzed.emails.join(", ")}` : "No email detected"} &bull;{" "}
              {analyzed.primaryUrl ? `Link: ${analyzed.primaryUrl}` : "No link detected"}
            </div>
            <div className="actions">
              {analyzed.primaryUrl && (
                <a className="btn btn-primary" href={analyzed.primaryUrl} target="_blank" rel="noreferrer">
                  <ExternalLink size={13} /> Open &amp; Apply
                </a>
              )}
              {analyzed.primaryEmail && (
                <>
                  {/* [JS/JSX Concept — Ternary operator `? :`] chooses between two mutually exclusive UI labels */}
                  <button className="btn-amber" onClick={handleCreateGmailDraft}>
                    <Mail size={13} /> {isLocalBackend ? "Create Gmail Draft (with PDF)" : "Open Gmail Compose"}
                  </button>
                  <button className="btn-ghost" onClick={() => onCopy(analyzed.plainEmail)}>
                    <Copy size={13} /> Copy Email
                  </button>
                </>
              )}
              <button className="btn-green" onClick={() => handleAdd()}>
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
            <strong>0 Days Notice</strong> &bull; Current: <strong>7 LPA</strong> &bull; Expected:{" "}
            <strong>~12 LPA (Negotiable)</strong>
          </div>
          <button
            className="btn-ghost"
            onClick={() =>
              onCopy(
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
                  <input type="checkbox" checked={done} onChange={() => onToggleTodo(t.id)} />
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
          <h2>Day-to-Day Tasks (50/Day Naukri + Outreach Cadence)</h2>
          <button className="btn-ghost" onClick={onResetRoutine}>
            <RotateCcw size={13} /> Reset Today
          </button>
        </div>
        <div className="vertical-list">
          {DAILY_TASKS.map((t) => {
            const checked = routineDone.includes(t.id);
            return (
              <label key={t.id} className={`row-item ${checked ? "done" : ""}`} style={{ cursor: "pointer" }}>
                <div className="row-left">
                  <input type="checkbox" checked={checked} onChange={() => onToggleRoutine(t.id)} />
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
  );
}
