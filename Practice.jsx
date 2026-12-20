import React,{useState,useEffect,useRef} from 'react'

function ask(goal,source,turns){
 const answer=turns.at(-1)?.answer||''
 const context=answer||source
 const bank=[
  [/团队|大家|我们|一起|协作/,'请把团队分工拆开说，哪一步由你本人完成？'],
  [/数据|报表|清洗|统计|Excel|SQL/i,'你怎样核对数据是否可靠？能举一个具体例子吗？'],
  [/访谈|调研|问卷/,'你在访谈或调研中承担了什么工作？能举个例子吗？'],
  [/测试|缺陷|复现/,'你怎样判断问题已经解决？哪些验证是你本人做的？'],
  [/设计|原型|界面/,'当时比较过哪些方案？你怎样判断哪个更适合用户？'],
  [/困难|问题|失败|不足/,'你尝试过哪些处理办法，最后为什么这样选择？'],
  [/\d/,'这个数字的依据是什么？哪些结果可以归因于你的工作？']
 ]
 const rest=['围绕「'+goal.slice(0,45)+'」，请用这段经历说明你本人做了什么？',
  '当时有哪些限制？你为什么选择这种做法？','你观察到什么结果？可以用什么事实验证？',
  '如果重新做一次，你会先改哪一步？']
 return [...bank.filter(([pattern])=>pattern.test(context)).map(x=>x[1]),...rest]
   .find(q=>!turns.some(t=>t.q===q))
}

