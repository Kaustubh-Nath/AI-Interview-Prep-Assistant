import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, params, score, type Job, type JobSummary } from "./api";
import {
  Button,
  Card,
  Confirm,
  Empty,
  ErrorNotice,
  Field,
  Heading,
  Loading,
  Tags,
  useData,
} from "./ui";

export function Jobs() {
  const client = useQueryClient();
  const [current, setCurrent] = useState("");
  const [description, setDescription] = useState("");
  const [consent, setConsent] = useState(false);
  const [offset, setOffset] = useState(0);
  const list = useData<JobSummary[]>("/jobs" + params({ offset, limit: 20 }));
  const detail = useData<Job>(
    "/jobs/" + encodeURIComponent(current),
    !!current,
  );
  const refresh = () => {
    void client.invalidateQueries({
      predicate: (q) => String(q.queryKey[0]).startsWith("/jobs"),
    });
  };
  const analyze = useMutation({
    mutationFn: () =>
      api<Job>("/jobs/analyze", "POST", {
        description: description.trim(),
        consent,
      }),
    onSuccess: (value) => {
      client.setQueryData(["/jobs/" + value.id], value);
      setCurrent(value.id);
      setConsent(false);
      setDescription("");
      setOffset(0);
      refresh();
    },
  });
  const recalc = useMutation({
    mutationFn: () => api<Job>("/jobs/" + current + "/compatibility", "POST"),
    onSuccess: (value) => {
      client.setQueryData(["/jobs/" + value.id], value);
    },
  });
  const remove = useMutation({
    mutationFn: () => api("/jobs/" + current, "DELETE"),
    onSuccess: () => {
      setCurrent("");
      refresh();
    },
  });
  const job = detail.data;
  return (
    <>
      <Heading
        title="Job intelligence"
        subtitle="Translate a job description into interview topics and evidence-backed skill alignment."
      />
      <div className="split">
        <div className="stack">
          <Card title="Analyze a job description">
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                analyze.mutate();
              }}
            >
              <Field label="Job description">
                <textarea
                  required
                  maxLength={20000}
                  value={description}
                  onChange={(e) => {
                    setDescription(e.target.value);
                    setConsent(false);
                  }}
                />
              </Field>
              <label className="check">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                />
                I consent to sending this job description to the configured AI
                provider.
              </label>
              <ErrorNotice error={analyze.error} />
              <div>
                <Button
                  disabled={
                    !consent || !description.trim() || analyze.isPending
                  }
                >
                  {analyze.isPending ? "Analyzing…" : "Analyze description"}
                </Button>
              </div>
            </form>
          </Card>
          {job && (
            <Card title={job.analysis.title?.label || "Job analysis"}>
              <p className="muted">{job.analysis.company?.label}</p>
              <div className="grid2">
                <div>
                  <h3>Required skills</h3>
                  <Tags
                    items={job.analysis.required_skills.map(
                      (item) => item.label,
                    )}
                  />
                </div>
                <div>
                  <h3>Preferred skills</h3>
                  <Tags
                    items={job.analysis.preferred_skills.map(
                      (item) => item.label,
                    )}
                  />
                </div>
              </div>
              <h3>Responsibilities</h3>
              <Tags
                items={job.analysis.responsibilities.map((item) => item.label)}
              />
              <h3>Interview topics</h3>
              <Tags
                items={job.analysis.interview_topics.map((item) => item.label)}
              />
              <h3>Unknown requirements</h3>
              <Tags items={job.analysis.unknowns} />
              <details>
                <summary>Original description</summary>
                <p className="preserve">{job.description}</p>
              </details>
            </Card>
          )}
        </div>
        <div className="stack">
          <Card title="Saved jobs">
            {list.isPending && <Loading />}
            <ErrorNotice
              error={list.error || detail.error}
              retry={() => {
                void list.refetch();
                if (current) void detail.refetch();
              }}
            />
            {list.data?.length === 0 && <Empty title="No saved jobs" />}
            {list.data?.map((item) => (
              <div className="row list-row" key={item.id}>
                <div>
                  {item.role || "Untitled job"}
                  <div className="muted">{item.company}</div>
                </div>
                <Button
                  className="secondary"
                  aria-pressed={current === item.id}
                  onClick={() => setCurrent(item.id)}
                >
                  Open
                </Button>
              </div>
            ))}
            <div className="actions">
              <Button
                className="secondary"
                disabled={!offset}
                onClick={() => setOffset(Math.max(0, offset - 20))}
              >
                Previous
              </Button>
              <Button
                className="secondary"
                disabled={(list.data?.length || 0) < 20}
                onClick={() => setOffset(offset + 20)}
              >
                Next
              </Button>
            </div>
          </Card>
          {job && (
            <Card title="Compatibility">
              <ErrorNotice error={recalc.error || remove.error} />
              {job.stale && (
                <p className="notice">
                  This assessment is stale because your profile changed.
                </p>
              )}
              {job.match ? (
                <div className="stack compact">
                  <div className="grid2">
                    <div>
                      <p className="label">
                        Compatibility · {job.match.status}
                      </p>
                      <strong className="metric">
                        {score(job.match.compatibility, "%")}
                      </strong>
                    </div>
                    <div>
                      <p className="label">Evidence coverage</p>
                      <strong className="metric">
                        {score(job.match.evidence_coverage, "%")}
                      </strong>
                    </div>
                  </div>
                  {(
                    [
                      ["Matched skills", job.match.matched_skills],
                      ["Missing evidence", job.match.skills_not_evidenced],
                      ["Confirmed skill gaps", job.match.confirmed_skill_gaps],
                      [
                        "Unassessed qualifications",
                        job.match.unknown_qualifications,
                      ],
                    ] as const
                  ).map(([title, items]) => (
                    <div key={title}>
                      <h3>{title}</h3>
                      <Tags items={items} />
                    </div>
                  ))}
                  <div>
                    <h3>Recommended focus</h3>
                    {job.match.focus.map((item) => (
                      <p key={item.topic}>
                        <strong>{item.topic}</strong> · {item.reason}
                      </p>
                    ))}
                  </div>
                </div>
              ) : (
                <p>
                  Confirm your candidate profile and calculate compatibility
                  when ready.
                </p>
              )}
              <div className="actions">
                <Button
                  disabled={recalc.isPending}
                  onClick={() => recalc.mutate()}
                >
                  Calculate compatibility
                </Button>
                <Confirm
                  label="Delete job"
                  title="Delete this saved job?"
                  busy={remove.isPending}
                  onConfirm={() => remove.mutate()}
                >
                  Its requirements and compatibility record will be removed.
                </Confirm>
              </div>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
