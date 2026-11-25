import { useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, ClipboardList } from "lucide-react";
import { learning } from "./learningApi";
import { EmptyState, Intro, Meter, Status, useOperation } from "./LearningUI";
import type { Save, Start, Workspace } from "./learningTypes";

export default function Assessment({ data, save, begin, open, profile }: {
  data: Workspace; save: Save; begin: (start: Start) => Promise<void>; open: (id: string) => void; profile: () => void;
}) {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState(data.self_report?.answers ?? Array<string>(data.self_questions.length).fill(""));
  const [skill, setSkill] = useState(data.candidate.focus[0] || "");
  const [confidence, setConfidence] = useState(data.self_report?.confidence ?? {});
  const [editing, setEditing] = useState(!data.self_report);
  const [voice, setVoice] = useState(false);
  const field = useRef<HTMLTextAreaElement>(null);
  const { busy, error, run } = useOperation();
  const diagnostic = data.interviews.find(session => session.mode === "diagnostic");
  const advance = (value: number) => {
    setStep(value);
    requestAnimationFrame(() => field.current?.focus());
  };

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step + 1 < answers.length) {
      advance(step + 1);
      return;
    }
    void run("Saving your reflections…", async () => {
      save(await learning<Workspace>("/self-report", "PUT", { answers, confidence }));
      setEditing(false);
    });
  }

  if (!data.confirmed) return <EmptyState title="Start with your interview target" text="Confirm your profile so we can choose questions relevant to your goal.">
    <button className="learn-button primary" onClick={profile}>Set up your profile <ArrowRight size={16} /></button>
  </EmptyState>;

  return <>
    <Intro title="Initial assessment" description="Share what you’d like help with, then try a short interview to establish a starting point." />
    <div className="assessment-grid">
      <section className="learning-panel assessment-notes">
        <ClipboardList size={24} />
        <h2>Two parts, one starting point</h2>
        <ol><li><strong>Your perspective</strong><span>Five short reflections about your goals and experience.</span></li>
          <li><strong>Diagnostic interview</strong><span>Four primary questions with a 10-minute session window.</span></li></ol>
        <p>Confidence is recorded alongside your skill estimate. Each tells you something different.</p>
      </section>
      <section className="learning-panel flow-panel">
        {editing ? <form onSubmit={submit}>
          <p className="small-caps">Reflection {step + 1} of {answers.length}</p>
          <Meter label="Reflection progress" value={step + 1} max={answers.length} />
          <label className="assessment-answer">{data.self_questions[step]}
            <textarea key={step} ref={field} required minLength={3} maxLength={1800} rows={6} value={answers[step]}
              onChange={e => setAnswers(current => current.map((answer, index) => index === step ? e.target.value : answer))}
              placeholder="Write a few sentences in your own words." />
          </label>
          {step === answers.length - 1 && <div className="learning-form-grid">
            <label>Confidence topic (optional)<select value={skill} onChange={e => setSkill(e.target.value)}>
              <option value="">Choose a topic</option>{data.skills.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
            {skill && <label>Your confidence<select value={confidence[skill] || ""} onChange={e => {
              const value = e.target.value;
              setConfidence(previous => {
                const next = { ...previous };
                if (value) next[skill] = Number(value);
                else delete next[skill];
                return next;
              });
            }}><option value="">Choose a confidence level</option>
              {["Starting out", "A little confident", "Somewhat confident", "Mostly confident", "Very confident"]
                .map((item, index) => <option key={item} value={index + 1}>{item}</option>)}
            </select></label>}
          </div>}
          <div className="flow-actions"><button type="button" className="learn-button quiet" disabled={step === 0 || !!busy} onClick={() => advance(step - 1)}>
            <ArrowLeft size={16} />Back
          </button><button className="learn-button primary" disabled={!!busy}>
            {step + 1 === answers.length ? "Save reflections" : "Next question"} <ArrowRight size={16} />
          </button></div>
        </form> : <>
          <p className="small-caps">Reflections saved</p>
          <h2>Try the diagnostic interview</h2>
          <p className="muted">You’ll see one question at a time. Use real examples from your experience and explain your thinking as you go.</p>
          {data.voice_enabled && !diagnostic && <label className="flex-check"><input type="checkbox" checked={voice} onChange={e => setVoice(e.target.checked)} />Start in voice mode</label>}
          <div className="learning-actions">
            <button className="learn-button primary" disabled={!!busy} onClick={() => {
              if (diagnostic && (diagnostic.status !== "completed" || diagnostic.report?.score !== null || diagnostic.source === "private")) open(diagnostic.id);
              else void run("Choosing diagnostic questions…", () => begin({ mode: "diagnostic", input_mode: voice ? "voice" : "text" }));
            }}>{diagnostic?.status === "completed" && (diagnostic.report?.score !== null || diagnostic.source === "private") ? "Review diagnostic" :
              diagnostic?.status === "completed" ? "Retry diagnostic" : diagnostic ? "Resume diagnostic" : "Start diagnostic"} <ArrowRight size={16} /></button>
            <button className="learn-button secondary" disabled={!!busy} onClick={() => { setEditing(true); advance(0); }}>Edit reflections</button>
          </div>
        </>}
        <Status busy={busy} error={error} />
      </section>
    </div>
  </>;
}
