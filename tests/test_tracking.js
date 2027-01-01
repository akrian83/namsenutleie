// Runs against the generated website using a sandboxed DOM double.
// No network requests or production analytics events are sent.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.resolve(__dirname, process.argv[2] || '..');
const html = fs.readFileSync(path.join(root,'dist/hytte/index.html'),'utf8');
const privacy = fs.readFileSync(path.join(root,'dist/personvern/index.html'),'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]).filter(x=>x.includes('nuMeasurementInitialized'));
assert.equal(scripts.length,1,'one measurement script per document');
assert.match(privacy,/klikk videre til Airbnb/);
assert.match(privacy,/Klikket er ikke en bekreftet bestilling/);
const code=scripts[0];
const version=Number(code.match(/VER=(\d+)/)[1]);
const gaId=code.match(/var GA='([^']+)'/)[1];
function setup(initial, origin='https://www.namsenutleie.no'){
  let now=1798814400000, banner=null, reloads=0;
  const networks=[], timers=[], handlers={}, winHandlers={};
  const local=new Map(), session=new Map();
  if(initial)local.set('nu-samtykke',JSON.stringify({...initial,t:now}));
  const browserStore=m=>({getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)});
  const location={origin,hostname:new URL(origin).hostname,pathname:'/hytte/',search:'?utm_source=fb&utm_medium=paid_social&utm_campaign=test&email=do-not-send@example.test',href:origin+'/hytte/',reload(){reloads++}};
  const document={cookie:'',referrer:'https://facebook.com/private?token=private',title:'Hytte',querySelectorAll:()=>[],getElementById:()=>banner,
    createElement(tag){return {tag,setAttribute(){},remove(){if(banner===this)banner=null;},addEventListener(type,fn){this.listener=fn},querySelector(s){return {checked:s.includes('nu-statistikk')?this.a:this.m}}}},
    head:{appendChild(e){networks.push(e.src)}},body:{appendChild(e){banner=e}},
    getElementsByTagName:()=>[{parentNode:{insertBefore(e){networks.push(e.src)}}}],
    addEventListener(type,fn){(handlers[type]??=[]).push(fn)}};
  const window={addEventListener(type,fn){winHandlers[type]=fn}};
  const context=vm.createContext({window,document,location,localStorage:browserStore(local),sessionStorage:browserStore(session),
    URL,URLSearchParams,Date:class extends Date {static now(){return now;}},Math,JSON,
    setTimeout(fn,delay){timers.push({fn,delay})}});
  function run(){vm.runInContext(code,context)}
  function click(url,opts={}){
    const anchor={href:url,target:opts.target||'_self',getAttribute:k=>k==='href'?url:null};
    const target={closest:s=>s==='a[href]'?anchor:null};
    let event={target,button:0,defaultPrevented:false,preventDefault(){this.defaultPrevented=true},...opts};
    handlers.click.forEach(fn=>fn(event));return event;
  }
  function choice(a,m){assert.ok(banner,'consent dialog missing');banner.a=a;banner.m=m;banner.listener({target:{getAttribute:()=>a&&m?'2':!a&&!m?'0':'1'}})}
  function consentPanel(){handlers.click[0]({target:{closest:s=>s==='[data-samtykke]'?{}:null},preventDefault(){}})}
  const ga=()=>Array.from(window.dataLayer||[],x=>Array.from(x));
  const meta=()=>Array.from(window.fbq?.queue||[],x=>Array.from(x));
  run();
  return {run,click,choice,consentPanel,ga,meta,networks,timers,handlers,window,location,
    advance:()=>now+=2000,hasBanner:()=>!!banner,reloads:()=>reloads};
}
const AIR='https://www.airbnb.no/rooms/1830544246660846177';
const BQ='https://namsen-utleie.booqableshop.com/products/test';
const events=(s,name)=>s.ga().filter(x=>x[0]==='event'&&x[1]===name);
const metaEvents=(s,name)=>s.meta().filter(x=>x[1]===name);
for(const [name,initial,choose,a,m] of [
 ['reject',null,[false,false],false,false],
 ['statistics only',null,[true,false],true,false],
 ['marketing only',null,[false,true],false,true],
 ['both',null,[true,true],true,true],
 ['existing consent',{v:version,a:1,m:1},null,true,true],
 ['old consent',{v:version-1,a:1,m:1},null,false,false],
 ['no choice',null,null,false,false]
]){
  const s=setup(initial);
  if(choose)s.choice(...choose);
  assert.equal(s.networks.filter(x=>x.includes('googletagmanager')).length,Number(a),name);
  assert.equal(s.networks.filter(x=>x.includes('facebook')).length,Number(m),name);
  assert.equal(events(s,'page_view').length,Number(a),name);
  if(a){
    const cfg=s.ga().find(x=>x[0]==='config')[2];
    assert.equal(cfg.send_page_view,false);
    assert.equal(cfg.allow_ad_personalization_signals,false);
    assert.ok(cfg.page_location.includes('utm_campaign=test'));
    assert.ok(!cfg.page_location.includes('email'));
    assert.equal(cfg.page_referrer,'https://facebook.com/');
    s.run(); // accidental second inclusion; must not reload tags or duplicate listeners.
    assert.equal(s.handlers.click.length,1);
    assert.equal(events(s,'page_view').length,1);
  }
  const first=s.click(AIR);
  s.click(AIR); // immediate repeated click is deduplicated
  assert.equal(events(s,'airbnb_click').length,Number(a),name);
  assert.equal(metaEvents(s,'BookingKlikk').length,Number(m),name);
  assert.equal(metaEvents(s,'InitiateCheckout').length,0,name);
  assert.equal(metaEvents(s,'Purchase').length,0,name);
  assert.equal(first.defaultPrevented,a||m);
  if(a||m){assert.equal(s.timers[0].delay,300);s.timers[0].fn();assert.equal(s.location.href,AIR)}
  if(a){
    const data=events(s,'airbnb_click')[0][2];
    assert.equal(data.send_to,gaId);
    assert.equal(data.booking_platform,'airbnb');
    assert.equal(data.transport_type,'beacon');
    assert.ok(!JSON.stringify(data).includes('/rooms/'));
    s.advance();
    assert.equal(s.click(AIR,{ctrlKey:true}).defaultPrevented,false);
    assert.equal(events(s,'airbnb_click').length,2);
  }
  s.advance();
  s.click(BQ);
  assert.equal(events(s,'airbnb_click').length,a?2:0);
  s.advance();s.click('https://example.test/foo');
  assert.equal(events(s,'airbnb_click').length,a?2:0);
  if(a||m){
    s.consentPanel();s.choice(false,false);
    assert.equal(s.reloads(),1);
    s.advance();s.click(AIR);
    assert.equal(events(s,'airbnb_click').length,a?2:0);
    assert.equal(s.window['ga-disable-'+gaId],true);
  }
  console.log(name+': PASS');
}
const denied=setup({v:version,a:1,m:0},'https://preview.example.test');
assert.equal(events(denied,'page_view').length,0);
assert.equal(denied.networks.length,0);
console.log('preview domain: PASS');
console.log('All tracking checks passed (simulated browser environment, no production events).');
