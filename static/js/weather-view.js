// Ciclorutas — weather-view
(function (namespace) {
    "use strict";
    const { el } = namespace;
    const windDir=d=>['N','NE','E','SE','S','SO','O','NO'][Math.round(d/45)%8];
    const weatherNum=n=>Number.isFinite(n)?n.toLocaleString('es-ES',{maximumFractionDigits:1}):'—';
    function weatherIcon(code){
      const sun='<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>';
      const cloud='<path d="M6 17h12a4 4 0 0 0 0-8h-1a6 6 0 0 0-11-1A4.5 4.5 0 0 0 6 17z"/>';
      const partly='<path d="M7 2v2M2 7h2M3 3l1.5 1.5M11 3l-1 1M4 11a4 4 0 0 1 6-5"/><path d="M7 18h11a4 4 0 0 0 0-8h-1a5 5 0 0 0-9 1H7a3.5 3.5 0 0 0 0 7z"/>';
      const rain='<path d="m8 19-1 3m6-3-1 3m6-3-1 3"/>';
      const snow='<path d="M8 19v4m-2-2h4m6-2v4m-2-2h4"/>';
      let label='Estado del cielo no disponible', color='temp', path='<path d="M9 14V5a3 3 0 0 1 6 0v9a5 5 0 1 1-6 0zM12 8v9"/>';
      if(code===0){label='Despejado';color='sun';path=sun;}
      else if(code===1||code===2){label=code===1?'Mayormente despejado':'Parcialmente nuboso';color='sun';path=partly;}
      else if(code===3){label='Nublado';color='cloud';path=cloud;}
      else if([45,48].includes(code)){label='Niebla';color='cloud';path=cloud+'<path d="M4 20h16M7 23h10"/>';}
      else if([51,53,55,56,57].includes(code)){label='Llovizna'+([56,57].includes(code)?' helada':'');color='rain';path=cloud+rain;}
      else if([61,63,65,66,67,80,81,82].includes(code)){label=[80,81,82].includes(code)?'Chubascos':[66,67].includes(code)?'Lluvia helada':'Lluvia';color='rain';path=cloud+rain;}
      else if([71,73,75,77,85,86].includes(code)){label='Nieve';color='rain';path=cloud+snow;}
      else if([95,96,99].includes(code)){label=code===95?'Tormenta':'Tormenta con granizo';color='storm';path=cloud+'<path d="m13 15-4 4h4l-2 4"/>';}
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('class','weather-condition weather-condition-'+color);svg.setAttribute('role','img');svg.setAttribute('aria-label',label);svg.innerHTML='<title>'+label+'</title>'+path;return svg;
    }
    function windArrow(w,compass=false){const a=el('span',w.speed<1?'·':'↑','weather-arrow');a.style.transform=`rotate(${w.direction+180}deg)`;if(compass)a.classList.add('compass-arrow');return a;}
    Object.assign(namespace, { windDir, weatherNum, weatherIcon, windArrow });
})(globalThis.Ciclorutas ||= {});
