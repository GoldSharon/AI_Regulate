import React,{useState} from 'react';

export function MailDecision({row,intent,api,run,busy,openDesk,switchOfficer}) {
  const [note,setNote]=useState(''),[rechecked,setRechecked]=useState(false);
  const reviewer=row.review_department?`${row.review_department} officer`:'Compliance officer';
  if(row.state!=='pending'||Number(intent.revision)!==row.rev)return <div role="status"><h3>This email is no longer actionable</h3><p>The finding is {row.state}, revision {row.rev}. No decision was recorded by opening this link.</p><button className="secondary" onClick={openDesk}>Open current finding</button></div>;
  if(!row.can_review)return <div><h3>Awaiting {reviewer} sign-off</h3><p>No decision has been recorded. Switch accounts to review the evidence and confirm with a comment.</p><button className="cw-btn primary" onClick={switchOfficer} disabled={busy}>Switch to {reviewer}</button></div>;
  const approve=intent.decision==='approve', info=row.analysis||{},verdict=info.verdict||'gap';
  const blocked=approve&&(verdict==='clarify'||Object.values(info.checks||{}).includes(false)||(['partial','gap'].includes(verdict)&&(!row.owner_id||!row.action.trim())));
  async function submit(event){event.preventDefault();if(blocked||!note.trim())return;await run(()=>api(`findings/${row.id}/review`,{revision:Number(intent.revision),decision:intent.decision,owner:row.owner_id,action:row.action,summary:row.summary,target:row.target,verdict,note,rechecked,channel:'email_button'}),approve?'Finding approved.':'Finding rejected. No owner task created.');}
  return <form onSubmit={submit}><p className="label">Email decision · {reviewer}</p><h3>{approve?'Confirm approval':'Confirm rejection'}</h3><p>{row.summary}</p>{row.action&&<p><strong>Proposed action:</strong> {row.action}</p>}
    {blocked?<p role="alert">Approval is blocked. Open the current finding to resolve its coverage, evidence or assignment. After a saved edit, use the new revision’s email to sign off.</p>:<><label>Review comment (required)<textarea value={note} onChange={event=>setNote(event.target.value)} required maxLength={1000}/></label>
    {approve&&info.needs_recheck&&<label><span><input className="check" type="checkbox" required checked={rechecked} onChange={event=>setRechecked(event.target.checked)}/> I rechecked this revision against its source.</span></label>}
    <button disabled={busy||!note.trim()||approve&&info.needs_recheck&&!rechecked}>{approve?'Confirm approval':'Confirm rejection'}</button></>}
    <button type="button" className="secondary" onClick={openDesk}>Open current finding</button></form>;
}
