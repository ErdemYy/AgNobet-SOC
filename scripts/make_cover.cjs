// Draws the README cover from the project's own logo (apps/web/src/app/icon.svg): node scripts/make_cover.cjs
// Output: docs/assets/cover-tr.png and cover-en.png. No photo, font file or third-party picture is used.
const fs=require('fs'),path=require('path'),root=path.resolve(__dirname,'..'),out=path.join(root,'docs/assets');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.join(root,'apps/web')]}));
const logo=fs.readFileSync(path.join(root,'apps/web/src/app/icon.svg'),'utf8');
const TEXT={
  tr:['Uyarının nedenini gösteren yerel ağ gözlemcisi',['Koşul','Sınır','Ölçülen'],[['Farklı port','≥ 20','25'],['Veri taşınan pay','≤ 0,2','0']],'Örnek değerler. Bir belirtidir, saldırı kanıtı değildir.'],
  en:['A local network observer that shows the reason for every alert',['Condition','Limit','Measured'],[['Distinct ports','≥ 20','25'],['Share with data','≤ 0.2','0']],'Example values. An indication, not proof of an attack.'],
};
const orbit=(rx,ry,moon,r)=>{const t=moon*Math.PI/180;return `<ellipse rx="${rx}" ry="${ry}"/><circle cx="${(rx*Math.cos(t)).toFixed(1)}" cy="${(ry*Math.sin(t)).toFixed(1)}" r="${r}" fill="#37c6df" stroke="none"/>`};
const page=(lang,[line,head,rows,note])=>`<!doctype html><html lang="${lang}"><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}body{width:1280px;height:440px;background:#070c14;color:#eef3f8;font-family:"Segoe UI",system-ui,sans-serif;position:relative;overflow:hidden}
.sky{position:absolute;inset:0;mask-image:linear-gradient(90deg,transparent 46%,#000 62%)}.left svg{margin-left:-10px}.left{position:absolute;left:72px;top:0;bottom:0;width:620px;display:flex;flex-direction:column;justify-content:center;gap:22px}
.left svg{width:84px;height:84px;display:block}h1{font-size:76px;line-height:1;font-weight:650;letter-spacing:-1.5px}p{font-size:27px;line-height:1.35;color:#a9c4cf;max-width:560px}
.card{position:absolute;right:72px;top:92px;width:452px;background:#0d1720;border:1px solid #24404d;border-radius:14px;padding:24px 28px 20px}
table{width:100%;border-collapse:collapse;font-size:21px}th{font-size:15px;font-weight:500;color:#8fb0bd;text-align:left;padding-bottom:10px}td{padding:13px 0;border-top:1px solid #1d323d}
th+th,td+td{text-align:right}td:nth-child(2){color:#37c6df}td:last-child{font-weight:650;font-size:25px}small{display:block;border-top:1px solid #1d323d;padding-top:14px;font-size:15px;line-height:1.4;color:#8fb0bd}</style>
<svg class="sky" viewBox="0 0 1280 440"><g transform="translate(985 220) rotate(-28)" fill="none" stroke="#1c3a48" stroke-width="1.5">${orbit(380,188,205,6)}${orbit(520,258,338,8)}${orbit(680,337,190,5)}</g></svg>
<div class="left">${logo}<h1>AğNöbet</h1><p>${line}</p></div>
<div class="card"><table><tr>${head.map(t=>`<th>${t}</th>`).join('')}</tr>${rows.map(r=>`<tr>${r.map(t=>`<td>${t}</td>`).join('')}</tr>`).join('')}</table><small>${note}</small></div></html>`;
(async()=>{const browser=await chromium.launch();try{fs.mkdirSync(out,{recursive:true});
  const p=await browser.newPage({viewport:{width:1280,height:440},deviceScaleFactor:2});
  for(const [lang,text] of Object.entries(TEXT)){await p.setContent(page(lang,text));await p.screenshot({path:path.join(out,`cover-${lang}.png`)});console.log(`cover-${lang}.png`)}
}finally{await browser.close()}})();
