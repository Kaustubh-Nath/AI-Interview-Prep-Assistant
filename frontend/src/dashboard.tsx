import { Link } from "react-router-dom";
import {
  date,
  params,
  score,
  type History,
  type ProfileResponse,
  type Report,
} from "./api";
import {
  ActionLink,
  Card,
  Empty,
  ErrorNotice,
  Heading,
  Loading,
  useData,
} from "./ui";
const pathId = (value: string) => encodeURIComponent(value);
export function Dashboard() {
  const profile = useData<ProfileResponse>("/profile");
  const recent = useData<History>("/history?limit=5");
  const latest = recent.data?.items[0];
  const report = useData<Report>(
    "/history/" + pathId(latest?.id || ""),
    !!latest,
  );
  const role = profile.data?.profile?.target_role;
  return (
    <>
      <section className="hero">
        <p className="label">Candidate readiness brief</p>
        <Heading
          title={
            role
              ? "Prepare for your next " + role + " interview."
              : "Prepare for your next interview."
          }
          subtitle={
            role
              ? "A workspace for deliberate practice, feedback and next steps."
              : "Choose a role and start a practice session when you’re ready."
          }
        >
          <ActionLink to="/practice">Start practice session</ActionLink>
        </Heading>
        {role && (
          <div className="tags">
            <span className="pill">
              {profile.data?.profile?.experience_level}
            </span>
            {profile.data?.profile?.target_company && (
              <span className="pill">
                {profile.data.profile.target_company}
              </span>
            )}
          </div>
        )}
      </section>
      <ErrorNotice
        error={profile.error || recent.error || report.error}
        retry={() => {
          void profile.refetch();
          void recent.refetch();
          if (latest) void report.refetch();
        }}
      />
      {(profile.isPending || recent.isPending) && (
        <Loading label="Loading your overview…" />
      )}
      <div className="grid3">
        {[
          [
            "Latest performance",
            score(latest?.score),
            "Overall score across evaluated questions",
          ],
          [
            "Assessment coverage",
            score(latest?.assessment_coverage, "%"),
            "Share of questions that were evaluated",
          ],
          [
            "Saved sessions",
            recent.data ? String(recent.data.total) : "Unavailable",
            "Completed mock interviews and finalized practice",
          ],
        ].map(([title, value, caption]) => (
          <Card key={title} className="metric-card">
            <h3>{title}</h3>
            <p className="metric">{value}</p>
            <hr />
            <p className="muted">{caption}</p>
          </Card>
        ))}
      </div>
      <div className="split" style={{ marginTop: "1rem" }}>
        <div className="stack">
          <Card title="Recent interview activity">
            {!recent.data?.items.length ? (
              <Empty title="Your completed sessions will appear here">
                <ActionLink to="/mock" secondary>
                  Try a mock interview
                </ActionLink>
              </Empty>
            ) : (
              recent.data.items.map((item) => (
                <div key={item.id} className="row list-row">
                  <div>
                    <Link
                      className="text-link"
                      to={"/history" + params({ session: item.id })}
                    >
                      {item.role}
                    </Link>
                    <p className="muted">
                      {item.session_type} · {date(item.recorded_at)}
                    </p>
                  </div>
                  <span className="pill">{score(item.score)}</span>
                </div>
              ))
            )}
          </Card>
        </div>
        <div className="stack">
          <Card title="Recommended priorities">
            {report.data?.learning_roadmap.length ? (
              report.data.learning_roadmap.slice(0, 3).map((item) => (
                <div className="list-row" key={item.topic}>
                  <h3>{item.topic}</h3>
                  <p>{item.objective}</p>
                </div>
              ))
            ) : (
              <Empty title="Build a learning plan after your first evaluated session" />
            )}
            <ActionLink to="/roadmaps" secondary>
              Open roadmaps
            </ActionLink>
          </Card>
          <Card title="Quick actions">
            <div className="actions">
              <ActionLink to="/profile" secondary>
                Edit profile
              </ActionLink>
              <ActionLink to="/jobs" secondary>
                Analyze a job
              </ActionLink>
              <ActionLink to="/analytics" secondary>
                View analytics
              </ActionLink>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
