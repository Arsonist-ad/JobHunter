import React,{useEffect,useState} from 'react'
import {BriefcaseBusiness,Star,Search,Plus,PenLine,Trash2,MapPin,ChevronRight} from 'lucide-react'
import './jobs.css'
import Match from './Match'
import JobParser,{Evidence} from './JobParser'

const types=['未知','日常实习','暑期实习','校招','社招','其他']
const sections=[['duties','岗位职责'],['required','硬性条件'],['preferred','加分项']]
const initial={title:'',company:'',kind:'未知',location:'',source:'',description:'',duties:'',required:'',preferred:'',notes:'',favorite:false}
const day=value=>new Date(value).toLocaleDateString('zh-CN')

function JobForm({draft,setDraft,save,busy,error,duplicate,ai,locked,lock,parserKey}){
 const [source,verify]=useState(draft.description)
 const stale=!!draft.extracted?.length&&source!==draft.description
 function field(key,label,rows=0,maxLength=120,placeholder=''){
   const Tag=rows?'textarea':'input'
   return <label>{label}<Tag aria-label={label} required={key==='title'} rows={rows||undefined} maxLength={maxLength}
     value={draft[key]} placeholder={placeholder} onChange={e=>setDraft({...draft,[key]:e.target.value})}/></label>
 }
 return <form className="jobForm" onSubmit={e=>{e.preventDefault();if(!locked&&!stale)save(draft)}}>
   <fieldset disabled={busy||locked}>
     {field('title','岗位名称（必填）',0,120,'例如：产品实习生')}
     {field('description','招聘原文',4,40000,'粘贴招聘信息，或先只记下岗位名称')}
   </fieldset>
   <JobParser key={parserKey} draft={draft} setDraft={setDraft} ai={ai} lock={lock} busy={busy}
     stale={stale} confirmSource={()=>verify(draft.description)}/>
   <fieldset disabled={busy||locked}>
     {field('company','公司')}
     <div className="pair">{field('location','工作地点')}
       <label>岗位类型<select aria-label="岗位类型" value={draft.kind} onChange={e=>setDraft({...draft,kind:e.target.value})}>
         {types.map(t=><option key={t}>{t}</option>)}</select></label></div>
     {field('source','来源链接或渠道',0,2000)}
     <details><summary>整理要求与备注（选填）</summary>
       <small>以下内容由你补充，不会改写招聘原文。</small>
       {sections.map(([k,label])=><React.Fragment key={k}>{field(k,label,2,4000,'每行一项')}</React.Fragment>)}
       {field('notes','个人备注',2,4000)}
     </details>
     {error&&<div role="alert">{error}</div>}
     {duplicate&&!stale&&<button type="button" className="primary" onClick={()=>save({...draft,allowDuplicate:true})}>仍然保存两条</button>}
     <button className="primary" disabled={stale||!draft.title.trim()}>{busy?'保存中…':'保存岗位'}</button>
   </fieldset>
 </form>
}

