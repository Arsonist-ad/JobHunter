export const labels={required:'硬性条件',duties:'岗位职责',preferred:'加分项'}
export const states={supported:'有证据支持',unknown:'待确认',gap:'明确有差距',optional:'暂不具备'}
export const facts={
 days:['每周最多到岗','天',0,7],
 months:['最长连续实习','个月',0,12],
 year:['毕业届别','届',2000,2099]
}

export function evaluate(req,state,selected){
 const answer=state.answers[req.key]
 if(req.ambiguous)return {status:'unknown',reason:'岗位里有多个不同的门槛，请先回到岗位库核对原文。'}
 if(req.rule){
   const [key,target]=req.rule, value=state.facts[key]
   const [name,unit]=facts[key]
   if(value==null)return {status:'unknown',reason:'还没有确认'+name+'，可在对照资料中填写。'}
   const equal=key==='year',ok=equal?value===target:value>=target
   const note=ok?'符合这项要求。':equal?'与要求的届别不同。':'比要求少 '+(target-value)+' '+unit+'。'
   return {status:ok?'supported':'gap',reason:'本人确认'+name+' '+value+' '+unit+'，'+note}
 }
 if(answer?.choice==='link'){
   const record=selected.find(r=>r.id===answer.rid&&r.version===answer.version)
   if(record)return {status:'supported',reason:'已确认个人贡献可支持这项要求。',record}
   return {status:'unknown',reason:'原证据已变更、删除或取消选择，请重新核对。'}
 }
 if(answer?.choice==='yes')return {status:'supported',reason:'本人确认符合。未关联经历，不自动写入简历。'}
 if(answer?.choice==='no')return {status:req.field==='required'?'gap':'optional',reason:'本人确认暂不具备。'}
 return {status:'unknown',reason:answer?.choice==='skip'?'已跳过，仍待确认。':'请选择能证明此项的个人经历，或直接确认。'}
}

export function overview(items){
 const hard=items.filter(i=>i.field==='required')
 if(!hard.length)return '没有已整理的硬性条件'
 if(hard.some(i=>i.status==='gap'))return '有硬性条件不符，建议先核实'
 if(hard.some(i=>i.status==='unknown'))return '还有硬性条件需要确认'
 return '已满足列出的硬性条件'
}
