import { useState, type ReactNode } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  api,
  ApiError,
  clearActiveSessionLinks,
  categories,
  difficulties,
  download,
  levels,
  params,
  type Mode,
  type PreferenceResponse,
  type Prefs,
} from "./api";
import {
  Button,
  Card,
  Confirm,
  ErrorNotice,
  Field,
  Heading,
  Loading,
  Select,
  useData,
} from "./ui";

export function Settings({
  theme,
  setTheme,
}: {
  theme: "light" | "dark" | "system";
  setTheme: (theme: "light" | "dark" | "system") => void;
}) {
  const current = useData<PreferenceResponse>("/preferences");
  return (
    <>
      <Heading
        title="Settings"
        subtitle="Manage your interview defaults and account data."
      />
      <Card title="Appearance">
        <Field label="Colour theme">
          <Select
            value={theme}
            options={["system", "light", "dark"]}
            onChange={(value) => setTheme(value as typeof theme)}
          />
        </Field>
      </Card>
      <div className="stack" style={{ marginTop: "1rem" }}>
        <ErrorNotice
          error={current.error}
          retry={() => {
            void current.refetch();
          }}
        />
        {current.isPending && <Loading />}
        {current.data && (
          <SettingsEditor
            key={current.data.revision || "default"}
            initial={current.data}
          />
        )}
      </div>
    </>
  );
}
function SettingsEditor({ initial }: { initial: PreferenceResponse }) {
  const client = useQueryClient();
  const [prefs, setPrefs] = useState<Prefs>(initial.preferences);
  const [answers, setAnswers] = useState(false);
  const [password, setPassword] = useState("");
  function control(
    label: string,
    field: keyof Prefs,
    options: readonly string[],
  ): ReactNode {
    return (
      <Field label={label}>
        <Select
          value={String(prefs[field])}
          options={options}
          onChange={(value) => setPrefs({ ...prefs, [field]: value as Mode })}
        />
      </Field>
    );
  }
  const save = useMutation({
    mutationFn: () =>
      api<PreferenceResponse>("/preferences", "PUT", {
        preferences: {
          ...prefs,
          target_role: prefs.target_role?.trim() || null,
        },
        revision: initial.revision,
      }),
    onSuccess: (data) => client.setQueryData(["/preferences"], data),
  });
  const leave = () => {
    clearActiveSessionLinks();
    client.clear();
    window.location.assign("/login");
  };
  const logout = useMutation({
    mutationFn: () => api("/auth/logout", "POST"),
    onSuccess: leave,
  });
  const remove = useMutation({
    mutationFn: () => api("/account", "DELETE", { password, confirmed: true }),
    onSuccess: leave,
  });
  const exportData = useMutation({
    mutationFn: () =>
      download(
        "/account/export" + params({ include_answers: answers }),
        "interviewai-personal-data.json",
      ),
  });
  return (
    <>
      <Card title="Interview preferences">
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="grid2">
            <Field label="Default target role">
              <input
                value={prefs.target_role || ""}
                maxLength={240}
                onChange={(e) =>
                  setPrefs({ ...prefs, target_role: e.target.value })
                }
              />
            </Field>
            {control("Experience level", "experience_level", levels)}
            {control("Category", "category", categories)}
            {control("Difficulty", "difficulty", difficulties)}
            {control("Mock interview mode", "mode", ["Coaching", "Simulation"])}
            <Field label="Default question count">
              <input
                type="number"
                min={3}
                max={15}
                value={prefs.question_count}
                onChange={(e) =>
                  setPrefs({ ...prefs, question_count: Number(e.target.value) })
                }
              />
            </Field>
            {control("Report privacy", "report_privacy", [
              "Summary only",
              "Offer explicit appendix opt-in",
            ])}
          </div>
          <ErrorNotice
            error={save.error}
            retry={
              save.error instanceof ApiError && save.error.status === 409
                ? () => {
                    void client.invalidateQueries({
                      queryKey: ["/preferences"],
                    });
                  }
                : undefined
            }
          />
          <div>
            <Button disabled={save.isPending}>Save preferences</Button>
          </div>
        </form>
      </Card>
      <Card title="Personal data">
        <label className="check">
          <input
            type="checkbox"
            checked={answers}
            onChange={(e) => setAnswers(e.target.checked)}
          />
          Include raw answers in my export
        </label>
        <p className="muted">
          Generated feedback may contain excerpts even when raw answers are
          excluded.
        </p>
        <ErrorNotice error={exportData.error || logout.error} />
        <div className="actions">
          <Button
            disabled={exportData.isPending}
            onClick={() => exportData.mutate()}
          >
            Download personal data
          </Button>
          <Button
            className="secondary"
            disabled={logout.isPending}
            onClick={() => logout.mutate()}
          >
            Sign out
          </Button>
        </div>
      </Card>
      <Card title="Delete account">
        <p>
          Deleting your account removes saved profiles, job analyses and
          interview records.
        </p>
        <Field label="Confirm your current password">
          <input
            type="password"
            autoComplete="current-password"
            maxLength={512}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <ErrorNotice error={remove.error} />
        <div className="actions">
          <Confirm
            label="Delete account"
            title="Permanently delete this account?"
            onConfirm={() => remove.mutate()}
            busy={!password || remove.isPending}
          >
            This action also signs you out.
          </Confirm>
        </div>
      </Card>
    </>
  );
}
