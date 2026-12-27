import {ease} from './physics.mjs';

export const turn = 2*Math.PI;
export function motion(t) {
  const h = Math.PI/2 * (1-ease(t,7.9,13.6));
  const x = turn * (.75*ease(t,16.5,24.3)+.25*ease(t,25.1,27.2));
  const slope = h === 0 ? Math.cos(x) : (Math.sin(x+h)-Math.sin(x))/h;
  return {x,h,slope,y:Math.sin(x)};
}
