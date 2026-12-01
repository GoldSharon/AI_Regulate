import React,{useEffect,useRef,useState} from 'react';
import {WebsiteMonitor} from './WebsiteIntake';

export const departments=[
  {id:'RBI',name:'Reserve Bank of India',icon:'bank',domain:'rbi.org.in'},
  {id:'SEBI',name:'Securities and Exchange Board of India',icon:'chart',domain:'sebi.gov.in'},
  {id:'IRDAI',name:'Insurance Regulatory and Development Authority of India',icon:'shield',domain:'irdai.gov.in'}
];
export const statuses=['pending','approved','rejected'];
const titleCase=value=>value[0].toUpperCase()+value.slice(1);
const shapes={
  layers:<><path d="m2 8 10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5"/></>,
  grid:<><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></>,
  file:<><path d="M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h5"/></>,
  book:<path d="M12 6c-3-2-6-2-10-1v15c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1zm0 0v15"/>,
  approved:<><circle cx="12" cy="12" r="9"/><path d="m7.5 12 3 3 6-6"/></>,
  bank:<><path d="m2.5 9 9.5-5 9.5 5v2h-19zM6 12v5m6-5v5m6-5v5M4 19h16M2.5 22h19"/></>,
  chart:<><path d="M3 3v17h18M7 15v-5m5 5V6m5 9v-4"/></>,
  shield:<><path d="m12 2 9 3.5v5.8c0 5-3.6 8.4-9 11-5.4-2.6-9-6-9-11V5.5z"/><path d="m8 12 3 3 5-6"/></>,
  chat:<><path d="M4 4.5A3 3 0 0 1 7 3h11a3 3 0 0 1 3 3v8a4 4 0 0 1-4 4H9l-6 4 1-6a4 4 0 0 1-1-3V7zM7.5 8.5h9M7.5 12.5h6"/></>,
  search:<><circle cx="10" cy="10" r="6.5"/><path d="m15 15 6 6"/></>,
  arrow:<path d="M4 12h15m-6-6 6 6-6 6"/>,
  plus:<path d="M12 5v14M5 12h14"/>,
  refresh:<><path d="M3 4v5h5M21 20v-5h-5M4 9a8 8 0 0 1 14-3l2 2M4 16l2 2a8 8 0 0 0 14-3"/></>,
  menu:<path d="M3 6h18M3 12h18M3 18h18"/>,close:<path d="m5 5 14 14M19 5 5 19"/>
};
export function Icon({name,size=18}){return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">{shapes[name]}</svg>;}
function Brand(){return <span className="cw-brand"><span className="cw-brandmark"><svg aria-hidden="true" viewBox="0 0 32 32" fill="none"><path d="M20 7H10l-4 4v15h14m2-17-7 7 6 6" stroke="currentColor" strokeWidth="2.7" strokeLinejoin="round" strokeLinecap="round"/><path d="m24 4 4 4-4 4-4-4z" fill="#ffac60"/></svg></span><span>Clausework<span className="cw-lab"> Lab</span></span></span>;}

function SideContent({page,go,officer,departmentReviewer,demo,signout,busy,close}){
  const approved=['approved','Approved','approved'];
  const groups=officer?[['Workspace',[['dashboard','Dashboard','grid'],['sources','Add Source','file'],approved]],['Department mailboxes',departments.map(item=>[item.id,item.id,item.icon])],['AI Agents',[['qa','Employee Q&A','chat'],['scan','Personal-data discovery','search']]]]:[['Workspace',departmentReviewer?[['review','Department mailbox','file'],approved]:[['review','My tasks','file']]],['AI Agents',[['qa','Employee Q&A','chat']]]];
  const footer=useRef(null);
  useEffect(()=>{if(footer.current)footer.current.open=false;},[page]);
  const navigate=id=>{if(footer.current)footer.current.open=false;close?.();go(id);};
  return <><div className="cw-brandbar"><Brand/>{close&&<button className="cw-drawer-close" aria-label="Close navigation" onClick={close}><Icon name="close"/></button>}</div>
    <nav className="cw-nav" aria-label="Workspace">{groups.map(([heading,items])=><div className="cw-navgroup" key={heading}><p>{heading}</p>{items.map(([id,name,icon])=><button key={id} aria-current={page===id?'page':undefined} onClick={()=>navigate(id)}><Icon name={icon} size={17}/><span>{name}</span></button>)}</div>)}</nav>
    <details className="cw-account" ref={footer}><summary><span className="cw-workspace-icon"><Icon name="shield"/></span><span>Compliance<br/>workspace</span></summary><div className="cw-account-menu">{officer&&<button onClick={()=>navigate('inbox')}>Officer inbox</button>}<button disabled={busy} onClick={()=>{close?.();signout();}}>{demo?'Switch person / Sign out':'Sign out'}</button></div></details></>;
}
export function Sidebar(props){
  const drawer=useRef(null);const [opened,setOpened]=useState(false);
  useEffect(()=>{const width=matchMedia('(min-width: 801px)');const dismiss=()=>{if(width.matches)drawer.current?.close();};width.addEventListener('change',dismiss);return()=>width.removeEventListener('change',dismiss);},[]);
  return <><aside className="cw-sidebar"><SideContent {...props}/></aside><div className="cw-mobilebar"><Brand/><button aria-label="Open navigation" aria-expanded={opened} aria-controls="cw-drawer" onClick={()=>{drawer.current.showModal();setOpened(true);}}><Icon name="menu"/></button></div>
    <dialog id="cw-drawer" aria-label="Workspace navigation" className="cw-drawer" ref={drawer} onClose={()=>setOpened(false)} onClick={event=>{if(event.target===drawer.current)drawer.current.close();}}><div className="cw-drawer-inner"><SideContent {...props} close={()=>drawer.current.close()}/></div></dialog></>;
}

export function departmentRows(rows,sources,id){
  const department=departments.find(item=>item.id===id);
  const ids=new Set(sources.filter(source=>{
    if(source.department)return source.department===id;
    try{const host=new URL(source.origin).hostname;return host===department.domain||host.endsWith('.'+department.domain);}catch{const title=source.title.toLowerCase();return new RegExp('^'+id+'\\b','i').test(source.title)||title.startsWith(department.name.toLowerCase());}
  }).map(source=>source.id));
  return rows.filter(row=>row.review_department?row.review_department===id:ids.has(row.source_id));
}
export function Dashboard({rows,library,go,api,run,busy}){
  const scan=library.scan;
  return <div className="cw-dashboard"><div className="cw-masthead"><div><p className="cw-eyebrow">Workspace overview</p><h1>Compliance dashboard</h1><p>Track the review status of findings by department.</p></div><button className="cw-btn primary" onClick={()=>go('sources')}><Icon name="file" size={16}/>Add a source</button></div>
    <section className="cw-panel cw-metrics" aria-label="Workspace totals">{statuses.map(state=><button key={state} onClick={()=>go(state)}><span>{titleCase(state)}</span><strong>{rows.filter(row=>row.state===state).length}</strong></button>)}<button onClick={()=>go('scan')}><span className="cw-link">Sensitive data fields</span><strong>{scan?scan.flagged:'—'}</strong><small>{scan?`Latest completed scan · v${scan.id} · ${scan.schema_name}`:'No completed scan recorded'}</small></button></section>
    <section className="cw-departments"><div className="cw-section-head"><h2>Departments</h2><button className="cw-link" onClick={()=>go('inbox')}>Open officer inbox</button></div><div className="cw-card-grid">{departments.map(dep=>{const records=departmentRows(rows,library.sources,dep.id);return <button className="cw-panel cw-dept" key={dep.id} aria-label={`View ${dep.id} findings`} onClick={()=>go(dep.id)}><span className="cw-dept-head"><span className={'cw-dept-icon '+dep.id}><Icon name={dep.icon} size={21}/></span><strong>{dep.id}</strong><Icon name="arrow" size={17}/></span><span className="cw-dept-desc">{dep.name}</span><span className="cw-rows">{statuses.map(state=><span key={state}><span>{titleCase(state)}</span><b>{records.filter(row=>row.state===state).length}</b></span>)}</span></button>;})}</div></section>
    <WebsiteMonitor sites={library.websites} api={api} busy={busy} run={run}/></div>;
}
