(()=>{ if(window.top===window) return;
  const st=document.createElement('style'); st.textContent=`.tapfx{position:fixed;z-index:99999;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:rgba(255,255,255,.35);border:2px solid rgba(255,255,255,.8);pointer-events:none;animation:tapfx .55s ease-out forwards}@keyframes tapfx{from{transform:scale(.4);opacity:1}to{transform:scale(1.5);opacity:0}}`;
  addEventListener('DOMContentLoaded',()=>document.head.appendChild(st));
  addEventListener('pointerdown',e=>{const d=document.createElement('div');d.className='tapfx';d.style.left=e.clientX+'px';d.style.top=e.clientY+'px';document.body.appendChild(d);setTimeout(()=>d.remove(),600)},true);
})();
