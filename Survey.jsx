import React,{useState} from 'react'
import {ArrowRight,Check,ChevronDown,ChevronRight,CornerDownRight,Plus,Quote,RotateCcw,Undo2,X} from 'lucide-react'

const empty={picks:[],note:''}

function answer(value=empty){
 return value.skip?'':[value.picks.join('、'),value.note.trim()].filter(Boolean).join('；')
}

// Parents always precede children. Rebuild in order so hiding a branch also drops its descendants.
function visibleQuestions(questions,answers){
 const active=new Set()
 return questions.filter(q=>{
   if(q.dependsOn && !(active.has(q.dependsOn)&&answers.get(q.dependsOn)?.picks.includes(q.when)))return false
   active.add(q.id)
   return true
 })
}

export function answeredTurns({questions,answers}){
 return visibleQuestions(questions,answers).map(q=>{
   const value=answers.get(q.id)||empty
   // answer 用于展示和保存原话。本地整理还需区分勾选项与自由补充。
   return {key:'ai',question:q.question,answer:answer(value),picks:value.picks,note:value.note.trim()}
 }).filter(turn=>turn.answer)
}

function Question({q,index,value=empty,change,folded,fold}){
 const {picks,note,other,skip}=value
 const multi=q.type==='multiple',free=q.type==='text'
 const summary=answer(value)
 const open=!folded&&!skip
 function toggle(option){
   const next=picks.includes(option)?picks.filter(v=>v!==option):multi?[...picks,option]:[option]
   change({...(multi?value:empty),picks:next})
 }
 return <section className={'survey-card'+(skip?' skipped':'')} id={'survey-'+q.id} tabIndex={-1}>
  {q.dependsOn&&<small className="condition"><CornerDownRight size={15}/>已选「{q.when}」</small>}
  <div className="line">
   <button className="survey-title" type="button" aria-expanded={open} onClick={()=>{
     if(skip)change(empty)
     fold(open)
   }}>
    <span className={summary?'number done':'number'}>{summary?<Check size={16}/>:index+1}</span>
    <b>{q.question}</b><small>{free?'选填':multi?'多选':'单选'}</small><ChevronDown size={16}/>
   </button>
   <button type="button" className="skip" onClick={()=>{
     change(summary||skip?empty:{...empty,skip:true})
     fold(false)
   }}>{skip?<><Undo2 size={14}/>撤销跳过</>:summary?'清空':'跳过'}</button>
  </div>
  {!open&&!skip&&<p>{summary||'暂未回答'}</p>}
  {open&&<>
   {!free&&<div className="chips" role="group" aria-label={q.question}>
    {q.options.map(v=><button key={v} type="button" aria-pressed={picks.includes(v)} onClick={()=>toggle(v)}>
     <span className={multi?'mark':'mark radio'}>{picks.includes(v)&&<Check size={13}/>}</span>{v}
    </button>)}
    <button type="button" className="other" aria-pressed={!!other}
      onClick={()=>change({...empty,picks:multi?picks:[],other:!other})}>{other?<Check size={15}/>:<Plus size={15}/>}其他</button>
   </div>}
   {(free||other)&&<textarea aria-label={free?q.question:'其他回答 · '+q.question} rows={free?3:2}
     maxLength={free?1000:300} placeholder={free?'写下你愿意补充的细节…':'写下你的实际情况…'}
     value={note} onChange={e=>change({...value,note:e.target.value})}/>}
  </>}
 </section>
}

export function Survey({sheet,setSheet,topic,description,controls,feedback,thinking,changing,enabled,finish,reset}){
 const [folded,setFolded]=useState(new Set())
 const {questions,answers}=sheet
 const visible=visibleQuestions(questions,answers)
 const count=visible.filter(q=>answer(answers.get(q.id))).length
 function fold(id,closed){
   const next=new Set(folded)
   if(closed)next.add(id)
   else next.delete(id)
   setFolded(next)
 }
 function change(id,value){
   const next=new Map(answers).set(id,value)
   const shown=visibleQuestions(questions,next)
   const active=new Map(shown.filter(q=>next.has(q.id)).map(q=>[q.id,next.get(q.id)]))
   setSheet({questions,answers:active})
   setFolded(old=>new Set([...old].filter(key=>active.has(key))))
 }
 function locate(id){
   fold(id,false)
   const card=document.getElementById('survey-'+id)
   card.focus({preventScroll:true})
   card.scrollIntoView({block:'center'})
 }
 function clear(){
   if(!answers.size||confirm('清空所有问卷回答？将保留原始描述和问题。')){
     setSheet({questions,answers:new Map()})
     setFolded(new Set())
   }
 }
 return <div className="survey">
  <div className="survey-side">
   <section className="story">
    <div className="line"><b><Quote size={16}/>你的描述</b><small>{topic}</small></div>
    <p>{description}</p>
   </section>
   <section className="tracker">
    <div className="line"><b>回答进度</b><span aria-live="polite">{count} / {visible.length} 题</span></div>
    <div className="survey-track"><div style={{width:100*count/visible.length+'%'}}/></div>
    <div className="steps">{visible.map((q,i)=><button key={q.id} onClick={()=>locate(q.id)}>
     <span className={'number'+(answer(answers.get(q.id))?' done':'')}>{answer(answers.get(q.id))?<Check size={14}/>:i+1}</span>
     <span>{q.question}</span>{answers.get(q.id)?.skip&&<small>已跳过</small>}<ChevronRight size={15}/>
    </button>)}</div>
    <fieldset className="modelbar" disabled={thinking||changing}>{controls}</fieldset>
    <small>{enabled?'点选不调用模型。预览时会发送原文和已答内容，可能消耗额度。':'已关闭 AI，可在本地核对原文和回答。'}</small>
    <div className="survey-submit">
     {feedback}
     {!thinking&&<div className="line"><span className="mobile-count" aria-live="polite">已答 {count} / {visible.length}</span>
      <button className="primary" disabled={changing} onClick={finish}>{enabled?'预览经历草稿':'本地整理草稿'}<ArrowRight size={18}/></button>
     </div>}
    </div>
   </section>
  </div>
  <div className="survey-main">
   <div className="line"><h1>补充经历</h1><button disabled={thinking} onClick={clear}><RotateCcw size={15}/>重新填写</button></div>
   <p>选出符合实际的内容，点一下就能取消。所有问题都可以跳过。</p>
   <fieldset disabled={thinking}>
    {visible.map((q,i)=><Question key={q.id} q={q} index={i} value={answers.get(q.id)}
      folded={folded.has(q.id)} fold={closed=>fold(q.id,closed)} change={value=>change(q.id,value)}/>)}
   </fieldset>
   <button className="end" onClick={reset}>结束记录<X size={16}/></button>
  </div>
 </div>
}
