import { lazy, Suspense, useState } from "react";
import {
  date,
  params,
  score,
  type Comparison,
  type History,
  type Report,
  type Trend,
} from "./api";
import {
  Card,
  Empty,
  ErrorNotice,
  Field,
  Heading,
  Loading,
  useData,
} from "./ui";
import { Questions, MetricsCards, Findings, SessionOptions } from "./report-ui";
const Bars = lazy(() =>
  import("./charts").then((module) => ({ default: module.Bars })),
);
const TrendChart = lazy(() =>
  import("./charts").then((module) => ({ default: module.TrendChart })),
);
const pathId = (value: string) => encodeURIComponent(value);
export function Analytics() {
  const list = useData<History>("/history?limit=100");
  const [selected, setSelected] = useState("");
  const [other, setOther] = useState("");
  const session = selected || list.data?.items[0]?.id || "";
  const report = useData<Report>("/history/" + pathId(session), !!session);
  const trends = useData<Trend>("/analytics/trends?limit=20");
  const comparison = useData<Comparison>(
    "/analytics/compare" + params({ first: session, second: other }),
    !!session && !!other && session !== other,
  );
  return (
    <>
      <Heading
        title="Performance analytics"
        subtitle="Review scores alongside the coverage and evidence that support them."
      />
      <div className="stack">
        <Card>
          <div className="grid2">
            <Field label="Session">
              <select
                value={session}
                onChange={(e) => setSelected(e.target.value)}
              >
                <SessionOptions items={list.data?.items || []} />
              </select>
            </Field>
            <Field label="Compare with">
              <select value={other} onChange={(e) => setOther(e.target.value)}>
                <SessionOptions
                  items={(list.data?.items || []).filter(
                    (item) => item.id !== session,
                  )}
                />
              </select>
            </Field>
          </div>
          <ErrorNotice
            error={list.error || report.error || comparison.error}
            retry={() => {
              void list.refetch();
              if (session) void report.refetch();
              if (other && other !== session) void comparison.refetch();
            }}
          />
          {comparison.data && (
            <div className="inset">
              <p>{comparison.data.warning}</p>
              {comparison.data.difference != null && (
                <p>
                  Score difference · {comparison.data.difference.toFixed(2)}{" "}
                  points
                </p>
              )}
              {comparison.data.topics?.map((item) => (
                <p key={item.topic}>
                  {item.topic} · {score(item.earlier)} to {score(item.later)}
                </p>
              ))}
            </div>
          )}
          {list.isPending && <Loading />}
          {list.data?.total === 0 && (
            <Empty title="Finalize an interview to see its analytics" />
          )}
        </Card>
        <Card title="Recent score trends">
          <ErrorNotice
            error={trends.error}
            retry={() => {
              void trends.refetch();
            }}
          />
          {trends.isPending && <Loading />}
          {trends.data?.points.length ? (
            <>
              <Suspense fallback={<Loading label="Loading chart…" />}>
                <TrendChart points={trends.data.points} />
              </Suspense>
              <ul className="inline-list">
                {trends.data.points.map((point) => (
                  <li key={point.id}>
                    {date(point.date)} · {score(point.overall_score)} ·{" "}
                    {score(point.assessment_coverage, "%")} coverage
                  </li>
                ))}
              </ul>
              <p className="muted">
                Sessions can differ by role, rubric and difficulty. Use
                comparison to check comparability.
              </p>
            </>
          ) : (
            <Empty title="No trend data yet" />
          )}
        </Card>
        {session && report.isPending && (
          <Loading label="Loading session analytics…" />
        )}
        {report.data && (
          <>
            <Card title="Performance summary">
              <MetricsCards report={report.data} />
              <p style={{ marginTop: ".8rem" }}>
                {report.data.preparation_indicator}
              </p>
              <p className="muted">
                {report.data.metrics.evaluations} evaluated ·{" "}
                {report.data.metrics.questions_skipped} skipped ·{" "}
                {report.data.metrics.questions_presented} presented
              </p>
            </Card>
            <div className="grid2">
              {["category", "topic", "skill", "difficulty"].map((field) => (
                <Card
                  key={field}
                  title={
                    field.charAt(0).toUpperCase() +
                    field.slice(1) +
                    " breakdown"
                  }
                >
                  <Suspense fallback={<Loading label="Loading chart…" />}>
                    <Bars rows={report.data!.breakdowns[field] || []} />
                  </Suspense>
                </Card>
              ))}
            </div>
            <Card title="Rubric dimensions">
              {report.data.dimensions.length ? (
                report.data.dimensions.map((item) => (
                  <p key={item.category + item.rubric_version + item.dimension}>
                    {item.category} · {item.dimension.replaceAll("_", " ")} ·{" "}
                    {score(item.mean)} ({item.evaluations} evaluations)
                  </p>
                ))
              ) : (
                <Empty title="No dimension-level scores for this session" />
              )}
            </Card>
            <Card>
              <Findings report={report.data} />
            </Card>
            <Card title="Question-level performance">
              <Questions report={report.data} />
            </Card>
            <Card title="How to interpret these results">
              <ul className="inline-list">
                {report.data.limitations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </Card>
          </>
        )}
      </div>
    </>
  );
}
