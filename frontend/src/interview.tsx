import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { Clock3, MessageCircle } from "lucide-react";
import {
  activeKey,
  api,
  ApiError,
  categories,
  difficulties,
  levels,
  params,
  score,
  type Configuration,
  type Evaluation,
  type JobSummary,
  type Kind,
  type PreferenceResponse,
  type ProfileResponse,
  type Report,
  type Session,
  type Turn,
} from "./api";
import {
  ActionLink,
  Button,
  Card,
  Confirm,
  Empty,
  ErrorNotice,
  Field,
  Heading,
  Loading,
  Select,
  Tags,
  useData,
} from "./ui";

const titleFor = (kind: Kind) =>
  kind === "practice" ? "Practice Studio" : "Mock interview";
const finalized = (state: Session) =>
  state.status === "Completed" || state.status === "Finalized";
const endpoint = (kind: Kind, id?: string) =>
  "/" + kind + "/sessions" + (id ? "/" + encodeURIComponent(id) : "");
const durationLabel = (seconds: number) =>
  String(Math.floor(seconds / 60)).padStart(2, "0") +
  ":" +
  String(Math.floor(seconds % 60)).padStart(2, "0");

type Start = {
  configuration: Configuration;
  job_id?: string;
  operation_id: string;
  consent: true;
};
function Setup({
  kind,
  onStart,
  busy,
  error,
  recover,
}: {
  kind: Kind;
  onStart: (data: Start) => void;
  busy: boolean;
  error: unknown;
  recover?: () => void;
}) {
  const profile = useData<ProfileResponse>("/profile");
  const preferences = useData<PreferenceResponse>("/preferences");
  const jobs = useData<JobSummary[]>("/jobs?offset=0&limit=100");
  if (profile.isPending || preferences.isPending)
    return <Loading label="Loading interview defaults…" />;
  return (
    <>
      <ErrorNotice
        error={profile.error || preferences.error}
        retry={() => {
          void profile.refetch();
          void preferences.refetch();
        }}
      />
      <SetupForm
        kind={kind}
        onStart={onStart}
        busy={busy}
        error={error}
        recover={recover}
        role={
          profile.data?.profile?.target_role ||
          preferences.data?.preferences.target_role ||
          ""
        }
        level={
          profile.data?.profile?.experience_level ||
          preferences.data?.preferences.experience_level ||
          "Fresher"
        }
        hasProfile={!!profile.data?.profile}
        company={profile.data?.profile?.target_company || ""}
        preferences={preferences.data?.preferences}
        jobs={jobs.data || []}
      />
    </>
  );
}
function SetupForm({
  kind,
  onStart,
  busy,
  error,
  recover,
  role,
  level,
  hasProfile,
  company,
  preferences,
  jobs,
}: {
  kind: Kind;
  onStart: (data: Start) => void;
  busy: boolean;
  error: unknown;
  recover?: () => void;
  role: string;
  level: string;
  hasProfile: boolean;
  company: string;
  preferences?: PreferenceResponse["preferences"];
  jobs: JobSummary[];
}) {
  const [configuration, set] = useState<Configuration>({
    target_role: role,
    experience_level: level,
    target_company: company || null,
    category: preferences?.category || "Mixed",
    difficulty: preferences?.difficulty || "Beginner",
    question_count:
      kind === "practice"
        ? Math.min(preferences?.question_count || 5, 8)
        : preferences?.question_count || 10,
    use_profile: false,
    use_job: false,
    ...(kind === "mock"
      ? { mode: preferences?.mode || "Coaching", duration_minutes: null }
      : {}),
  });
  const [topic, setTopic] = useState("");
  const [job, setJob] = useState("");
  const [consent, setConsent] = useState(false);
  const update = (patch: Partial<Configuration>) => {
    set({ ...configuration, ...patch });
    setConsent(false);
  };
  return (
    <div className="split">
      <Card title="Set up your interview">
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            if (!consent) return;
            const topics = topic
              .split(",")
              .map((item) => item.trim())
              .filter(Boolean);
            onStart({
              configuration: {
                ...configuration,
                target_role: configuration.target_role.trim(),
                preferred_topic: topics[0] || null,
                ...(kind === "mock" ? { preferred_topics: topics } : {}),
                use_job: !!job,
              },
              job_id: job || undefined,
              operation_id: crypto.randomUUID(),
              consent: true,
            });
          }}
        >
          <div className="grid2">
            <Field label="Target role">
              <input
                required
                maxLength={240}
                value={configuration.target_role}
                onChange={(e) => update({ target_role: e.target.value })}
              />
            </Field>
            <Field label="Experience level">
              <Select
                value={configuration.experience_level}
                onChange={(experience_level) => update({ experience_level })}
                options={levels}
              />
            </Field>
            <Field label="Target company">
              <input
                maxLength={240}
                value={configuration.target_company || ""}
                onChange={(e) =>
                  update({ target_company: e.target.value || null })
                }
              />
            </Field>
            <Field label="Category">
              <Select
                value={configuration.category}
                onChange={(category) => update({ category })}
                options={categories}
              />
            </Field>
            <Field label="Difficulty">
              <Select
                value={configuration.difficulty}
                onChange={(difficulty) => update({ difficulty })}
                options={difficulties}
              />
            </Field>
            <Field label="Question count">
              <input
                type="number"
                min={kind === "practice" ? 1 : 3}
                max={kind === "practice" ? 8 : 15}
                required
                value={configuration.question_count}
                onChange={(e) =>
                  update({ question_count: Number(e.target.value) })
                }
              />
            </Field>
            <Field
              label={
                kind === "mock"
                  ? "Preferred topics, separated by commas"
                  : "Preferred topic"
              }
            >
              <input
                maxLength={240}
                value={topic}
                onChange={(e) => {
                  setTopic(e.target.value);
                  setConsent(false);
                }}
              />
            </Field>
            {kind === "mock" && (
              <>
                <Field label="Interview mode">
                  <Select
                    value={configuration.mode || "Coaching"}
                    options={["Coaching", "Simulation"]}
                    onChange={(mode) =>
                      update({ mode: mode as Configuration["mode"] })
                    }
                  />
                </Field>
                <Field label="Duration">
                  <Select
                    value={
                      configuration.duration_minutes
                        ? configuration.duration_minutes + " minutes"
                        : "No time limit"
                    }
                    options={[
                      "No time limit",
                      "5 minutes",
                      "10 minutes",
                      "15 minutes",
                      "20 minutes",
                      "30 minutes",
                    ]}
                    onChange={(value) =>
                      update({
                        duration_minutes: Number.parseInt(value) || null,
                      })
                    }
                  />
                </Field>
              </>
            )}
            <Field label="Job context">
              <select
                value={job}
                onChange={(e) => {
                  setJob(e.target.value);
                  setConsent(false);
                }}
              >
                <option value="">No saved job</option>
                {jobs.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.role || "Untitled job"}
                    {item.company ? " · " + item.company : ""}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          <label className="check">
            <input
              type="checkbox"
              disabled={!hasProfile}
              checked={configuration.use_profile}
              onChange={(e) => update({ use_profile: e.target.checked })}
            />
            Use my confirmed candidate profile
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
            I consent to sending the configuration and selected context to the
            configured AI provider.
          </label>
          <ErrorNotice error={error} retry={recover} />
          <div>
            <Button
              disabled={
                busy ||
                !consent ||
                !configuration.target_role.trim() ||
                !!(
                  kind === "mock" &&
                  topic.split(",").filter((value) => value.trim()).length > 8
                )
              }
            >
              {busy
                ? "Preparing questions…"
                : kind === "mock"
                  ? "Start mock interview"
                  : "Start practice"}
            </Button>
          </div>
        </form>
      </Card>
      <Card
        title={
          kind === "mock" ? "Choose an interview mode" : "How practice works"
        }
      >
        {kind === "mock" ? (
          <>
            <div className="inset">
              <h3>Coaching</h3>
              <p>Review feedback after each answer and continue when ready.</p>
            </div>
            <div className="inset" style={{ marginTop: ".7rem" }}>
              <h3>Simulation</h3>
              <p>
                Build interview rhythm and review the feedback when the session
                ends.
              </p>
            </div>
          </>
        ) : (
          <p>
            Move at your own pace. Save a draft, request feedback, or reveal the
            reference answer when you are ready.
          </p>
        )}
      </Card>
    </div>
  );
}

