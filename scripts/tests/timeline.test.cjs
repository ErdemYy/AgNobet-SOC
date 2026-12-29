// node --test scripts/tests/timeline.test.cjs
const test=require('node:test'),assert=require('node:assert/strict');
const {analyse,NOT_OBSERVED}=require('../lab_session/timeline.cjs');
const base=[{at:0,kind:'start'},{at:0,kind:'text',place:'bar',text:'Test sürüyor · İzole laboratuvar'},{at:500,kind:'response',method:'GET',path:'/x/attack-lab',lab:'attacking',verdicts:['normal:pass:old']},{at:1000,kind:'click',button:'session-bar-stop'}];
const good=[...base,{at:1004,kind:'request',method:'POST',path:'/x/attack-lab/stop'},{at:1010,kind:'text',place:'bar',text:'Durduruluyor…'},{at:1600,kind:'response',method:'POST',path:'/x/attack-lab/stop',status:200},
  {at:3000,kind:'stream',capture:'stopped'},{at:3400,kind:'response',method:'GET',path:'/x/attack-lab',lab:null,verdicts:['normal:cancelled:t']},{at:3410,kind:'text',place:'bar',text:null},{at:4000,kind:'end'}];
test('puts every event on the click’s clock',()=>{const r=analyse(good);assert.equal(r.valid,true);assert.deepEqual(r.ms,{request:4,answer:600,cardSaysStopping:NOT_OBSERVED,barSaysStopping:10,serverConfirmedTest:2400,serverConfirmedCapture:2000,lastRunRecorded:2400,cardGone:NOT_OBSERVED,barGone:2410,lastSessionShown:NOT_OBSERVED});assert.deepEqual(r.falseMonitoring,[]);assert.equal(r.posts,1)});
test('a wrong sentence is found however short it is, and only when it is wrong',()=>{
  const log=[...good.slice(0,-1),{at:3420,kind:'text',place:'bar',text:'İzleme sürüyor · İzole laboratuvar'},{at:3432,kind:'text',place:'bar',text:null},{at:4000,kind:'end'}];
  const [w]=analyse(log).falseMonitoring;assert.equal(w.forMs,12);assert.equal(w.painted,false);
  assert.equal(analyse([...log,{at:3425,kind:'painted',place:'bar',text:'İzleme sürüyor · İzole laboratuvar'}]).falseMonitoring[0].painted,true);
  assert.equal(analyse(log,{observationGoesOn:true}).falseMonitoring,'NOT_APPLICABLE')});
test('“stopped” before the server said so is a fault',()=>{
  const log=[...good.slice(0,7),{at:1700,kind:'text',place:'cardNote',text:'Durduruldu.'},...good.slice(7)];assert.equal(analyse(log).saidStoppedEarly,true);assert.equal(analyse(good).saidStoppedEarly,false)});
test('the result of an older session is never this one’s',()=>{
  const old=good.map(e=>e.verdicts?{...e,verdicts:['normal:pass:old']}:e);assert.equal(analyse(old).ms.lastRunRecorded,NOT_OBSERVED);
  assert.equal(analyse(good.filter(e=>e.at!==500)).ms.lastRunRecorded,NOT_OBSERVED)});
test('what was not recorded is not observed, and a late start is not valid',()=>{
  assert.equal(analyse([{at:0,kind:'start'},{at:5,kind:'end'}]).valid,false);assert.equal(analyse(good.slice(1)).valid,false);
  assert.equal(analyse([{...good[0],at:1001},...good.slice(3)]).valid,false);
  assert.equal(analyse([...base,{at:2000,kind:'end'}]).ms.serverConfirmedTest,NOT_OBSERVED)});
