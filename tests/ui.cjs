const {chromium}=require('playwright'),cp=require('child_process'),fs=require('fs'),path=require('path');
const assert=require('assert').strict;
module.exports=async(run,data='uitest',port=19276)=>{
 const base='http://127.0.0.1:'+port, root=path.resolve(data);
 const server=cp.spawn(process.env.TEST_PY,['-X','utf8',path.join(process.env.VG_STAGE||path.join(__dirname,'..','build','stage'),'app','VideoGog.pyz'),'serve','--port',String(port)],{windowsHide:true,env:{...process.env,DRAMA_WORKBENCH_DATA:root,DRAMA_TESTING:'1'},stdio:['ignore','inherit','inherit']});
 let b,p,errors=[];
 try{
  b=await chromium.launch({channel:'chrome',headless:true,args:['--autoplay-policy=no-user-gesture-required','--disable-background-networking']});
  const ctx=await b.newContext({viewport:{width:1440,height:980},locale:'zh-CN'});p=await ctx.newPage();
  p.setDefaultTimeout(6000);
  p.on('pageerror',e=>{errors.push(e);console.log('ERROR',e)});
  p.on('console',m=>{if(m.type()==='error')console.log(m.text())});
  p.on('dialog',d=>d.accept());
  await p.route('**/*',r=>r.request().url().startsWith(base+'/')||r.request().url().startsWith('blob:')?r.continue():r.abort());
  for(let i=0;i<50;i++){try{let a=await (await fetch(base+'/api/health')).json();assert.equal(path.resolve(a.project_root),path.join(root,'projects'));break}catch(e){if(i===49)throw e;await p.waitForTimeout(200)}}
  await p.goto(base);await p.waitForSelector('#new-form');
  const click=async(a,v,sel='')=>{await p.locator(sel+'[data-action="'+a+'"]'+(v===undefined?'':'[data-value="'+v+'"]')).filter({visible:true}).first().click();await p.waitForFunction(()=>!W.busy)};
  const submit=async f=>{await p.click('#'+f+' [type=submit]');await p.waitForFunction(()=>!W.busy)};
  const snap=async name=>{await p.waitForTimeout(250);await p.screenshot({path:path.join(__dirname,name+'.png')})};
  const fit=async()=>{const layout=await p.evaluate(()=>[innerWidth,document.documentElement.scrollWidth]);console.log('layout',layout);assert(layout[1]<=layout[0]+1)};
  await run({p,b,root,click,submit,snap,fit,assert,base});
  assert.equal(errors.length,0);
 }catch(e){console.error(e);if(p){console.error((await p.locator('body').innerText()).slice(-750));await p.screenshot({path:path.join(__dirname,'error.png')})}process.exitCode=1}
 finally{if(b)await b.close();server.kill()}
};
