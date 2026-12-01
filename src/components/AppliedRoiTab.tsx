import { useState } from "react";
import { Copy, UserPlus } from "lucide-react";
import { JOB_STATUSES } from "../data/constants";
import { AppliedJob } from "../types";
import { buildReferralPitch, buildReferralUrl } from "../utils/jobHelpers";

interface AppliedRoiTabProps {
  appliedJobs: AppliedJob[];
  onUpdateStatus: (job: AppliedJob, status: string) => void;
  onCopy: (text: string) => void;
}

export default function AppliedRoiTab({
  appliedJobs,
  onUpdateStatus,
  onCopy,
}: AppliedRoiTabProps) {
  const [jobSearch, setJobSearch] = useState("");
  const [portalFilter, setPortalFilter] = useState("All");

  const portals = ["All", ...Array.from(new Set(appliedJobs.map((j) => j.portal)))];
  const channelRoi = Array.from(new Set(appliedJobs.map((j) => j.portal))).map((portal) => {
    const rows = appliedJobs.filter((j) => j.portal === portal);
    const callbacks = rows.filter((j) =>
      ["HR Call", "Tech Round 1", "Tech Round 2", "Final Round", "Offer"].includes(j.status)
    ).length;
    const rate = rows.length ? Math.round((callbacks / rows.length) * 100) : 0;
    return { portal, total: rows.length, callbacks, rate };
  });

  const filteredJobs = appliedJobs.filter((j) => {
    const matchesPortal = portalFilter === "All" || j.portal === portalFilter;
    const q = jobSearch.trim().toLowerCase();
    const matchesSearch =
      !q ||
      j.title.toLowerCase().includes(q) ||
      j.company.toLowerCase().includes(q) ||
      (j.location || "").toLowerCase().includes(q);
    return matchesPortal && matchesSearch;
  });

  return (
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
                    onChange={(e) => onUpdateStatus(j, e.target.value)}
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
                      onClick={() => onCopy(buildReferralPitch(j))}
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
  );
}
