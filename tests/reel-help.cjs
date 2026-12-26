const ui=require('./ui.cjs');
ui(async({p,click,submit,assert,fit})=>{
 const at=(k,selector='')=>click('help',k,selector);
 await click('agent');await click('ag-create');await p.fill('#ag-create [name=title]','测试能力');await submit('ag-create');await click('ag-studio');
 await click('ag-caps');assert.equal(await p.locator('#popup details').count(),24);await click('close',undefined,'#popup ');
 await at('reelstart');assert.equal(await p.textContent('#guide-title'),'用对话做第一条样片');await click('help-back');
 await click('ag-permit');await p.fill('#ag-permit [name=repairs]','2');await at('reelcloud','#popup ');
 await p.waitForSelector('#guide-title');assert.equal(await p.textContent('#guide-title'),'配置看图、听声与费用上限');await click('help-back');assert.equal(await p.inputValue('#popup[open] [name=repairs]'),'2');await submit('ag-permit');
 for(const [k,label] of [['逐镜选择','逐镜选择 Blender 或 API'],['费用上限','配置看图、听声与费用上限'],['两秒','只改一个镜头的两秒'],['撤回采纳','采纳、找回任务和撤回']]){
 await click('help',undefined,'.rail ');await p.fill('#search-guide',k);assert.equal(await p.textContent('#guide-title'),label);await click('help-back')}
 await click('ag-settings');
 for(const [g,protocol] of [['配音','语音合成'],['对白转写','音频转写'],['音频理解','媒体证据 JSON'],['视频理解','媒体证据 JSON'],['多模态审片','媒体证据 JSON']]){
  await click('group',g);
  assert((await p.locator('#model-form [name=protocol]').innerText()).includes(protocol));
  await p.selectOption('#model-form [name=protocol]',protocol);await p.fill('#model-form [name=base]','http://127.0.0.1:19678/v1');assert.match(await p.textContent('#post-hint'),/audio|analyze/);await fit()
 }
 console.log('PASS 24 declared tools, new help links, same unsaved permit returned, chapter search, five settings UI')
},'uicaps-'+Date.now(),19766)
