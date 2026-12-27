import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {balance, ease, wave} from './physics.mjs';

test('Radiation endpoints stay attached as phase changes',()=>{
  for(const phi of [0,1,10,100]){
    const line=wave(698,533,869,298,9,43,phi);
    assert.deepEqual(line[0],[698,533]);
    assert.deepEqual(line.at(-1),[869,298]);
    assert.ok(line.flat().every(Number.isFinite));
  }
});

test('Outgoing flux drops, then approaches the unchanged solar input',()=>{
  assert.equal(balance(0).outgoing,1);
  assert.ok(balance(.31).outgoing<.6);
  let prev=balance(.31);
  for(let i=32;i<=100;i++){
    const b=balance(i/100);
    assert.ok(b.outgoing>prev.outgoing && b.outgoing<=b.incoming);
    assert.ok(b.warming>prev.warming);
    prev=b;
  }
  assert.ok(prev.outgoing>.98);
});

test('Caption intervals do not overlap or exceed the composition',()=>{
  let last=0;
  for(const [a,b,text] of JSON.parse(readFileSync(new URL('./lines.json',import.meta.url)))){
    assert.ok(a>=last && a<b && b<=30 && text.length);
    last=b;
  }
  assert.equal(ease(3,4,5),0);
  assert.equal(ease(6,4,5),1);
});
