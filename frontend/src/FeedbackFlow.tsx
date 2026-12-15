import { useState } from "react";
import { ArrowLeft, ArrowRight, AudioLines, CircleHelp, ClipboardCheck, MessageSquare, Trash2 } from "lucide-react";
import { displayDate, formatTime, learning } from "./learningApi";
import { EmptyState, Intro, Meter, ProposalList, Status, useOperation } from "./LearningUI";
import type { Evidence, Interview, Save, Skill, Workspace } from "./learningTypes";

const dimensionLabels: Record<string, string> = {
  contribution: "Individual contribution", outcome: "Outcome and reflection", tradeoffs: "Trade-offs",
  correctness: "Technical correctness", consistency: "Consistency with confirmed experience",
};

export function FeedbackPage({ data, session, save, leave, viewPlan, retry }: {
  data: Workspace; session: Interview; save: Save; leave: () => void; viewPlan: () => void; retry: () => void;
}) {
  const { busy, error, run } = useOperation();
  const report = session.report;
  if (!report) return <EmptyState title="Your feedback is still pending" text="Finish the interview to review your saved answers." />;
  const isDiagnostic = session.mode === "diagnostic";
  const unassessed = data.skills.filter(skill => skill.status === "unassessed");
  const highlights = report.reviews.filter(review => review.strength).slice(0, 4);
  const priorities = [...report.reviews].sort((a, b) => {
    const mean = (review: typeof a) => review.dimensions.length
      ? review.dimensions.reduce((sum, dim) => sum + dim.score, 0) / review.dimensions.length : 6;
    return mean(a) - mean(b);
  }).slice(0, 4);
  const name = (id: string) => data.skills.find(skill => skill.id === id)?.name || id;
  const skillScores = isDiagnostic ? data.skills.filter(skill => report.skill_ids.includes(skill.id) && skill.score !== null) : report.skills;
  const speechTurns = session.turns.filter(turn => turn.speech);
  const hasAnswers = session.questions_answered > 0;
  return <>
    <button className="learn-button quiet" onClick={leave}><ArrowLeft size={16} />{isDiagnostic ? "Initial assessment" : "Interview history"}</button>
    <Intro title={isDiagnostic ? "Your diagnostic summary" : "Interview feedback"}
      description={`${session.title} · ${displayDate(session.finished_at || session.started_at, true)}`} />
    <section className="learning-panel feedback-overview">
      <div className="section-title"><span className="section-icon"><ClipboardCheck size={21} /></span>
        <div><h2>{isDiagnostic ? "Your starting point" : "Practice summary"}</h2><p>
          {session.questions_answered} of {session.total_questions} primary questions answered · {formatTime(session.duration_seconds ?? 0)} elapsed
        </p></div></div>
      <p>{report.summary}</p>
      {session.source === "ai" && <p className="muted">AI feedback can miss context. Treat skill estimates as provisional and challenge evidence that seems misleading.</p>}
      {session.mode === "full" && <div className="benchmark">
        <div><span className="small-caps">Practice benchmark</span><strong>{report.benchmark}</strong></div>
        {report.score !== null && <strong>{report.score}<small> / 100</small></strong>}
        <p>The coursework benchmark uses a {report.threshold}/100 threshold and requires six scored primary answers. It cannot predict hiring outcomes.</p>
      </div>}
    </section>
    {isDiagnostic && !data.generated && <section className="learning-panel resume-panel">
      <div><h2>Build your preparation plan</h2><p>Use your confirmed profile, reflections and available evidence.</p></div>
      {hasAnswers ? <button className="learn-button primary" disabled={!!busy} onClick={() => void run("Building your preparation plan…", async () => {
        save(await learning<Workspace>("/plan/generate", "POST")); viewPlan();
      })}>Generate preparation plan <ArrowRight size={16} /></button> :
        <button className="learn-button primary" onClick={retry}>Return to assessment</button>}
    </section>}
    {isDiagnostic && data.generated && <button className="learn-button primary" onClick={viewPlan}>Open preparation plan <ArrowRight size={16} /></button>}
    <ProposalList proposals={data.proposals.filter(proposal => proposal.session_id === session.id)} save={save} />
    {!isDiagnostic && data.generated && !!report.skill_ids.length && !data.proposals.some(proposal => proposal.session_id === session.id) &&
      <button className="learn-button secondary" disabled={!!busy} onClick={() => void run("Checking your current plan…", async () =>
        save(await learning<Workspace>(`/interviews/${session.id}/adapt`, "POST")))}>Review a plan adaptation</button>}
    <Status busy={busy} error={error} />
    {hasAnswers && <div className="feedback-grid">
      <section className="learning-panel feedback-section">
        <h2>Strengths</h2>
        {highlights.length ? highlights.map(item => <div key={item.question_id}><p>{item.strength}</p>
          <blockquote>“{item.dimensions[0].evidence}”</blockquote></div>) :
          <p className="muted">There’s limited score-backed evidence for a strength in this session.</p>}
      </section>
      <section className="learning-panel feedback-section">
        <h2>What to work on next</h2>
        {priorities.map(item => <div key={item.question_id}>
          <h3>{item.improvement}</h3>
          {item.dimensions[0] && <><p>{item.dimensions[0].rationale}</p><blockquote>“{item.dimensions[0].evidence}”</blockquote></>}
          <p><strong>Try next</strong> {item.next_step}</p>
        </div>)}
      </section>
    </div>}
    <section className="learning-panel feedback-section">
      <h2>{isDiagnostic ? "Your skill profile" : "Estimated skill changes"}</h2>
      {!!skillScores.length && <div className="feedback-skill-grid">{skillScores.map(item => <div key={item.id}>
        <span>{name(item.id)}</span><strong>{item.score}/100 {item.previous !== null && <small>from {item.previous}</small>}</strong>
      </div>)}</div>}
      {!skillScores.length && <p className="muted">Skill estimates need scored evidence. View Progress for the current profile.</p>}
      {isDiagnostic && unassessed.length > 0 && <details><summary>Unassessed skills · {unassessed.length}</summary>
        <p className="muted">{unassessed.map(skill => skill.name).join(" · ")}</p></details>}
      {isDiagnostic && data.skills.some(skill => skill.evidence.some(item => item.session_id === session.id)) &&
        <details><summary><CircleHelp size={15} /> Disagree with an interpretation?</summary>
          <p>Tell us why an excerpt doesn’t support an estimate. The challenged observation is excluded from your current skill profile.</p>
          {data.skills.filter(skill => skill.evidence.some(item => item.session_id === session.id)).map(skill => {
            const evidence = skill.evidence.find(item => item.session_id === session.id);
            return evidence && <EvidenceCard key={evidence.id} item={evidence} skill={skill} save={save} />;
          })}
        </details>}
    </section>
    {!!session.turns.length && <section className="learning-panel feedback-section question-reviews">
      <h2>Question-by-question review</h2>
      {[...new Set(session.turns.map(turn => turn.question_id))].map(id => {
        const turns = session.turns.filter(turn => turn.question_id === id);
        const review = report.reviews.find(item => item.question_id === id);
        return <details key={id}><summary>{turns[0].question}</summary>
          <div className="review-body">
            {turns.map((turn, index) => <div className="saved-answer" key={turn.id}>
              <h3>{index === 0 ? "Your answer" : turn.question}</h3><p>{turn.answer || "Skipped"}</p>
            </div>)}
            {review && <div>
              {review.strength && <p><strong>What worked</strong> {review.strength}</p>}
              <p><strong>What to strengthen</strong> {review.improvement}</p>
              <p><strong>Next attempt</strong> {review.next_step}</p>
              {review.dimensions.length ? <ul className="dimension-list">{review.dimensions.map(item => <li key={item.dimension}>
                <div><strong>{dimensionLabels[item.dimension] || item.dimension}</strong><span>{item.score} / 5</span></div>
                <blockquote>“{item.evidence}”</blockquote><p>{item.rationale}</p><p><strong>Try</strong> {item.improvement}</p>
              </li>)}</ul> : <p className="muted">No dimensions assessed for this answer.</p>}
              {!!review.outline.length && <div className="info-line"><strong>Outline for another attempt</strong><ol>
                {review.outline.map(line => <li key={line}>{line}</li>)}
              </ol></div>}
            </div>}
          </div>
        </details>;
      })}
    </section>}
    {!!speechTurns.length && <section className="learning-panel feedback-section">
      <div className="section-title"><AudioLines size={21} /><div><h2>Speech observations</h2>
        <p>Approximate notes from local transcription. Speech observations carry no rubric weight.</p></div></div>
      {speechTurns.map(turn => turn.speech && <details key={turn.id}><summary>{turn.question}</summary>
        <p>{turn.speech.duration_seconds} s · {turn.speech.word_count} words · {turn.speech.words_per_minute} words/min · {turn.speech.filler_count} detected fillers ({turn.speech.fillers_per_minute}/min)</p>
        <p>{turn.speech.pauses.length ? turn.speech.pauses.map(pause => `${pause.start}–${pause.end}s`).join(", ") : "No long pauses detected by the model."}</p>
        <p><strong>Confirmed transcript</strong> {turn.answer}</p></details>)}
    </section>}
  </>;
}

