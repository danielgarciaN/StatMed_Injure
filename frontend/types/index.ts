import type { components } from "./api.generated";
export type Team = {
  id: string;
  name: string;
  category: string | null;
  season: string | null;
  active: boolean;
  demo: boolean;
};
export type Player = components["schemas"]["Player"] & { team_id?: string };
export type SessionMetric = components["schemas"]["SessionMetric"] & {
  team_id?: string;
};
export type Wellness = components["schemas"]["Wellness"] & {
  readiness?: number | null;
  mood?: number | null;
};
export type Availability = components["schemas"]["Availability"];
export type Injury = components["schemas"]["Injury"] & {
  laterality?: string | null;
};
export type AttentionSignal = {
  metric: string;
  label: string;
  unit: string;
  date: string;
  current: number;
  baseline: number;
  delta: number;
  percentChange: number | null;
  zScore: number;
  trend: number | null;
  sampleDays: number;
  from: string;
  through: string;
  scale: string | null;
  explanation: string;
};
export type Alert = components["schemas"]["Alert"] & {
  signals?: AttentionSignal[];
  engine_mode?: "demo" | "validated";
};
export type TeamOverview = components["schemas"]["TeamOverview"];
/** Future API contract: no tests or event types are fabricated by the adapter. */
export type PhysicalTest = {
  id: string;
  player_id: string;
  team_id: string;
  date: string;
  recorded_at: string;
  protocol: string;
  metric: string;
  unit: string;
  value: number;
  side?: "left" | "right" | "bilateral";
};
export type AnalysisCutoff = {
  eventDate: string;
  knownAt?: string;
  ruleVersion?: string;
};
export type StaffComplaint = {
  id: string;
  player_id: string;
  body_area: string;
  laterality: string | null;
  intensity: number | null;
  scale: string | null;
  since: string;
  trend: string | null;
};
export type StaffRestriction = {
  id: string;
  player_id: string;
  description: string;
  recorded_at: string;
  recorded_by: string;
};
export type RtpPlan = {
  stage: "treatment" | "rehab" | "running" | "partial" | "full" | "available";
  updated_at: string;
  recorded_by: string;
};
export type ModelOutput = {
  status: "inactive" | "validated";
  version?: string;
  horizon_days?: number;
  score?: number;
  score_label?: string;
  explanation?: string;
  factors?: { name: string; contribution: number }[];
};
export type AnalysisExtras = {
  physicalTests?: PhysicalTest[];
  complaints?: StaffComplaint[];
  restrictions?: StaffRestriction[];
  rtp?: RtpPlan;
  modelOutput?: ModelOutput;
  events?: {
    id: string;
    date: string;
    kind: LongitudinalEventKind;
    title: string;
    detail: string;
    tone: "neutral" | "attention" | "high";
  }[];
};
export type LongitudinalEventKind =
  | "session"
  | "match"
  | "alert"
  | "injury"
  | "soreness"
  | "availability"
  | "rtp_start"
  | "full_training"
  | "test"
  | "staff_review";
