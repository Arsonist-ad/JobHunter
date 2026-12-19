export const prompts = {
  课程: ['最近学了哪门课？', '这门课里，你完成了什么作业或实践？', '有什么成绩、反馈或学会的新技能？'],
  项目: ['你做了什么项目？想解决什么问题？', '你具体负责哪个部分，用了什么方法？', '项目最后交付了什么，有人试用过吗？'],
  实习: ['你在哪个团队实习，担任什么岗位？', '实习期间，你独立负责过哪项任务？', '这项工作带来了什么变化或反馈？'],
  比赛: ['你参加了什么比赛？', '比赛中你负责哪一部分？', '比赛结果怎么样，有获奖或作品吗？'],
  活动: ['你参加或组织了什么活动？', '你在活动中承担了什么职责？', '有多少人参与，或者收到了什么反馈？']
}

export function classify(text) {
  if (/比赛|竞赛|获奖|大赛|数模|挑战杯/.test(text)) return '比赛'
  if (/实习/.test(text)) return '实习'
  if (/课程|成绩|作业|考了|学分|这门课/.test(text)) return '课程'
  if (/社团|活动|志愿|义卖/.test(text)) return '活动'
  return '项目'
}

const selfStart = /^由?(我本人|本人|我|个人)(主要|具体|独立|亲自|还|也)?(负责|承担|参与|担任|完成|设计|开发|制作|组织|编写|整理|做了)(?=.)/
const assignment = /负责|承担|担任|主导|接手|交给|由[^由]+(?:负责|承担|完成|处理|执行|做)/

// 先按分工切分。“排版、校对”仍是一项回答，“排版、小王负责采访”要分开核对。
function splitAssignments(clause) {
  const parts = clause.split(/(、|但是?|而|[（(])/)
  const groups = [parts[0]]
  for (let i=1; i<parts.length; i+=2) {
    const next = parts[i+1]
    if (assignment.test(next)) groups.push(next)
    else groups[groups.length-1] += parts[i]+next
  }
  return groups.map(s=>s.trim())
}

function personalWork(s) {
  const start = s.match(selfStart)?.[0].length ?? 0
  const next = s.slice(start).search(assignment)
  if (next<0) return s
  // 同一段还有分工时，只采纳空格隔开的本人部分。边界不清就留在原文中。
  const before = s.slice(0,start+next).trimEnd()
  const boundary = before.search(/\s/)
  return boundary<0 ? '' : before.slice(0,boundary)
}

export function interview(kind, turns) {
  const first = turns[0].answer
  const text = turns.map(t => t.answer).filter(Boolean).join('\n')
  // 英文逗号在数字之间时保留，例如 1,200。
  const split = s => s.split(/[，。！？；;\r\n]|(?<!\d),|,(?!\d)/).map(v=>v.trim()).filter(Boolean)
  const clauses = split(text)
  const teamPart = s => /我们|团队|全组|小组|队友/.test(s)
  const otherPart = s => /(?:^|由|而|是)(?:其[他余](?:人|成员|同学|同事)|别人|他人|同伴|同事|同学|[他她]们?负责)/.test(s)
  const withTool = /^(我本人|本人|我|个人)使?用.+(分析|整理|设计|开发|实现|制作|搭建|编写)了/
  const action = s => (
    /^(我本人|本人|我|个人)?(主要|独立|负责|参与开发|设计了|开发了|完成了|组织了|制作了|担任|用.+做了)/.test(s)
    || withTool.test(s)
  )
  const mine = turns.filter(t=>t.key!=='ai').flatMap(t=>split(t.answer)).find(s=>!teamPart(s) && action(s))
  // 题干只为勾选项提供归属。自由文本逐句确认主语和行动，其他内容保留在原文。
  const selfAction = s => withTool.test(s) || selfStart.test(s)
  const confirmed = s => !teamPart(s) && !otherPart(s) &&
    !/不确定|待确认|不清楚|无法确认|没有参与|未参与|不负责|不涉及/.test(s)
  const surveyWork = turns.filter(t=>t.key==='ai').flatMap(({question,answer,picks=[],note=answer})=>{
    const role = /你(?!们)|本人|个人/.test(question)
      && /负责|分工|职责|承担|参与|做了|做过|完成了|贡献|担任/.test(question)
      && !/进展|进度|反馈|效果|结果|获奖/.test(question)
    const selected = picks.filter(s=>confirmed(s) && (role || selfAction(s)))
    const written = split(note).flatMap(splitAssignments).map(personalWork)
      .filter(s=>confirmed(s) && selfAction(s))
    return [selected.join('、'),...written]
  })
  const answered = key => turns.find(t=>t.key===key)
  const result = /获奖|拿了|等奖|省[一二三]|国[一二三]|交付|上线|发布了|入围|完成了|反馈|考了|\d+\s*(分|人|名|%|％)|还没出|未获奖/.test(text)
  const questions = prompts[kind]
  let next = null
  if (!answered('mine') && !mine) next = {key:'mine', question:questions[1]}
  else if (!answered('result') && !result) next = {key:'result', question:questions[2]}
  else if (!answered('detail') && turns.length===1)
    next = {key:'detail',question:'还有什么想保留的细节？比如作品链接、使用的工具或具体数据。'}
  const contribution = answered('mine')?.answer
  const original = contribution && !teamPart(contribution) ? contribution : mine
  const title = first.split(/[，。！；\n]/)[0].trim().slice(0,32) || kind
  return {next, record:{
    title,kind,body:text,
    mine:[...new Set([original,...surveyWork].filter(Boolean))].join('；'),
    team:clauses.filter(s=>teamPart(s)&&!/我负责|我主要/.test(s)).join('；')
  }}
}
