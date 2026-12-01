import { useEffect, useState } from "react";
import {
  Link,
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import {
  AudioLines,
  BookOpen,
  ChartNoAxesCombined,
  Compass,
  Moon,
  Sun,
} from "lucide-react";
import { api, ApiError, clearActiveSessionLinks, type Identity } from "./api";
import {
  ActionLink,
  Button,
  Card,
  ErrorNotice,
  Field,
  Loading,
  useData,
} from "./ui";
import { Dashboard } from "./dashboard";
import { HistoryPage } from "./history";
import { Analytics } from "./analytics";
import { Roadmaps } from "./roadmaps";
import { Candidate } from "./profile";
import { Jobs } from "./jobs";
import { Settings } from "./settings";
import { Interview } from "./interview";

const nav = [
  ["/dashboard", "Overview"],
  ["/profile", "Candidate profile"],
  ["/practice", "Practice Studio"],
  ["/mock", "Mock interview"],
  ["/jobs", "Job intelligence"],
  ["/analytics", "Analytics"],
  ["/history", "History"],
  ["/roadmaps", "Roadmaps"],
  ["/settings", "Settings"],
];
type Theme = "light" | "dark" | "system";
const themeKey = "interviewai:theme";
function savedTheme(): Theme {
  const value = localStorage.getItem(themeKey);
  return value === "light" || value === "dark" ? value : "system";
}
function Brand({ to = "/" }: { to?: string }) {
  return (
    <Link className="brand" to={to}>
      <AudioLines aria-hidden="true" />
      InterviewAI
    </Link>
  );
}
function Shell({
  protectedArea = false,
  theme,
  setTheme,
}: {
  protectedArea?: boolean;
  theme: Theme;
  setTheme: (theme: Theme) => void;
}) {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="top">
        <div className="wrap bar">
          <Brand to={protectedArea ? "/dashboard" : "/"} />
          <nav className="navigation" aria-label="Primary">
            {(protectedArea
              ? nav
              : [
                  ["/", "Home"],
                  ["/login", "Sign in"],
                  ["/register", "Create account"],
                ]
            ).map(([to, label]) => (
              <NavLink key={to} end to={to}>
                {label}
              </NavLink>
            ))}
          </nav>
          <button
            type="button"
            className="icon-button"
            aria-label="Toggle colour theme"
            title="Toggle colour theme"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </header>
      <main id="main" className="wrap content" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="footer">
        <div className="wrap">
          <Brand />
          <p className="muted">Thoughtful practice for your next interview.</p>
        </div>
      </footer>
    </>
  );
}
function Protected() {
  const identity = useData<Identity>("/auth/me");
  const location = useLocation();
  if (identity.isPending) return <Loading label="Checking your session…" />;
  if (identity.error instanceof ApiError && identity.error.status === 401)
    return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  if (identity.error)
    return (
      <ErrorNotice
        error={identity.error}
        retry={() => {
          void identity.refetch();
        }}
      />
    );
  return <Outlet />;
}
function Landing() {
  return (
    <>
      <section className="public-hero">
        <div>
          <span className="pill">Guided interview preparation</span>
          <h1>Master high-stakes interviews with calm, purposeful practice.</h1>
          <p className="muted">
            Rehearse role-specific questions, try an adaptive mock interview,
            and use clear feedback to put your next practice session to work.
          </p>
          <div className="actions">
            <ActionLink to="/register">Begin practice</ActionLink>
            <ActionLink to="/login" secondary>
              Sign in
            </ActionLink>
          </div>
        </div>
        <div>
          <div className="inset">
            <p className="label">Rubric-based feedback</p>
            <p>
              Review how you framed your answer and which concepts to practise
              next.
            </p>
          </div>
          <img
            src="/interview-preview.jpg"
            alt="A professional preparing for an interview in a sunlit office"
          />
        </div>
      </section>
      <section className="card question">
        <p className="label">Practice room preview</p>
        <h2>Talk through a decision you made under pressure.</h2>
        <div className="grid2">
          <div className="inset">
            <h3>Answer in your own words</h3>
            <p>
              Give the interviewer enough context to understand your role,
              decision and outcome.
            </p>
          </div>
          <div className="inset">
            <h3>Review your feedback</h3>
            <p>
              Use Coaching for feedback as you go, or Simulation to review
              everything at the end.
            </p>
          </div>
        </div>
      </section>
      <div className="page-heading" style={{ marginTop: "2rem" }}>
        <h2>Build confidence through deliberate practice.</h2>
      </div>
      <div className="grid3">
        {[
          [
            BookOpen,
            "Contextual practice rooms",
            "Prepare with questions matched to your role and chosen difficulty.",
          ],
          [
            Compass,
            "Adaptive mock interviews",
            "Work through follow-ups in Coaching or Simulation.",
          ],
          [
            ChartNoAxesCombined,
            "Role-specific job alignment",
            "Compare confirmed skills with requirements from a job description.",
          ],
        ].map(([Icon, title, description]) => {
          const Graphic = Icon as typeof BookOpen;
          return (
            <Card key={String(title)}>
              <Graphic size={22} />
              <h3>{String(title)}</h3>
              <p className="muted">{String(description)}</p>
            </Card>
          );
        })}
      </div>
      <section className="hero cta">
        <h2>Step into your next conversation with confidence.</h2>
        <ActionLink to="/register" secondary>
          Create an account
        </ActionLink>
      </section>
    </>
  );
}
const credentials = z.object({
  email: z.email(),
  password: z.string().min(1).max(512),
});
function Auth({ registering = false }: { registering?: boolean }) {
  const {
    register,
    handleSubmit,
    formState: { errors },
    setError,
  } = useForm<{ email: string; password: string }>();
  const client = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const [created, setCreated] = useState(false);
  const submit = useMutation({
    mutationFn: async (body: { email: string; password: string }) => {
      if (registering) {
        await api("/auth/register", "POST", body);
        return null;
      }
      return api<Identity>("/auth/login", "POST", body);
    },
    onSuccess: (identity) => {
      if (identity) {
        clearActiveSessionLinks();
        client.clear();
        client.setQueryData(["/auth/me"], identity);
        navigate(location.state?.from || "/dashboard", { replace: true });
      } else setCreated(true);
    },
  });
  return (
    <div className="auth">
      <Card>
        <div className="stack">
          <Brand />
          <h1>{registering ? "Create your account" : "Welcome back"}</h1>
          <p className="muted">
            {registering
              ? "Set up your private practice workspace."
              : "Sign in to continue to your interview workspace."}
          </p>
          {created ? (
            <div role="status" className="inset">
              Registration request accepted.{" "}
              <Link className="text-link" to="/login">
                Sign in to continue.
              </Link>
            </div>
          ) : (
            <form
              className="stack"
              onSubmit={handleSubmit((body) => {
                if (!credentials.safeParse(body).success) {
                  setError("email", {
                    message: "Enter a valid email and a password.",
                  });
                  return;
                }
                submit.mutate(body);
              })}
            >
              <Field label="Email address">
                <input
                  {...register("email", { required: true })}
                  autoComplete="email"
                  type="email"
                  maxLength={254}
                  required
                />
              </Field>
              <Field label="Password">
                <input
                  {...register("password", { required: true })}
                  autoComplete={
                    registering ? "new-password" : "current-password"
                  }
                  type="password"
                  required
                  minLength={registering ? 12 : 1}
                  maxLength={512}
                />
              </Field>
              {registering && <small>Use at least 12 characters.</small>}
              {errors.email?.message && (
                <p role="alert">{errors.email.message}</p>
              )}
              <ErrorNotice error={submit.error} />
              <Button disabled={submit.isPending} type="submit">
                {submit.isPending
                  ? "Please wait…"
                  : registering
                    ? "Create account"
                    : "Sign in"}
              </Button>
            </form>
          )}
          <p className="muted">
            {registering ? "Already registered?" : "New to InterviewAI?"}{" "}
            <Link
              className="text-link"
              to={registering ? "/login" : "/register"}
            >
              {registering ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </div>
      </Card>
    </div>
  );
}
export function App() {
  const client = useQueryClient();
  const [theme, setTheme] = useState<Theme>(savedTheme);
  const location = useLocation();
  const navigate = useNavigate();
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme: dark)");
    const sync = () => {
      document.documentElement.dataset.theme =
        theme === "system" ? (media.matches ? "dark" : "light") : theme;
    };
    sync();
    localStorage.setItem(themeKey, theme);
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, [theme]);
  useEffect(() => {
    const expire = () => {
      clearActiveSessionLinks();
      client.clear();
      navigate("/login", { replace: true, state: { from: location.pathname + location.search } });
    };
    window.addEventListener("interviewai:expired", expire);
    return () => window.removeEventListener("interviewai:expired", expire);
  }, [client, navigate, location.pathname, location.search]);
  useEffect(() => {
    document.getElementById("main")?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [location.pathname]);
  return (
    <Routes>
      <Route element={<Shell theme={theme} setTheme={setTheme} />}>
        <Route index element={<Landing />} />
        <Route path="login" element={<Auth key="login" />} />
        <Route path="register" element={<Auth key="register" registering />} />
      </Route>
      <Route element={<Protected />}>
        <Route
          element={<Shell protectedArea theme={theme} setTheme={setTheme} />}
        >
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="profile" element={<Candidate />} />
          <Route path="jobs" element={<Jobs />} />
          <Route
            path="practice"
            element={<Interview key="practice" kind="practice" />}
          />
          <Route path="mock" element={<Interview key="mock" kind="mock" />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="roadmaps" element={<Roadmaps />} />
          <Route
            path="settings"
            element={<Settings theme={theme} setTheme={setTheme} />}
          />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
