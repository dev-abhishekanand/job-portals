import { useState } from "react";
import { CheckCircle2, Copy, ExternalLink, Mail, RefreshCw, Terminal, XCircle } from "lucide-react";
import { ATS_LINKS } from "../data/constants";
import { ActionItem } from "../types";
import { buildGoodFitAnswer, buildInterestAnswer, isGmailItem } from "../utils/jobHelpers";

interface QueuesTabProps {
  actionQueue: ActionItem[];
  closedJobs: ActionItem[];
  queueFilter: "gmail" | "outreach" | "apply" | "closed";
  isLocalBackend: boolean;
  scrapingPortal: string | null;
  onChangeFilter: (f: "gmail" | "outreach" | "apply" | "closed") => void;
  onScrapePortals: (portal: string) => void;
  onDraftAllOutreach: () => void;
  onRunCmd: (cmd: string) => void;
  onCopy: (text: string) => void;
  onOpenOutreachGmail: (item: ActionItem) => void;
  onMarkDone: (id: string) => void;
  onMarkNotAccepting: (id: string) => void;
}

export default function QueuesTab({
  actionQueue,
  closedJobs,
  queueFilter,
  isLocalBackend,
  scrapingPortal,
  onChangeFilter,
  onScrapePortals,
  onDraftAllOutreach,
  onRunCmd,
  onCopy,
  onOpenOutreachGmail,
  onMarkDone,
  onMarkNotAccepting,
}: QueuesTabProps) {
  const [portalFilter, setPortalFilter] = useState<string>("All");

  // [JS Array Method — .filter()] partitions the single `actionQueue` into focused sub-tabs
  const gmailItems = actionQueue.filter(isGmailItem);
  const outreachItems = actionQueue.filter((i) => i.type === "outreach");
  const allPortalItems = actionQueue.filter((i) => i.type === "apply" && !isGmailItem(i));
  const portalItems =
    portalFilter === "All"
      ? allPortalItems
      : allPortalItems.filter((i) => i.portal.toLowerCase().includes(portalFilter.toLowerCase()));

  // [JS Chained Ternary] maps `queueFilter` union value to the corresponding array
  const activeQueueItems =
    queueFilter === "gmail"
      ? gmailItems
      : queueFilter === "outreach"
      ? outreachItems
      : queueFilter === "apply"
      ? portalItems
      : closedJobs;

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
              <button className="btn-ghost" onClick={() => onCopy(interestAnswer)}>
                <Copy size={13} /> Copy Interest
              </button>
              <button className="btn-ghost" onClick={() => onCopy(goodFitAnswer)}>
                <Copy size={13} /> Copy Good Fit
              </button>
            </>
          ) : (
            item.pitch && (
              <button className="btn-ghost" onClick={() => onCopy(item.pitch!)}>
                <Copy size={13} /> Copy
              </button>
            )
          )}
          {item.email && (
            <button
              className="btn-amber"
              onClick={() => onOpenOutreachGmail(item)}
              title="Creates Gmail Draft with Resume (Local) or opens formatted Gmail Compose"
            >
              <Mail size={13} /> Gmail
            </button>
          )}
          <button className="btn-green" onClick={() => onMarkDone(item.id)}>
            <CheckCircle2 size={13} /> Done
          </button>
          <button
            className="btn-ghost"
            onClick={() => onMarkNotAccepting(item.id)}
            title="Mark as no longer accepting applications"
          >
            <XCircle size={13} /> Not Accepting
          </button>
        </div>
      </div>
    );
  };

  return (
    <>
      <div className="panel">
        <div className="section-head">
          <h2>Direct ATS &amp; Global Remote Boards</h2>
          <div className="actions">
            <button
              className="btn-primary"
              disabled={Boolean(scrapingPortal)}
              onClick={() => onScrapePortals("all")}
            >
              <RefreshCw size={13} /> {scrapingPortal ? `Fetching ${scrapingPortal}...` : "Fetch All Portals"}
            </button>
            <button className="btn-ghost" onClick={() => onRunCmd("open_linkedin_settings")}>
              <Terminal size={13} /> LinkedIn Resume Settings
            </button>
          </div>
        </div>
        <div className="toolbar">
          <button
            className={`btn-ghost ${portalFilter === "All" ? "active" : ""}`}
            onClick={() => {
              setPortalFilter("All");
              onChangeFilter("apply");
            }}
          >
            All Portals ({allPortalItems.length})
          </button>
          {ATS_LINKS.map((ats) => {
            const count = actionQueue.filter((i) =>
              i.portal.toLowerCase().includes(ats.match.toLowerCase())
            ).length;
            const isSelected = portalFilter === ats.match;
            return (
              <div key={ats.label} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <button
                  className={`btn-ghost ${isSelected ? "active" : ""}`}
                  onClick={() => {
                    setPortalFilter(ats.match);
                    onChangeFilter("apply");
                  }}
                  title={`Filter queue to ${ats.label}`}
                >
                  {ats.label} ({count})
                </button>
                {isLocalBackend && ats.key && (
                  <button
                    className="btn-ghost"
                    style={{ padding: "5px 7px" }}
                    disabled={Boolean(scrapingPortal)}
                    onClick={() => onScrapePortals(ats.key)}
                    title={`Scrape fresh ${ats.label} jobs`}
                  >
                    <RefreshCw size={11} />
                  </button>
                )}
                <a
                  className="btn btn-ghost"
                  style={{ padding: "5px 7px" }}
                  href={ats.url}
                  target="_blank"
                  rel="noreferrer"
                  title={`Open ${ats.label} in new tab`}
                >
                  <ExternalLink size={11} />
                </a>
              </div>
            );
          })}
        </div>
      </div>

      <div className="section-head">
        <div className="filters">
          <button
            className={`btn-ghost ${queueFilter === "gmail" ? "active" : ""}`}
            onClick={() => onChangeFilter("gmail")}
          >
            Gmail Job Section ({gmailItems.length})
          </button>
          <button
            className={`btn-ghost ${queueFilter === "outreach" ? "active" : ""}`}
            onClick={() => onChangeFilter("outreach")}
          >
            Direct Outreach ({outreachItems.length})
          </button>
          <button
            className={`btn-ghost ${queueFilter === "apply" ? "active" : ""}`}
            onClick={() => onChangeFilter("apply")}
          >
            Portals &amp; Links ({allPortalItems.length})
          </button>
          <button
            className={`btn-ghost ${queueFilter === "closed" ? "active" : ""}`}
            onClick={() => onChangeFilter("closed")}
          >
            Not Accepting ({closedJobs.length})
          </button>
        </div>
        {queueFilter === "outreach" && outreachItems.some((i) => i.email) && (
          <button className="btn-amber" onClick={onDraftAllOutreach}>
            <Mail size={13} /> Draft All Cold Emails
          </button>
        )}
      </div>

      <div className="grid">
        {activeQueueItems.length === 0 ? (
          <div className="sub">No items in this section.</div>
        ) : queueFilter === "closed" ? (
          closedJobs.map((item) => (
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
  );
}