export function Feedback({ evaluation }: { evaluation: Evaluation }) {
  return (
    <div className="stack compact">
      <p className="metric">{score(evaluation.score)}</p>
      {(
        [
          ["Strengths", evaluation.strengths],
          ["Areas for improvement", evaluation.weaknesses],
          ["Missing concepts", evaluation.missing_concepts],
          ["Factual corrections", evaluation.factual_corrections],
          ["Recommendations", evaluation.recommendations],
        ] as const
      ).map(([label, values]) => (
        <div key={label}>
          <h3>{label}</h3>
          <Tags items={values} />
        </div>
      ))}
      <h3>Clarity and relevance</h3>
      <p className="preserve">{evaluation.clarity_and_relevance}</p>
      <h3>Improved answer</h3>
      <p className="preserve">{evaluation.improved_answer}</p>
    </div>
  );
}

export function Interview({ kind }: { kind: Kind }) {
  const storageKey = activeKey(kind);
  const [search, setSearch] = useSearchParams();
  const id = search.get("session") || sessionStorage.getItem(storageKey) || "";
  const client = useQueryClient();
  const urlSession = search.get("session");
  useEffect(() => {
    if (id && !urlSession) setSearch({ session: id }, { replace: true });
  }, [id, urlSession, setSearch]);
  const query = useQuery({
    queryKey: [endpoint(kind, id)],
    queryFn: ({ signal }) =>
      api<Session>(endpoint(kind, id), "GET", undefined, signal),
    enabled: !!id,
    refetchInterval: (query) =>
      query.state.data?.operation_in_progress
        ? 1500
        : kind === "mock" &&
            query.state.data &&
            !finalized(query.state.data) &&
            query.state.data.configuration.duration_minutes &&
            query.state.data.status !== "Paused"
          ? 5000
          : false,
  });
  function update(next: Session) {
    client.setQueryData([endpoint(kind, next.id)], next);
    if (finalized(next))
      void client.invalidateQueries({
        predicate: (q) =>
          String(q.queryKey[0]).startsWith("/history") ||
          String(q.queryKey[0]).startsWith("/analytics"),
      });
  }
  const startKey = useRef<Start | null>(null);
  const locked = useRef(false);
  const start = useMutation({
    mutationFn: (body: Start) => api<Session>(endpoint(kind), "POST", body),
    onSuccess: (next) => {
      startKey.current = null;
      update(next);
      sessionStorage.setItem(storageKey, next.id);
      setSearch({ session: next.id }, { replace: true });
    },
    onSettled: () => {
      locked.current = false;
    },
  });
  const action = useMutation({
    mutationFn: ({
      action,
      method,
      body,
    }: {
      action: string;
      method: string;
      body?: object;
    }) =>
      api<Session | undefined>(
        endpoint(kind, id) + (action ? "/" + action : ""),
        method,
        body,
      ),
    onSuccess: (next) => {
      if (next) update(next);
      else leave();
    },
    onError: () => {
      void query.refetch();
    },
    onSettled: () => {
      locked.current = false;
    },
  });
  function leave() {
    sessionStorage.removeItem(storageKey);
    setSearch({}, { replace: true });
    action.reset();
    start.reset();
  }
  function begin(body: Start) {
    if (locked.current) return;
    locked.current = true;
    startKey.current = body;
    start.mutate(body);
  }
  function mutate(name: string, extra: object = {}) {
    const current = query.data;
    if (!current || locked.current) return;
    locked.current = true;
    action.mutate({
      action: name,
      method: name === "draft" ? "PATCH" : name === "" ? "DELETE" : "POST",
      body: name
        ? {
            revision: current.revision,
            operation_id: crypto.randomUUID(),
            ...extra,
          }
        : undefined,
    });
  }
  const session = query.data;
  return (
    <>
      <Heading
        title={titleFor(kind)}
        subtitle={
          kind === "mock"
            ? "Rehearse a real interview, one question at a time."
            : "Practise at your own pace and turn feedback into your next step."
        }
      />
      {id ? (
        <>
          <ErrorNotice
            error={query.error}
            retry={() => {
              void query.refetch();
            }}
          />
          {query.isPending && <Loading label="Restoring interview…" />}
          {query.error instanceof ApiError && query.error.status === 404 && (
            <Card>
              <Empty title="This session has expired or was removed">
                <Button onClick={leave}>Return to setup</Button>
              </Empty>
            </Card>
          )}
          {session && (
            <Active
              session={session}
              busy={action.isPending || session.operation_in_progress}
              error={action.error}
              act={mutate}
              leave={leave}
            />
          )}
        </>
      ) : (
        <Setup
          kind={kind}
          onStart={begin}
          busy={start.isPending}
          error={start.error}
          recover={
            startKey.current
              ? () => {
                  if (startKey.current) begin(startKey.current);
                }
              : undefined
          }
        />
      )}
    </>
  );
}
function Active({
  session,
  busy,
  error,
  act,
  leave,
}: {
  session: Session;
  busy: boolean;
  error: unknown;
  act: (name: string, payload?: object) => void;
  leave: () => void;
}) {
  if (finalized(session)) return <Completion session={session} leave={leave} />;
  const practice = session.kind === "practice";
  const turn = practice
    ? session.questions.find((item) => item.position === session.position)
    : session.questions.at(-1);
  return (
    <div className="split">
      <div className="stack">
        {session.operation_in_progress && (
          <Loading label="An interview operation is in progress…" />
        )}
        <ErrorNotice error={error} />
        {turn && (
          <QuestionEditor
            key={turn.question.id + ":" + session.revision}
            session={session}
            turn={turn}
            busy={busy}
            act={act}
          />
        )}
        {!turn && (
          <Card title="Preparing questions">
            <p>Retry if the session is still initializing.</p>
          </Card>
        )}
        {session.feedback_visible && turn?.evaluation && (
          <Card title="Answer feedback">
            <Feedback evaluation={turn.evaluation} />
          </Card>
        )}
        {session.feedback_visible && turn?.reference_answer && (
          <Card title="Reference answer">
            <p className="preserve">{turn.reference_answer}</p>
          </Card>
        )}
        {!practice && session.questions.length > 1 && (
          <Card title="Conversation">
            <div>
              {session.questions.slice(0, -1).map((item) => (
                <div className="chat-turn" key={item.question.id}>
                  <strong>Interviewer</strong>
                  <p>{item.question.question}</p>
                  {item.answer && (
                    <>
                      <strong>Your answer</strong>
                      <p>{item.answer}</p>
                    </>
                  )}
                  {item.skipped && <p>Skipped</p>}
                  {session.feedback_visible && item.evaluation && (
                    <details>
                      <summary>Answer feedback</summary>
                      <Feedback evaluation={item.evaluation} />
                    </details>
                  )}
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>
      <div className="stack">
        <Card title="Session progress">
          <p className="label">
            {session.configuration.mode || session.configuration.category}
          </p>
          <p>{session.status}</p>
          <progress
            className="progress"
            max={session.configuration.question_count}
            value={
              practice
                ? session.position + 1
                : session.configuration.question_count - session.remaining
            }
            aria-label="Interview question progress"
          />
          <p>
            {practice
              ? "Question " + (session.position + 1)
              : session.remaining + " remaining"}{" "}
            · {session.configuration.question_count} questions
          </p>
          {session.elapsed_seconds !== undefined && (
            <p className="row">
              <span className="label">
                <Clock3 size={15} /> Active time
              </span>
              <strong>{durationLabel(session.elapsed_seconds)}</strong>
            </p>
          )}
          {session.retry_operation && !session.consent_withdrawn && (
            <Button disabled={busy} onClick={() => act("retry")}>
              Retry {session.retry_operation}
            </Button>
          )}
          {!practice &&
            session.status === "Selecting next question" &&
            !session.consent_withdrawn && (
              <Button disabled={busy} onClick={() => act("next")}>
                Continue interview
              </Button>
            )}
          <p className="muted">
            Saved until {new Date(session.expires_at).toLocaleString()}.
          </p>
        </Card>
        <Card title="Session controls">
          {session.consent_withdrawn ? (
            <p className="notice">
              AI consent was withdrawn. You can finish the session or discard a
              practice draft.
            </p>
          ) : (
            <Confirm
              label="Withdraw AI consent"
              title="Stop AI processing for this interview?"
              onConfirm={() => act("withdraw")}
              busy={busy && !session.operation_in_progress}
            >
              This stops new AI operations for the session.
            </Confirm>
          )}
          <div className="actions">
            {!practice &&
              [
                "Awaiting answer",
                "Selecting next question",
                "Recoverable error",
                "Paused",
              ].includes(session.status) && (
                <Button
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    act(session.status === "Paused" ? "resume" : "pause")
                  }
                >
                  {session.status === "Paused" ? "Resume" : "Pause"}
                </Button>
              )}
            <Confirm
              label={practice ? "Finalize practice" : "End interview"}
              title={
                practice
                  ? "Finalize your practice session?"
                  : "End this interview?"
              }
              busy={busy}
              onConfirm={() => act(practice ? "finalize" : "end")}
            >
              Completed work will appear in history.
            </Confirm>
            {practice && (
              <Confirm
                label="Discard practice"
                title="Discard this practice draft?"
                busy={busy}
                onConfirm={() => act("")}
              >
                The active session will be removed.
              </Confirm>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
function QuestionEditor({
  session,
  turn,
  busy,
  act,
}: {
  session: Session;
  turn: Turn;
  busy: boolean;
  act: (name: string, payload?: object) => void;
}) {
  const practice = session.kind === "practice";
  const [answer, setAnswer] = useState(turn.answer || "");
  const [consent, setConsent] = useState(false);
  const modified = answer !== (turn.answer || "");
  const canAnswer = practice || session.status === "Awaiting answer";
  useEffect(() => {
    if (!modified) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
    };
    const checkLink = (event: MouseEvent) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.ctrlKey ||
        event.metaKey ||
        !(event.target instanceof Element)
      )
        return;
      const link = event.target.closest("a[href]");
      if (
        link instanceof HTMLAnchorElement &&
        link.pathname !== location.pathname &&
        !window.confirm("Leave without saving this answer?")
      ) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", checkLink, true);
    return () => {
      window.removeEventListener("beforeunload", warn);
      document.removeEventListener("click", checkLink, true);
    };
  }, [modified]);
  const move = (position: number) => act("draft", { position, answer: null });
  return (
    <Card className="question">
      <div className="row">
        <p className="label">
          <MessageCircle size={15} className="inline" />{" "}
          {turn.question.category} · {turn.question.topic}
        </p>
        <span className="pill">{turn.question.difficulty}</span>
      </div>
      <h2>{turn.question.question}</h2>
      {turn.skipped && <p className="muted">This question was skipped.</p>}
      {turn.evaluation_failed && (
        <p className="notice">
          Evaluation failed. You can submit the saved answer again.
        </p>
      )}
      <div className="stack compact">
        <Field label="Your answer">
          <textarea
            value={answer}
            maxLength={8000}
            disabled={busy || !canAnswer}
            onChange={(e) => {
              setAnswer(e.target.value);
              setConsent(false);
            }}
          />
        </Field>
        {canAnswer && !session.consent_withdrawn && (
          <label className="check">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
            I consent to sending this answer for AI evaluation.
          </label>
        )}
      </div>
      <div className="actions">
        {canAnswer && (
          <Button
            disabled={
              busy ||
              session.consent_withdrawn ||
              !consent ||
              !answer.trim() ||
              !!(!modified && turn.evaluation)
            }
            onClick={() =>
              act("answer", {
                answer,
                question_id: turn.question.id,
                consent: true,
              })
            }
          >
            Submit answer
          </Button>
        )}
        {practice && (
          <>
            <Button
              className="secondary"
              disabled={busy || !modified}
              onClick={() =>
                act("draft", { position: session.position, answer })
              }
            >
              Save draft
            </Button>
            <Button
              className="secondary"
              disabled={busy || modified || !!turn.reference_answer}
              onClick={() => act("reveal")}
            >
              Reveal reference answer
            </Button>
            <Button
              className="secondary"
              disabled={
                busy || modified || session.consent_withdrawn || !!turn.answer
              }
              onClick={() => act("regenerate", { single: true })}
            >
              Regenerate question
            </Button>
            <Button
              className="secondary"
              disabled={busy || modified || session.consent_withdrawn}
              onClick={() => act("regenerate", { single: false })}
            >
              Regenerate unanswered
            </Button>
          </>
        )}
        {canAnswer && (
          <Button
            className="secondary"
            disabled={
              busy || modified || (!practice && session.consent_withdrawn)
            }
            onClick={() => act("skip")}
          >
            Skip question
          </Button>
        )}
      </div>
      {practice && (
        <div className="actions">
          <Button
            className="secondary"
            disabled={busy || modified || session.position === 0}
            onClick={() => move(session.position - 1)}
          >
            Previous question
          </Button>
          <Button
            className="secondary"
            disabled={
              busy ||
              modified ||
              session.position >= session.configuration.question_count - 1
            }
            onClick={() => move(session.position + 1)}
          >
            Next question
          </Button>
        </div>
      )}
      {modified && (
        <p className="muted" role="status">
          {practice
            ? "Save this draft before moving to another question."
            : "Your answer is saved when submitted."}
        </p>
      )}
    </Card>
  );
}
function Completion({
  session,
  leave,
}: {
  session: Session;
  leave: () => void;
}) {
  const path =
    session.kind === "mock"
      ? endpoint("mock", session.id) + "/results"
      : "/history/" + encodeURIComponent(session.id);
  const report = useData<Report>(path);
  return (
    <div className="stack">
      <Card
        title={
          session.kind === "mock" ? "Interview complete" : "Practice finalized"
        }
      >
        <p>{session.completion_reason}</p>
        <ErrorNotice
          error={report.error}
          retry={() => {
            void report.refetch();
          }}
        />
        {report.isPending && <Loading />}
        {report.data && (
          <div className="grid3">
            <div>
              <h3>Overall score</h3>
              <p className="metric">
                {score(report.data.metrics.overall_score)}
              </p>
            </div>
            <div>
              <h3>Coverage</h3>
              <p className="metric">
                {score(report.data.metrics.assessment_coverage, "%")}
              </p>
            </div>
            <div>
              <h3>Evaluated answers</h3>
              <p className="metric">{report.data.metrics.evaluations}</p>
            </div>
          </div>
        )}
        <div className="actions">
          <ActionLink to={"/history" + params({ session: session.id })}>
            View results
          </ActionLink>
          <Button className="secondary" onClick={leave}>
            Start another session
          </Button>
        </div>
      </Card>
      {session.feedback_visible &&
        session.questions.map((turn, index) =>
          turn.evaluation ? (
            <Card
              key={turn.question.id}
              title={`Question ${index + 1}: ${turn.question.question}`}
            >
              <Feedback evaluation={turn.evaluation} />
            </Card>
          ) : null,
        )}
    </div>
  );
}
