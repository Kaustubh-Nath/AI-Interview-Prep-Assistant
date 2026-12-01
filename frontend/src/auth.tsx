import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api, clearActiveSessionLinks, type Identity } from "./api";
import { Brand, Button, Card, ErrorNotice, Field } from "./ui";

const credentials = z.object({
  email: z.email(),
  password: z.string().min(1).max(512),
});
export function Auth({ registering = false }: { registering?: boolean }) {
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
