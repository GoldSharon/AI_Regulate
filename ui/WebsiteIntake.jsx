import React,{useState} from 'react';

const modes={manual:'Manual only',hourly:'Every hour',daily:'Every day'};

export function WebsiteForm({api,run,busy}){
  const [name,setName]=useState(''),[url,setUrl]=useState(''),[mode,setMode]=useState('manual');
  const [receipt,setReceipt]=useState(null),[error,setError]=useState('');
  function clear(){setError('');setReceipt(null);}
  function submit(event){event.preventDefault();clear();run(async()=>{
    try{const result=await api('websites',{name:name.trim(),url:url.trim(),mode});setReceipt({...result,name:name.trim(),mode});setName('');setUrl('');setMode('manual');}
    catch(problem){if(problem.status===401)throw problem;setError(problem.message);}
  },'');}
  return <form className="source-form site-registration" onSubmit={submit}><h2>Register a website</h2>
    <p className="source-description">Use an official RBI, SEBI or IRDAI publication listing or RSS/Atom feed. The first successful fetch establishes a baseline; later additions appear as new.</p>
    <fieldset disabled={busy}><label>Website name<input required maxLength={120} value={name} onChange={event=>{setName(event.target.value);clear();}}/></label>
      <label>Regulator website URL<input type="url" required maxLength={2000} value={url} onChange={event=>{setUrl(event.target.value);clear();}}/></label>
      <label>Fetch mode<select value={mode} onChange={event=>{setMode(event.target.value);clear();}}>{Object.entries(modes).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
      {error&&<p role="alert" className="error">{error}</p>}<button className="cw-btn primary" type="submit">Save website</button></fieldset>
    {receipt&&<div className="source-receipt" role="status"><strong>{receipt.name} saved</strong><p>{receipt.mode==='manual'?'Use Fetch now on the dashboard to establish the baseline.':'The first check is queued. Subsequent checks run on the interval you selected.'}</p><a className="cw-link" href="/?view=dashboard">Open dashboard →</a></div>}
  </form>;
}

const stamp=value=>new Date(value).toLocaleString();

function RegisteredSite({site,api,run,busy,checking,setChecking}){
  const [panel,setPanel]=useState(''),[items,setItems]=useState([]),[mode,setMode]=useState(site.mode);
  const endpoint=`websites/${site.id}`,automatic=site.mode!=='manual';
  function check(){run(async()=>{setPanel('');setChecking(site.id);try{await api(`${endpoint}/check`,{});}finally{setChecking(null);}},'');}
  function openPanel(next){
    if(panel===next){setPanel('');return;}
    if(next==='settings'){setMode(site.mode);setPanel(next);return;}
    run(async()=>{const records=await api(`${endpoint}/${next}`);setItems(records);setPanel(next);},'');
  }
  function save(event){event.preventDefault();run(async()=>{await api(`${endpoint}/settings`,{mode});setPanel('');},'Monitoring settings saved.');}
  return <article className="cw-source" aria-label={site.name}><a className="cw-link" href={site.url} target="_blank" rel="noreferrer">{site.name}</a>
    <p><strong className={automatic?'cw-auto-mode':'cw-manual-mode'}>{automatic?'Automatic':'Manual only'}</strong>{automatic&&` · ${site.mode==='hourly'?'every 60 minutes':'every 24 hours'}`} · {site.regulator} · {site.checked_at?'Last checked '+stamp(site.checked_at):'Not checked yet'}</p>
    <p>{site.last_result||'Awaiting first baseline.'}{automatic&&site.next_check&&` · Next check: ${stamp(site.next_check)}`}</p>
    <div className="cw-actions"><button className="cw-btn" disabled={busy} onClick={check}>{checking===site.id?'Fetching…':'Fetch now'}</button>{[['settings','Edit settings'],['history','Check history'],['publications','Publications']].map(([value,label])=><button key={value} className="cw-btn" disabled={busy} aria-expanded={panel===value} onClick={()=>openPanel(value)}>{label}</button>)}</div>
    {panel==='settings'&&<form className="cw-subpanel" onSubmit={save}><h3>Monitoring settings</h3><label>Fetch mode<select value={mode} onChange={event=>setMode(event.target.value)}>{Object.entries(modes).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label><button className="cw-btn primary" disabled={busy||mode===site.mode}>Save settings</button></form>}
    {panel==='history'&&<div className="cw-subpanel"><h3>Check history</h3>{items.length?<ul>{items.map(item=><li key={item.checked_at}><time dateTime={item.checked_at}>{stamp(item.checked_at)}</time> · {item.result}</li>)}</ul>:<p>No checks recorded yet.</p>}</div>}
    {panel==='publications'&&<div className="cw-subpanel"><h3>Publications</h3>{items.length?<ul>{items.map(item=><li key={item.url}><a className="cw-link" href={item.url} target="_blank" rel="noreferrer">{item.title}</a> · {item.is_new?'New since baseline':'Baseline'}</li>)}</ul>:<p>No publications recorded yet.</p>}</div>}</article>;
}

export function WebsiteMonitor({sites,api,run,busy}){
  const [checking,setChecking]=useState(null);
  const automatic=sites.filter(site=>site.mode!=='manual'),manual=sites.filter(site=>site.mode==='manual');
  return <section className="cw-panel cw-monitor" aria-labelledby="website-monitor-title"><div className="cw-section-head"><h2 id="website-monitor-title">Actively monitored websites</h2><button className="cw-btn" disabled={busy} onClick={()=>run(async()=>{},'Website list refreshed.')}><span aria-hidden="true">↻</span> Refresh sources</button></div>
    <p>{sites.length} registered · {automatic.length} on automatic monitoring</p><p role="status">{checking?`Checking ${sites.find(site=>site.id===checking)?.name||'website'}…`:automatic.length?'Scheduled checks run while the application is online.':sites.length?'No automatic checks scheduled. Use Edit settings to enable a schedule.':'No websites registered yet.'}</p>
    {!sites.length&&<a className="cw-link" href="/?view=sources&tab=website">Register a regulator website</a>}
    {[...automatic,...manual].map(site=><RegisteredSite key={site.id} site={site} api={api} run={run} busy={busy} checking={checking} setChecking={setChecking}/>)}
  </section>;
}

export function CompareRules({findings,select}){
  const [open,setOpen]=useState(false),[id,setId]=useState('');
  const rows=findings.filter(item=>item.source_id),row=rows.find(item=>item.id===id)||rows[0];
  return <section className="cw-panel after-intake"><div className="cw-section-head"><div><h2>After intake: compare rules</h2><p>Once an investigation produces findings, compare its new clauses with the existing policy baseline.</p></div><button className="cw-btn" aria-expanded={open} onClick={()=>setOpen(!open)}>{open?'Close comparison':'Compare rules'}</button></div>
    {open&&(row?<div className="rule-comparison"><label>Finding<select value={row.id} onChange={event=>setId(event.target.value)}>{rows.map(item=><option key={item.id} value={item.id}>{item.citation} · {item.id}</option>)}</select></label><div className="comparison-columns"><div><h3>Regulatory clause</h3><p>{row.quote}</p><small>{row.citation}</small></div><div><h3>Internal policy baseline</h3>{row.analysis?.links?.length?row.analysis.links.map(item=><p key={item.control}><strong>{item.policy}</strong><br/>{item.policy_text}</p>):<p>No mapped policy section.</p>}</div></div><button className="cw-link" onClick={()=>select(row.id)}>Open finding →</button></div>:<p className="rule-comparison">Import a circular first. Its cited findings will appear here.</p>)}
  </section>;
}
