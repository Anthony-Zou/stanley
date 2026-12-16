// Offline state tests. Run with Node 20+.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const html=fs.readFileSync(__dirname+'/../avatar/teachback.html','utf8')
class E{
 constructor(tag){this.remove=()=>{};this.style={};this.tag=tag;this.value='';this.textContent='';this.children=[];this.isConnected=true}
 append(el){this.children.push(el)}
 replaceChildren(){this.children=[]}
 focus(){}
 click(){this.onclick?.()}
 setAttribute(k,v){this[k]=v}
 all(){return [this,...this.children.flatMap(e=>e.all())]}
}
let roots={},blob,time=new Date(2026,11,31,23,58)
const ctx=vm.createContext({document:{body:new E("body"),querySelector:s=>roots[s]??=new E(s),createElement:t=>new E(t)},Date:class extends Date{constructor(...a){super(...(a.length?a:[time]))}},URL:{createObjectURL:b=>{blob=b;return 'blob:fixture'}},Blob,setTimeout(){},confirm:()=>true})
const run=s=>vm.runInContext(s,ctx)
const script=html.split('<script>')[1].split('</script>')[0]
for(const origin of ['http://localhost:7789','https://example.org','http://localhost:7788.example.org','null','http://localhost:7788']){
 const window={}
 window.top=origin==='http://localhost:7788'?{}:window
 const body={}
 assert.throws(()=>vm.runInNewContext(script,{location:{origin},window,document:{body}}),/Local Stanley only/)
 assert.match(body.textContent,/本机/)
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
 click(0);assert(roots['#err'].textContent)
 all().filter(e=>e.tag==='textarea')[1].value='销售回顾'
 click(1);click(0);assert(!contents().includes('广告'))
 enter('降价导致销售额增长20%。');click(0)
 assert(contents().includes('因果关系'));assert.equal(all().filter(e=>e.tag==='blockquote')[1].textContent,run('sample'))
 for(const [a,s,key] of [['涨了18%','20%','基准'],['Sales always rise','rise','范围'],['rise','20%','数字'],['rise','rise','以外']])assert(ctx.probe(a,s).includes(key))
 enter('无法排除广告。','还有什么可能？');click(0);click(0)
 const raw=await blob.text(),d=JSON.parse(raw)
 assert.equal(d.date,'2026-12-31');assert.equal(d.revision,'无法排除广告。')
 click(1);assert.equal(roots.h1.textContent,'同日试答')
 time=new Date(2027,0,1,0,3);run('start()')
 for(const bad of ['{','{}',JSON.stringify({...d,date:'2026-02-30'}),JSON.stringify({...d,date:'2028-01-01'}),JSON.stringify({...d,question:[]})]){
  await load(bad);assert(roots['#err'].textContent.includes('无法读取'))
 }
 const v2={...d,format:'stanley-l01-v2'};delete v2.title
 assert.equal(ctx.restore(v2).title,'')
 assert.equal(d.title,'销售回顾')
 await load(raw);assert(contents().includes('销售回顾'));assert.equal(roots.h1.textContent,'跨日复述')
 assert(!contents().includes('广告')&&!contents().includes('20%'));assert(!contents().includes(d.question));assert(contents().includes("0 小时 5 分钟"))
 click(0);assert(!contents().includes('广告'))
 enter('可能受广告影响');click(0);assert(contents().includes(d.first)&&contents().includes(d.revision))
 assert(contents().includes('距上次 0 小时 5 分钟'))
 const mark=(label)=>all().find(e=>e['aria-label']===label).click()
 mark('结论准确 是');mark('给出了具体依据 否');mark('说明了局限 否');mark('说明了局限 未评')
 assert(contents().includes('结论准确 是 · 给出了具体依据 否 · 说明了局限 未评'))
 click(0);const saved=JSON.parse(await blob.text());assert.equal(saved.attempts[0].date,'2027-01-01')
 assert.equal(saved.attempts[0].answer,'可能受广告影响')
 assert.equal(saved.attempts[0].hint,false)
 assert.deepEqual(saved.attempts[0].marks,[true,false,null])
 const v2entry={...saved.attempts[0]};delete v2entry.marks;delete v2entry.openedAt
 assert.deepEqual(JSON.parse(JSON.stringify(ctx.restore({...v2,attempts:[v2entry]}))).attempts,[v2entry])
 assert.equal(ctx.intervalLabel(v2entry,d.started),'距上次间隔未知')
 assert.throws(()=>ctx.restore({...saved,title:'x'.repeat(61)}))
 for(const invalid of [{marks:[false]}, {marks:[true,'true',null]}, {marks:null}, {openedAt:'invalid'}, {openedAt:'2026-01-01T00:00:00.000Z'}]){
  assert.throws(()=>ctx.restore({...saved,attempts:[{...saved.attempts[0],...invalid}]}))
 }
 time=new Date(2027,0,2,1,2)
 ctx.start();await load(JSON.stringify(saved))
 assert(!contents().includes(saved.attempts[0].answer))
 assert(!contents().includes('给出了具体依据 否'))
 assert(contents().includes('25 小时 4 分钟'))
 click(1);click(1);assert.equal(contents().split(d.question).length,2)
 time=new Date(2027,0,2,1,9)
 enter('仍需对照组');click(0);assert(contents().includes(saved.attempts[0].answer))
 assert(contents().includes('距上次 24 小时 59 分钟'))
 assert(contents().includes('给出了具体依据 否'))
 click(0);const second=JSON.parse(await blob.text())
 assert.equal(second.attempts.length,2);assert.deepEqual(second.attempts[0],saved.attempts[0])
 assert.equal(second.attempts[1].hint,true)
 const old={format:'stanley-l01-v1',date:d.date,first:d.first,question:d.question,revision:d.revision,source:d.source,answered:d.date,answer:'早期记录'}
 ctx.start();await load(JSON.stringify(old));assert(contents().includes('间隔未知'))
 assert(!contents().includes(old.answer));enter('今天的回忆');click(0);click(0)
 const migrated=JSON.parse(await blob.text())
 assert.equal(migrated.attempts[0].answer,old.answer);assert.equal(migrated.attempts[0].hint,null)
 assert.deepEqual(JSON.parse(JSON.stringify(ctx.restore(migrated))).attempts,migrated.attempts)
 const a=second.attempts[1]
 for(const attempts of [[a,second.attempts[0]],Array(101).fill(a),[{...a,hint:'yes'}],[{...a,at:'bad'}],[{...a,answer:' '}],[{...a,date:'2026-12-30'}]])assert.throws(()=>ctx.restore({...d,attempts}))
 assert.throws(()=>ctx.restore({...old,answered:undefined}))
 assert.equal(ctx.restore({...d,attempts:Array(100).fill({...a,openedAt:a.at})}).attempts.length,100)
 console.log('PASS — prompted and unprompted, two reviews, old files, mixed history, invalid files, cap')
 console.log('PASS — local exercise, five prompts, validation, hidden answers, year boundary, JSON round trip')
}
main().catch(e=>{console.error(e);process.exitCode=1})
