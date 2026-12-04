import { BarChart3, BookOpen, Briefcase, Clock, LayoutDashboard } from "lucide-react";
import { NavTab } from "../types";

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  routineDoneCount: number;
  dailyTasksTotal: number;
  queueCount: number;
  dueFollowupsCount: number;
  appliedCount: number;
  prepDoneCount: number;
  isLocalBackend: boolean;
  updatedAt: string;
  onStartLocal: () => void;
}

export function Sidebar({
  activeTab,
  onSelectTab,
  routineDoneCount,
  dailyTasksTotal,
  queueCount,
  dueFollowupsCount,
  appliedCount,
  prepDoneCount,
  isLocalBackend,
  updatedAt,
  onStartLocal,
}: SidebarProps) {
  return (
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
            onClick={() => onSelectTab("overview")}
          >
            <span className="nav-btn-left">
              <LayoutDashboard size={16} /> Overview
            </span>
            <span className="nav-count">
              {routineDoneCount}/{dailyTasksTotal}
            </span>
          </button>

          <button
            className={`nav-btn ${activeTab === "queues" ? "active" : ""}`}
            onClick={() => onSelectTab("queues")}
          >
            <span className="nav-btn-left">
              <Briefcase size={16} /> Job Queues
            </span>
            <span className="nav-count">{queueCount}</span>
          </button>

          <button
            className={`nav-btn ${activeTab === "followups" ? "active" : ""}`}
            onClick={() => onSelectTab("followups")}
          >
            <span className="nav-btn-left">
              <Clock size={16} /> Follow-Ups
            </span>
            <span className="nav-count">{dueFollowupsCount}</span>
          </button>

          <button
            className={`nav-btn ${activeTab === "applied" ? "active" : ""}`}
            onClick={() => onSelectTab("applied")}
          >
            <span className="nav-btn-left">
              <BarChart3 size={16} /> Applied &amp; ROI
            </span>
            <span className="nav-count">{appliedCount}</span>
          </button>

          <button
            className={`nav-btn ${activeTab === "prep" ? "active" : ""}`}
            onClick={() => onSelectTab("prep")}
          >
            <span className="nav-btn-left">
              <BookOpen size={16} /> Content &amp; Prep
            </span>
            <span className="nav-count">{prepDoneCount}/12</span>
          </button>
        </nav>
      </div>

      <div className="sidebar-footer">
        <div>Mode: {isLocalBackend ? "Local (CMD Ready)" : updatedAt}</div>
        {!isLocalBackend && (
          <button
            className="btn-primary"
            style={{ width: "100%", justifyContent: "center", margin: "6px 0" }}
            onClick={onStartLocal}
          >
            Start Local Server
          </button>
        )}
        <a href="https://dev-abhishekanand.github.io/" target="_blank" rel="noreferrer">
          Public Portfolio &rarr;
        </a>
      </div>
    </aside>
  );
}
