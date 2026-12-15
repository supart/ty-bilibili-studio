'use strict';
// Original vector shapes, sampled at frame time. Like, coin, favorite, then follow.
window.paintTriple = function paintTriple(ctx, t, actions, fontFamily, duration) {
  const clamp = x => Math.max(0, Math.min(1, x));
  const smooth = x => clamp(x) ** 2 * (3 - 2 * clamp(x));
  const unit = ctx.getTransform().a;
  const c=ctx,tau=Math.PI*2,ink='#062334',white='#f3fffd';
  const ring=(x,y,r,color,w=0,portion=1)=>{
    c.beginPath();c.arc(x,y,r,-Math.PI/2,tau*portion-Math.PI/2);
    if(w){c.strokeStyle=color;c.lineWidth=w;c.stroke()}
    else{c.fillStyle=color;c.fill()}
  };
  const stroke=(path,col,w)=>{
    c.lineWidth=w;c.strokeStyle=col;c.stroke(new Path2D(path));
  };
  const fill=(path,col)=>{c.fillStyle=col;c.fill(new Path2D(path))};
  function thumb(col,beat){
    c.save();c.translate(0,2-9*beat);c.rotate(-.28*beat);
    fill('M-19 -13 Q-7 -20 -4 -37 Q-3 -44 3 -44 C16 -44 16 -29 11 -15 L31 -15 Q45 -14 41 0 L33 28 Q31 36 20 36 L-5 36 L-19 32 Z',col);
    fill('M-41 -9 Q-41 -14 -36 -14 H-30 Q-25 -14 -25 -9 V32 Q-25 37 -30 37 H-36 Q-41 37 -41 32 Z',col);
    c.restore();
  }
  function coin(col,flip,beat){
    c.save();c.translate(0,-19*beat);c.rotate(-.16*beat);
    const w=Math.abs(Math.cos(tau*flip));
    if(w<.96){c.save();c.scale(.12+w*.92,1);ring(-3,0,41,col);c.restore()}
    c.scale(Math.max(.075,w),1);
    ring(0,0,40,col,6);
    // Hand-drawn 币 mark. No secondary font dependency.
    stroke('M-20 -17 Q1 -17 20 -22 M-19 17 V-6 H19 V14 Q19 18 13 17 M0 -18 V24',col,6.5);
    c.restore();
  }
  function follow(col,progress,beat){
    c.save();c.translate(-12,0);ring(0,-19,18,col);
    fill('M-33 30 C-32 12 -21 4 0 4 C19 4 30 13 32 30 Q32 35 26 35 H-27 Q-33 35 -33 30',col);
    c.translate(42,-7);c.scale(1+.26*beat,1+.26*beat);
    if(progress<.5){
      c.rotate(progress*Math.PI*.7);c.scale(1-progress*1.65,1-progress*1.65);
      stroke('M-14 0 H14 M0 -14 V14',col,6.8);
    }else{
      const p=smooth((progress-.5)*2);
      c.setLineDash([Math.max(.1,51*p),55]);
      stroke('M-14 -1 L-3 10 L17 -13',col,7.4);c.setLineDash([]);
    }
    c.restore();
  }
  function favorite(col,progress,beat){
    c.save();c.rotate(-.27*beat);c.scale(1+.13*beat,1+.13*beat);
    c.beginPath();
    for(let j=0;j<10;j++){
      const angle=j*Math.PI/5-Math.PI/2,r=j%2?19:42;
      const x=Math.cos(angle)*r,y=Math.sin(angle)*r;
      if(j===0)c.moveTo(x,y);else c.lineTo(x,y);
    }
    c.closePath();c.strokeStyle=col;c.lineWidth=6;c.stroke();
    if(progress>0){c.save();c.globalAlpha*=progress;c.fillStyle=col;c.fill();c.restore()}
    c.restore();
  }
  c.save();c.lineJoin='round';c.lineCap='round';
  const end=smooth((duration-.77-t)/.56);
  if(end===0){c.restore();return}
  c.globalAlpha*=end;
  for(let i=0;i<actions.length-1;i++){
    const k=actions[i],j=actions[i+1],p=smooth((t-k.hit-.03)/(j.hit-k.hit));
    c.save();c.globalAlpha*=smooth((t-j.appear)/.42);
    const x=k.x+80,dx=j.x-k.x-160;
    stroke(`M${x} ${k.y} h${dx}`,'#d4ffff52',2);
    if(p>0){
      stroke(`M${x} ${k.y} h${dx*p}`,k.color,3);
      if(p<1)ring(x+dx*p,k.y,5,white);
    }
    c.restore();
  }
  actions.forEach(({x,y,color,label,hit,appear},i)=>{
    if(t<appear)return;
    const inside=clamp((t-appear)/.5),a=t-hit,on=smooth((a+.025)/.18);
    const beat=Math.sin(Math.PI*clamp((a+.025)/.46))**2;
    const grow=1-(1-inside)**3+.12*Math.sin(inside*Math.PI);
    const scale=grow*(1+.115*beat-.07*Math.sin(Math.PI*clamp((a+.13)/.135))**2);
    c.save();c.translate(x,y+(1-smooth(inside))*31);c.globalAlpha*=smooth(inside/.64);
    if(a>0&&a<.76){
      const q=a/.76;
      c.save();c.globalAlpha*=(1-q)**1.5;
      ring(0,0,71+54*(1-(1-q)**2),color,3*(1-q)+.4);
      for(let j=0;j<10;j++){
        const angle=j*tau/10+i*.44-.31,r=78+(j%3*10+45)*q;
        c.save();c.rotate(angle);c.translate(r,0);
        if(j%2===0)ring(0,0,3.7*(1-q)+1,white);
        else stroke('M-3 0 H9',color,4);
        c.restore();
      }
      c.restore();
    }
    c.save();c.scale(scale*.88,scale*.88);
    c.shadowBlur=19*unit;c.shadowColor='#000b';c.shadowOffsetY=5*unit;
    ring(0,0,70,'#021c2adc');c.shadowColor='transparent';
    ring(0,0,71,'#d6fffa99',2.5);
    const charge=smooth((a+.45)/.53);
    if(charge>0)ring(0,0,74,color,4,charge);
    if(on>0){
      c.save();c.globalAlpha*=on;
      c.shadowColor=color+'73';c.shadowBlur=(11+18*beat)*unit;
      ring(0,0,67,color);c.restore();
    }
    const col=on>.48?ink:white;
    if(label==='点赞')thumb(col,beat);
    else if(label==='投币')coin(col,smooth((a+.04)/.52),beat);
    else if(label==='收藏')favorite(col,smooth((a+.025)/.3),beat);
    else follow(col,smooth((a+.025)/.38),beat);
    c.restore();
    c.shadowColor='#000e';c.shadowBlur=8*unit;c.shadowOffsetY=2*unit;
    c.font=`600 34px "${fontFamily}",sans-serif`;c.textAlign='center';c.textBaseline='middle';
    c.fillStyle=on>.5?color:white;c.fillText(label,0,112);
    c.restore();
  });
  c.restore();
};
