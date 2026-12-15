import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Clock3, Keyboard, Mic, Volume2 } from "lucide-react";
import { formatTime, learning } from "./learningApi";
import { Brand, EmptyState, Intro, Meter, Status, useOperation } from "./LearningUI";
import type { InputMode, Interview, Mode, Save, Start, Workspace } from "./learningTypes";
import VoiceInput, { type Transcript } from "./VoiceInput";

const modes: { id: Mode; title: string; description: string; count: string }[] = [
  { id: "full", title: "Full tailored mock", description: "A realistic mix of behavioural, project and technical questions.", count: "8 questions" },
  { id: "behavioural", title: "Behavioural", description: "Practise teamwork, ownership and examples from your experience.", count: "4 questions" },
  { id: "cv", title: "CV & projects", description: "Explain your individual contribution, decisions and outcomes.", count: "4 questions" },
  { id: "technical", title: "Technical concepts", description: "Work through concepts and explain your assumptions.", count: "4 questions" },
  { id: "weak", title: "Priority skills", description: "Focus on the skills most relevant to your preparation right now.", count: "3 questions" },
  { id: "custom", title: "Choose topics", description: "Choose up to four skills for a short, focused interview.", count: "Up to 3 questions" },
];

export function PracticeSetup({ data, begin, open, profile }: {
  data: Workspace; begin: (start: Start) => Promise<void>; open: (id: string) => void; profile: () => void;
}) {
  const [mode, setMode] = useState<Mode>("full");
  const [input, setInput] = useState<InputMode>("text");
  const [topics, setTopics] = useState<string[]>([]);
  const { busy, error, run } = useOperation();
  const resume = data.interviews.find(session => session.mode !== "diagnostic" && session.status !== "completed");
  const stories = data.tasks.filter(task => task.kind === "star" && task.completed && data.activities[task.id]);
  if (!data.confirmed) return <EmptyState title="Set an interview target" text="A confirmed profile helps us choose relevant practice questions.">
    <button className="learn-button primary" onClick={profile}>Set up your profile</button>
  </EmptyState>;
  return <>
    <Intro title="Practice interviews" description="Choose the kind of interview you’d like to work on." />
    {resume && <section className="learning-panel resume-panel">
      <div><h2>{resume.title}</h2><p>{resume.questions_answered} of {resume.total_questions} answered</p></div>
      <button className="learn-button primary" onClick={() => open(resume.id)}>Resume interview <ArrowRight size={16} /></button>
    </section>}
    {stories.length > 0 && <details className="learning-panel plan-history practice-stories">
      <summary>Review your saved STAR stories</summary>
      {stories.map(task => <div key={task.id}>
        <h2>{task.title}</h2>
        {Object.entries(data.activities[task.id].fields).filter(([, detail]) => detail).map(([field, detail]) =>
          <p key={field}><strong>{field.charAt(0).toUpperCase() + field.slice(1)}</strong> {detail}</p>)}
      </div>)}
    </details>}
    <form onSubmit={e => { e.preventDefault(); void run("Choosing your questions…", () =>
      begin({ mode, input_mode: input, skill_ids: mode === "custom" ? topics : [] })); }}>
      <fieldset className="practice-modes" disabled={!!busy || !!resume}>
        <legend className="sr-only">Interview type</legend>
        {modes.map(item => <label className={mode === item.id ? "mode-card selected" : "mode-card"} key={item.id}>
          <input type="radio" name="mode" checked={mode === item.id} onChange={() => setMode(item.id)} />
          <span><strong>{item.title}</strong><small>{item.count}</small><span>{item.description}</span></span>
        </label>)}
      </fieldset>
      {mode === "custom" && <fieldset className="learning-panel custom-skills" disabled={!!busy || !!resume}>
        <legend className="sr-only">Choose up to four skills</legend><h2>Choose your topics</h2>
        {data.skills.map(skill => <label className="flex-check" key={skill.id}>
          <input type="checkbox" checked={topics.includes(skill.id)} disabled={topics.length >= 4 && !topics.includes(skill.id)}
            onChange={e => setTopics(previous => e.target.checked ? [...previous, skill.id] : previous.filter(id => id !== skill.id))} />{skill.name}
        </label>)}
      </fieldset>}
      <section className="learning-panel input-selector">
        <fieldset disabled={!!busy || !!resume}>
          <legend>How would you like to answer?</legend>
          <label className="flex-check"><input type="radio" name="input" checked={input === "text"} onChange={() => setInput("text")} /><Keyboard size={17} />Text</label>
          <label className="flex-check"><input type="radio" name="input" checked={input === "voice"} disabled={!data.voice_enabled}
            onChange={() => setInput("voice")} /><Mic size={17} />Voice</label>
        </fieldset>
        <p>{data.voice_enabled ? "Voice answers are transcribed locally for you to edit. You can switch to text during the interview." :
          "Voice practice requires local Whisper on this server. Text practice is available now."}</p>
      </section>
      <Status busy={busy} error={error} />
      <button className="learn-button primary" disabled={!!busy || !!resume || (mode === "custom" && topics.length === 0)}>
        Start interview <ArrowRight size={16} />
      </button>
    </form>
    <p className="practice-disclosure muted">Questions are tailored for practice. Actual employer interviews may vary.</p>
  </>;
}

