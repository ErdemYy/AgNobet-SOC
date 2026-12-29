// Draws the README cover from the project's own logo and two of its own screens (docs/assets/gallery): node scripts/make_cover.cjs
// Output: docs/assets/cover-tr.png and cover-en.png. No photo or third-party picture is used.
const fs=require('fs'),path=require('path'),root=path.resolve(__dirname,'..'),out=path.join(root,'docs/assets');
const {chromium}=require(require.resolve('@playwright/test',{paths:[path.join(root,'apps/web')]}));
const logo=fs.readFileSync(path.join(root,'apps/web/src/app/icon.svg'),'utf8');
const shot=n=>'data:image/png;base64,'+fs.readFileSync(path.join(out,'gallery',n)).toString('base64');
const TEXT={
  tr:['Uyarının nedenini gösteren yerel ağ gözlemcisi',['Paket başlıkları','Sekiz açık kural','Üç deneysel model'],'Ekranlar uygulamadan; veriler kurgulanmıştır.'],
  en:['A local network observer that shows the reason for every alert',['Packet headers','Eight open rules','Three experimental models'],'Real screens of the application; the data are constructed.'],
};
const page=(lang,[line,parts,note])=>`<!doctype html><html lang="${lang}"><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}body{width:1280px;height:500px;background:radial-gradient(circle at 74% 40%,#14385a 0,#0c1628 42%,#090e1a 78%);color:#eef3fb;font-family:"Segoe UI",system-ui,sans-serif;position:relative;overflow:hidden}
.left{position:absolute;left:64px;top:0;bottom:0;width:500px;display:flex;flex-direction:column;justify-content:center;gap:20px}.left svg{width:76px;height:76px;display:block}
h1{font-size:70px;line-height:1;font-weight:650;letter-spacing:-1.5px}p{font-size:25px;line-height:1.36;color:#c4d2e6}ul{list-style:none;padding:0;display:flex;gap:18px;font-size:15.5px;color:#4fe8d8;white-space:nowrap}
small{font-size:13.5px;color:#94a4be}img{position:absolute;border:1px solid #2b456b;background:#090e1a;object-fit:cover;object-position:top;box-shadow:0 24px 60px #0009}
.pc{left:612px;top:58px;width:720px;height:405px;border-radius:14px}.tab{left:1040px;top:176px;width:196px;height:276px;border-radius:12px;border-width:4px;border-color:#22324d}</style>
<div class="left">${logo}<h1>AğNöbet</h1><p>${line}</p><ul>${parts.map(t=>`<li>${t}</li>`).join('')}</ul><small>${note}</small></div>
<img class="pc" src="${shot(`05-network-map-${lang}.png`)}"><img class="tab" src="${shot(`11-tablet-home-${lang}.png`)}"></html>`;
(async()=>{const browser=await chromium.launch();try{fs.mkdirSync(out,{recursive:true});
  const p=await browser.newPage({viewport:{width:1280,height:500},deviceScaleFactor:2});
  for(const [lang,text] of Object.entries(TEXT)){await p.setContent(page(lang,text));await p.screenshot({path:path.join(out,`cover-${lang}.png`)});console.log(`cover-${lang}.png`)}
}finally{await browser.close()}})();
