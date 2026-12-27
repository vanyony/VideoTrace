import React from 'react';
import {AbsoluteFill,Audio,Composition,OffthreadVideo,Sequence,registerRoot,staticFile,useCurrentFrame} from 'remotion';
import {clamp,ease,balance,wave} from './physics.mjs';
import lines from './lines.json';

const gold='#ffdb80',red='#ff806b',mint='#74efda',white='#f2f6ff',grey='#9cb6cf';
const path=(points:number[][])=>'M'+points.map(p=>p.join(',')).join(' L');
const label=(x:number,y:number,s:string,c=white,size=25)=>
  <text x={x} y={y} fill={c} fontSize={size} fontWeight={500}>{s}</text>;
const stars=Array.from({length:320},(_,i)=><circle key={i} cx={1280*(Math.sin(i*433.7)*.5+.5)}
  cy={(i*319.13)%720} r={i%11===0?1.7:.85} opacity={.17+(i%9)/16} fill="#d4eeff"/>);

function Ray({a,b,color,t,delay,short=false}:{a:number[],b:number[],color:string,t:number,delay:number,short?:boolean}){
  const p=ease(t,delay,delay+1.45);
  if(!p)return null;
  const points=wave(a[0],a[1],b[0],b[1],short?4:9,short?17:43,t*6);
  const line=points.slice(0,Math.max(2,Math.round(points.length*p)));
  const [x,y]=line.at(-1);
  const angle=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
  return <g stroke={color} fill="none">
    <path d={path(line)} opacity=".13" strokeWidth="12"/>
    <path d={path(line)} strokeWidth="3"/>
    <path transform={`translate(${x} ${y}) rotate(${angle})`} fill={color} d="M9 0L-10 -7L-6 0L-10 7Z"/>
  </g>
}

function Planet({t}:{t:number}){
  const wide=1-ease(t,4,8.5)+ease(t,21.6,22.95);
  const x=640+wide*277,y=1840-wide*1490,r=1300-wide*1080;
  return <g transform={`translate(${x} ${y})`}>
    <circle r={r+95} fill="url(#air)"/>
    {[18,45,78].map(h=><circle key={h} r={r+h} stroke="#78d4ff" fill="none" opacity={.33-h*.003}/>)}
    <circle r={r} fill="url(#ocean)" stroke="#acecff" strokeWidth="3"/>
    <g clipPath="url(#globe)">
      <g transform={`scale(${r/220}) rotate(${t*.8-22})`} fill="#65cdb8" opacity=".64">
        <path d="M-226 -70L-163 -167L-110 -177L-89 -152L-36 -159L-8 -126L-55 -96L-45 -65L-88 -51L-90 -18L-60 3L-93 -6L-122 -46L-149 -62L-185 -49Z M-63 4L-20 7L24 38L13 64L-12 73L-52 136L-61 95L-54 65L-82 33Z M28 -215L88 -193L56 -140L25 -132L5 -163Z M102 -44L132 -90L180 -87L212 -48L214 42L173 83L148 52L146 16L98 3Z"/>
        {[1,2,3,4,5].map(i=><ellipse key={i} rx={i*42} ry="220" stroke="#c9fbff" strokeWidth=".65" fill="none" opacity=".3"/>)}
        {Array.from({length:11},(_,i)=><path key={i} d={`M-230 ${i*40-200}q230 55 460 0`} fill="none" stroke="#d6ffff" strokeWidth=".7" opacity=".28"/>)}
      </g>
      <circle r={r} fill="url(#night)"/>
    </g>
    <clipPath id="globe"><circle r={r}/></clipPath>
    {wide>.1&&<g opacity={wide}>
      <ellipse rx={r+117} ry={r*.4} transform="rotate(-24)" stroke={mint} strokeWidth="1.5" fill="none" opacity=".6"/>
      <g transform={`rotate(-24) translate(${(r+117)*Math.cos(t*.53)} ${r*.4*Math.sin(t*.53)})`}>
        <circle r="18" fill={mint} opacity=".15"/><circle r="6" fill={mint}/>
      </g>
    </g>}
  </g>
}