export default function Practice({data,Modal,close,review,ai,headers,onCount}){
 const {row,parts,requirements}=data
 const [goal,target]=useState(requirements[0]||''),[source,pick]=useState(parts[0]||'')
 const [turns,set]=useState([]),[answer,type]=useState(''),[phase,go]=useState(0)
 const [note,write]=useState(''),[dirty,mark]=useState(false)
 const [suggestion,suggest]=useState(null),[pending,preview]=useState(null),[error,fail]=useState('')
 const [stage,report]=useState(''),request=useRef(null)
 const [history,list]=useState(data.history||[]),[saved,restore]=useState(null)
 const [busy,wait]=useState(false),[message,tell]=useState('')
 const label=saved?.label||row
 const {config,Progress}=ai
 function changed(){mark(true);tell('')}
 async function persist(action,id){
   if(busy||pending)return
   if(action==='deletePractice'&&!confirm('只删除这次保存的练习？其他练习、简历和经历都会保留。'))return
   if(action==='readPractice'&&dirty&&!confirm('载入练习将放弃当前未保存的修改，继续吗？'))return
   wait(true);fail('');tell('')
   const payload={action,id:row.id,revision:row.revision,sessionId:id}
   if(action==='savePractice'){
     payload.origin=saved?.id
     payload.session={phase,turns,answer,note,suggestion,source,goal}
   }
   try{
     const r=await fetch('/applications',{method:'POST',headers,body:JSON.stringify(payload)})
     const value=await r.json().catch(()=>null)
     if(!r.ok||!value)throw Error(value?.error||'无法处理这份记录，请检查材料长度后重试。')
     if(action==='readPractice'){
       target(value.goal);pick(value.source);type(value.answer);write(value.note)
       set(value.turns);go(value.phase);suggest(value.suggestion||null)
       restore({id,label:value.label});mark(false);tell('已载入副本，修改后可另存。')
     }else{
       list(value.history);onCount(value.history.length)
       if(action==='savePractice'){
         restore({id:value.history[0].id,label});mark(false);tell('已保存到本机，可在面试准备中重新打开。')
       }else tell('已删除这条练习记录。')
     }
   }catch(e){fail(e instanceof TypeError?'无法连接本地服务，当前内容已保留。':e.message)}
   finally{wait(false)}
 }
 function restart(){
   if(dirty&&!confirm('放弃未保存的修改并回到面试准备？'))return
   target(requirements[0]||'');pick(parts[0]||'');type('');write('');set([]);go(0)
   suggest(null);restore(null);mark(false);tell('');fail('')
 }
 const question=suggestion?.question||ask(goal,source,turns)
 const long=goal.length>4000||source.length>4000
 useEffect(()=>()=>{request.current?.abort();request.current=null},[])
 function cancel(){
   request.current?.abort();request.current=null;report('');preview(null)
 }
 function prepare(index){
   fail('')
   preview({index,answer:index===null?turns.at(-1)?.answer||'':turns[index].answer})
 }
 async function send(){
   if(request.current)return
   const c=new AbortController()
   request.current=c;report('正在连接本地服务')
   try{
     const response=await fetch('/practice/suggest',{method:'POST',headers,signal:c.signal,
       body:JSON.stringify({requirement:goal,excerpt:source,answer:pending.answer,confirmed:true,revision:config.revision})})
     if(!response.ok)throw Error()
     const result=await ai.receive(response,s=>{if(request.current===c&&s)report(s)})
     if(request.current!==c)return
     if(result.error){fail(result.error);return}
     if(pending.index!==null){
       changed();set(turns.map((t,i)=>i===pending.index?{...t,feedback:result}:t))
     }else if(turns.some(t=>t.q===result.question)||result.question===question){
       fail('这道题已经出现过，请继续当前题目。')
     }else{changed();suggest(result)}
   }catch{if(!c.signal.aborted)fail('AI 暂时不可用，仍可使用本地题目。')}
   finally{if(request.current===c)cancel()}
 }
 const answered=turns.filter(t=>t.answer)
 const text=answered.map(t=>t.answer).join('\n')
 useEffect(()=>{
   if(!dirty)return
   const warn=e=>{e.preventDefault();e.returnValue=true}
   window.addEventListener('beforeunload',warn)
   return ()=>window.removeEventListener('beforeunload',warn)
 },[dirty])
 function exit(){if(busy)return;if(pending){cancel();return}if(!dirty||confirm('关闭后会丢失未保存的修改，确认关闭？'))close()}
 function advance(skip,end){
   if(skip&&answer.trim()&&!confirm('跳过会丢弃本题输入，确定跳过？'))return
   const next=[...turns,{q:question,answer:skip?'':answer.trim()}]
   set(next);type('');changed();suggest(null);fail('')
   if(end||next.length===4)go(2)
 }
 function material(label,list,value,update){
   return <label>{label}
     {!!list.length&&<select aria-label={'选择'+label} value={list.includes(value)?value:''} onChange={e=>update(e.target.value)}>
       <option value="">自行填写</option>{list.map((x,i)=><option key={i} value={x}>{i+1} · {x.slice(0,42)}</option>)}</select>}
     <textarea aria-label={label} rows="3" value={value} onChange={e=>update(e.target.value)}/>
   </label>
 }
 return <Modal close={exit}><fieldset disabled={busy} className="practice" onChange={changed}>
  <h2>{['面试准备','模拟面试','面试复盘'][phase]}</h2>
  <small>{saved?'练习时 · ':''}{caption(label)} · {label.number?'投递简历 V'+label.number:'未关联简历'}</small>
  <small>手动保存到本机，包含所选片段、回答和复盘。关闭后仅保留已保存的内容。</small>
  {message&&<small role="status">{message}</small>}
  {!pending&&phase>0&&<div className="line">
    <button onClick={restart}>返回准备</button>
    <button disabled={!dirty} onClick={()=>persist('savePractice')}>{saved?'另存练习':'保存练习'}</button>
  </div>}
  {!phase&&history.length>0&&<details className="savedPractice"><summary>已保存的练习（{history.length}）</summary>
    {history.map(h=><div key={h.id} className="line">
      <small>{h.created.slice(0,19).replace('T',' ')}</small>
      <button onClick={()=>persist('readPractice',h.id)}>{h.phase===1?'继续练习':'查看复盘'}</button>
      <button aria-label={'删除练习 '+h.id} onClick={()=>persist('deletePractice',h.id)}>删除</button>
    </div>)}
  </details>}
  {error&&<p role="alert">{error}</p>}
  {pending?<>{stage?<><Progress stage={stage} config={config} task="面试练习" cancel={cancel}/>
    <small>停止等待后已发送的请求仍可能计费。</small></>:<>
    <b>确认发送给 {config.model||config.provider}</b>
    <small>仅发送以下内容。请检查是否含有个人信息。</small>
    <p>要求 · {goal}</p><p>经历 · {source}</p>
    {pending.answer&&<p>回答 · {pending.answer}</p>}
    <div className="line"><button onClick={cancel}>取消发送</button><button className="primary" onClick={send}>确认发送</button></div>
   </>}</>:phase===0?<>{material('岗位要求',requirements,goal,target)}
    <small>{requirements.length?'取自当前岗位，可能与投递时不同。':'没有可用的当前要求，请填写想练习的能力。'}</small>
    {material('本人经历',parts,source,pick)}
    <small>{parts.length?'来自当时投递的简历。可删改片段，仅用于本次练习。':'请手填一段本人经历，不会自动选用其他简历。'}</small>
    {source.length>4000&&source.length<=40000&&goal.length<=4000&&<small>经历超过 4000 字，可缩短后使用 AI 或继续本地练习。</small>}
    {(source.length>40000||goal.length>4000)&&<p role="alert">请将岗位要求缩短至 4000 字以内、经历缩短至 40000 字以内，以便保存。</p>}
    <button className="primary" disabled={!goal.trim()||!source.trim()||source.length>40000||goal.length>4000} onClick={()=>{changed();go(1)}}>开始练习</button></>:
  <><details><summary>查看出题依据</summary><p>{goal}</p><p>{source}</p></details>
  {phase===1?<div key={turns.length}>
    <small>第 {turns.length+1} / 4 题 · {turns.at(-1)?.answer?'根据上次回答追问':'围绕所选经历'}</small>
    <h3 aria-live="polite">{question}</h3>
    {config.enabled&&!long&&<button disabled={!!answer.trim()} onClick={()=>prepare(null)}>AI 选题</button>}
    {suggestion&&<small>AI 选题 · {suggestion.tip} {Number.isInteger(suggestion.tokens)&&suggestion.tokens+' tokens'}</small>}
    <textarea autoFocus aria-label="面试回答" placeholder="试着说清背景、个人行动和结果…" rows="5" value={answer} maxLength={3000} onChange={e=>type(e.target.value)}/>
    <div className="apTools"><button onClick={()=>advance(true,false)}>跳过本题</button>
     {turns.length<3&&<button disabled={!answer.trim()} onClick={()=>advance(false,true)}>回答并复盘</button>}
     <button className="primary" disabled={!answer.trim()} onClick={()=>advance(false,false)}>{turns.length===3?'完成复盘':'回答并追问'}</button></div>
  </div>:<>
   <b>已答 {answered.length} 题 · 跳过 {turns.length-answered.length} 题</b>
   <div className="apNext">{!answered.length?'可以挑一道跳过的问题，用一件具体的小事再练一次。':<>
    {!/我|本人|独立/.test(text)&&<span>区分团队成果和你亲自做的事。</span>}
    {!/因为|考虑|为了|因此/.test(text)&&<span>补充选择这种做法的理由。</span>}
    {!/结果|反馈|验证|发现|提升|减少/.test(text)&&<span>补充能验证结果的事实，没有数据也可以描述反馈。</span>}
    <span>核对每个数字和职责，保留能举例解释的部分。</span></>}</div>
   {turns.map((t,i)=><details key={i}><summary>{t.q}</summary><p>{t.answer||'已跳过'}</p>
    {t.feedback&&<p>针对「{t.feedback.quote}」的建议 · {t.feedback.tip}</p>}
    {t.answer&&config.enabled&&!long&&<button onClick={()=>prepare(i)}>AI 分析本题</button>}
    {t.answer&&<button disabled={note.length+t.answer.length+1>40000} onClick={()=>{changed();write([note,t.answer].filter(Boolean).join('\n'))}}>加入复盘草稿</button>}</details>)}
   <label>要补入经历的事实<textarea aria-label="复盘草稿" rows="4" maxLength={40000} value={note} onChange={e=>write(e.target.value)}/></label>
   <small>只带入上方文字。下一步填写标题、核对个人贡献后再保存，不会修改旧经历。</small>
   <button className="primary" disabled={!note.trim()} onClick={()=>review(note.trim())}>核对新经历</button>
   <button onClick={restart}>再练一次</button>
  </>}</>}
 </fieldset></Modal>
}
function caption(r){return [r.company,r.title].filter(Boolean).join(' · ')}
