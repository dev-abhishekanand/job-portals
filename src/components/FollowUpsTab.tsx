import { useState } from "react";
import { Archive, Clock, Copy, ExternalLink, Mail } from "lucide-react";
import { ActionItem } from "../types";
import { buildFollowUpPitch, buildGmailComposeUrl } from "../utils/jobHelpers";

interface FollowUpsTabProps {
  followups: ActionItem[];
  todayStr: string;
  onCopy: (text: string) => void;
  onArchive: (id: string) => void;
}

export default function FollowUpsTab({
  followups,
  todayStr,
  onCopy,
  onArchive,
}: FollowUpsTabProps) {
  const [showScheduled, setShowScheduled] = useState(false);

  // [JS Array Method — .filter()] keeps only follow-ups whose due date has arrived (`<= todayStr`)
  const dueFollowups = followups.filter(
    (item) => !item.follow_up_due || item.follow_up_due <= todayStr
  );
  const scheduledCount = followups.length - dueFollowups.length;
  // [JS Ternary `? :`] switches between all scheduled items vs only due-today items
  const visible = showScheduled ? followups : dueFollowups;

  return (
    <>
      <div className="section-head">
        <h2>
          {dueFollowups.length} Due Today &bull; {scheduledCount} Scheduled (+3 Days)
        </h2>
        {scheduledCount > 0 && (
          <button className="btn-ghost" onClick={() => setShowScheduled((v) => !v)}>
            {showScheduled ? "Show Due Only" : `Show Scheduled (${scheduledCount})`}
          </button>
        )}
      </div>

      <div className="grid">
        {visible.length === 0 ? (
          <div className="panel sub">
            {scheduledCount > 0
              ? `No follow-ups due today (${scheduledCount} scheduled for +3 days).`
              : "No follow-ups queued yet—click Done on any job or outreach card to track it here."}
          </div>
        ) : (
          visible.map((item) => {
            const isDue = item.follow_up_due ? item.follow_up_due <= todayStr : false;
            const followPitch = buildFollowUpPitch(item);
            return (
              <div key={item.id} className="card">
                <div>
                  <span className={`badge ${isDue ? "badge-due" : "badge-wait"}`}>
                    <Clock size={11} />
                    {isDue ? "DUE FOR FOLLOW-UP" : `Follow-up: ${item.follow_up_due || "in 3 days"}`}
                  </span>
                  <div className="card-title">{item.title}</div>
                  <div className="card-meta">
                    {item.company} &bull; Sent: {item.completed_at || todayStr}
                  </div>
                  <a className="card-link" href={item.url} target="_blank" rel="noreferrer" title={item.url}>
                    {item.url}
                  </a>
                </div>
                <div className="pitch-box">{followPitch}</div>
                <div className="actions">
                  <a className="btn btn-primary" href={item.url} target="_blank" rel="noreferrer">
                    <ExternalLink size={13} /> Open
                  </a>
                  <button className="btn-ghost" onClick={() => onCopy(followPitch)}>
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
                  <button className="btn-green" onClick={() => onArchive(item.id)}>
                    <Archive size={13} /> Archive
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </>
  );
}
