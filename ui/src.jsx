import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
import './workspace.css';
import {Inbox} from './Workspace';
import {Sources} from './Sources';
import {Assistants} from './AgentDesk';
import {AgentTrace} from './AgentTrace';
import {MailDecision} from './MailDecision';
import {Sidebar,Dashboard,Icon,departments,departmentRows,statuses} from './Dashboard';
import './dashboard.css';
import {ApprovedFindings,DepartmentDashboard} from './DepartmentDashboard';
import './agents.css';

async function api(path, body) {
  const response = await fetch('/api/'+path, body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw Object.assign(new Error(typeof value.detail === 'string' ? value.detail : 'Check your inputs and try again.'), {status:response.status});
  return value;
}

const people=[['officer','Compliance officer','Manage sources and review unclassified findings.','shield'],...departments.map(dep=>[dep.id.toLowerCase()+'_officer',`${dep.id} officer`,`Review ${dep.id} findings and confirm email decisions.`,dep.icon]),['ops','Card Operations','Manage card operations assignments.','bank'],['security','Security Operations','Manage security and incident tasks.','search']];

function Login({onLogin,onDemoLogin,demo,busy}) {
  const [usePassword,setUsePassword]=useState(false);
  const picker=demo&&!usePassword;
  return <section className="card login"><p className="label">Clausework Lab · Local workspace</p><h1>{picker?'Choose a person':'Sign in to the desk'}</h1><p>{picker?'Select a demo person to enter their workspace. No password is needed.':'Officers review proposed changes. Control owners receive approved assignments.'}</p>
    {picker?<div className="cw-personas">{people.map(([id,name,description,icon])=><button key={id} aria-label={name} disabled={busy} onClick={()=>onDemoLogin(id)}><span className="cw-persona-icon"><Icon name={icon}/></span><span><strong>{name}</strong><small>{description}</small></span><Icon name="arrow" size={16}/></button>)}</div>:<form onSubmit={event=>{event.preventDefault();onLogin(Object.fromEntries(new FormData(event.currentTarget)));}}>
      <label>Account<select name="username" autoComplete="username">{people.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>
      <label>Demo password<input type="password" name="password" autoComplete="current-password" required/></label><button disabled={busy}>Sign in</button>
    </form>}{demo&&<button className="cw-login-toggle" disabled={busy} onClick={()=>setUsePassword(!usePassword)}>{picker?'Use a password instead':'Choose a demo person instead'}</button>}</section>;
}

function Finding({row,desk,run,busy,intent,openDesk,switchOfficer}) {
  const officer=desk.user==='officer', pending=row.state==='pending';
  const [owner,setOwner]=useState(row.owner_id), [action,setAction]=useState(row.action), [summary,setSummary]=useState(row.summary);
  const [target,setTarget]=useState(row.target||''), [note,setNote]=useState('');
  const team=desk.owners.find(item=>item.id===row.owner_id);
  const info=row.analysis||{}, [verdict,setVerdict]=useState(info.verdict||'gap');
  const [fields,setFields]=useState({actor:info.actor,trigger:info.trigger,deadline:info.deadline}),[rechecked,setRechecked]=useState(false);
  const reviewer=row.review_department?`${row.review_department} officer`:'Compliance officer';
  const lastDecision=row.events.findLast(event=>event.kind==='review approve'||event.kind==='review reject');
  const edited=Boolean(row.source_id)&&(summary.trim()!==row.summary||action.trim()!==row.action||verdict!==info.verdict||Object.keys(fields).some(name=>fields[name]!==info[name]));
  const approvalHelp=info.checks&&Object.values(info.checks).includes(false)?'A citation check failed. Reject the finding or reprocess the source before approval.':verdict==='clarify'?'Choose a coverage decision after checking the source, explain it in the comment, then save the edit.':edited?'Save your edit first, then recheck the revised finding before approval.':info.needs_recheck&&!rechecked?'Recheck the revised interpretation against its source and tick the confirmation.':verdict!=='covered'&&(!owner||!action.trim())?'Choose a control owner and enter a proposed action before approving.':'';
  const decide=decision=>run(()=>api(`findings/${row.id}/review`,{decision,revision:row.rev,owner,action,summary,target:target||null,note,verdict,...fields,rechecked}),decision==='approve'?(verdict==='covered'?'Approved as covered. No task created.':'Approved. Task assigned and owner email queued.'):decision==='edit'?'Draft saved. No owner email sent.':'Rejected. No task or owner email created.');
  return <article className="grid gap-4 lg:grid-cols-2"><div className="card"><p className="label">{row.source_id?'Source evidence · '+info.review_mode:'Source evidence · synthetic'}</p><h2>{row.citation}</h2><blockquote>{row.quote}</blockquote>
    {row.source_id&&<><a target="_blank" rel="noreferrer" href={`/api/sources/${row.source_id}/pdf#page=${info.page}`}>Open original PDF · page {info.page}</a> · <a href={`/api/sources/${row.source_id}/markdown`}>Download Markdown</a><p>{info.checks.source_quote?'Exact text verified (normalized whitespace)':'Citation failed — approval blocked'}</p></>}
    <p className="label">Mapped control</p><h3>{row.control}</h3><p>{row.evidence}</p>{info.links?.map(item=><details key={item.control}><summary>{item.policy} → {item.control} → {item.system}</summary><p>{item.policy_text}</p><p>Owner: {item.owner}</p></details>)}
    <dl><dt>Severity</dt><dd>{row.severity}</dd><dt>Regulatory timing</dt><dd>{row.regulatory_deadline}</dd><dt>Internal target</dt><dd>{row.target||'Not set'}</dd><dt>Trust score</dt><dd>{info.evaluation?`${info.evaluation.score}/100 · evaluator agreement with evidence`:info.verification_score?`${info.verification_score.score}/100 · evidence checklist only`:'Not scored'}</dd></dl>
    {row.source_id&&<><details><summary>Evidence & score breakdown</summary><p>Actor: {info.actor} · Trigger: {info.trigger} · Exceptions: {info.exceptions}</p><p>Tags: {info.tags.join(', ')||'None'}</p>{Object.entries(info.verification_score?.signals||{}).map(([name,pass])=><p key={name}>{pass?'✓':'–'} {name}</p>)}<p>{info.evaluation?`Ragas faithfulness: ${info.evaluation.ragas} · DeepEval quality: ${info.evaluation.deepeval}. ${info.evaluation.reason}`:info.score_status}</p><p>No score represents legal correctness.</p>{info.comparison&&<p>Earlier evidence: {info.previous_quote||'No verified comparison; no supersession inferred.'}</p>}<small>Run: {info.trace}</small></details>{officer&&<button className="secondary" disabled={busy||!desk.azure} onClick={()=>run(()=>api(`findings/${row.id}/evaluate`,{}),'Trust score updated.')}>Run Ragas + DeepEval</button>}</>}
    {officer&&info.trace&&<AgentTrace key={info.trace} label="Regulatory agent trace" run={{trace:info.trace,export_requested:info.export_requested}}/>}
    {officer&&info.evaluation?.trace&&<AgentTrace key={info.evaluation.trace} label="Evaluation trace" run={info.evaluation}/>}
    </div>
    <div className="card"><p className="label">{reviewer} decision · Revision {row.rev}</p><h2>{row.id} <span className={'dept-status '+row.state}>{pending?'Pending review':row.state==='approved'?'Approved':'Rejected'}</span></h2>
    {!pending&&lastDecision&&<div className="review-record"><h3>Recorded officer decision</h3><p>{lastDecision.kind==='review approve'?'Approved':'Rejected'} by {lastDecision.actor} · {new Date(lastDecision.at).toLocaleString()} · {lastDecision.detail.channel==='email_button'?'Email confirmation':'In app'}</p><p><strong>Review comment:</strong> {lastDecision.detail.note||'No comment was recorded.'}</p></div>}
    {intent?<MailDecision row={row} intent={intent} api={api} run={run} busy={busy} openDesk={openDesk} switchOfficer={switchOfficer}/>:row.can_review && pending ? <form onSubmit={event=>event.preventDefault()}>{row.source_id&&<label>Coverage decision<select value={verdict} onChange={event=>setVerdict(event.target.value)}><option value="gap">Gap</option><option value="partial">Partial coverage</option><option value="covered">Covered as documented</option><option value="clarify">Needs clarification</option></select></label>}<label>Interpretation<textarea value={summary} onChange={event=>setSummary(event.target.value)}/></label><label>Proposed action<textarea value={action} onChange={event=>setAction(event.target.value)}/></label>
      <label>Control owner<select value={owner||''} onChange={event=>setOwner(event.target.value)}><option value="" disabled>Choose a registered owner</option>{desk.owners.map(person=><option key={person.id} value={person.id}>{person.team}</option>)}</select></label>
      <label>Internal target date (optional)<input type="date" value={target} onChange={event=>setTarget(event.target.value)}/></label>
      <label>Review comment (required for approval or rejection)<textarea value={note} maxLength={1000} onChange={event=>setNote(event.target.value)}/></label>
      {row.source_id&&<details><summary>Edit extracted fields</summary>{['actor','trigger','deadline'].map(name=><label key={name}>Extracted {name}<input value={fields[name]||''} onChange={event=>setFields({...fields,[name]:event.target.value})}/></label>)}</details>}
      {info.needs_recheck&&<label><span><input className="check" type="checkbox" checked={rechecked} onChange={event=>setRechecked(event.target.checked)}/> I rechecked the revised interpretation against the source.</span></label>}
      {approvalHelp&&<p className="review-instruction">{approvalHelp}</p>}
      <div className="buttons"><button type="button" disabled={busy||!note.trim()||Boolean(approvalHelp)} onClick={()=>decide('approve')}>{verdict==='covered'?'Approve · no task':'Approve & assign'}</button><button type="button" className="secondary" disabled={busy} onClick={()=>decide('edit')}>Save edit</button><button type="button" className="secondary" disabled={busy||!note.trim()} onClick={()=>decide('reject')}>Reject</button></div></form>
      : <>{pending&&!row.can_review&&<div className="review-handoff"><h3>Awaiting {reviewer} sign-off</h3><p>No officer decision has been recorded. Switch to the assigned officer to approve or reject with a comment.</p><button className="cw-btn primary" disabled={busy} onClick={switchOfficer}>Switch to {reviewer}</button></div>}<p>{row.summary}</p><h3>{row.task_state?'Assigned action':'Proposed action'}</h3><p>{row.action}</p><p>{row.task_state?`Owner: ${team.team} · ${row.task_state}`:'No task assigned.'}</p>
      {row.task_state&&row.owner_id===desk.user&&row.task_state!=='completed' && <form onSubmit={event=>{event.preventDefault();const state=row.task_state==='assigned'?'in progress':'completed';run(()=>api(`tasks/${row.id}/progress`,{state,note}),'Task '+state+'.');}}><label>Progress note<textarea value={note} required={row.task_state==='in progress'} onChange={event=>setNote(event.target.value)}/></label><button disabled={busy}>{row.task_state==='assigned'?'Start task':'Complete task'}</button></form>}</>}
    </div><div className="card"><p className="label">Delivery log</p><h2>Email notifications</h2><p>Delivery only. Sending or opening an email does not approve a finding.</p>{row.mail.map(item=><p key={item.kind}><strong>{item.kind.startsWith('review:')?'Officer review request':item.kind==='review'?'Earlier review notification':item.kind}</strong> · {item.recipient}<br/>{item.sent_at?'Delivered to Mailpit':item.attempts?'Retry scheduled':'Queued'}</p>)}</div>
    <div className="card"><p className="label">Audit trail</p><h2>Recorded actions</h2>{row.events.map((event,index)=><details key={index}><summary>{event.kind==='mail accepted by Mailpit'?'Email delivered to Mailpit':event.kind} · {event.actor}</summary><time>{new Date(event.at).toLocaleString()}</time>{event.detail.note&&<p><strong>Comment:</strong> {event.detail.note}</p>}<pre>{JSON.stringify(event.detail,null,2)}</pre></details>)}</div></article>;
}

function route(){const query=new URLSearchParams(location.search);const finding=query.get('finding');const view=query.get('view');const pages=['dashboard','sources','review','inbox','qa','scan',...departments.map(item=>item.id),...statuses];const decision=query.get('decision');const intent=finding&&['approve','reject'].includes(decision)?{decision,revision:query.get('rev')}:null;return {intent,page:finding?'review':pages.includes(view)?view:'dashboard',selected:finding||'',policyTab:departments.some(item=>item.id===view)&&query.get('tab')==='policies',approvedDepartment:departments.find(item=>item.id===query.get('department'))?.id};}
function App(){
  const [desk,setDesk]=useState(null), [loading,setLoading]=useState(true), [busy,setBusy]=useState(false), [message,setMessage]=useState(''), [error,setError]=useState('');
  const [{selected,page,intent,policyTab,approvedDepartment},setRoute]=useState(route);
  const [library,setLibrary]=useState(null),[demo,setDemo]=useState(false);
  function sync(){setRoute(route());setError('');setMessage('');window.scrollTo(0,0);}
  function select(id){history.pushState(null,'','?finding='+encodeURIComponent(id));sync();}
  function go(next,scope){const query=new URLSearchParams();if(next!=='dashboard')query.set('view',next);if(scope)query.set(next==='approved'?'department':'tab',scope);history.pushState(null,'',location.pathname+(query.size?'?'+query:''));sync();}
  useEffect(()=>{window.addEventListener('popstate',sync);return()=>window.removeEventListener('popstate',sync);},[]);
  async function load(){try{const data=await api('desk');const lib=data.user==='officer'?await api('library'):null;setLibrary(lib);setDesk(data);}catch(problem){if(problem.status===401){setDesk(null);setLibrary(null);}else throw problem;}}
  useEffect(()=>{Promise.all([load().catch(problem=>setError(problem.message)),api('login-options').then(options=>setDemo(options.demo_personas)).catch(()=>setDemo(false))]).finally(()=>setLoading(false));},[]);
  async function run(operation,success){setBusy(true);setError('');setMessage('');try{await operation();await load();setMessage(success);}catch(problem){setError(problem.message);if(problem.status===401)setDesk(null);if(problem.status===409)await load();}finally{setBusy(false);}}
  const row=desk?.findings.find(item=>item.id===selected) || (!selected?desk?.findings[0]:null);
  const assignedDepartment=departments.find(item=>desk?.user===item.id.toLowerCase()+'_officer');
  const departmentReviewer=Boolean(assignedDepartment);
  const showApproved=page==='approved'&&(departmentReviewer||desk?.user==='officer');
  const department=desk?.user==='officer'?departments.find(item=>item.id===page):!selected&&page!=='qa'&&!showApproved?assignedDepartment:null;
  const switchOfficer=()=>run(async()=>{await api('logout',{});if(demo&&row){try{await api('demo-login',{username:row.review_department?row.review_department.toLowerCase()+'_officer':'officer'});}catch(problem){setDesk(null);setLibrary(null);throw problem;}}},demo&&row?'Switched to the assigned reviewer. No decision was recorded.':'Sign in as the assigned officer to continue reviewing this finding.');
  const showReview=desk&&!department&&!showApproved&&(page==='review'||desk.user!=='officer'&&page!=='qa');
  const inbox=page==='inbox'||statuses.includes(page);
  return <>{desk&&<Sidebar page={showApproved?'approved':showReview||department&&departmentReviewer?'review':statuses.includes(page)?'dashboard':page} go={go} officer={desk.user==='officer'} departmentReviewer={departmentReviewer} demo={demo} signout={()=>run(async()=>{await api('logout',{});go('dashboard');},'Signed out.')} busy={busy}/>}<main className={desk?'cw-main':'cw-signin'}>
    <div aria-live="polite">{message&&<p className="notice">{message}</p>}</div>{error&&<p role="alert" className="error">{error}</p>}
    {loading?<p>Loading review desk…</p>:!desk?<Login busy={busy} demo={demo} onDemoLogin={username=>run(()=>api('demo-login',{username}),'')} onLogin={data=>run(()=>api('login',data),'')}/>
      :showApproved?<ApprovedFindings rows={desk.findings} sources={library?.sources||[]} owners={desk.owners} department={assignedDepartment?.id||approvedDepartment} central={!departmentReviewer} go={go} select={select}/>
      :department?<DepartmentDashboard key={department.id} department={department} rows={departmentRows(desk.findings,library?.sources||[],department.id)} owners={desk.owners} central={!departmentReviewer} policies={policyTab&&page===department.id} go={go} select={select} api={api}/>:!showReview&&page==='dashboard'?<Dashboard rows={desk.findings} library={library} go={go} api={api} run={run} busy={busy}/>:!showReview&&inbox?<Inbox key={page} rows={desk.findings} library={library} initialFilter={statuses.includes(page)?page:'all'} heading="Officer inbox" select={select} go={go}/>:!showReview&&page==='sources'?<Sources findings={desk.findings} library={library} api={api} run={run} busy={busy} select={select}/>:!showReview?<Assistants key={page} page={page} api={api} run={run} busy={busy} azure={desk.azure} langwatch={desk.langwatch_configured}/>:<><p className="label">{departmentReviewer?'Department review':desk.user==='officer'?'Review workspace':'Owner workspace'}</p><h1>{departmentReviewer?`${desk.user.split('_')[0].toUpperCase()} officer inbox`:desk.user==='officer'?'Findings & assignments':'Assigned to my team'}</h1>
      <div className="toolbar"><label>Finding<select value={row?.id||''} onChange={event=>select(event.target.value)}>{!row&&<option value="">Choose a finding</option>}{desk.findings.map(item=><option key={item.id} value={item.id}>{item.id} · {item.control}</option>)}</select></label><button className="secondary" disabled={busy} onClick={()=>run(async()=>{},'Desk refreshed.')}>Refresh status</button></div>
      {row?<Finding key={[row.id,row.rev,row.task_state,intent?.decision,intent?.revision].join(':')} row={row} desk={desk} run={run} busy={busy} intent={intent} openDesk={()=>select(row.id)} switchOfficer={switchOfficer}/>:<div className="card"><h2>{desk.findings.length?'This finding is not available to your account.':'No findings or assignments in this inbox.'}</h2>{intent?<><p>Sign in as the officer named in this email to review the finding.</p><button onClick={switchOfficer}>Switch person</button></>:<p>Your inbox only shows findings and assignments available to this account.</p>}</div>}</>}
  </main></>;
}
createRoot(document.getElementById('root')).render(<App/>);
