import React,{useEffect,useRef,useState} from 'react';
import {Icon} from './Dashboard';
import {AgentTrace,TraceMode} from './AgentTrace';

const starters=['Can we store customer data in Mossquill Desk?','Where is domestic payment system data stored?'];
const percent=value=>`${Math.round(value*100)}%`;

function Tag({children,tone='neutral'}){return <span className={`agent-tag ${tone}`}>{children}</span>;}
function Eyebrow({children}){return <div className="agent-eyebrow">{children}</div>;}
function Steps({result}){return <AgentTrace key={result.trace} run={result}/>;}
function ScoreMetrics({scores}){
  const excerpt=scores.rubric==='excerpt-text-v1';
  return <><div className="agent-model-scores"><span>{excerpt?'Ragas · exact passage match':'Ragas · faithfulness'}<strong>{percent(scores.ragas)}</strong></span><span>{excerpt?'DeepEval · question-term coverage':'DeepEval · evidence quality'}<strong>{percent(scores.deepeval)}</strong></span></div><small>{excerpt&&`${scores.reason} `}The advisory score is the lower of the two metrics. {excerpt?'These are offline wording checks, not an AI judgment of meaning or legal correctness.':'It is not permission or a measure of legal correctness.'}</small></>;
}

function SchemaMetrics({metrics,geval}){
  return <>{geval&&<div className="agent-geval"><span>DeepEval · GEval schema quality</span><strong>{geval.percent}%</strong><p>{geval.reason}</p><small>LLM-as-a-judge assessment of whether classifications and reasons follow from schema metadata. It is not ground-truth accuracy or a legal determination.</small></div>}<div className="agent-model-scores"><span>Field coverage<strong>{percent(metrics.coverage)}</strong></span><span>Schema adherence<strong>{percent(metrics.schema_adherence)}</strong></span><span>Explanation coverage<strong>{percent(metrics.explanation_coverage)}</strong></span><span>Flag rate<strong>{percent(metrics.flag_rate)}</strong></span><span>Abstention rate<strong>{percent(metrics.abstention_rate)}</strong></span></div><small>Operational measurements from this agent run. Accuracy, precision, recall, and F1 require independent human-reviewed labels and are intentionally not claimed.</small></>;
}

