import React,{useEffect,useState,useRef} from 'react'
import {Plus,RefreshCw,CalendarDays,FileText,PenLine,Trash2} from 'lucide-react'
import './applications.css'
import Practice from './Practice'

export function localDay(){
 const now=new Date()
 return new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,10)
}
const caption=r=>[r.company,r.title].filter(Boolean).join(' · ')
export const active=r=>!['被拒','主动结束'].includes(r.stage)
function followUp(r,today){
 if(!r.due)return '未定日期'
 if(!active(r)||r.due>today)return r.due
 return r.due===today?'今天':'已逾期 · '+r.due
}
const order=r=>active(r)?r.due||'9999-99-99':'9999-99-99z'

export default function Applications({Modal,headers,jobs,review,ai,quick,onFinish,entry}){
 const [data,set]=useState(null),[pending,wait]=useState(false),[error,fail]=useState('')
 const [form,edit]=useState(null),[dirty,mark]=useState(false),[html,view]=useState('')
 const [filter,pick]=useState(entry?.filter||'全部'),[query,search]=useState(''),[today,date]=useState(localDay)
 const [practice,train]=useState(null)
 const library=useRef(null),requested=useRef(entry?.id)
 const rows=data?.rows||[],options=data?.jobs||[]
 const due=r=>active(r)&&r.due&&r.due<=today
 const visible=rows.filter(r=>(filter==='全部'||(filter==='待跟进'?due(r):r.stage===filter))&&
   caption(r).toLowerCase().includes(query.trim().toLowerCase()))
   .sort((a,b)=>order(a).localeCompare(order(b))||b.submitted.localeCompare(a.submitted))
 async function request(action,fields={}){
   if(pending)return
   wait(true);fail('')
   try{
     const h=action==='load'?headers():library.current
     const res=await fetch('/applications',{method:'POST',headers:h,body:JSON.stringify({...fields,action})})
     const value=await res.json().catch(()=>null)
     if(!res.ok||!value)throw Error(value?.error||'请检查日期、岗位和简历版本，刷新列表后重试。')
     if(action==='practice'){train({...value,row:rows.find(r=>r.id===fields.id)});return}
     if(action==='preview'){view(value.html);return}
     library.current=h;set(value);edit(null);mark(false)
     if(action==='load'&&requested.current){
       const found=value.rows.find(r=>r.id===requested.current)
       requested.current=null
       if(found)edit(found)
       else fail('这条投递已删除，请查看最新列表。')
     }
     if(quick){
       if(action==='save'){onFinish(true);return}
       const job=value.jobs.find(j=>j.id===quick.job)
       if(!job||job.version!==quick.version||!value.versions[quick.job]?.some(v=>v.number===quick.number)){
         fail('岗位或简历版本已变化，请重新打开工作台核对。')
         return
       }
       edit({job:quick.job,number:quick.number,stage:'已投递',submitted:localDay(),next:'',due:''})
       return
     }
     if(action==='save'){pick('全部');search('')}
   }catch(e){fail(e instanceof TypeError?'本地服务未连接，请检查后重试。':e.message)}
   finally{wait(false)}
 }
 useEffect(()=>{
   request('load')
   const timer=setInterval(()=>date(localDay()),30000)
   return ()=>clearInterval(timer)
 },[])
 useEffect(()=>{
   if(!dirty)return
   const warn=e=>{e.preventDefault();e.returnValue=true}
   window.addEventListener('beforeunload',warn)
   return ()=>window.removeEventListener('beforeunload',warn)
 },[dirty])
 function change(p){mark(true);edit({...form,...p})}
 function close(){
   if(!pending&&(!dirty||confirm('放弃未保存的投递修改？'))){edit(null);mark(false);fail('');if(quick)onFinish(false)}
 }
 function remove(r){
   if(confirm('删除「'+caption(r)+'」'+r.submitted+' 的这次投递记录及其所有已保存面试练习？岗位和简历仍会保留。'))
     request('delete',{id:r.id,revision:r.revision})
 }
 const original=form&&rows.find(r=>r.id===form.id)
 const selected=options.find(j=>j.id===form?.job)
 const duplicate=form&&!original&&rows.some(r=>r.job===form.job&&r.number===form.number&&r.submitted===form.submitted)
 const editor=form&&<Modal close={close}><form className="apForm" onSubmit={e=>{
     e.preventDefault()
     if(duplicate&&!confirm('同一天已有该岗位和简历的投递记录，确认是另一次投递吗？'))return
     if(original&&(form.job!==original.job||form.number!==original.number)&&!confirm('确认更正这次投递的岗位或简历关联？'))return
     request('save',{...form,jobVersion:selected?.version})
   }}>
    <h2>{original?'更新投递':'记录投递'}</h2>
    <small>{quick?'请在实际投递后保存。':''}只在本机记录，不会向企业发送简历。</small>
    {duplicate&&<p className="apDuplicate">同一天已有相同岗位和简历的记录，请核对是否重复。</p>}
    <fieldset disabled={pending}>
      <label>投递岗位<select disabled={!!quick} aria-label="投递岗位" required value={form.job} onChange={e=>change({job:Number(e.target.value),number:null})}>
       <option value="" disabled>选择岗位</option>
       {original&&<option value={original.job}>{caption(original)}（投递时）</option>}
       {options.filter(j=>j.id!==original?.job).map(j=><option key={j.id} value={j.id}>{caption(j)}</option>)}</select></label>
      <label>所用简历<select disabled={!!quick} aria-label="所用简历" value={form.number??''} onChange={e=>change({number:Number(e.target.value)||null})}>
       <option value="">未关联或使用外部简历</option>
       {data.versions[form.job]?.map(v=><option key={v.number} value={v.number}>V{v.number} · {v.created.slice(0,16).replace('T',' ')}</option>)}</select></label>
      <label>投递日期<input required type="date" value={form.submitted} onChange={e=>change({submitted:e.target.value})}/></label>
      <label>当前进度<select aria-label="当前进度" value={form.stage} onChange={e=>change({stage:e.target.value})}>{data.stages.map(s=><option key={s}>{s}</option>)}</select></label>
      <label>下一步<textarea aria-label="下一步" rows="2" maxLength={500} value={form.next} placeholder="例如准备作品集、确认面试时间" onChange={e=>change({next:e.target.value})}/></label>
      <label>跟进日期<input type="date" min={form.submitted} value={form.due} onChange={e=>change({due:e.target.value})}/></label>
      <small>{active(form)?'今天到期或已逾期的记录在待跟进中显示，不发送系统通知。':'已结束的投递不计入待跟进。'}</small>
      {error&&<p role="alert">{error}</p>}
      <div className="line"><button type="button" onClick={close}>取消</button><button className="primary">保存投递</button></div>
    </fieldset>
   </form></Modal>
 if(quick)return editor||<Modal close={close}>
   <h2>记录投递</h2>{error?<p role="alert">{error}</p>:<p>正在核对岗位和简历版本…</p>}
   <button onClick={close} disabled={pending}>返回简历</button>
 </Modal>
 return <div className="apList">
   <div className="line apTop"><div><h1>投递进度</h1>
    <p>共 {rows.length} 次投递 · 待跟进 {rows.filter(due).length} 项</p></div>
    <div className="apTools"><button aria-label="刷新投递列表" disabled={pending} onClick={()=>request('load')}><RefreshCw size={18}/></button>
    <button className="primary" disabled={pending||!options.length} onClick={()=>{fail('');edit({job:'',number:null,submitted:localDay(),stage:'已投递',next:'',due:''})}}><Plus size={18}/>记录投递</button></div></div>
   {error&&!form&&<p role="alert">{error}</p>}
   {data&&!options.length&&<div className="apEmpty">记录新投递需要先保存岗位。<button onClick={jobs}>去岗位库</button></div>}
   {!!rows.length&&<>
     <div className="apFilters"><div className="chips">{['全部','待跟进',...data.stages].map(s=>
       <button key={s} aria-pressed={filter===s} onClick={()=>pick(s)}>{s}</button>)}</div>
       <input aria-label="搜索投递" placeholder="搜索公司或岗位" value={query} onChange={e=>search(e.target.value)}/></div>
     {!visible.length&&<p>没有符合条件的投递记录。</p>}
   </>}
   {data&&!rows.length&&!!options.length&&<div className="apEmpty"><CalendarDays size={32}/><h2>记下第一份投递</h2><p>实际投递后，在这里关联用过的简历，安排下次跟进。</p></div>}
   {visible.map(r=><section key={r.id} className="apRow">
     <div className="line"><h2>{caption(r)}</h2><span className="tag">{r.stage}</span></div>
     <small>{r.submitted} 投递{!options.some(j=>j.id===r.job)&&' · 原岗位已删除'}</small>
     {r.practiceCount>0&&<small className="practiceCount">已保存 {r.practiceCount} 次练习</small>}
     <div className={'apNext'+(due(r)?' apDue':'')}><CalendarDays size={18}/>
      <b>{followUp(r,today)}</b>
      <span>{r.next||'未填写下一步'}</span></div>
     <div className="apTools">
       {r.number?<button disabled={pending} onClick={()=>request('preview',{id:r.id,revision:r.revision})}><FileText size={17}/>查看简历 V{r.number}</button>:<small>未关联简历</small>}
       <button disabled={pending} onClick={()=>request('practice',{id:r.id,revision:r.revision})}>练习面试</button>
       <button disabled={pending} onClick={()=>{fail('');edit(r)}}><PenLine size={16}/>更新进度</button>
       <button aria-label={'删除投递 '+caption(r)} disabled={pending} onClick={()=>remove(r)}><Trash2 size={17}/></button>
     </div>
   </section>)}
   {editor}
   {practice&&<Practice ai={ai} headers={library.current} data={practice} Modal={Modal} close={()=>train(null)} review={review}
     onCount={practiceCount=>set(prev=>({...prev,rows:prev.rows.map(r=>
       r.id===practice.row.id?{...r,practiceCount}:r)}))}/>}
   {html&&<Modal close={()=>view('')}><h2>投递时的简历</h2><iframe title="历史简历" sandbox="" srcDoc={html}/></Modal>}
 </div>
}