export function EvidenceCard({ item, skill, save }: { item: Evidence; skill: Skill; save: Save }) {
  const [note, setNote] = useState("");
  const [editing, setEditing] = useState(false);
  const { busy, error, run } = useOperation();
  return <div className="evidence-card">
    <strong>{skill.name}</strong>
    <blockquote>“{item.excerpt}”</blockquote><p>{item.rationale}</p>
    {editing ? <form onSubmit={e => { e.preventDefault(); void run("Saving your interpretation…", async () => {
      save(await learning<Workspace>("/corrections", "POST", { observation_id: item.id, note }));
    }); }}>
      <label>What should we take into account?<textarea required maxLength={600} rows={2} value={note} onChange={e => setNote(e.target.value)} /></label>
      <div className="learning-actions"><button className="learn-button primary" disabled={!!busy || !note.trim()}>Save correction</button>
        <button className="learn-button secondary" type="button" onClick={() => setEditing(false)}>Cancel</button></div>
    </form> : <button className="learn-button quiet" onClick={() => setEditing(true)}>Challenge this interpretation</button>}
    <Status busy={busy} error={error} />
  </div>;
}

export function ProgressPage({ data, save }: { data: Workspace; save: Save }) {
  const [filter, setFilter] = useState("all");
  const categories = [...new Set(data.skills.map(skill => skill.category))];
  const measured = data.skills.filter(skill => skill.score !== null);
  const improved = measured.filter(skill => skill.previous !== null && skill.score! > skill.previous).sort((a, b) =>
    (b.score! - b.previous!) - (a.score! - a.previous!)).slice(0, 3);
  const priorities = [...measured].filter(skill => skill.score! < 75).sort((a, b) => a.score! - b.score!).slice(0, 3);
  return <>
    <Intro title="Your progress" description="See what your answers have shown over time and what you’d like to practise next." />
    <div className="feedback-grid">
      <section className="learning-panel feedback-section"><h2>Preparation completed</h2>
        <p>{data.progress.overall_completed} of {data.progress.overall_total} activities</p>
        <Meter label="Preparation completed" value={data.progress.overall_completed} max={data.progress.overall_total} /></section>
      <section className="learning-panel feedback-section"><h2>Recent improvement</h2>
        <p>{improved.length ? improved.map(skill => `${skill.name} (+${skill.score! - skill.previous!})`).join(" · ") :
          measured.some(skill => skill.previous !== null) ? "The latest estimates did not show an increase." :
            "Improvement appears when a skill has evidence from more than one session."}</p>
        {!!priorities.length && <p><strong>Suggested practice</strong> {priorities.map(skill => skill.name).join(" · ")}</p>}
      </section>
    </div>
    <div className="progress-filter"><label>Show skills<select value={filter} onChange={e => setFilter(e.target.value)}>
      <option value="all">All skills</option><option value="measured">With evidence</option><option value="unassessed">Unassessed</option>
    </select></label></div>
    <div className="progress-grid">{categories.map(category => {
      const skills = data.skills.filter(skill => skill.category === category && (filter === "all" ||
        (filter === "measured" ? skill.score !== null : skill.score === null)));
      if (!skills.length) return null;
      return <section className="learning-panel progress-category" key={category}><h2>{category}</h2>
        {skills.map(skill => <details key={skill.id}><summary><span>{skill.name}</span>
          <span className={skill.score === null ? "muted" : "estimated"}>{skill.score === null ? "Unassessed" : `${skill.score}/100`}</span></summary>
          <p>{skill.description}</p><p className="muted">{skill.samples} supporting {skill.samples === 1 ? "observation" : "observations"}
            {skill.last_assessed && ` · Last assessed ${displayDate(skill.last_assessed)}`}</p>
          <p>Self-reported confidence {skill.confidence === null ? "unrecorded" : `${skill.confidence}/5`}</p>
          {skill.previous !== null && <p>Previous estimate {skill.previous}/100 · Current estimate {skill.score}/100</p>}
          {skill.evidence.slice(0, 3).map(item => <EvidenceCard key={item.id} item={item} skill={skill} save={save} />)}
        </details>)}
      </section>;
    })}</div>
    {!!data.corrections.length && <details className="learning-panel plan-history"><summary>Saved assessment corrections</summary>
      {data.corrections.map(item => <p key={item.observation_id}>{item.note} · {displayDate(item.date)}</p>)}</details>}
  </>;
}

