// The V8 heap of a running web server on this computer, read through its own inspector.
const pid = Number(process.argv[2]);
process._debugProcess(pid);
(async () => {
  let at;
  for (let i = 0; i < 40 && !at; i++) {
    await new Promise(r => setTimeout(r, 100));
    at = await fetch("http://127.0.0.1:9229/json/list").then(r => r.json()).then(l => l[0].webSocketDebuggerUrl).catch(() => undefined);
  }
  const socket = new WebSocket(at);
  const ask = expression => new Promise(done => {
    socket.onmessage = e => done(JSON.parse(JSON.parse(e.data).result.result.value));
    socket.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, includeCommandLineAPI: true } }));
  });
  await new Promise(r => { socket.onopen = r; });
  const v = await ask("(()=>{const h=process.getBuiltinModule('v8').getHeapStatistics(),m=process.memoryUsage();return JSON.stringify({pid:process.pid,production:process.env.NODE_ENV,heapUsed:h.used_heap_size,heapTotal:h.total_heap_size,heapLimit:h.heap_size_limit,external:m.external,rss:m.rss})})()");
  if (v.pid !== pid) throw Error("another process answered");
  const mib = Object.fromEntries(Object.entries(v).filter(([k]) => !["pid", "production"].includes(k)).map(([k, n]) => [k + "MiB", Math.round(n / 2 ** 20 * 10) / 10]));
  console.log(JSON.stringify({ production: v.production === "production", ...mib }));
  setTimeout(() => process.exit(0), 300); // the closing inspector does not answer any more
  await ask("process.getBuiltinModule('inspector').close(), '1'");
})().catch(e => { console.error(e.message); process.exit(1); });
setTimeout(() => process.exit(1), 15_000).unref();
