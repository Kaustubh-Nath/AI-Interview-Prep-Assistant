// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { App } from "./app";
import { activeKey, api, params, score, type Session } from "./api";

type RequestCall = {
  url: string;
  method: string;
  body: Record<string, unknown>;
  headers: Headers;
  credentials?: RequestCredentials;
};
function backend(handler: (call: RequestCall) => unknown) {
  const calls: RequestCall[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, options: RequestInit) => {
      const call = {
        url: url.replace("/api/v1", ""),
        method: options.method || "GET",
        body: options.body ? JSON.parse(String(options.body)) : {},
        headers: new Headers(options.headers),
        credentials: options.credentials,
      };
      calls.push(call);
      const result = handler(call);
      if (result instanceof Response) return result;
      if (result === undefined) return new Response(null, { status: 204 });
      return Response.json(result);
    }),
  );
  return calls;
}
const me = { email: "test@example.invalid" };
const missing = (status = 404) =>
  Response.json(
    {
      error: {
        code: "unavailable",
        message: "The requested record is unavailable.",
      },
    },
    { status },
  );
function mount(path: string) {
  const query = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={query}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
function input(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}
function button(label: string) {
  return screen.getByRole("button", { name: label });
}
beforeEach(() => {
  sessionStorage.clear();
  const preferences = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => preferences.get(key) ?? null,
    setItem: (key: string, value: string) => preferences.set(key, value),
  });
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const configuration = {
  target_role: "Analyst",
  experience_level: "Junior",
  category: "Technical",
  difficulty: "Beginner",
  question_count: 4,
  use_profile: false,
  use_job: false,
};
function view(
  kind: "mock" | "practice",
  extra: Partial<Session> = {},
): Session {
  return {
    id: "owned-session",
    kind,
    revision: 4,
    status: "Awaiting answer",
    configuration,
    expires_at: "2027-01-02T12:00:00Z",
    operation_in_progress: false,
    consent_withdrawn: false,
    position: 0,
    remaining: 3,
    feedback_visible: true,
    questions: [],
    ...extra,
  };
}
const q = (id: string, text: string) => ({
  id,
  question: text,
  topic: "JavaScript",
  category: "Technical",
  difficulty: "Beginner",
});

describe("browser contract", () => {
  it("enforces cookie transport, includes CSRF and preserves unavailable scores", async () => {
    const calls = backend(() => undefined);
    await api("/history", "DELETE");
    expect(calls[0].credentials).toBe("include");
    expect(calls[0].headers.get("x-interview-csrf")).toBe("1");
    expect(params({ newest: false, offset: 0, empty: "" })).toBe(
      "?newest=false&offset=0",
    );
    expect(score(null)).toBe("Unavailable");
    expect(score(0)).toBe("0.0 / 10");
  });

  it("redirects protected navigation and signs into the requested workspace", async () => {
    let signed = false;
    const calls = backend((call) => {
      if (call.url === "/auth/me") return signed ? me : missing(401);
      if (call.url === "/auth/login") {
        signed = true;
        return me;
      }
      if (call.url === "/profile") return { profile: null, revision: null };
      if (call.url.startsWith("/skills")) return [];
      return missing();
    });
    mount("/profile");
    await screen.findByRole("heading", { name: "Welcome back" });
    input("Email address", me.email);
    input("Password", "an example password");
    fireEvent.click(button("Sign in"));
    await screen.findByRole("heading", { name: "Candidate profile" });
    expect(calls.find((call) => call.url === "/auth/login")?.body).toEqual({
      email: me.email,
      password: "an example password",
    });
  });

  it("submits registration and offers sign-in after acceptance", async () => {
    const calls = backend((call) =>
      call.url === "/auth/register" ? undefined : missing(),
    );
    mount("/register");
    await screen.findByRole("heading", { name: "Create your account" });
    input("Email address", me.email);
    input("Password", "an example password");
    fireEvent.click(button("Create account"));
    await screen.findByText(/Registration request accepted/);
    expect(
      calls.filter((call) => call.method === "POST").map((call) => call.url),
    ).toEqual(["/auth/register"]);
  });

  it("toggles the theme without posting account data", async () => {
    const calls = backend(() => missing());
    mount("/");
    expect(document.documentElement.dataset.theme).toBe("light");
    fireEvent.click(button("Toggle colour theme"));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(calls).toHaveLength(0);
  });
});

describe("feature workspaces", () => {
  it("loads the catalogue and saves custom skills with a confirmed profile", async () => {
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url === "/profile")
        return call.method === "PUT"
          ? { profile: call.body.profile, revision: "updated" }
          : { profile: null, revision: null };
      if (call.url === "/skills/categories") return ["Languages"];
      if (call.url.startsWith("/skills/suggestions")) return ["Python"];
      if (call.url.startsWith("/skills"))
        return [{ skill: "Python", category: "Languages" }];
      return missing();
    });
    mount("/profile");
    await screen.findByRole("button", { name: "Python" });
    input("Target role", "Engineer");
    input(
      "Add custom skills, separated by commas or lines",
      "TypeScript, typescript",
    );
    fireEvent.click(button("Add skills"));
    fireEvent.click(
      screen.getByLabelText(
        "I confirm this profile reflects my skills and experience.",
      ),
    );
    fireEvent.click(button("Save profile"));
    await screen.findByText("A confirmed profile is saved.");
    const saved = calls.find((call) => call.method === "PUT");
    expect(saved?.url).toBe("/profile");
    expect(saved?.body.profile).toMatchObject({
      technical_skills: [{ label: "TypeScript" }],
      target_role: "Engineer",
    });
  });

  it("restores the exact sparse Practice position and saves its draft", async () => {
    sessionStorage.setItem(activeKey("practice"), "owned-session");
    const restored = view("practice", {
      position: 2,
      questions: [
        {
          position: 1,
          question: q("old", "An earlier question"),
          skipped: false,
        },
        {
          position: 2,
          question: q("current", "The restored question"),
          answer: "Saved draft",
          skipped: false,
        },
      ],
    });
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url.endsWith("/draft"))
        return {
          ...restored,
          revision: 5,
          questions: [{ ...restored.questions[1], answer: "Edited draft" }],
        };
      if (call.url.startsWith("/practice/sessions/")) return restored;
      return missing();
    });
    mount("/practice");
    await screen.findByText("The restored question");
    expect(
      (screen.getByLabelText("Your answer") as HTMLTextAreaElement).value,
    ).toBe("Saved draft");
    input("Your answer", "Edited draft");
    fireEvent.click(button("Save draft"));
    await waitFor(() =>
      expect(calls.find((call) => call.method === "PATCH")?.body).toMatchObject(
        { revision: 4, position: 2, answer: "Edited draft" },
      ),
    );
  });

  it("conceals Simulation feedback and requires consent before evaluation", async () => {
    const mock = view("mock", {
      feedback_visible: false,
      configuration: { ...configuration, mode: "Simulation" },
      questions: [
        {
          position: 0,
          question: q("first", "Simulation prompt"),
          skipped: false,
          reference_answer: "Private reference",
          evaluation: {
            score: 9,
            demonstrated_concepts: [],
            strengths: ["Private assessment"],
            weaknesses: [],
            missing_concepts: [],
            recommendations: [],
            factual_corrections: [],
            clarity_and_relevance: "Private clarity",
            improved_answer: "Private improved",
          } as Session["questions"][number]["evaluation"],
        },
      ],
    });
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url.endsWith("/answer"))
        return {
          ...mock,
          status: "Recoverable error",
          retry_operation: "evaluation",
          revision: 5,
        };
      if (call.url.startsWith("/mock/sessions/")) return mock;
      return missing();
    });
    mount("/mock?session=owned-session");
    await screen.findByText("Simulation prompt");
    expect(screen.queryByText("Private reference")).toBeNull();
    expect(screen.queryByText("Private assessment")).toBeNull();
    input("Your answer", "Synthetic answer");
    expect((button("Submit answer") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(
      screen.getByLabelText(
        "I consent to sending this answer for AI evaluation.",
      ),
    );
    fireEvent.click(button("Submit answer"));
    await screen.findByRole("button", { name: "Retry evaluation" });
    expect(calls.filter((call) => call.url.endsWith("/answer"))).toHaveLength(
      1,
    );
  });

  it("refreshes an expired sign-in instead of leaving owned data visible", async () => {
    let signed = true;
    backend((call) => {
      if (call.url === "/auth/me") return signed ? me : missing(401);
      if (call.url === "/profile") return { profile: null, revision: null };
      if (call.url.startsWith("/skills")) return [];
      return missing();
    });
    mount("/profile");
    await screen.findByRole("heading", { name: "Candidate profile" });
    signed = false;
    act(() => window.dispatchEvent(new Event("interviewai:expired")));
    await screen.findByRole("heading", { name: "Welcome back" });
  });
});

