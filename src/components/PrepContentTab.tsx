import { Copy, ExternalLink } from "lucide-react";
import { PREP_GROUPS } from "../data/constants";
import { PostItem } from "../types";

interface PrepContentTabProps {
  prepDone: string[];
  postsQueue: PostItem[];
  onTogglePrep: (id: string) => void;
  onCopy: (text: string) => void;
}

export default function PrepContentTab({
  prepDone,
  postsQueue,
  onTogglePrep,
  onCopy,
}: PrepContentTabProps) {
  const publishedPosts = postsQueue.filter((p) => p.status === "published").length;

  return (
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
                    <input type="checkbox" checked={done} onChange={() => onTogglePrep(item.id)} />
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
          7-Day Niche LinkedIn Posts ({publishedPosts} / {postsQueue.length} Published)
        </h2>
      </div>
      <div className="grid">
        {postsQueue.map((p) => (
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
              <button className="btn-ghost" onClick={() => onCopy(p.content)}>
                <Copy size={13} /> Copy Post
              </button>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
