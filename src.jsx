import React,{useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {House,Layers,FileText,Plus,ArrowUp,ArrowRight,Settings,HardDrive,Search,GraduationCap,Trophy,BriefcaseBusiness,Users,FolderKanban,ChevronRight,X,Trash2,Copy,Check,Download,PenLine,Flower,CodeXml,CalendarDays} from 'lucide-react'
import './style.css'
import Jobs from './Jobs'
import Home from './Home'
import Applications from './Applications'
import Resume,{confirmRemoval} from './Resume'
import {prompts,classify,interview} from './interview'
import {Survey,answeredTurns} from './Survey'
import {tags,suggestions,related,combine} from './experience'

const kinds=['课程','项目','实习','比赛','活动']
const icons=[GraduationCap,CodeXml,BriefcaseBusiness,Trophy,Users]
const examples=[
 ['校园二手交易平台','项目','和同学完成了校园二手交易平台，我负责设计商品发布流程和交互原型。','设计商品发布流程和交互原型'],
 ['大学生数学建模竞赛','比赛','参加了数学建模竞赛，主要负责用 Python 清洗数据和绘制图表。','用 Python 清洗数据并制作可视化图表'],
 ['用户研究与分析','课程','完成用户研究课程作业，独立设计访谈提纲并整理访谈记录。','独立设计访谈提纲并整理访谈记录']
].map(([title,kind,body,mine])=>({title,kind,body,mine,team:''}))
const date=()=>new Date().toLocaleDateString('sv-SE')
const blank=()=>({title:'',kind:'项目',body:'',mine:'',team:'',date:date(),polished:'',skills:''})
const defaults={provider:'api',base:'https://api.openai.com/v1',model:'',key:'',enabled:false,effort:''}
const models={'':'Codex 默认','gpt-6-luna':'GPT-6 Luna','gpt-6.2-sol':'GPT-6.2 Sol','gpt-6.3-astra':'GPT-6.3 Astra'}
const services=[
 {name:'OpenAI',base:defaults.base,ids:['gpt-5.4-mini',...Object.keys(models).filter(Boolean)]},
 {name:'DeepSeek · 深度求索',base:'https://api.deepseek.com',ids:['deepseek-flash','deepseek-v4-pro']},
 {name:'阿里云百炼 · 通义千问（北京）',base:'https://dashscope.aliyuncs.com/compatible-mode/v1',ids:['qwen-plus','qwen-flash','qwen-max']},
 {name:'智谱 AI · GLM',base:'https://open.bigmodel.cn/api/paas/v4',ids:['glm-5.3-flash','glm-5.2','glm-5.4']},
 {name:'Google · Gemini',base:'https://generativelanguage.googleapis.com/v1beta/openai',ids:['gemini-4-hydrogen','gemini-4-neon']}
]
const levels={'':'默认思考',low:'低',medium:'中',high:'高',xhigh:'极高'}
function Controls({config,open,update}){
 const codex=config.provider==='codex'
 return <>
 {codex?<select aria-label="当前模型" value={config.model} onChange={e=>update({model:e.target.value,effort:''})}>
   {Object.entries(models).map(([id,label])=><option key={id} value={id}>{label}</option>)}
 </select>:<button aria-label={config.enabled?'AI 已启用':'配置 AI'} onClick={open}><Flower size={17}/>{config.enabled?config.model:'配置 AI'}</button>}
 {config.enabled&&<select aria-label="思考强度" title="思考强度取决于模型支持，默认使用模型自身设置" value={config.effort} onChange={e=>update({effort:e.target.value})}>
   {Object.entries(levels).map(([id,label])=><option key={id} value={id}>{id?'思考 · '+label:label}</option>)}
 </select>}
 </>
}
function Progress({stage,cancel,config,task}){
 const [start]=useState(Date.now)
 const [seconds,tick]=useState(0)
 const [offline,setOffline]=useState(!navigator.onLine)
 useEffect(()=>{
   const timer=setInterval(()=>tick(Math.floor((Date.now()-start)/1000)),1000)
   const change=()=>setOffline(!navigator.onLine)
   window.addEventListener('offline',change);window.addEventListener('online',change)
   return ()=>{clearInterval(timer);window.removeEventListener('offline',change);window.removeEventListener('online',change)}
 },[])
 const interrupted=/重连|中断|失败/.test(stage)
 return <div className={'progress '+(offline||interrupted?'paused':'')}>
 <div className="line"><b><Flower size={19}/>{task}</b><button type="button" onClick={cancel}>取消</button></div>
 <div className="track" role="progressbar" aria-label={task}/>
 <div className="line"><span aria-live="polite">{offline?'浏览器已离线 · ':''}{stage}</span><small>{seconds} 秒</small></div>
 <small>{config.model||'Codex 默认'} · {levels[config.effort]}{seconds>=20&&!interrupted?' · 等待时间较长，可取消后切换模型':''}</small></div>
}

async function receive(r,stage){
 if(!r.headers.get('content-type')?.includes('ndjson'))return r.json()
 const reader=r.body.pipeThrough(new TextDecoderStream()).getReader()
 let buffer=''
 while(true){
   const {value,done}=await reader.read()
   if(done)throw Error('与本地服务的连接中断，请检查服务后重试。')
   buffer+=value
   const lines=buffer.split('\n')
   buffer=lines.pop()
   for(const line of lines){
     const event=JSON.parse(line)
     if(event.stage)stage(event.stage)
     if(event.result)return event.result
   }
 }
}
let libraryVersion=''
const localHeaders=()=>({'Content-Type':'application/json','X-Library':libraryVersion})

function Locations({paths,update,exportRows}){
 const [choice,preview]=useState(null),[pending,busy]=useState(''),[message,notice]=useState('')
 async function action(route,body){
   if(pending)return
   busy(route);notice('')
   try{
     const response=await fetch('/storage/'+route,{method:'POST',headers:localHeaders(),body:JSON.stringify(body)})
     const value=await response.json()
     if(!response.ok){notice(value.error||'操作失败，请检查本地服务。');return}
     if(route==='select'){
       if(!value.cancelled)preview(value)
     }else if(route==='apply'){
       libraryVersion=value.version
       update(value)
       notice(choice.kind==='export'?'已更新导出位置。':'已切换资料库，原文件保留。其他窗口需刷新。')
     }else notice('已导出 '+value.name)
   }catch{notice('未收到本机服务的确认，请先检查文件和当前位置。')}
   finally{busy('');if(route==='apply')preview(null)}
 }
 const select=(kind,reset=false)=>action('select',{kind,reset})
 return <div className="locations">
   {pending?<small aria-live="polite">{pending==='select'?'请在本机选择文件夹…':'正在处理，请勿关闭窗口…'}</small>:
    choice?<div className="storage-choice">
     <b>{choice.kind==='export'?'新的默认导出位置':choice.kind==='recover'?'重新连接资料库':'将资料库复制到'}</b>
     <code>{choice.folder}</code>
     <small>{choice.kind==='database'?'复制基本资料、经历和历史，校验后切换。保留原库，不复制密钥，不覆盖已有数据库。':
       choice.kind==='recover'?'仅选择自己信任的 records.db 所在目录。旧快照可能缺少后续修改，不会自动合并。':'仅影响今后的 JSON 导出，已有文件不会移动。'}</small>
     <div className="line actions"><button onClick={()=>preview(null)}>取消更改</button>
     <button onClick={()=>action('apply',{token:choice.token,confirmed:true})}>{choice.kind==='database'?'确认迁移':'确认更改'}</button></div>
    </div>:!paths.available?<div className="line actions">
      <button onClick={()=>location.reload()}>重新检查</button>
      <button onClick={()=>select('recover')}>选择已有资料库</button></div>:<>
     <small>{paths.environment?'启动目录由 A_DATA_DIR 指定，位置偏好仅对该启动目录有效。':'更改资料位置不会移动 AI 配置。'}</small>
     <div className="line actions"><button onClick={()=>select('database')}>更改资料位置</button>
       {paths.custom&&<button onClick={()=>select('database',true)}>迁回默认目录</button>}</div>
     <b>默认导出位置</b><code>{paths.export||'浏览器下载'}</code>
     <div className="line actions"><button onClick={()=>select('export')}>选择导出文件夹</button>
       {paths.export&&<button onClick={()=>select('export',true)}>恢复浏览器下载</button>}</div>
     <small>此目录也可用于简历 PDF。JSON 仅包含已保存经历，不含简历与 AI 配置。请妥善保管。</small>
     <div className="line actions"><button onClick={()=>paths.export?action('export',{}):exportRows()}><Download size={18}/>导出经历 JSON</button>
       {paths.export&&<button onClick={exportRows}>使用浏览器下载</button>}</div>
    </>}
    <small aria-live="polite">{message}</small>
 </div>
}

function Library(){
 const [paths,update]=useState(null)
 useEffect(()=>{
   fetch('/storage').then(r=>r.json()).then(value=>{libraryVersion=value.version;update(value)}).catch(()=>update(false))
 },[])
 if(paths===null)return <p>正在打开资料库…</p>
 if(paths?.available)return <App/>
 return <section className="recovery"><h2>资料库暂时不可用</h2>
 <p>请重新连接磁盘，或选择已有资料库。为避免数据分散，未自动新建空库。</p>
 {paths?<><code>{paths.records}</code><Locations paths={paths} update={update}/></>:<button onClick={()=>location.reload()}>重试连接本机服务</button>}
 </section>
}

function Storage({config,count,exportRows}){
 const [paths,setPaths]=useState(null),[feedback,notice]=useState('')
 useEffect(()=>{
   fetch('/storage').then(r=>{if(!r.ok)throw Error();return r.json()})
     .then(setPaths).catch(()=>notice('无法读取存储位置，请检查本地服务。'))
 },[])
 async function copy(){
   try{await navigator.clipboard.writeText(paths.folder);notice('已复制文件夹路径')}
   catch{notice('请选中下方路径手动复制')}
 }
 return <details className="storage">
   <summary><HardDrive size={20}/>数据存放位置<small>{count} 条经历</small><ChevronRight size={18}/></summary>
   <div>
    {paths&&<>
     <b>本机数据文件夹</b>
     <div className="line"><code>{paths.folder}</code><button onClick={copy} aria-label="复制文件夹路径"><Copy size={17}/></button></div>
     <b>经历、岗位、简历与基本资料</b><code>{paths.records}</code>
     <small>确认保存后，原话、个人分工、团队成果、润色稿和技能标签都在这里。未保存的问答和草稿会在刷新或关闭页面后丢失。</small>
     <b>AI 配置 · {paths.saved?'已保存到本机':config.enabled?'仅当前页面使用':'未保存'}</b>
     {paths.saved&&<code>{paths.config}</code>}
     <small>{!paths.saved?'当前没有本地配置文件。':config.provider==='codex'?'仅保存 Codex 选项和模型版本。登录凭据由 Codex 管理。':config.hasKey?'文件内含明文密钥，请勿分享或上传。':'文件保存服务地址和模型名称。'} 清除 AI 配置不会删除经历。</small>
    </>}
    <small aria-live="polite">{feedback}</small>
    {paths&&<Locations paths={paths} update={setPaths} exportRows={exportRows}/>}
   </div>
 </details>
}
function ConnectionCheck({form,revision}){
 const request=useRef(null)
 const [mode,running]=useState(''),[confirm,preview]=useState(false),[message,report]=useState('')
 React.useLayoutEffect(()=>{
   report('');preview(false);running('')
   return ()=>{request.current?.abort();request.current=null}
 },[form,revision])
 function stop(){
   request.current?.abort();request.current=null;running('')
   report(mode==='trial'?'已停止等待，已发送的请求仍可能计费。':'已停止检查。')
 }
 async function check(mode){
   if(request.current)return
   const ctrl=new AbortController()
   request.current=ctrl;running(mode);preview(false);report('')
   const data={mode,base:form.base.trim()}
   if(mode==='trial')Object.assign(data,{confirmed:true,model:form.model.trim()},
     revision&&!form.key.trim()?{revision}:{key:form.key.trim()})
   try{
     const r=await fetch('/model/check',{method:'POST',headers:{'Content-Type':'application/json'},signal:ctrl.signal,body:JSON.stringify(data)})
     const value=await r.json()
     if(!r.ok||typeof value.message!=='string')throw Error()
     if(request.current===ctrl)report((value.ok?'通过':'未通过')+' · '+value.elapsedMs+' ms · '+value.message+
       (value.sent&&!value.ok?' 请求可能已计费，未自动重发。':''))
   }catch{
     if(request.current===ctrl)report('本地服务未返回结果。'+(mode==='trial'?'请求可能已计费。':''))
   }finally{if(request.current===ctrl){request.current=null;running('')}}
 }
 return <div className="diagnostics">
   {mode?<Progress stage={mode==='trial'?'可能产生费用，停止等待无法撤回请求':'仅检查网络，不发送密钥'} task={mode==='trial'?'正在测试模型':'正在检查连接'} cancel={stop} config={{...form,model:mode==='network'?'网络检查':form.model}}/>:
    confirm?<><b>确认向以下服务发送一次测试？</b>
      <code>{form.base.trim()} · {form.model.trim()}</code>
      <small>仅发送「请只回复 OK」，可能计费。不会发送个人资料或经历，也不会保存设置。</small>
      <div className="line actions"><button onClick={()=>preview(false)}>取消测试</button><button className="primary" onClick={()=>check('trial')}>确认发送一次</button></div></>:
    <><div className="line actions"><button disabled={!form.base.trim()} onClick={()=>check('network')}>检查网络</button>
      <button disabled={!form.base.trim()||!form.model.trim()} onClick={()=>{report('');preview(true)}}>测试模型连接</button></div>
      <small>检查网络无需密钥。测试模型会在确认后调用一次接口。</small></>}
   {message&&<small className="check-result" aria-live="polite">{message}</small>}
 </div>
}

function Config({config,apply,count,exportRows,turnCount,share}){
 const [form,change]=useState(()=>config.provider==='codex'?{...defaults,provider:'codex'}:config)
 const [service,choose]=useState(()=>services.find(s=>s.base===form.base))
 const [manual,customize]=useState(()=>!!form.model&&!service?.ids.includes(form.model))
 function switchService(base){
   const next=services.find(s=>s.base===base)
   choose(next);customize(!next);setError('')
   change({...form,base,model:next?.ids[0]||'',key:''})
 }
 const [version,versionSelect]=useState(config.provider==='codex'?config.model:'')
 const [remember,keep]=useState(!!config.revision)
 const [pending,setPending]=useState(false),[error,setError]=useState('')
 const codex=form.provider==='codex'
 const reuse=remember&&config.hasKey&&form.base===config.base
 const option=(name,label,placeholder)=> <label>{label}<input type={name==='key'?'password':'text'} autoComplete="off" placeholder={placeholder} value={form[name]} onChange={e=>change({...form,[name]:e.target.value,...(name==='base'?{key:''}:{})})}/></label>
 async function submit(enabled){
   setPending(true);setError('')
   const persist=enabled&&(remember||codex)
   try{
     const value={provider:'api',base:form.base.trim(),model:form.model.trim(),key:form.key.trim(),enabled:true,effort:config.provider==='api'&&form.base===config.base&&form.model===config.model?config.effort:''}
     if(persist||config.revision||!enabled){
       const data=!persist?{enabled:false}:codex?{provider:'codex',model:version,enabled:true,effort:config.provider==='codex'&&version===config.model?config.effort:''}:{...value,revision:reuse?config.revision:undefined}
       const r=await fetch('/config',{method:'POST',headers:localHeaders(),body:JSON.stringify(data)})
       if(!r.ok)throw Error()
       const saved=await r.json()
       if(persist||!enabled)return apply({...defaults,...saved})
     }
     apply({...value,codexAvailable:config.codexAvailable})
   }catch{setError('保存失败，请检查本地写入权限、服务地址和密钥。')}
   finally{setPending(false)}
 }
 return <><h2>AI 与本地存储</h2>
 <Storage config={config} count={count} exportRows={exportRows}/>
 <p>追问和润色会把当前经历、问答或旧稿发给所选服务，可能消耗额度。{share?'你已允许同时发送基本资料。':'基本资料仅保存在本机。'}</p>
 <div className="config">
 {turnCount>0&&<small>已保留本条经历的内容。下次发送时，所选服务会收到本次描述和已答内容，不包含其他档案。</small>}
 <div className="chips">{[['api','API Key'],['codex','本机 Codex']].map(([id,label])=><button key={id} aria-pressed={form.provider===id} onClick={()=>change({...form,provider:id})}>{label}</button>)}</div>
 {codex?<div className="rewrite"><b>{config.codexAvailable?'已检测到 Codex CLI':'未检测到 Codex CLI'}</b>
 <label>模型版本<select value={version} onChange={e=>versionSelect(e.target.value)}>
 <option value="">Codex 默认模型</option>
 <option value="gpt-6-luna">GPT-6 Luna · 快速整理</option>
 <option value="gpt-6.2-sol">GPT-6.2 Sol · 简历写作</option>
 <option value="gpt-6.3-astra">GPT-6.3 Astra · 复杂分析</option>
 </select></label><small>可用版本取决于你的账号和 CLI。无法调用时不会自动换模型。</small>
 <small>请先在本机 Codex 中使用 ChatGPT 登录。每次发送前会检查登录方式，无法确认时将停止请求。使用 Codex 额度，具体限制取决于套餐。</small>
 <small>只在本机记住此选择，替换之前保存的 API 配置。</small></div>:<>
 <label>服务商<select aria-label="服务商" value={service?.base||''} onChange={e=>switchService(e.target.value)}>
 {services.map(s=><option key={s.base} value={s.base}>{s.name}</option>)}
 <option value="">自定义 · OpenAI 兼容接口</option>
 </select></label>
 {service?<small className="endpoint">服务地址 {service.base}</small>:<>
 <small>使用兼容 Chat Completions 的可信地址，远程服务需使用 HTTPS。</small>
 {option('base','服务地址','https://api.example.com/v1')}</>}
 {service&&<label>模型名称<select aria-label="模型名称" value={manual?'custom':form.model} onChange={e=>{
    const id=e.target.value
    customize(id==='custom');change({...form,model:id==='custom'?'':id})
 }}>
 <option disabled value="">请选择模型</option>
 {service.ids.map(id=><option key={id} value={id}>{id}</option>)}
 <option value="custom">手动填写模型 ID</option>
 </select></label>}
 {(!service||manual)&&option('model',service?'自定义模型 ID':'模型名称','填写服务商提供的模型 ID')}
 {service&&<small>可用模型以账号权限为准。使用其他区域或工作空间地址时，请选自定义服务商。</small>}
 {option('key','API Key',reuse?'已保存，留空沿用原密钥':'仅本机模型可留空')}
 <ConnectionCheck form={form} revision={reuse?config.revision:null}/>
 <label className="remember"><input type="checkbox" checked={remember} onChange={e=>keep(e.target.checked)}/>在这台电脑上记住配置</label>
 <small>{remember?'密钥将以明文保存在原配置目录的 model.json 中，不随档案导出。仅建议在私人电脑上使用。':config.revision?'启用后会清除已保存配置，改为仅本页使用。':'仅当前页面使用，刷新后清除。'}</small></>}
 {error&&<small role="alert">{error}</small>}
 <div className="line"><button disabled={pending} onClick={()=>submit(false)}>清除 AI 配置</button>
 <button className="primary" disabled={pending||(codex?!config.codexAvailable:!form.model.trim()||!form.base.trim()||(!reuse&&!form.key.trim()&&!/^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])([:/]|$)/i.test(form.base)))} onClick={()=>submit(true)}>启用 AI</button></div></div>
 </>
}
function download(data){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
 a.download='A-经历-'+date()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function Modal({close,children}){
 const ref=useRef()
 useEffect(()=>{ref.current.showModal()},[])
 return <dialog ref={ref} onCancel={e=>{e.preventDefault();close()}}><button className="close" aria-label="关闭" onClick={close}><X/></button>{children}</dialog>
}
function Graduation({year,month,change}){
 const now=new Date(),current=now.getFullYear()
 const nextJune=current+(now.getMonth()>5?1:0)
 const earlier=Array.from({length:20},(_,i)=>current-1-i)
 const upcoming=Array.from({length:11},(_,i)=>current+i)
 if(year&&Number(year)<current-20)earlier.push(Number(year))
 if(year&&Number(year)>current+10)upcoming.push(Number(year))
 return <fieldset className="graduation">
 <legend>毕业年月（预计或实际）</legend>
 <div className="dateParts">
 <select aria-label="毕业年份" required={!!month} value={year} onChange={e=>change([e.target.value,month])}>
 <option value="">选择年份</option>
 <optgroup label="今年及以后">{upcoming.map(y=><option key={y} value={y}>{y} 年</option>)}</optgroup>
 <optgroup label="往年">{earlier.map(y=><option key={y} value={y}>{y} 年</option>)}</optgroup>
 </select>
 <select aria-label="毕业月份" required={!!year} value={month} onChange={e=>change([year,e.target.value])}>
 <option value="">选择月份</option>
 {Array.from({length:12},(_,i)=><option key={i} value={String(i+1).padStart(2,'0')}>{i+1} 月</option>)}
 </select>
 <button type="button" disabled={!year&&!month} onClick={()=>change(['',''])}>清空</button>
 </div>
 <div className="chips">{[nextJune,nextJune+1,nextJune+2].map(y=>
 <button key={y} type="button" aria-pressed={year===String(y)&&month==='06'} onClick={()=>change([String(y),'06'])}>{y} 年 6 月</button>)}</div>
 </fieldset>
}
function Profile({initial,done}){
 const first=initial===null
 const [data,setData]=useState(initial||{})
 const [[year,month],setGraduation]=useState(()=>initial?.graduation?.split('-')||['',''])
 const [saving,setSaving]=useState(false),[error,warn]=useState('')
 function bind(key){
   return {value:data[key]||'',onChange:e=>setData({...data,[key]:e.target.value})}
 }
 async function save(value){
   if(saving)return
   setSaving(true)
   try{
     const r=await fetch('/profile',{method:'POST',headers:localHeaders(),body:JSON.stringify(value)})
     if(!r.ok)throw Error()
     done(await r.json())
   }catch{warn('基本资料保存失败，请检查毕业年月和本地服务后重试。');setSaving(false)}
 }
 function close(){if(!saving)first?save({}):done()}
 return <Modal close={close}>
 <h2>{first?'先认识一下你':'基本资料'}</h2>
 <p>每项都可以留空。以后可以在页面顶部的「基本资料」里修改。</p>
 <form onSubmit={e=>{e.preventDefault();save({...data,graduation:year&&month?year+'-'+month:''})}}>
 <label>专业<input maxLength={100} placeholder="例如，数字媒体艺术" {...bind('major')}/></label>
 <label>学历<select aria-label="学历" {...bind('degree')}><option value="">暂不填写</option>
 {['专科','本科','硕士','博士','其他'].map(x=><option key={x}>{x}</option>)}</select></label>
 <Graduation year={year} month={month} change={setGraduation}/>
 <label>意向岗位<input maxLength={100} placeholder="例如，游戏策划实习" {...bind('goal')}/></label>
 <section className="rewrite">
 <label className="remember"><input type="checkbox" checked={!!data.share} onChange={e=>setData({...data,share:e.target.checked})}/>允许 AI 参考基本资料</label>
 <small>{data.share?'每次追问或润色时，以上资料会发给当时选择的模型服务。':'资料仅保存在本机，不会随经历发送给 AI。'}</small>
 </section>
 {error&&<small role="alert">{error}</small>}
 <div className="line"><button type="button" disabled={saving} onClick={close}>{first?'跳过':'取消'}</button>
 <button className="primary" disabled={saving}>{first?'保存并开始':'保存资料'}</button></div>
 </form></Modal>
}
function LinkRecord({rows,record,review,quick=false}){
 const matches=related(rows,record)
 if(!rows.length||quick&&!matches.length)return null
 return <section className="linkRecord">
 {matches.length>0&&<><b>可能是这段经历的新进展</b>
 {matches.slice(0,3).map(({row})=><button type="button" key={row.id} onClick={()=>review(row)}>
 <Plus size={17}/>补充到「{row.title}」<small>{row.date}</small></button>)}</>}
 {!quick&&<select aria-label="选择要补充的经历" value="" onChange={e=>review(rows.find(x=>x.id===Number(e.target.value)))}>
 <option value="" disabled>选择已有经历，合并后核对…</option>
 {rows.map(x=><option key={x.id} value={x.id}>{x.title} · {x.kind} · {x.date}</option>)}
 </select>}
 </section>
}

function History({id,version}){
 const [items,showItems]=useState(null)
 const [failed,mark]=useState(false)
 async function loadHistory(e){
   if(!e.currentTarget.open||items)return
   try{
     mark(false)
     const r=await fetch('/records/'+id+'/history')
     if(!r.ok)throw Error()
     showItems(await r.json())
   }catch{mark(true)}
 }
 if(!version||version<2)return null
 return <details className="history" onToggle={loadHistory}>
 <summary>历史版本 · {version-1} 次更新</summary>
 {failed?<small>读取失败，收起后可重试。</small>:!items?'正在读取…':items.map(x=>
 <details key={x.version}><summary>第 {x.version} 版 · {new Date(x.replacedAt).toLocaleString('zh-CN')} 前</summary>
 <b>{x.title} · {x.kind} · {x.date}</b><p>{x.body}</p>
 {[['个人贡献',x.mine],['团队成果',x.team],['技能',x.skills],['简历稿',x.polished]].map(([name,text])=>text&&<p key={name}><b>{name}</b>　{text}</p>)}
 </details>)}</details>
}

function App(){
 const [skill,filterSkill]=useState('')
 const [profile,setProfile]=useState(),[editingProfile,openProfile]=useState(false)
 useEffect(()=>{
   fetch('/profile').then(r=>{if(!r.ok)throw Error();return r.json()}).then(value=>{
     setProfile(value);openProfile(value===null)
   }).catch(()=>tell('基本资料读取失败，请刷新页面'))
 },[])
 const [rows,set]=useState([]),[page,go]=useState(0),[input,type]=useState(''),[draft,edit]=useState(null),[q,search]=useState(''),[filter,pick]=useState('全部'),[settings,show]=useState(false),[error,fail]=useState(''),[busy,wait]=useState(false),[selected,choose]=useState([]),[note,tell]=useState('')
 const [resume,openResume]=useState(false)
 const names=['成长首页','经历库','简历素材','岗位库','投递管理']
 async function load(){
  try{const r=await fetch('/records');if(!r.ok)throw Error();set((await r.json()).sort((a,b)=>(b.updatedAt||'').localeCompare(a.updatedAt||'')));fail('')}
  catch{fail('无法读取本地档案，请检查服务并刷新。')}
 }
 useEffect(()=>{load()},[])
 useEffect(()=>{const timer=setTimeout(()=>tell(''),2500);return ()=>clearTimeout(timer)},[note])
 const [entry,enter]=useState(null)
 function nav(i,route=null){enter(route);go(i);search('');pick('全部');filterSkill('')}
 const [topic,setTopic]=useState(''),[turns,setTurns]=useState([])
 const [sheet,setSheet]=useState(null)
 const [config,configure]=useState(defaults),[ai,setAI]=useState(null)
 useEffect(()=>{
   fetch('/config').then(r=>{if(!r.ok)throw Error();return r.json()})
     .then(saved=>configure({...defaults,...saved})).catch(()=>tell('本地配置读取失败'))
 },[])
 const [thinking,loading]=useState(false),[problem,warn]=useState('')
 const [stage,report]=useState(''),[task,labelTask]=useState('')
 const [changing,lock]=useState(false)
 async function update(patch){
   const value={...config,...patch}
   if(!config.revision){configure(value);return}
   lock(true)
   try{
     const r=await fetch('/config',{method:'POST',headers:localHeaders(),body:JSON.stringify(value)})
     if(!r.ok)throw Error()
     configure({...defaults,...await r.json()})
   }catch{tell('切换失败，已保留原设置')}
   finally{lock(false)}
 }
 const [usage,track]=useState({calls:0,tokens:0,reports:0})
 const controller=useRef(null)
 function cancel(){
   controller.current?.abort()
   controller.current=null
   loading(false);warn('')
 }
 async function ask(context,done){
   if(controller.current)return
   const request=new AbortController()
   controller.current=request;loading(true);warn('')
   labelTask(context.facts?'润色简历表达':context.finish?'生成经历草稿':'根据经历生成整页问题')
   report('正在连接本地服务')
   track(u=>({...u,calls:u.calls+1}))
   try{
     const r=await fetch('/ai',{method:'POST',headers:localHeaders(),signal:request.signal,body:JSON.stringify({...config,...context,shareProfile:!!profile?.share})})
     if(!r.ok)throw Error('本地服务不可用，请重启 A。')
     const result=await receive(r,value=>{if(controller.current===request)report(value)})
     if(result.error)throw Error(result.error)
     if(controller.current===request){
       const {tokens,...draft}=result
       if(Number.isInteger(tokens))track(u=>({...u,tokens:u.tokens+tokens,reports:u.reports+1}))
       if(context.survey){
         const items=draft.questions
         if(!Array.isArray(items)||items.length>6||items.some(q=>!q||typeof q.id!=='string'||
           typeof q.question!=='string'||!['single','multiple','text'].includes(q.type)||
           !Array.isArray(q.options)||q.options.some(v=>typeof v!=='string')||
           typeof q.dependsOn!=='string'||typeof q.when!=='string')){
           throw Error('问卷格式不兼容，请确认页面和本地服务已更新。')
         }
         if(items.length){done({questions:items});return}
       }
       if(!Array.isArray(draft.skills)||draft.skills.some(v=>typeof v!=='string')||
          ['title','mine','team','polished'].some(k=>typeof draft[k]!=='string')||!draft.polished.trim()){
         throw Error('未收到完整的经历草稿，请检查模型回复格式。')
       }
       done({...draft,skills:draft.skills.join('、')})
     }
   }catch(e){if(!request.signal.aborted)warn(e instanceof TypeError?'无法连接本地服务，请检查 A 是否正在运行。':e.message)}
   finally{if(controller.current===request){controller.current=null;loading(false)}}
 }
 function polish(){
   const {kind,title,body,mine,team,polished}=draft
   ask({kind,finish:true,facts:{title,body,mine,team},previous:polished},r=>{
     edit({...draft,polished:r.polished,skills:tags(draft.skills,r.skills).join('、')})
   })
 }
 const feedback=thinking?<Progress stage={stage} cancel={cancel} config={config} task={task}/>:problem&&<p role="alert">{problem} 内容已保留，可以重试。</p>
 const box=useRef(null)
 const filling=!!sheet&&!ai
 const responses=sheet?answeredTurns(sheet):[]
 const session=ai || (!sheet&&turns.length ? interview(topic,turns) : null)
 const question=session ? session.next?.question : topic ? prompts[topic][0] : ''
 useEffect(()=>{
   if(!page&&sheet){
     document.querySelector(filling?'.survey':'.composer')?.scrollIntoView({block:'start'})
   }else if(!page && (topic||session)) {
     box.current?.focus({preventScroll:true})
     document.querySelector('.composer')?.scrollIntoView({block:'nearest'})
   }
 },[topic,turns,page,filling])
 function start(){
   nav(0)
   requestAnimationFrame(()=>box.current?.focus())
 }
 function showRecord(kind,all,{title,mine,team,skills,polished}){
   setAI({record:{kind,title:title||all[0].answer.slice(0,32),mine,team,skills,polished,
     body:all.map(t=>t.answer).filter(Boolean).join('\n')}})
 }
 function preview(){
   if(thinking||changing)return
   const all=[...turns,...responses]
   if(!config.enabled){
     const {record}=interview(topic,all)
     showRecord(topic,all,{...record,skills:'',polished:''})
     return
   }
   const messages=all.map(({key,question,answer})=>({key,question,answer}))
   ask({kind:topic,turns:messages,finish:true},result=>showRecord(topic,all,result))
 }
 function send(skip=false,finish=false){
   if(thinking||changing)return
   const answer=skip?'':input.trim()
   if(!answer&&!skip&&!finish)return
   const kind=topic||classify(answer)
   const updated=finish&&!answer?turns:[...turns,{key:session?.next?.key||'body',question,answer}]
   function accept(){setTopic(kind);setTurns(updated);type('')}
   if(!config.enabled){setAI(null);accept();return}
   ask({kind,turns:updated,finish,survey:!finish},result=>{
     if(result.questions?.length)setSheet({questions:result.questions,answers:new Map()})
     else showRecord(kind,updated,result)
     accept()
   })
 }
 function reset(){
   if((turns.length||input)&&!confirm('结束这次记录？未保存的内容将被清空。'))return
   cancel();setSheet(null);setAI(null);setTurns([]);type('');setTopic('')
 }
 async function save(del=false){
   wait(true)
   try{
    if(del&&!await confirmRemoval(localHeaders,draft.id))return
    const r=await fetch('/records',{method:'POST',headers:localHeaders(),body:JSON.stringify({...draft,skills:tags(draft.skills).join('、'),delete:del})})
    if(r.status===409||r.status===404){
      await load()
      alert('这条经历已在其他页面修改或删除。请复制需要保留的内容，再关闭并重新核对。')
      return
    }
    if(!r.ok)throw Error()
    if(draft.fromChat){setSheet(null);setAI(null);setTurns([]);setTopic('');type('')}
    if(del)choose(selected.filter(id=>id!==draft.id))
    edit(null);nav(page);await load();tell(del?'已删除':draft.id?'已更新经历':'已保存到经历库')
   }catch{alert('保存失败，请检查本地服务和必填内容。')}
   finally{wait(false)}
 }
 const bySkill=new Map()
 for(const x of rows)for(const tag of tags(x.skills)){
   const key=tag.normalize('NFKC').toLowerCase()
   if(!bySkill.has(key))bySkill.set(key,{tag,ids:new Set()})
   bySkill.get(key).ids.add(x.id)
 }
 const shown=rows.filter(x=>(!skill||bySkill.get(skill)?.ids.has(x.id))&&(filter==='全部'||x.kind===filter)&&[x.body,x.title,x.mine,x.team,x.polished,x.skills].join(' ').toLowerCase().includes(q.trim().toLowerCase()))
 const incoming=session?.record||{body:input.trim(),kind:topic||classify(input)}
 function review(row){
   const supplement=session?incoming:interview(row.kind,[{key:'body',answer:incoming.body}]).record
   const next=row?combine({...blank(),...row},supplement):{...blank(),...incoming,fromChat:true}
   edit(next)
 }
 const summary=rows.filter(x=>selected.includes(x.id)&&(x.polished||x.mine)).map(x=>x.title+'\n• '+(x.polished||x.mine)).join('\n\n')
 const field=(key,label,req=false,multi=false)=>{
  const Tag=multi?'textarea':'input'
  return <label>{label}<Tag required={req} disabled={thinking||busy} maxLength={multi?Math.max(40000,draft[key].length):key==='skills'?1000:100} type={key==='date'?'date':'text'} value={draft[key]} onChange={e=>edit({...draft,[key]:e.target.value})}/></label>
 }
 return <><aside><div className="brand"><span>A</span>成长手记</div>
 <button className="fab" onClick={()=>start('')}><Plus/>记录经历</button>
 <nav>{[House,Layers,FileText,BriefcaseBusiness,CalendarDays].map((Icon,i)=><button key={i} className={page===i?'on':''} onClick={()=>nav(i)}><Icon/>{names[i]}</button>)}</nav>
 <button className="bottom" disabled={thinking||changing} onClick={()=>show(true)}><Settings/>设置</button></aside>
 <main><header><strong>{names[page]}</strong><div className="profileActions">
 <button disabled={thinking||profile===undefined} onClick={()=>openProfile(true)}><GraduationCap size={18}/>基本资料</button>
 <button disabled={thinking||changing} onClick={()=>show(true)}><HardDrive size={18}/>本地存储</button></div></header>
 <article>{error&&<p role="alert">{error}</p>}
 {page===0&&<>
 {filling?<Survey sheet={sheet} setSheet={value=>{warn('');setSheet(value)}} topic={topic}
   description={turns.map(t=>t.answer).filter(Boolean).join('\n')} enabled={config.enabled}
   controls={<Controls config={config} update={update} open={()=>show(true)}/>} feedback={feedback}
   thinking={thinking} changing={changing} finish={preview} reset={reset}/>:<>
 {!sheet&&<>
 <Home headers={localHeaders} count={rows.length} nav={nav} record={start} resume={openResume} refresh={resume}/>
 <h2 className="recordTitle">记录成长</h2>
 </>}
 <section className="composer">
 {session&&<div className="line"><b>{topic}记录</b><button onClick={reset}>结束记录<X size={16}/></button></div>}
 {turns.map((t,i)=><div className="turn" key={i}>{t.question&&<p>{t.question}</p>}<div>{t.answer||'已跳过'}</div></div>)}
 {sheet&&<><details className="survey-summary"><summary>查看本次回答</summary>
   {responses.map(t=><p key={t.question}>{t.question}<br/>{t.answer}</p>)}
   {!responses.length&&<p>本次仅使用原始描述。</p>}</details>
   <button onClick={()=>{warn('');setAI(null)}}><PenLine size={16}/>返回修改回答</button></>}
 <div aria-live="polite">{question&&<div className="question"><Flower size={20}/>{question}</div>}</div>
 {!draft&&feedback}
 {session&&!session.next?<>{ai&&<div className="rewrite">
 {sheet&&<>{ai.record.mine&&<div>个人分工 · {ai.record.mine}</div>}{ai.record.team&&<div>团队成果 · {ai.record.team}</div>}</>}
 {ai.record.polished&&<><b>简历表达建议</b><p>{ai.record.polished}</p><small>{ai.record.skills}</small>
 {sheet&&<button onClick={async()=>{try{await navigator.clipboard.writeText(ai.record.polished);tell('已复制草稿')}catch{tell('请选中文字手动复制')}}}><Copy size={16}/>复制草稿</button>}</>}</div>}
 <LinkRecord rows={rows} record={incoming} review={review}/>
 <div className="line"><p>{rows.length?'也可以单独保存为新经历。':'已经整理好了，确认后才会保存。'}</p><button className="primary" onClick={()=>review()}>{rows.length?'核对新经历':'核对经历'}<ArrowRight size={18}/></button></div></>:!thinking&&<>
 {session&&config.enabled&&<button onClick={()=>send(false,true)}>直接生成润色稿</button>}
 {!session&&config.enabled&&<small>发送后，AI 会一次生成需要补充的问题。信息完整时直接生成草稿。</small>}
 <textarea ref={box} maxLength={4000} aria-label={session?'回答问题':'经历描述'} placeholder={question?'写下你的回答，Shift + 回车换行…':'最近做了什么？聊聊你的课程、项目或实习…'} value={input} onChange={e=>type(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing&&e.keyCode!==229){e.preventDefault();if(!e.repeat)send()}}}/>
 {!session&&input.trim()&&<LinkRecord quick rows={rows} record={incoming} review={review}/>}
 <div className="line actions">{session?<button disabled={!!input.trim()} onClick={()=>send(true)}>跳过这个问题</button>:<div className="chips">{kinds.map((k,i)=>{const Icon=icons[i];return <button key={k} aria-pressed={topic===k} onClick={()=>setTopic(topic===k?'':k)}><Icon size={17}/>{k}</button>})}</div>}
 <fieldset className="modelbar" disabled={changing}><Controls config={config} update={update} open={()=>show(true)}/>
 <button className="send" aria-label="发送" disabled={!input.trim()} onClick={()=>send()}><ArrowUp/></button></fieldset></div></>}</section>
 </>}
 {config.enabled&&<div className="meter"><small>本页已请求 {usage.calls} 次{usage.reports>0&&'（其中 '+usage.reports+' 次报告共 '+usage.tokens+' tokens）'}</small></div>}</>}
 {page===4?<Applications entry={entry} ai={{config,Progress,receive}} Modal={Modal} headers={localHeaders} jobs={()=>nav(3)} review={body=>edit({...blank(),body})}/>:page===3?<Jobs create={entry?.create} Modal={Modal} headers={localHeaders} tell={tell} ai={{config,headers:localHeaders,receive,Progress,graduation:profile?.graduation,openResume}}/>:!(page===0&&filling)&&<>
 <div className="line heading"><h2>{page===0?(rows.length?'最近记录':'示例经历'):page===1?'全部经历 · '+rows.length:'选择个人贡献'}</h2>
 {!page&&rows.length>0?<button onClick={()=>nav(1)}>查看全部<ArrowRight size={17}/></button>:!page?<small>点击示例，试着改写</small>:<button onClick={()=>start('')}><Plus size={18}/>新增经历</button>}</div>
 {page===1&&<div className="line filter"><Search/><input placeholder="搜索经历或关键词" value={q} onChange={e=>search(e.target.value)}/><select aria-label="筛选类别" value={filter} onChange={e=>pick(e.target.value)}>{['全部',...kinds].map(k=><option key={k}>{k}</option>)}</select></div>}
 {page===1&&bySkill.size>0&&<div className="chips skillList"><button aria-pressed={!skill} onClick={()=>filterSkill('')}>全部技能</button>
 {[...bySkill].map(([key,{tag,ids}])=><button key={key} aria-pressed={skill===key} onClick={()=>filterSkill(skill===key?'':key)}>{tag} · {ids.size}</button>)}</div>}
 {page===2&&<><button className="primary" onClick={()=>openResume(null)}><FileText size={18}/>制作岗位简历</button>
 <p>优先使用确认过的润色稿，没有润色稿时使用个人贡献。</p></>}
 <section className="list">
 {(page?shown:rows.length?rows.slice(0,4):examples).map((x,i)=>{
 const n=kinds.indexOf(x.kind),Icon=icons[n]||FolderKanban
 return <div className="row" key={x.id||i}>
 {page===2&&<input type="checkbox" disabled={!x.mine&&!x.polished} aria-label={'选择'+x.title} checked={selected.includes(x.id)&&!!(x.mine||x.polished)} onChange={e=>choose(e.target.checked?[...selected,x.id]:selected.filter(id=>id!==x.id))}/>}
 <button className="item" disabled={thinking} onClick={()=>edit({...blank(),...x})}><span className={'icon k'+n}><Icon/></span><div className="desc"><b>{x.title}</b><small>{page===2?x.polished||x.mine||'待补充个人贡献':x.body}</small></div><span className="tag">{x.kind}</span>{x.id&&<small>{x.date}</small>}{page===2?<PenLine size={18}/>:<ChevronRight size={20}/>}</button></div>})}
 {!!page&&!shown.length&&<p>{rows.length?'没有匹配的经历，换个关键词试试。':'还没有记录，点击「新增经历」开始。'}</p>}</section>
 {page===2&&summary&&<section className="summary"><pre>{summary}</pre><button className="primary" onClick={async()=>{try{await navigator.clipboard.writeText(summary);tell('已复制')}catch{tell('请选中文字手动复制')}}}><Copy/>复制素材</button></section>}
 </>}
 </article></main>
 {resume!==false&&<Resume initial={resume} close={()=>openResume(false)} ai={{config,headers:localHeaders,receive,Progress}} Modal={Modal}/>}
 {draft&&<Modal close={()=>{if(!busy){cancel();edit(null)}}}><h2>{draft.id?(draft.fromChat?'核对更新':'编辑经历'):'确认经历'}</h2><form onSubmit={e=>{e.preventDefault();if(!thinking&&!busy)save()}}>
 {draft.id&&draft.fromChat&&<section className="rewrite"><b>本次补充 · {draft.title}</b><p>{incoming.body}</p><small>下方是合并稿，保留原日期。请核对个人贡献和简历稿。{config.enabled?'点击 AI 润色会把合并后的经历发给所选模型。':''}</small></section>}
 {draft.id&&<History id={draft.id} version={draft.version}/>}
 <fieldset disabled={thinking}>
 {field('body','经历描述',true,true)}{field('title','标题',true)}
 <div className="pair"><label>类别<select value={draft.kind} onChange={e=>edit({...draft,kind:e.target.value})}>{kinds.map(k=><option key={k}>{k}</option>)}</select></label>{field('date','日期',true)}</div>
 {field('mine','我具体做了什么？（选填）',false,true)}
 {field('team','团队成果（选填）',false,true)}
 </fieldset>
 {feedback}
 <section className="rewrite">
 {field('skills','技能标签')}
 <small>用顿号或逗号分隔。{suggestions(draft).length>0?'从描述中识别到以下词语，点选你掌握的技能。':''}</small>
 <div className="chips">{suggestions(draft).map(tag=><button disabled={thinking||busy} key={tag} type="button" onClick={()=>edit({...draft,skills:tags(draft.skills,tag).join('、')})}>+ {tag}</button>)}</div>
 {(config.enabled||draft.polished)&&<>
 {field('polished','简历润色稿',false,true)}
 <small>请核对数字和个人分工，保存后将优先使用此稿。</small>
 {config.enabled&&<button type="button" disabled={thinking||busy} onClick={polish}><Flower/>{draft.polished?'重新生成':'AI 润色'}</button>}</>}</section>
 <div className="line">{draft.id&&!draft.fromChat?<button type="button" disabled={busy||thinking} onClick={()=>save(true)}><Trash2 size={18}/>删除</button>:<small>保存前请核对内容</small>}<button className="primary" disabled={busy||thinking||!draft.title.trim()||!draft.body.trim()}><Check/>{draft.id&&draft.fromChat?'确认更新':'保存经历'}</button></div></form></Modal>}
 {editingProfile&&<Profile initial={profile} done={value=>{
   if(value!==undefined)setProfile(value)
   openProfile(false)
 }}/>}
 {settings&&<Modal close={()=>show(false)}><Config config={config} share={profile?.share} turnCount={turns.length} count={rows.length} exportRows={()=>download(rows)} apply={value=>{cancel();configure(value);show(false);tell(value.enabled?'AI 已启用，发送时连接':'已切换为本地模式')}}/></Modal>}
 {note&&<div role="status">{note}</div>}</>
}
createRoot(document.getElementById('root')).render(<Library/>)
