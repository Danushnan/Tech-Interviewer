import { ArrowRight, BookOpen, LoaderCircle, Route, ShieldCheck } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import type { Proposal, Save, Workspace } from "./learningTypes";
import { learning } from "./learningApi";

export function Brand() {
  return <span className="learning-brand"><span><Route size={20} /></span>Prepwise<span className="brand-dot">.</span></span>;
}

export function Intro({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <header className="learning-intro">
    <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
    {action}
  </header>;
}

export function Status({ busy, error }: { busy: string; error: string }) {
  return <>
    <div aria-live="polite" className={busy ? "learning-status" : "sr-only"}>
      {busy && <><LoaderCircle className="learning-spin" size={17} />{busy}</>}
    </div>
    {error && <p className="learning-error" role="alert">{error}</p>}
  </>;
}

export function useOperation() {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const pending = useRef(false);
  async function run(label: string, action: () => Promise<void>) {
    if (pending.current) return;
    pending.current = true;
    setError("");
    setBusy(label);
    try {
      await action();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong. Please try again.");
    } finally {
      pending.current = false;
      setBusy("");
    }
  }
  return { busy, error, setError, run };
}

export function EmptyState({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return <section className="learning-panel learning-empty">
    <BookOpen size={25} />
    <h2>{title}</h2>
    <p>{text}</p>
    {children}
  </section>;
}

export function Meter({ label, value, max }: { label: string; value: number; max: number }) {
  return <progress className="learning-meter" aria-label={label} value={value} max={max || 1} />;
}

export function ProposalList({ proposals, save }: { proposals: Proposal[]; save: Save }) {
  const { busy, error, run } = useOperation();
  const [editing, setEditing] = useState("");
  const [day, setDay] = useState("");
  const [priority, setPriority] = useState("");
  if (!proposals.length) return null;
  return <section className="learning-panel proposal-panel" aria-label="Proposed changes">
    <div className="section-title"><span className="section-icon"><ShieldCheck size={20} /></span>
      <div><h2>Review proposed changes</h2><p>Changes are applied when you approve them.</p></div>
    </div>
    {proposals.map(proposal => <div className="proposal-item" key={proposal.id}>
      <h3>{proposal.origin === "adaptation" ? "Interview-based adaptation" : "Plan change"}</h3>
      <p>{proposal.message}</p>
      <ul>{proposal.preview.map((change, i) => <li key={i}>{change}</li>)}</ul>
      <div className="learning-actions">
        <button className="learn-button primary" disabled={!!busy || editing === proposal.id} onClick={() => void run("Applying your changes…", async () =>
          save(await learning<Workspace>(`/plan/proposals/${proposal.id}/approve`, "POST")))}>
          Approve changes <ArrowRight size={15} />
        </button>
        <button className="learn-button secondary" disabled={!!busy} onClick={() => void run("Dismissing the proposal…", async () =>
          save(await learning<Workspace>(`/plan/proposals/${proposal.id}/dismiss`, "POST")))}>Dismiss</button>
        {proposal.editable && <button className="learn-button quiet" aria-expanded={editing === proposal.id}
          onClick={() => { setEditing(editing === proposal.id ? "" : proposal.id); setDay(""); setPriority(""); }}>Edit suggestion</button>}
      </div>
      {editing === proposal.id && <form className="task-editor" onSubmit={event => {
        event.preventDefault();
        void run("Updating the preview…", async () => {
          save(await learning<Workspace>(`/plan/proposals/${proposal.id}`, "PATCH", {
            day: day || null, priority: priority || null,
          }));
          setEditing("");
        });
      }}><label>Change scheduled date<input type="date" value={day} onChange={event => setDay(event.target.value)} /></label>
        <label>Change priority<select value={priority} onChange={event => setPriority(event.target.value)}>
          <option value="">Keep current priority</option>{["high", "medium", "low"].map(value => <option key={value}>{value}</option>)}
        </select></label>
        <div><button className="learn-button secondary" disabled={!!busy || (!day && !priority)}>Update preview</button></div>
      </form>}
    </div>)}
    <Status busy={busy} error={error} />
  </section>;
}
