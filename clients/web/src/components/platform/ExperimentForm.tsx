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
const roles: Record<string, string> = {
  writer: "執筆",
  content_reviewer: "内容検査",
  planner: "計画",
  plan_reviewer: "計画レビュー",
  citation_reviewer: "出典検査",
  consistency_reviewer: "一貫性",
  figure_reviewer: "図の検査",
  finisher: "仕上げ",
  code_verifier: "コード検証",
  revision_judge: "修正判断",
  external_grader: "採点",
  chat: "チャット",
  research: "調査",
  requirements: "要件定義",
};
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
  const group = options.filter((c) => c.provider === value?.provider);
  const versions = group.filter((c) => c.family === value?.family);
  const latest = versions.filter((c) => c.latest);
  const selected =
    value?.policy === "latest" ? latest[0] : versions.find((c) => (c.version ?? c.model_id) === value?.version);
  return (
    <div className="flex flex-wrap items-center gap-2 border-t py-3">
      <div className="min-w-44 flex-1">
        <strong>{roles[role] ?? role}</strong>
        <div className="text-muted-foreground text-xs break-all">既定 {base}</div>
      </div>
      {review ? (
        <span>
          {value
            ? [
                value.provider,
                value.family,
                value.policy === "latest" ? "最新" : "固定",
                selected?.model_id,
                value.effort,
              ]
                .filter(Boolean)
                .join(" · ")
            : base}
        </span>
      ) : !options.length ? (
        <span className="text-muted-foreground text-xs">変更不可（未対応または未接続）</span>
      ) : (
        <>
          <select
            aria-label={role + " 提供元"}
            className={select}
            value={value?.provider ?? ""}
            onChange={(e) => {
              const item = options.find((c) => c.provider === e.target.value);
              change(item ? pick(item) : undefined);
            }}
          >
            <option value="">既定に戻す</option>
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
                aria-label={role + " 種類"}
                value={value.family}
                onChange={(e) => change(pick(group.find((c) => c.family === e.target.value)!))}
              >
                {[...new Set(group.map((c) => c.family))].map((f) => (
                  <option key={f}>{f}</option>
                ))}
              </select>
              <select
                className={select}
                aria-label={role + " 版"}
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
                {latest.length === 1 && <option value="">最新 · {latest[0].model_id}</option>}
                {versions.map((c) => (
                  <option value={c.model_id} key={c.model_id}>
                    固定 · {c.model_id}（版 {c.version ?? "不明"}）
                  </option>
                ))}
              </select>
              <select
                className={select}
                aria-label={role + " 推論"}
                value={value.effort ?? ""}
                disabled={!selected.efforts.length}
                onChange={(e) => change({ ...value, effort: e.target.value || undefined })}
              >
                <option value="">推論は既定</option>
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
      setError("候補を取得できません。接続を確認し再取得してください。");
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
      setError(err instanceof ApiError ? err.message : "作成できません。選択と接続を確認してください。");
      setReview(false);
    } finally {
      setBusy(false);
    }
  }
  if (saved)
    return (
      <section className="bg-card rounded-xl border p-4">
        <h2>実験を作成しました（読み取り専用）</h2>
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
          次の構成を試す
        </button>
      </section>
    );
  return (
    <section className="bg-card rounded-xl border p-4 text-sm">
      {error && <p role="alert">{error}</p>}
      {!data ? (
        <button className={button} disabled={busy} onClick={open}>
          {busy ? "候補を取得中…" : "実験を作成"}
        </button>
      ) : (
        <>
          <h2 className="mb-2 font-semibold">{review ? "構成の確認" : "役ごとのモデル"}</h2>
          <p>公開しない実験本を作ります。作成後、本の画面から開始してください。採点役は固定です。</p>
          {Object.entries(data[0].errors).map(([p, msg]) => (
            <p key={p} role="alert">
              {p} · {msg}
            </p>
          ))}
          <fieldset disabled={review || busy} className="my-3 flex flex-wrap items-center gap-3">
            <label>
              問題セット{" "}
              <select className={select} value={problem} onChange={(e) => setProblem(e.target.value)}>
                {data[1].items.map((s) => (
                  <option value={s.ref} key={s.ref}>
                    {s.title} · {s.ref}
                  </option>
                ))}
              </select>
            </label>
            <label>
              基準{" "}
              <select className={select} value={lineup} onChange={(e) => setLineup(e.target.value as Lineup)}>
                {Object.keys(data[0].defaults).map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <label>
              冊数{" "}
              <select className={select} value={copies} onChange={(e) => setCopies(Number(e.target.value))}>
                {[1, 2, 3].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            <label>
              <input type="checkbox" checked={simulate} onChange={(e) => setSimulate(e.target.checked)} />{" "}
              シミュレーション（実推論なし）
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
              {review ? "この構成で作成" : "構成を確認"}
            </button>
            {review ? (
              <button className={button} disabled={busy} onClick={() => setReview(false)}>
                編集に戻る
              </button>
            ) : (
              <button className={button} disabled={busy} onClick={open}>
                選択をリセットして再取得
              </button>
            )}
          </div>
        </>
      )}
    </section>
  );
}
