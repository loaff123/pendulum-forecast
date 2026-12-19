// All coordinates are computed from the cached trajectories, in degrees.
const plots = (() => {
  const blue = '#2b59e4', orange = '#ed5724', ink = '#222c3e', muted = '#5a677b';
  const byId = id => document.getElementById(id);
  const f = x => +x.toFixed(2);
  const polar = (angle, radius) => {
    const a = angle * Math.PI / 180;
    return [f(Math.sin(a) * radius), f(Math.cos(a) * radius)];
  };
  const arc = (a, b, r) => `M${polar(a,r)}A${r} ${r} 0 0 ${a > b ? 1 : 0} ${polar(b,r)}`;
  const txt = (x, y, value, anchor = 'middle', fill = muted, size = 12, weight = 500) =>
    `<text x="${x}" y="${y}" text-anchor="${anchor}" font-weight="${weight}" font-size="${size}" fill="${fill}">${value}</text>`;
  const rule = (x1, y1, x2, y2, color = '#dfe4eb', dash = '') =>
    `<path d="M${x1},${y1}L${x2},${y2}" stroke="${color}" stroke-dasharray="${dash}"/>`;

  function dial() {
    let markup = `<path d="${arc(-60,60,228)}" stroke="#a6b2c3" fill="none" stroke-dasharray="3 4"/>
      <path d="${arc(-60,60,258)}" stroke="#8594a8" fill="none"/>`;
    for (let a = -60; a <= 60; a++) {
      if (a % 15 === 0) {
        const [x,y] = polar(a,284);
        markup += `<text x="${x}" y="${y}">${String(a).replace('-', '−')}°</text>`;
      }
      const major = a % 5 === 0;
      markup += `<path d="M${polar(a,258)}L${polar(a,a%15===0 ? 244 : major ? 248 : 253)}"
        stroke="${major ? '#657387' : '#98a8bb'}" stroke-width="${major ? 1.35 : 1}"/>`;
    }
    byId('dial').innerHTML = markup;
  }

  function swing(which, angle) {
    byId(which+'-arm').setAttribute('transform',`rotate(${-angle})`);
    byId(which+'-sector').setAttribute('d',arc(0,angle,228)+'L0,0Z');
  }

  // Match the nth complete positive lobe with the nth, even after a full cycle of drift.
  function peaks(values) {
    const points = [];
    let start = -1;
    for (let i=1; i<values.length; i++) {
      if (values[i-1]<=0 && values[i]>0) start=i;
      if (start>=0 && values[i]<=0) {
        const lobe = values.slice(start,i);
        const height = Math.max(...lobe);
        const t = (start + (lobe.indexOf(height)+lobe.lastIndexOf(height))/2) / 100;
        points.push([t,height]);
        start=-1;
      }
    }
    return points;
  }

  let cursor;
  function chart(id, series, {zh, trial, times, limit, bottom= -limit}) {
    const svg = byId(id);
    const w = svg.clientWidth, h = svg.clientHeight;
    // The browser may defer layout inside a newly opened <details>.
    if (w < 80 || h < 60) return;
    const small = w<540, primary = id==='angle-chart';
    const left = id==='lag' ? 46 : small ? 30 : 40;
    const top = primary ? 31 : 10, right = w - (small ? 12 : 17), base = h-28;
    const sx = (right-left)/60, sy = (base-top)/(limit-bottom), zero = top+limit*sy;
    const x = t => f(left + t*sx), cut = x(20);
    const y = angle => f(zero - angle*sy);
    const size = small ? 10 : 12;
    let html = `<rect x="${cut}" y="${top}" width="${right-cut}" height="${base-top}" fill="#f2f6ff"/>`;
    for (let i=0; i<=60; i+=small ? 20:10) {
      html += rule(x(i),top,x(i),base,'#e3e7ef');
      html += txt(x(i),base+21,i+(zh?'秒':'s'),'middle',i===20 ? blue:muted,size,i===20?700:500);
    }
    const ticks = primary && !small ? 4 : 2;
    for (let i=0; i<=ticks; i++) {
      const a = bottom+i*(limit-bottom)/ticks;
      html += rule(left,y(a),right,y(a),a===0 ? '#b5c0d0':'#dde4ee',a===0 ? '':'3 3');
      html += txt(left-7,y(a)+4,String(a).replace('-','−')+(id==='lag'?'':'°'),'end',muted,size);
    }
    const lawColor = (id==='lag' || id==='error-chart') ? '#6355bd' : blue;
    // Draw the measured curve last so it remains visible where trajectories agree.
    series.forEach((values,index) => {
      const d = values.map((v,i) => (i?'L':'M')+x(times[i])+','+y(v)).join('');
      const stroke = index===0 ? lawColor : orange;
      const width = id==='peaks'||id==='lag' ? 2 : small ? 1.0 : 1.6;
      const lineId = id==='error-chart' ? 'error-line' : id+'-'+index;
      html += `<path id="${lineId}" data-zero="${zero}" data-scale="${sy}" d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linejoin="round"/>`;
    });
    html += rule(cut,primary ? 6 : top,cut,base,blue,'4 3');
    if (primary) {
      const before = trial===0 ? (zh?'拟合':'Fit') : (zh?'前 20 秒':'First 20 s');
      const after = zh?'预测':'Forecast';
      html += '<g id="before-label">'+txt(cut-9,17,before,'end',muted,size,600)+'</g>';
      html += '<g id="after-label">'+txt(cut+(small?5:9),17,after,'start',blue,size,650)+'</g>';
      html += `<g id="cursor">
        <path stroke="${ink}" stroke-width="1.6" d="M0 21V${base}"/>
        <circle id="cursor-model" r="4.7" stroke="${blue}" stroke-width="2" fill="white"/>
        <circle id="cursor-sensor" r="3.6" stroke="white" stroke-width="1.2" fill="${orange}"/>
        <circle cy="${base}" r="6.4" fill="${ink}" stroke="white" stroke-width="1.8"/>
        <g id="time-chip"><rect y="0" x="-32" width="64" height="23" rx="6" fill="${ink}"/>
          ${txt(0,16,'','middle','white',12,600)}</g></g>`;
      const scrub = byId('scrub');
      scrub.style.left = left+'px';
      scrub.style.width = (right-left)+'px';
      cursor = (time, measured, model) => {
        const now = x(time);
        const chipX = Math.max(29, Math.min(w-29, now));
        const beforeWidth = trial===0 ? 30 : 75;
        byId('before-label').style.visibility = chipX+36>cut-beforeWidth && chipX-36<cut ? 'hidden':'';
        byId('after-label').style.visibility = chipX+36>cut && chipX-36<cut+(small?47:65) ? 'hidden':'';
        byId('cursor').setAttribute('transform',`translate(${now} 0)`);
        byId('cursor-model').setAttribute('cy',y(model));
        byId('cursor-sensor').setAttribute('cy',y(measured));
        byId('time-chip').setAttribute('transform',`translate(${chipX-now} 0)`);
        byId('time-chip').querySelector('text').textContent=time.toFixed(2)+(zh?' 秒':' s');
      };
    }
    svg.innerHTML = html;
  }

  function redraw({measured,model,times,zh,trial}) {
    const common = {times,zh,trial};
    chart('angle-chart',[model, measured],{...common,limit:trial===1 ? 60 : 40});
    if (byId('errors').checked) {
      const errors = model.map((v,i)=>v-measured[i]);
      const limit = Math.max(10,10*Math.ceil(Math.max(...errors.map(Math.abs))/10));
      chart('error-chart',[errors],{...common,limit});
    }
    if (byId('diagnostics').open) {
      const actual = peaks(measured), forecast = peaks(model);
      const pairs = actual.slice(0,forecast.length);
      const lag = pairs.map(([t],i)=>1000*(forecast[i][0]-t));
      const options = {...common,times:pairs.map(p=>p[0])};
      chart('peaks',[pairs.map((_,i)=>forecast[i][1]),pairs.map(p=>p[1])],
        {...options,limit:trial===1?60:40,bottom:0});
      chart('lag',[lag],{...options,limit:Math.max(50,50*Math.ceil(Math.max(...lag.map(Math.abs))/50))});
    }
  }
  dial();
  return {redraw, move(time,measured,model) {
    swing('sensor',measured);
    swing('model',model);
    cursor?.(time, measured, model);
  }};
})();
