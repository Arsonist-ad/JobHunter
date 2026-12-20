import React,{useEffect,useRef,useState} from 'react'
import {ArrowUp,CheckCircle2,Download,FileText,History,Save,Sparkles,X} from 'lucide-react'
import Applications from './Applications'
import './resume.css'

async function api(headers,data,signal){
 const body=JSON.stringify(data)
 if(new TextEncoder().encode(body).length>=500000)throw Error('内容过长，请精简或减少所选经历。')
 const r=await fetch('/resumes',{method:'POST',headers:headers(),body,signal})
 if(r.ok&&r.headers.get('content-type')==='application/pdf')return r.blob()
 const result=await r.json().catch(()=>null)
 if(!r.ok||!result)throw Error(result?.error||'操作未完成，请检查内容长度或本地服务。')
 return result
}

export async function confirmRemoval(headers,id){
 const refs=await api(headers,{action:'impact',record:id})
 return confirm('确定删除这条经历及所有历史版本吗？'+(refs.length?
   '\n以下简历仍保留当时的内容，已导出的副本也不会删除：\n'+refs.join('、'):''))
}

function part(r){
 return {id:r.id,version:r.version,sourceTitle:r.title,title:r.title,period:'',role:'',mine:r.mine,text:r.mine,checked:true}
}
function blank(data){
 return {name:'',contact:'',target:data.options.find(o=>o.id===data.id).title,education:'',skills:'',
   jobVersion:data.jobVersion,plain:false,compact:false,parts:data.records.filter(r=>r.linked.length).map(part)}
}
const stale=(p,records)=>!records.some(r=>r.id===p.id&&r.version===p.version&&r.mine===p.mine)
const explain=e=>e instanceof TypeError?'无法连接本地服务，当前内容仍保留在页面。':e.message

function Rewrite({ai,Modal,data,source,apply,close}){
 const [requirement,pick]=useState(source.linked[0]||''),[stage,report]=useState(''),[result,show]=useState(null),[error,fail]=useState('')
 const request=useRef(null)
 useEffect(()=>()=>{request.current?.abort();request.current=null},[])
 const {config,Progress}=ai
 async function send(){
   if(request.current)return
   const c=new AbortController()
   request.current=c;report('正在连接本地服务');fail('')
   try{
     const r=await fetch('/resumes/rewrite',{method:'POST',headers:ai.headers(),signal:c.signal,
       body:JSON.stringify({revision:config.revision,job:data.id,jobVersion:data.jobVersion,
         record:source.id,version:source.version,requirement,confirmed:true})})
     if(!r.ok)throw Error('请求未完成，请刷新后核对资料。')
     const value=await ai.receive(r,s=>{if(s&&request.current===c)report(s)})
     if(request.current!==c)return
     if(value.error)fail(value.error)
     else show(value)
   }catch(e){if(!c.signal.aborted)fail(explain(e))}
   finally{if(request.current===c){request.current=null;report('')}}
 }
 return <Modal close={close}><div className="cvPopup"><h2>逐段改写</h2>
   <h3>个人贡献原话</h3><blockquote>{source.mine}</blockquote>
   {result?<><h3>当前稿</h3><p>{data.current}</p><h3>建议稿</h3><blockquote>{result.text}</blockquote>
     <p>请核对本人职责、技能和数字。采用只会修改当前岗位稿。</p>
     {Number.isInteger(result.tokens)&&<small>本次用量 {result.tokens} tokens</small>}
     <div className="line"><button onClick={close}>保留现稿</button><button className="primary" onClick={()=>apply(result.text)}>核对并采用</button></div></>
    :stage?<><Progress config={config} task="改写个人贡献" stage={stage} cancel={close}/><small>停止等待后，已发送的请求仍可能计费。</small></>
    :<>{!!source.linked.length&&<label>附带一条已关联的岗位要求<select value={requirement} onChange={e=>pick(e.target.value)}>
      <option value="">不附带</option>{source.linked.map(t=><option key={t}>{t}</option>)}</select></label>}
     {requirement&&<p>{requirement}</p>}
     <p>只向 {config.model||'Codex 默认模型'} 发送上方原话和所选要求，不发送联系方式、完整简历或其他经历。请先检查敏感内容，调用可能计费。</p>
     {error&&<p role="alert">{error}</p>}
     <div className="line"><button onClick={close}>取消</button><button className="primary" onClick={send}>确认发送</button></div></>}
 </div></Modal>
}

