(function(){
const colors=['#183b4e','#9c762c','#b34d46','#16836f','#397a96','#7c4dff','#a65d7a','#6d7b36','#d08138','#555b66'];
const panels=[...document.querySelectorAll('[data-live]')];
const rendered=new WeakSet();
function draw(panel,data){
  if(rendered.has(panel))return;
  rendered.add(panel);
  panel.innerHTML='';
  const grid=document.createElement('div');grid.className='live-grid';panel.appendChild(grid);
  data.charts.forEach(function(c){
    const card=document.createElement('section');card.className='live-chart';
    const head=document.createElement('div');head.className='live-chart-head';
    const title=document.createElement('h3');title.textContent=c.title;
    const latest=document.createElement('span');latest.textContent=(c.latest||'日期待核')+(c.unit?' · '+c.unit:'');
    head.append(title,latest);card.appendChild(head);
    const box=document.createElement('div');box.className='live-canvas';
    const canvas=document.createElement('canvas');box.appendChild(canvas);card.appendChild(box);grid.appendChild(card);
    const usesRight=c.datasets.some(d=>/比值|右轴/.test(d.label));
    const datasets=c.datasets.map(function(d,i){
      const out={label:d.label,data:d.data,borderColor:colors[i%colors.length],backgroundColor:colors[i%colors.length],borderWidth:1.5,pointRadius:0,spanGaps:true,tension:.12};
      if(/比值|右轴/.test(d.label))out.yAxisID='y1';
      return out;
    });
    const scales={x:{ticks:{maxTicksLimit:7,font:{size:10}},grid:{color:'#e8e2d8'}},y:{type:'linear',position:'left',ticks:{font:{size:10}},grid:{color:'#e8e2d8'}}};
    if(usesRight)scales.y1={type:'linear',position:'right',ticks:{font:{size:10}},grid:{drawOnChartArea:false}};
    new Chart(canvas,{type:'line',data:{labels:c.labels,datasets:datasets},options:{responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:'index',intersect:false},plugins:{legend:{display:c.datasets.length>1,position:'bottom',labels:{boxWidth:12,font:{size:10}}}},scales:scales}});
  });
}
function showError(message){
  panels.forEach(function(p){p.innerHTML='<div class="live-error">'+message+'</div>'});
  document.getElementById('liveStamp').textContent='动态数据读取失败 · 管线将在下次刷新时重试';
}
fetch('data/live_charts.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json()}).then(function(data){
  if(!data.panels)throw new Error('动态图数据为空');
  const count=Object.values(data.panels).reduce(function(n,p){return n+p.charts.length},0);
  document.getElementById('liveStamp').textContent='图表更新至 '+data.latest+' · '+count+'张实时图';
  const renderOne=function(p){const panel=data.panels[p.dataset.live];if(panel)draw(p,panel);else p.textContent='该图位等待数据';};
  if('IntersectionObserver' in window){
    const observer=new IntersectionObserver(function(entries){entries.forEach(function(e){if(e.isIntersecting){renderOne(e.target);observer.unobserve(e.target)}})},{rootMargin:'700px 0px'});
    panels.forEach(function(p){observer.observe(p)});
  }else panels.forEach(renderOne);
}).catch(function(e){showError('实时数据读取失败（'+e.message+'），请稍后重试。')});
})();
