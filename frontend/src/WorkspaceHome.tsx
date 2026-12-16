import { useRef, useState } from "react";
import { ArrowRight, BookOpen, CalendarDays, ClipboardList, Clock3, MessageSquare, RotateCcw, Target } from "lucide-react";
import { displayDate, learning } from "./learningApi";
import { EmptyState, Intro, Meter, Status, useOperation } from "./LearningUI";
import { TaskRow } from "./PlanFlow";
import type { Bank, Page, Save, Start, Task, Workspace } from "./learningTypes";

type HomeProps = {
  data: Workspace; save: Save; navigate: (page: Page) => void; openTask: (task: Task) => void; openInterview: (id: string) => void;
};

export function Dashboard({ data, save, navigate, openTask, openInterview }: HomeProps) {
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetComplete, setResetComplete] = useState(false);
  const resetButton = useRef<HTMLButtonElement>(null);
  const { busy, error, setError, run } = useOperation();
  const today = data.tasks.filter(task => task.date === data.today);
  const current = today.find(task => !task.completed);
  const diagnostic = data.interviews.find(item => item.mode === "diagnostic" && item.status === "completed");
  const recent = data.interviews.find(item => item.mode !== "diagnostic" && item.status === "completed");
  const priorities = data.skills.filter(item => data.candidate.focus.includes(item.id));
  const skillPreview = [...data.skills].filter(item => item.score !== null).sort((a, b) => a.score! - b.score!).slice(0, 3);
  const days = data.days_left;
  const nextAction = !data.confirmed ? () => navigate("profile") :
    !data.generated ? () => diagnostic ? openInterview(diagnostic.id) : navigate("assessment") :
    current ? () => openTask(current) : () => navigate("practice");
  const nextLabel = !data.confirmed ? "Set up your interview" : !data.generated ?
    diagnostic ? "Review diagnostic" : "Continue to assessment" : current ? "Continue today’s prep" : "Start a practice interview";
  const countdown = !data.confirmed ? "Set your target" : days < 0 ? "Window ended" : days === 0 ?
    data.candidate.interview_date ? "Interview today" : "Period ends today" : `${days} ${days === 1 ? "day" : "days"} left`;

  function closeReset() {
    setConfirmReset(false);
    resetButton.current?.focus();
  }

  return <>
    <Intro title={data.confirmed ? `Welcome, ${data.candidate.name.trim().split(/\s+/)[0]}` : "Interview preparation"}
      description={data.confirmed ? "Pick up where you left off and focus on what will help next." : "Create a plan around your experience, interview target and available time."}
      action={<div className="learning-actions">
        <span className="date-chip"><CalendarDays size={17} />{displayDate(data.today, true)}</span>
        <button ref={resetButton} className="learn-button danger" aria-expanded={confirmReset}
          aria-controls="dashboard-reset" onClick={() => {
            if (busy) return;
            setError("");
            setResetComplete(false);
            setConfirmReset(!confirmReset);
          }}><RotateCcw aria-hidden="true" size={16} />Reset workspace</button>
      </div>} />
    <section id="dashboard-reset" className="learning-panel dashboard-reset" aria-labelledby="dashboard-reset-title" hidden={!confirmReset}>
      <h2 id="dashboard-reset-title">Reset {data.synthetic ? "the demo" : "your personal workspace"}?</h2>
      <p>{data.synthetic ? "This clears your progress and restores the demo’s starting profile and documents." :
        "This permanently removes your profile, documents, preparation plan and interview history from this workspace."}</p>
      <div className="learning-actions">
        <button className="learn-button danger" disabled={!!busy} onClick={() => void run("Resetting this workspace…", async () => {
          save(await learning<Workspace>("", "DELETE"));
          setResetComplete(true);
          closeReset();
        })}>Confirm reset</button>
        <button className="learn-button secondary" disabled={!!busy} onClick={closeReset}>Cancel</button>
      </div>
      <Status busy={busy} error={error} />
    </section>
    <div role="status" className={resetComplete ? "info-line dashboard-reset-result" : "sr-only"}>
      {resetComplete && "Workspace reset. You can now set up another interview."}
    </div>
    <section className="dashboard-target">
      <div><span className="target-label"><Target size={16} />{data.confirmed ? "Your interview target" : "Get started"}</span>
        <h2>{data.confirmed ? data.candidate.role : "Prepare for your next tech interview"}</h2>
        <p>{data.confirmed ? [data.candidate.company, data.candidate.interview_type, `${data.candidate.minutes_per_day} min per day`].filter(Boolean).join(" · ") :
          "Set a goal, try a short diagnostic and get a plan you can shape as you go."}</p>
        <button className="learn-button primary" onClick={nextAction}>{nextLabel} <ArrowRight size={17} /></button></div>
      {data.confirmed && <div className="target-countdown">
        <span>{data.candidate.interview_date ? "Interview countdown" : "Preparation period"}</span>
        <strong>{countdown}</strong>
        <small>{data.candidate.interview_date ? displayDate(data.candidate.interview_date, true) : `Ends ${displayDate(data.deadline)}`}</small>
      </div>}
    </section>
    {!data.generated && <section className="learning-panel onboarding-map">
      <h2>Your starting steps</h2>
      <div>{[
        { title: "Confirm your profile", done: data.confirmed, to: "profile" as const, icon: BookOpen },
        { title: "Try a short diagnostic", done: !!diagnostic, to: "assessment" as const, icon: MessageSquare },
        { title: "Build a preparation plan", done: false, to: "plan" as const, icon: CalendarDays },
      ].map(({ title, done, to, icon: Icon }) => <button className="setup-step" key={to} onClick={() => navigate(to)}>
        <span className="section-icon"><Icon size={18} /></span><span><strong>{title}</strong><small>{done ? "Completed" : "To do"}</small></span><ArrowRight size={16} />
      </button>)}</div>
    </section>}
    {data.generated && <>
      <div className="dashboard-metrics">
        <section className="learning-panel metric"><span><ClipboardList size={18} />Today’s activities</span>
          <strong>{data.progress.today_completed}<small> / {data.progress.today_total}</small></strong>
          <Meter label="Today's activity progress" value={data.progress.today_completed} max={data.progress.today_total} /></section>
        <section className="learning-panel metric"><span><Clock3 size={18} />Time remaining today</span>
          <strong>{data.progress.minutes_remaining}<small> min</small></strong></section>
        <section className="learning-panel metric"><span><Target size={18} />Overall plan progress</span>
          <strong>{data.progress.overall_completed}<small> / {data.progress.overall_total}</small></strong>
          <Meter label="Overall plan progress" value={data.progress.overall_completed} max={data.progress.overall_total} /></section>
      </div>
      <div className="dashboard-grid">
        <div className="column-stack">
          <section className="learning-panel dashboard-panel">
            <div className="split-heading"><div><h2>Today’s preparation</h2><p>{displayDate(data.today)}</p></div>
              <button className="learn-button quiet" onClick={() => navigate("plan")}>View plan <ArrowRight size={16} /></button></div>
            {today.length ? today.map(task => <TaskRow key={task.id} task={task} data={data} save={save} open={openTask} />) :
              <p className="info-line">There’s no activity scheduled for today. Review your plan or start a short practice interview.</p>}
            {data.progress.missed > 0 && <p className="info-line">{data.progress.missed} missed {data.progress.missed === 1 ? "activity" : "activities"}. Open your plan to reschedule.</p>}
          </section>
          <section className="learning-panel dashboard-panel"><h2>Coming up</h2>
            {data.tasks.filter(task => !task.completed && task.date > data.today && task.date < data.deadline).slice(0, 4).map(task =>
              <button className="upcoming-row" key={task.id} onClick={() => openTask(task)}>
                <span>{displayDate(task.date)}</span><strong>{task.title}</strong><span>{task.minutes} min</span>
              </button>)}
            {!data.tasks.some(task => !task.completed && task.date > data.today && task.date < data.deadline) && <p className="muted">No upcoming activities.</p>}
          </section>
        </div>
        <aside className="column-stack">
          {data.proposals.length > 0 && <section className="learning-panel dashboard-panel pending-card">
            <h2>Changes ready to review</h2><p>{data.proposals[0].message}</p>
            <button className="learn-button secondary" onClick={() => navigate("plan")}>Review proposed changes <ArrowRight size={16} /></button>
          </section>}
          <section className="learning-panel dashboard-panel"><h2>Preparation priorities</h2>
            {priorities.length > 0 && <div className="skill-pills">{priorities.map(skill => <span key={skill.id}>{skill.name}</span>)}</div>}
            {skillPreview.map(skill => <div className="dashboard-skill" key={skill.id}>
              <span>{skill.name}</span><strong>{skill.score}/100</strong></div>)}
            {!skillPreview.length && <p className="muted">Skill estimates appear after scored practice.</p>}
            <button className="learn-button quiet" onClick={() => navigate("progress")}>View skill evidence <ArrowRight size={15} /></button>
          </section>
          <section className="learning-panel dashboard-panel"><h2>Recent interview</h2>
            {recent ? <><p>{recent.title} · {displayDate(recent.started_at)}</p>
              <button className="learn-button quiet" onClick={() => openInterview(recent.id)}>Read feedback <ArrowRight size={15} /></button></> :
              <><p className="muted">Your completed practice interviews will appear here.</p>
                <button className="learn-button quiet" onClick={() => navigate("practice")}>Choose an interview <ArrowRight size={15} /></button></>}
          </section>
        </aside>
      </div>
    </>}
  </>;
}

