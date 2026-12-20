import React,{useState,useEffect} from 'react'
import {CalendarDays,ArrowRight,PenLine,Plus,FileText} from 'lucide-react'
import {active,localDay} from './Applications'
import './home.css'

export default function Home({headers,count,nav,record,resume,refresh}){
 const [data,set]=useState(null),[error,fail]=useState(false),[retry,again]=useState(0)
 useEffect(()=>{
   if(refresh!==false)return
   const c=new AbortController()
   async function load(){
     try{
       const r=await fetch('/applications',{method:'POST',headers:headers(),body:JSON.stringify({action:'load'}),signal:c.signal})
       if(!r.ok)throw Error()
       const value=await r.json()
       if(!c.signal.aborted){set(value);fail(false)}
     }catch{if(!c.signal.aborted)fail(true)}
   }
   load()
   const update=()=>again(n=>n+1)
   window.addEventListener('focus',update)
   const timer=setTimeout(update,60000)
   return ()=>{c.abort();clearTimeout(timer);window.removeEventListener('focus',update)}
 },[refresh,retry,headers])
 const {jobs=[],rows=[],recent}=data||{}
 const today=localDay()
 const tasks=rows.filter(r=>active(r)&&r.due&&r.due<=today).sort((a,b)=>a.due.localeCompare(b.due))
 const last=jobs.find(j=>j.id===recent)
 const add=()=>nav(3,{create:true})
 const follow=r=>nav(4,{id:r.id})
 const make=()=>resume(null)
 const [title,action,run]=tasks.length?
   ['今天有 '+tasks.length+' 件事要跟进',tasks[0].due<today?'先处理逾期事项':'处理今日事项',()=>follow(tasks[0])]:
   !count?['先记下第一段经历','开始记录',record]:
   !jobs.length?['接下来，选一个目标岗位','添加目标岗位',add]:
   last?['今天的跟进都处理好了','继续编辑简历',()=>resume(last.id)]:
   ['为目标岗位准备简历','挑选简历素材',make]
 return <div className="workHome">
   <section className="hero"><div><div className="today"><CalendarDays size={17}/>{new Date().toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'})} · 求职工作台</div>
    <h1>{error?'暂时无法读取求职进度':data?title:'正在读取求职进度…'}</h1>
    {error?<button onClick={()=>again(retry+1)}>重新读取</button>:data&&<button className="primary" onClick={run}>{action}<ArrowRight size={16}/></button>}
   </div></section>
   {data&&!error&&<><div className="workStats">
     <button onClick={()=>nav(3)}><b>{jobs.length}</b>岗位总数</button>
     {['全部','面试','录用'].map((filter,i)=><button key={filter} onClick={()=>nav(4,{filter})}>
       <b>{i?rows.filter(r=>r.stage===filter).length:rows.length}</b>{['累计投递','面试中','已录用'][i]}</button>)}
   </div>
   <div className="workGrid">
    <section><div className="line"><h2>跟进清单</h2><button onClick={()=>nav(4,{filter:'待跟进'})}>全部待办<ArrowRight size={16}/></button></div>
     {!tasks.length&&<p>{rows.length?'没有到期事项，去投递管理查看后续安排。':'记录投递并设置跟进日期，到期时会出现在这里。'}</p>}
     {tasks.slice(0,3).map(r=><div className="workRow" key={r.id}>
       <small className={r.due<today?'late':''}>{r.due<today?'逾期 '+r.due.slice(5):'今天'}</small>
       <div><b>{r.next||'确认下一步安排'}</b><small>{[r.company,r.title,r.stage].filter(Boolean).join(' · ')}</small></div>
       <button onClick={()=>follow(r)}>更新</button>
     </div>)}
    </section>
    <section className="workActions"><h2>快捷操作</h2>
     <button onClick={record}><PenLine size={16}/>记一段经历</button>
     <button onClick={add}><Plus size={16}/>添加岗位</button>
     <button onClick={jobs.length?make:add}><FileText size={16}/>{jobs.length?'制作简历':'先选岗，再做简历'}</button>
     {last&&<><small>接着上次</small><button onClick={()=>resume(last.id)}>{[last.company,last.title].filter(Boolean).join(' · ')}<ArrowRight size={16}/></button></>}
    </section>
   </div></>}
 </div>
}
