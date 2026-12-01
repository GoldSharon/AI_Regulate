import React,{useState} from 'react';

const stamp=value=>new Date(value).toLocaleString();
export function CatalogTools({library,api,run,busy}){
  const catalog=Object.entries(library.catalog),checks=library.checks||[],[panel,setPanel]=useState(''),[fetching,setFetching]=useState(false),[report,setReport]=useState('');
  const [enabled,setEnabled]=useState(()=>{try{const saved=JSON.parse(localStorage.getItem('cw.catalog.sources'));if(Array.isArray(saved)){const valid=catalog.filter(([slug])=>saved.includes(slug)).map(([slug])=>slug);if(valid.length)return valid;}}catch{}return catalog.map(([slug])=>slug);});
  const [draft,setDraft]=useState(enabled);
  const toggle=name=>{setPanel(panel===name?'':name);setDraft(enabled);};
  const fetchSources=()=>run(async()=>{setFetching(true);setReport('');let failed=0;try{for(const slug of enabled){try{await api(`sources/catalog/${encodeURIComponent(slug)}?fetch=true`,{});}catch(problem){if(problem.status===401)throw problem;failed++;}}setReport(failed?`${failed} of ${enabled.length} publication checks or imports failed. Open check history for the recorded fetch results.`:`${enabled.length} publications checked and available in the library.`);}finally{setFetching(false);}},'');
  return <details className="source-register"><summary>Archived RBI catalog tools</summary>
    {catalog.length>0&&<div className="cw-source"><button className="cw-link" aria-expanded={panel==='publications'} onClick={()=>toggle('publications')}>Archived RBI catalog</button><p>Separate from registered websites · on demand · {checks.length?'Last checked '+stamp(checks[0].recorded):'Not checked yet'}</p>
      <div className="cw-actions"><button className="cw-btn" disabled={busy} onClick={fetchSources}>{fetching?'Fetching…':'Fetch now'}</button>{[['settings','Edit settings'],['history','Check history'],['publications','Publications']].map(([id,label])=><button className="cw-btn" key={id} aria-expanded={panel===id} onClick={()=>toggle(id)}>{label}</button>)}</div>
      {report&&<p role="status">{report}</p>}
      {panel==='settings'&&<form className="cw-subpanel" onSubmit={event=>{event.preventDefault();try{localStorage.setItem('cw.catalog.sources',JSON.stringify(draft));}catch{setEnabled(draft);setReport('Settings applied for this session only.');setPanel('');return;}setEnabled(draft);setReport('Source settings saved for this browser.');setPanel('');}}><h3>Source settings</h3><p>Choose which archived publications “Fetch now” checks. This source is checked on demand.</p>{catalog.map(([slug,item])=><label key={slug}><input type="checkbox" checked={draft.includes(slug)} onChange={()=>setDraft(draft.includes(slug)?draft.filter(value=>value!==slug):[...draft,slug])}/>{item.title}</label>)}<button className="cw-btn primary" disabled={!draft.length}>Save settings</button></form>}
      {panel==='history'&&<div className="cw-subpanel"><h3>Recent check history</h3>{checks.length?checks.map(check=><p key={check.id}>{stamp(check.recorded)} · {library.catalog[check.slug]?.title||check.slug} · {check.outcome}</p>):<p>No website checks recorded yet.</p>}</div>}
      {panel==='publications'&&<div className="cw-subpanel"><h3>Registered publications</h3>{catalog.map(([slug,item])=><p key={slug}><a className="cw-link" href={item.url} target="_blank" rel="noreferrer">{item.title}</a> · {item.number}</p>)}</div>}</div>}
  </details>;
}
