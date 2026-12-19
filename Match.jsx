import React,{useState,useEffect,useRef} from 'react'
import {ArrowLeft,CheckCircle2,HelpCircle,AlertCircle,Sparkles,FileText} from 'lucide-react'
import {evaluate,overview,facts,labels,states} from './matching'
import './match.css'

function Suggest({ai,req,job,selected,version,link,close}){
 const {headers,config,Progress,receive}=ai
 const [stage,report]=useState(''),[message,notice]=useState(''),[result,show]=useState(null)
 const request=useRef(null)
 useEffect(()=>()=>{request.current?.abort();request.current=null},[])
 async function send(){
   if(request.current)return
   const current=new AbortController()
   request.current=current
   report('正在连接本地服务');notice('')
   try{
     const r=await fetch('/matching/suggest',{method:'POST',headers:headers(),signal:current.signal,
       body:JSON.stringify({job:job.id,jobVersion:job.version,key:req.key,version,confirmed:true,
         revision:config.revision,selection:selected.map(s=>[s.id,s.version])})})
     if(!r.ok)throw Error()
     const data=await receive(r,value=>{if(request.current===current&&value)report(value)})
     if(request.current!==current)return
     if(data.error)notice(data.error)
     else show(data)
   }catch{
     if(!current.signal.aborted)notice('查找失败，请核对资料和连接后重试，或手动选择。')
   }finally{if(request.current===current){request.current=null;report('')}}
 }
 const tooLong=selected.length>30||selected.reduce((n,r)=>n+r.mine.length,0)>16000
 return <div className="matchPop"><h2>查找相关证据</h2><p>{req.text}</p>
   {stage?<><Progress stage={stage} config={config} task="查找个人贡献" cancel={close}/><small>停止等待后，已发送的请求仍可能计费。</small></>
    :result?<><p>{result.indices.length?'仅为建议，核对个人贡献后再关联。':'没有找到明确依据，仍为待确认。'}</p>
      {result.indices.map(i=><div key={i}><blockquote>{selected[i].mine}</blockquote>
        <button className="primary" onClick={()=>link(selected[i].id)}>确认关联 · {selected[i].title}</button></div>)}
      {Number.isInteger(result.tokens)&&<small>本次用量 {result.tokens} tokens</small>}</>
    :<><p>将这条要求和以下个人贡献发给 {config.model||'Codex 默认模型'}，可能计费。不会附带基本资料、团队成果或其他岗位。请先核对原文是否含敏感信息。</p>
      {selected.map(r=><blockquote key={r.id}>{r.mine}</blockquote>)}
      {message&&<p role="alert">{message}</p>}
      {tooLong?<p>请减少选择，最多 30 条、共 16000 字。</p>:<button className="primary" onClick={send}>确认发送并查找</button>}</>}
 </div>
}

