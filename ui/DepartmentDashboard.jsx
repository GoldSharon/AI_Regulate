import React,{useEffect,useState} from 'react';
import {departments,departmentRows,Icon,statuses} from './Dashboard';
import './department.css';

const label=value=>value[0].toUpperCase()+value.slice(1);
const verdicts={gap:'Policy gap',partial:'Partial coverage',covered:'Covered',clarify:'Needs clarification'};

function DeskLink({href,visit,className,children}){
  return <a href={href} className={className} onClick={event=>{
    if(event.button===0&&!event.ctrlKey&&!event.metaKey&&!event.shiftKey&&!event.altKey){event.preventDefault();visit();}
  }}>{children}</a>;
}

function ApprovalRecord({actor,at,note}){
  return actor&&<p className="dept-signoff"><strong>Approved by {actor}</strong> · <time dateTime={at}>{new Date(at).toLocaleString()}</time>{note&&<> · {note}</>}</p>;
}

function ApprovedPolicies({department,api,select}){
  const [policies,setPolicies]=useState(null),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
  useEffect(()=>{
    let current=true;
    api(`departments/${department}/policies`).then(items=>{if(current)setPolicies(items);}).catch(problem=>{if(current)setError(problem.message);});
    return ()=>{current=false;};
  },[department,api,attempt]);
  return <section className="cw-panel dept-register" aria-labelledby="department-policies"><div className="dept-list-head"><div><h2 id="department-policies">Approved policies</h2><p>Requirements signed off by the {department} officer and published handbook sections that apply to {department}.</p></div>{policies&&<span className="dept-count">{policies.length} {policies.length===1?'entry':'entries'}</span>}</div>
    {error?<div className="dept-empty"><p role="alert">Could not load approved policies: {error}</p><button className="cw-btn" onClick={()=>{setError('');setAttempt(attempt+1);}}>Try again</button></div>:policies===null?<p className="dept-empty" role="status">Loading approved policies…</p>:!policies.length?<p className="dept-empty">No approved policies for {department} yet.</p>:<ul className="dept-list">{policies.map(item=>item.kind==='regulatory_requirement'?<li key={'requirement:'+item.finding_id}>
      <div className="dept-row-title"><h3><DeskLink href={'?finding='+encodeURIComponent(item.finding_id)} visit={()=>select(item.finding_id)} className="cw-link">{item.title}</DeskLink></h3><span className="dept-status approved">Approved</span></div>
      <p>{item.text}</p><p className="dept-meta"><span>Regulatory requirement</span><span>{item.citation}</span>{item.coverage&&<span>{verdicts[item.coverage]||item.coverage}</span>}<span>{item.control}</span><span>Owner: {item.owner||'Unassigned'}</span><span>{item.task_state?'Task: '+item.task_state:'No task assigned'}</span></p>
      <ApprovalRecord actor={item.approved_by} at={item.approved_at} note={item.approval_note}/>
    </li>:<li key={'handbook:'+item.control}>
      <div className="dept-row-title"><h3>{item.title||item.section}</h3><span className="dept-status approved">Approved</span></div>
      <p>{item.text}</p><p className="dept-meta"><span>Handbook section</span><span>{item.section}</span>{item.departments.length>1&&<span>Shared: {item.departments.join(', ')}</span>}<span>{item.control} · {item.system}</span><span>Owner: {item.owner}</span></p>
      <a className="cw-link dept-handbook-link" href={'/api/handbook/sections/'+encodeURIComponent(item.control)} target="_blank" rel="noreferrer">Open handbook section <span aria-hidden="true">↗</span></a>
    </li>)}</ul>}
  </section>;
}

function FindingList({rows,owners,select,showSignoff=false}){
  return <ul className="dept-list">{rows.map(row=>{
    const info=row.analysis||{},team=owners.find(owner=>owner.id===row.owner_id);
    const decision=showSignoff&&row.events?.findLast(event=>event.kind==='review approve');
    return <li key={row.id}>
      <div className="dept-row-title"><DeskLink href={'?finding='+encodeURIComponent(row.id)} visit={()=>select(row.id)} className="cw-link">{row.source_title||row.citation}</DeskLink><span className={'dept-status '+row.state}>{showSignoff?'Signed off':label(row.state)}</span></div>
      <p>{info.obligation||row.summary}</p>
      <p className="dept-meta">{showSignoff&&row.review_department&&<span>{row.review_department}</span>}<span>{info.page?`PDF p. ${info.page}${info.ref?' · '+info.ref:''}`:row.id}</span>{info.verdict&&<span>{verdicts[info.verdict]||info.verdict}</span>}<span>{label(row.severity)} severity</span><span>Owner: {team?.team||'Unassigned'}</span></p>
      {showSignoff&&<><p className="dept-meta">{info.links?.map(link=><span key={link.control}>{link.policy} · {link.control}</span>)}<span>{row.task_state?'Task: '+row.task_state:'No task assigned'}</span></p>
        {decision&&<ApprovalRecord actor={decision.actor} at={decision.at} note={decision.detail?.note}/>}</>}
    </li>;
  })}</ul>;
}

