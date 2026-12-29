// Read-only: the alert records and the browser stamps of the open /threats page, as input for
// `python -m research.validation.latency_traces`. It starts nothing. The page must have shown the lab source
// (data-testid ids-source-lab_live) since before the run; call it before the page is reloaded or closed.
module.exports=async page=>{
  const origin=new URL(page.url()).origin,r=await page.request.get(origin+'/api/v1/windows/ids/alerts?source=lab_live&limit=200');
  if(r.status()!==200)throw new Error('alerts_unavailable');
  const rows=await page.$$eval('[data-testid="ids-alert"][data-visible-utc]',els=>els.map(e=>({...e.dataset})));
  return {schema:'agnobet-latency-export-v1',origin,alerts:(await r.json()).items,rows}};
