import { useState } from "react";
import { ArrowLeft, ArrowRight, CalendarDays, Clock3, Pin, Plus, Send, SlidersHorizontal, Sparkles } from "lucide-react";
import { displayDate, learning } from "./learningApi";
import { EmptyState, Intro, ProposalList, Status, useOperation } from "./LearningUI";
import type { Priority, Save, Start, Task, Workspace, Question } from "./learningTypes";

export function TaskWhy({ task, data }: { task: Task; data: Workspace }) {
  const evidence = task.evidence;
  const requirements = task.requirement_indices.map(index => data.claims[index]).filter(Boolean);
  return <details className="task-why">
    <summary>Why this task?</summary>
    <ul>{task.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
    {!!evidence.length && <blockquote>“{evidence[0].excerpt}”<cite>From a saved interview answer</cite></blockquote>}
    {!!requirements.length && <p><strong>Confirmed role requirement</strong> {requirements[0].text}</p>}
    <p><strong>Done when</strong> {task.criteria}</p>
  </details>;
}

export function TaskRow({ task, data, save, open, manage = false }: {
  task: Task; data: Workspace; save: Save; open: (task: Task) => void; manage?: boolean;
}) {
  const [edit, setEdit] = useState(false);
  const [date, setDate] = useState(task.date);
  const [priority, setPriority] = useState(task.priority);
  const { busy, error, run } = useOperation();
  function change(body: object, after?: () => void) {
    void run("Saving the activity…", async () => {
      save(await learning<Workspace>(`/tasks/${task.id}`, "PATCH", body));
      after?.();
    });
  }
  return <article className={task.completed ? "learning-task is-complete" : "learning-task"}>
    <div className="task-main">
      <input className="task-check" type="checkbox" aria-label={`Mark ${task.title} ${task.completed ? "incomplete" : "complete"}`}
        checked={task.completed} disabled={!!busy} onChange={e => change({ completed: e.target.checked })} />
      <div className="task-content">
        <h3>{task.title}</h3>
        <p className="task-meta"><span><Clock3 size={14} />{task.minutes} min</span><span>{task.priority} priority</span>
          {task.pinned && <span><Pin size={13} />Pinned</span>}
          {task.completed && <span>Completed</span>}{!task.completed && task.date < data.today && <span>Missed</span>}
          {!task.completed && task.date >= data.deadline && <span>Outside preparation window</span>}</p>
        <TaskWhy task={task} data={data} />
      </div>
      <div className="learning-actions task-actions">
        <button className="learn-button secondary" onClick={() => open(task)}>{task.completed ? "Review" : "Open activity"} <ArrowRight size={14} /></button>
        {manage && <button className="learn-button quiet" type="button" aria-expanded={edit} onClick={() => {
          setDate(task.date); setPriority(task.priority); setEdit(!edit);
        }}><SlidersHorizontal size={15} />Edit</button>}
      </div>
    </div>
    {edit && <form className="task-editor" onSubmit={e => {
      e.preventDefault(); change({ priority, ...(task.date !== date ? { day: date } : {}) }, () => setEdit(false));
    }}>
      <label>Scheduled day<input type="date" value={date} disabled={task.completed || !!busy}
        onChange={e => setDate(e.target.value)} /></label>
      <label>Priority<select value={priority} disabled={!!busy} onChange={e => setPriority(e.target.value as Priority)}>
        {["high", "medium", "low"].map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
      <div className="learning-actions">
        <button type="submit" className="learn-button primary" disabled={!!busy}>Save</button>
        <button type="button" className="learn-button secondary" disabled={!!busy}
          onClick={() => change({ pinned: !task.pinned })}>{task.pinned ? "Unpin" : "Pin"}</button>
        <button type="button" className="learn-button quiet" disabled={task.pinned || task.completed || !!busy}
          onClick={() => change({ irrelevant: true })}>Remove as irrelevant</button>
      </div>
    </form>}
    <Status busy={busy} error={error} />
  </article>;
}

export function PlanPage({ data, save, open, assessment }: {
  data: Workspace; save: Save; open: (task: Task) => void; assessment: () => void;
}) {
  const [topic, setTopic] = useState("");
  const [budget, setBudget] = useState(data.candidate.minutes_per_day);
  const [filter, setFilter] = useState("scheduled");
  const { busy, error, run } = useOperation();
  if (!data.generated) return <>
    <Intro title="Preparation plan" description="Your activities will be based on the role, your goals and what your diagnostic answers show." />
    <EmptyState title="Your plan starts with a diagnostic" text="Complete the short interview and review its feedback to generate a schedule.">
      <button className="learn-button primary" onClick={assessment}>Go to initial assessment <ArrowRight size={16} /></button>
    </EmptyState>
  </>;

  const visible = data.tasks.filter(task => filter === "all" || (filter === "completed" ? task.completed :
    filter === "missed" ? task.date < data.today && !task.completed : task.date >= data.today && !task.completed));
  const dates = [...new Set(visible.map(task => task.date))].sort();
  const priorityTopics = data.candidate.focus.map(id => data.skills.find(skill => skill.id === id)).filter(item => item !== undefined);
  const requestChange = (path: string, method: string, body?: object) => void run("Preparing a change for your review…", async () =>
    save(await learning<Workspace>(path, method, body)));
  return <>
    <Intro title="Preparation plan" description={`Practice for ${data.candidate.role} · ${data.candidate.minutes_per_day} min per day`}
      action={<button className="learn-button secondary" disabled={!!busy} onClick={() => void run("Revising your scheduled activities…", async () =>
        save(await learning<Workspace>("/plan/generate?regenerate=true", "POST")))}>Revise plan</button>} />
    <ProposalList proposals={data.proposals} save={save} />
    <div className="plan-grid">
      <div className="column-stack">
        <section className="learning-panel schedule-panel">
          <div className="section-title"><span className="section-icon"><CalendarDays size={20} /></span>
            <div><h2>Your schedule</h2><p>{data.progress.overall_completed} of {data.progress.overall_total} activities completed</p></div></div>
          {data.days_left <= 0 && <p className="info-line">Your preparation window has ended. Update your profile to schedule future work.</p>}
          {data.days_left > 0 && data.tasks.some(task => !task.completed && task.date >= data.deadline) &&
            <p className="info-line">Some scheduled activities fall after your updated target. Move them or preview a revised schedule.</p>}
          <label className="schedule-filter">Show <select value={filter} onChange={e => setFilter(e.target.value)}>
            <option value="scheduled">Upcoming activities</option><option value="missed">Missed activities ({data.progress.missed})</option>
            <option value="completed">Completed activities</option><option value="all">All activities</option>
          </select></label>
          {!dates.length && <p className="info-line">There are no activities in this view.</p>}
          {dates.map(day => <section className="schedule-day" key={day}>
            <h3>{day === data.today ? "Today" : displayDate(day)}<small>{visible.filter(task => task.date === day).reduce((total, task) => total + task.minutes, 0)} min</small></h3>
            {visible.filter(task => task.date === day).map(task => <TaskRow key={task.id} task={task} data={data} save={save} open={open} manage />)}
          </section>)}
        </section>
        {!!data.revisions.length && <details className="learning-panel plan-history">
          <summary>Plan revision history</summary>
          {data.revisions.map(item => <div key={item.id}><strong>{item.label}</strong><small>{displayDate(item.date)}</small>
            <ul>{item.changes.map((change, index) => <li key={index}>{change}</li>)}</ul></div>)}
        </details>}
      </div>
      <aside className="column-stack">
        <PlanAssistant data={data} save={save} />
        <section className="learning-panel plan-controls">
          <h2>Preparation topics</h2>
          <p>Choose what you want the plan to prioritise.</p>
          {priorityTopics.map(skill => <div className="priority-topic" key={skill.id}><span>{skill.name}</span>
            <button className="learn-button quiet" disabled={!!busy} onClick={() => requestChange("/plan/topics", "POST", { skill_id: skill.id, enabled: false })}
              aria-label={`Remove topic ${skill.name}`}>Remove</button></div>)}
          <label>Add a topic<select value={topic} onChange={e => setTopic(e.target.value)}>
            <option value="">Choose a skill</option>{data.skills.filter(skill => !data.candidate.focus.includes(skill.id))
              .map(skill => <option key={skill.id} value={skill.id}>{skill.name}</option>)}
          </select></label>
          <button className="learn-button secondary" disabled={!topic || !!busy} onClick={() => requestChange("/plan/topics", "POST", { skill_id: topic, enabled: true })}>
            <Plus size={16} />Preview topic change
          </button>
        </section>
        <section className="learning-panel plan-controls">
          <h2>Daily preparation time</h2>
          <form onSubmit={e => { e.preventDefault(); requestChange(`/plan/budget/${budget}`, "PATCH"); }}>
            <label>Minutes per day<input required type="number" min={5} max={120} value={budget}
              onChange={e => setBudget(e.target.valueAsNumber || 0)} /></label>
            <button className="learn-button secondary" disabled={!!busy || budget === data.candidate.minutes_per_day}>Preview time change</button>
          </form>
        </section>
        <Status busy={busy} error={error} />
      </aside>
    </div>
  </>;
}

function PlanAssistant({ data, save }: { data: Workspace; save: Save }) {
  const [message, setMessage] = useState("");
  const [turns, setTurns] = useState<{ request: string; reply: string }[]>([]);
  const { busy, error, run } = useOperation();
  return <section className="learning-panel plan-controls assistant-panel">
    <div className="section-title"><span className="section-icon"><Sparkles size={19} /></span><div>
      <h2>Plan assistant</h2><p>{data.synthetic ? "Synthetic demo" : data.candidate.consent_ai ? "AI-assisted" : "Local topic assistant"}</p>
    </div></div>
    {turns.map((turn, index) => <div className="assistant-turn" key={index}>
      <strong>You</strong><p>{turn.request}</p><strong>Prepwise</strong><p>{turn.reply}</p>
    </div>)}
    <form onSubmit={e => {
      e.preventDefault();
      void run("Reviewing your plan request…", async () => {
        const result = await learning<{ message: string; workspace: Workspace }>("/plan/assistant", "POST", { message });
        save(result.workspace); setTurns(previous => [...previous, { request: message, reply: result.message }].slice(-4)); setMessage("");
      });
    }}><label>Ask about your plan<textarea rows={3} maxLength={600} required value={message}
      onChange={e => setMessage(e.target.value)} placeholder="Could we spend more time on my CV projects?" /></label>
      <button className="learn-button secondary" disabled={!!busy || !message.trim()}>Send request <Send size={15} /></button>
    </form>
    <Status busy={busy} error={error} />
  </section>;
}

const practiceKinds = new Set(["behavioural", "project", "concept", "focused", "full"]);
const starFields: [string, string][] = [
  ["situation", "Situation"], ["task", "Task"], ["action", "Action"], ["result", "Result"], ["reflection", "Reflection (optional)"],
];

export function ActivityPage({ task, data, question, save, begin, leave, feedback }: {
  task: Task; data: Workspace; question?: Question; save: Save; begin: (start: Start) => Promise<void>;
  leave: () => void; feedback: (id: string) => void;
}) {
  const { busy, error, run } = useOperation();
  const draft = data.activities[task.id];
  const [fields, setFields] = useState(draft?.fields ?? {});
  const [hints, setHints] = useState(false);
  const latest = data.interviews.find(session => session.report);
  const interactive = !practiceKinds.has(task.kind);
  const ready = (task.kind === "star" ? starFields.slice(0, 4).every(([key]) => (fields[key] || "").trim()) :
    !!fields.answer?.trim());
  const saveDraft = (review: boolean, markComplete = false) => void run(review ? "Reviewing your draft…" : "Saving your activity…", async () => {
    const saved = await learning<Workspace>(`/activities/${task.id}`, "PUT", { fields, review, complete: markComplete });
    save(saved);
  });
  return <>
    <button className="learn-button quiet" onClick={leave}><ArrowLeft size={16} />Back to plan</button>
    <Intro title={task.title} description={`${task.minutes} minutes · ${task.completed ? "Completed" : "Preparation activity"}`} />
    <section className="learning-panel activity-panel">
      <p>{task.description}</p><TaskWhy task={task} data={data} />
      {task.resource && <a className="learn-button secondary" href={task.resource.url} target="_blank" rel="noreferrer">{task.resource.title} <ArrowRight size={16} /></a>}
      {task.kind === "feedback" && latest && <button className="learn-button secondary" onClick={() => feedback(latest.id)}>Read latest feedback</button>}
      {practiceKinds.has(task.kind) && <button className="learn-button primary" disabled={!!busy} onClick={() => void run("Preparing focused practice…", () =>
        begin({ mode: task.kind === "full" ? "full" : "custom", skill_ids: task.skill_ids, task_id: task.id,
          question_id: task.question_id ?? undefined }))}>Start this interview <ArrowRight size={16} /></button>}
      {interactive && <>
        {question && question.title !== task.description && <h2>{question.title}</h2>}
        {task.kind === "star" ? starFields.map(([id, label]) => <label key={id}>{label}<textarea rows={3} maxLength={2400} value={fields[id] || ""}
          onChange={e => setFields(previous => ({ ...previous, [id]: e.target.value }))} /></label>) :
          <label>Your attempt<textarea rows={5} maxLength={2400} value={fields.answer || ""}
            onChange={e => setFields(previous => ({ ...previous, answer: e.target.value }))} /></label>}
        {question && <><button className="learn-button quiet" disabled={!ready} aria-expanded={hints}
          onClick={() => setHints(!hints)}>{hints ? "Hide concept guide" : "Compare with concept guide"}</button>
          {hints && <p className="info-line">{question.expected}</p>}</>}
        {!!draft?.suggestions.length && <div className="info-line"><strong>Suggestions for your next attempt</strong>
          <ul>{draft.suggestions.map(suggestion => <li key={suggestion}>{suggestion}</li>)}</ul></div>}
        <div className="learning-actions"><button className="learn-button secondary" disabled={!!busy} onClick={() => saveDraft(false)}>Save draft</button>
          <button className="learn-button secondary" disabled={!!busy || !ready} onClick={() => saveDraft(true)}>Review my draft</button>
          {!task.completed && <button className="learn-button primary" disabled={!!busy || !ready} onClick={() => saveDraft(false, true)}>Save & complete</button>}</div>
      </>}
      <Status busy={busy} error={error} />
    </section>
  </>;
}
