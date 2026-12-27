export const clamp=x=>Math.max(0,Math.min(1,x));
export function ease(t,a,b){
  const p=clamp((t-a)/(b-a));
  return p*p*(3-2*p);
}
// Normalized conceptual response to a step in opacity. No measured units.
export function balance(x){
  const loss=ease(x,.21,.31)*Math.exp(-5*Math.max(0,x-.31));
  return {incoming:1,outgoing:1-.42*loss,warming:1-Math.exp(-5*Math.max(0,x-.31))};
}
export function wave(x,y,u,v,amplitude,wavelength,phase){
  const d=Math.hypot(u-x,v-y);
  return Array.from({length:Math.ceil(d/2)+1},(_,i)=>{
    const p=i/Math.ceil(d/2),w=amplitude*Math.sin(p*d*2*Math.PI/wavelength-phase)*Math.min(1,10*p,10*(1-p));
    return [(u-x)*p+x-w*(v-y)/d,(v-y)*p+y+w*(u-x)/d];
  });
}
