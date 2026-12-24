/* AI: DRAGGABLE_UI — browser-local floating panels, bounded to viewport, independent of graph positions. */
(function(){'use strict';
const ids=['pm-side','topbar','legend','pm-minimap','pm-portal','zoom-ctl','panel','glow','pm-side-toggle'];
const key='pm-floating-layout-v1';let saved={};try{saved=JSON.parse(stored(key,'{}'))||{};}catch{}
function save(){saveLocal(key,JSON.stringify(saved));}
function clamp(e,x,y){const r=e.getBoundingClientRect();return [Math.max(4,Math.min(x,innerWidth-Math.min(r.width,innerWidth-8)-4)),Math.max(4,Math.min(y,innerHeight-Math.min(r.height,innerHeight-8)-4))];}
function place(e,x,y){const [a,b]=clamp(e,x,y);e.classList.add('pm-floating');e.style.left=a+'px';e.style.top=b+'px';if(e.id==='pm-portal')e.classList.toggle('pm-portal-below',b<innerHeight/2);return [a,b];}
function restore(e){const p=saved[e.id];if(!p||!Array.isArray(p.xy)||!p.xy.every(Number.isFinite)||e.getClientRects().length===0)return;if(Number.isFinite(p.w))e.style.width=Math.max(24,Math.min(p.w,innerWidth-16))+'px';if(Number.isFinite(p.h)&&e.id==='pm-side')e.style.height=Math.max(150,Math.min(p.h,innerHeight-16))+'px';place(e,...p.xy);}
function attach(e){if(!e)return;let h=e.querySelector(':scope > .pm-drag-handle');if(h)return;
  if(e.id==='pm-side-toggle')h=e;else if(e.tagName==='DETAILS'){h=e.querySelector('summary');if(!h)return;h.title='Click to expand · drag to move';}else{h=document.createElement('span');h.className='pm-drag-handle';h.textContent='⠿ '+({'pm-side':'Меню','topbar':'Инструменты','legend':'Легенда','pm-minimap':'Мини-карта','pm-portal':'Портал','zoom-ctl':'Масштаб','panel':'Карточка','glow':'Свечение'}[e.id]||'');h.title='Перетащите панель · стрелки на клавиатуре';h.tabIndex=0;h.setAttribute('role','button');e.prepend(h);}
  if(h.dataset.pmDrag){restore(e);return;}h.dataset.pmDrag='1';
  function record(){const r=e.getBoundingClientRect();saved[e.id]={xy:[r.left,r.top],w:r.width,...(e.id==='pm-side'?{h:r.height}:{})};save();}
  h.addEventListener('keydown',ev=>{const d={ArrowLeft:[-16,0],ArrowRight:[16,0],ArrowUp:[0,-16],ArrowDown:[0,16]}[ev.key];if(!d)return;ev.preventDefault();const r=e.getBoundingClientRect();e.style.width=r.width+'px';if(e.id==='pm-side')e.style.height=r.height+'px';place(e,r.left+d[0],r.top+d[1]);record();});
  h.addEventListener('pointerdown',ev=>{if(ev.button!==0)return;const r=e.getBoundingClientRect(),sx=ev.clientX,sy=ev.clientY;let moved=false;ev.stopPropagation();h.setPointerCapture?.(ev.pointerId);
    function move(v){const dx=v.clientX-sx,dy=v.clientY-sy;if(!moved&&Math.hypot(dx,dy)<4)return;moved=true;e.style.width=r.width+'px';if(e.id==='pm-side')e.style.height=r.height+'px';place(e,r.left+dx,r.top+dy);}
    function end(){h.removeEventListener('pointermove',move);h.removeEventListener('pointerup',end);h.removeEventListener('pointercancel',end);if(moved){record();if(h===e||h.tagName==='SUMMARY')h.addEventListener('click',v=>{v.preventDefault();v.stopImmediatePropagation();},{capture:true,once:true});}}
    h.addEventListener('pointermove',move);h.addEventListener('pointerup',end);h.addEventListener('pointercancel',end);
  });
  restore(e);
}
function setup(){for(const id of ids)attach(document.getElementById(id));}
function reset(){saved={};save();for(const id of ids){const e=document.getElementById(id);if(e){e.classList.remove('pm-floating','pm-portal-below');for(const p of ['top','left','width','height'])e.style.removeProperty(p);}}if(META&&!CLEARED)fit();}
setup();const side=document.getElementById('pm-side');if(side)new MutationObserver(()=>attach(side)).observe(side,{childList:true,attributes:true,attributeFilter:['hidden']});
window.addEventListener('resize',()=>{for(const id of ids){const e=document.getElementById(id);if(e)restore(e);}});
// Inspector is initially hidden; restore its saved location when opened.
const panel=document.getElementById('panel');new MutationObserver(()=>{if(panel.style.display!=='none'&&!panel.classList.contains('pm-floating'))restore(panel);}).observe(panel,{attributes:true,attributeFilter:['style']});
window.PMLayout={reset,restore,setup};
const controls=document.getElementById('topbar'), resetBtn=document.createElement('button');resetBtn.textContent='Сброс панелей';resetBtn.title='Вернуть меню, легенду и мини-карту на исходные позиции';resetBtn.onclick=reset;controls.insertBefore(resetBtn,document.getElementById('clearBtn'));
const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.checked=stored('pm-semantic-color','0')==='1';label.className='pm-color-toggle';label.append(check,document.createTextNode(' Цвет связей'));check.onchange=()=>{saveLocal('pm-semantic-color',check.checked?'1':'0');document.body.classList.toggle('pm-semantic-color',check.checked);};controls.insertBefore(label,document.getElementById('clearBtn'));
const nodeReset=document.createElement('button');nodeReset.textContent='Сброс позиций узлов';nodeReset.onclick=()=>window.PMResetNodeLayout?.();controls.insertBefore(nodeReset,document.getElementById('clearBtn'));
})();
