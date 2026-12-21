// Offline state tests. Run with Node 20+.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const html=fs.readFileSync(__dirname+'/../avatar/teachback.html','utf8')
class E{
 constructor(tag){this.remove=()=>{};this.style={};this.tag=tag;this.value='';this.textContent='';this.children=[];this.isConnected=true}
 append(el){this.children.push(el)}
 replaceChildren(){this.children=[]}
 focus(){}
 click(){if(this.tag==='a')downloadName=this.download;this.onclick?.()}
 setAttribute(k,v){this[k]=v}
 all(){return [this,...this.children.flatMap(e=>e.all())]}
}
let roots={},downloadName,blob,time=new Date(2026,11,31,23,58)
const ctx=vm.createContext({crypto:require('node:crypto').webcrypto,document:{body:new E("body"),querySelector:s=>roots[s]??=new E(s),createElement:t=>new E(t)},Date:class extends Date{constructor(...a){super(...(a.length?a:[time]))}},URL:{createObjectURL:b=>{blob=b;return 'blob:fixture'}},Blob,setTimeout(){},confirm:()=>true})
const run=s=>vm.runInContext(s,ctx)
const script=html.split('<script>')[1].split('</script>')[0]
for(const origin of ['http://localhost:7789','https://example.org','http://localhost:7788.example.org','null','http://localhost:7788']){
 const window={}
 window.top=origin==='http://localhost:7788'?{}:window
 const body={}
 assert.throws(()=>vm.runInNewContext(script,{location:{origin},window,document:{body}}),/Local Stanley only/)
 assert.match(body.textContent,/on your computer/)
}
ctx.location={origin:'http://127.0.0.1:7788'}
ctx.window={}
ctx.window.top=ctx.window
run(script)
const all=()=>roots['#page'].all(),contents=()=>all().map(e=>e.textContent).join('\n'),click=i=>roots.nav.children[i].click()
const enter=(...v)=>all().filter(e=>e.tag==='textarea').forEach((e,i)=>e.value=v[i])
async function load(data){
 const input=all().find(e=>e.tag==='input')
 input.files=[{size:data.length,text:async()=>data}];await input.onchange()
}
async function main(){
 const caution='The study did not establish causation'
 const observed='Sales rose 12% after the campaign. '+caution+'.'
 const causalClaim='The campaign caused sales to rise 12%.'
 assert(!ctx.probe('Ads caused sales to rise.','The cause is unknown?').includes('The passage says'))
 assert(ctx.probe('Ads caused sales to rise.','Correlation does not imply causation.').includes('"Correlation does not imply causation"'))
 const causalPrompt=ctx.probe(causalClaim,observed)
 assert(causalPrompt.includes('"'+caution+'"'),causalPrompt)
 assert.equal(causalPrompt.split('?').length,2)
 for(const careful of ['Ads may have caused sales to rise.', 'The campaign did not cause the increase.',
  'The cause is unknown.', 'We cannot say the campaign caused this.', 'Sales rose after the campaign.']){
  assert(!ctx.probe(careful,observed).includes(caution),careful)
 }
 assert(ctx.probe('The campaign caused an 18% rise.',observed).includes('baseline'))
 const trend='Revenue fell by 12.0% while costs rose 5%.'
 const reversed='Revenue grew 12 percent and costs dropped 5%.'
 const prompt=ctx.probe(reversed,trend)
 assert(prompt.includes('Revenue fell by 12.0%')&&prompt.includes('direction'),prompt)
 assert.equal(prompt.split('?').length,2)
 for(const up of ['rose','grew','increased']){
  for(const down of ['fell','declined','dropped','decreased']){
   const higher='Orders '+up+' 0.5%'
   const lower='Orders '+down+' by .50 percent'
   for(const [claim,source] of [[higher,lower],[lower,higher]]){
    const result=ctx.probe(claim,source)
    assert(result.includes(source)&&result.includes('direction'),result)
   }
  }
 }
 for(const [claim,source] of [
  ['Costs grew 5%',trend],
  ['Revenue declined 12%',trend],
  ['Revenue grew 12%',trend+' Revenue rose 12%.'],
  ['Revenue grew 12%','Revenue did not fall 12%.'],
  ['Revenue grew 12%','Revenue fell to 12%.'],
  ['Revenue grew 0%','Revenue fell 0%.'],
  ['Revenue grew -12%','Revenue fell -12%.']
 ])assert(!ctx.probe(claim,source).includes('direction'),source)
 enter(trend,'Quarterly changes');click(0);enter(reversed);click(0)
 assert(contents().includes(prompt))
 assert.deepEqual(all().filter(e=>e.tag==='blockquote').map(e=>e.textContent),[reversed,trend])
 ctx.start()
 const report='Revenue rose by 12.0% and costs rose 5%.'
 const swapped='Costs increased 12% and revenue grew 5%.'
 const check=ctx.probe(swapped,report)
 assert(check.includes('costs rose 5%')&&check.includes('12%'),check)
 assert.equal(check.split('?').length,2)
 assert(ctx.probe('Revenue grew 5 percent.',report).includes('Revenue rose by 12.0%'))
 assert(ctx.probe('Costs increased 5% and revenue grew 12%.',report).includes('beyond'))
 assert(ctx.probe('Revenue grew 9%.',report).includes('baseline'))
 assert(ctx.probe('Sales grew 5%.',report).includes('beyond'))
 assert(ctx.probe('Revenue grew 5%.','Revenue rose 12%. Revenue rose 7%. Costs rose 5%.').includes('beyond'))
 assert(ctx.probe('Revenue grew 5%.','Net revenue rose 12%. Costs rose 5%.').includes('beyond'))
 assert(ctx.probe('Revenue grew 5%.','Revenue rose 12% to 15%. Costs rose 5%.').includes('beyond'))
 assert(ctx.probe('Revenue grew 5%.','Revenue rose 12%. Net revenue rose 5%. Costs rose 5%.').includes('beyond'))
 assert(ctx.probe('Sales grew .5%.','Sales rose 1%. Orders rose 0.5%.').includes('Sales rose 1%'))
 enter(report,'Quarterly results');click(0);enter(swapped);click(0)
 assert(contents().includes(check))
 assert.deepEqual(all().filter(e=>e.tag==='blockquote').map(e=>e.textContent),[swapped,report])
 ctx.start()
 // A missing numeric match is a prompt for evidence, not an accuracy grade.
 for(const [claim,source,shown] of [
  ['Growth was -20%','Growth was 20%','-20%'],
  ['Up 2%','Up 2 percentage points','2%'],
  ['Growth was 20%','Growth was −20%','20%'],
  ['Sold 200 units','Sales totaled 1,200 units','200'],
  ['Growth was 5%','Growth reached .5%','5%'],
  ['The rate was 20','The rate was 20 %','20'],
  ['Sales rose by 9007199254740993','Sales rose by 9007199254740992','9007199254740993']
 ]){
  const question=ctx.probe(claim,source)
  assert(question.includes('baseline')&&question.includes('"'+shown+'"'),question)
  assert.equal(question.split('?').length,2)
 }
 for(const [claim,source] of [
  ['Sold 1200','Sold 1,200.00 units'],
  ['Rate: −0.50 %','Reported -.5%'],
  ['Growth was 20%','Growth was +20.0 percent'],
  ['Costs were 5','Costs were 3-5'],
  ['2025','Period 2024-2025'],
  ['Rate: 0.5%','Rate: .50 %']
 ])assert(ctx.probe(claim,source).includes('beyond'),claim)
 const passage=run('sample')
 const restated='Sales increased, but two things changed at once.'
 const repeated='“'+passage.toUpperCase().replaceAll(' ','\n ')+'”'
 const cue='in your own words'
 assert(ctx.probe(passage,passage).includes(cue))
 assert(ctx.probe(repeated,passage).includes(cue))
 assert(!ctx.probe(restated,passage).includes(cue))
 assert(ctx.probe(passage.replace('20%','12%'),passage).includes('baseline'))
 assert(!ctx.probe('Growth was -20% in this quarter.','Growth was 20% in this quarter.').includes(cue))
 click(1);click(0);enter(repeated);click(0)
 assert.equal(contents().split(cue).length,2)
 assert.deepEqual(all().filter(e=>e.tag==='blockquote').map(e=>e.textContent),[repeated,passage])
 const revisit='Which change mattered most?'
 enter(restated,revisit);click(0);click(0)
 const copy=JSON.parse(await blob.text())
 assert.equal(copy.first,repeated)
 assert.equal(copy.revision,restated)
 assert.equal(copy.question,revisit)
 ctx.start()
 click(0);assert(roots['#err'].textContent)
 all().filter(e=>e.tag==='textarea')[1].value='June sales'
 click(1);click(0);assert(!contents().includes('advertising'))
 enter('The price cut caused sales to rise by 20%.');click(0)
 assert(contents().includes('possible explanations'));assert.equal(all().filter(e=>e.tag==='blockquote')[1].textContent,run('sample'))
 assert(ctx.probe('Sales reached 3 billion','Sales reached 3 million').includes('"3 billion"'))
 for(const [claim,source] of [
  ['3 million','3,000,000'],['0.003 BILLION','3 million'],['.5 trillion','500 billion'],
  ['-2.45 thousand','-2450'],['0 million','0'],['0.0000001 million','0.1'],
  ['9007199254740993 million','9,007,199,254,740,993,000,000']
 ])assert.equal(ctx.figureQuestion(claim,source),undefined)
 assert(ctx.figureQuestion('3 million','3%'))
 assert(ctx.figureQuestion('3 million','3 millionths'))
 assert(ctx.figureQuestion('9007199254740993 million','9007199254740992 million'))
 for(const [a,s,key] of [['Sales rose 18%','20%','baseline'],['Sales always rise','rise','broad claim'],['rise','20%','figure'],['rise','rise','beyond']])assert(ctx.probe(a,s).includes(key))
 enter('The advertising campaign may have contributed.','What else might explain the increase?');click(0);click(0)
 const raw=await blob.text(),d=JSON.parse(raw)
 assert.equal(d.format,'stanley-l01-v3')
 const cueFor=item=>'Revised: '+new Date(item.started).toLocaleString('en-US',{
  month:'short',day:'numeric',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',
  hourCycle:'h23',timeZoneName:'short'})
 assert(contents().includes(cueFor(d)))
 const nextReview=()=>contents().split('Next review: ')[1]?.split('\n')[0]
 const formatted=date=>date.toLocaleString('en-US',{month:'short',day:'numeric',year:'numeric',
  hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZoneName:'short'})
 assert.equal(nextReview(),formatted(new Date(2027,0,1,23,58)))
 assert.equal(ctx.reviewDue('2027-03-14T06:59:59.999Z'),Date.parse('2027-03-15T06:59:59.999Z'))
 assert.equal(ctx.reviewDue(null),null)
 assert.equal(d.date,'2026-12-31');assert.equal(d.revision,'The advertising campaign may have contributed.')
 click(1);assert.equal(roots.h1.textContent,'Same-day practice')
 // A tab left on the revision screen still displays the answer a day later.
 time=new Date(2027,0,1,23,58)
 ctx.review();click(1)
 enter('I just read the passage.');click(0)
 assert(contents().includes('24-hour attempts without hints: 0'))
 assert(contents().includes('24-hour attempts with hints: 1'))
 click(0)
 const visible=ctx.restore(JSON.parse(await blob.text()))
 assert.equal(visible.attempts[0].hint,true)
 time=new Date(2027,0,1,0,3);run('start()')
 for(const bad of ['{','{}',JSON.stringify({...d,date:'2026-02-30'}),JSON.stringify({...d,date:'2028-01-01'}),JSON.stringify({...d,question:[]})]){
  await load(bad);assert(roots['#err'].textContent.includes('Could not read'))
 }
 const v2={...d,format:'stanley-l01-v2'};delete v2.title
 assert.equal(ctx.restore(v2).title,'')
 assert.equal(d.title,'June sales')
 await load(raw);assert(!contents().includes('June sales'));assert.equal(roots.h1.textContent,'Recall on a later day')
 assert(!contents().includes('advertising')&&!contents().includes('20%'));assert(!contents().includes(d.question));assert(contents().includes("0 h 5 min"))
 click(0);assert(!contents().includes('advertising'))
 enter('The advertising campaign may have helped');click(0);assert(contents().includes(d.first)&&contents().includes(d.revision))
 assert(contents().includes('Since last attempt: 0 h 5 min'))
 assert(contents().includes('24-hour attempts without hints: 0'))
 const mark=(label)=>all().find(e=>e['aria-label']===label).click()
 mark('Accurate conclusion Yes');mark('Specific evidence No');mark('Limits explained No');mark('Limits explained Unrated')
 assert(contents().includes('Accurate conclusion Yes · Specific evidence No · Limits explained Unrated'))
 click(0);const saved=JSON.parse(await blob.text());assert.equal(saved.attempts[0].date,'2027-01-01')
 assert.equal(saved.attempts[0].answer,'The advertising campaign may have helped')
 assert.equal(saved.attempts[0].hint,false)
 assert.deepEqual(saved.attempts[0].marks,[true,false,null])
 const v2entry={...saved.attempts[0]};delete v2entry.marks;delete v2entry.openedAt
 assert.deepEqual(JSON.parse(JSON.stringify(ctx.restore({...v2,attempts:[v2entry]}))).attempts,[v2entry])
 assert.equal(ctx.intervalLabel(v2entry,d.started),'Time since last attempt unknown')
 assert.throws(()=>ctx.restore({...saved,title:'x'.repeat(61)}))
 for(const invalid of [{marks:[false]}, {marks:[true,'true',null]}, {marks:null}, {openedAt:'invalid'}, {openedAt:'2026-01-01T00:00:00.000Z'}]){
  assert.throws(()=>ctx.restore({...saved,attempts:[{...saved.attempts[0],...invalid}]}))
 }
 time=new Date(2027,0,2,1,2)
 ctx.start();await load(JSON.stringify(saved))
 assert(!contents().includes(saved.attempts[0].answer))
 assert(!contents().includes('Specific evidence No'))
 assert(contents().includes('25 h 4 min'))
 click(1);click(1);assert.equal(contents().split(d.question).length,2)
 time=new Date(2027,0,2,1,9)
 enter('We still need a control group');click(0);assert(contents().includes(saved.attempts[0].answer))
 assert(contents().includes('Since last attempt: 24 h 59 min'))
 assert(contents().includes('Specific evidence No'))
 click(0);const second=JSON.parse(await blob.text())
 assert.equal(second.attempts.length,2);assert.deepEqual(second.attempts[0],saved.attempts[0])
 assert.equal(second.attempts[1].hint,true)
 assert(contents().includes('24-hour attempts without hints: 0'))
 // Opening early and submitting late must not qualify. The assisted attempt resets the clock.
 time=new Date(2027,0,3,1,8,59,999)
 ctx.start();await load(JSON.stringify(second))
 assert(!contents().includes('24-hour attempts'))
 assert(contents().includes('Practice only'))
 assert.equal(nextReview(),formatted(new Date(2027,0,3,1,9)))
 time=new Date(2027,0,3,1,10)
 enter('Early start');click(0)
 assert(contents().includes('24-hour attempts without hints: 0'))
 time=new Date(2027,0,3,1,9)
 ctx.start();await load(JSON.stringify(second))
 assert(contents().includes('Ready for a 24-hour review'))
 enter('Exact boundary');click(0)
 assert(contents().includes('24-hour attempts without hints: 1'))
 assert(contents().includes('Specific evidence: 0 yes, 0 no, 1 unrated'))
 assert(contents().includes('24-hour attempts with hints: 1'))
 const checkRatings=(allYes,needsWork,incomplete)=>{
  assert(contents().includes('All three rated Yes: '+allYes+' · At least one No: '+needsWork+' · Incomplete: '+incomplete))
 }
 checkRatings(0,0,1)
 mark('Specific evidence Yes')
 mark('Accurate conclusion Yes')
 mark('Limits explained Yes')
 checkRatings(1,0,0)
 mark('Limits explained No')
 checkRatings(0,1,0)
 mark('Limits explained Unrated')
 checkRatings(0,0,1)
 assert(contents().includes('Specific evidence: 1 yes, 0 no, 0 unrated'))
 click(0)
 const delayed=JSON.parse(await blob.text())
 ctx.start();await load(JSON.stringify(delayed));enter('Immediate repeat');click(0)
 assert(contents().includes('24-hour attempts without hints: 1'))
 assert(contents().includes('Specific evidence: 1 yes, 0 no, 0 unrated'))
 time=new Date(2027,0,4,1,9)
 ctx.start();await load(JSON.stringify(delayed));click(1);enter('With a hint');click(0)
 assert(contents().includes('24-hour attempts without hints: 1'))
 assert(contents().includes('24-hour attempts with hints: 2'))
 mark('Accurate conclusion Yes');mark('Specific evidence Yes');mark('Limits explained Yes')
 checkRatings(0,0,1)
 // Reporting outside help should survive export without storing the notes.
 ctx.start();await load(raw)
 const notes=all().find(e=>e.id==='usedNotes')
 assert(notes&&!notes.checked)
 notes.checked=true
 enter('I checked the report.');click(0)
 assert(contents().includes('24-hour attempts without hints: 0'))
 assert(contents().includes('24-hour attempts with hints: 1'))
 assert(!contents().includes('Your self-ratings for 24-hour answers without hints'))
 click(0)
 const helped=JSON.parse(await blob.text())
 assert.equal(helped.format,'stanley-l01-v4')
 assert.equal(helped.attempts[0].hint,true)
 assert.equal(ctx.restore(helped).attempts[0].usedNotes,true)
 for(const bad of [{hint:false},{usedNotes:'yes'},{usedNotes:false}]){
  assert.throws(()=>ctx.restore({...helped,attempts:[{...helped.attempts[0],...bad}]}))
 }
 // A text-only title may state the conclusion. Each clue is optional.
 const spoiler={...d,title:'Revenue fell'}
 for(const hints of [[2],[2,1],[1,2]]){
  ctx.start();await load(JSON.stringify(spoiler))
  assert(!contents().includes(spoiler.title))
  enter('Draft from memory')
  for(const index of hints){click(index);click(index)}
  assert.equal(contents().split(spoiler.title).length,2)
  assert.equal(contents().split(d.question).length,hints.includes(1)?2:1)
  click(0)
  assert(contents().includes('24-hour attempts without hints: 0'))
  click(0)
  const attempt=JSON.parse(await blob.text()).attempts[0]
  assert.equal(attempt.hint,true)
  assert.equal(attempt.answer,'Draft from memory')
  assert.equal(attempt.beforeHint,undefined)
 }
 ctx.start();await load(JSON.stringify(v2))
 assert(!roots.nav.children.some(e=>e.textContent==='Show title as hint'))
 const forgot=()=>roots.nav.children.find(e=>e.textContent==="I can't recall").click()
 for(const assisted of [false,true]){
  ctx.start();await load(raw)
  enter('Keep my answer');forgot()
  assert.equal(all().find(e=>e.tag==='textarea').value,'Keep my answer')
  enter('');ctx.confirm=()=>false;forgot()
  assert(!contents().includes(d.source))
  ctx.confirm=()=>true
  if(assisted)click(1)
  forgot()
  assert(contents().includes(d.source))
  assert(!contents().includes('Rate your answer'))
  assert(contents().includes('Of these, no recall: '+(assisted?0:1)))
  assert(contents().includes('No recall after a hint: '+(assisted?1:0)))
  assert(!contents().includes('unrated'))
  click(0)
  const missed=JSON.parse(await blob.text()), item=missed.attempts[0]
  assert.equal(missed.format,'stanley-l01-v4')
  assert.equal(item.noRecall,true)
  assert.equal(item.hint,assisted)
  assert.equal(item.marks,undefined)
  for(const bad of [{answer:'Actual answer'},{noRecall:'true'},{marks:[true,true,true]},{openedAt:undefined}]){
   assert.throws(()=>ctx.restore({...missed,attempts:[{...item,...bad}]}))
  }
  ctx.start();await load(JSON.stringify(missed))
  assert(contents().includes('Practice only'))
  enter(item.answer);click(0)
  assert(contents().includes('Rate your answer'))
  click(0)
  const history=JSON.parse(await blob.text()).attempts
  assert.deepEqual(history[0],item)
  assert.equal(history[1].noRecall,undefined)
 }
 // Preserve only the opted-in draft before the first clue.
 for(const order of [[1,2],[2,1]]){
  ctx.start();await load(raw)
  const keep=all().find(e=>e.type==='checkbox')
  assert(keep&&!keep.checked)
  keep.checked=true
  enter('Initial recollection');click(order[0])
  enter('After one clue');click(order[1])
  enter('Final response');click(0)
  assert(contents().includes('Initial recollection'))
  assert(!contents().includes('After one clue'))
  assert(contents().includes('24-hour attempts without hints: 0'))
  click(0)
  const record=JSON.parse(await blob.text()), entry=record.attempts[0]
  assert.equal(record.format,'stanley-l01-v4')
  assert.equal(entry.beforeHint,'Initial recollection')
  assert.equal(entry.answer,'Final response')
  assert.equal(entry.hint,true)
  for(const bad of [{hint:false},{beforeHint:[]},{beforeHint:' '},{beforeHint:'x'.repeat(4001)}]){
   assert.throws(()=>ctx.restore({...record,attempts:[{...entry,...bad}]}))
  }
  ctx.start();await load(JSON.stringify(record))
  assert(!contents().includes('Initial recollection'))
  enter('Another attempt');click(0)
  assert(contents().includes('Initial recollection'))
  click(0)
  assert.deepEqual(JSON.parse(await blob.text()).attempts[0],entry)
 }
 // A new question belongs to the attempt, never to the original exercise.
 ctx.start();await load(raw);enter('The comparison period is unclear.');click(0)
 const follow=all().find(e=>e.id==='nextQuestion')
 assert(follow)
 const next='Which period was the baseline?'
 follow.value=next;follow.oninput();click(0)
 const revised=JSON.parse(await blob.text())
 assert.equal(revised.format,'stanley-l01-v4')
 assert.equal(ctx.restore({...revised,format:'stanley-l01-v3'}).attempts[0].nextQuestion,next)
 assert.equal(revised.question,d.question)
 assert.equal(revised.attempts[0].nextQuestion,next)
 for(const bad of [' ',true,'x'.repeat(501)]){
  assert.throws(()=>ctx.restore({...revised,attempts:[{...revised.attempts[0],nextQuestion:bad}]}))
 }
 ctx.start();await load(JSON.stringify(revised))
 assert(!contents().includes(next))
 click(1);assert(contents().includes(next)&&!contents().includes(d.question))
 enter('June against May');click(0);click(0)
 const carried=JSON.parse(await blob.text())
 assert.equal(carried.format,'stanley-l01-v4')
 assert.equal(carried.attempts[1].hint,true)
 assert.deepEqual(carried.attempts[0],revised.attempts[0])
 ctx.start();await load(JSON.stringify(carried));click(1)
 assert(contents().includes(next))
 // Escaped control characters can expand sixfold when serialized.
 const longText='\u0001'.repeat(4000)
 const full={...d,attempts:Array.from({length:100},()=>({
  answer:longText,beforeHint:longText,nextQuestion:longText.slice(0,500),date:d.date,at:d.started,hint:true,openedAt:d.started
 }))}
 const expanded=JSON.stringify(full)
 assert(expanded.length>4000000&&expanded.length<6000000)
 ctx.start();await load(expanded)
 assert(contents().includes('Attempt 100'))
 click(0)
 assert.equal(JSON.parse(await blob.text()).attempts[99].beforeHint,longText)
 ctx.start();await load(JSON.stringify({...d,source:observed}))
 assert(!contents().includes(caution))
 enter(causalClaim);click(0)
 assert(contents().includes('Check the causal claim'))
 assert(contents().includes(causalPrompt))
 assert(!contents().includes('Check your figures'))
 // A saved title can give away the answer. Only compare after submission.
 const clue={...d,title:'Revenue fell 12%',source:trend}
 for(const [answer,expected,sameWording=false] of [
  [trend,null,true],
  ['“REVENUE fell by 12.0%   while costs rose 5%.”',null,true],
  ['Revenue grew 12%.','Which direction'],
  ['Costs grew 12%.','Which metric'],
  ['Revenue fell 18%.','could not match "18%"'],
  ['Revenue fell 12%.',null]
 ]){
  ctx.start();await load(JSON.stringify(clue))
  assert(!contents().includes('Your wording matches the passage'))
  assert(!contents().includes('12%')&&!contents().includes('Check your figures'))
  enter(answer);click(0)
  assert(contents().includes(trend))
  assert(contents().includes(clue.title))
  assert(contents().includes('24-hour attempts without hints: 1'))
  assert.equal(contents().includes('Your wording matches the passage'),sameWording)
  if(sameWording)assert(contents().includes('in your own words'))
  assert.equal(contents().includes('Check your figures'),!!expected)
  if(expected)assert(contents().includes(expected))
  click(0)
  const exported=JSON.parse(await blob.text())
  assert.equal(exported.title,clue.title)
  assert.equal(exported.attempts[0].answer,answer)
  assert.equal(exported.attempts[0].marks,undefined)
  assert.equal(exported.attempts[0].hint,false)
 }
 const old={format:'stanley-l01-v1',date:d.date,first:d.first,question:d.question,revision:d.revision,source:d.source,answered:d.date,answer:'Earlier entry'}
 ctx.start();await load(JSON.stringify(old));assert(contents().includes('Time unknown'))
 assert(!contents().includes('Revised:'))
 assert(contents().includes('Review time unknown'))
 assert(!contents().includes(old.answer));enter('What I recall today');click(0);click(0)
 assert(contents().includes('24-hour attempts without hints: 0'))
 const migrated=JSON.parse(await blob.text())
 assert.equal(migrated.attempts[0].answer,old.answer);assert.equal(migrated.attempts[0].hint,null)
 assert.deepEqual(JSON.parse(JSON.stringify(ctx.restore(migrated))).attempts,migrated.attempts)
 const a=second.attempts[1]
 for(const attempts of [[a,second.attempts[0]],Array(101).fill(a),[{...a,hint:'yes'}],[{...a,at:'bad'}],[{...a,answer:' '}],[{...a,date:'2026-12-30'}]])assert.throws(()=>ctx.restore({...d,attempts}))
 assert.throws(()=>ctx.restore({...old,answered:undefined}))
 assert.equal(ctx.restore({...d,attempts:Array(100).fill({...a,openedAt:a.at})}).attempts.length,100)
 // Singapore 00:30 on Jan 2, then New York 12:30 on Jan 1.
 const trip={...d,date:'2027-01-02',started:'2027-01-01T16:30:00.000Z'}
 const west={answer:'Practice',date:'2027-01-01',hint:false,
  openedAt:'2027-01-01T17:30:00.000Z',at:'2027-01-01T17:32:00.000Z'}
 time=new Date('2027-01-01T17:33:00Z')
 assert.equal(ctx.restore({...trip,attempts:[west]}).attempts[0].date,west.date)
 assert.throws(()=>ctx.restore({...trip,attempts:[{...west,date:'2026-12-31'}]}))
 assert.throws(()=>ctx.restore({...trip,attempts:[{...west,openedAt:'2027-01-01T16:29:59.000Z'}]}))
 assert.throws(()=>ctx.restore({...trip,attempts:[{...west,at:'2027-01-01T17:34:00.000Z'}]}))
 assert.throws(()=>ctx.restore({...old,date:'2027-01-03',answered:'2027-01-03'}))
 time=new Date('2027-03-14T12:00:00Z')
 ctx.start();await load(JSON.stringify({...d,started:'2027-03-14T06:59:59.999Z',date:'2027-03-14'}))
 assert.equal(nextReview(),formatted(new Date('2027-03-15T07:00:00Z')))
 const capped={...d,attempts:Array(100).fill({...a,openedAt:a.at})}
 ctx.start();await load(JSON.stringify(capped))
 assert(contents().includes('limit of 100')&&!contents().includes('Next review:'))
 const backToQueue=()=>roots.nav.children.find(e=>e.textContent==='Download and return to queue').click()
 async function batch(...items){
  ctx.start()
  const input=all().find(e=>e.tag==='input')
  assert(input.multiple)
  input.files=items.map(item=>({size:1000,text:async()=>JSON.stringify(item)}))
  await input.onchange()
 }
 const earlier={...d,title:'Earlier topic',started:new Date(Date.parse(d.started)-1000).toISOString()}
 const later={...d,title:'Later topic',started:time.toISOString(),date:'2027-03-14'}
 // Only identical histories and strict extensions can be collapsed safely.
 for(const copies of [[d,saved,second],[second,d,saved],[saved,second,second,d]]){
  await batch(...copies,later)
  assert(contents().includes('Ready: 1')&&contents().includes('Upcoming: 1'))
  assert(!contents().includes(d.title)&&!contents().includes(d.source))
  click(0)
  assert(!contents().includes(saved.attempts[0].answer))
  enter('New recall');click(0);backToQueue()
  const result=JSON.parse(await blob.text())
  assert.deepEqual(result.attempts.slice(0,2),second.attempts)
  assert.equal(result.attempts.length,3)
 }
 for(const conflict of [
  {...saved,question:'Another question'},
  {...saved,revision:'Another revision'},
  {...saved,attempts:[{...saved.attempts[0],answer:'Another answer'}]},
  {...saved,attempts:[{...saved.attempts[0],marks:[true,true,true]}]}
 ]){
  await batch(second,conflict,d)
  assert.match(roots['#err'].textContent,/one copy/)
  assert(!contents().includes(d.source))
 }
 // A later compatible copy must never bring a conflicting exercise back.
 const fork={...saved,attempts:[{...saved.attempts[0],answer:'Private competing answer'}]}
 const choices=[]
 ctx.confirm=message=>{choices.push(message);return false}
 await batch(saved,fork,second,earlier,later)
 assert.equal(choices.length,1)
 assert.match(choices[0],/Conflicting exercises: 1/)
 assert.match(choices[0],/Remaining exercises: 2/)
 assert(!choices[0].includes('Private competing answer')&&!choices[0].includes(d.title))
 assert.equal(roots.h1.textContent,'What does the passage claim?')
 ctx.confirm=()=>true
 for(const group of [[saved,fork,second],[second,saved,fork],[fork,second,d]]){
  await batch(earlier,...group,later)
  assert(contents().includes('Ready: 1')&&contents().includes('Upcoming: 1'))
  click(0);enter('Independent');click(0);backToQueue()
  assert.equal(JSON.parse(await blob.text()).title,earlier.title)
  assert(contents().includes('Ready: 0'))
 }
 await batch(saved,fork,earlier,{})
 assert.match(roots['#err'].textContent,/Could not read/)
 const legacyBlank={...old}
 delete legacyBlank.answer
 delete legacyBlank.answered
 await batch(legacyBlank,old)
 assert.match(roots['#err'].textContent,/one copy/)
 await batch(old,{...old,answer:'A different legacy answer'})
 assert.match(roots['#err'].textContent,/one copy/)
 await batch(d,{...d,format:'stanley-l01-v10'})
 assert.match(roots['#err'].textContent,/newer exercise format/)
 assert(!contents().includes(d.source))
 await batch(d,{})
 assert.match(roots['#err'].textContent,/Could not read/)
 await batch(...Array(21).fill(d))
 assert.match(roots['#err'].textContent,/20/)
 await batch(d,later,earlier,old)
 assert.equal(roots.h1.textContent,'Review queue')
 assert(contents().includes('Ready: 2')&&contents().includes('Upcoming: 1'))
 assert(contents().includes('Unknown time: 1'))
 assert(!contents().includes(d.title)&&!contents().includes(d.source))
 click(0)
 assert(!contents().includes(earlier.title)&&!contents().includes(d.source))
 assert(contents().includes(cueFor(earlier))&&!contents().includes(cueFor(d)))
 enter('First memory');click(0);click(0)
 assert.equal(JSON.parse(await blob.text()).attempts.length,1)
 backToQueue()
 const firstFile=JSON.parse(await blob.text()), firstName=downloadName
 assert(contents().includes('Ready: 1')&&contents().includes('Upcoming: 2'))
 click(0)
 assert(!contents().includes(d.title)&&!contents().includes('First memory'))
 assert(!contents().includes('Queue recap'))
 assert(contents().includes(cueFor(d))&&!contents().includes(cueFor(earlier)))
 enter('Second memory');click(0);mark('Specific evidence No');backToQueue()
 assert(contents().includes('Queue recap'))
 assert(contents().includes('Specific evidence: 0 yes, 1 no, 1 unrated'))
 assert(contents().includes('Limits explained: 0 yes, 0 no, 2 unrated'))
 assert(!contents().includes('First memory')&&!contents().includes('Second memory'))
 assert.equal(JSON.parse(await blob.text()).attempts[0].answer,'Second memory')
 assert(contents().includes('Ready: 0'))
 const secondFile=JSON.parse(await blob.text())
 assert.equal(firstFile.date,secondFile.date)
 assert.equal(firstFile.attempts[0].answer,'First memory')
 assert.equal(firstFile.title,earlier.title)
 assert.equal(secondFile.title,d.title)
 assert.notEqual(firstName,downloadName)
 for(const name of [firstName,downloadName])assert.match(name,/^Stanley-L01-2026-12-31-r1-[0-9a-f]{16}\.json$/)
 // A browser may cancel a download after returning to the queue.
 const retryButtons=()=>all().filter(e=>e.tag==='button'&&e.textContent.startsWith('Download again'))
 assert.equal(retryButtons().length,2)
 assert(!contents().includes(earlier.title)&&!contents().includes(d.title))
 assert(!contents().includes('First memory')&&!contents().includes('Second memory'))
 ctx.confirm=()=>false
 roots.nav.children.find(e=>e.textContent==='Leave queue').click()
 assert.equal(retryButtons().length,2)
 ctx.confirm=()=>true
 for(const [i,expected] of [firstFile,secondFile].entries()){
  blob=null
  assert(retryButtons()[i].textContent.includes(cueFor(expected)))
  retryButtons()[i].click()
  assert.deepEqual(JSON.parse(await blob.text()),expected)
  assert(contents().includes('Ready: 0'))
 }
 roots.nav.children.find(e=>e.textContent==='Leave queue').click()
 await batch(firstFile,secondFile)
 assert.equal(retryButtons().length,0)
 assert(contents().includes('Ready: 0')&&contents().includes('Upcoming: 2'))
 assert(!contents().includes('First memory')&&!contents().includes('Second memory'))
 assert(!roots.nav.children.some(e=>e.textContent==='Review next'))
 console.log('PASS — local review queue, ordering, duplicates, limits and hidden answers')
 console.log('PASS — prompted and unprompted, two reviews, old files, mixed history, invalid files, cap')
 console.log('PASS — local exercise, five prompts, validation, hidden answers, year boundary, JSON round trip')
}
main().catch(e=>{console.error(e);process.exitCode=1})
