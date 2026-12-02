export type Revision = string | null;
export type Identity = { email: string };
export const levels = [
  "Student",
  "Fresher",
  "Junior",
  "Intermediate",
  "Senior",
] as const;
export const categories = [
  "Mixed",
  "Technical",
  "Behavioral",
  "HR",
  "Situational",
  "Project-based",
] as const;
export const difficulties = ["Beginner", "Intermediate", "Advanced"] as const;
export type Label = { label: string };
export type Education = Label & {
  institution?: string | null;
  period?: string | null;
};
export type Employment = Label & {
  organization?: string | null;
  period?: string | null;
};
export type Project = Label & { technologies: string[] };
export type Certification = Label & {
  issuer?: string | null;
  year?: string | null;
};
export type Profile = {
  target_role: string;
  experience_level: string;
  target_company?: string | null;
  technical_skills: Label[];
  interpersonal_skills: Label[];
  education: Education[];
  employment: Employment[];
  projects: Project[];
  certifications: Certification[];
  achievements: Label[];
  preferred_interview_topics: string[];
  skills_not_held?: string[];
  unknowns?: string[];
  relevant_experience_months?: number | null;
  experience_scope?: string | null;
};
export type ProfileResponse = { profile: Profile | null; revision: Revision };
export type CatalogEntry = { skill: string; category: string };
export type JobSummary = {
  id: string;
  role: string | null;
  company: string | null;
  analyzed_at: string;
};
type Source = { label: string; quote: string; provenance: string };
export type Job = {
  id: string;
  description: string;
  analysis: {
    title: Source | null;
    company: Source | null;
    required_skills: Source[];
    preferred_skills: Source[];
    responsibilities: Source[];
    experience: Source[];
    education: Source[];
    interview_topics: Source[];
    unknowns: string[];
  };
  stale: boolean;
  match: {
    compatibility: number | null;
    evidence_coverage: number | null;
    status: string;
    matched_skills: string[];
    skills_not_evidenced: string[];
    confirmed_skill_gaps: string[];
    unknown_qualifications: string[];
    focus: { topic: string; reason: string; priority: string }[];
  } | null;
};
export type Mode = "Coaching" | "Simulation";
export type Configuration = {
  target_role: string;
  experience_level: string;
  target_company?: string | null;
  category: string;
  difficulty: string;
  preferred_topic?: string | null;
  question_count: number;
  use_profile: boolean;
  use_job: boolean;
  mode?: Mode;
  duration_minutes?: number | null;
  preferred_topics?: string[];
};
export type Prefs = {
  target_role: string | null;
  experience_level: string;
  category: string;
  difficulty: string;
  question_count: number;
  mode: Mode;
  report_privacy: string;
};
export type PreferenceResponse = { preferences: Prefs; revision: Revision };
export type Kind = "practice" | "mock";
export type Evaluation = {
  score: number;
  strengths: string[];
  weaknesses: string[];
  missing_concepts: string[];
  recommendations: string[];
  factual_corrections: string[];
  clarity_and_relevance: string;
  improved_answer: string;
};
export type Question = {
  id: string;
  question: string;
  category: string;
  topic: string;
  difficulty: string;
};
export type Turn = {
  position: number;
  question: Question;
  answer?: string;
  skipped: boolean;
  reference_answer?: string;
  evaluation?: Evaluation;
  evaluation_failed?: boolean;
};
export type Session = {
  id: string;
  kind: Kind;
  revision: number;
  status: string;
  configuration: Configuration;
  expires_at: string;
  operation_in_progress: boolean;
  consent_withdrawn: boolean;
  position: number;
  remaining: number;
  elapsed_seconds?: number;
  questions: Turn[];
  feedback_visible: boolean;
  retry_operation?: string;
  completion_reason?: string;
};
export type HistoryItem = {
  id: string;
  recorded_at: string;
  session_type: string;
  role: string;
  category: string;
  difficulty: string;
  completion_status: string;
  completion_reason: string;
  score: number | null;
  assessment_coverage: number | null;
};
export type History = {
  items: HistoryItem[];
  total: number;
  offset: number;
  limit: number;
};
export type Breakdown = {
  label: string;
  mean: number | null;
  evaluations: number;
};
export type Metrics = {
  overall_score: number | null;
  assessment_coverage: number | null;
  completion_rate: number | null;
  questions_presented: number;
  questions_skipped: number;
  evaluations: number;
  active_seconds: number | null;
};
export type Recommendation = {
  topic: string;
  priority: string;
  evidence: string;
  objective: string;
  activity: string;
  criterion: string;
};
export type Progress = "Not started" | "In progress" | "Completed";
export type RoadmapItem = Recommendation & {
  id: string;
  status: Progress;
  revision: string;
};
export type Report = {
  session: { role: string; category: string; completion_reason: string };
  metrics: Metrics;
  preparation_indicator: string;
  breakdowns: Record<string, Breakdown[]>;
  dimensions: (Breakdown & {
    category: string;
    dimension: string;
    rubric_version: string;
  })[];
  findings: {
    topic: string;
    kind: string;
    observation: string;
    preliminary: boolean;
    evaluations: number;
  }[];
  learning_roadmap: Recommendation[];
  questions: {
    number: number;
    category: string;
    topic: string;
    difficulty: string;
    status: string;
    score: number | null;
    question?: string;
    answer?: string | null;
    feedback?: Omit<Evaluation, "score">;
  }[];
  limitations: string[];
};
export type Trend = { points: (Metrics & { id: string; date: string })[] };
export type Comparison = {
  warning: string;
  difference: number | null;
  topics: {
    topic: string;
    earlier: number;
    later: number;
    earlier_n: number;
    later_n: number;
  }[];
};
const base = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(
  /\/$/,
  "",
);
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}
let refreshPending: Promise<boolean> | undefined;