export function QuestionBank({ data, bank, begin }: { data: Workspace; bank: Bank | null; begin: (start: Start) => Promise<void> }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const { busy, error, run } = useOperation();
  const results = bank?.questions.filter(question => (!category || question.category === category) &&
    question.title.toLowerCase().includes(query.trim().toLowerCase())) ?? [];
  return <>
    <Intro title="Question bank" description="Explore original practice questions and work through them one at a time." />
    <div className="learning-panel bank-controls">
      <label>Search questions<input type="search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Try teamwork or databases" /></label>
      <label>Category<select value={category} onChange={e => setCategory(e.target.value)}><option value="">All categories</option>
        {["Behavioural", "CV & projects", "Technical"].map(item => <option key={item}>{item}</option>)}
      </select></label>
    </div>
    <Status busy={busy} error={error} />
    {bank && !results.length && <EmptyState title="No matching questions" text="Try another search term or category." />}
    {!bank && <p className="info-line">Loading the question bank…</p>}
    <div className="bank-grid">{results.map(question => <article className="learning-panel bank-card" key={question.id}>
      <p className="small-caps">{question.category} · {question.difficulty}</p><h2>{question.title}</h2>
      <button className="learn-button quiet" disabled={!!busy || !data.confirmed} onClick={() =>
        void run("Opening this practice question…", () => begin({ mode: "custom", question_id: question.id }))}>Practise question <ArrowRight size={15} /></button>
    </article>)}</div>
    {!data.confirmed && <p className="muted">Confirm your profile to start practising these questions.</p>}
  </>;
}