function Radiation({t}:{t:number}){
  const hit=ease(t,9.3,10.6),capture=ease(t,15.5,16.7);
  const jiggle=4*capture*Math.sin(t*17);
  return <g opacity={ease(t,7.9,8.6)*(1-ease(t,21.5,22.45))}>
    <circle cx="160" cy="143" r="150" fill="url(#sun)"/>
    <circle cx="160" cy="143" r="45" fill={gold}/>
    {Array.from({length:24},(_,i)=><path key={i} transform={`translate(160 143) rotate(${i*15+t*3})`} d="M0 56V70" stroke={gold} opacity=".7"/>)}
    {[-1,0,1].map(i=><Ray key={i} a={[218+i*22,200-i*17]} b={[540+i*40,542]} t={t} delay={8.05+i*.17} short color={gold}/>)}
    {label(260,167,'太阳短波辐射',gold)}
    <ellipse cx="540" cy="544" rx="210" ry="83" opacity={hit} fill="url(#sun)"/>
    <g opacity={hit}>{label(440,601,'地表升温 ↑',gold,30)}</g>
    <Ray a={[630,531]} b={[636,76]} color={red} t={t} delay={12}/>
    <g opacity={ease(t,12,13)}>{label(451,109,'逸向太空',red)}</g>
    <Ray a={[698,533]} b={[869,298]} color={red} t={t} delay={14.45}/>
    <g opacity={ease(t,12.5,13.4)}>{label(770,476,'地表红外辐射',red)}</g>
    <g opacity={ease(t,14,15.45)} transform="translate(891 268)">
      <circle r={74+jiggle} fill="url(#heat)" opacity={capture}/>
      <g transform="rotate(18)">
        <path d="M-48 0H48" stroke={grey} strokeWidth="9"/>
        {[-1,1].map(i=><circle key={i} cx={i*(44+jiggle)} r="19" fill={red}/>)}
        <circle r="24" fill="#a2b9da"/>
      </g>
      {label(76,-2,'CO₂',mint,36)}
      {label(76,32,t<18.8?'吸收红外线':'向各处辐射',white,22)}
    </g>
    {[[838,65],[1174,109],[1152,631],[972,576],[695,235]].map((b,i)=>
      <Ray key={i} a={[891+(b[0]-891)*.22,268+(b[1]-268)*.22]} b={b} color={red} t={t} delay={18.7+i*.16}/>)}
  </g>
}

function BalancePlot({t}:{t:number}){
  const p=clamp((t-22)/7.2);
  const curve=Array.from({length:Math.floor(220*p)+1},(_,i)=>[90+510*i/220,310+(1-balance(i/220).outgoing)*340]);
  const [x,y]=curve.at(-1)!;
  return <g opacity={ease(t,22.6,23.45)}>
    {label(77,160,'地球的能量收支',white,48)}
    {label(80,225,'吸收的阳光',gold,24)}{label(264,225,'散向太空的红外辐射',red,24)}
    <path d="M90 266V504H620" stroke={grey} fill="none" strokeWidth="2"/>
    <path d="M90 310H605" stroke={gold} strokeWidth="4" strokeDasharray="8 6"/>
    <path d={path(curve)+' L'+x+' 310Z'} fill={red} opacity=".19"/>
    <path d={path(curve)} stroke={red} strokeWidth="4" fill="none"/>
    <circle cx={x} cy={y} r="7" fill={red}/>
    {label(90,548,'示意曲线',grey,19)}{label(537,548,'时间 →',grey,20)}
    <g opacity={ease(t,24.2,25)}>
      {label(315,453,'能量积累',red,22)}
      <path d="M303 445L259 386" stroke={red}/>
    </g>
    <g opacity={ease(t,26,27)}>
      <rect x="788" y="311" width="258" height="76" rx="38" fill="#081529" opacity=".88"/>
      {label(823,360,balance(p).warming>.95?'新的平衡':'地表升温',mint,36)}
    </g>
  </g>
}

