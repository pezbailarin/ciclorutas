// Ciclorutas — ui
(function (namespace) {
    "use strict";
    const uiPaths = {"map-edit": '<path d="M11 19 9 18l-6 3V6l6-3 6 3 6-3v8M9 3v15m6-12v8"/><path d="m13 21 1-4 5-5a1.8 1.8 0 0 1 2.5 2.5l-5 5-3.5 1.5ZM18 13l2.5 2.5"/>',"map": "<path d=\"m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15\"/>", "refresh": "<path d=\"M3 12a9 9 0 0 1 15.4-6.4L21 8M21 3v5h-5M21 12a9 9 0 0 1-15.4 6.4L3 16M3 21v-5h5\"/>", "trash": "<path d=\"M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6m4-6v6\"/>", "camera": "<path d=\"M3 7h4l2-3h6l2 3h4v13H3z\"/><circle cx=\"12\" cy=\"13\" r=\"4\"/>", "pin": "<path d=\"M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0z\"/><circle cx=\"12\" cy=\"10\" r=\"2.5\"/>", "note": "<rect x=\"5\" y=\"3\" width=\"14\" height=\"18\" rx=\"2\"/><path d=\"M9 8h6m-6 4h6m-6 4h4\"/>", "clock": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M12 7v5l3 2\"/>", "mountain": "<path d=\"m2 19 7-12 4 7 3-5 6 10z\"/>", "download": "<path d=\"M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4\"/>", "plus": "<path d=\"M12 5v14M5 12h14\"/>", "heat": "<path d=\"M12 22c-5 0-8-3-8-7 0-4 3-6 5-9 0 3 2 4 2 4 3-3 3-6 2-8 5 4 7 9 7 13 0 4-3 7-8 7z\"/>", "left": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M9 4v16\"/>", "right": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M15 4v16\"/>", "profile": "<path d=\"M3 18h18M3 14l5-7 4 5 5-8 4 5\"/>", "speed": "<path d=\"M5 16a7 7 0 1 1 14 0\"/><path d=\"M12 13l4-4\"/><path d=\"M7 16h.01M17 16h.01\"/>", "heart": "<path d=\"M12 20s-7-4.35-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.65-7 10-7 10z\"/><path d=\"M8 12h2l1.2-2.3L13 14h2.2\"/>", "cadence": "<circle cx=\"12\" cy=\"12\" r=\"3\"/><path d=\"M12 2v3m0 14v3M2 12h3m14 0h3M4.9 4.9l2.1 2.1m10 10 2.1 2.1m0-14.2L17 7m-10 10-2.1 2.1\"/>", "fire": "<path d=\"M12 3c1.5 2 .5 3.5-.2 4.7-.7 1.1-1.2 2-.7 3.3.3.8 1 1.5 1.9 1.8-.2-1.8.5-3.2 2-4.6 1.8 1.5 3 3.8 3 6.2a6 6 0 1 1-12 0c0-2.5 1.1-4.1 2.6-5.7.4 1.3 1.1 2.2 2 2.8-.2-1.9.6-3.9 1.4-5.5z\"/>"};
    function uiIcon(name){const n=document.createElementNS("http://www.w3.org/2000/svg","svg");n.setAttribute("class","ui-icon");n.setAttribute("viewBox","0 0 24 24");n.setAttribute("aria-hidden","true");n.innerHTML=uiPaths[name]||"";return n;}
    const $ = id => document.getElementById(id);
    const el = (tag, text = '', className = '') => {
      const node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== '') node.textContent = text;
      return node;
    };

    uiPaths.locate = '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>';
    uiPaths.pencil = '<path d="m14 5 5 5M4 20l5-1L21 7l-4-4L5 15z"/>';
    uiPaths.compare = '<path d="M4 4v15m0-14h14l-4-4m4 4-4 4M20 20V5m0 14H6l4-4m-4 4 4 4"/>';

    Object.assign(uiPaths,{
      undo:'<path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12"/>',
      redo:'<path d="m15 14 5-5-5-5m5 5H10a6 6 0 0 0 0 12"/>',
      reverse:'<path d="M4 8h16l-4-4m4 4-4 4M20 16H4l4-4m-4 4 4 4"/>',
      roundtrip:'<path d="M4 8h13a4 4 0 0 1 0 8H4m4-4-4 4 4 4"/><path d="M4 5v6"/>',
      circuit:'<path d="M20 10a8 8 0 1 0-3 8M20 4v6h-6"/>',
      search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
      close:'<path d="m6 6 12 12M18 6 6 18"/>'
    });

    // Name editing and bicycle assignment are independent operations.
    function routeHeader({name, date, bikePicker, saveName, assignBike, maxNameLength=250}) {
      const header=el('div','','activity-header');
      const meta=el('div','','activity-meta name-actions');
      const dateNode=el('span',date||'Sin fecha','subtitle detail-date');
      meta.append(dateNode);if(bikePicker)meta.append(bikePicker.wrap);
      const read=el('button','','activity-name');read.type='button';
      read.setAttribute('aria-label','Editar nombre de la ruta');read.title='Editar nombre';
      const label=el('span',name,'activity-name-text');read.append(label,uiIcon('pencil'));
      const form=el('form','','activity-name-form');form.hidden=true;
      const input=el('textarea');input.rows=2;input.maxLength=maxNameLength;input.required=true;
      input.setAttribute('aria-label','Nombre de la ruta');
      const buttons=el('div','','activity-edit-actions');
      const cancel=el('button','Cancelar'),save=el('button','Guardar','primary');
      cancel.type='button';save.type='submit';buttons.append(cancel,save);form.append(input,buttons);
      const error=el('div','','activity-edit-error');error.setAttribute('role','alert');error.hidden=true;
      if(date!==null||bikePicker)header.append(meta);header.append(read,form,error);
      let busy=false, editing=false, currentBike=bikePicker?.selectNode.value;
      function showError(message){error.textContent=message||'';error.hidden=!message;}
      function sync(){read.disabled=busy;input.disabled=busy;save.disabled=busy;cancel.disabled=busy;bikePicker?.setDisabled(busy||editing);}
      function finish(){editing=false;form.hidden=true;read.hidden=false;sync();read.focus();}
      read.onclick=()=>{if(busy)return;showError('');editing=true;input.value=label.textContent;read.hidden=true;form.hidden=false;sync();input.focus();input.select();};
      cancel.onclick=()=>{showError('');finish();};
      form.onsubmit=async event=>{
        event.preventDefault();if(busy||!editing)return;
        if(!input.value.trim()){showError('Introduce un nombre para la ruta.');input.focus();return;}
        if(input.value.trim()===label.textContent){finish();return;}
        busy=true;showError('');sync();
        try{await saveName(input);label.textContent=input.value;finish();}
        catch(e){showError(e.message||'No se pudo guardar el nombre.');}
        finally{busy=false;sync();if(header.isConnected)(editing?input:read).focus();}
      };
      input.addEventListener('keydown',event=>{
        if(event.isComposing||event.keyCode===229)return;
        if(event.key==='Escape'){event.preventDefault();if(!busy)cancel.click();}
        else if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();if(!busy)form.requestSubmit();}
      });
      if(bikePicker)bikePicker.selectNode.addEventListener('change',async()=>{
        const value=bikePicker.selectNode.value;if(value===currentBike||busy||editing)return;
        busy=true;showError('');sync();
        try{await assignBike(value);currentBike=value;}
        catch(e){bikePicker.setValue(currentBike);showError(e.message||'No se pudo cambiar la bicicleta.');}
        finally{busy=false;sync();}
      });
      return header;
    }

    function askConfirm(message, danger=false, acceptLabel=null){
      const dialog=$('confirmDialog');if(dialog.open)return Promise.resolve(false);
      $('confirmMessage').textContent=message;$('confirmAccept').className=danger?'danger':'primary';
      $('confirmAccept').textContent=acceptLabel||(danger?'Eliminar':'Confirmar');dialog.returnValue='cancel';
      return new Promise(resolve=>{dialog.addEventListener('close',()=>resolve(dialog.returnValue==='accept'),{once:true});dialog.showModal();});
    }
    function askRouteCopyName(sourceName,title='Guardar como nueva ruta'){
      const dialog=$('planCopyDialog'),form=$('planCopyForm'),input=$('planCopyName');
      if(dialog.open)return Promise.resolve(null);
      $('planCopyTitle').textContent=title;input.value=sourceName.slice(0,192)+' (copia)';dialog.returnValue='cancel';
      $('planCopyCancel').onclick=()=>dialog.close('cancel');
      form.onsubmit=e=>{e.preventDefault();if(!input.value.trim()){input.setCustomValidity('Introduce un nombre');input.reportValidity();return;}dialog.close('accept');};
      input.setCustomValidity('');input.oninput=()=>input.setCustomValidity('');
      return new Promise(resolve=>{dialog.addEventListener('close',()=>resolve(dialog.returnValue==='accept'?input.value.trim():null),{once:true});dialog.showModal();input.focus();input.select();});
    }
    Object.assign(namespace, { uiPaths, uiIcon, $, el, askConfirm, routeHeader, askRouteCopyName });
})(globalThis.Ciclorutas ||= {});