export function HistoryPage({ data, save, open, practice }: {
  data: Workspace; save: Save; open: (id: string) => void; practice: () => void;
}) {
  const [deleting, setDeleting] = useState("");
  const { busy, error, run } = useOperation();
  return <>
    <Intro title="Interview history" description="Revisit transcripts, feedback and the evidence behind your skill estimates." />
    {!data.interviews.length && <EmptyState title="Your first interview is ahead" text="Completed and in-progress interviews will appear here.">
      <button className="learn-button primary" onClick={practice}>Choose a practice interview</button>
    </EmptyState>}
    <div className="column-stack">{data.interviews.map(session => <article key={session.id} className="learning-panel history-entry">
      <span className="section-icon"><MessageSquare size={20} /></span>
      <div><h2>{session.title}</h2><p>{displayDate(session.started_at, true)} · {session.questions_answered}/{session.total_questions} answered ·
        {session.status === "completed" ? " Completed" : session.status === "ready" ? " Feedback pending" : " In progress"}</p>
        {session.mode === "full" && session.report && <p>Practice benchmark · {session.report.benchmark}</p>}
        {!!session.report?.skill_ids.length && <p className="muted">{session.report.skill_ids.slice(0, 5).map(id => data.skills.find(skill => skill.id === id)?.name).join(" · ")}</p>}
        {deleting === session.id && <p className="learning-error">Delete this transcript, feedback and its supporting skill observations?</p>}
      </div>
      <div className="learning-actions">
        {deleting === session.id ? <><button className="learn-button danger" disabled={!!busy} onClick={() => void run("Deleting this interview…", async () => {
          save(await learning<Workspace>(`/interviews/${session.id}`, "DELETE")); setDeleting("");
        })}>Confirm deletion</button><button className="learn-button secondary" onClick={() => setDeleting("")}>Cancel</button></> :
          <><button className="learn-button secondary" onClick={() => open(session.id)}>{session.report ? "View feedback" : "Resume"} <ArrowRight size={15} /></button>
            <button className="icon-action" disabled={!!busy} aria-label={`Delete ${session.title}`} onClick={() => setDeleting(session.id)}><Trash2 size={18} /></button></>}
      </div>
    </article>)}</div>
    <Status busy={busy} error={error} />
  </>;
}
