import { useEffect, useRef, useState } from "react";
import {
  BookOpen, CalendarDays, ChartNoAxesColumnIncreasing, ClipboardList, History,
  LayoutDashboard, Menu, MessagesSquare, Settings, ShieldCheck, X,
} from "lucide-react";
import { demoWorkspace, learning } from "./learningApi";
import { Brand, EmptyState, Status } from "./LearningUI";
import type { Bank, Interview, Page, Start, Task, Workspace } from "./learningTypes";
import { Dashboard, QuestionBank } from "./WorkspaceHome";
import ProfileFlow from "./ProfileFlow";
import Assessment from "./Assessment";
import { InterviewRoom, PracticeSetup } from "./InterviewFlow";
import { ActivityPage, PlanPage } from "./PlanFlow";
import { FeedbackPage, HistoryPage, ProgressPage } from "./FeedbackFlow";
import "./learning.css";

const nav = [
  { page: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { page: "plan", label: "Preparation plan", icon: CalendarDays },
  { page: "practice", label: "Practice interviews", icon: MessagesSquare },
  { page: "progress", label: "Progress", icon: ChartNoAxesColumnIncreasing },
  { page: "history", label: "Interview history", icon: History },
  { page: "bank", label: "Question bank", icon: BookOpen },
] as const;

function currentRoute() {
  return window.location.hash.slice(1) || "dashboard";
}

export default function App() {
  const [data, setData] = useState<Workspace | null>(null);
  const [bank, setBank] = useState<Bank | null>(null);
  const [route, setRoute] = useState(currentRoute);
  const [error, setError] = useState("");
  const [bankError, setBankError] = useState("");
  const [attempt, reload] = useState(0);
  const [bankAttempt, retryBank] = useState(0);
  const [mobile, setMobile] = useState(false);
  const main = useRef<HTMLElement>(null);
  const workspaceRequest = useRef<{ attempt: number; value: Promise<Workspace> } | null>(null);

  function save(updated: Workspace) {
    setData(current => current && current.version > updated.version ? current : updated);
  }

  useEffect(() => {
    const sync = () => { setRoute(currentRoute()); setMobile(false); };
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  useEffect(() => {
    let live = true;
    if (workspaceRequest.current?.attempt !== attempt) {
      workspaceRequest.current = { attempt, value: learning<Workspace>() };
    }
    workspaceRequest.current.value.then(result => { if (live) save(result); })
      .catch(cause => { if (live) setError(cause.message); });
    return () => { live = false; };
  }, [attempt]);
  const ready = data !== null;
  useEffect(() => {
    if (!ready) return;
    let live = true;
    learning<Bank>("/bank").then(result => { if (live) setBank(result); })
      .catch(cause => { if (live) setBankError(cause.message); });
    return () => { live = false; };
  }, [ready, bankAttempt]);

  function navigate(path: string) {
    window.location.hash = path;
    setRoute(path);
    setMobile(false);
    window.scrollTo({ top: 0 });
    requestAnimationFrame(() => { if (main.current && !main.current.contains(document.activeElement)) main.current.focus(); });
  }

  async function begin(start: Start) {
    const result = await learning<{ workspace: Workspace; session: Interview }>("/interviews", "POST", start);
    save(result.workspace);
    navigate("interview/" + result.session.id);
  }

  const openInterview = (id: string) => navigate("interview/" + id);
  const openTask = (task: Task) => navigate("activity/" + task.id);
  const openProfile = () => navigate("profile");
  const openAssessment = () => navigate("assessment");
  function updateInterview(session: Interview) {
    setData(previous => previous ? { ...previous, interviews: previous.interviews.map(item =>
      item.id === session.id ? session : item) } : previous);
  }

  if (!data) return <div className="startup-screen">
    <Brand />
    {error ? <EmptyState title="Your workspace couldn’t open" text="Start the Prepwise backend and try again.">
      <Status busy="" error={error} /><button className="learn-button primary" onClick={() => { setError(""); reload(attempt + 1); }}>Try again</button>
    </EmptyState> : <Status busy="Opening your workspace…" error="" />}
  </div>;

  const [path, recordId] = route.split("/");
  const interview = path === "interview" ? data.interviews.find(item => item.id === recordId) : undefined;
  const active = interview && interview.status !== "completed";
  if (active) return <InterviewRoom key={interview.id} data={data} session={interview} update={updateInterview} save={save}
    leave={() => navigate(interview.mode === "diagnostic" ? "assessment" : "practice")}
    report={() => { window.scrollTo({ top: 0 }); }} />;

  const activity = path === "activity" ? data.tasks.find(item => item.id === recordId) : undefined;
  const page = (path === "activity" ? "plan" : path === "interview" ? interview?.mode === "diagnostic" ? "assessment" : "history" : path) as Page;
  const title = nav.find(item => item.page === page)?.label ?? (page === "profile" ? "Profile & settings" : "Initial assessment");
  const initial = !data.generated;
  return <div className="learning-app" onKeyDown={e => { if (e.key === "Escape") setMobile(false); }}>
    <a className="skip-link" href="#main-content" onClick={e => { e.preventDefault(); main.current?.focus(); }}>Skip to content</a>
    {mobile && <button type="button" className="menu-backdrop" aria-label="Close navigation" onClick={() => setMobile(false)} />}
    <aside className={mobile ? "learning-sidebar open" : "learning-sidebar"}>
      <button className="brand-home" onClick={() => navigate("dashboard")} aria-label="Prepwise dashboard"><Brand /></button>
      <button className="icon-action mobile-close" aria-label="Close sidebar" onClick={() => setMobile(false)}><X size={20} /></button>
      <nav aria-label="Main navigation">
        {nav.map(({ page: destination, label, icon: Icon }) => <button key={destination}
          className={page === destination ? "learn-nav selected" : "learn-nav"} aria-current={page === destination ? "page" : undefined}
          onClick={() => navigate(destination)}><Icon size={19} /><span>{label}</span></button>)}
        {initial && <button className={page === "assessment" ? "learn-nav selected" : "learn-nav"} aria-current={page === "assessment" ? "page" : undefined}
          onClick={openAssessment}><ClipboardList size={19} /><span>Initial assessment</span></button>}
      </nav>
      <div className="sidebar-settings">
        <button className={page === "profile" ? "learn-nav selected" : "learn-nav"} aria-current={page === "profile" ? "page" : undefined}
          onClick={openProfile}><Settings size={19} /><span>Profile & settings</span></button>
        <div className="workspace-user"><span className="learning-avatar">{data.candidate.name.charAt(0).toUpperCase()}</span>
          <div><strong>{data.confirmed || data.synthetic ? data.candidate.name : "Your workspace"}</strong>
            <small>{data.synthetic ? "Study scenario" : "Personal workspace"}</small></div></div>
      </div>
    </aside>
    <div className="learning-main">
      <header className="learning-topbar">
        <div><button className="icon-action menu-toggle" aria-label="Open navigation" aria-expanded={mobile} onClick={() => setMobile(!mobile)}><Menu size={21} /></button>
          <span className="breadcrumb-root">Workspace <span>/</span> </span><strong>{title}</strong></div>
        <a className="learn-button quiet workspace-switch" href={demoWorkspace ? "/#dashboard" : "/?demo=1#dashboard"}>
          {demoWorkspace ? "Personal workspace" : "Try synthetic demo"}
        </a>
      </header>
      <main id="main-content" className="learning-content" ref={main} tabIndex={-1}>
        {data.synthetic ? <div className="mode-strip"><strong>Synthetic demo</strong>
          <span>Fictional documents and example scores. Progress is saved in this separate workspace.</span></div> :
          <div className="mode-strip private"><ShieldCheck size={16} />
            <strong>{data.candidate.consent_ai ? "AI-assisted practice" : "Private practice"}</strong>
            <span>{data.candidate.consent_ai ? "External text processing is enabled for this workspace." :
              "Uses local guides and saves your progress on this server."}</span></div>}
        {path === "dashboard" && <Dashboard data={data} save={save} navigate={navigate} openTask={openTask} openInterview={openInterview} />}
        {path === "profile" && <ProfileFlow data={data} save={save} next={() => navigate(data.confirmed ? "dashboard" : "assessment")} />}
        {path === "assessment" && <Assessment data={data} save={save} begin={begin} open={openInterview} profile={openProfile} />}
        {path === "plan" && <PlanPage data={data} save={save} open={openTask} assessment={openAssessment} />}
        {path === "practice" && <PracticeSetup data={data} begin={begin} open={openInterview} profile={openProfile} />}
        {path === "progress" && <ProgressPage data={data} save={save} />}
        {path === "history" && <HistoryPage data={data} save={save} open={openInterview} practice={() => navigate("practice")} />}
        {path === "bank" && (bankError ? <EmptyState title="Question bank unavailable" text={bankError}>
          <button className="learn-button primary" onClick={() => { setBankError(""); retryBank(bankAttempt + 1); }}>Retry question bank</button>
        </EmptyState> : <QuestionBank data={data} bank={bank} begin={begin} />)}
        {path === "interview" && (interview ? <FeedbackPage key={interview.id} data={data} session={interview} save={save}
          leave={() => navigate(interview.mode === "diagnostic" ? "assessment" : "history")} viewPlan={() => navigate("plan")} retry={openAssessment} /> :
          <EmptyState title="Interview unavailable" text="This interview may have been removed from your workspace.">
            <button className="learn-button secondary" onClick={() => navigate("history")}>View interview history</button></EmptyState>)}
        {path === "activity" && (activity ? <ActivityPage key={activity.id} task={activity} data={data}
          question={bank?.questions.find(question => question.id === activity.question_id)} save={save}
          begin={begin} leave={() => navigate("plan")} feedback={openInterview} /> :
          <EmptyState title="Activity unavailable" text="It may have been removed or replaced in your plan.">
            <button className="learn-button secondary" onClick={() => navigate("plan")}>Open preparation plan</button></EmptyState>)}
        {!["dashboard", "profile", "assessment", "plan", "practice", "progress", "history", "bank", "interview", "activity"].includes(path) &&
          <EmptyState title="Page unavailable" text="Return to your workspace to continue."><button className="learn-button primary" onClick={() => navigate("dashboard")}>Open dashboard</button></EmptyState>}
      </main>
    </div>
  </div>;
}