export default function Match({initial,back,ai,Modal}){
 const [state,set]=useState(null),[target,switchJob]=useState(initial)
 const [busy,wait]=useState(false),[error,fail]=useState(''),[popup,open]=useState(null)
 const [refresh,reload]=useState(0)
 useEffect(()=>{
   const controller=new AbortController()
   fetch('/matching',{signal:controller.signal}).then(r=>{
     if(!r.ok)throw Error()
     return r.json()
   }).then(data=>{if(!controller.signal.aborted){set(data);fail('')}})
     .catch(()=>{if(!controller.signal.aborted)fail('无法读取对照资料，请检查本地服务。')})
   return ()=>controller.abort()
 },[refresh])
 async function save(action,key,value,extra={}){
   if(busy)return
   wait(true)
   try{
     const r=await fetch('/matching',{method:'POST',headers:ai.headers(),
       body:JSON.stringify({version:state.version,action,key,value,...extra})})
     const data=await r.json()
     if(!r.ok){fail(data.error||'保存失败，请重新核对。');return}
     set({...state,...data});fail('')
   }catch{fail('未能确认保存结果，请刷新核对。')}
   finally{wait(false)}
 }
 const job=state?.jobs.find(j=>j.id===target)??state?.jobs[0]
 const top=<div className="line"><button onClick={back} disabled={busy}><ArrowLeft size={17}/>返回岗位库</button>
   <button disabled={busy} onClick={()=>{set(null);fail('');reload(n=>n+1)}}>刷新资料</button></div>
 const warning=error&&<p role="alert">{error}</p>
 if(!job)return <>{top}{warning||<p>{state?'先在岗位库保存一个岗位。':'正在读取资料…'}</p>}</>
 const selected=state.records.filter(r=>state.selected[r.id]===r.version)
 const items=job.requirements.map(r=>({...r,...evaluate(r,state,selected)}))
 const proof=[...new Set(items.filter(i=>i.record).map(i=>i.record))]
 function answer(req,value){
   open(null)
   save('answer',req.key,value,{job:job.id,jobVersion:job.version})
 }
 function focusFact(key){document.getElementById('fact-'+key)?.focus()}
 return <section className="match">
   {top}<h1>人岗匹配</h1>
   <label>目标岗位<select value={job.id} disabled={busy} aria-label="目标岗位" onChange={e=>switchJob(Number(e.target.value))}>
     {state.jobs.map(j=><option key={j.id} value={j.id}>{[j.title,j.company,j.kind].filter(Boolean).join(' · ')} · #{j.id}</option>)}
   </select></label>
   {warning}
   <button className="jump" onClick={()=>document.getElementById('match-facts').focus()}>选择经历与核对资料 ↓</button>
   <div className="matchGrid">
     <div>
       <div className="matchSummary" aria-live="polite"><h2>{overview(items)}</h2>
         <small>仅对照已整理的要求。加分项单独展示，不影响准备简历。</small></div>
       {!items.length&&<p>请返回岗位库编辑岗位，手填要求或核对 AI 摘录后再匹配。</p>}
       {Object.keys(labels).map(field=>items.filter(r=>r.field===field).map(r=>{
         const Icon=r.status==='supported'?CheckCircle2:r.status==='unknown'?HelpCircle:AlertCircle
         const answerValue=state.answers[r.key]
         return <div className="matchCard" key={r.key}>
           <div className="line"><small>{labels[field]} · {r.source?'招聘原文':'本人补充'}</small>
             <span className={'verdict '+r.status}><Icon size={16}/>{states[r.status]}</span></div>
           <h3>{r.text}</h3><p>{r.reason}</p>
           {r.record&&<blockquote><b>{r.record.title}</b><br/>{r.record.mine}</blockquote>}
           {r.ambiguous?<button onClick={back}>返回核对岗位</button>:r.rule?<button onClick={()=>focusFact(r.rule[0])}>核对{({days:'到岗天数',months:'实习周期',year:'毕业届别'})[r.rule[0]]}</button>:
           <fieldset disabled={busy} className="matchActions">
             {!!selected.length&&<select aria-label={'关联经历 '+r.text} value={r.record?.id||''}
               onChange={e=>answer(r,Number(e.target.value))}>
               <option disabled value="">选择证据</option>
               {selected.map(s=><option key={s.id} value={s.id}>{s.title} · #{s.id}</option>)}</select>}
             {ai.config.enabled&&!!selected.length&&<button onClick={()=>open(r)}><Sparkles size={15}/>AI 找证据</button>}
             {answerValue?<button onClick={()=>answer(r,null)}>重新确认</button>:<>
               <button onClick={()=>answer(r,'yes')}>本人符合</button>
               <button onClick={()=>answer(r,'no')}>暂不符合</button>
               <button onClick={()=>answer(r,'skip')}>跳过</button></>}
           </fieldset>}
         </div>
       }))}
     </div>
     <div className="matchPanel" id="match-facts" tabIndex={-1}>
       <h2>本次对照资料</h2><p>仅在本地保存，切换岗位沿用。勾选本人工作，再逐条关联。</p>
       <fieldset disabled={busy}>
         {state.records.map(r=><div key={r.id}>
           <label className="matchChoice"><input type="checkbox" checked={selected.includes(r)} disabled={!r.mine}
             onChange={e=>save('select',r.id,e.target.checked,{recordVersion:r.version})}/>{r.title}</label>
           {state.selected[r.id]&&!selected.includes(r)&&<small>经历已更新，请重新选择并核对。</small>}
           <p>{r.mine||'缺少个人贡献，请先在经历库补充。'}</p>
         </div>)}
         {!state.records.length&&<p>还没有经历，可先核对到岗时间等条件。</p>}
         {Object.entries(facts).map(([key,[name,unit,min,max]])=><label key={key}>{name}
           <select aria-label={name} id={'fact-'+key} value={state.facts[key]??''}
             onChange={e=>save('fact',key,e.target.value===''?null:Number(e.target.value))}>
             <option value="">尚未确认</option>
             {Array.from({length:max-min+1},(_,i)=>i+min).map(n=><option key={n} value={n}>{n} {unit}</option>)}
           </select>
         </label>)}
         {ai.graduation&&<small>基本资料记录毕业时间为 {ai.graduation}，届别请自行确认。</small>}
         <button className="primary" onClick={()=>open('preview')}><FileText size={17}/>预览简历素材</button>
       </fieldset>
     </div>
   </div>
   {popup&&<Modal close={()=>open(null)}>
     {popup==='preview'?<div className="matchPop"><h2>简历素材</h2><p>{job.title} · 只使用已关联的个人贡献</p>
       {!proof.length&&<p>还没有关联证据。在对照资料中选择经历，再为要求关联一条证据。</p>}
       {proof.map(r=><blockquote key={r.id}><b>{r.title}</b><br/>{r.mine}</blockquote>)}
       <button className="primary" onClick={()=>{open(null);ai.openResume(job.id)}}>制作岗位简历</button></div>:
       <Suggest ai={ai} req={popup} job={job} selected={selected} version={state.version}
         link={id=>answer(popup,id)} close={()=>open(null)}/>}
   </Modal>}
 </section>
}