export default function Resume({initial,close,ai,Modal}){
 const box=useRef(),frame=useRef(),sheet=useRef()
 const [data,set]=useState(null),[draft,edit]=useState(null),[dirty,mark]=useState(false)
 const [step,go]=useState(0),[busy,wait]=useState(false),[note,tell]=useState(''),[error,fail]=useState('')
 const [popup,open]=useState(null),[preview,paint]=useState(''),[previewError,warn]=useState(false)
 const [pages,count]=useState(0),[fixed,freeze]=useState(null)
 const [exported,offer]=useState(null),[register,registering]=useState(false)
 const [ready,rendered]=useState(null)
 const [shown,loaded]=useState(null)
 const {headers}=ai
 const records=data?.records||[], parts=draft?.parts||[]
 const changed=parts.some(p=>stale(p,records))||data?.jobVersion!==draft?.jobVersion
 const complete=!!draft?.name.trim()&&!!draft?.target.trim()&&!!parts.length&&
   parts.every(p=>p.text.trim()&&p.title.trim()&&p.checked)&&!changed
 async function load(job){
   wait(true);fail('');tell('')
   try{
     const loaded=await api(headers,{action:'load',job})
     offer(null);set(loaded);edit(loaded.draft||(loaded.jobVersion?blank(loaded):null));mark(false);freeze(null);go(0)
   }catch(e){fail(explain(e))}
   finally{wait(false)}
 }
 useEffect(()=>{box.current.showModal();load(initial)},[])
 useEffect(()=>{
   if(!dirty)return
   const ask=e=>{e.preventDefault();e.returnValue=true}
   window.addEventListener('beforeunload',ask)
   return ()=>window.removeEventListener('beforeunload',ask)
 },[dirty])
 useEffect(()=>{
   if(!draft)return
   const controller=new AbortController()
   warn(false)
   const timer=setTimeout(async()=>{
     try{
       const r=await api(headers,{action:'preview',draft},controller.signal)
       if(!controller.signal.aborted){paint(r.html);rendered(draft);requestAnimationFrame(scale)}
     }catch{if(!controller.signal.aborted)warn(true)}
   },140)
   return ()=>{clearTimeout(timer);controller.abort()}
 },[draft])
 function scale(){
   const el=frame.current,body=el?.contentDocument?.body
   if(!body||!sheet.current||!body.children.length)return
   const factor=Math.min(1,sheet.current.clientWidth/794),height=Math.max(1123,body.offsetHeight)
   el.style.height=height+'px';el.style.transform='scale('+factor+')'
   sheet.current.style.height=Math.ceil(height*factor)+'px'
   count(Math.ceil(height/1123))
 }
 useEffect(()=>{
   if(!sheet.current)return
   const obs=new ResizeObserver(scale)
   obs.observe(sheet.current)
   return ()=>obs.disconnect()
 },[!!draft])
 function change(patch){
   offer(null);edit(d=>({...d,...patch}));mark(true);freeze(null);tell('');fail('')
 }
 function update(id,patch){change({parts:parts.map(p=>p.id===id?{...p,...patch}:p)})}
 function toggle(r,on){change({parts:on?[...parts,part(r)]:parts.filter(p=>p.id!==r.id)})}
 function discard(){return !dirty||confirm('此岗位有未保存的修改，放弃这些修改吗？可取消并先保存草稿。')}
 function exit(){if(!busy&&discard())close()}
 async function save(action){
   const r=await api(headers,{action,job:data.id,revision:data.revision,draft})
   set({...data,...r});mark(false)
   const n=action==='version'?r.history[0].number:null
   freeze(n);tell(n?'已另存 V'+n:'草稿已保存到本机')
   return n
 }
 async function perform(fn){
   if(busy)return
   wait(true);fail('');tell('')
   try{await fn()}catch(e){fail(explain(e))}
   finally{wait(false)}
 }
 function switchTo(job){
   if(dirty&&changed&&!discard())return
   perform(async()=>{if(dirty&&!changed)await save('draft');await load(job)})
 }
 async function exportFile(toFolder){
   offer(null)
   const number=fixed||await save('version')
   const result=await api(headers,{action:'export',job:data.id,number,toFolder,folder:data.folder})
   if(toFolder)tell('已写入 '+data.folder+' · '+result.name)
   else{
     const url=URL.createObjectURL(result),a=document.createElement('a')
     a.href=url;a.download='简历-'+data.id+'-V'+number+'.pdf';a.click()
     setTimeout(()=>URL.revokeObjectURL(url),30000)
     tell('已交给浏览器下载 V'+number+'，请核对下载结果。')
   }
   if(data.jobVersion)offer({job:data.id,number,version:data.jobVersion})
 }
 function restore(number){
   if(!discard())return
   open(null)
   perform(async()=>{
     const value=await api(headers,{action:'history',job:data.id,number})
     offer(null);edit(value);freeze(number);mark(false);go(1)
     tell('正在查看 V'+number+' · 编辑后可另存为新版本')
   })
 }
 function field(k,name,limit,placeholder='',multi=false){
   const Tag=multi?'textarea':'input'
   return <label>{name}<Tag aria-label={name} maxLength={limit} value={draft[k]} placeholder={placeholder}
      onChange={e=>change({[k]:e.target.value})}/></label>
 }
 const selected=parts.map(p=>p.id)
 const approved=complete||!!fixed
 return <dialog className="cvStudio" aria-label="简历工作台" ref={box} onCancel={e=>{e.preventDefault();exit()}}>
   <div className="cvBar">
     <h2><FileText size={21}/>简历工作台</h2>
     {draft&&<><small>{dirty?'尚未保存':fixed?'历史版本 V'+fixed:data.revision?'本地草稿':'新草稿'}</small>
       <button disabled={busy} onClick={()=>open('history')}><History size={17}/>历史版本</button>
       <button disabled={busy||changed||!!fixed} onClick={()=>perform(()=>save('draft'))}><Save size={17}/>保存草稿</button>
       <button disabled={busy||!complete||!!fixed} onClick={()=>perform(()=>save('version'))}>另存版本</button>
       <button disabled={busy} className="primary" onClick={()=>go(2)}><Download size={17}/>导出 PDF</button></>}
     <button disabled={busy} aria-label="退出简历工作台" onClick={exit}><X/></button>
   </div>
   {error&&<p role="alert">{error} 当前编辑内容未清空。</p>}
   {note&&<p aria-live="polite">{note}</p>}
   {busy&&<p aria-live="polite">正在处理，请稍候…</p>}
   {data&&!data.options.length&&<p>请先到岗位库新增目标岗位，再来选择简历素材。</p>}
   {draft&&<div className="cvGrid"><fieldset className="cvEdit" disabled={busy}>
     <label>目标岗位<select aria-label="切换简历岗位" value={data.id} onChange={e=>switchTo(Number(e.target.value))}>
       {data.options.map(o=><option key={o.id} value={o.id}>{o.title} · {o.company||'公司未填'} · #{o.id}</option>)}</select></label>
     <div className="cvTabs">{['选素材','改文稿','查排版'].map((t,i)=><button key={t} aria-pressed={step===i} onClick={()=>go(i)}>{i+1}　{t}</button>)}</div>
     {changed&&<div className="cvWarn">来源已更新或删除，旧版本仍保留。请在选素材中复核或移除过期经历。
       {data.jobVersion&&draft.jobVersion!==data.jobVersion&&<button onClick={()=>change({jobVersion:data.jobVersion})}>已核对当前目标岗位</button>}
       {!data.jobVersion&&<p>岗位已删除，仅可查看或导出已存版本。</p>}</div>}
     {step===0&&<>
       <div className="line"><h3>选入简历的经历</h3><small>已选 {parts.length} 段</small></div>
       <small>新稿带入已关联的个人贡献。勾选即可补充，原经历保持不变。</small>
       {parts.filter(p=>stale(p,records)).map(p=><div className="cvWarn" key={p.id}>{p.sourceTitle} · 旧来源已失效
         <button onClick={()=>toggle(p,false)}>移除旧段落</button></div>)}
       {records.map(r=><div className={'cvCard '+(selected.includes(r.id)?'in':'')} key={r.id}>
         <label className="cvCheck"><input type="checkbox" checked={selected.includes(r.id)} onChange={e=>toggle(r,e.target.checked)}/>{r.title}</label>
         <small>{r.linked.length?'已关联 · '+r.linked.join(' / '):'可手动补选'}</small>
         <details><summary>查看个人原话</summary><blockquote>{r.mine}</blockquote></details>
       </div>)}
       {!records.length&&<p>先在经历库补充「我具体做了什么」，团队成果不会自动入选。</p>}
       <button className="primary" onClick={()=>go(1)}>编辑岗位稿</button>
     </>}
     {step===1&&<>
       <small>联系与教育信息仅在本岗位保存，不发送给模型。</small>
       {field('name','姓名',60)}{field('target','求职意向',120)}
       {field('contact','联系方式',200,'邮箱、电话或所在城市')}
       {field('education','教育背景',600,'学校、专业、学历与毕业时间',true)}
       {parts.map((p,i)=>{
         const record=records.find(r=>r.id===p.id)
         return <div className="cvCard" key={p.id}>
           <div className="line"><b>经历 {i+1}</b><button disabled={!i} onClick={()=>{
             const next=[...parts];next.splice(i,1);next.splice(i-1,0,p);change({parts:next})
           }}><ArrowUp size={15}/>上移</button></div>
           <details><summary>查看原话 · 来源 V{p.version}</summary><blockquote>{p.sourceTitle}<br/>{p.mine}</blockquote></details>
           {Object.entries({title:'经历标题',period:'起止时间',role:'本人角色',text:'简历表述'}).map(([k,label])=>{
             const Tag=k==='text'?'textarea':'input'
             return <label key={k}>{label}<Tag aria-label={label+' '+(i+1)} maxLength={k==='text'?40000:k==='title'?150:80} value={p[k]}
              onChange={e=>update(p.id,{[k]:e.target.value,checked:false})}/></label>
           })}
           <div className="line"><button onClick={()=>update(p.id,{text:p.mine,checked:false})}>使用原话</button>
           {ai.config.enabled&&record&&!stale(p,records)&&<button onClick={()=>open(p)}><Sparkles size={16}/>AI 改写</button>}</div>
           <label className="cvCheck"><input type="checkbox" checked={p.checked} onChange={e=>update(p.id,{checked:e.target.checked})}/>已核对事实、分工和数字</label>
         </div>
       })}
       {field('skills','相关技能',500,'只填写本人确认的技能',true)}
       <button className="primary" onClick={()=>go(2)}>检查排版</button>
     </>}
     {step===2&&<>
       <h3>导出前检查</h3>
       <label>样式<select aria-label="简历样式" value={Number(draft.plain)} onChange={e=>change({plain:e.target.value==='1'})}><option value="0">靛蓝简约</option><option value="1">黑白打印</option></select></label>
       <label>行距<select aria-label="简历行距" value={Number(draft.compact)} onChange={e=>change({compact:e.target.value==='1'})}><option value="0">舒展</option><option value="1">紧凑</option></select></label>
       {approved?<p><CheckCircle2 size={17}/> 可导出 · {parts.length} 段个人经历</p>:<p className="cvWarn">请填写姓名、求职意向，至少选择一段经历并核对标题和表述。</p>}
       {pages>1&&<p className="cvWarn">篇幅超过一页，可调紧行距或精简。实际分页以 PDF 为准。</p>}
       <small>导出前会保存独立版本。打印时选择 A4 并关闭页眉页脚。默认导出目录可在「本地存储」更改。</small>
       {data.folder&&<><small>{data.folder}</small><button className="primary" disabled={!approved} onClick={()=>perform(()=>exportFile(true))}>保存到导出目录</button></>}
       <button className="primary" disabled={!approved} onClick={()=>perform(()=>exportFile(false))}>下载 PDF</button>
       <button disabled={!approved||!pages||previewError||ready!==draft||shown!==preview} onClick={()=>perform(async()=>{
         if(!fixed)await save('version')
         frame.current.contentWindow.print()
         tell('请在系统打印窗口确认保存结果。')
       })}>系统打印 / 另存 PDF</button>
       {exported&&fixed===exported.number&&<div className="cvNext">
         <strong>已投递这份简历？</strong>
         <small>将带入当前岗位和 V{exported.number}，保存前可核对日期和进度。</small>
         <button type="button" onClick={()=>registering(true)}>用此版本记录投递</button>
       </div>}
     </>}
   </fieldset>
   <div className="cvCanvas"><div className="line"><b>简历预览</b><small>{previewError?'预览未更新':!pages||ready!==draft?'排版中…':pages===1?'A4 · 单页':'A4 · 跨页预览'}</small></div>
     <div ref={sheet} className="cvSheet"><iframe title="简历预览" sandbox="allow-same-origin allow-modals" ref={frame} onLoad={()=>{scale();loaded(preview)}} srcDoc={preview}/></div>
   </div></div>}
   {register&&exported&&<Applications Modal={Modal} headers={headers} quick={exported} onFinish={saved=>{
     registering(false)
     if(saved){tell('已记录投递 · V'+exported.number+'，可在投递管理中跟进。');offer(null)}
   }}/>}
   {popup==='history'&&<Modal close={()=>open(null)}><div className="cvPopup"><h2>历史版本</h2>
     <p>载入为副本，修改后另存。原版本和其他岗位不受影响。</p>
     {!data.history.length&&<small>还没有另存版本。</small>}
     {data.history.map(v=><div className="line" key={v.number}><b>V{v.number}</b><small>{v.created.slice(0,16).replace('T',' ')}</small>
       <button onClick={()=>restore(v.number)}>载入 V{v.number}</button></div>)}
     <button onClick={()=>{if(discard()){open(null);load(data.id)}}}>返回已保存草稿</button>
   </div></Modal>}
   {popup&&popup!=='history'&&<Rewrite ai={ai} Modal={Modal} data={{...data,current:popup.text}}
     source={records.find(r=>r.id===popup.id)} apply={text=>{update(popup.id,{text,checked:false});open(null)}} close={()=>open(null)}/>}
 </dialog>
}