function FieldGroup({title,fields,flagged}){return <section className="agent-field-group"><h3>{title}</h3>{fields.length?<ul>{fields.map(field=><li key={`${field.table_name}.${field.column_name}`}><span><code>{field.table_name}.{field.column_name}</code>{field.reason&&<small className="agent-field-reason">{field.reason}</small>}</span><Tag tone={flagged?'amber':'neutral'}>{field.signal==='Possible identifier'?'Possibly personal':field.signal}</Tag></li>)}</ul>:<p>No fields in this group.</p>}</section>;}
function Discovery({api,run,busy}){
  const [result,setResult]=useState(null);
  const [adding,setAdding]=useState(false);
  const [connection,setConnection]=useState({host:'',port:'5432',database:'',username:'',password:'',schema_name:'public',sslmode:'prefer'});
  const update=event=>setConnection(value=>({...value,[event.target.name]:event.target.value}));
  const complete=['host','database','username','password','schema_name'].every(name=>connection[name].trim());
  const scanDemo=()=>run(async()=>{setResult(null);setResult(await api('discovery/demo',{}));},'');
  const scanCustom=()=>run(async()=>{setResult(null);setResult(await api('discovery',{...connection,port:Number(connection.port)}));setAdding(false);},'');
  const flagged=result?.fields.filter(field=>field.signal!=='No schema signal')||[];
  return <><div className="agent-scan-intro"><Eyebrow>Privacy review</Eyebrow><h1>Personal-data discovery</h1><p>Connect a PostgreSQL schema and find fields that may contain personal data. Customer records are never read.</p></div>
    <section className="cw-panel agent-scan"><Eyebrow>Schema scan</Eyebrow><div className="agent-connections-head"><div><h2>Database connections</h2><p>Only table names, column names and SQL types are inspected.</p></div><button className="cw-btn" disabled={busy} aria-expanded={adding} onClick={()=>setAdding(value=>!value)}><Icon name="plus" size={16}/>Add connection</button></div>
      <div className="agent-connection-card"><span className="agent-connection-icon"><Icon name="layers" size={18}/></span><div><strong>Insurance claims demo</strong><small>PostgreSQL · <code>sample_claims</code> · metadata only</small></div><Tag tone="green">Ready</Tag><button className="cw-btn primary" disabled={busy} onClick={scanDemo}>{busy?'Scanning…':'Scan'}</button></div>
      {adding&&<div className="agent-add-connection"><div className="agent-add-title"><div><h3>Add PostgreSQL connection</h3><p>Enter a read-only database account, then connect and scan.</p></div><button className="cw-btn" disabled={busy} onClick={()=>setAdding(false)}>Cancel</button></div><div className="agent-connection-grid">
        <label>Host name<input name="host" value={connection.host} onChange={update} placeholder="db.example.internal" autoComplete="off"/></label>
        <label>Port<input name="port" type="number" min="1" max="65535" value={connection.port} onChange={update}/></label>
        <label>Database<input name="database" value={connection.database} onChange={update} placeholder="postgres" autoComplete="off"/></label>
        <label>Username<input name="username" value={connection.username} onChange={update} placeholder="readonly_user" autoComplete="username"/></label>
        <label>Password<input name="password" type="password" value={connection.password} onChange={update} autoComplete="new-password"/></label>
        <label>Schema<input name="schema_name" value={connection.schema_name} onChange={update} placeholder="public" autoComplete="off"/></label>
        <label>SSL mode<select name="sslmode" value={connection.sslmode} onChange={update}><option value="prefer">Prefer</option><option value="require">Require</option><option value="verify-ca">Verify CA</option><option value="verify-full">Verify full</option><option value="disable">Disable</option></select></label>
      </div><div className="agent-scan-actions"><button className="cw-btn primary" disabled={busy||!complete} onClick={scanCustom}><Icon name="search" size={16}/>{busy?'Connecting…':'Connect and scan'}</button><small>Credentials are used once and are never stored or added to traces.</small></div></div>}
      <div aria-live="polite" className="agent-scan-result">{result?<><h3>PostgreSQL scan complete</h3><p>Schema <code>{result.schema}</code> · {flagged.length} of {result.fields.length} fields flagged for review.</p></>:<p>{busy?'Connecting and inspecting PostgreSQL metadata…':'Select the configured demo connection, or add another PostgreSQL connection.'}</p>}</div>
      {result&&<><FieldGroup title="Flagged for review" fields={flagged} flagged/><FieldGroup title="No schema signal" fields={result.fields.filter(field=>field.signal==='No schema signal')}/>
        <details className="agent-extra" open><summary>Agent-run metrics</summary><SchemaMetrics metrics={result.metrics} geval={result.geval}/></details><Steps result={result}/></>}
    </section></>;
}

function Answer({result}){
  const {source,scores}=result;
  return <article className="agent-answer"><div className="agent-speaker"><Icon name="file" size={13}/> Policy assistant</div>
    <Tag tone={source?'green':'neutral'}>{source?(result.mode==='azure'?'AI answer · approved source':'Approved policy excerpt'):'No supported answer'}</Tag><p className="agent-answer-text">{result.answer}</p>
    {source&&<div className="agent-citation"><Eyebrow>Source · Approved internal policy</Eyebrow><h3>Approved staff handbook</h3><p>{source.section} · Demo policy register</p><a className="cw-link" href={source.url} target="_blank" rel="noreferrer">Open original handbook section ↗</a><details><summary>Verbatim passage and source details</summary><blockquote>{result.quote}</blockquote></details></div>}
    <details className="agent-extra" open><summary>Response metrics</summary><p>{source?'Exact citation verified':'No citation'} · {scores?.rubric==='excerpt-text-v1'?'Offline text-match score':'Advisory score'}: <strong>{scores?`${scores.score}%`:'Not scored'}</strong></p>{scores?<ScoreMetrics scores={scores}/>:<small>{!source?'No supporting passage was verified.':result.score_status==='Not requested'?'Evaluation was not requested.':result.score_status} No estimated score is substituted.</small>}</details><Steps result={result}/></article>;
}