function SignoffRegister({rows,owners,department,select,children}){
  const signedOff=rows.filter(row=>row.state==='approved');
  return <section className="cw-panel dept-register" aria-labelledby="approved-findings-title"><div className="dept-list-head"><div><h2 id="approved-findings-title">Approved findings</h2><p>{signedOff.length} {signedOff.length===1?'finding':'findings'} · {department||'All departments'}</p></div>{children}</div>
    {signedOff.length?<FindingList rows={signedOff} owners={owners} select={select} showSignoff/>:<p className="dept-empty">{department?`No ${department} findings have been approved yet.`:'No findings have been approved yet.'}</p>}
  </section>;
}

export function ApprovedFindings({rows,sources,owners,department,central,go,select}){
  const scopedRows=department?departmentRows(rows,sources,department):rows;
  return <div className="cw-dashboard dept-page"><div className="cw-masthead"><div><p className="cw-eyebrow">{department?department+' workspace':'Compliance workspace'}</p><h1>Approved</h1><p>Officer sign-offs, review comments and assigned actions.</p></div>{department&&<DeskLink href={'?view='+department+'&tab=policies'} visit={()=>go(department,'policies')} className="cw-btn primary"><Icon name="book" size={16}/>List policies</DeskLink>}</div>
    <SignoffRegister rows={scopedRows} owners={owners} department={department} select={select}>{central&&<label>Department<select aria-label="Department" value={department||''} onChange={event=>go('approved',event.target.value)}><option value="">All departments</option>{departments.map(item=><option key={item.id}>{item.id}</option>)}</select></label>}</SignoffRegister></div>;
}

export function DepartmentDashboard({department,rows,owners,policies,central,go,select,api}){
  const [filter,setFilter]=useState('all');
  const mailbox=rows.filter(row=>row.state==='pending'||row.state==='rejected');
  const id=department.id, visible=filter==='all'?mailbox:mailbox.filter(row=>row.state===filter);
  const base='?view='+id, back=()=>go(id);
  return <div className="cw-dashboard dept-page"><div className="cw-masthead"><div>
    {policies?<DeskLink href={base} visit={back} className="cw-link dept-crumb">{id} mailbox</DeskLink>:central?<DeskLink href="?view=dashboard" visit={()=>go('dashboard')} className="cw-link dept-crumb">All departments</DeskLink>:<span className="dept-crumb">My department</span>}
    <h1>{id} {policies?'policies':'mailbox'}</h1><p>{department.name}</p></div>
    {!policies&&<DeskLink href={base+'&tab=policies'} visit={()=>go(id,'policies')} className="cw-btn primary"><Icon name="book" size={16}/>List policies</DeskLink>}</div>
    {policies?<ApprovedPolicies department={id} api={api} select={select}/>:<>
      <section className="cw-panel cw-metrics dept-totals" aria-label={`${id} finding totals`}>{statuses.map(state=><button key={state} aria-pressed={state==='approved'?undefined:filter===state} onClick={()=>state==='approved'?go('approved',id):setFilter(filter===state?'all':state)}><span>{label(state)}</span><strong>{rows.filter(row=>row.state===state).length}</strong></button>)}</section>
      <section className="cw-panel dept-register" aria-labelledby="department-findings"><div className="dept-list-head"><div><h2 id="department-findings">{id} findings</h2><p>Pending and rejected findings stay here. Signed-off findings appear in <DeskLink href={'?view=approved&department='+id} visit={()=>go('approved',id)} className="cw-link">Approved</DeskLink>.</p></div><label>Status<select aria-label="Status" value={filter} onChange={event=>setFilter(event.target.value)}><option value="all">All mailbox items</option><option value="pending">Pending</option><option value="rejected">Rejected</option></select></label></div>
        {visible.length?<FindingList rows={visible} owners={owners} select={select}/>:<div className="dept-empty"><h3>{filter==='all'?`${id} mailbox is empty`:`No ${filter} findings for ${id}`}</h3>{filter!=='all'&&mailbox.length>0&&<button className="cw-btn" onClick={()=>setFilter('all')}>Show all mailbox items</button>}</div>}
      </section></>}
  </div>;
}
