import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { score, type Breakdown, type Trend } from "./api";
import { Empty } from "./ui";
export function Bars({ rows }: { rows: Breakdown[] }) {
  const seen = rows.filter((item) => item.mean !== null);
  return seen.length ? (
    <>
      <div className="chart" aria-hidden="true">
        <ResponsiveContainer>
          <BarChart data={seen}>
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis dataKey="label" tick={{ fontSize: 11 }} />
            <YAxis domain={[0, 10]} />
            <Tooltip />
            <Bar
              dataKey="mean"
              name="Mean score"
              fill="var(--button)"
              radius={[5, 5, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="inline-list">
        {rows.map((item) => (
          <li key={item.label}>
            {item.label} · {score(item.mean)} · {item.evaluations} evaluations
          </li>
        ))}
      </ul>
    </>
  ) : (
    <Empty title="No scores are available for this breakdown" />
  );
}
export function TrendChart({ points }: { points: Trend["points"] }) {
  return (
    <div className="chart" aria-hidden="true">
      <ResponsiveContainer>
        <LineChart data={points}>
          <CartesianGrid stroke="var(--line)" />
          <YAxis domain={[0, 10]} />
          <XAxis
            dataKey="date"
            tickFormatter={(value) => new Date(value).toLocaleDateString()}
          />
          <Tooltip />
          <Line
            dataKey="overall_score"
            name="Overall score"
            stroke="var(--button)"
            connectNulls={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
