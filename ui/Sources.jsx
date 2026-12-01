import React,{useEffect,useRef,useState} from 'react';
import {Icon,departments} from './Dashboard';
import {AgentTrace,TraceMode} from './AgentTrace';
import {WebsiteForm,CompareRules,WebsiteMonitor} from './WebsiteIntake';
import {CatalogTools} from './CatalogTools';
import './sources.css';

const maxBytes=6*1024*1024;

export function Sources({library,api,run,busy,select,findings}){
  const [kind,setKind]=useState(()=>new URLSearchParams(window.location.search).get('tab')==='website'?'website':'pdf'),[location,setLocation]=useState('upload');
  const [file,setFile]=useState(null),[title,setTitle]=useState(''),[issued,setIssued]=useState('');
  const [department,setDepartment]=useState(''),[unit,setUnit]=useState(''),[direct,setDirect]=useState('');
  const entries=Object.entries(library.catalog);
  const [slug,setSlug]=useState(library.catalog.tat?'tat':entries[0]?.[0]||''),[previous,setPrevious]=useState(''),[mode,setMode]=useState('local');
  const [receipt,setReceipt]=useState(null),[problem,setProblem]=useState(''),[pending,setPending]=useState(false);
  const receiptBox=useRef(null),uploading=kind==='pdf'&&location==='upload',link=kind==='pdf'&&location==='link';
  const publication=library.catalog[slug],saved=library.sources.find(item=>item.id===receipt?.source);
  useEffect(()=>{if(receipt)receiptBox.current?.focus();},[receipt]);
  function clearResult(){setProblem('');setReceipt(null);}
  function chooseFile(event){const next=event.target.files[0]||null;clearResult();setFile(next);setTitle(next?next.name.replace(/\.pdf$/i,'').slice(0,160):'');if(next?.size>maxBytes)setProblem('Choose a PDF no larger than 6 MiB.');}
  function submit(event){
    event.preventDefault();if(busy)return;clearResult();
    const params=new URLSearchParams({mode});if(previous)params.set('previous',previous);
    let selected=slug;
    if(link){selected=entries.find(([,item])=>item.url===direct.trim())?.[0];if(!selected){setProblem('This link is not in the approved catalog. Use a listed PDF link or upload the document instead.');return;}}
    if(uploading&&(!title.trim()||!file||file.size>maxBytes)){setProblem('Choose a PDF up to 6 MiB and enter its title.');return;}
    setPending(true);
    run(async()=>{try{
      if(uploading){
        params.set('title',title.trim());if(issued)params.set('issued_on',issued);if(department)params.set('department',department);if(unit.trim())params.set('business_unit',unit.trim());
        const response=await fetch(`/api/sources/upload?${params}`,{method:'POST',body:file,headers:{'Content-Type':'application/pdf'}});
        const data=await response.json();if(!response.ok)throw Object.assign(new Error(typeof data.detail==='string'?data.detail:'Check the upload details and try again.'),{status:response.status});setReceipt(data);
      }else{params.set('fetch',String(link));setReceipt(await api(`sources/catalog/${encodeURIComponent(selected)}?${params}`,{}));}
    }catch(error){if(error.status===401)throw error;setProblem(error.message);}finally{setPending(false);}},'');
  }
  return <div className="agent-desk source-desk"><div className="source-bar"><p className="agent-crumb"><Icon name="layers" size={14}/> Workspace <span>/</span> Sources</p><button className="cw-btn" disabled={busy} onClick={()=>run(async()=>{},'Cases refreshed.')}><Icon name="refresh" size={16}/>Refresh cases</button></div>
    <div className="agent-scan-intro"><div className="agent-eyebrow">Regulatory intake</div><h1>Add Source</h1><p>Add a document for investigation or monitor a regulator website for new publications.</p>{kind==='pdf'&&<TraceMode enabled={library.langwatch_configured}/>}</div>
    <section className="cw-panel source-panel" aria-label="Add a source"><div className="agent-eyebrow">Add a source</div><div className="source-modes" role="group" aria-label="Source type">{[['pdf','PDF document'],['website','Regulator website']].map(([id,name])=><button className={'cw-btn'+(kind===id?' primary':'')} aria-pressed={kind===id} disabled={busy} onClick={()=>{if(kind!==id){setKind(id);const url=new URL(window.location.href);if(id==='website')url.searchParams.set('tab',id);else url.searchParams.delete('tab');window.history.replaceState(null,'',url);clearResult();}}} key={id}>{name}</button>)}</div>
      {kind==='website'&&<WebsiteForm api={api} run={run} busy={busy}/>}
      <form hidden={kind!=='pdf'} className="source-form" onSubmit={submit}><h2>Queue a circular</h2>
        <p className="source-description">Upload a text PDF or import an approved regulator PDF. We convert it to Markdown by page and clause before extracting obligations. Both the original PDF and the transcript are available for review.</p>
        <fieldset disabled={busy}>
          {kind==='pdf'&&<label>Document location<select value={location} onChange={event=>{setLocation(event.target.value);clearResult();}}><option value="upload">Upload a PDF</option><option value="link">Import an approved PDF link</option><option value="snapshot">Use an archived publication</option></select></label>}
          <fieldset hidden={!uploading} disabled={!uploading}>
            <label>PDF file (max 6 MiB)<input type="file" accept=".pdf,application/pdf" required onChange={chooseFile}/></label>
            <div className="source-pair"><label>Document title<input required maxLength={160} placeholder="e.g. Collateral Release" value={title} onChange={event=>setTitle(event.target.value)}/></label><label>Issue date<input type="date" value={issued} onChange={event=>setIssued(event.target.value)}/></label></div>
            <label>Receiving department<select required value={department} onChange={event=>setDepartment(event.target.value)}><option value="">Choose the responsible department</option>{departments.map(dep=><option key={dep.id}>{dep.id}</option>)}</select></label>
            {department&&<small>Review requests go to {department.toLowerCase()}-approver@example.test. Only the {department} officer can sign off.</small>}
            <small>New findings go to the compliance officer for sign-off. Review emails are captured in Mailpit.</small>
            <label>Institution / business unit (optional)<input value={unit} maxLength={120} placeholder="e.g. SBI" onChange={event=>setUnit(event.target.value)}/></label>
          </fieldset>
          {link&&<><label>Official PDF link<input type="url" required placeholder="Paste an approved regulator PDF URL" value={direct} onChange={event=>setDirect(event.target.value)}/></label><details className="source-extra"><summary>Choose an approved link</summary>{entries.map(([id,item])=><button key={id} type="button" className="cw-link" onClick={()=>{setDirect(item.url);setProblem('');}}>{item.title}</button>)}</details></>}
          {!uploading&&!link&&<><label>Archived publication<select required value={slug} onChange={event=>{setSlug(event.target.value);clearResult();}}>{entries.map(([id,item])=><option key={id} value={id}>{item.title}</option>)}</select></label>{publication&&<p className="source-provenance">{publication.number} · Issued {publication.issued}<br/><a className="cw-link" href={publication.url} target="_blank" rel="noreferrer">View official publication ↗</a></p>}</>}
          <details className="source-extra"><summary>Advanced options</summary><label>Analysis mode<select value={mode} onChange={event=>setMode(event.target.value)}><option value="local">Offline · rule-based triage</option><option value="azure" disabled={!library.azure}>Azure GPT-4.1{library.azure?'':' (not configured)'}</option></select></label><label>Compare with an earlier document<select value={previous} onChange={event=>setPrevious(event.target.value)}><option value="">No comparison</option>{library.sources.map(source=><option key={source.id} value={source.id}>{source.title} · {source.mode}</option>)}</select></label><small>Comparison adds context. It does not establish that the new circular replaces an earlier one.</small></details>
          {problem&&<p className="error" role="alert">{problem}</p>}<button className="cw-btn primary source-submit" disabled={busy||(uploading&&(!file||file.size>maxBytes))||(!uploading&&!entries.length)}>{pending?'Processing…':uploading?'Submit PDF':link?'Import PDF link':'Import snapshot'}</button>
        </fieldset>
      </form>
      {receipt&&<section className="source-receipt" ref={receiptBox} tabIndex={-1} aria-label="Intake result"><h3>{receipt.duplicate?'Already processed':'Ready for review'}</h3><p>{saved?.title&&<strong>{saved.title} · </strong>}{receipt.findings.length} findings. {receipt.duplicate?'The existing record was kept. No new findings or emails were created.':'New findings are pending officer sign-off.'}</p>{saved&&<small>{[saved.department,saved.issued_on,saved.business_unit].filter(Boolean).join(' · ')}</small>}{receipt.findings.length>0&&<button className="cw-btn" onClick={()=>select(receipt.findings[0])}>Review findings <Icon name="arrow" size={16}/></button>}</section>}
      {receipt&&<AgentTrace key={receipt.trace} run={receipt}/>}
    </section>
    <CompareRules findings={findings} select={select}/>
    <details className="source-register"><summary>Internal evidence · policy and control register</summary><p>{library.register.profile}</p>{library.register.items.map(item=><details key={item.control}><summary>{item.policy} → {item.control} · {item.system}</summary><p>{item.policy_text}</p><p>{item.evidence}</p></details>)}</details>
    {kind==='pdf'&&<CatalogTools library={library} api={api} run={run} busy={busy}/>}
    <WebsiteMonitor sites={library.websites} api={api} run={run} busy={busy}/>
  </div>;
}
