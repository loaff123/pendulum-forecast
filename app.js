(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const {trials, time: times, params: p} = trajectories;
  const laws = ['none','linear','quadratic'];
  const labels = ['No drag','Linear drag','Quadratic drag'];
  const zhLabels = ['无阻力','线性阻力','二次阻力'];
  const cutoff = times.indexOf(20), last = times.length - 1;
  const example = times.indexOf(37.50);
  let index = example, trial = 0, law = 'none', zh = false;
  let running = false, started, firstFrame, request;
  const translatable = [...document.querySelectorAll('[data-zh]')].map(el => [el,el.textContent]);
  const label = (en,cn) => zh ? cn : en;
  const degrees = x => (Math.abs(x)<0.005 ? 0 : x).toFixed(2).replace('-', '−')+'°';

  function mae(data, name) {
    let total = 0;
    for (let i = cutoff; i <= last; i++) total += Math.abs(data[name][i]-data.measured[i]);
    return total / (last-cutoff+1);
  }
  const scores = trials.map(t => Object.fromEntries(laws.map(name => [name,mae(t,name)])));

  function move(i) {
    index = Math.min(last,Math.max(0,i));
    const measured = trials[trial].measured[index], predicted = trials[trial][law][index];
    $('scrub').value = index;
    $('time').textContent = times[index].toFixed(2) + label(' s',' 秒');
    $('scrub').setAttribute('aria-valuetext',$('time').textContent);
    const before = trial===0 ? label('Fit','拟合') : label('Independent','独立实验');
    $('phase').textContent = index < cutoff ? before : label('Forecast','预测');
    $('phase').classList.toggle('early',index < cutoff);
    $('measured').textContent = degrees(measured);
    $('predicted').textContent = degrees(predicted);
    $('difference').textContent = degrees(Math.abs(predicted-measured));
    plots.move(times[index],measured,predicted);
  }

  function redraw() {
    plots.redraw({measured:trials[trial].measured,model:trials[trial][law],times,zh,trial});
    move(index);
    const score = scores[trial];
    const best = laws.reduce((a,b) => score[a]<score[b]?a:b);
    const name = (zh?zhLabels:labels)[laws.indexOf(best)];
    $('mae').textContent = degrees(score[law]);
    $('verdict').textContent = law===best
      ? label(`Lowest in trial ${trial+1}. No drag misses by ${degrees(score.none)}.`,
              `本次实验误差最小。无阻力模型误差为 ${degrees(score.none)}。`)
      : label(`${name} brings the error down to ${degrees(score[best])}.`,
              `${name}模型将误差降至 ${degrees(score[best])}。`);
    const intro = document.querySelector('.intro');
    $('trial').parentElement.style.setProperty('--trial-top',intro.offsetHeight+parseFloat(getComputedStyle(intro).marginBottom)+13+'px');
  }

  function motionButton() {
    const description = running ? label('Pause','暂停') : label('Play','播放');
    $('toggle').setAttribute('aria-label',description);
    $('toggle').title = description + label(' (Space)','（空格键）');
    $('toggle').classList.toggle('playing',running);
  }
  function stop() {
    cancelAnimationFrame(request);
    running = false;
    motionButton();
  }
  function start(i) {
    stop();
    running = true;
    motionButton();
    firstFrame = i;
    move(i);
    started = performance.now();
    function tick(now) {
      move(firstFrame+Math.max(0,Math.floor((now-started)/10)));
      if (index === last) stop();
      else request = requestAnimationFrame(tick);
    }
    request = requestAnimationFrame(tick);
  }
  function toggle() {
    if (running) stop();
    else start(index === last ? 0 : index);
  }
  function select(t, name, i) {
    stop();
    trial=t;
    law=name;
    index=i;
    $('trial').value=trial;
    document.querySelector('input[value="'+law+'"]').checked=true;
    redraw();
  }
  function reset() {
    $('errors').checked=false;
    $('errors-panel').hidden=true;
    $('diagnostics').open=$('methods').open=false;
    select(0,'none',example);
  }

  function language(chinese) {
    zh = chinese;
    document.documentElement.lang = label('en','zh-Hans');
    document.title = label('Pendulum prediction · Can 20 seconds predict the next 40?', '单摆预测 · 用 20 秒的数据，能预测接下来的 40 秒吗？');
    translatable.forEach(([el,en])=>{el.textContent = label(en,el.dataset.zh);});
    $('en').setAttribute('aria-pressed',!zh);
    $('zh').setAttribute('aria-pressed',zh);
    for (const [id,en,cn] of [
      ['pendulum','Measured and predicted pendulum angles','实测和预测的摆角'],
      ['trial','Trial','实验编号'],['scrub','Time in seconds','时间（秒）'],
      ['reset','Reset','重置'],['angle-chart','Angle in degrees over 60 seconds','60 秒内的角度变化'],
      ['error-chart','Signed error','有符号误差'],['peaks','Peak angles','峰值角度'],['lag','Peak delay','峰值延迟']
    ]) $(id).setAttribute('aria-label',label(en,cn));
    $('reset').title=label('Reset to 37.50 s (R)','重置至 37.50 秒（R）');
    $('predict').title=label('Replay from 20 seconds (P)','从第 20 秒开始播放（P）');
    const parameters = `k = ${p.k.toFixed(5)} s⁻², b = ${p.b.toFixed(5)} s⁻¹, c = ${p.c.toFixed(5)} rad⁻¹`;
    $('method-copy').innerHTML = label(
      `<p><b>Measured motion.</b> The solid dot follows a rotary sensor sampled 100 times a second. All three runs use the same 0.236 m pendulum with a small paper baffle. Right is positive. The opening frame is trial 1 at 37.50 s.</p>
       <p><b>Simulated motion.</b> The ring follows θ″ = −k sin θ − D(ω), with D equal to 0, bω or c|ω|ω. Assuming g ≈ 9.799 m/s² gives a starting k of g/L. The fitted ratio corresponds to an effective length of ${(p.g/p.k).toFixed(4)} m. Motion alone cannot determine g and L separately.</p>
       <p><b>Fit and forecast.</b> Bounded least squares uses trial 1 from 0 up to, but excluding, 20 s. Both damped models share one fitted k with the baseline. All coefficients then stay fixed. Each trial starts at its own measured angle and velocity at 0 s and runs without correction. Only trials 2 and 3 are independent repeats.</p>
       <p><b>Cached results.</b> SciPy integrated the equations in radians and seconds. This page replays those solutions in degrees. ${parameters}. The difference is absolute, averaged over 4,000 samples from 20.00 to 59.99 s for the forecast score.</p>
       <p><b>When timing slips.</b> In trial 2 the linear model reaches a higher peak about 0.23 s late. By 40.12 s the two bobs are on opposite sides. This condition alone cannot establish the best law for other pendulums. <button id="inspect">Inspect this moment</button></p>
       <p><b>Controls.</b> Drag the chart to seek. Space plays or pauses, P replays the forecast, R resets, and the arrow keys step by 0.01 s. Hold Shift with an arrow to move one second.</p>`,
      `<p><b>实测运动。</b>实心点表示旋转传感器的读数，采样频率为 100 赫兹。三次实验均使用长 0.236 米、带小纸挡板的单摆。向右为正方向。打开页面时显示实验 1 在 37.50 秒的状态。</p>
       <p><b>模拟运动。</b>圆环表示方程 θ″ = −k sin θ − D(ω) 的计算结果。阻力项 D 分别为 0、bω 或 c|ω|ω。假定 g ≈ 9.799 米/秒²，以 g/L 作为 k 的初值。拟合得到的比值对应的有效摆长约为 ${(p.g/p.k).toFixed(4)} 米。仅凭运动轨迹无法分别确定 g 和 L。</p>
       <p><b>拟合与预测。</b>仅用实验 1 在 0 至 20 秒（不含 20 秒）的数据进行有界最小二乘拟合。三个模型共用同一个 k。之后所有系数保持不变。每次实验只用自身 0 秒时的实测角度和角速度初始化，此后不再校正。实验 2 和 3 为独立重复实验。</p>
       <p><b>预计算结果。</b>使用 SciPy 以弧度和秒为单位积分，页面以度为单位回放。${parameters}。差值取绝对值，预测误差取 20.00 至 59.99 秒共 4,000 个采样点的平均绝对差。</p>
       <p><b>预测失准的例子。</b>实验 2 中，线性阻力模型预测的峰值偏高，且滞后约 0.23 秒。到 40.12 秒时，两个摆球已在支点两侧。本实验无法确定其他条件下最优的阻力模型。<button id="inspect">查看这一时刻</button></p>
       <p><b>操作。</b>拖动图表可调整时间。空格键播放或暂停，P 键回放预测，R 键重置，左右方向键每次移动 0.01 秒。按住 Shift 并使用方向键可移动一秒。</p>`);
    $('inspect').onclick = () => {
      $('errors').checked=true;
      $('errors-panel').hidden=false;
      $('diagnostics').open=true;
      select(1,'linear',4012);
      $('toggle').focus({preventScroll:true});
      document.querySelector('.experiment').scrollIntoView();
    };
    motionButton();
    redraw();
  }

  $('trial').onchange = e => select(Number(e.target.value),law,index);
  document.querySelectorAll('[name=law]').forEach(r => r.onchange = () => select(trial,r.value,index));
  $('en').onclick = () => language(false);
  $('zh').onclick = () => language(true);
  $('predict').onclick = () => start(cutoff);
  $('toggle').onclick = toggle;
  $('reset').onclick = reset;
  $('scrub').onpointerdown = stop;
  $('scrub').oninput = e => {stop();move(+e.target.value);};
  $('errors').onchange = () => {
    $('errors-panel').hidden = !$('errors').checked;
    redraw();
  };
  $('diagnostics').ontoggle = redraw;
  document.addEventListener('visibilitychange',()=>{if(document.hidden) stop();});
  document.addEventListener('keydown',e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.tagName==='SELECT') return;
    const key = e.key.toLowerCase();
    if (key==='r') reset();
    else if (key==='p') start(cutoff);
    else if (key===' ' && !e.target.closest('button:not(#predict),a,summary,[type=radio],[type=checkbox]')) toggle();
    else if (['arrowleft','arrowright'].includes(key) && e.target.type!=='radio') {
      stop();
      move(index+(key==='arrowleft'?-1:1)*(e.shiftKey?100:1));
    } else return;
    e.preventDefault();
  });
  language(false);
  const observer = new ResizeObserver(redraw);
  for (const part of ['.intro', '#angle-chart', '#peaks']) observer.observe(document.querySelector(part));
  document.fonts.ready.then(redraw);
})();
