const tools = ['Godot','GDScript','Unity','Unreal Engine','Blender','Figma','Photoshop','Illustrator',
  'Python','Java','JavaScript','TypeScript','C++','C#','React','Vue','Git','SQL','MySQL','Excel',
  'PowerPoint','SPSS','MATLAB','AutoCAD','剪映','数据分析','用户访谈','问卷设计','视频剪辑','公众号排版']
const normalize = value => value.normalize('NFKC').trim().toLowerCase()

export function tags(...values){
  const unique = new Map()
  for(const value of values){
    for(const raw of (value||'').split(/[、,，;；\n]/)){
      const label=raw.trim(),key=normalize(label)
      if(key&&!unique.has(key))unique.set(key,label)
    }
  }
  return [...unique.values()]
}

export function suggestions(record){
  const text=normalize([record.body,record.mine].join('\n'))
  const existing=tags(record.skills).map(normalize)
  const words=text.match(/[a-z][a-z0-9+#]*/g)||[]
  return tools.filter(tool=>{
    const key=normalize(tool)
    return !existing.includes(key)&&(/^[a-z0-9+#]+$/.test(key)?words.includes(key):text.includes(key))
  })
}

function names(text){
  const marked=[...text.matchAll(/[《「“]([^》」”\n]{2,40})[》」”]/g)].map(m=>m[1])
  const latin=(text.match(/[a-z][a-z0-9_-]{3,}/g)||[]).filter(w=>!tools.some(t=>normalize(t)===w))
  return new Set([...marked,...latin])
}

export function related(rows,record){
  const text=normalize([record.title,record.body].join('\n'))
  const keys=names(text)
  return rows.flatMap(row=>{
    const title=normalize(row.title)
    const named=title.length>=2&&text.includes(title)&&!['项目','比赛','活动','课程','实习','参加比赛'].includes(title)&&!tools.some(t=>normalize(t)===title)
    const overlap=[...names(normalize(row.title+'\n'+row.body))].find(k=>keys.has(k))
    return named||overlap?[{row,reason:named?row.title:overlap,score:named?2:1}]:[]
  }).sort((a,b)=>b.score-a.score)
}

function append(oldValue,newValue){
  if(!newValue||oldValue?.includes(newValue))return oldValue||''
  return [oldValue,newValue].filter(Boolean).join('\n')
}

export function combine(existing,incoming){
  return {...existing,fromChat:true,
    body:append(existing.body,incoming.body),
    mine:append(existing.mine,incoming.mine),
    team:append(existing.team,incoming.team),
    polished:existing.polished||incoming.polished?append(existing.polished||existing.mine,incoming.polished||incoming.mine):'',
    skills:tags(existing.skills,incoming.skills).join('、')}
}