export default function Jobs({Modal,headers,tell,ai,create}){
 const [target,match]=useState(null)
 const [locked,lock]=useState(false),[parserKey,resetParser]=useState(0)
 const [rows,list]=useState(null),[q,search]=useState(''),[kind,filter]=useState(''),[stars,onlyStars]=useState(false)
 const [selected,select]=useState(null),[draft,edit]=useState(create?initial:null),[removing,remove]=useState(false)
 const [busy,wait]=useState(false),[error,fail]=useState(''),[duplicate,warn]=useState(false)
 async function load(signal){
   try{
     const r=await fetch('/jobs',{signal})
     if(!r.ok)throw Error()
     const data=await r.json()
     if(!signal?.aborted)list(data)
   }catch(e){if(!signal?.aborted)fail('岗位读取失败，请检查资料库后刷新页面。')}
 }
 useEffect(()=>{
   const controller=new AbortController()
   load(controller.signal)
   return ()=>controller.abort()
 },[])
 const matches=(rows||[]).filter(j=>(!stars||j.favorite)&&(!kind||j.kind===kind)
   &&[j.title,j.company].some(s=>s.toLowerCase().includes(q.trim().toLowerCase())))
 const active=rows?.find(j=>j.id===selected)
 function reset(){search('');filter('');onlyStars(false)}
 function update(value){edit(value);warn(false);fail('')}
 function close(){
   if(locked){lock(false);resetParser(k=>k+1);return}
   if(!busy){update(null);select(null);remove(false)}
 }
 async function save(job){
   if(busy)return
   wait(true);fail('');warn(false)
   try{
     const r=await fetch('/jobs',{method:'POST',headers:headers(),body:JSON.stringify(job)})
     const data=await r.json()
     if(!r.ok){
       if(data.duplicate)warn(true)
       else if(r.status===409){await load();remove(false)}
       fail(data.error||'未能保存岗位，请检查输入后重试。')
       return
     }
     list(old=>job.delete?old.filter(j=>j.id!==data.id):
       job.id?old.map(j=>j.id===data.id?data:j):[data,...old])
     if(draft||job.delete){
       if(!job.delete)reset()
       edit(null);select(null);remove(false);tell(job.delete?'已删除岗位':'已保存岗位')
     }
   }catch{fail('未能确认保存结果，请检查本地服务。输入仍在，请先核对是否已保存。')}
   finally{wait(false)}
 }
 if(target)return <Match initial={target} ai={ai} Modal={Modal} back={()=>{match(null);load()}}/>
 const modal=draft||active
 return <section className="jobs">
   <div className="line heading"><h2>全部岗位 · {rows?.length??'…'}</h2>
     <div className="line jobActions">
       {!!rows?.length&&<button disabled={busy} onClick={()=>match(matches[0]?.id||rows[0].id)}>人岗匹配</button>}
     <button className="primary" disabled={!rows||busy} onClick={()=>update(initial)}><Plus size={18}/>新增岗位</button></div></div>
   {error&&!modal&&<p role="alert">{error}</p>}
   {rows?.length>0&&<>
     <div className="jobFilters">
       <label><Search size={19}/><input aria-label="搜索岗位或公司" placeholder="搜索岗位或公司" value={q} onChange={e=>search(e.target.value)}/></label>
       <select aria-label="筛选岗位类型" value={kind} onChange={e=>filter(e.target.value)}>
         <option value="">全部类型</option>{types.map(t=><option key={t}>{t}</option>)}</select>
       <button aria-pressed={stars} onClick={()=>onlyStars(!stars)}><Star size={17} fill={stars?'currentColor':'none'}/>只看收藏</button>
     </div>
     {!matches.length&&<div className="jobEmpty">没有符合条件的岗位<button onClick={reset}>清除筛选</button></div>}
     {matches.map(j=><div className="jobRow" key={j.id}>
       <button className="jobOpen" onClick={()=>{fail('');select(j.id)}} disabled={busy}>
         <span className="jobLogo">{j.company?Array.from(j.company)[0]:<BriefcaseBusiness/>}</span>
         <span><b>{j.title}</b><small>{[j.company||'公司未填',j.location].filter(Boolean).join(' · ')}</small></span>
         <span className="jobType">{j.kind}</span>
       </button>
       <button disabled={busy} aria-label={'收藏岗位 '+j.title} aria-pressed={j.favorite} onClick={()=>save({...j,favorite:!j.favorite})}>
         <Star size={20} fill={j.favorite?'currentColor':'none'}/></button>
       <ChevronRight size={17} aria-hidden="true"/>
     </div>)}
   </>}
   {rows?.length===0&&<div className="jobEmpty"><BriefcaseBusiness size={38}/><b>记下第一个感兴趣的岗位</b>
     <span>只填岗位名就能保存，招聘原文和要求可以以后再补。</span></div>}
   {modal&&<Modal close={close}>
     {draft?<><h2>{draft.id?'编辑岗位':'新增岗位'}</h2>
       <JobForm ai={ai} locked={locked} lock={lock} parserKey={parserKey} draft={draft} setDraft={update} save={save} busy={busy} error={error} duplicate={duplicate}/></>
     :<div className="jobDetail">
       <span className="jobType">{active.kind}</span><h2>{active.title}</h2>
       <p>{active.company||'公司未填'} {active.location&&<><MapPin size={15}/>{active.location}</>}</p>
       <small>录入于 {day(active.created)} · 更新于 {day(active.updated)}</small>
       <h3>招聘原文</h3><div className="jobText">{active.description||'暂未添加招聘原文'}</div>
       <button className="primary" onClick={()=>{select(null);match(active.id)}}>人岗匹配</button>
       <Evidence job={active}/>
       {active.source&&<p>来源 · {active.source}</p>}
       {sections.map(([k,label])=>active[k]&&<div key={k}><h3>{label} <small>本人补充</small></h3><div className="jobText">{active[k]}</div></div>)}
       {active.notes&&<><h3>个人备注</h3><div className="jobText">{active.notes}</div></>}
       {error&&<p role="alert">{error}</p>}
       {removing?<><p>删除这个岗位及其原文和备注？不可撤销。经历与已保存的简历副本会保留，删除后不能继续编辑该岗位稿。</p>
         <div className="line"><button disabled={busy} onClick={()=>remove(false)}>取消</button>
         <button className="primary" disabled={busy} onClick={()=>save({id:active.id,version:active.version,delete:true})}>确认删除岗位</button></div></>
       :<div className="line"><button onClick={()=>remove(true)}><Trash2 size={17}/>删除岗位</button>
         <button className="primary" onClick={()=>update(active)}><PenLine size={17}/>编辑岗位</button></div>}
     </div>}
   </Modal>}
 </section>
}
