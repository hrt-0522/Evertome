import { useTranslation } from "react-i18next";
import { useState } from "react";
import { ApiError, http, unwrap } from "../../api/http";
import type { components } from "../../api/schema";

type Schema = components["schemas"];
type Request = Schema["ExperimentRequest"];
type Choice = Schema["Choice-Input"];
type Candidate = Schema["Candidate"];
type Lineup = Request["lineups"][number];
const read = () =>
  Promise.all([unwrap(http.GET("/api/v1/experiment-models")), unwrap(http.GET("/api/v1/problem-sets"))]);
const submit = (body: Request) => unwrap(http.POST("/api/v1/experiments", { body }));
const button = "rounded-lg border px-3 py-2 text-sm hover:bg-muted disabled:opacity-50";
const select = "bg-background rounded-md border p-1.5 max-w-full";
function pick(c: Candidate, latest = c.latest): Choice {
  return {
    provider: c.provider,
    family: c.family,
    ...(latest ? { policy: "latest" } : { policy: "fixed", version: c.version ?? c.model_id }),
  };
}

function RoleRow({
  role,
  base,
  options,
  value,
  change,
  review,
}: {
  role: string;
  base: string;
  options: Candidate[];
  value?: Choice;
  change: (v?: Choice) => void;
  review: boolean;
}) {
  const labels = useTranslation().t("experimentForm", { returnObjects: true });
  const roles: Record<string, string> = labels.roles;
  const group = options.filter((c) => c.provider === value?.provider);
  const versions = group.filter((c) => c.family === value?.family);
  const latest = versions.filter((c) => c.latest);
  const selected =
    value?.policy === "latest" ? latest[0] : versions.find((c) => (c.version ?? c.model_id) === value?.version);
  return (
    <div className="flex flex-wrap items-center gap-2 border-t py-3">
      <div className="min-w-44 flex-1">
        <strong>{roles[role] ?? role}</strong>
        <div className="text-muted-foreground text-xs break-all">
          {labels.base} {base}
        </div>
      </div>
      {review ? (
        <span>
          {value
            ? [
                value.provider,
                value.family,
                value.policy === "latest" ? labels.latest : labels.fixed,
                selected?.model_id,
                value.effort,
              ]
                .filter(Boolean)
                .join(" · ")
            : base}
        </span>
      ) : !options.length ? (
        <span className="text-muted-foreground text-xs">{labels.unavailable}</span>
      ) : (
        <>
          <select
            aria-label={role + " " + labels.provider}
            className={select}
            value={value?.provider ?? ""}
            onChange={(e) => {
              const item = options.find((c) => c.provider === e.target.value);
              change(item ? pick(item) : undefined);
            }}
          >
            <option value="">{labels.reset}</option>
            {[...new Set(options.map((c) => c.provider))].map((p) => (
              <option key={p} value={p}>
                {p === "claude" ? "Claude" : "Codex"}
              </option>
            ))}
          </select>
          {value && selected && (
            <>
              <select
                className={select}
                aria-label={role + " " + labels.family}
                value={value.family}
                onChange={(e) => change(pick(group.find((c) => c.family === e.target.value)!))}
              >
                {[...new Set(group.map((c) => c.family))].map((f) => (
                  <option key={f}>{f}</option>
                ))}
              </select>
              <select
                className={select}
                aria-label={role + " " + labels.version}
                value={value.policy === "latest" ? "" : selected.model_id}
                onChange={(e) =>
                  change(
                    e.target.value
                      ? pick(
                          versions.find((c) => c.model_id === e.target.value)!,
                          false,
                        )
                      : pick(latest[0]),
                  )
                }
              >
                {latest.length === 1 && (
                  <option value="">
                    {labels.latest} · {latest[0].model_id}
                  </option>
                )}
                {versions.map((c) => (
                  <option value={c.model_id} key={c.model_id}>
                    {labels.fixed} · {c.model_id} ({labels.version} {c.version ?? labels.unknown})
                  </option>
                ))}
              </select>
              <select
                className={select}
                aria-label={role + " " + labels.effort}
                value={value.effort ?? ""}
                disabled={!selected.efforts.length}
                onChange={(e) => change({ ...value, effort: e.target.value || undefined })}
              >
                <option value="">{labels.standard}</option>
                {selected.efforts.map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </>
          )}
        </>
      )}
    </div>
  );
}

export function ExperimentForm({ load = read, create = submit }: { load?: typeof read; create?: typeof submit }) {
  const labels = useTranslation().t("experimentForm", { returnObjects: true });
  const roles: Record<string, string> = labels.roles;
  const [data, setData] = useState<Awaited<ReturnType<typeof read>>>();
  const [problem, setProblem] = useState("");
  const [lineup, setLineup] = useState<Lineup>("production");
  const [choices, setChoices] = useState<Record<string, Choice>>({});
  const [review, setReview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<Schema["ExperimentStarted"]>();
  const [copies, setCopies] = useState(2);
  const [simulate, setSimulate] = useState(true);
  async function open() {
    setBusy(true);
    setError("");
    try {
      const result = await load();
      setProblem(result[1].items[0]?.ref ?? "");
      setChoices({});
      setData(result);
      setReview(false);
    } catch {
      setError(labels.failed);
    } finally {
      setBusy(false);
    }
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      setSaved(
        await create({ problem_set: problem, lineups: [lineup], overrides: choices, copies, simulate, start: false }),
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : labels.invalid);
      setReview(false);
    } finally {
      setBusy(false);
    }
  }
  if (saved)
    return (
      <section className="bg-card rounded-xl border p-4">
        <h2>{labels.done}</h2>
        {saved.books.map((book) => (
          <details key={book.id} open>
            <summary>{book.id}</summary>
            {Object.entries(book.resolved_models ?? data?.[0].defaults[lineup] ?? {}).map(([r, id]) => (
              <div key={r}>
                {roles[r] ?? r} · {id} {book.role_models?.[r]?.choice.effort}
              </div>
            ))}
          </details>
        ))}
        <button
          className={button}
          onClick={() => {
            setSaved(undefined);
            setReview(false);
          }}
        >
          {labels.next}
        </button>
      </section>
    );
  return (
    <section className="bg-card rounded-xl border p-4 text-sm">
      {error && <p role="alert">{error}</p>}
      {!data ? (
        <button className={button} disabled={busy} onClick={open}>
          {busy ? labels.loading : labels.open}
        </button>
      ) : (
        <>
          <h2 className="mb-2 font-semibold">{review ? labels.review : labels.title}</h2>
          <p>{labels.about}</p>
          {Object.entries(data[0].errors).map(([p, msg]) => (
            <p key={p} role="alert">
              {p} · {msg}
            </p>
          ))}
          <fieldset disabled={review || busy} className="my-3 flex flex-wrap items-center gap-3">
            <label>
              {labels.set}{" "}
              <select className={select} value={problem} onChange={(e) => setProblem(e.target.value)}>
                {data[1].items.map((s) => (
                  <option value={s.ref} key={s.ref}>
                    {s.title} · {s.ref}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {labels.lineup}{" "}
              <select className={select} value={lineup} onChange={(e) => setLineup(e.target.value as Lineup)}>
                {Object.keys(data[0].defaults).map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <label>
              {labels.copies}{" "}
              <select className={select} value={copies} onChange={(e) => setCopies(Number(e.target.value))}>
                {[1, 2, 3].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            <label>
              <input type="checkbox" checked={simulate} onChange={(e) => setSimulate(e.target.checked)} />{" "}
              {labels.simulate}
            </label>
          </fieldset>
          {Object.entries(data[0].defaults[lineup]).map(([role, base]) => (
            <RoleRow
              key={role}
              role={role}
              base={base}
              options={data[0].candidates.filter((c) => c.roles.includes(role))}
              value={choices[role]}
              review={review}
              change={(v) => {
                const next = { ...choices };
                if (v) next[role] = v;
                else delete next[role];
                setChoices(next);
              }}
            />
          ))}
          <div className="flex flex-wrap gap-2">
            <button
              disabled={!problem || busy}
              className="bg-primary text-primary-foreground rounded-lg px-4 py-2"
              onClick={review ? save : () => setReview(true)}
            >
              {review ? labels.create : labels.confirm}
            </button>
            {review ? (
              <button className={button} disabled={busy} onClick={() => setReview(false)}>
                {labels.edit}
              </button>
            ) : (
              <button className={button} disabled={busy} onClick={open}>
                {labels.reload}
              </button>
            )}
          </div>
        </>
      )}
    </section>
  );
}
