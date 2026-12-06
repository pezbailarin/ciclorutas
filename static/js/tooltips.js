// Ciclorutas — tooltips
(function (namespace) {
    "use strict";
    function installTooltips(){
      const buttonTooltip = document.createElement('div');
      buttonTooltip.className = 'instant-tooltip';
      buttonTooltip.hidden = true;
      buttonTooltip.id = 'instant-button-tooltip';
      buttonTooltip.setAttribute('role', 'tooltip');
      document.body.append(buttonTooltip);
      let tooltipButton = null, tooltipTimer = null, tooltipShown = null;
      // A single themed tooltip for static and dynamically generated controls.
      function normalizeTooltip(node) {
        if (!(node instanceof Element)) return;
        if (node.hasAttribute('title') && node.tagName.toLowerCase() !== 'title') {
          const value = node.getAttribute('title');
          if (value) node.setAttribute('data-tooltip', value);
          else node.removeAttribute('data-tooltip');
          node.removeAttribute('title');
        }
        if (node.tagName.toLowerCase() === 'svg') {
          const title = Array.from(node.children).find(c => c.localName === 'title');
          if (title) {
            const text = title.textContent;
            if (text) { node.setAttribute('data-tooltip', text); if (!node.hasAttribute('aria-label')) node.setAttribute('aria-label', text); }
            title.remove();
          }
        }
      }
      function scanTooltips(root) {
        if (!(root instanceof Element)) return;
        normalizeTooltip(root);
        root.querySelectorAll('[title], svg').forEach(normalizeTooltip);
      }
      scanTooltips(document.body);
      new MutationObserver(records => {
        for (const record of records) {
          if (record.type === 'attributes') normalizeTooltip(record.target);
          else {
            if (record.target instanceof SVGElement) normalizeTooltip(record.target.closest('svg'));
            record.addedNodes.forEach(scanTooltips);
          }
        }
      }).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['title']});
      function tooltipTarget(node) {
        return node instanceof Element ? node.closest('[data-tooltip]') : null;
      }
      function hideButtonTooltip() {
        clearTimeout(tooltipTimer); tooltipTimer = null;
        if (tooltipShown) {
          const ids=(tooltipShown.getAttribute('aria-describedby')||'').split(/\s+/).filter(id=>id&&id!==buttonTooltip.id);
          if(ids.length) tooltipShown.setAttribute('aria-describedby',ids.join(' '));
          else tooltipShown.removeAttribute('aria-describedby');
        }
        tooltipButton = tooltipShown = null;
        buttonTooltip.hidden = true;
        if(buttonTooltip.parentNode!==document.body) document.body.append(buttonTooltip);
      }
      function showButtonTooltip(button) {
        if (!button.isConnected || !button.dataset.tooltip || tooltipButton!==button || !button.getClientRects().length) return;
        const dialog=button.closest('dialog[open]');
        (dialog||document.body).append(buttonTooltip);
        tooltipShown=button;
        buttonTooltip.textContent=button.dataset.tooltip;
        buttonTooltip.hidden=false;
        const ids=new Set((button.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean));ids.add(buttonTooltip.id);button.setAttribute('aria-describedby',[...ids].join(' '));
        const r=button.getBoundingClientRect(),w=buttonTooltip.offsetWidth,h=buttonTooltip.offsetHeight;
        buttonTooltip.style.left=Math.max(8,Math.min(r.left+(r.width-w)/2,innerWidth-w-8))+'px';
        buttonTooltip.style.top=(r.bottom+h+8<=innerHeight?r.bottom+6:Math.max(8,r.top-h-6))+'px';
      }
      function scheduleButtonTooltip(button) {
        if(tooltipButton===button)return;
        hideButtonTooltip();
        if(!button)return;
        tooltipButton=button;
        document.dispatchEvent(new Event('ciclorutas:tooltip-priority'));
        tooltipTimer=setTimeout(()=>showButtonTooltip(button),400);
      }
      // Hybrid devices may report a coarse primary pointer despite an attached mouse.
      const hoverPointer=e=>e.pointerType!=='touch'&&e.buttons===0;
      const trackHover=e=>{if(hoverPointer(e))scheduleButtonTooltip(tooltipTarget(e.target));};
      document.addEventListener('pointerover',trackHover,true);
      document.addEventListener('pointermove',trackHover,true);
      document.addEventListener('pointerout',e=>{if(hoverPointer(e)&&tooltipTarget(e.target)!==tooltipTarget(e.relatedTarget))hideButtonTooltip();},true);
      // Some desktop projection modes deliver compatibility mouse events only.
      const mouseHover=e=>!e.sourceCapabilities?.firesTouchEvents&&e.buttons===0;
      document.addEventListener('mousemove',e=>{if(mouseHover(e))scheduleButtonTooltip(tooltipTarget(e.target));},true);
      document.addEventListener('mouseout',e=>{if(mouseHover(e)&&tooltipTarget(e.target)!==tooltipTarget(e.relatedTarget))hideButtonTooltip();},true);
      document.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible'))scheduleButtonTooltip(tooltipTarget(e.target));});
      document.addEventListener('focusout',hideButtonTooltip);
      document.addEventListener('pointerdown',hideButtonTooltip,true);
      document.addEventListener('click',e=>{const target=tooltipTarget(e.target);if(!target?.classList.contains('stats-zone-label'))return;if(tooltipShown===target){hideButtonTooltip();return;}hideButtonTooltip();tooltipButton=target;showButtonTooltip(target);});
      document.addEventListener('scroll',hideButtonTooltip,{passive:true,capture:true});
      document.addEventListener('keydown',e=>{if(e.key==='Escape')hideButtonTooltip();});
      window.addEventListener('resize',hideButtonTooltip);
      window.addEventListener('blur',hideButtonTooltip);
      namespace.hideButtonTooltip = hideButtonTooltip;
      namespace.hasButtonTooltip = () => tooltipButton !== null;
    }
    Object.assign(namespace, { installTooltips });
})(globalThis.Ciclorutas ||= {});
