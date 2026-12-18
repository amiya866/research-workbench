(function(){
const KEY='nf_weekly_views_v1';
const DIRECTIONS=['未设置','偏多','偏空','震荡','震荡偏多','震荡偏空','套利观察'];
const grid=document.getElementById('viewGrid'),status=document.getElementById('viewStatus'),file=document.getElementById('viewFile');
let defaults=[],timer=null;
const CORE_KEY='nf_weekly_core_narrative_v1';
function renderCoreNarrative(text){
  const narrative=document.getElementById('coreNarrative');
  if(!narrative)return;
  narrative.innerHTML='';
  String(text||'').split(/\n+/).filter(function(x){return x.trim()}).forEach(function(line){
    const p=document.createElement('p');p.textContent=line.trim();narrative.appendChild(p);
  });
}
function syncCoreFromViews(){
  const view=grid.querySelector('[data-view-key="core"] [data-field="view"]');
  const narrative=document.getElementById('coreNarrative');
  if(!view||!narrative)return;
  if(document.activeElement!==narrative&&narrative.innerText.trim()!==view.value.trim())renderCoreNarrative(view.value);
  try{localStorage.setItem(CORE_KEY,view.value)}catch(e){}
}
function saved(){
  try{return JSON.parse(localStorage.getItem(KEY)||'null')}catch(e){return null}
}
function values(){
  return [...grid.querySelectorAll('[data-view-key]')].map(function(card){
    const out={key:card.dataset.viewKey,name:card.dataset.viewName};
    card.querySelectorAll('[data-field]').forEach(function(el){out[el.dataset.field]=el.value});
    return out;
  });
}
function persist(message){
  syncCoreFromViews();
  clearTimeout(timer);
  timer=setTimeout(function(){
    try{localStorage.setItem(KEY,JSON.stringify({report_date:document.body.dataset.reportDate||'',items:values()}));status.textContent=message||'已自动保存到本机 '+new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'});}
    catch(e){status.textContent='本机存储不可用：'+e.message;}
  },250);
}
function makeField(card,label,field,value,cls){
  const text=document.createElement('label');text.textContent=label;card.appendChild(text);
  const area=document.createElement('textarea');area.dataset.field=field;area.className=cls||'';area.value=value||'';
  area.addEventListener('input',function(){persist()});card.appendChild(area);
}
function render(items){
  grid.innerHTML='';
  items.forEach(function(item){
    const card=document.createElement('section');card.className='view-card';card.dataset.viewKey=item.key;card.dataset.viewName=item.name;
    const head=document.createElement('div');head.className='view-card-head';
    const title=document.createElement('h3');title.textContent=item.name;
    const reset=document.createElement('button');reset.type='button';reset.className='view-reset';reset.textContent='恢复本条';
    reset.addEventListener('click',function(){
      const original=defaults.find(function(x){return x.key===item.key});
      card.querySelector('[data-field="direction"]').value=original.direction;
      card.querySelector('[data-field="view"]').value=original.view;
      card.querySelector('[data-field="strategy"]').value=original.strategy;
      card.querySelector('[data-field="invalid"]').value=original.invalid;
      persist(item.name+'已恢复默认');
    });
    head.append(title,reset);card.appendChild(head);
    const label=document.createElement('label');label.textContent='方向';card.appendChild(label);
    const select=document.createElement('select');select.dataset.field='direction';
    DIRECTIONS.forEach(function(direction){const option=document.createElement('option');option.value=direction;option.textContent=direction;select.appendChild(option)});
    if(!DIRECTIONS.includes(item.direction)){const option=document.createElement('option');option.value=item.direction;option.textContent=item.direction;select.appendChild(option)}
    select.value=item.direction||'未设置';select.addEventListener('change',function(){persist()});card.appendChild(select);
    makeField(card,'核心观点','view',item.view);
    makeField(card,'策略与执行','strategy',item.strategy,'strategy');
    makeField(card,'失效条件 / 风控','invalid',item.invalid,'invalid');
    grid.appendChild(card);
  });
}
function merged(){
  const local=saved(),byKey={};
  if(local&&Array.isArray(local.items))local.items.forEach(function(item){byKey[item.key]=item});
  return defaults.map(function(item){return Object.assign({},item,byKey[item.key]||{})});
}
fetch('data/viewpoints.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}).then(function(data){
  defaults=data.items||[];document.body.dataset.reportDate=data.report_date||'';
  render(merged());
  const narrative=document.getElementById('coreNarrative'),coreView=grid.querySelector('[data-view-key="core"] [data-field="view"]');
  const stored=localStorage.getItem(CORE_KEY);
  if(stored){renderCoreNarrative(stored);coreView.value=stored}else renderCoreNarrative(coreView.value);
  narrative.addEventListener('input',function(){
    coreView.value=narrative.innerText.trim();persist('核心矛盾已自动保存到本机');
  });
  document.getElementById('resetCoreNarrative').addEventListener('click',function(){
    const original=defaults.find(function(x){return x.key==='core'});
    localStorage.removeItem(CORE_KEY);coreView.value=original.view;renderCoreNarrative(original.view);persist('核心矛盾已恢复原文');
  });
  status.textContent=saved()?'已载入本机编辑版，修改会自动保存':'默认观点已载入，修改会自动保存到本机';
}).catch(function(e){status.textContent='观点读取失败：'+e.message});
document.getElementById('exportViews').addEventListener('click',function(){
  const blob=new Blob([JSON.stringify({report_date:document.body.dataset.reportDate||'',exported_at:new Date().toISOString(),items:values()},null,2)],{type:'application/json;charset=utf-8'});
  const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='有色汇总观点_'+(document.body.dataset.reportDate||'未命名')+'.json';link.click();setTimeout(function(){URL.revokeObjectURL(link.href)},1000);
  status.textContent='观点 JSON 已导出';
});
document.getElementById('importViews').addEventListener('click',function(){file.value='';file.click()});
file.addEventListener('change',async function(){
  if(!file.files.length)return;
  try{
    const data=JSON.parse(await file.files[0].text());
    if(!Array.isArray(data.items))throw new Error('缺少 items 数组');
    const byKey={};data.items.forEach(function(item){if(item&&item.key)byKey[item.key]=item});
    render(defaults.map(function(item){return Object.assign({},item,byKey[item.key]||{})}));
    persist('导入内容已保存到本机');
  }catch(e){status.textContent='导入失败：'+e.message}
});
document.getElementById('resetViews').addEventListener('click',function(){
  if(!confirm('恢复全部默认观点？本机编辑内容将被覆盖。'))return;
  localStorage.removeItem(KEY);localStorage.removeItem(CORE_KEY);render(defaults);persist('全部观点已恢复默认');
});
})();
