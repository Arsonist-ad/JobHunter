import React,{useEffect,useRef,useState} from 'react'
import {Sparkles,X} from 'lucide-react'

const names={duties:'岗位职责',required:'硬性条件',preferred:'加分项'}

function Source({description,quote}){
 const index=description.indexOf(quote)
 if(index<0)return <small>原文已不含这句话</small>
 const end=index+quote.length
 return <details><summary>查看原句</summary>
   <div className="jobText">{description.slice(Math.max(0,index-32),index)}<mark>{quote}</mark>{description.slice(end,end+32)}</div>
 </details>
}

export function Evidence({job,onRemove}){
 if(!job.extracted?.length)return null
 return <div className="jobEvidence"><h3>已核对的原文摘录</h3>
   {job.extracted.map(({field,quote},i)=><div className="jobQuote" key={quote}>
     {onRemove&&<button type="button" aria-label={'移除摘录 '+quote} onClick={()=>onRemove(i)}><X size={17}/></button>}
     <b>{names[field]}</b><div>{quote}</div><Source description={job.description} quote={quote}/>
   </div>)}
 </div>
}

export default function JobParser({draft,setDraft,ai,lock,busy,stale,confirmSource}){
 const {config,headers,receive,Progress}=ai
 const [mode,setMode]=useState('idle'),[stage,report]=useState(''),[message,notice]=useState('')
 const [suggestions,show]=useState([]),[picked,choose]=useState([])
 const request=useRef(null)
 const {description,extracted=[]}=draft
 useEffect(()=>()=>{request.current?.abort();request.current=null},[])
 useEffect(()=>{notice('')},[description])
 function change(next){
   setMode(next)
   lock(next!=='idle')
 }
 function cancel(){
   request.current?.abort()
   request.current=null
   notice(mode==='waiting'?'已停止等待，已发送的请求仍可能计费。':'')
   change('idle')
 }
 async function parse(){
   if(request.current)return
   const current=new AbortController()
   request.current=current
   change('waiting');report('正在连接本地服务');notice('')
   try{
     const r=await fetch('/jobs/parse',{method:'POST',signal:current.signal,headers:headers(),
       body:JSON.stringify({description,confirmed:true,revision:config.revision})})
     if(!r.ok)throw Error()
     const result=await receive(r,value=>{if(request.current===current)report(value)})
     if(request.current!==current)return
     if(result.error){notice(result.error);change('idle');return}
     const items=result.items.filter(item=>!extracted.some(x=>x.quote===item.quote))
     const usage=Number.isInteger(result.tokens)?'本次用量 '+result.tokens+' tokens。':''
     if(!items.length){notice('没有新的可核对原句，可继续手动填写。'+usage);change('idle');return}
     show(items);choose([]);notice(usage);change('review')
   }catch{
     if(!current.signal.aborted){notice('解析未完成，输入已保留。请检查本地服务或手动填写。');change('idle')}
   }finally{if(request.current===current)request.current=null}
 }
 const limit=extracted.length+picked.length>40
 return <div className="jobParser">
   {mode==='idle'&&<>
     {config.enabled?<button type="button" disabled={busy||!description.trim()||stale}
       onClick={()=>{notice('');change('confirm')}}><Sparkles size={17}/>AI 解析岗位</button>
       :<small>可直接手填。需要 AI 解析时，请先在设置中启用模型。</small>}
     {stale&&<div role="alert">原文已修改。请核对已有摘录，移除无法定位的内容后确认。
       <button type="button" disabled={busy||extracted.some(x=>!description.includes(x.quote))}
         onClick={confirmSource}>已复核当前原文</button></div>}
     <Evidence job={draft} onRemove={busy?null:i=>setDraft({...draft,extracted:extracted.filter((_,n)=>i!==n)})}/>
   </>}
   {mode==='confirm'&&<>
     <b>发送招聘原文给 {config.model||'Codex 默认模型'}？</b>
     <p>仅发送上方原文，不附带个人资料、经历或备注。请先去掉敏感信息。调用可能计费，结果需你核对。</p>
     <div className="line"><button type="button" onClick={cancel}>取消</button>
       <button type="button" className="primary" onClick={parse}>确认发送原文</button></div>
   </>}
   {mode==='waiting'&&<Progress config={config} stage={stage} cancel={cancel} task="解析招聘原文"/>}
   {mode==='review'&&<>
     <b>勾选符合原文的要求</b><p>仅追加选中的摘录，手填内容保持不变。保存岗位后才会写入资料库。</p>
     {suggestions.map((item,i)=><div className="jobQuote" key={item.quote}>
       <label><input type="checkbox" checked={picked.includes(i)} onChange={e=>choose(e.target.checked?[...picked,i]:picked.filter(n=>n!==i))}/>
         <span><b>{names[item.field]}</b><br/>{item.quote}</span></label>
       <Source description={description} quote={item.quote}/>
     </div>)}
     {limit&&<p role="alert">最多保留 40 条摘录，请减少勾选。</p>}
     <div className="line"><button type="button" onClick={cancel}>放弃建议</button>
       <button type="button" className="primary" disabled={!picked.length||limit} onClick={()=>{
         setDraft({...draft,extracted:[...extracted,...suggestions.filter((_,i)=>picked.includes(i))]})
         confirmSource();change('idle')
       }}>加入已选 · {picked.length}</button></div>
   </>}
   {message&&<div role="alert">{message}</div>}
 </div>
}