function SourceInsert({t,start,duration,trim,src,credit}:{t:number,start:number,duration:number,trim:number,src:string,credit:string}){
  const p=ease(t,start,start+.45)*(1-ease(t,start+duration-.48,start+duration));
  return <Sequence from={Math.round(start*24)} durationInFrames={Math.round(duration*24)}>
    <AbsoluteFill style={{opacity:p,alignItems:'center',justifyContent:'center',background:'#050d1bec'}}>
      <div style={{width:924,transform:`scale(${.8+p*.2}) translateY(-15px)`}}>
        <div style={{color:mint,fontSize:20,letterSpacing:2,marginBottom:12}}>{credit}</div>
        <OffthreadVideo muted trimBefore={Math.round(trim*24)} src={staticFile(src)}
          style={{width:'100%',aspectRatio:'16 / 9',objectFit:'cover',borderRadius:16}}/>
      </div>
    </AbsoluteFill>
  </Sequence>
}

function Film({voice}:{voice:boolean}){
  const t=useCurrentFrame()/24;
  const line=lines.find(([start,end])=>t>=Number(start)&&t<Number(end));
  return <AbsoluteFill style={{background:'#050c1b',fontFamily:'Microsoft YaHei, sans-serif',color:white}}>
    {voice&&<Audio src={staticFile('voice.wav')}/>}
    <svg width="1280" height="720">
      <defs>
        <radialGradient id="sky"><stop stopColor="#142d4b"/><stop offset="1" stopColor="#050c1b"/></radialGradient>
        <radialGradient id="ocean" cx=".32" cy=".18" r=".85"><stop stopColor="#54bece"/><stop offset="1" stopColor="#06335f"/></radialGradient>
        <radialGradient id="night" cx=".2" cy=".2" r=".83"><stop stopColor="#061331" stopOpacity="0"/><stop offset="1" stopColor="#040e27" stopOpacity=".93"/></radialGradient>
        <radialGradient id="air"><stop offset=".7" stopColor="#39afff" stopOpacity=".6"/><stop offset="1" stopColor="#39afff" stopOpacity="0"/></radialGradient>
        {['sun','heat'].map((id,i)=><radialGradient id={id} key={id}><stop stopColor={i?red:gold}/><stop offset="1" stopColor={i?red:gold} stopOpacity="0"/></radialGradient>)}
      </defs>
      <ellipse cx="800" cy="415" rx="800" ry="540" fill="url(#sky)"/>
      <g transform={`translate(${-t*.9} 0)`}>{stars}</g>
      <Planet t={t}/>
      <g opacity={1-ease(t,3.75,4.45)} transform={`translate(0 ${22*(1-ease(t,0,1))})`}>
        {label(88,214,'01    /    大气物理',mint,25)}
        <text x="82" y="323" fill={white} fontSize="76" fontWeight="700">落日之后，</text>
        <text x="82" y="416" fill={gold} fontSize="65" fontWeight="700">热量去了哪里？</text>
        <path d="M88 470H560" stroke={grey} opacity=".5"/>
        {label(88,520,'温室效应  ·  一束光的旅程',grey,26)}
      </g>
      <Radiation t={t}/><BalancePlot t={t}/>
    </svg>
    <SourceInsert t={t} start={3.8} duration={4.7} trim={45.45} src="clip.mp4" credit="原片节选   /   NASA  ·  What Is the Greenhouse Effect?"/>
    {line&&<div style={{position:'absolute',bottom:29,alignSelf:'center',fontSize:29,background:'#040a17da',padding:'8px 26px',borderRadius:12}}>{line[2]}</div>}
  </AbsoluteFill>
}
registerRoot(()=><Composition id="Atmosphere" component={Film} defaultProps={{voice:false}} width={1280} height={720} fps={24} durationInFrames={720}/>);
