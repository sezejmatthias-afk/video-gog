const ui=require('./ui.cjs'),fs=require('fs'),path=require('path');
const x=JSON.parse(fs.readFileSync('hybrid-ui.json'));
ui(async({p,click,submit,fit,assert,root,base})=>{
 const go=(a,v,scope='')=>click('ag-'+a,v,scope);
 p.setDefaultTimeout(9500);
 const outside=[];p.on('request',r=>{if(r.url().startsWith('http')&&!r.url().startsWith(base+'/'))outside.push(r.url())});
 p.on('response',r=>{if(r.status()>=400)console.log('error',r.status(),r.url())})
 await click('agent');await go('open',x.pid);await go('studio');
 await p.fill('#ag-input','按每镜内容出样片，保留已有选片。');
 await go('permit');await p.waitForSelector('#ag-permit');
 assert(await p.isChecked('[name=hybrid]'));assert(await p.isChecked('[name=blender]'));
 await p.locator('#ag-permit summary').filter({hasText:'逐镜指定方式'}).click();
 await p.selectOption('[name=route-S02]','blender');await p.fill('[name=maxBlender]','2');
 await p.mouse.move(1,1);
 await p.screenshot({path:'hybrid-permit.png'});
 await submit('ag-permit');await go('preview');await p.waitForSelector('#popup .vg-route-row');
 assert.equal(await p.locator('#popup .vg-route-row').count(),4);
 await p.locator('#popup .vg-router').scrollIntoViewIfNeeded();await p.waitForTimeout(230);
 await p.screenshot({path:'hybrid-preview.png'});
 await go('permit',undefined,'#popup ');assert.equal(await p.inputValue('[name=route-S02]'),'blender');await submit('ag-permit');
 await go('preview');await go('start');
 await p.waitForSelector('[data-action=ag-decide][data-value=adopt]',{timeout:150000});
 await p.waitForFunction(()=>document.querySelector('#vg-video')?.readyState>=2);
 const box=p.locator('.vg-desk .vg-router');await box.scrollIntoViewIfNeeded();
 await p.waitForFunction(()=>[...document.querySelectorAll('.vg-stills img')].length===6 && [...document.querySelectorAll('.vg-stills img')].every(el=>el.naturalWidth>0));
 assert.equal(await box.locator('a[download]').count(),2)
 assert.equal(await p.evaluate(()=>P().shots.filter(x=>x.selected).length),0);
 await p.evaluate(()=>{document.querySelector('.vg-route-list').scrollTop=0;document.querySelector('.vg-desk .vg-router').scrollIntoView({block:'center'})});await p.waitForTimeout(380);
 await p.screenshot({path:'hybrid-result.png'});
 const download=p.waitForEvent('download');await box.locator('a[download]').first().click();
 let f=await download;assert((await f.suggestedFilename()).endsWith('.blend'));assert(fs.statSync(await f.path()).size>1000)
 for(const width of [1440,1024,390,320]){
  await p.setViewportSize({width,height:880});await fit()
  assert(await p.evaluate(()=>[...document.querySelectorAll('.vg-router')].every(el=>el.scrollWidth<=el.clientWidth+1)))
 }
 await p.setViewportSize({width:1440,height:980});
 await go('decide','adopt');await submit('ag-decide');await p.waitForSelector('[data-action=ag-undo-cut]');
 assert.equal(await p.evaluate(()=>P().shots.filter(x=>x.selected).length),4);
 await click('help','hybrid');await p.waitForSelector('.guide-lesson');assert((await p.innerText('body')).includes('逐镜选择 Blender'));
 await p.screenshot({path:'hybrid-help.png'});
 assert.equal(outside.length,0);
 console.log('PASS actual browser production, 2 Blender jobs, 6 stills, download, adoption, layout and help')
},x.root,19615)
