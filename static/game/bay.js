// Sprite coordinates in the original illustration. Keep the simulation's hit boxes.
(() => {
  const art = window.RippleArt;
  const crops = {
    apartments:[0,0,1774,224], cafe:[0,224,835,219], muni:[835,224,939,219],
    cityhall:[0,443,674,198], hospital:[674,443,316,198],
    school:[990,443,383,198], offices:[1373,443,401,198], vault:[0,641,1774,246]
  };
  const build = art.buildScene;
  art.buildScene = () => {
    const scene = document.createElement('template');
    scene.innerHTML = build();
    const svg = scene.content.firstElementChild;
    svg.querySelector('defs').insertAdjacentHTML('afterend',
      '<image href="/static/game/bay.webp" width="1600" height="385" preserveAspectRatio="none"/>');
    const sky = svg.querySelector('image');
    while (sky.nextElementSibling && sky.nextElementSibling.getAttribute('fill') !== 'url(#gearth)') {
      sky.nextElementSibling.remove();
    }
    sky.nextElementSibling.setAttribute('fill','#231e27');
    for (const [id, crop] of Object.entries(crops)) {
      const room = svg.querySelector('#'+id);
      const {x,y,w,h} = art.ROOMS[id];
      const overlays = [...room.querySelectorAll('.plate,.decotag,.hl,#faretext,#policyboard,#ledgertext')];
      room.innerHTML = `<svg x="${x-3}" y="${y-4}" width="${w+6}" height="${h+8}"
        viewBox="${crop.join(' ')}" preserveAspectRatio="none" overflow="hidden">
        <image width="1774" height="887" href="/static/game/rooms.webp"/></svg>`;
      if(id==='vault'){
        room.insertAdjacentHTML('beforeend', `<defs><radialGradient id="lightPool">
          <stop stop-color="#98fff9" stop-opacity=".55"/><stop offset="1" stop-color="#00eadc" stop-opacity="0"/>
        </radialGradient></defs><ellipse class="glow" cx="840" cy="1117" rx="220" ry="92" fill="url(#lightPool)"/>`);
      }
      room.append(...overlays);
    }
    return svg.outerHTML;
  };
  art.decor = () => '';

  // Slow overlapping sine chords, with a sparse bell melody. No network or autoplay.
  const play = document.querySelector('#music'), volume = document.querySelector('#volume');
  let ctx, master, timer, bar = 0;
  const score = [[50,57,61,66,76],[45,52,59,64,73],[47,54,57,62,69],[43,50,57,59,74],
                 [50,57,64,66,73],[49,56,59,64,71],[47,54,61,62,78],[43,50,57,62,76]];
  function phrase(){
    score[bar++ % score.length].forEach((key,i) => {
      const t = ctx.currentTime + [0,.34,.82,1.55,3.25][i];
      const osc = ctx.createOscillator(), env = ctx.createGain();
      osc.frequency.value = 440 * 2 ** ((key-69)/12);
      env.gain.setValueAtTime(0,t);
      env.gain.linearRampToValueAtTime(i===4?.048:.09,t+(i===4?.09:1.9));
      env.gain.exponentialRampToValueAtTime(.0001,t+9);
      osc.connect(env).connect(master);
      osc.start(t); osc.stop(t+9);
    });
  }
  volume.oninput = () => master?.gain.setTargetAtTime(volume.value/100,ctx.currentTime,.05);
  play.onclick = () => {
    if (!ctx) {
      ctx = new AudioContext();
      master = ctx.createGain();
      master.gain.value = volume.value/100;
      master.connect(ctx.destination);
      ctx.resume();
      phrase(); timer = setInterval(phrase,6500);
    } else {
      clearInterval(timer);
      master.gain.setTargetAtTime(0,ctx.currentTime,.06);
      const old = ctx;
      setTimeout(()=>old.close(),400);
      ctx = master = null;
    }
    play.setAttribute('aria-pressed',String(!!ctx));
    play.textContent = ctx ? 'Ⅱ Pause music' : '♫ Bay lullaby';
  };
})();

// Keep the same figure during travel, selection and rest.
(() => {
  const art = window.RippleArt, original = art.makeCitizen;
  const ids = ['daniel','leo','maya','priya','ruth','tomas'];
  art.makeCitizen = (id,mood,scale) => {

    const i = ids.indexOf(id);
    if(i<0) return original(id,mood,scale);
    return `
      <g class="figure">
        <rect x="-25" y="-101" width="50" height="101" fill="transparent"/>
        <ellipse cy="-1" rx="25" ry="6" fill="#1f1112" opacity=".48"/>
        <ellipse class="selring" cy="-2" rx="30" ry="8" stroke="#ffdc87" stroke-width="3" fill="none"/>
        <svg x="-27" y="-103" width="54" height="104" viewBox="${i*181} 0 181 362" overflow="hidden">
          <image href="/static/game/residents.webp" width="1086" height="362"/>
        </svg>
        ${mood==='worried'?'<text x="26" y="-68" fill="#fff" stroke="#952d21" stroke-width="3" paint-order="stroke" font-size="20">!</text>':''}
      </g>`;
  };
})();