describe("saved records", () => {
  it("checks consent before job analysis and keeps missing evidence separate from gaps", async () => {
    const job = {
      id: "test-job",
      description: "Develop with Python",
      stale: false,
      analysis: {
        title: { label: "Engineer" },
        company: null,
        required_skills: [{ label: "Python" }],
        preferred_skills: [],
        responsibilities: [],
        interview_topics: [],
        unknowns: [],
      },
      match: {
        compatibility: 68,
        evidence_coverage: 75,
        status: "scored",
        matched_skills: ["Python"],
        skills_not_evidenced: ["AWS"],
        confirmed_skill_gaps: ["Go"],
        unknown_qualifications: [],
        focus: [],
      },
    };
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url.startsWith("/jobs?")) return [];
      if (call.url.startsWith("/jobs/")) return job;
      return missing();
    });
    mount("/jobs");
    await screen.findByLabelText("Job description");
    input("Job description", "Develop with Python");
    expect((button("Analyze description") as HTMLButtonElement).disabled).toBe(
      true,
    );
    fireEvent.click(
      screen.getByLabelText(/I consent to sending this job description/),
    );
    fireEvent.click(button("Analyze description"));
    await screen.findByText("Missing evidence");
    expect(screen.getByText("Confirmed skill gaps")).toBeTruthy();
    expect(screen.getByText("AWS")).toBeTruthy();
    expect(screen.getByText("Go")).toBeTruthy();
    expect(calls.find((call) => call.url === "/jobs/analyze")?.body).toEqual({
      description: "Develop with Python",
      consent: true,
    });
  });

  it("updates roadmap progress with the returned item revision", async () => {
    const item = {
      id: "one",
      topic: "SQL",
      priority: "High",
      evidence: "Review query plans",
      objective: "Explain indexing",
      activity: "Practice an example",
      criterion: "Compare plan results",
      status: "Not started",
      revision: "item-1",
    };
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url.startsWith("/history?"))
        return { items: [], total: 0, limit: 100, offset: 0 };
      if (call.url.startsWith("/roadmaps?")) return ["interview"];
      if (call.url.startsWith("/roadmaps/interview")) return [item];
      if (call.url === "/history/interview") return { learning_roadmap: [] };
      return missing();
    });
    mount("/roadmaps?session=interview");
    await screen.findByText("Explain indexing", { exact: false });
    input("Progress", "Completed");
    await waitFor(() =>
      expect(calls.find((call) => call.method === "PATCH")?.body).toEqual({
        status: "Completed",
        revision: "item-1",
      }),
    );
  });

  it("requests a history report with raw answers only after explicit opt-in", async () => {
    const report = {
      session: {
        role: "Engineer",
        category: "Technical",
        completion_reason: "Finalized",
      },
      metrics: {
        overall_score: null,
        assessment_coverage: 0,
        completion_rate: 0,
        questions_presented: 1,
        questions_skipped: 0,
        evaluations: 0,
        active_seconds: null,
      },
      questions: [],
      findings: [],
    };
    vi.stubGlobal(
      "URL",
      class extends URL {
        static createObjectURL() {
          return "blob:example";
        }
        static revokeObjectURL() {}
      },
    );
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const calls = backend((call) => {
      if (call.url === "/auth/me") return me;
      if (call.url.startsWith("/history?"))
        return { items: [], total: 0, limit: 12, offset: 0 };
      if (call.url === "/history/interview") return report;
      if (call.url === "/preferences")
        return {
          preferences: { report_privacy: "Offer explicit appendix opt-in" },
        };
      if (call.url.startsWith("/reports/")) return new Response("{}");
      return missing();
    });
    mount("/history?session=interview");
    await screen.findByRole("heading", { name: "Engineer" });
    fireEvent.click(button("Download JSON"));
    await waitFor(() =>
      expect(
        calls.some((call) => call.url.endsWith("include_answers=false")),
      ).toBe(true),
    );
    await waitFor(() =>
      expect((button("Download JSON") as HTMLButtonElement).disabled).toBe(
        false,
      ),
    );
    fireEvent.click(
      screen.getByLabelText("Include raw answers in my report downloads"),
    );
    fireEvent.click(button("Download JSON"));
    await waitFor(() =>
      expect(
        calls.some((call) => call.url.endsWith("include_answers=true")),
      ).toBe(true),
    );
  });
});
