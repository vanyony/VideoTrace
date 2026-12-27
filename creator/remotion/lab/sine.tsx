import React from 'react';
import {AbsoluteFill,Audio,Composition,registerRoot,staticFile,useCurrentFrame} from 'remotion';
import {motion,turn} from './slope.mjs';
import {ease} from './physics.mjs';
import lines from './sine.json';

const cyan='#60e9d0', gold='#ffce66', pink='#ff879e', paper='#f4f4ff', muted='#96a5bd';
const mix=(a:number,b:number,q:number)=>a+(b-a)*q;
const seq=(n:number)=>Array.from({length:n},(_,i)=>i);
function curve(a:number,b:number,X:(x:number)=>number,Y:(x:number)=>number){
  return seq(281).map(i=>{
    const u=mix(a,b,i/280);
    return (i?'L':'M')+X(u).toFixed(2)+' '+Y(u).toFixed(2);
  }).join(' ');
}
function Dot({x,y,c}:{x:number,y:number,c:string}){
  return <g transform={`translate(${x} ${y})`}>
    <circle r={21} fill={c} opacity=".13"/><circle r={10} fill={c} stroke="#081320" strokeWidth={3}/>
    <circle r={3} fill="white"/>
  </g>
}
const math='Cambria Math, Times New Roman, serif';
function Sine({voice}:{voice:boolean}){
  const t=useCurrentFrame()/24;
  const {x,h,y,slope}=motion(t);
  const intro=ease(t,3.1,4.15), split=ease(t,15,16.65), sec=ease(t,4.65,6.1), end=ease(t,26.95,27.8);
  const ox=mix(248,195,split), oy=mix(475,203,split), k=mix(275,146,split), v=mix(275,99,split);
  const X=(u:number)=>ox+k*u, Y=(u:number)=>oy-v*u, D=(u:number)=>480-v*u;
  const px=X(x),py=Y(y),qx=X(x+h),qy=Y(Math.sin(x+h));
  const extent=mix(2.06,.91,split);
  const cap=lines.find(([a,b])=>t>=Number(a)&&t<Number(b));
  const chapter=t<15?'01    /    从割线到切线':'02    /    让斜率留下轨迹';
  const showB=(1-ease(t,11.4,13.45))*ease(t,4.25,5);
  const mark=ease(t,23.45,24.2);
  return <AbsoluteFill style={{background:'radial-gradient(ellipse at 70% 40%,#14203a,#050912 85%)',color:paper,fontFamily:'Microsoft YaHei,sans-serif'}}>
    {voice&&<Audio src={staticFile('voice.wav')}/>}
    <svg width="1280" height="720" fill={paper} fontSize="23">
      <defs>
        <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
          <path d="M48 0H0V48" stroke="#9cb2df" opacity=".105" fill="none"/>
        </pattern>
        <clipPath id="field"><rect x={mix(55,178,split)} y="80" width={mix(780,1042,split)} height={mix(523,256,split)}/></clipPath>
        <linearGradient id="fade"><stop stopColor={cyan}/><stop offset="1" stopColor={gold}/></linearGradient>
      </defs>
      <rect width="1280" height="720" fill="url(#grid)" opacity={intro}/>
      <g opacity={1-intro}>
        {intro<1&&seq(43).map(i=><path key={i} d={curve(0,turn*1.3,u=>492+u*100,u=>345+Math.sin(u-t*.85+i*.052)*151+i*1.6-34)}
          fill="none" stroke="url(#fade)" opacity={i===0||i===42?.94:.17} strokeWidth={i===0||i===42?4:1.3}/>)}
        <text x="79" y="199" fill={cyan} letterSpacing="5">微积分   /   斜率</text>
        <text x="73" y="304" fontSize="73" fontWeight="bold">正弦里</text>
        <text x="73" y="399" fontSize="64" fontWeight="bold" fill={gold}>藏着什么？</text>
        <text x="79" y="504" fontFamily={math} fontSize="47" fill={muted}>sin x   →   ?</text>
      </g>
      <g opacity={intro}>
        <text x="64" y="57" fill={muted} letterSpacing="3">{chapter}</text>
        <text x="1190" y="57" textAnchor="end" fontFamily={math} fontSize="30" fill={cyan}>y = sin x</text>
        <g clipPath="url(#field)">
          <path d={`M55 ${oy}H1220 M${ox} 80V610`} stroke="#8796ad" strokeWidth="1.6"/>
          {[-1,1].map(i=><path key={i} d={`M65 ${Y(i)}H1215`} stroke="#65768e" strokeDasharray="5 8" opacity=".65"/>)}
          <path d={curve(-1,turn+.9,X,u=>Y(Math.sin(u)))} stroke={cyan} fill="none" strokeWidth="5"/>
          <g opacity={sec*showB}>
            <path d={`M${px} ${py}H${qx}V${qy}Z`} fill={gold} fillOpacity=".095" stroke={gold} strokeWidth="2" strokeDasharray="7 7"/>
            <text x={(px+qx)/2} y={py+43} fill={gold} fontSize="30" fontFamily={math}>h</text>
            <text x={qx+16} y={(py+qy)/2} fill={gold} fontSize="30" fontFamily={math}>sin h</text>
          </g>
          <path d={curve(x-extent,x-extent+2*extent*sec,X,u=>Y(y+slope*(u-x)))} stroke={gold} fill="none" strokeWidth="4"/>
          <g opacity={showB}><Dot x={qx} y={qy} c={pink}/><text x={qx-24} y={qy-28} fill={pink}>B</text></g>
        </g>
        <g opacity={1-split}>
          <text x={px-45} y={py-23} fill={cyan}>A</text>
          <g transform="translate(890 169)">
            <text fill={muted}>{h>0?'割线斜率':'原点处的切线斜率'}</text>
            <g fontFamily={math} fontSize="49">
              <text y="106" fill={gold}>{h>0?'m =':'lim'}</text>
              <text x="181" y="73" textAnchor="middle">sin h</text>
              <path d="M112 90H250" stroke={paper} strokeWidth="2"/>
              <text x="181" y="140" textAnchor="middle">h</text>
              <text x={h>0?0:4} y={h>0?207:140} fontSize="30" fill={pink}>{h>0?h<.001?'0 < h < 0.001':'h = '+h.toFixed(3):'h → 0'}</text>
              <text y="296" fill={gold} fontSize="68">{h>0?'≈ '+slope.toFixed(3):'m = 1'}</text>
            </g>
          </g>
        </g>
        <g opacity={split}>
          <path d={`M55 480H1210M${ox} 351V606`} stroke="#8796ad" strokeWidth="1.6"/>
          <text x="66" y="146" fill={cyan}>高度</text><text x="66" y="423" fill={gold}>斜率</text>
          {[-1,1].map(i=><g key={i}>
            <path d={`M160 ${D(i)}H1210`} stroke="#65768e" strokeDasharray="5 8" opacity=".65"/>
            {[Y(i),D(i)].map((a,j)=><text key={j} x="133" y={a+7} fill={muted} fontFamily={math}>{i}</text>)}
          </g>)}
          {['0','π/2','π','3π/2','2π'].map((s,i)=><text key={s} x={X(i*turn/4)} y="619" textAnchor="middle" fontFamily={math} fill={muted} fontSize="26">{s}</text>)}
          <path d={curve(0,x,X,u=>D(Math.cos(u)))} stroke={gold} strokeWidth="5" fill="none"/>
          <g opacity={1-end}>
            <path d={`M${px} ${py}V${D(slope)}`} stroke={paper} opacity=".83" strokeWidth="2" strokeDasharray="6 7"/>
            <text x="620" y="57" fontFamily={math} fill={gold} fontSize="31">m = {Math.abs(slope)<.005?'0.00':slope.toFixed(2)}</text>
          </g>
          <Dot x={px} y={D(slope)} c={gold}/>
          {[turn/4,3*turn/4].map(u=><g key={u} opacity={mark}>
            <path d={`M${X(u)} ${Y(Math.sin(u))}V480`} stroke={pink} strokeDasharray="4 6" strokeWidth="2"/>
            <path d={`M${X(u)-67} ${Y(Math.sin(u))}h134`} stroke={pink} strokeWidth="4"/>
            <Dot x={X(u)} y={480} c={pink}/>
          </g>)}
          <text x="620" y="59" fontFamily={math} fill={gold} fontSize="39" textAnchor="middle" opacity={end}>(sin x)′ = cos x</text>
        </g>
        <Dot x={px} y={py} c={cyan}/>
      </g>
    </svg>
    {cap&&<div style={{position:'absolute',bottom:30,alignSelf:'center',fontSize:29,letterSpacing:1}}>{cap[2]}</div>}
  </AbsoluteFill>
}
registerRoot(()=><Composition id="Sine" component={Sine} defaultProps={{voice:false}} width={1280} height={720} fps={24} durationInFrames={720}/>);