export function InterviewRoom({ data, session, update, save, leave, report }: {
  data: Workspace; session: Interview; update: (session: Interview) => void; save: Save; leave: () => void; report: () => void;
}) {
  const [clock, setClock] = useState(Date.now());
  const [ending, setEnding] = useState(false);
  const [input, setInput] = useState(session.input_mode);
  const { busy, error, run } = useOperation();
  useEffect(() => {
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const ended = session.status !== "active";
  const expires = new Date(session.expires_at).getTime();
  const elapsed = Math.max(0, Math.floor((Math.min(clock, expires) - new Date(session.started_at).getTime()) / 1000));
  const expired = clock >= expires;
  const primary = Math.min(session.position + 1, session.total_questions);

  async function finalise(toPrivate = false) {
    if (!ended && !expired) return;
    await run("Reviewing your interview answers…", async () => {
      save(await learning<Workspace>(`/interviews/${session.id}/finish${toPrivate ? "?private=true" : ""}`, "POST"));
      report();
    });
  }

  return <div className="interview-shell">
    <header className="interview-header">
      <Brand />
      <button className="learn-button quiet" disabled={!!busy} onClick={leave}><ArrowLeft size={16} />Save & leave</button>
    </header>
    <main className="interview-content">
      {data.synthetic && <div className="mode-strip"><strong>Synthetic demo</strong><span>Use the fictional candidate’s experience.</span></div>}
      <Intro title={session.title} description="Tailored practice questions" />
      <div className="interview-progress">
        <span>{ended || expired ? `${session.questions_answered} questions answered` : `Question ${primary} of ${session.total_questions}`}</span>
        <span><Clock3 size={16} /> {formatTime(session.duration_seconds ?? elapsed)}</span>
        <Meter label="Primary question progress" value={ended || expired ? session.questions_answered : primary} max={session.total_questions} />
      </div>
      {!!session.turns.length && <details className="learning-panel conversation">
        <summary>Earlier turns · {session.turns.length}</summary>
        {session.turns.map(turn => <div key={turn.id}><p><strong>Interviewer</strong> {turn.question}</p>
          <p><strong>You</strong> {turn.answer || "Skipped"}</p></div>)}
      </details>}
      {ended || expired ? <section className="learning-panel interview-finish">
        <h2>{expired && !ended ? "Practice time is up" : "Interview finished"}</h2>
        <p>{session.questions_answered > 0 ? "Your submitted answers are saved. Review them to see what to practise next." :
          "There are no saved answers for this session. You can still close it and start again."}</p>
        <div className="learning-actions"><button className="learn-button primary" disabled={!!busy}
          onClick={() => void finalise()}>Generate feedback <ArrowRight size={16} /></button>
          {error && session.source === "ai" && <button className="learn-button secondary" disabled={!!busy}
            onClick={() => void finalise(true)}>Use private checklist</button>}</div>
        <Status busy={busy} error={error} />
      </section> : session.prompt && <>
        <AnswerCard key={session.prompt.id} session={session} input={input} setInput={setInput}
          voiceEnabled={data.voice_enabled} update={update} ending={ending} />
        {ending ? <section className="end-confirm learning-panel">
          <p>End this interview and review the answers you’ve submitted?</p>
          <div className="learning-actions"><button className="learn-button danger" disabled={!!busy} onClick={() =>
            void run("Ending your interview…", async () => {
              update(await learning<Interview>(`/interviews/${session.id}/end`, "POST"));
              setEnding(false);
            })}>Confirm end</button><button className="learn-button secondary" disabled={!!busy} onClick={() => setEnding(false)}>Continue interview</button></div>
          <Status busy={busy} error={error} />
        </section> : <button className="learn-button quiet end-button" onClick={() => setEnding(true)}>End interview</button>}
      </>}
    </main>
  </div>;
}

function AnswerCard({ session, input, setInput, voiceEnabled, update, ending }: {
  session: Interview; input: InputMode; setInput: (mode: InputMode) => void; voiceEnabled: boolean;
  update: (session: Interview) => void; ending: boolean;
}) {
  const [answer, setAnswer] = useState("");
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [voiceBusy, setVoiceBusy] = useState(false);
  const { busy, error, run } = useOperation();
  const questionHeading = useRef<HTMLHeadingElement>(null);
  const prompt = session.prompt!;
  useEffect(() => {
    questionHeading.current?.focus();
    return () => { window.speechSynthesis?.cancel(); };
  }, []);

  function submit(value: string | null) {
    void run(value ? "Saving your answer…" : "Moving to the next question…", async () => {
      update(await learning<Interview>(`/interviews/${session.id}/turn`, "POST", {
        prompt_id: prompt.id, answer: value, speech: value ? transcript?.speech : undefined,
        speech_receipt: value ? transcript?.receipt : undefined,
      }));
    });
  }

  return <section className="learning-panel answer-card">
    <div className="section-title answer-title"><div><p className="small-caps">{prompt.followup ? "Follow-up question" : "Interviewer"}</p>
      <h2 tabIndex={-1} ref={questionHeading}>{prompt.question}</h2></div>
      {"speechSynthesis" in window && <button className="icon-action" aria-label="Read question aloud" onClick={() => {
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(new SpeechSynthesisUtterance(prompt.question));
      }}><Volume2 size={20} /></button>}
    </div>
    <form onSubmit={(event: FormEvent) => { event.preventDefault(); submit(answer); }}>
      {voiceEnabled && <div className="learning-actions input-tabs" aria-label="Answer format">
        <button type="button" className={input === "text" ? "learn-button accent" : "learn-button quiet"} aria-pressed={input === "text"}
          onClick={() => setInput("text")}><Keyboard size={16} />Text</button>
        <button type="button" className={input === "voice" ? "learn-button accent" : "learn-button quiet"} aria-pressed={input === "voice"}
          onClick={() => setInput("voice")}><Mic size={16} />Voice</button>
      </div>}
      {input === "voice" && voiceEnabled && <VoiceInput disabled={!!busy || ending} onBusy={setVoiceBusy} onTranscript={result => {
        setTranscript(result);
        if (result) setAnswer(result.text);
      }} />}
      <label>{transcript ? "Review and edit your transcript" : "Your answer"}<textarea required minLength={3} maxLength={6000} rows={6} value={answer}
        onChange={e => setAnswer(e.target.value)} placeholder="Write your response here…" disabled={!!busy || ending} /></label>
      <div className="learning-actions answer-actions">
        <button className="learn-button primary" disabled={!!busy || voiceBusy || ending || answer.trim().length < 3}>Submit answer <ArrowRight size={16} /></button>
        <button className="learn-button secondary" type="button" disabled={!!busy || voiceBusy || ending}
          onClick={() => submit(null)}>Skip question</button>
      </div>
      <Status busy={busy} error={error} />
    </form>
  </section>;
}
