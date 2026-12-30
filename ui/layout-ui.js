/* AI: FIXED_DOCK — one accessible, stationary menu; existing graph settings are unchanged. */
(function(){'use strict';
const $=id=>document.getElementById(id), make=(tag,id)=>{const e=document.createElement(tag);if(id)e.id=id;return e;};
const header=make('header','pm-header'), dock=make('nav','pm-dock');
dock.setAttribute('aria-label','Инструменты карты / Map tools');
const toggle=$('pm-side-toggle'), crumb=$('crumb'), side=$('pm-side'), controls=$('topbar');
header.append(toggle,crumb);document.body.append(header,dock);
function section(label,open,...items){const d=make('details');d.className='pm-section';d.open=open;const s=make('summary');s.textContent=label;d.append(s,...items);return d;}
const lang=stored('pm-language','ru'), tr=(ru,en)=>lang==='en'?en:ru;
const label=make('label'),check=make('input');check.type='checkbox';check.checked=stored('pm-semantic-color','0')==='1';label.className='pm-color-toggle';label.append(check,document.createTextNode(tr(' Цвет связей',' Edge colors')));check.onchange=()=>{saveLocal('pm-semantic-color',check.checked?'1':'0');document.body.classList.toggle('pm-semantic-color',check.checked);};
const reset=make('button');reset.textContent=tr('Сброс позиций узлов','Reset node positions');reset.onclick=()=>window.PMResetNodeLayout?.();
const view=section(tr('Карта и навигация','Map & navigation'),true,controls);
const display=section(tr('Вид и масштаб','View & zoom'),false,$('zoom-ctl'),label,$('glow'),reset,$('pm-minimap'));
dock.append(view,side,display,$('legend'),$('pm-portal'));
dock.hidden=side.hidden;
// Old pm-floating-layout-v1 preferences remain untouched, but are no longer applied.
// Closing the dock never clears map, node, source or browser preferences.
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!dock.hidden&&!document.querySelector('dialog[open]')&&!document.body.classList.contains('pm-presentation')){toggle.click();toggle.focus();}});
window.addEventListener('resize',()=>{if(META&&!CLEARED)fit();});
if(META&&!CLEARED)fit();
})();
