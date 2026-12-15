import { useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Check, FileText, Plus, ShieldCheck, Trash2, Upload } from "lucide-react";
import { learning, request } from "./learningApi";
import { Intro, Status, useOperation } from "./LearningUI";
import type { Candidate, Claim, DocumentKey, Documents, Save, Source, Workspace } from "./learningTypes";

const documents = {
  cv: "CV", job_description: "Job description", cover_letter: "Cover letter",
} as const;
const kinds = {
  technical_skill: "Technical skills", role: "Previous roles", education: "Education", project: "Projects",
  experience: "Work and other experience", achievement: "Achievements", requirement: "Role requirements",
  responsibility: "Role responsibilities", preparation_topic: "Possible preparation topics",
};
const steps = ["Interview details", "Documents", "Review profile"];
type TargetHint = { text: string; excerpt: string };

export default function ProfileFlow({ data, save, next }: { data: Workspace; save: Save; next: () => void }) {
  const [editing, setEditing] = useState(!data.confirmed);
  const [step, setStep] = useState(0);
  const [candidate, setCandidate] = useState(data.candidate);
  const [files, setFiles] = useState(data.documents);
  const [claims, setClaims] = useState(data.claims);
  const [inferences, setInferences] = useState<string[]>([]);
  const [source, setSource] = useState<Source | null>(null);
  const [targets, setTargets] = useState<{ role?: TargetHint; company?: TargetHint }>({});
  const [confirmReset, setConfirmReset] = useState(false);
  const { busy, error, setError, run } = useOperation();
  const heading = useRef<HTMLHeadingElement>(null);
  const update = <K extends keyof Candidate>(key: K, value: Candidate[K]) => setCandidate(previous => ({ ...previous, [key]: value }));
  const changeStep = (value: number) => {
    setError("");
    setStep(value);
    requestAnimationFrame(() => heading.current?.focus());
  };

  async function fileSelected(key: DocumentKey, file?: File) {
    if (!file) return;
    await run(`Extracting your ${documents[key].toLowerCase()}…`, async () => {
      if (file.size > 5 * 1024 * 1024) throw new Error("Choose a file smaller than 5 MB or paste its text.");
      const form = new FormData();
      form.append("file", file);
      const result = await request<{ text: string; filename: string; truncated: boolean }>("/documents/extract", "POST", form);
      setFiles(previous => ({ ...previous, [key]: { filename: result.filename, text: result.text } }));
      if (result.truncated) setError("Only the first 16,000 characters were retained. Review the extracted text.");
    });
  }

  function patchClaim(index: number, patch: Partial<Claim>) {
    setClaims(previous => previous.map((claim, i) => i === index
      ? { ...claim, ...patch, ...(patch.text !== undefined || patch.kind !== undefined ? { source: "user", excerpt: "" } as const : {}) }
      : claim));
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step === 0) {
      changeStep(1);
      return;
    }
    if (step === 1) {
      if (data.confirmed && JSON.stringify(files) === JSON.stringify(data.documents) &&
          candidate.consent_ai === data.candidate.consent_ai) {
        changeStep(2);
        return;
      }
      void run("Identifying profile details to review…", async () => {
        const result = await learning<{ claims: Claim[]; inferences: string[]; source: Source; documents: Documents;
          target_role: TargetHint | null; target_company: TargetHint | null }>(
          "/profile/extract", "POST", { candidate, documents: files },
        );
        const corrected = data.confirmed ? claims.filter(claim => claim.source === "user" && !claim.excerpt) : [];
        const extracted = result.claims.filter(claim => !corrected.some(item => item.kind === claim.kind && item.text === claim.text));
        setClaims([...corrected, ...extracted].slice(0, 40));
        setFiles(result.documents);
        setInferences(result.inferences);
        setSource(result.source);
        setTargets({ role: result.target_role ?? undefined, company: result.target_company ?? undefined });
        changeStep(2);
      });
      return;
    }
    void run("Saving your confirmed profile…", async () => {
      save(await learning<Workspace>("/profile", "PUT", { candidate, documents: files, claims }));
      next();
    });
  }

  if (!editing) return <>
    <Intro title="Profile & settings" description="Manage your interview target, source documents and text-sharing preferences."
      action={<button className="learn-button primary" onClick={() => { setEditing(true); changeStep(0); }}>Edit profile <ArrowRight size={16} /></button>} />
    <section className="learning-panel settings-summary">
      <h2>{data.candidate.name}</h2>
      <p>{data.candidate.role}{data.candidate.company && ` at ${data.candidate.company}`}</p>
      <p>{data.candidate.minutes_per_day} minutes per day · {data.candidate.interview_type}</p>
      <p>External AI text sharing is {data.candidate.consent_ai ? "on" : "off"}.</p>
    </section>
    <section className="learning-panel settings-summary">
      <h2>Saved documents</h2>
      <p>Prepwise stores extracted text and file names. Original uploads are discarded after extraction.</p>
      {Object.entries(documents).map(([key, label]) => {
        const file = data.documents[key as DocumentKey];
        return <div className="setting-row" key={key}>
          <span><strong>{label}</strong><small>{file ? file.filename || "Pasted text" : "Empty"}</small></span>
          {file && <button className="learn-button secondary" disabled={!!busy} onClick={() =>
            void run("Removing the document…", async () => {
              const updated = await learning<Workspace>(`/documents/${key}`, "DELETE");
              save(updated); setFiles(updated.documents); setClaims(updated.claims);
            })}>Remove</button>}
        </div>;
      })}
    </section>
    <section className="learning-panel settings-summary">
      <h2>{data.synthetic ? "Reset synthetic workspace" : "Delete your workspace data"}</h2>
      <p>{data.synthetic ? "Start the study scenario again. Your personal workspace is separate." :
        "Remove your profile, documents, activities, transcripts and observations from this workspace."}</p>
      {confirmReset ? <div className="learning-actions">
        <button className="learn-button danger" disabled={!!busy} onClick={() => void run("Clearing this workspace…", async () => {
          const reset = await learning<Workspace>("", "DELETE");
          save(reset); setCandidate(reset.candidate); setFiles(reset.documents); setClaims(reset.claims);
          setConfirmReset(false); setEditing(true); changeStep(0);
        })}>Confirm {data.synthetic ? "reset" : "deletion"}</button>
        <button className="learn-button secondary" onClick={() => setConfirmReset(false)}>Cancel</button>
      </div> : <button className="learn-button secondary" onClick={() => setConfirmReset(true)}>
        {data.synthetic ? "Reset demo" : "Delete workspace data"}
      </button>}
    </section>
    <Status busy={busy} error={error} />
  </>;

  return <div className="flow-wrap">
    <ol className="flow-steps" aria-label="Onboarding progress">
      {steps.map((label, index) => <li key={label} className={index <= step ? "reached" : ""} aria-current={index === step ? "step" : undefined}>
        <span>{index < step ? <Check size={14} /> : index + 1}</span>{label}
      </li>)}
    </ol>
    <section className="learning-panel flow-panel">
      <h1 ref={heading} tabIndex={-1}>{steps[step]}</h1>
      <p className="flow-description">{[
        "Tell us what you’re preparing for and how much time you have.",
        "Bring a CV, job description or notes about your experience. Each source is optional.",
        "Check the details before saving. Correct any wording and add anything that was missed.",
      ][step]}</p>
      <form onSubmit={submit}>
        <fieldset disabled={!!busy} className="flow-fields">
          {step === 0 && <div className="learning-form-grid">
            <label>Your name<input required maxLength={80} value={candidate.name} onChange={e => update("name", e.target.value)} /></label>
            <label>Target role<input required minLength={2} maxLength={120} value={candidate.role} onChange={e => update("role", e.target.value)} /></label>
            <label>Company <span className="optional">(optional)</span><input maxLength={120} value={candidate.company} onChange={e => update("company", e.target.value)} /></label>
            <label>Experience level<select value={candidate.experience} onChange={e => update("experience", e.target.value)}>
              {["Student / recent graduate", "Early career", "Career changer"].map(value => <option key={value}>{value}</option>)}
            </select></label>
            <label>Interview type<select value={candidate.interview_type} onChange={e => update("interview_type", e.target.value)}>
              {["General", "Behavioural", "Technical", "CV and projects", "Mixed"].map(value => <option key={value}>{value}</option>)}
            </select></label>
            <label>Daily preparation (minutes)<input required type="number" min={5} max={120} value={candidate.minutes_per_day}
              onChange={e => update("minutes_per_day", e.target.valueAsNumber || 0)} /></label>
            <label className="flex-check span-two"><input type="checkbox" checked={candidate.interview_date === null}
              onChange={e => update("interview_date", e.target.checked ? null : data.today)} />I don’t know the interview date yet</label>
            {candidate.interview_date !== null ? <label>Interview date<input required type="date" min={data.today} value={candidate.interview_date}
              onChange={e => update("interview_date", e.target.value)} /></label> :
              <label>Preparation period (days)<input required type="number" min={1} max={180} value={candidate.horizon_days}
                onChange={e => update("horizon_days", e.target.valueAsNumber || 0)} /></label>}
          </div>}
          {step === 1 && <>
            <div className="privacy-note"><ShieldCheck size={19} /><span>Files are read on this server and discarded after extraction. Your saved text and confirmed profile stay in this workspace.</span></div>
            <p className="muted">PDF, DOCX or TXT · Up to 5 MB per file. You can also paste text.</p>
            {(Object.keys(documents) as DocumentKey[]).map(key =>
              <section className="upload-card" key={key}>
                <div className="upload-heading"><FileText size={19} /><div><h2>{documents[key]}</h2>
                  <small>{files[key]?.filename ? `${files[key]?.filename} · Extracted` : files[key]?.text ? "Text added" : "Optional"}</small></div>
                  <label className="learn-button secondary file-button"><Upload size={15} />{files[key]?.filename ? "Replace file" : "Upload file"}
                    <input className="sr-only" type="file" aria-label={`Upload ${documents[key]}`} accept=".pdf,.docx,.txt"
                      onChange={e => { const file = e.target.files?.[0]; e.target.value = ""; void fileSelected(key, file); }} />
                  </label>
                  {files[key] && <button type="button" className="icon-action" aria-label={`Remove ${documents[key]}`}
                    onClick={() => setFiles(previous => ({ ...previous, [key]: null }))}><Trash2 size={17} /></button>}
                </div>
                <label className="sr-only" htmlFor={key}>{documents[key]} text</label>
                <textarea id={key} value={files[key]?.text || ""} maxLength={16000} rows={files[key]?.text ? 4 : 2}
                  placeholder={`Paste your ${documents[key].toLowerCase()} here`}
                  onChange={e => { const text = e.target.value; setFiles(previous => ({
                    ...previous, [key]: text ? { filename: previous[key]?.filename || "", text } : null,
                  })); }} />
              </section>)}
            <label>Experience or context to enter manually<textarea rows={4} value={files.manual} maxLength={8000}
              onChange={e => setFiles(previous => ({ ...previous, manual: e.target.value }))}
              placeholder="For example, a project you worked on or a responsibility you’d like to prepare for." /></label>
            {!data.synthetic && <label className="consent-control"><input type="checkbox" checked={candidate.consent_ai} disabled={!data.ai_configured && !candidate.consent_ai}
              onChange={e => update("consent_ai", e.target.checked)} />
              <span><strong>Allow external AI text processing</strong><small>{data.ai_configured ?
                `When enabled, ${data.provider} receives document text for extraction and relevant profile details, confirmed answers and plan requests during coaching. Audio is processed locally.` :
                "A provider needs to be configured to enable AI. You can use private practice with local guides or try the synthetic demo."}</small></span>
            </label>}
          </>}
          {step === 2 && <>
            {source === "private" && candidate.consent_ai && <p role="status" className="muted">
              AI extraction was unavailable. Prepwise extracted the details below locally.
            </p>}
            <p className="muted">{source === "ai" ? "AI-extracted details include source excerpts for review." :
              "Review source excerpts where available. You can enter details manually."} Edited claims are marked as your input.</p>
            {(["role", "company"] as const).map(key => {
              const hint = targets[key];
              if (!hint || hint.text === candidate[key] || hint.text.length > 120) return null;
              return <div className="setting-row" key={key}><div><strong>Suggested {key}</strong>
                <p>{hint.text}</p><small>Job description · “{hint.excerpt}”</small></div>
                <button className="learn-button secondary" type="button" onClick={() => update(key, hint.text)}>Use this {key}</button>
              </div>;
            })}
            {inferences.length > 0 && <div className="privacy-note"><span><strong>Suggestions to consider</strong>
              <ul>{inferences.map((inference, index) => <li key={index}>{inference}</li>)}</ul></span></div>}
            {claims.length === 0 && <p className="muted">There are no extracted details yet. Add a detail or continue with your interview target.</p>}
            {claims.map((claim, index) => <div className="claim-row" key={index}>
              <label className="sr-only" htmlFor={`kind-${index}`}>Detail type {index + 1}</label>
              <select id={`kind-${index}`} value={claim.kind} onChange={e => patchClaim(index, { kind: e.target.value })}>
                {Object.entries(kinds).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select>
              <label className="sr-only" htmlFor={`claim-${index}`}>Profile detail {index + 1}</label>
              <textarea id={`claim-${index}`} required rows={2} value={claim.text} maxLength={600}
                onChange={e => patchClaim(index, { text: e.target.value })} />
              <button className="icon-action" type="button" aria-label={`Remove profile detail ${index + 1}`}
                onClick={() => setClaims(previous => previous.filter((_, i) => i !== index))}><Trash2 size={17} /></button>
              <small>{claim.source === "user" ? "Your input" : documents[claim.source]}{claim.excerpt && ` · “${claim.excerpt}”`}</small>
            </div>)}
            <button className="learn-button secondary" type="button" disabled={claims.length >= 40}
              onClick={() => setClaims(previous => [...previous, { text: "", kind: "project", source: "user", excerpt: "" }])}>
              <Plus size={16} />Add a profile detail
            </button>
          </>}
        </fieldset>
        <Status busy={busy} error={error} />
        <div className="flow-actions">
          {step > 0 ? <button type="button" className="learn-button quiet" disabled={!!busy} onClick={() => changeStep(step - 1)}>
            <ArrowLeft size={16} />Back
          </button> : <span />}
          <button className="learn-button primary" disabled={!!busy}>
            {["Continue to documents", "Review extracted profile", "Confirm profile"][step]} <ArrowRight size={16} />
          </button>
        </div>
      </form>
    </section>
  </div>;
}
