import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  api,
  categories,
  date,
  difficulties,
  download,
  params,
  score,
  type History,
  type PreferenceResponse,
  type Report,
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
  useData,
} from "./ui";
import { Feedback } from "./interview";
import { Questions, MetricsCards, Findings } from "./report-ui";
const pathId = (value: string) => encodeURIComponent(value);
export function HistoryPage() {
  const client = useQueryClient();
  const [search, setSearch] = useSearchParams();
  const current = search.get("session") || "";
  const [filters, setFilters] = useState({
    search: "",
    session_type: "",
    category: "",
    difficulty: "",
    newest: true,
    offset: 0,
  });
  const [query, setQuery] = useState("");
  const [answers, setAnswers] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const list = useData<History>("/history" + params({ ...filters, limit: 12 }));
  const report = useData<Report>("/history/" + pathId(current), !!current);
  const prefs = useData<PreferenceResponse>("/preferences");
  const allowed = prefs.data?.preferences.report_privacy === "Offer explicit appendix opt-in";
  const appendix = useData<Report>(
    "/reports/" + pathId(current) + "/json?include_answers=true",
    !!current && showDetails && allowed,
  );
  const refresh = () => {
    void client.invalidateQueries({
      predicate: (q) =>
        ["/history", "/analytics", "/roadmaps", "/reports"].some((prefix) =>
          String(q.queryKey[0]).startsWith(prefix),
        ),
    });
  };
  const remove = useMutation({
    mutationFn: (all: boolean) =>
      api(
        all ? "/history?confirmed=true" : "/history/" + pathId(current),
        "DELETE",
      ),
    onSuccess: () => {
      setSearch({});
      setFilters({ ...filters, offset: 0 });
      refresh();
    },
  });
  const exportReport = useMutation({
    mutationFn: (extension: "pdf" | "json") =>
      download(
        "/reports/" +
          pathId(current) +
          "/" +
          extension +
          params({ include_answers: allowed && answers }),
        "interviewai-report." + extension,
      ),
  });
  function update(patch: Partial<typeof filters>) {
    setFilters({ ...filters, ...patch, offset: 0 });
  }
  function select(id: string) {
    setAnswers(false);
    setShowDetails(false);
    setSearch({ session: id });
  }
  return (
    <>
      <Heading
        title="Interview history"
        subtitle="Find completed interviews, review their outcomes and download reports."
      />
      <div className="stack">
        <Card>
          <form
            className="actions"
            onSubmit={(e) => {
              e.preventDefault();
              update({ search: query.trim() });
            }}
          >
            <Field label="Search by role">
              <input
                maxLength={240}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </Field>
            <Button>Search</Button>
          </form>
          <div className="grid3" style={{ marginTop: ".8rem" }}>
            <Field label="Session type">
              <select
                value={filters.session_type}
                onChange={(e) => update({ session_type: e.target.value })}
              >
                <option value="">All session types</option>
                <option>Practice Studio</option>
                <option>Mock Interview</option>
              </select>
            </Field>
            <Field label="Category">
              <select
                value={filters.category}
                onChange={(e) => update({ category: e.target.value })}
              >
                <option value="">All categories</option>
                {categories.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </Field>
            <Field label="Difficulty">
              <select
                value={filters.difficulty}
                onChange={(e) => update({ difficulty: e.target.value })}
              >
                <option value="">All difficulties</option>
                {difficulties.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </Field>
            <Field label="Sort by">
              <Select
                value={filters.newest ? "Newest first" : "Oldest first"}
                options={["Newest first", "Oldest first"]}
                onChange={(v) => update({ newest: v === "Newest first" })}
              />
            </Field>
          </div>
        </Card>
        <Card title="Saved interviews">
          <ErrorNotice
            error={list.error || remove.error}
            retry={
              list.error
                ? () => {
                    void list.refetch();
                  }
                : undefined
            }
          />
          {list.isPending && <Loading />}
          {list.data?.items.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Role</th>
                    <th scope="col">Session</th>
                    <th scope="col">Date</th>
                    <th scope="col">Score</th>
                    <th scope="col">Coverage</th>
                    <th scope="col">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {list.data.items.map((item) => (
                    <tr key={item.id}>
                      <td>{item.role}</td>
                      <td>{item.session_type}</td>
                      <td>{date(item.recorded_at)}</td>
                      <td>{score(item.score)}</td>
                      <td>{score(item.assessment_coverage, "%")}</td>
                      <td>
                        <Button
                          className="secondary"
                          onClick={() => select(item.id)}
                        >
                          View results
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            list.data && (
              <Empty title="No saved interviews match these filters" />
            )
          )}
          <div className="row">
            <div className="actions">
              <Button
                className="secondary"
                disabled={!filters.offset}
                onClick={() =>
                  setFilters({
                    ...filters,
                    offset: Math.max(0, filters.offset - 12),
                  })
                }
              >
                Previous
              </Button>
              <Button
                className="secondary"
                disabled={!list.data || filters.offset + 12 >= list.data.total}
                onClick={() =>
                  setFilters({ ...filters, offset: filters.offset + 12 })
                }
              >
                Next
              </Button>
              <span className="muted">
                Page {Math.floor(filters.offset / 12) + 1}
                {list.data ? " · " + list.data.total + " results" : ""}
              </span>
            </div>
            <Confirm
              label="Clear interview history"
              title="Clear all your interview history?"
              busy={remove.isPending}
              onConfirm={() => remove.mutate(true)}
            >
              Saved interviews and their corresponding roadmaps will be deleted.
            </Confirm>
          </div>
        </Card>
        {current && (
          <Card title={report.data?.session.role || "Session details"}>
            <ErrorNotice
              error={report.error || exportReport.error || appendix.error}
              retry={
                report.error
                  ? () => {
                      void report.refetch();
                    }
                  : undefined
              }
            />
            {report.isPending && <Loading />}
            {report.data && (
              <div className="stack">
                <p>{report.data.session.completion_reason}</p>
                <MetricsCards report={report.data} />
                <Questions report={report.data} />
                <Findings report={report.data} />
                {allowed && (
                  <>
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={showDetails}
                        onChange={(e) => setShowDetails(e.target.checked)}
                      />
                      Show private answers and detailed feedback
                    </label>
                    {showDetails && appendix.isPending && <Loading />}
                    {showDetails &&
                      appendix.data?.questions.map((item) => (
                        <details className="inset" key={item.number}>
                          <summary>
                            {item.question || "Question " + item.number}
                          </summary>
                          <p className="preserve">
                            {item.answer || "No submitted answer."}
                          </p>
                          {item.feedback && item.score !== null && (
                            <Feedback
                              evaluation={{
                                ...item.feedback,
                                score: item.score,
                              }}
                            />
                          )}
                        </details>
                      ))}
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={answers}
                        onChange={(e) => setAnswers(e.target.checked)}
                      />
                      Include raw answers in my report downloads
                    </label>
                  </>
                )}
                <div className="actions">
                  <Button
                    onClick={() => exportReport.mutate("pdf")}
                    disabled={exportReport.isPending}
                  >
                    Download PDF
                  </Button>
                  <Button
                    className="secondary"
                    onClick={() => exportReport.mutate("json")}
                    disabled={exportReport.isPending}
                  >
                    Download JSON
                  </Button>
                  <ActionLink
                    to={"/roadmaps" + params({ session: current })}
                    secondary
                  >
                    Plan next steps
                  </ActionLink>
                  <Confirm
                    label="Delete interview"
                    title="Delete this interview?"
                    busy={remove.isPending}
                    onConfirm={() => remove.mutate(false)}
                  >
                    The saved interview and its learning roadmap will be
                    removed.
                  </Confirm>
                </div>
              </div>
            )}
          </Card>
        )}
      </div>
    </>
  );
}
