/* Walker Jhol · prédio 3D (three.js r128).
   Desenha o prédio da empresa em corte, com um andar para cada função, e os robôs andando,
   sentando nas mesas para operar, estudando no laboratório e descansando no terraço.
   Recebe o estado do motor por Predio3D.sync(S) e avisa cliques por opts.onSelect(id). */
(function(){
'use strict';
const FH=4, W=30, D=12, X0=-W/2, X1=W/2, LIFT_X=13.4, DOOR_X=11.1;
const ANDARES=[
  {n:'01',nome:'Térreo',tipo:'terreo'},
  {n:'02',nome:'Central de dados',tipo:'dados'},
  {n:'03',nome:'Laboratório',tipo:'lab'},
  {n:'04',nome:'Estagiários',tipo:'cargo',cargo:0},
  {n:'05',nome:'Analista Jr.',tipo:'cargo',cargo:1},
  {n:'06',nome:'Analista',tipo:'cargo',cargo:2},
  {n:'07',nome:'Analista Sr.',tipo:'cargo',cargo:3},
  {n:'08',nome:'Especialista',tipo:'cargo',cargo:4},
  {n:'09',nome:'Sênior',tipo:'cargo',cargo:5},
  {n:'10',nome:'Gerência · Testnet',tipo:'cargo',cargo:6},
  {n:'11',nome:'Diretoria · Real',tipo:'cargo',cargo:7},
  {n:'12',nome:'Terraço',tipo:'terraco'},
];
const DESC={terreo:'Recepção e entrada',dados:'Telões de mercado: quem espera o clima certo fica aqui',lab:'Centro de treinamento: os bots estudam o histórico',
  terraco:'Descanso entre operações',cargo:'Mesa de operações'};
const DESK_X=[-12.6,-10.2,-7.8,-5.4,-3.0,-0.6,1.8,4.2,6.6,9.0];
const DESK_Z=[-2.3,1.2];   // fileira de trás e da frente
const AISLE_Z=3.4;          // corredor por onde andam até o elevador
const MARCA='BASE 1';
const MAINS=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT','XRPUSDT','DOGEUSDT'];

let T, scene, camera, renderer, controls, el, overlay, listEl, opts, H;
let S=null, selId=null, hoverFloor=-1, built=false;
const robots=new Map();
const desks={};           // andar -> [{x, mon:{canvas,ctx,tex,mat}, occ:null}]
const chartScreens=[];    // {ctx,tex,canvas,slot,andar}
const tvs=[];             // {ctx,tex,canvas,andar}
let radarScr=null, climaScr=null, poolTex=null, poolCtx=null, poolCanvas=null;
const edges=[];           // por andar: materiais das bordas douradas
const slabs=[];
const blink=[];           // luzes que piscam
const confetes=[];        // partículas de comemoração
const carros=[];          // trânsito na avenida
let fly=null, newsIdx=0, newsT=0, panelRot=0, panelT=0, tvT=0, monT=0;

// ------------------------------------------------------------------ util
const rnd=(a,b)=>a+Math.random()*(b-a);
const yOf=i=>i*FH;
function lambert(c,o={}){ return new T.MeshLambertMaterial(Object.assign({color:c},o)); }
function basic(c,o={}){ return new T.MeshBasicMaterial(Object.assign({color:c},o)); }
function box(w,h,d,mat,x,y,z,parent){ const m=new T.Mesh(new T.BoxGeometry(w,h,d),mat); m.position.set(x,y,z); (parent||scene).add(m); return m; }
function canvasTex(w,h){ const c=document.createElement('canvas'); c.width=w; c.height=h; const ctx=c.getContext('2d'); const tex=new T.CanvasTexture(c); tex.anisotropy=4; return {canvas:c,ctx,tex}; }
function plane(w,h,mat,x,y,z,ry,parent){ const m=new T.Mesh(new T.PlaneGeometry(w,h),mat); m.position.set(x,y,z); if(ry) m.rotation.y=ry; (parent||scene).add(m); return m; }
const F='"Inter", system-ui, sans-serif', M='"JetBrains Mono", ui-monospace, monospace', P='"Pixelify Sans", "Courier New", monospace';

function drawCandles(ctx,x,y,w,h,arr){
  if(!arr||!arr.length) return;
  let lo=Infinity,hi=-Infinity; for(const k of arr){ lo=Math.min(lo,k[2]); hi=Math.max(hi,k[1]); }
  const pad=(hi-lo)*.1||hi*.001; lo-=pad; hi+=pad;
  const cw=w/arr.length, Y=v=>y+h-(v-lo)/(hi-lo)*h;
  ctx.strokeStyle='rgba(120,140,220,.15)'; ctx.lineWidth=1;
  for(let i=1;i<4;i++){ ctx.beginPath(); ctx.moveTo(x,y+i*h/4); ctx.lineTo(x+w,y+i*h/4); ctx.stroke(); }
  arr.forEach((k,i)=>{ const up=k[3]>=k[0]; ctx.fillStyle=up?'#3ddc97':'#ff6b7a'; const cx=x+i*cw+cw/2;
    ctx.fillRect(cx-0.75,Y(k[1]),1.5,Math.max(1,Y(k[2])-Y(k[1])));
    const bw=Math.max(2,cw*.62); ctx.fillRect(cx-bw/2,Math.min(Y(k[0]),Y(k[3])),bw,Math.max(1.5,Math.abs(Y(k[0])-Y(k[3])))); });
  const ly=Y(arr[arr.length-1][3]); ctx.setLineDash([5,4]); ctx.strokeStyle='rgba(255,204,77,.8)'; ctx.beginPath(); ctx.moveTo(x,ly); ctx.lineTo(x+w,ly); ctx.stroke(); ctx.setLineDash([]);
}

// ------------------------------------------------------------------ construção
function buildSky(){
  const s=canvasTex(16,512), g=s.ctx.createLinearGradient(0,0,0,512);
  g.addColorStop(0,'#060816'); g.addColorStop(.55,'#141a44'); g.addColorStop(.8,'#2b2d6a'); g.addColorStop(1,'#4a3a6e');
  s.ctx.fillStyle=g; s.ctx.fillRect(0,0,16,512); scene.background=s.tex;
  scene.fog=new T.Fog(0x141a3c,90,260);
}
function windowTex(){
  const t=canvasTex(64,128); t.ctx.fillStyle='#0d1126'; t.ctx.fillRect(0,0,64,128);
  for(let y=4;y<124;y+=8) for(let x=4;x<60;x+=8) if(Math.random()<.35){ t.ctx.fillStyle=Math.random()<.8?'rgba(255,214,140,.85)':'rgba(150,200,255,.8)'; t.ctx.fillRect(x,y,4,5); }
  t.tex.wrapS=t.tex.wrapT=T.RepeatWrapping; return t.tex;
}
function buildCity(){
  box(600,0.2,600,lambert('#0b0e1c'),0,-0.1,0);
  box(600,0.05,14,lambert('#151827'),0,0.03,22);           // avenida
  for(let x=-280;x<280;x+=10) box(4,0.02,0.3,basic('#c9b978'),x,0.07,22);
  box(60,0.15,6,lambert('#2a2d3d'),0,0.08,12);             // calçada
  const wt=[windowTex(),windowTex(),windowTex()];
  for(let i=0;i<70;i++){
    const a=Math.random()*Math.PI*2, r=rnd(60,170), x=Math.cos(a)*r, z=Math.sin(a)*r-40;
    if(Math.abs(x)<30&&z>-20) continue;
    const w=rnd(8,22), h=rnd(15,80), d=rnd(8,20);
    const tex=wt[i%3].clone(); tex.needsUpdate=true; tex.repeat.set(Math.round(w/6),Math.round(h/10));
    box(w,h,d,new T.MeshBasicMaterial({map:tex,color:'#9aa3c8'}),x,h/2,z);
  }
  // trânsito: carros andando nas duas mãos, com faróis e lanternas
  const cores=['#e53950','#2f80ff','#f5f7fb','#1c2030','#ffb020','#19c39a','#8f5cff','#9aa3b5'];
  const farol=basic('#fff6d8'), lanterna=basic('#ff2b3c'), vidro=basic('#16223a');
  for(let k=0;k<14;k++){
    const g=new T.Group(), mao=k%2?1:-1, c=cores[k%cores.length], len=rnd(3.4,4.4);
    box(len,0.7,1.8,glossyCarro(c),0,0.55,0,g); box(len*0.55,0.6,1.6,glossyCarro(c),-0.15*mao,1.15,0,g);
    box(len*0.5,0.45,1.62,vidro,-0.15*mao,1.15,0,g);
    for(const z of [-0.6,0.6]){ box(0.06,0.18,0.3,farol,mao*len/2,0.6,z,g); box(0.06,0.16,0.3,lanterna,-mao*len/2,0.6,z,g); }
    const luz=new T.Mesh(new T.CircleGeometry(1.6,16),new T.MeshBasicMaterial({color:'#fff2c0',transparent:true,opacity:0.12,depthWrite:false}));
    luz.rotation.x=-Math.PI/2; luz.position.set(mao*(len/2+1.6),0.08,0); g.add(luz);
    g.rotation.y=0; g.position.set(rnd(-150,150),0,mao>0?19.6:24.4); scene.add(g);
    carros.push({g,v:mao*rnd(9,17)});
  }
  // postes de luz na calçada
  for(let x=-60;x<=60;x+=12){
    box(0.18,5.2,0.18,lambert('#2b3040'),x,2.6,14.6); box(1.4,0.12,0.25,lambert('#2b3040'),x+0.6,5.2,14.6);
    box(0.5,0.12,0.4,basic('#fff1c4'),x+1.1,5.12,14.6);
    const halo=new T.Mesh(new T.CircleGeometry(2.6,20),new T.MeshBasicMaterial({color:'#ffe9a8',transparent:true,opacity:0.10,depthWrite:false}));
    halo.rotation.x=-Math.PI/2; halo.position.set(x+1.1,0.1,15.6); scene.add(halo);
  }
}
function glossyCarro(c){ return new T.MeshPhongMaterial({color:c,shininess:110,specular:0x888888}); }
function stepCarros(dt){ for(const c of carros){ c.g.position.x+=c.v*dt; if(c.g.position.x>160) c.g.position.x=-160; if(c.g.position.x<-160) c.g.position.x=160; } }
function textPlane(lines,w,h,opt={}){
  const t=canvasTex(opt.cw||512,opt.ch||Math.round(512*h/w));
  const c=t.ctx; c.fillStyle=opt.bg||'#10132a'; c.fillRect(0,0,t.canvas.width,t.canvas.height);
  if(opt.border){ c.strokeStyle=opt.border; c.lineWidth=6; c.strokeRect(6,6,t.canvas.width-12,t.canvas.height-12); }
  c.textAlign='center'; c.textBaseline='middle';
  lines.forEach((l,i)=>{ c.font=l.f; c.fillStyle=l.c; c.fillText(l.t,t.canvas.width/2,l.y*t.canvas.height); });
  t.tex.needsUpdate=true;
  return new T.MeshBasicMaterial({map:t.tex});
}
function plant(x,y,z,parent){
  box(0.6,0.6,0.6,lambert('#7a4a2a'),x,y+0.3,z,parent);
  const m=new T.Mesh(new T.SphereGeometry(0.55,10,8),lambert('#2f9b5b')); m.position.set(x,y+1.05,z); m.scale.y=1.3; (parent||scene).add(m);
}
// materiais das mesas compartilhados (mais leve para o celular)
let DM=null;
function deskMats(){ return DM||(DM={top:lambert('#9a6a42'),topG:lambert('#6b4325'),fr:lambert('#71492c'),frG:lambert('#4e301a'),leg:lambert('#2a2a30'),
  st:lambert('#30343e'),mon:lambert('#1b1e26'),kb:lambert('#d9dbe2')}); }
function addDesk(andar,x,z,y,gold,sc){
  sc=sc||1; const k=deskMats(), g=new T.Group(); g.position.set(x,y,z); g.scale.setScalar(sc); scene.add(g);
  box(2.15,0.1,1.1,gold?k.topG:k.top,0,0.78,0,g);
  box(2.05,0.7,0.06,gold?k.frG:k.fr,0,0.4,0.54,g);   // frente da mesa (esconde as pernas)
  box(0.08,0.75,1.0,k.leg,-1.0,0.38,0,g); box(0.08,0.75,1.0,k.leg,1.0,0.38,0,g);
  // computador do bot, ao lado dele, com a tela virada para fora
  box(0.07,0.42,0.07,k.st,0.5,1.02,0.12,g);
  box(1.02,0.64,0.05,k.mon,0.5,1.42,0.15,g);
  const mon=canvasTex(256,160); mon.ctx.fillStyle='#0a0d1c'; mon.ctx.fillRect(0,0,256,160); mon.tex.needsUpdate=true;
  const mat=new T.MeshBasicMaterial({map:mon.tex});
  plane(0.94,0.58,mat,0.5,1.42,0.18,0,g);
  box(0.5,0.03,0.2,k.kb,-0.35,0.85,0.25,g);   // teclado
  box(0.12,0.03,0.18,k.kb,0.05,0.85,0.25,g);  // mouse
  // plaquinha com o nome do bot na frente da mesa
  const pl=canvasTex(512,96); pl.ctx.fillStyle=gold?'#3b2615':'#5c3a22'; pl.ctx.fillRect(0,0,512,96); pl.tex.needsUpdate=true;
  plane(1.3,0.24,new T.MeshBasicMaterial({map:pl.tex}),0,0.52,0.58,0,g);
  cadeiraGamer(x-0.42*sc,y+0.17,z-0.82*sc-0.08,(desks[andar]||[]).length+andar);
  (desks[andar]=desks[andar]||[]).push({cx:x,x:x-0.42*sc,z:z-0.82*sc,mon:Object.assign(mon,{mat}),plate:pl,gold,occ:null});
}
// cadeira gamer atrás de cada mesa (peças e materiais compartilhados: leve para o celular)
let CG=null;
const CORES_CG=['#ff3b5c','#2ee6ff','#3ddc97','#b26bff','#ffcc4d','#ff8a3d'];
function cadeiraGamer(x,y,z,k){
  if(!CG){ CG={preto:new T.MeshPhongMaterial({color:'#15161c',shininess:60,specular:0x333333}),
    cor:CORES_CG.map(c=>new T.MeshPhongMaterial({color:c,shininess:80})),
    assento:new T.BoxGeometry(0.72,0.14,0.66),encosto:new T.BoxGeometry(0.7,1.15,0.14),faixa:new T.BoxGeometry(0.16,1.0,0.02),
    cabeca:new T.BoxGeometry(0.42,0.2,0.1),haste:new T.CylinderGeometry(0.05,0.05,0.32,8),base:new T.CylinderGeometry(0.34,0.34,0.05,5),
    braco:new T.BoxGeometry(0.08,0.06,0.46)}; }
  const g=new T.Group(); g.position.set(x,y,z); scene.add(g); const cor=CG.cor[k%CG.cor.length];
  const add=(geo,mat,px,py,pz)=>{ const m=new T.Mesh(geo,mat); m.position.set(px,py,pz); g.add(m); return m; };
  add(CG.base,CG.preto,0,0.05,0); add(CG.haste,CG.preto,0,0.24,0);
  add(CG.assento,CG.preto,0,0.44,0);
  add(CG.encosto,CG.preto,0,1.02,-0.36).rotation.x=-0.08;
  add(CG.faixa,cor,0,1.0,-0.28).rotation.x=-0.08;
  add(CG.cabeca,cor,0,1.5,-0.33);
  add(CG.braco,cor,-0.4,0.66,0); add(CG.braco,cor,0.4,0.66,0);
  return g;
}
// andares que recebem mais gente (laboratório e primeiros cargos): 3 fileiras de 14 mesas = 42 lugares
const DENSO_X=Array.from({length:14},(_,k)=>-13.3+k*1.75), DENSO_Z=[-3.7,-0.9,1.9];
function mesas(i,y,gold){
  const a=ANDARES[i], denso=a.tipo==='lab'||(a.tipo==='cargo'&&a.cargo<=2);
  if(denso){ for(const z of DENSO_Z) DENSO_X.forEach(x=>addDesk(i,x,z,y,gold,0.78)); }
  else for(const z of DESK_Z) DESK_X.forEach(x=>addDesk(i,x,z,y,gold));
}
function bebedouro(x,y,z){
  box(0.55,1.0,0.55,lambert('#e6e8ee'),x,y+0.65,z);
  const jug=new T.Mesh(new T.CylinderGeometry(0.22,0.22,0.5,14),new T.MeshPhongMaterial({color:'#7cc8ff',transparent:true,opacity:0.75,shininess:120}));
  jug.position.set(x,y+1.4,z); scene.add(jug);
  box(0.12,0.08,0.08,basic('#3a7bd5'),x,y+0.95,z+0.3);
}
function deskPlate(dk,b){
  const c=dk.plate.ctx; c.fillStyle=dk.gold?'#3b2615':'#5c3a22'; c.fillRect(0,0,512,96);
  c.strokeStyle='#3fd8ff'; c.lineWidth=4; c.strokeRect(4,4,504,88);
  if(b){ c.fillStyle='#f3e2b8'; c.font=`700 46px ${F}`; c.textAlign='center'; c.textBaseline='middle';
    c.fillText(`${b.name} · ${H.DEPTS[b.dept]?H.DEPTS[b.dept].name.split(' ')[0]:''}`,256,50); }
  dk.plate.tex.needsUpdate=true;
}
function chartScreen(andar,x,y,w,h,slot){
  box(w+0.2,h+0.2,0.1,lambert('#1b1e26'),x,y,-D/2+0.18);
  const s=canvasTex(640,Math.round(640*h/w)); const mat=new T.MeshBasicMaterial({map:s.tex});
  plane(w,h,mat,x,y,-D/2+0.24); chartScreens.push(Object.assign(s,{andar,slot})); return s;
}
function tvScreen(andar,x,y,z,w,h,ry){
  const g=new T.Group(); g.position.set(x,y,z); g.rotation.y=ry||0; scene.add(g);
  box(w+0.2,h+0.2,0.12,lambert('#111318'),0,0,0,g);
  const s=canvasTex(640,Math.round(640*h/w)); plane(w,h,new T.MeshBasicMaterial({map:s.tex}),0,0,0.07,0,g);
  tvs.push(Object.assign(s,{andar})); return s;
}
function buildFloor(i){
  const a=ANDARES[i], y=yOf(i), terr=a.tipo==='terraco', dir=a.cargo===7, ger=a.cargo===6;
  const piso={cargo:dir?'#5a3b22':'#8b6542',lab:'#d7dbe4',dados:'#1b2036',terreo:'#cdc4b3',terraco:'#7a5a3c'}[a.tipo];
  const parede={cargo:dir?'#4a3220':ger?'#cfe3e6':'#ece6da',lab:'#f3f5f9',dados:'#141a2e',terreo:'#e7dfd0',terraco:'#6f5642'}[a.tipo];
  const slab=box(W,0.3,D,lambert('#262a3e'),0,y,0); slab.userData.andar=i; slabs.push(slab);
  box(W-0.4,0.02,D-0.4,lambert(piso),0,y+0.16,0);
  if(!terr){
    box(W,FH-0.3,0.2,lambert(parede),0,y+FH/2,-D/2+0.05);                // parede do fundo
    box(0.3,FH,D,lambert('#22263a'),X0+0.15,y+FH/2,0);                   // parede lateral
    for(const lx of [-9,-1,7]) box(5,0.05,0.4,basic('#fff2cf'),lx,y+FH-0.2,0.5); // luminárias
    const glass=plane(W-1,FH-0.35,new T.MeshBasicMaterial({color:'#9fd8ff',transparent:true,opacity:0.05,depthWrite:false}),0,y+FH/2,D/2);
    glass.renderOrder=2;
  } else {
    // terraço: guarda-corpo de vidro
    const gm=new T.MeshBasicMaterial({color:'#9fd8ff',transparent:true,opacity:0.12,depthWrite:false});
    plane(W-1,1.1,gm,0,y+0.7,D/2-0.1); plane(D-0.4,1.1,gm,X0+0.3,y+0.7,0,Math.PI/2);
    box(W-1,0.06,0.06,basic('#8fe9ff'),0,y+1.25,D/2-0.1);
  }
  // borda dourada da laje (vira azul ao destacar o andar)
  const em=basic('#3fd8ff'); edges[i]=em;
  box(W,0.08,0.08,em,0,y+0.17,D/2); box(W,0.08,0.08,em,0,y+FH-0.05,D/2);
  // número do andar na coluna
  const tag=plane(1.3,0.75,textPlane([{t:a.n,f:`700 300px ${F}`,c:'#3fd8ff',y:.55}],1.3,0.75,{cw:512,ch:300,bg:'#14172a'}),X0-0.55,y+FH/2,D/2+0.02);
  tag.userData.andar=i; slabs.push(tag);
  // placa com o nome do andar
  if(!terr) plane(4.2,0.5,textPlane([{t:a.nome.toUpperCase(),f:`700 150px ${F}`,c:dir?'#e9c77a':a.tipo==='dados'?'#9fd8ff':'#3a3550',y:.55}],4.2,0.5,{cw:1024,ch:122,bg:parede}),X0+3,y+FH-0.55,-D/2+0.17);

  if(a.tipo==='cargo'){
    chartScreen(i,-4.5,y+2.95,4.6,1.45,0); chartScreen(i,1.6,y+2.95,4.0,1.45,1); chartScreen(i,7.4,y+2.95,4.0,1.45,2);
    mesas(i,y,dir);
    plant(X0+1.2,y+0.15,3.8); bebedouro(10.9,y,4.1);
    if(dir){ box(W-1.2,0.06,0.06,basic('#3fd8ff'),0,y+FH-0.6,-D/2+0.2); for(let k=0;k<4;k++) box(1.2,2.6,0.6,lambert('#3b2615'),-12+k*1.4,y+1.45,-D/2+0.5); }
  }
  if(a.tipo==='lab'){
    mesas(i,y,false);
    bebedouro(10.9,y,4.1);
    chartScreen(i,-5,y+2.95,4.2,1.45,3); chartScreen(i,0.5,y+2.95,4.2,1.45,4);
    const wb=canvasTex(512,256); const c=wb.ctx; c.fillStyle='#fbfbfd'; c.fillRect(0,0,512,256);
    c.strokeStyle='#2f69b8'; c.lineWidth=4; c.beginPath(); for(let x=20;x<490;x+=10){ const yy=150-Math.sin(x/40)*50-x/8; x===20?c.moveTo(x,yy):c.lineTo(x,yy);} c.stroke();
    c.fillStyle='#c0392b'; c.font=`700 30px ${F}`; c.fillText('TREINO 70% | PROVA 30%',30,40); c.fillStyle='#333'; c.font=`24px ${F}`; c.fillText('PF ≥ 1,2 · lucro na prova final',30,230); wb.tex.needsUpdate=true;
    box(3.9,1.6,0.08,lambert('#c9ccd4'),7.3,y+2.95,-D/2+0.17); plane(3.7,1.45,new T.MeshBasicMaterial({map:wb.tex}),7.3,y+2.95,-D/2+0.22);
  }
  if(a.tipo==='dados'){
    radarScr=chartScreen(i,-9.5,y+2.2,5.2,2.6,-1); climaScr=chartScreen(i,-3.6,y+2.2,5.2,2.6,-2);
    chartScreen(i,2.2,y+2.6,3.6,1.7,5); chartScreen(i,6.2,y+2.6,3.6,1.7,6);
    tvScreen(i,4.2,y+1.0,-D/2+0.4,3.0,1.0);
    for(let k=0;k<5;k++){ const rx=-12.5+k*1.5; box(1.1,2.8,1,lambert('#1d2236'),rx,y+1.55,-3.5);
      for(let l=0;l<6;l++){ const led=basic(Math.random()<.5?'#3ddc97':'#5aa9ff'); box(0.08,0.08,0.02,led,rx-0.3+Math.random()*0.6,y+0.6+l*0.4,-2.99); blink.push(led); } }
  }
  if(a.tipo==='terreo'){
    plane(6,1.6,textPlane([{t:MARCA,f:`800 132px ${F}`,c:'#3fd8ff',y:.45},{t:'trading com robôs · preços reais da MEXC',f:`400 46px ${F}`,c:'#9aa1c8',y:.8}],6,1.6,{cw:1024,ch:273,bg:'#14172a',border:'#3fd8ff'}),-2,y+2.4,-D/2+0.17);
    box(5,1.0,1.2,lambert('#3e3360'),-2,y+0.65,-1.6); box(5.2,0.08,1.4,lambert('#d9c08a'),-2,y+1.18,-1.6);
    box(3,0.5,1.2,lambert('#7a3a55'),-10,y+0.4,1.5); box(3,0.7,0.3,lambert('#7a3a55'),-10,y+0.8,0.95);
    plant(X0+1.2,y+0.15,-3.8); plant(6.5,y+0.15,-3.8);
    plane(3,2.8,new T.MeshBasicMaterial({color:'#a8d6ff',transparent:true,opacity:0.25}),8.5,y+1.55,D/2+0.01);
  }
  if(a.tipo==='terraco') buildTerrace(i,y);
}
function buildTerrace(i,y){
  // piscina
  poolCanvas=document.createElement('canvas'); poolCanvas.width=256; poolCanvas.height=128; poolCtx=poolCanvas.getContext('2d');
  poolTex=new T.CanvasTexture(poolCanvas); poolTex.wrapS=poolTex.wrapT=T.RepeatWrapping;
  box(11,0.35,4.6,lambert('#b9c2cf'),1.5,y+0.3,-3.0);
  plane(10.4,4.0,new T.MeshBasicMaterial({map:poolTex}),1.5,y+0.49,-3.0).rotation.x=-Math.PI/2;
  // espreguiçadeiras
  for(let k=0;k<4;k++){ const x=-1.5+k*2.2; box(0.8,0.25,1.9,lambert('#2fa7d6'),x,y+0.35,1.0); box(0.8,0.5,0.15,lambert('#2fa7d6'),x,y+0.55,0.1); }
  // sofá e TV
  box(4,0.5,1.1,lambert('#e9e6df'),-9.5,y+0.4,2.6); box(4,0.6,0.3,lambert('#e9e6df'),-9.5,y+0.8,3.1);
  tvScreen(i,-9.5,y+1.9,-1.0,3.6,2.0,0);
  box(0.12,1.0,0.12,lambert('#30343e'),-9.5,y+0.6,-1.05);
  // fliperamas
  for(let k=0;k<3;k++){ const x=8.2+k*1.3; box(1.0,2.0,0.9,lambert(['#7a2b2b','#2b3c7a','#2b6e45'][k]),x,y+1.15,-4.8);
    const ar=canvasTex(64,64); const c=ar.ctx; c.fillStyle='#000'; c.fillRect(0,0,64,64);
    for(let n=0;n<30;n++){ c.fillStyle=['#ff5c8a','#ffcc4d','#5aa9ff','#3ddc97'][n%4]; c.fillRect(Math.random()*56,Math.random()*56,6,6); } ar.tex.needsUpdate=true;
    plane(0.75,0.6,new T.MeshBasicMaterial({map:ar.tex}),x,y+1.55,-4.34); }
  // árvores
  for(const [x,z] of [[X0+1.5,-4.3],[X0+1.5,4.3],[11.5,4.2]]){ box(0.3,1.6,0.3,lambert('#5a3d26'),x,y+0.95,z);
    const m=new T.Mesh(new T.SphereGeometry(1.2,10,8),lambert('#3c8a4a')); m.position.set(x,y+2.4,z); scene.add(m); }
  // varal de luzes
  for(let k=0;k<26;k++){ const x=X0+1+k*1.12, sag=Math.sin(k/25*Math.PI)*0.6;
    const m=new T.Mesh(new T.SphereGeometry(0.09,6,6),basic('#fff3c4')); m.position.set(x,y+3.3-sag,4.6); scene.add(m); }
}
function buildShell(){
  // coluna com o nome (lado esquerdo) e coroa do prédio
  const top=yOf(ANDARES.length-1);
  box(1.4,top+0.5,D+0.6,lambert('#2a2620'),X0-0.75,(top+0.5)/2,0);
  const col=canvasTex(256,1630); col.ctx.fillStyle='#14120e'; col.ctx.fillRect(0,0,256,1630);
  col.ctx.save(); col.ctx.translate(128,815); col.ctx.rotate(-Math.PI/2); col.ctx.fillStyle='#3fd8ff';
  col.ctx.font=`800 150px ${F}`; col.ctx.textAlign='center'; col.ctx.textBaseline='middle'; col.ctx.fillText(MARCA,0,8); col.ctx.restore(); col.tex.needsUpdate=true;
  plane(1.1,9,new T.MeshBasicMaterial({map:col.tex}),X0-0.75,top-4.5,D/2+0.32);
  // letreiro iluminado no topo do prédio
  const lt=canvasTex(1024,200); const lc=lt.ctx; lc.fillStyle='#0d0c0a'; lc.fillRect(0,0,1024,200);
  lc.strokeStyle='#3fd8ff'; lc.lineWidth=8; lc.strokeRect(8,8,1008,184);
  lc.shadowColor='#3fd8ff'; lc.shadowBlur=28; lc.fillStyle='#7ff3ff'; lc.font=`800 120px ${F}`; lc.textAlign='center'; lc.textBaseline='middle'; lc.fillText(MARCA,512,108); lt.tex.needsUpdate=true;
  const ty=top+4.6;
  for(const x of [-7,7]) box(0.25,3.2,0.25,lambert('#2a2620'),x,ty-1.9,-3);
  box(15.4,3.1,0.3,lambert('#14120e'),0,ty,-3);
  plane(15,2.9,new T.MeshBasicMaterial({map:lt.tex}),0,ty,-2.83);
  // outdoor na rua, ao lado do prédio
  const od=canvasTex(1024,512); const oc=od.ctx; const og=oc.createLinearGradient(0,0,1024,512); og.addColorStop(0,'#1a1408'); og.addColorStop(1,'#3a2a0c');
  oc.fillStyle=og; oc.fillRect(0,0,1024,512); oc.strokeStyle='#3fd8ff'; oc.lineWidth=14; oc.strokeRect(10,10,1004,492);
  oc.fillStyle='#7ff3ff'; oc.font=`800 150px ${F}`; oc.textAlign='center'; oc.textBaseline='middle'; oc.fillText(MARCA,512,190);
  oc.fillStyle='#f3e2b8'; oc.font=`600 54px ${F}`; oc.fillText('Robôs que estudam o mercado',512,320);
  oc.fillStyle='#9fd8ff'; oc.font=`500 40px ${F}`; oc.fillText('treino com histórico real · gestão de risco',512,400); od.tex.needsUpdate=true;
  const ob=new T.Group(); ob.position.set(-22.5,0,17); ob.rotation.y=0.42; ob.scale.setScalar(0.85); scene.add(ob);
  for(const x of [-3.5,3.5]) box(0.4,8,0.4,lambert('#3a3e4a'),x,4,0,ob);
  box(13.2,6.8,0.4,lambert('#1b1e26'),0,10.5,0,ob);
  plane(12.8,6.4,new T.MeshBasicMaterial({map:od.tex}),0,10.5,0.22,0,ob);
  for(const x of [-4,0,4]){ box(0.6,0.25,0.6,basic('#fff3c4'),x,14.2,0.8,ob); }
  // poço do elevador
  const gm=new T.MeshBasicMaterial({color:'#9fd8ff',transparent:true,opacity:0.1,depthWrite:false});
  box(2.6,top,3,gm,LIFT_X,top/2,0).renderOrder=3;
  for(const dx of [-1.3,1.3]) box(0.06,top,0.06,basic('#3fd8ff'),LIFT_X+dx,top/2,1.5);
}
function build(){
  buildSky(); buildCity();
  scene.add(new T.HemisphereLight(0xaab4ff,0x1a1a28,0.55));
  scene.add(new T.AmbientLight(0xffffff,0.55));
  const moon=new T.DirectionalLight(0xdfe6ff,0.55); moon.position.set(-30,80,60); scene.add(moon);
  const key=new T.DirectionalLight(0xfff1dc,0.55); key.position.set(20,40,80); scene.add(key);
  ANDARES.forEach((_,i)=>buildFloor(i));
  buildShell();
  buildMestre();
  buildComite();
  built=true;
}

// ------------------------------------------------------------------ robôs
function glossy(c){ return new T.MeshPhongMaterial({color:c,shininess:90,specular:0x666666}); }
function robotMesh(color,dark){
  const g=new T.Group(), mc=glossy(color), md=glossy(dark), mk=new T.MeshPhongMaterial({color:'#0d0f16',shininess:120,specular:0x8899bb});
  const white=glossy('#f2f3f7'), legs=[], arms=[];
  const shadow=new T.Mesh(new T.CircleGeometry(0.42,20),new T.MeshBasicMaterial({color:'#000',transparent:true,opacity:0.25,depthWrite:false}));
  shadow.rotation.x=-Math.PI/2; shadow.position.y=0.02; g.add(shadow);
  for(const sx of [-0.15,0.15]){ const p=new T.Group(); p.position.set(sx,0.42,0);
    const l=new T.Mesh(new T.CylinderGeometry(0.075,0.085,0.32,10),md); l.position.y=-0.16; p.add(l);
    const f=new T.Mesh(new T.SphereGeometry(0.13,12,8),mc); f.scale.set(1,0.55,1.35); f.position.set(0,-0.36,0.04); p.add(f);
    g.add(p); legs.push(p); }
  const body=new T.Mesh(new T.SphereGeometry(0.36,24,16),mc); body.scale.set(1,1.12,0.92); body.position.y=0.8; g.add(body);
  const belly=new T.Mesh(new T.SphereGeometry(0.24,20,14),white); belly.scale.set(1,1.05,0.5); belly.position.set(0,0.76,0.22); g.add(belly);
  const chest=new T.Mesh(new T.CircleGeometry(0.06,16),basic('#5ee1ff')); chest.position.set(0,0.88,0.345); g.add(chest);
  for(const sx of [-0.4,0.4]){ const p=new T.Group(); p.position.set(sx,1.0,0);
    const a=new T.Mesh(new T.CylinderGeometry(0.06,0.065,0.36,10),md); a.position.y=-0.18; p.add(a);
    const h=new T.Mesh(new T.SphereGeometry(0.09,12,8),white); h.position.y=-0.39; p.add(h);
    p.rotation.z=sx>0?-0.18:0.18; g.add(p); arms.push(p); }
  const neck=new T.Mesh(new T.CylinderGeometry(0.1,0.12,0.12,10),md); neck.position.y=1.17; g.add(neck);
  const head=new T.Group(); head.position.y=1.55; g.add(head);
  const skull=new T.Mesh(new T.SphereGeometry(0.47,28,20),mc); skull.scale.set(1.12,0.95,1); head.add(skull);
  const face=new T.Mesh(new T.SphereGeometry(0.455,28,18,Math.PI/2-1.0,2.0,Math.PI/2-0.62,1.18),mk); face.scale.set(1.12,0.95,1.02); face.position.z=0.02; head.add(face);
  const eyeMat=basic('#7ff3ff');
  for(const sx of [-0.17,0.17]){ const e=new T.Mesh(new T.SphereGeometry(0.085,16,12),eyeMat); e.scale.set(0.9,1.35,0.45); e.position.set(sx,0.03,0.445); head.add(e);
    const sh=new T.Mesh(new T.SphereGeometry(0.025,8,6),basic('#ffffff')); sh.position.set(sx+0.03,0.09,0.48); head.add(sh); }
  for(const sx of [-0.54,0.54]){ const ear=new T.Mesh(new T.CylinderGeometry(0.12,0.12,0.1,16),md); ear.rotation.z=Math.PI/2; ear.position.set(sx,0,0); head.add(ear); }
  const ant=new T.Mesh(new T.CylinderGeometry(0.018,0.018,0.26,6),mk); ant.position.y=0.55; head.add(ant);
  const tipMat=basic('#3ddc97'); const tip=new T.Mesh(new T.SphereGeometry(0.07,12,8),tipMat); tip.position.y=0.7; head.add(tip);
  const crown=new T.Mesh(new T.CylinderGeometry(0.2,0.25,0.18,8,1,true),new T.MeshPhongMaterial({color:'#ffcc4d',shininess:120,side:T.DoubleSide})); crown.position.y=0.52; crown.visible=false; head.add(crown);
  const ring=new T.Mesh(new T.RingGeometry(0.5,0.64,28),basic('#ffcc4d',{side:T.DoubleSide})); ring.rotation.x=-Math.PI/2; ring.position.y=0.03; ring.visible=false; g.add(ring);
  g.traverse(o=>{ if(o.isMesh) o.userData.robot=g; });
  return {g,legs,arms,eyeMat,chest,crown,ring,tipMat,head,body};
}
// o Mestre: robô grande e dourado na Central de dados, observa e avalia todos
let mestre=null;
function buildMestre(){
  const r=robotMesh('#ffcc4d','#b8860b'); r.g.scale.setScalar(1.35); r.crown.visible=true; r.ring.visible=true;
  r.eyeMat.color.set('#ffe9a8'); r.tipMat.color.set('#ffcc4d');
  r.g.position.set(9.5,yOf(1)+0.17,AISLE_Z); scene.add(r.g);
  const tag=document.createElement('div'); tag.className='tag3d mestre'; tag.innerHTML='<b style="color:#ffcc4d">MASTER CHEF</b>'; overlay.appendChild(tag);
  mestre={m:r,tag,andar:1,alvoAndar:1,x:9.5,z:AISLE_Z,tx:9.5,st:'escolhe',wait:0,idx:0,fala:'',quem:null,visitas:0};
}
function esc3(t){ return String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
// Sala do Comitê (Central de dados): 4 analistas numa mesa redonda votam cada oportunidade
let comiteSala=null;
const PAPEIS=[['tese','TESE','#5aa9ff'],['contra','CONTRA','#ff6b7a'],['dados','DADOS','#9fa8ff'],['risco','RISCO','#ffb86b']];
function buildComite(){
  const y=yOf(1), cx=1.6, cz=0.6;
  const mesa=new T.Mesh(new T.CylinderGeometry(1.25,1.25,0.1,32),new T.MeshPhongMaterial({color:'#2b2f45',shininess:80}));
  mesa.position.set(cx,y+0.95,cz); scene.add(mesa);
  const pe=new T.Mesh(new T.CylinderGeometry(0.15,0.3,0.8,12),lambert('#1b1e2c')); pe.position.set(cx,y+0.55,cz); scene.add(pe);
  const holo=new T.Mesh(new T.CylinderGeometry(0.5,0.5,0.02,32),new T.MeshBasicMaterial({color:'#5ee1ff',transparent:true,opacity:0.35}));
  holo.position.set(cx,y+1.02,cz); scene.add(holo);
  const placa=plane(3.2,0.45,textPlane([{t:'SALA DO COMITÊ',f:`700 150px ${F}`,c:'#ffcc4d',y:.55}],3.2,0.45,{cw:1024,ch:144,bg:'#141a2e'}),cx,y+3.4,-D/2+0.2);
  const membros=PAPEIS.map(([k,nome,cor],i)=>{
    const ang=Math.PI/4+i*Math.PI/2, x=cx+Math.cos(ang)*1.9, z=cz+Math.sin(ang)*1.9;
    const m=robotMesh(cor,'#2a2f45'); m.g.scale.setScalar(0.85); m.g.position.set(x,y+0.17,z);
    m.g.rotation.y=Math.atan2(cx-x,cz-z); scene.add(m.g);
    const tag=document.createElement('div'); tag.className='tag3d'; overlay.appendChild(tag);
    return {k,nome,m,tag,x,z};
  });
  comiteSala={membros,holo,y};
}
function stepComite(t){
  if(!comiteSala) return;
  const ult=S&&S.comite&&(S.comite.ultimas||[]).slice(-1)[0];
  comiteSala.holo.material.color.set(!ult?'#5ee1ff':ult.decisao==='APROVADA'?'#3ddc97':ult.decisao==='REJEITADA'?'#ff6b7a':'#ffcc4d');
  comiteSala.holo.rotation.y=t*0.6;
  for(const mb of comiteSala.membros){
    mb.m.head.rotation.y=Math.sin(t*0.7+mb.x)*0.35;
    mb.m.arms[1].rotation.x=-0.8+Math.sin(t*1.6+mb.z)*0.25;
  }
}
function tagsComite(w,h,cam){
  if(!comiteSala) return;
  const ult=S&&S.comite&&(S.comite.ultimas||[]).slice(-1)[0];
  for(const mb of comiteSala.membros){
    tmp.set(mb.x,comiteSala.y+2.2,mb.z); const dist=tmp.distanceTo(cam); tmp.project(camera);
    if(tmp.z>=1||dist>60){ mb.tag.style.display='none'; continue; }
    mb.tag.style.display=''; mb.tag.style.transform=`translate(-50%,-100%) translate(${(tmp.x*.5+.5)*w}px,${(-tmp.y*.5+.5)*h}px)`;
    const v=ult&&ult.votos?ult.votos[mb.k]:null;
    const txt=`<b>${mb.nome}</b> ${v==='APROVA'?'<span class="up">✓</span>':v==='REPROVA'?'<span class="down">✗</span>':v?'<span>?</span>':''}`;
    if(mb.tag._h!==txt){ mb.tag.innerHTML=txt; mb.tag._h=txt; }
  }
}
function trunca(t,n){ t=String(t||''); return t.length>n?t.slice(0,n-1)+'…':t; }
// o que o Mestre fala na mesa: a lição do bot, a nota dele ou uma notícia do mercado
function falaMestre(o){
  const m=(S&&S.mestre)||{}, b=o.d, agora=S?S.ts:Date.now()/1000;
  const lic=(m.licoes||[]).slice().reverse().find(l=>l.id===b.id&&agora-l.ts<4*3600);
  mestre.visitas++;
  const nots=m.noticias||[];
  if(lic) return 'ensinando: '+lic.texto;
  if(nots.length&&mestre.visitas%2===0) return '📰 '+nots[(mestre.visitas/2|0)%nots.length].titulo;
  const ms=b.mestre;
  if(ms&&ms.nota&&ms.nota!=='–') return `nota ${ms.nota} · acerto ${Math.round((ms.wr||0)*100)}% · ${ms.nota<'C'?'continue assim!':'vamos corrigir os erros'}`;
  if(b.pos) return `acompanhando a operação ${b.pos.lado==='short'?'▼ venda':'▲ compra'}`;
  const ult=S&&S.comite&&(S.comite.ultimas||[]).slice(-1)[0];
  if(ult&&mestre.visitas%3===0) return `comitê: ${ult.decisao} ${ult.ativo.replace('USDT','')} ${ult.direcao.toLowerCase()} (qualidade ${Math.round(ult.qualidade)})`;
  return m.resumo?trunca(m.resumo,90):'conferindo a estratégia';
}
function stepMestre(t,dt){
  if(!mestre) return; const r=mestre.m, M=mestre;
  let moving=false;
  const walk=(tx,tz)=>{ const dx=tx-M.x, dz=tz-M.z, d=Math.hypot(dx,dz); if(d<0.05) return true;
    const s=Math.min(d,3.2*dt); M.x+=dx/d*s; M.z+=dz/d*s; r.g.rotation.y=Math.atan2(dx,dz); moving=true; return false; };
  if(M.st==='escolhe'){
    // percorre todas as mesas ocupadas, andar por andar, sem folga
    const lista=[...robots.values()].filter(o=>o.desk&&o.state==='idle').sort((a,b)=>a.andar-b.andar||a.desk.cx-b.desk.cx);
    if(lista.length){ const o=lista[M.idx%lista.length]; M.idx++; M.quem=o; M.alvoAndar=o.andar; M.tx=o.desk.cx;
      M.st=o.andar===M.andar?'anda':'paraElevador'; M.fala='indo até '+o.d.name; }
  }
  else if(M.st==='anda'){ if(walk(M.tx,AISLE_Z)){ M.st='visita'; M.wait=5.5; M.fala=M.quem?falaMestre(M.quem):''; } }
  else if(M.st==='paraElevador'){ if(walk(DOOR_X,AISLE_Z)){ M.st='elevador'; M.x=LIFT_X; M.z=0; } }
  else if(M.st==='elevador'){
    const ty=yOf(M.alvoAndar)+0.17, cy=r.g.position.y, d=ty-cy;
    if(Math.abs(d)<0.05){ M.andar=M.alvoAndar; M.x=DOOR_X; M.z=AISLE_Z; M.st='anda'; }
    else r.g.position.y=cy+Math.sign(d)*Math.min(Math.abs(d),8*dt);
  }
  else if(M.st==='visita'){ M.wait-=dt; r.g.rotation.y+=(Math.PI-r.g.rotation.y)*Math.min(1,dt*5);
    if(M.quem&&M.quem.m) M.quem.m.head.rotation.y=0;   // o bot olha para o Mestre
    if(M.wait<=0) M.st='escolhe'; }
  if(M.st!=='elevador') r.g.position.y=yOf(M.andar)+0.17;
  r.g.position.x=M.x; r.g.position.z=M.z;
  const ph=t*8, sw=moving?Math.sin(ph)*0.6:0;
  r.legs[0].rotation.x=sw; r.legs[1].rotation.x=-sw;
  r.arms[0].rotation.x=moving?-sw:0;
  r.arms[1].rotation.x=moving?sw:M.st==='visita'?-1.1+Math.sin(t*2.2)*0.35:0;   // gesticula ensinando
  r.head.rotation.y=moving?0:Math.sin(t*0.8)*0.2;
  r.head.position.y=1.55+(moving?Math.abs(Math.sin(ph))*0.05:0);
  r.chest.material.color.set(Math.sin(t*3)>0?'#ffcc4d':'#fff3c4');
  r.ring.rotation.z=t*0.4;
}
function andarDe(b){ return b.training?2:3+b.floor; }
function areaPonto(i){
  const t=ANDARES[i].tipo;
  if(t==='terraco') return [rnd(-6,10),rnd(-0.2,4.3)];
  if(t==='dados') return [rnd(-12,10),rnd(-1.5,4.3)];
  if(t==='terreo') return [rnd(-12,9),rnd(0.3,4.3)];
  return [rnd(-13,10),rnd(1.0,4.4)];
}
function newRobot(b){
  const dp=H.DEPTS[b.dept]||H.DEPTS.trend, r=robotMesh(dp.color,dp.dark);
  const i=andarDe(b), [x,z]=areaPonto(i);
  r.g.position.set(x,yOf(i)+0.17,z); scene.add(r.g); r.g.rotation.y=0;
  const tag=document.createElement('button'); tag.type='button'; tag.className='tag3d'; tag.addEventListener('click',()=>opts.onSelect&&opts.onSelect(b.id));
  overlay.appendChild(tag);
  const o={id:b.id,d:b,floor:b.floor,m:r,andar:i,target:i,x,z,tx:x,tz:z,wait:0,state:'walk',desk:null,phase:Math.random()*6,bubble:null,bubbleT:0,tag,mood:'idle',moodT:0};
  robots.set(b.id,o); chooseSpot(o);
  const dk=o.desk; if(dk){ o.x=dk.x; o.z=dk.z; o.state='idle'; }   // começa já sentado na sua mesa
  return o;
}
function freeDesk(i,o){
  const ds=desks[i]; if(!ds) return null;
  const pref=ds[(o.id-1)%ds.length];           // cada bot tem a sua mesa preferida (sempre a mesma)
  if(!pref.occ||pref.occ===o) return pref;
  return ds.find(d=>!d.occ)||null;
}
function releaseDesk(o){ if(o.desk){ o.desk.occ=null; drawMonitor(o.desk,null); deskPlate(o.desk,null); o.desk=null; } }
function chooseSpot(o){
  const i=o.andar, dk=o.desk&&desks[i]&&desks[i].includes(o.desk)?o.desk:freeDesk(i,o);
  if(dk){ dk.occ=o; o.desk=dk; o.tx=dk.x; o.tz=dk.z; o.seatGoal=true; drawMonitor(dk,o.d); deskPlate(dk,o.d); return; }
  releaseDesk(o); o.seatGoal=false; [o.tx,o.tz]=areaPonto(i);
}
function goTo(o,target){
  if(target===o.andar||o.state==='lift'||o.state==='toLift'){ o.target=target; if(o.state!=='lift'&&o.state!=='toLift'){ chooseSpot(o); o.state='walk'; } return; }
  releaseDesk(o); o.target=target; o.state='toAisle'; o.tx=o.x; o.tz=AISLE_Z;
}
function bubble(o,text,color){ o.bubble={text,color}; o.bubbleT=3.5; }
function confete(o){
  const cores=['#ffcc4d','#3ddc97','#ff7ac8','#5aa9ff','#ff9f43'];
  for(let k=0;k<45;k++){ const m=new T.Mesh(new T.BoxGeometry(0.08,0.08,0.02),basic(cores[k%5]));
    m.position.set(o.m.g.position.x,o.m.g.position.y+2.2,o.m.g.position.z); scene.add(m);
    confetes.push({m,v:new T.Vector3(rnd(-2,2),rnd(2,5),rnd(-2,2)),t:2.6}); }
}
function frase(o){
  const b=o.d, p=b.pos;
  if(o.state==='chat') return o.chatCom?`Trocando ideia com ${o.chatCom}`:'Pausa rápida no bebedouro';
  if(p){ const pc=p.upnl/p.amount*100; return `${p.lado==='short'?'SHORT':'LONG'} em ${H.base(p.s)} ${pc>=0?'+':''}${pc.toFixed(2)}%`+(p.porque?` · ${p.porque.split(' · ').slice(0,2).join(' · ')}`:''); }
  if(b.training){ const m=(b.estudo&&b.estudo.moedas||[]).slice(0,2).join(', '); return `Estudando ${m||'os gráficos antigos'}… sessão ${b.sessoes||0}`; }
  if(b.block==='clima') return 'Esperando o clima certo';
  if(b.block==='saldo') return 'Sem saldo livre, aguardando';
  const a=b.analise;
  if(a&&a.moedas&&a.moedas.length) return a.sinal?`Sinal em ${a.sinal}!`:`Analisando ${a.moedas.slice(0,3).join(', ')} (${a.tf}) · sem sinal`;
  return 'Lendo o mercado…';
}
function startTrip(o){
  // vai ao bebedouro ou à mesa de um colega, pelo corredor, e depois volta
  const colegas=[...robots.values()].filter(x=>x!==o&&x.andar===o.andar&&x.desk&&x.state==='idle');
  let tx,tz; o.chatCom=null;
  if(colegas.length&&Math.random()<0.45){ const c=colegas[Math.floor(Math.random()*colegas.length)]; tx=c.desk.x+0.7; tz=c.desk.z+1.25; o.chatCom=c.d.name; }
  else { tx=rnd(10.0,10.5); tz=rnd(3.4,3.9); }
  o.route=[[o.x,AISLE_Z],[tx,AISLE_Z],[tx,tz]]; o.state='route';
}

// ------------------------------------------------------------------ sincronização com o motor
function sync(st){
  S=st; if(!built) return;
  const seen=new Set();
  for(const b of S.bots){
    seen.add(b.id);
    let o=robots.get(b.id), fresh=false;
    if(!o){ o=newRobot(b); fresh=true; }
    const old=o.d; o.d=b;
    const dp=H.DEPTS[b.dept]||H.DEPTS.trend;
    o.m.crown.visible=b.floor===7;
    o.m.chest.material.color.set(b.floor>=6?'#ffcc4d':b.floor>=3?'#dfe3ef':b.floor>=1?'#5ee1ff':dp.color);
    if(!fresh&&old){
      if(old.floor!==b.floor) bubble(o,b.floor>old.floor?'PROMOVIDO!':'REBAIXADO',b.floor>old.floor?'#ffcc4d':'#ffb86b');
      if(old.pos&&!b.pos){ const h=(b.training?b.estagio:b.hist)||[]; const u=h[h.length-1];
        if(u){ bubble(o,H.money(u.pnl),u.pnl>0?'#3ddc97':'#ff6b7a'); o.mood=u.pnl>0?'win':'loss'; o.moodT=4; o.react={tipo:u.pnl>0?'win':'loss',t:1.6}; } }

      if((b.sessoes||0)>(old.sessoes||0)&&b.curva&&b.curva.length){ const n=b.curva[b.curva.length-1];
        bubble(o,`Sessão ${b.sessoes}: nota ${n>=0?'+':''}${n.toFixed(2)}`,n>=0?'#3ddc97':'#8fb6ff'); }
      if(old.training&&!b.training){ bubble(o,'FORMADO!','#3ddc97'); confete(o); }
    }
    const alvo=andarDe(b);
    if(alvo!==o.target) goTo(o,alvo);
    else if(b.pos&&(o.state==='route'||o.state==='chat')&&o.desk){ o.state='walk'; o.tx=o.desk.x; o.tz=o.desk.z; }  // apareceu operação: volta para a mesa
    if(o.desk){ drawMonitor(o.desk,b); if(!old||old.name!==b.name) deskPlate(o.desk,b); }
  }
  for(const [id,o] of robots) if(!seen.has(id)){ releaseDesk(o); scene.remove(o.m.g); o.tag.remove(); robots.delete(id); }
  drawScreens(); updateList();
}
function drawMonitor(dk,b,t){
  const c=dk.mon.ctx; c.fillStyle='#0a0d1c'; c.fillRect(0,0,256,150);
  if(b&&b.pos){
    const p=b.pos, arr=S.panel&&S.panel[p.s], pc=p.upnl/p.amount*100;
    if(arr) drawCandles(c,8,34,240,80,arr.slice(-20));
    c.font=`700 22px ${F}`; c.fillStyle='#e8eaf6'; c.textAlign='left'; c.fillText((p.lado==='short'?'▼ ':'▲ ')+H.base(p.s),10,24);
    c.textAlign='right'; c.fillStyle=pc>=0?'#3ddc97':'#ff6b7a'; c.fillText(`${pc>=0?'+':''}${pc.toFixed(2)}%`,246,24);
    c.font=`600 18px ${M}`; c.fillStyle=p.upnl>=0?'#3ddc97':'#ff6b7a'; c.fillText(H.money(p.upnl),246,140);
  } else if(b&&b.training){
    // tela de estudo: sessão atual e a curva de aprendizado do bot
    c.font=`700 18px ${F}`; c.fillStyle='#8fb6ff'; c.textAlign='left'; c.fillText(`ESTUDANDO · sessão ${b.sessoes||0}`,10,24);
    const cv=b.curva||[];
    if(cv.length){
      const lo=Math.min(0,...cv), hi=Math.max(0,...cv), r=(hi-lo)||1, X=k=>14+k*(228/Math.max(1,cv.length-1)), Y=v=>128-(v-lo)/r*80;
      c.strokeStyle='rgba(255,255,255,.18)'; c.setLineDash([4,4]); c.beginPath(); c.moveTo(10,Y(0)); c.lineTo(246,Y(0)); c.stroke(); c.setLineDash([]);
      const last=cv[cv.length-1]; c.strokeStyle=last>=0?'#3ddc97':'#ff6b7a'; c.lineWidth=3; c.beginPath();
      cv.forEach((v,k)=>k?c.lineTo(X(k),Y(v)):c.moveTo(X(k),Y(v))); if(cv.length===1){ c.arc(X(0),Y(cv[0]),3,0,7); } c.stroke(); c.lineWidth=1;
      c.font=`600 16px ${M}`; c.textAlign='right'; c.fillStyle=last>=0?'#3ddc97':'#ff6b7a'; c.fillText(`nota ${last>=0?'+':''}${last.toFixed(2)}`,246,24);
    } else { c.font=`500 16px ${F}`; c.fillStyle='#9097bb'; c.fillText('lendo os gráficos antigos…',10,80); }
    const pr=((t||0)*0.35)%1; c.fillStyle='#1b2142'; c.fillRect(10,146,236,6); c.fillStyle='#8fb6ff'; c.fillRect(10,146,236*pr,6);
  } else if(b){
    const a=b.analise, alvo=a&&a.moedas&&a.moedas.length?(a.moedas[Math.floor((t||0)/3)%a.moedas.length]+'USDT'):null;
    const sym=(alvo&&S.panel&&S.panel[alvo]&&alvo)||(b.coins&&b.coins.find(s=>S.panel&&S.panel[s]))||MAINS.find(s=>S.panel&&S.panel[s]);
    if(sym){ const arr=S.panel[sym]; drawCandles(c,8,34,240,100,arr.slice(-24));
      const sx=8+((t||0)*70)%240; c.fillStyle='rgba(94,225,255,.18)'; c.fillRect(sx-10,34,10,100); c.fillStyle='rgba(94,225,255,.9)'; c.fillRect(sx,34,2,100);
      c.font=`700 20px ${F}`; c.fillStyle='#e8eaf6'; c.textAlign='left'; c.fillText(`${H.base(sym)}/USDT`,10,24);
      c.textAlign='right'; c.fillStyle='#9097bb'; c.font=`600 16px ${F}`; c.fillText(b.block?'aguardando':'analisando',246,24); }
  }
  dk.mon.tex.needsUpdate=true;
}
function panelSym(slot,andar){ if(!S||!S.panel) return null; const ks=MAINS.filter(m=>S.panel[m]); const all=ks.length?ks:Object.keys(S.panel); return all.length?all[((andar||0)*3+slot)%all.length]:null; }
function drawScreens(){
  if(!S) return;
  for(const s of chartScreens){
    const c=s.ctx, w=s.canvas.width, h=s.canvas.height;
    c.fillStyle='#090c1c'; c.fillRect(0,0,w,h);
    if(s.slot===-1){ // radar
      c.font=`700 30px ${F}`; c.fillStyle='#ff7ac8'; c.textAlign='left'; c.fillText('RADAR DE MOEDAS',18,40);
      const rows=S.radar.filter(r=>r.ok).sort((a,b)=>Math.abs(b.chg)-Math.abs(a.chg)).slice(0,7);
      rows.forEach((r,k)=>{ const yy=82+k*36; c.font=`600 24px ${M}`; c.fillStyle=H.colorOf(r.s); c.fillText(r.base,18,yy);
        c.fillStyle='#cfd6ff'; c.fillText('$'+H.fmtP(S.prices[r.s]||r.p),150,yy);
        c.textAlign='right'; c.fillStyle=r.chg>=0?'#3ddc97':'#ff6b7a'; c.fillText(`${r.chg>=0?'+':''}${r.chg.toFixed(2)}%`,w-130,yy);
        c.fillStyle=H.CLIMA_COL[S.climas[r.s]]||'#9097bb'; c.fillText(H.CLIMA_TXT[S.climas[r.s]]||'',w-18,yy); c.textAlign='left'; });
      s.tex.needsUpdate=true; continue;
    }
    if(s.slot===-2){ // clima
      const cl=S.clima, d=S.clima_det||{};
      c.font=`700 30px ${F}`; c.fillStyle='#9fd8ff'; c.textAlign='left'; c.fillText('CLIMA DO MERCADO',18,40);
      c.font=`800 90px ${F}`; c.fillStyle=H.CLIMA_COL[cl]||'#fff'; c.fillText(H.CLIMA_TXT[cl]||'…',18,150);
      c.font=`500 24px ${M}`; c.fillStyle='#cfd6ff';
      if(d.m200){ c.fillText(`BTC ${H.fmtP(d.preco)}`,18,205); c.fillText(`média 200h ${H.fmtP(d.m200)}`,18,240); c.fillText(`volatilidade ${d.atr}% (normal ${d.atr_normal}%)`,18,275); }
      const comp=S.bots.filter(b=>b.lado!=='short'&&!b.training).length, vend=S.bots.filter(b=>b.lado==='short'&&!b.training).length;
      c.fillStyle='#9097bb'; c.fillText(`formados: ▲ ${comp} compra · ▼ ${vend} venda`,18,h-20);
      s.tex.needsUpdate=true; continue;
    }
    const sym=panelSym(s.slot,s.andar); if(!sym) continue;
    const arr=S.panel[sym], last=arr[arr.length-1][3], r=S.radar.find(x=>x.s===sym), ch=r?r.chg:0;
    c.font=`700 ${Math.round(h*0.1)}px ${F}`; c.fillStyle='#e8eaf6'; c.textAlign='left'; c.fillText(`${H.base(sym)}/USDT · 5m`,16,h*0.13);
    c.textAlign='right'; c.fillStyle=ch>=0?'#3ddc97':'#ff6b7a'; c.fillText(`$${H.fmtP(last)}  ${ch>=0?'+':''}${ch.toFixed(2)}%`,w-16,h*0.13);
    drawCandles(c,12,h*0.2,w-24,h*0.74,arr);
    s.tex.needsUpdate=true;
  }
}
function drawTVs(t){
  if(!S) return;
  const news=S.news||[], item=news.length?news[newsIdx%news.length]:null;
  for(const s of tvs){
    const c=s.ctx, w=s.canvas.width, h=s.canvas.height;
    const g=c.createLinearGradient(0,0,0,h); g.addColorStop(0,'#13206a'); g.addColorStop(1,'#0a1033'); c.fillStyle=g; c.fillRect(0,0,w,h);
    c.fillStyle='#d6334a'; c.fillRect(0,0,180,40); c.font=`800 24px ${F}`; c.fillStyle='#fff'; c.textAlign='left'; c.fillText('BOT NEWS',14,29);
    if(Math.floor(t*2)%2===0){ c.fillStyle='#ff4d5e'; c.beginPath(); c.arc(w-120,20,7,0,7); c.fill(); }
    c.fillStyle='#ffd7dc'; c.font=`700 22px ${F}`; c.textAlign='right'; c.fillText('AO VIVO',w-14,28);
    if(item){ c.textAlign='left'; c.fillStyle='#fff'; c.font=`700 ${Math.round(h*0.12)}px ${F}`;
      const words=item.text.split(' '); let line='', yy=h*0.36; const lh=h*0.15;
      for(const wd of words){ const tst=line?line+' '+wd:wd; if(c.measureText(tst).width>w-40&&line){ c.fillText(line,20,yy); yy+=lh; line=wd; } else line=tst; }
      c.fillText(line,20,yy); }
    c.fillStyle='#070b24'; c.fillRect(0,h-40,w,40);
    c.font=`600 22px ${M}`; c.fillStyle='#ffcc4d'; c.textAlign='left';
    const strip=S.radar.filter(r=>r.ok).map(r=>`${r.base} ${H.fmtP(S.prices[r.s]||r.p)} ${r.chg>=0?'+':''}${r.chg.toFixed(1)}%`).join('   ·   ')+'   ·   ';
    const sw=c.measureText(strip).width||1, off=(t*60)%sw; c.fillText(strip,-off,h-12); c.fillText(strip,sw-off,h-12);
    s.tex.needsUpdate=true;
  }
}
function updateList(){
  if(!listEl) return;
  const cnt=ANDARES.map(()=>0); for(const o of robots.values()) cnt[o.target]++;
  if(!listEl._btns){  // cria os botões uma vez; depois só atualiza nomes e contagens
    listEl._btns=[];
    for(let i=ANDARES.length-1;i>=0;i--){
      const a=ANDARES[i], b=document.createElement('button'); b.type='button'; b.className='fl'; b.title=DESC[a.tipo];
      b.innerHTML=`<span class="n">${a.n}</span><span class="t"></span><span class="c"></span>`;
      b.addEventListener('click',()=>flyToFloor(i)); b.addEventListener('mouseenter',()=>highlight(i)); b.addEventListener('mouseleave',()=>highlight(-1));
      listEl.appendChild(b); listEl._btns[i]=b;
    }
    const all=document.createElement('button'); all.type='button'; all.className='fl all'; all.textContent='Ver o prédio inteiro'; all.addEventListener('click',flyAll); listEl.appendChild(all);
  }
  ANDARES.forEach((a,i)=>{ const b=listEl._btns[i];
    const nome=a.tipo==='cargo'&&S&&S.cfg?S.cfg.floors[a.cargo][1]+(a.cargo===6?' · Testnet':a.cargo===7?' · Real':''):a.nome;
    b.children[1].textContent=nome; b.children[2].textContent=cnt[i]||''; b.classList.toggle('on',hoverFloor===i); });
}
function highlight(i){ if(hoverFloor===i) return; hoverFloor=i; edges.forEach((m,k)=>m.color.set(k===i?'#ff4fd8':'#3fd8ff'));
  if(listEl&&listEl._btns) listEl._btns.forEach((b,k)=>b.classList.toggle('on',k===i)); }

// ------------------------------------------------------------------ câmera
function flyTo(pos,target){ fly={t:0,p0:camera.position.clone(),t0:controls.target.clone(),p1:pos,t1:target}; }
function flyToFloor(i){
  // distância calculada para o andar inteiro (30 m de largura) caber na tela, em qualquer formato
  const y=yOf(i), vf=camera.fov*Math.PI/180, hf=2*Math.atan(Math.tan(vf/2)*camera.aspect);
  const dist=Math.max(14,Math.min(48,(W/2+1.5)/Math.tan(hf/2)));
  highlight(i); flyTo(new T.Vector3(-0.5,y+2.2+dist*0.14,dist),new T.Vector3(-0.5,y+1.5,-1));
}
function flyAll(){ highlight(-1); const top=yOf(ANDARES.length); flyTo(new T.Vector3(12,top*0.55,74),new T.Vector3(-5,top*0.45,0)); }

// ------------------------------------------------------------------ animação
function step(o,dt){
  const r=o.m; o.phase+=dt*8;
  if(o.bubbleT>0) o.bubbleT-=dt;
  if(o.moodT>0){ o.moodT-=dt; if(o.moodT<=0) o.mood='idle'; }
  let moving=false;
  const walk=(tx,tz)=>{ const dx=tx-o.x, dz=tz-o.z, d=Math.hypot(dx,dz); if(d<0.05) return true;
    const s=Math.min(d,2.4*dt); o.x+=dx/d*s; o.z+=dz/d*s; r.g.rotation.y=Math.atan2(dx,dz); moving=true; return false; };
  if(o.state==='walk'){
    // vai pelo corredor e entra na sua mesa por trás
    if(o.seatGoal&&Math.abs(o.x-o.tx)>0.1&&o.z>o.tz+0.5&&o.z<AISLE_Z-0.05){ walk(o.x,AISLE_Z); }
    else if(o.seatGoal&&Math.abs(o.x-o.tx)>0.1){ walk(o.tx,AISLE_Z); }
    else if(walk(o.tx,o.tz)){ o.state='idle'; }
  }
  else if(o.state==='idle'){ r.g.rotation.y+=(0-r.g.rotation.y)*Math.min(1,dt*6);
    }
  else if(o.state==='route'){ const pt=o.route[0]; if(walk(pt[0],pt[1])){ o.route.shift(); if(!o.route.length){ o.state='chat'; o.wait=rnd(4,9); o.say={text:frase(o),t:4}; } } }
  else if(o.state==='chat'){ o.wait-=dt; r.g.rotation.y+=(Math.PI-r.g.rotation.y)*Math.min(1,dt*4);
    if(o.wait<=0){ o.chatCom=null; if(o.desk){ o.state='walk'; o.tx=o.desk.x; o.tz=o.desk.z; } else { chooseSpot(o); o.state='walk'; } } }
  else if(o.state==='toAisle'){ if(walk(o.x,AISLE_Z)){ o.state='toLift'; o.tx=DOOR_X; o.tz=AISLE_Z; } }
  else if(o.state==='toLift'){ if(walk(o.tx,o.tz)){ o.state='lift'; o.x=LIFT_X; o.z=0; r.g.rotation.y=0; } }
  else if(o.state==='lift'){
    const ty=yOf(o.target)+0.17, cy=r.g.position.y, d=ty-cy;
    if(Math.abs(d)<0.05){ r.g.position.y=ty; o.andar=o.target; o.x=DOOR_X; o.z=AISLE_Z; chooseSpot(o); o.state='walk'; }
    else r.g.position.y=cy+Math.sign(d)*Math.min(Math.abs(d),7*dt);
  }
  const seated=o.state==='idle'&&o.seatGoal, busy=seated;  // na mesa está sempre trabalhando
  if(o.state!=='lift') r.g.position.y=yOf(o.andar)+0.17+(seated?0.12:0);
  r.g.position.x=o.x; r.g.position.z=o.z;
  const sw=moving?Math.sin(o.phase)*0.6:0;
  r.legs[0].rotation.x=seated?-1.45:sw; r.legs[1].rotation.x=seated?-1.45:-sw;
  r.arms[0].rotation.x=moving?-sw:busy?-1.0+Math.sin(o.phase*1.7)*0.12:seated?-0.5:0;
  r.arms[1].rotation.x=moving?sw:busy?-1.0+Math.cos(o.phase*1.9)*0.12:seated?-0.5:0;
  // respiração e cabeça viva, estilo animação
  r.body.scale.y=1.12+Math.sin(o.phase*0.35)*0.015;
  // na mesa: olha a tela e varre os lados analisando; em operação, fica concentrado
  r.head.rotation.y=moving?0:seated?(o.d.pos?Math.sin(o.phase*0.3)*0.08:Math.sin(o.phase*0.55+o.id)*0.38):Math.sin(o.phase*0.18+o.id)*0.25;
  r.head.rotation.x=busy?0.18:0;
  r.head.position.y=1.55+(moving?Math.abs(Math.sin(o.phase))*0.05:0);
  if(o.state==='chat'){ r.arms[0].rotation.x=-0.6+Math.sin(o.phase*1.3)*0.4; r.head.rotation.y=Math.sin(o.phase*0.4)*0.3; }
  if(o.react){ o.react.t-=dt; const k=o.react.t;
    if(o.react.tipo==='win'){ r.g.position.y+=Math.abs(Math.sin(k*9))*0.32; r.arms[0].rotation.x=-2.7; r.arms[1].rotation.x=-2.7; }
    else { r.head.rotation.y=Math.sin(k*22)*0.45; r.head.rotation.x=0.35; }
    if(k<=0) o.react=null; }
  if(o.say){ o.say.t-=dt; if(o.say.t<=0) o.say=null; }

  r.eyeMat.color.set(o.d.pos?'#ffcc4d':o.mood==='win'?'#3ddc97':o.mood==='loss'?'#ff6b7a':o.d.training?'#8fb6ff':'#7ff3ff');
  r.tipMat.color.set(o.d.pos?(o.d.pos.lado==='short'?'#ff6b7a':'#3ddc97'):'#ffcc4d');
  r.ring.visible=o.id===selId;
}
const br=v=>(v>=0?'+':'−')+Math.abs(v).toFixed(2).replace('.',',');
let tmp=null;  // vetor reaproveitado (criado no init, quando o three.js já carregou)
function placeTags(){
  const w=el.clientWidth, h=el.clientHeight, cam=camera.position;
  tagsComite(w,h,cam);
  if(mestre){ const g=mestre.m.g; tmp.set(g.position.x,g.position.y+3.4,g.position.z); const dist=tmp.distanceTo(cam); tmp.project(camera);
    if(tmp.z<1&&dist<90){ mestre.tag.style.display=''; mestre.tag.style.transform=`translate(-50%,-100%) translate(${(tmp.x*.5+.5)*w}px,${(-tmp.y*.5+.5)*h}px)`;
      mestre.tag.style.zIndex='2000';
      const q=mestre.quem, txt=`<b style="color:#ffcc4d">MASTER CHEF</b>${q&&mestre.st==='visita'?` → <b>${esc3(q.d.name)}</b><i>${esc3(trunca(mestre.fala,95))}</i>`:` <span>${esc3(mestre.fala||'avaliando')}</span>`}`;
      if(mestre.tag._h!==txt){ mestre.tag.innerHTML=txt; mestre.tag._h=txt; } }
    else mestre.tag.style.display='none'; }
  for(const o of robots.values()){
    const g=o.m.g; tmp.set(g.position.x,g.position.y+2.45,g.position.z);
    const dist=tmp.distanceTo(cam); tmp.project(camera);
    const show=tmp.z<1&&(dist<52||o.id===selId||(o.d.pos&&dist<80));
    if(!show){ o.tag.style.display='none'; continue; }
    o.tag.style.display='';
    o.tag.style.transform=`translate(-50%,-100%) translate(${(tmp.x*.5+.5)*w}px,${(-tmp.y*.5+.5)*h}px)`;
    const b=o.d, p=b.pos;
    // só o nome e o lucro/perda (verde ou vermelho); com operação aberta, o resultado parcial dela
    const tot=p?p.upnl:(b.pnl+(b.estagio_pnl||0));
    const cls=tot>0?'up':tot<0?'down':'';
    const val=(p?(p.n>1?p.n+' op. ':(p.lado==='short'?'▼ ':'▲ ')):'')+br(tot);
    const html=`<b>${b.name}</b> <span class="${cls}">${val}</span>`;
    if(o.tag._h!==html){ o.tag.innerHTML=html; o.tag._h=html; }
    o.tag.classList.toggle('sel',o.id===selId);
    o.tag.style.zIndex=String(1000-Math.round(dist));
  }
}
let last=0;
function animate(now){
  requestAnimationFrame(animate);
  const t=now/1000, dt=Math.min(0.1,(now-last)/1000||0); last=now;
  if(fly){ fly.t=Math.min(1,fly.t+dt/1.1); const e=fly.t<.5?2*fly.t*fly.t:1-Math.pow(-2*fly.t+2,2)/2;
    camera.position.lerpVectors(fly.p0,fly.p1,e); controls.target.lerpVectors(fly.t0,fly.t1,e); if(fly.t>=1) fly=null; }
  controls.update();
  for(const o of robots.values()) step(o,dt);
  stepMestre(t,dt);
  stepCarros(dt);
  stepComite(t);
  if(poolCtx){ const c=poolCtx; const g=c.createLinearGradient(0,0,256,128); g.addColorStop(0,'#1fb5e8'); g.addColorStop(1,'#0b6fb0'); c.fillStyle=g; c.fillRect(0,0,256,128);
    c.strokeStyle='rgba(255,255,255,.35)'; c.lineWidth=2; for(let k=0;k<9;k++){ c.beginPath(); for(let x=0;x<=256;x+=8){ const y=k*15+Math.sin(x/18+t*1.6+k)*3; x?c.lineTo(x,y):c.moveTo(x,y);} c.stroke(); }
    poolTex.needsUpdate=true; }
  tvT+=dt; if(tvT>0.12){ tvT=0; drawTVs(t); }
  monT+=dt; if(monT>0.35&&S){ monT=0; for(const o of robots.values()) if(o.desk&&o.state==='idle') drawMonitor(o.desk,o.d,t); }
  for(let k=confetes.length-1;k>=0;k--){ const q=confetes[k]; q.t-=dt; q.v.y-=6*dt; q.m.position.addScaledVector(q.v,dt); q.m.rotation.x+=dt*8; q.m.rotation.y+=dt*6;
    if(q.t<=0){ scene.remove(q.m); confetes.splice(k,1); } }
  newsT+=dt; if(newsT>8){ newsT=0; newsIdx++; }
  panelT+=dt; if(panelT>15){ panelT=0; panelRot++; drawScreens(); }
  if(Math.floor(t*2)!==Math.floor((t-dt)*2)) for(const m of blink) if(Math.random()<.3) m.color.set(Math.random()<.5?'#3ddc97':'#1a2a24');
  renderer.render(scene,camera);
  placeTags();
}
function resize(){ const w=el.clientWidth, h=el.clientHeight; renderer.setSize(w,h,false); camera.aspect=w/h; camera.updateProjectionMatrix(); }

// ------------------------------------------------------------------ clique
function setupPick(){
  const ray=new T.Raycaster(), mouse=new T.Vector2(); let down=null;
  renderer.domElement.addEventListener('pointerdown',e=>{ down=[e.clientX,e.clientY]; });
  renderer.domElement.addEventListener('pointerup',e=>{
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6) return;
    const r=renderer.domElement.getBoundingClientRect(); mouse.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);
    ray.setFromCamera(mouse,camera);
    const objs=[]; for(const o of robots.values()) objs.push(o.m.g);
    const hit=ray.intersectObjects(objs,true)[0];
    if(hit&&hit.object.userData.robot){ for(const o of robots.values()) if(o.m.g===hit.object.userData.robot){ opts.onSelect&&opts.onSelect(o.id); return; } }
    const h2=ray.intersectObjects(slabs,false)[0]; if(h2&&h2.object.userData.andar!=null) flyToFloor(h2.object.userData.andar);
  });
}

// ------------------------------------------------------------------ API
function init(container,tagLayer,list,o){
  T=window.THREE; if(!T) return false;
  el=container; overlay=tagLayer; listEl=list; opts=o||{}; H=opts.h; tmp=new T.Vector3();
  scene=new T.Scene();
  camera=new T.PerspectiveCamera(42,1,0.5,900);
  renderer=new T.WebGLRenderer({antialias:true});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.6));
  if(T.sRGBEncoding) renderer.outputEncoding=T.sRGBEncoding;
  el.appendChild(renderer.domElement);
  controls=new T.OrbitControls(camera,renderer.domElement);
  controls.enableDamping=true; controls.dampingFactor=0.08; controls.maxPolarAngle=Math.PI*0.52; controls.minDistance=6; controls.maxDistance=160;
  build(); resize(); window.addEventListener('resize',resize);
  const top=yOf(ANDARES.length); camera.position.set(12,top*0.55,74); controls.target.set(-5,top*0.45,0);
  setupPick(); updateList();
  requestAnimationFrame(animate);
  return true;
}
function select(id){ selId=id; const o=robots.get(id); if(o&&opts.follow!==false){ flyToFloor(o.state==='lift'?o.target:o.andar); } }
window.Predio3D={init,sync,select,flyToFloor,flyAll,ANDARES};
})();