function refreshSession() {
  refreshPending ??= fetch(base + "/auth/refresh", {
    method: "POST",
    credentials: "include",
    headers: { "X-Interview-CSRF": "1" },
  })
    .then(
      (response) => response.ok,
      () => false,
    )
    .finally(() => {
      refreshPending = undefined;
    });
  return refreshPending;
}

async function request(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
) {
  const headers = new Headers();
  if (method !== "GET") headers.set("X-Interview-CSRF", "1");
  if (body !== undefined) headers.set("Content-Type", "application/json");
  const options: RequestInit = {
    method,
    headers,
    credentials: "include",
    signal,
    body: body === undefined ? undefined : JSON.stringify(body),
  };
  let response = await fetch(base + path, options);
  if (
    response.status === 401 &&
    method === "GET" &&
    (path === "/auth/me" || !path.startsWith("/auth/")) &&
    !signal?.aborted &&
    (await refreshSession())
  ) {
    response = await fetch(base + path, options);
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    if (response.status === 401 && !path.startsWith("/auth/")) {
      const reauthentication = path === "/account" && method === "DELETE";
      if (
        !reauthentication ||
        (await fetch(base + "/auth/me", {
          credentials: "include",
          signal,
        }).then(
          (value) => value.status === 401,
          () => false,
        ))
      ) {
        window.dispatchEvent(new Event("interviewai:expired"));
      }
    }
    throw new ApiError(
      response.status,
      payload?.error?.code ?? "request_failed",
      payload?.error?.message ?? "The request could not be completed.",
    );
  }
  return response;
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await request(path, method, body, signal);
  return response.status === 204
    ? (undefined as T)
    : ((await response.json()) as T);
}
export async function download(path: string, filename: string) {
  const response = await request(path);
  const url = URL.createObjectURL(await response.blob());
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
export function params(
  values: Record<string, string | number | boolean | undefined>,
) {
  const query = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return query.size ? "?" + query.toString() : "";
}
export function score(value: number | null | undefined, suffix = " / 10") {
  return value == null ? "Unavailable" : value.toFixed(1) + suffix;
}
export function date(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export const activeKey = (kind: Kind) => "interviewai:active:" + kind;
export function clearActiveSessionLinks() {
  for (const kind of ["practice", "mock"] as const)
    sessionStorage.removeItem(activeKey(kind));
}
