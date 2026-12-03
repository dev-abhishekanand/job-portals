export interface ActionItem {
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
  drafted?: boolean;
  completed_at?: string;
  follow_up_due?: string;
}

export interface CatchUpWave {
  id: string;
  time: string;
  label: string;
}

export interface CatchUpState {
  date: string;
  completed: string[];
  pending_browser_waves?: CatchUpWave[];
  last_checked?: string;
}

export interface PostItem {
  day: number;
  topic: string;
  status: string;
  url?: string;
  content: string;
}

export interface AppliedJob {
  portal: string;
  title: string;
  company: string;
  location?: string;
  url: string;
  status: string;
  date?: string;
}

export interface DashboardState {
  applied_jobs: AppliedJob[];
  action_queue: ActionItem[];
  followup_queue: ActionItem[];
  closed_jobs: ActionItem[];
  posts_queue: PostItem[];
  catchup_state?: CatchUpState;
  catchup_running?: boolean;
  catchup_last_result?: { ok?: boolean; drafted?: number; pending_waves?: CatchUpWave[] } | null;
  updated_at: string;
}

export type NavTab = "overview" | "queues" | "followups" | "applied" | "prep";