function PolicyChat({api,run,busy,azure}){
  const [turns,setTurns]=useState([]),[draft,setDraft]=useState(''),[evaluate,setEvaluate]=useState(true),[mode,setMode]=useState(azure?'azure':'local');
  const log=useRef(null),input=useRef(null),sequence=useRef(0);
  useEffect(()=>{if(log.current)log.current.scrollTop=log.current.scrollHeight;},[turns]);
  const send=value=>{
    const question=value.trim();if(busy||question.length<3||question.length>800)return;
    const id=++sequence.current,previous=turns.at(-1)?.result?.source?.section||'';
    setTurns(items=>[...items,{id,question}]);setDraft('');
    const finish=patch=>setTurns(items=>items.map(turn=>turn.id===id?{...turn,...patch}:turn));
    run(async()=>{try{finish({result:await api('policy-qa',{question,mode,previous_section:previous,evaluate_answer:evaluate})});}catch(problem){finish({error:problem.message});if(problem.status===401)throw problem;}},'');
  };
  const reset=()=>{setTurns([]);setDraft('');input.current?.focus();};
  return <><div className="agent-chat-intro"><Eyebrow>Employee Q&amp;A</Eyebrow><h1>Policy assistant</h1><p>Answers come from approved policies. This chat cannot grant an exception.</p></div>
    <section className="cw-panel agent-chat"><div className="agent-chat-head"><span className="agent-chat-icon"><Icon name="chat"/></span><div><h2>Conversation</h2><small>Sources: approved staff handbook and operating policies</small></div><button className="cw-btn" disabled={busy} onClick={reset}>New chat</button></div>
      <div className="agent-thread" role="log" aria-label="Policy conversation" aria-live="polite" ref={log} tabIndex={0}>
        {!turns.length?<div className="agent-welcome"><span className="agent-chat-icon"><Icon name="chat"/></span><h3>What does the handbook say?</h3><p>Ask about a tool or process. Every supported answer links to its policy section.</p><div>{starters.map(question=><button className="cw-btn" key={question} disabled={busy} onClick={()=>send(question)}>{question}</button>)}</div></div>:turns.map(turn=><div className="agent-turn" key={turn.id}><div className="agent-question"><div className="agent-speaker">You</div><p>{turn.question}</p></div>
          {turn.result?<Answer result={turn.result}/>:turn.error?<div className="agent-answer" role="alert"><h3>Answer unavailable</h3><p>{turn.error}</p><button className="cw-btn" disabled={busy} onClick={()=>{setDraft(turn.question);input.current?.focus();}}>Edit and retry</button></div>:<p className="agent-wait">Checking the approved handbook…</p>}</div>)}
      </div>
      <form className="agent-composer" onSubmit={event=>{event.preventDefault();send(draft);}}><label htmlFor="agent-message">Message the policy assistant</label><div className="agent-compose-row"><textarea id="agent-message" ref={input} placeholder={turns.length?'Ask a follow-up…':'Ask a policy question…'} value={draft} maxLength={800} onChange={event=>setDraft(event.target.value)} onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();send(draft);}}}/><button className="cw-btn primary" disabled={busy||draft.trim().length<3}>Send <Icon name="arrow" size={15}/></button></div>
        <small>Enter to send · Shift+Enter for a new line. Demo questions and answers may appear in traces. Don’t enter personal details or secrets.</small>
        {azure?<details className="agent-settings"><summary>{mode==='azure'?'Azure AI mode':'Handbook lookup · no AI'} · Answer settings</summary><label>Answer mode<select value={mode} disabled={busy} onChange={event=>setMode(event.target.value)}><option value="azure">Generate with Azure AI</option><option value="local">Quote the handbook without AI</option></select></label><label className="agent-check"><input type="checkbox" checked={evaluate} disabled={busy} onChange={event=>setEvaluate(event.target.checked)}/>Score supported answers with Ragas and DeepEval</label></details>:<small className="agent-offline">AI off · Showing matching handbook excerpts, not generated answers.</small>}
      </form>
    </section></>;
}

export function Assistants({page,langwatch,...props}){return <div className="agent-desk"><div className="agent-trace-head"><p className="agent-crumb"><Icon name="layers" size={14}/> Workspace <span>/</span> Agent desk</p><TraceMode enabled={langwatch}/></div>{page==='scan'?<Discovery {...props}/>:<PolicyChat {...props}/>}</div>;}
