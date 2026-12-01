import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import {
  api,
  ApiError,
  levels,
  params,
  type CatalogEntry,
  type Label,
  type Profile,
  type ProfileResponse,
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

const blank: Profile = {
  target_role: "",
  experience_level: "Fresher",
  technical_skills: [],
  interpersonal_skills: [],
  education: [],
  employment: [],
  projects: [],
  certifications: [],
  achievements: [],
  preferred_interview_topics: [],
};
const split = (value: string) =>
  value
    .split(/[,\n]/)
    .map((s) => s.trim())
    .filter(Boolean);
const key = (value: string) =>
  value.normalize("NFKC").trim().replace(/\s+/g, " ").toLowerCase();

function Skills({
  value,
  update,
}: {
  value: Profile;
  update: (value: Profile) => void;
}) {
  const [category, setCategory] = useState("All categories");
  const [query, setQuery] = useState("");
  const [custom, setCustom] = useState("");
  const [people, setPeople] = useState(false);
  const [notice, setNotice] = useState("");
  const groups = useData<string[]>("/skills/categories");
  const catalog = useData<CatalogEntry[]>(
    "/skills" +
      params({
        category: category === "All categories" ? undefined : category,
        query: query.trim(),
      }),
  );
  const suggestions = useData<string[]>(
    "/skills/suggestions" + params({ role: value.target_role.trim() }),
    value.target_role.trim().length > 0,
  );
  const selected = new Set(
    [...value.technical_skills, ...value.interpersonal_skills].map((item) =>
      key(item.label),
    ),
  );
  function add(values: string[], interpersonal = false) {
    const field = interpersonal ? "interpersonal_skills" : "technical_skills";
    const existing = new Set(selected);
    const additions: Label[] = [];
    for (const label of values) {
      const normalized = key(label);
      if (normalized && !existing.has(normalized)) {
        existing.add(normalized);
        additions.push({ label });
      }
    }
    if (values.some((label) => label.length > 240) || existing.size > 100) {
      setNotice("Use up to 100 skills, with at most 240 characters per skill.");
      return;
    }
    update({ ...value, [field]: [...value[field], ...additions] });
    setCustom("");
    setNotice(
      additions.length === 0
        ? "Those skills are already selected."
        : ``,
    );
  }
  return (
    <Card title="Skills">
      <div className="stack compact">
        <div className="grid2">
          <Field label="Search catalogue">
            <input
              value={query}
              maxLength={240}
              onChange={(e) => setQuery(e.target.value)}
            />
          </Field>
          <Field label="Skill category">
            <Select
              value={category}
              onChange={setCategory}
              options={["All categories", ...(groups.data || [])]}
            />
          </Field>
        </div>
        {(groups.error || catalog.error) && (
          <ErrorNotice
            error={groups.error || catalog.error}
            retry={() => {
              void groups.refetch();
              void catalog.refetch();
            }}
          />
        )}
        {suggestions.data?.length ? (
          <div>
            <h3>Role suggestions</h3>
            <div className="actions">
              {suggestions.data.map((skill) => (
                <Button
                  type="button"
                  className="secondary"
                  disabled={selected.has(key(skill))}
                  key={skill}
                  onClick={() => add([skill])}
                >
                  {skill}
                </Button>
              ))}
            </div>
          </div>
        ) : null}
        {catalog.isPending ? (
          <Loading label="Loading skills…" />
        ) : (
          <div className="catalog inset" aria-label="Available skills">
            {catalog.data?.length ? (
              <div className="actions">
                {catalog.data.map((item) => (
                  <Button
                    type="button"
                    className="secondary"
                    disabled={selected.has(key(item.skill))}
                    key={item.category + item.skill}
                    onClick={() =>
                      add(
                        [item.skill],
                        item.category === "Interpersonal Skills",
                      )
                    }
                  >
                    {item.skill}
                  </Button>
                ))}
              </div>
            ) : (
              <p>No catalogue skills match your search.</p>
            )}
          </div>
        )}
        <Field label="Add custom skills, separated by commas or lines">
          <textarea
            value={custom}
            maxLength={4096}
            onChange={(e) => setCustom(e.target.value)}
          />
        </Field>
        <label className="check">
          <input
            type="checkbox"
            checked={people}
            onChange={(e) => setPeople(e.target.checked)}
          />
          Add as interpersonal skills
        </label>
        <div>
          <Button
            type="button"
            disabled={!custom.trim()}
            onClick={() => add(split(custom), people)}
          >
            Add skills
          </Button>
        </div>
        <p role="status">{notice}</p>
        {(["technical_skills", "interpersonal_skills"] as const).map(
          (field) => (
            <div key={field}>
              <h3>
                {field === "technical_skills"
                  ? "Technical skills"
                  : "Interpersonal skills"}
              </h3>
              {!value[field].length ? (
                <p className="muted">No skills selected.</p>
              ) : (
                <ul className="tags">
                  {value[field].map((item, index) => (
                    <li key={item.label + index}>
                      <button
                        type="button"
                        aria-label={"Remove " + item.label}
                        onClick={() =>
                          update({
                            ...value,
                            [field]: value[field].filter((_, i) => i !== index),
                          })
                        }
                      >
                        {item.label}
                        <X size={14} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ),
        )}
      </div>
    </Card>
  );
}
type ItemField =
  "education" | "employment" | "projects" | "certifications" | "achievements";
const details: {
  field: ItemField;
  title: string;
  name: string;
  extra: readonly [string, string][];
}[] = [
  {
    field: "education",
    title: "Education and qualifications",
    name: "Qualification",
    extra: [
      ["institution", "Institution"],
      ["period", "Period"],
    ],
  },
  {
    field: "employment",
    title: "Employment and internships",
    name: "Position",
    extra: [
      ["organization", "Organization"],
      ["period", "Starting Period"],
      ["period", "Ending Period"]
    ],
  },
  {
    field: "projects",
    title: "Projects ",
    name: "Project ",
    extra: [
            ["technologies", "Technologies Used (comma separated)"],
            ["github","Project Link (github)"]
            ],
  },
  {
    field: "certifications",
    title: "Certifications",
    name: "Certificate",
    extra: [
      ["issuer", "Issuer"],
      ["year", "Year"],
      ["Certification Number", "Certification Number"],
    ],
  },
  {
    field: "achievements",
    title: "Achievements",
    name: "Achievement",
    extra: [],
  },
];
function ProfileEditor({ initial }: { initial: ProfileResponse }) {
  const client = useQueryClient();
  const [value, setValue] = useState(initial.profile || blank);
  const [confirmed, setConfirmed] = useState(false);
  const [resetVersion, setResetVersion] = useState(0);
  const [status, setStatus] = useState("");
  const edit = (next: Profile) => {
    setValue(next);
    setStatus("");
    setConfirmed(false);
  };
  const save = useMutation({
    mutationFn: () =>
      api<ProfileResponse>("/profile", "PUT", {
        profile: {
          ...value,
          target_role: value.target_role.trim(),
          target_company: value.target_company?.trim() || null,
        },
        revision: initial.revision,
      }),
    onSuccess: (data) => {
      client.setQueryData(["/profile"], data);
      void client.invalidateQueries({
        predicate: (q) => String(q.queryKey[0]).startsWith("/jobs"),
      });
    },
  });
  const remove = useMutation({
    mutationFn: () =>
      api(
        "/profile" + params({ revision: initial.revision || undefined }),
        "DELETE",
      ),
    onSuccess: () => {
      client.setQueryData(["/profile"], { profile: null, revision: null });
      void client.invalidateQueries({
        predicate: (q) => String(q.queryKey[0]).startsWith("/jobs"),
      });
    },
  });
  const conflict = [save.error, remove.error].some(
    (error) => error instanceof ApiError && error.status === 409,
  );
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        setStatus("");
        save.mutate();
      }}
    >
      <Card title="Target role">
        <div className="grid2">
          <Field label="Target role">
            <input
              required
              maxLength={240}
              value={value.target_role}
              onChange={(e) => edit({ ...value, target_role: e.target.value })}
            />
          </Field>
          <Field label="Experience level">
            <Select
              value={value.experience_level}
              onChange={(experience_level) =>
                edit({ ...value, experience_level })
              }
              options={levels}
            />
          </Field>
          <Field label="Target company">
            <input
              maxLength={240}
              value={value.target_company || ""}
              onChange={(e) =>
                edit({ ...value, target_company: e.target.value })
              }
            />
          </Field>
          <Field label="Relevant experience in months">
            <input
              type="number"
              min={0}
              max={720}
              value={value.relevant_experience_months ?? ""}
              onChange={(e) =>
                edit({
                  ...value,
                  relevant_experience_months:
                    e.target.value === "" ? null : Number(e.target.value),
                })
              }
            />
          </Field>
          <Field label="Preferred interview topics">
            <TokenField
              key={"topics" + resetVersion}
              values={value.preferred_interview_topics}
              update={(preferred_interview_topics) =>
                edit({ ...value, preferred_interview_topics })
              }
            />
          </Field>
          <Field label="Skills you confirm you do not hold">
            <TokenField
              key={"gaps" + resetVersion}
              values={value.skills_not_held || []}
              update={(skills_not_held) => edit({ ...value, skills_not_held })}
            />
          </Field>
        </div>
      </Card>
      <Skills key={resetVersion} value={value} update={edit} />
      {details.map(({ field, title, name, extra }) => (
        <Card key={field + resetVersion}>
          <details>
            <summary>
              {title} ({value[field].length})
            </summary>
            <div className="stack compact">
              {value[field].map((entry, index) => {
                const item = entry as Label &
                  Record<string, string | string[] | null>;
                const change = (
                  property: string,
                  data: string | string[] | null,
                ) =>
                  edit({
                    ...value,
                    [field]: value[field].map((old, i) =>
                      i === index ? { ...old, [property]: data } : old,
                    ),
                  });
                return (
                  <div className="inset stack compact" key={index}>
                    <div className="grid2">
                      <Field label={name}>
                        <input
                          required
                          maxLength={240}
                          value={entry.label}
                          onChange={(e) => change("label", e.target.value)}
                        />
                      </Field>
                      {extra.map(([property, label]) => (
                        <Field key={property} label={label}>
                          {property === "technologies" ? (
                            <TokenField
                              values={(item.technologies as string[]) || []}
                              update={(v) => change(property, v)}
                            />
                          ) : (
                            <input
                              maxLength={240}
                              value={String(item[property] || "")}
                              onChange={(e) =>
                                change(property, e.target.value || null)
                              }
                            />
                          )}
                        </Field>
                      ))}
                    </div>
                    <div>
                      <Button
                        type="button"
                        className="secondary"
                        onClick={() =>
                          edit({
                            ...value,
                            [field]: value[field].filter((_, i) => i !== index),
                          })
                        }
                      >
                        Remove {name.toLowerCase()}
                      </Button>
                    </div>
                  </div>
                );
              })}
              <div>
                <Button
                  type="button"
                  className="secondary"
                  onClick={() =>
                    edit({
                      ...value,
                      [field]: [
                        ...value[field],
                        {
                          label: "",
                          ...(field === "projects" ? { technologies: [] } : {}),
                        },
                      ],
                    })
                  }
                >
                  Add {name.toLowerCase()}
                </Button>
              </div>
            </div>
          </details>
        </Card>
      ))}
      <Card>
        <label className="check">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          I confirm this profile reflects my skills and experience.
        </label>
        <ErrorNotice
          error={save.error || remove.error}
          retry={
            conflict
              ? () => {
                  void client.invalidateQueries({ queryKey: ["/profile"] });
                }
              : undefined
          }
        />
        <div className="actions">
          <Button
            type="submit"
            disabled={
              !confirmed || !value.technical_skills.length || save.isPending
            }
          >
            {save.isPending ? "Saving…" : "Save profile"}
          </Button>
          <Button
            type="button"
            className="secondary"
            onClick={() => {
              edit(initial.profile || blank);
              setResetVersion(resetVersion + 1);
              setStatus("Draft reset.");
            }}
          >
            Reset draft
          </Button>
          {initial.profile && (
            <Confirm
              label="Clear saved profile"
              title="Clear your candidate profile?"
              onConfirm={() => remove.mutate()}
              busy={remove.isPending}
            >
              Saved job compatibility may need recalculation.
            </Confirm>
          )}
        </div>
        <p role="status">{status}</p>
      </Card>
    </form>
  );
}
function TokenField({
  values,
  update,
}: {
  values: string[];
  update: (value: string[]) => void;
}) {
  const [text, setText] = useState(values.join(", "));
  return (
    <input
      maxLength={1000}
      value={text}
      onChange={(e) => {
        setText(e.target.value);
        update(split(e.target.value));
      }}
    />
  );
}
export function Candidate() {
  const current = useData<ProfileResponse>("/profile");
  return (
    <>
      <Heading
        title="Candidate profile"
        subtitle="Add the skills and experience you want your practice sessions to reflect."
      />
      <ErrorNotice
        error={current.error}
        retry={() => {
          void current.refetch();
        }}
      />
      {current.isPending && <Loading />}
      {current.data && (
        <>
          <p role="status" className="muted">
            {current.data.profile
              ? "A confirmed profile is saved."
              : "No confirmed profile is saved yet."}
          </p>
          <ProfileEditor
            key={current.data.revision ?? "new"}
            initial={current.data}
          />
        </>
      )}
    </>
  );
}
