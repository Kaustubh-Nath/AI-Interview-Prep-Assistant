import { date, score, type History, type Report } from "./api";

export function SessionOptions({ items }: { items: History["items"] }) {
  return (
    <>
      <option value="">Choose a session</option>
      {items.map((item) => (
        <option value={item.id} key={item.id}>
          {item.role} · {item.session_type} · {date(item.recorded_at)}
        </option>
      ))}
    </>
  );
}
export function Questions({ report }: { report: Report }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">Question</th>
            <th scope="col">Category</th>
            <th scope="col">Topic</th>
            <th scope="col">Difficulty</th>
            <th scope="col">Status</th>
            <th scope="col">Score</th>
          </tr>
        </thead>
        <tbody>
          {report.questions.map((item) => (
            <tr key={item.number}>
              <td>{item.number}</td>
              <td>{item.category}</td>
              <td>{item.topic}</td>
              <td>{item.difficulty}</td>
              <td>{item.status}</td>
              <td>{score(item.score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function MetricsCards({ report }: { report: Report }) {
  return (
    <div className="grid3">
      {[
        ["Overall performance", score(report.metrics.overall_score)],
        ["Assessment coverage", score(report.metrics.assessment_coverage, "%")],
        ["Completion", score(report.metrics.completion_rate, "%")],
      ].map(([title, value]) => (
        <div className="inset" key={title}>
          <h3>{title}</h3>
          <p className="metric">{value}</p>
        </div>
      ))}
    </div>
  );
}
export function Findings({ report }: { report: Report }) {
  return (
    <div>
      <h3>Assessment findings</h3>
      {report.findings.length ? (
        <ul className="inline-list">
          {report.findings.map((item, index) => (
            <li key={item.topic + item.kind + index}>
              <strong>
                {item.kind} · {item.topic}
              </strong>{" "}
              {item.observation}{" "}
              <span className="muted">
                ({item.evaluations} evaluations
                {item.preliminary ? ", preliminary" : ""})
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">No assessment findings are available.</p>
      )}
    </div>
  );
}
