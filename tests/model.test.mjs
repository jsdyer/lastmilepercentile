import test from 'node:test';
import assert from 'node:assert/strict';
import {bracket, repeatExample} from '../web/band.mjs';
import {readFileSync} from 'node:fs';
test('repeat tests shift the middle without changing any simulated speeds',()=>{
  const expected = [120, 100, 80, 50, 20, 20, 20];
  for (let copies = 1; copies <= expected.length; copies++) {
    const {speeds, left, right, median} = repeatExample(copies);
    assert.equal(speeds.length, copies + 4);
    assert.deepEqual([...new Set(speeds)], [20, 80, 120, 180, 220]);
    assert.equal(median, expected[copies - 1]);
    assert.equal(right - left, copies % 2 ? 0 : 1);
  }
});

test('intervals and equal cutoffs',()=>{
  const p=[1,5,10,50,99],v=[1,2,2,60,130];
  assert.equal(bracket(0,v,p).label,'Below P1');
  assert.equal(bracket(2,v,p).label,'At the shared P5–P10 cutoff');
  assert.equal(bracket(42,v,p).label,'Between P10 and P50');
  assert.equal(bracket(200,v,p).label,'Above P99');
  assert.equal(bracket(60,v,p).label,'At P50');
  assert.equal(bracket(-1,v,p),null);
});
test('every published cohort matches its month and has ordered boundaries',()=>{
  const json=file=>JSON.parse(readFileSync(new URL('../web/data/'+file,import.meta.url)));
  const meta=json('status.json');let count=0;
  for (const m of meta.months) for(const d of ['download','upload']) {
    const rows=json(m.month+'-'+d+'.json');assert.equal(rows.length,m.counts[d]); count+=rows.length;
    assert.equal(new Set(rows.map(r=>JSON.stringify(r.slice(0,3)))).size,rows.length);
    for (const row of rows) {
      assert(row[4]>=meta.min_count); assert.equal(row.length,5+meta.percentiles.length);
      row.slice(5).forEach((v,i,a)=>assert(Number.isFinite(v) && v>=0 && (!i || v>=a[i-1])));
    }
  }
  assert.equal(count,meta.cohorts);
});

import {plan} from '../web/transfer.mjs';
test('simulate a decimal GB from a direction and rate alone', () => {
  assert.deepEqual(plan(100, 'download'), {rate:100, time:'1 min 20 s', fragment:'#download-mbps=100'});
  assert.equal(plan(317.124, 'upload').fragment, '#upload-mbps=317.124');
  assert.equal(plan(100000, 'download').time, '0.08 s');
  assert.equal(plan(.0001, 'download').time, '925 d 22 h 13 min 20 s');
  assert.equal(plan(8000 / 59.8, 'upload').time, '1 min');
  for (const rate of [NaN, 0, Infinity, .00001, 100001, -4, '12']) assert.equal(plan(rate, 'download'), null);
  assert.equal(plan(300, 'download&other'), null);
});
