import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  api,
  params,
  type History,
  type Recommendation,
  type Report,
  type RoadmapItem,
  type Progress,
} from "./api";
import {
  Button,
  Card,
  Confirm,
  Empty,
  ErrorNotice,
  Field,
  Heading,
  Loading,
  useData,
} from "./ui";
import { SessionOptions } from "./report-ui";
const pathId = (value: string) => encodeURIComponent(value);
function RoadmapCard({
  item,
  children,
}: {
  item: Recommendation;
  children?: React.ReactNode;
}) {
  return (
    <Card>
      <div className="row">
        <h3>{item.topic}</h3>
        <span className="pill">{item.priority}</span>
      </div>
      <div className="stack compact">
        <p>{item.evidence}</p>
        <div className="inset">
          <p>
            <strong>Objective</strong> · {item.objective}
          </p>
          <p>
            <strong>Activity</strong> · {item.activity}
          </p>
          <p>
            <strong>Completion criterion</strong> · {item.criterion}
          </p>
        </div>
        {children}
      </div>
    </Card>
  );
}
export function Roadmaps() {
  const client = useQueryClient();
  const [search, setSearch] = useSearchParams();
  const session = search.get("session") || "";
  const sessions = useData<History>("/history?limit=100");
  const [offset, setOffset] = useState(0);
  const ids = useData<string[]>("/roadmaps" + params({ offset, limit: 20 }));
  const saved = useData<RoadmapItem[]>(
    "/roadmaps/" + pathId(session),
    !!session,
  );
  const preview = useData<Report>("/history/" + pathId(session), !!session);
  const refresh = () => {
    void client.invalidateQueries({
      predicate: (q) => String(q.queryKey[0]).startsWith("/roadmaps"),
    });
  };
  const save = useMutation({
    mutationFn: () =>
      api<RoadmapItem[]>("/roadmaps", "POST", { session_id: session }),
    onSuccess: refresh,
  });
  const update = useMutation({
    mutationFn: ({ item, status }: { item: RoadmapItem; status: Progress }) =>
      api(
        "/roadmaps/" + pathId(session) + "/items/" + pathId(item.id),
        "PATCH",
        { revision: item.revision, status },
      ),
    onSuccess: refresh,
    onError: refresh,
  });
  const remove = useMutation({
    mutationFn: () => api("/roadmaps/" + pathId(session), "DELETE"),
    onSuccess: refresh,
  });
  const missing =
    saved.error instanceof Error &&
    "status" in saved.error &&
    saved.error.status === 404;
  const open = (id: string) => setSearch(id ? { session: id } : {});
  return (
    <>
      <Heading
        title="Learning roadmaps"
        subtitle="Turn interview findings into a prioritized plan you can work through."
      />
      <div className="split">
        <div className="stack">
          <Card title="Select an interview">
            <Field label="Interview session">
              <select value={session} onChange={(e) => open(e.target.value)}>
                {session &&
                  !sessions.data?.items.some((item) => item.id === session) && (
                    <option value={session}>Selected interview</option>
                  )}
                <SessionOptions items={sessions.data?.items || []} />
              </select>
            </Field>
            <ErrorNotice
              error={
                sessions.error ||
                preview.error ||
                (missing ? null : saved.error) ||
                save.error ||
                update.error ||
                remove.error
              }
            />
            {!session && (
              <Empty title="Select a completed interview to see its priorities" />
            )}
            {session && saved.isPending && <Loading />}
            {missing && !!preview.data?.learning_roadmap.length && (
              <div className="actions">
                <Button onClick={() => save.mutate()} disabled={save.isPending}>
                  Save learning roadmap
                </Button>
              </div>
            )}
            {saved.data && (
              <div className="actions">
                <Confirm
                  label="Delete roadmap"
                  title="Delete this roadmap?"
                  onConfirm={() => remove.mutate()}
                  busy={remove.isPending}
                >
                  Saved progress will be removed.
                </Confirm>
              </div>
            )}
          </Card>
          {saved.data?.map((item) => (
            <RoadmapCard key={item.id} item={item}>
              <Field label="Progress">
                <select
                  disabled={update.isPending}
                  value={item.status}
                  onChange={(e) =>
                    update.mutate({ item, status: e.target.value as Progress })
                  }
                >
                  {["Not started", "In progress", "Completed"].map((status) => (
                    <option key={status}>{status}</option>
                  ))}
                </select>
              </Field>
            </RoadmapCard>
          ))}
          {missing &&
            preview.data?.learning_roadmap.map((item) => (
              <RoadmapCard key={item.topic} item={item} />
            ))}
          {missing && preview.data?.learning_roadmap.length === 0 && (
            <Empty title="No recommendations were generated for this interview" />
          )}
        </div>
        <Card title="Saved roadmaps">
          <ErrorNotice
            error={ids.error}
            retry={() => {
              void ids.refetch();
            }}
          />
          {ids.isPending && <Loading />}
          {ids.data?.length === 0 && (
            <Empty title="No saved roadmaps on this page" />
          )}
          {ids.data?.map((id, i) => (
            <div className="row list-row" key={id}>
              <span>
                {sessions.data?.items.find((item) => item.id === id)?.role ||
                  "Saved roadmap " + (offset + i + 1)}
              </span>
              <Button className="secondary" onClick={() => open(id)}>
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
              disabled={(ids.data?.length || 0) < 20}
              onClick={() => setOffset(offset + 20)}
            >
              Next
            </Button>
          </div>
        </Card>
      </div>
    </>
  );
}
