import React,{useState} from 'react';

const messages={local_only:'Local only · not exported',not_configured:'LangWatch key or endpoint missing',not_found:'Not found in LangWatch yet',confirmed:'Confirmed in LangWatch',access_denied:'LangWatch denied read access. Check the project key and its permissions.',unavailable:'Could not verify with LangWatch. Try again.'};

export function TraceMode({enabled}){return <small className="trace-mode">Agent tracing on · {enabled?'LangWatch export enabled':'Local recording only · LangWatch export off'}</small>;}

export function AgentTrace({run,label='Agent trace'}){
  const [verification,setVerification]=useState({}),[checking,setChecking]=useState(false);
  const {status,url}=verification;
  if(!run?.trace)return null;
  async function check(){setChecking(true);try{const response=await fetch(`/api/agent-runs/${encodeURIComponent(run.trace)}/langwatch`);setVerification(response.ok?await response.json():{status:'unavailable'});}catch{setVerification({status:'unavailable'});}finally{setChecking(false);}}
  return <section className="agent-trace" aria-label={label}><strong>{label}</strong><code>{run.trace}</code><span role="status">{messages[status]||(run.export_requested===false?messages.local_only:'LangWatch delivery not verified')}</span>
    {url?<a className="cw-link" href={url} target="_blank" rel="noreferrer">Open trace in LangWatch ↗</a>:run.export_requested!==false&&<button type="button" className="cw-link" disabled={checking} onClick={check}>{checking?'Checking…':'Verify in LangWatch'}</button>}
    {run.steps?.length>0&&<details className="agent-steps"><summary>Recorded agent steps · {run.steps.length}</summary><ol>{run.steps.map((step,index)=><li key={`${index}-${step.stage}`}>{step.stage} · {step.status} · {step.milliseconds} ms</li>)}</ol></details>}</section>;
}
