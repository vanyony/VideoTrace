import {test} from 'node:test';
import assert from 'node:assert/strict';
import {motion,turn} from './slope.mjs';

test('Secant connects both points, tangent matches numerical slope',()=>{
  const d=1e-5;
  for(let frame=0;frame<720;frame++){
    const {x,h,y,slope}=motion(frame/24);
    assert.ok(Number.isFinite(slope));
    if(h>0) assert.ok(Math.abs(y+slope*h-Math.sin(x+h))<1e-10);
    else assert.ok(Math.abs(slope-(Math.sin(x+d)-Math.sin(x-d))/(2*d))<1e-9);
  }
});
test('One period, with a horizontal tangent at the trough',()=>{
  assert.equal(motion(0).slope,2/Math.PI);
  assert.equal(motion(15).slope,1);
  assert.ok(Math.abs(motion(25).slope)<1e-12);
  assert.equal(motion(29).x,turn);
});
