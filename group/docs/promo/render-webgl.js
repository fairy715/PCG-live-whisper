// 3D 立體版（promo-3d.html）逐格錄成 MP4（30fps，1920×1080），加上配樂。
//   node render-webgl.js <zh|id|vi> <配樂.wav> <輸出.mp4>
//   node render-webgl.js shot <zh|id|vi> <輸出資料夾> <秒> [秒…]      只抓幾格來看
// 需要 playwright 與 three（不放進版本庫）：npm i three@0.170.0，找不到時用環境變數 THREE_DIR 指到 node_modules/three。
// 沒有顯示卡的機器用軟體算圖（SwiftShader），一格大約半秒到一秒。
const {chromium}=require('playwright');const path=require('path');const fs=require('fs');const http=require('http');const {spawn}=require('child_process');
const THREE_DIR=process.env.THREE_DIR||path.resolve(path.dirname(require.resolve('three')),'..');
const MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript','.png':'image/png','.jpg':'image/jpeg'};
const serve=()=>new Promise(res=>{const s=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]);
  const f=u.startsWith('/three/')?path.join(THREE_DIR,u.slice(7)):path.join(__dirname,path.basename(u));
  fs.readFile(f,(e,b)=>{if(e){r.writeHead(404);r.end();return}r.writeHead(200,{'content-type':MIME[path.extname(f)]||'application/octet-stream'});r.end(b)})});s.listen(0,'127.0.0.1',()=>res(s))});
(async()=>{
  const a=process.argv.slice(2);const shot=a[0]==='shot';if(shot)a.shift();const lang=a[0];
  const s=await serve();const port=s.address().port;
  const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--enable-webgl']});
  const pg=await b.newPage({viewport:{width:1920,height:1080}});pg.on('pageerror',e=>console.log('[頁面錯誤]',e.message));
  pg.on('console',m=>{if(m.type()==='error')console.log('[console]',m.text())});
  await pg.goto(`http://127.0.0.1:${port}/promo-3d.html?lang=${lang}&render=1`);await pg.waitForFunction('window.ready',null,{timeout:120000});
  if(shot){fs.mkdirSync(a[1],{recursive:true});for(const t of a.slice(2)){await pg.evaluate(x=>window.seek(x),+t);await pg.screenshot({path:path.join(a[1],`${lang}-${(+t).toFixed(2).padStart(5,'0')}.jpg`),type:'jpeg',quality:88})}}
  else{const FPS=30,DUR=await pg.evaluate('window.DUR');const [,music,out]=a;
    const ff=spawn('ffmpeg',['-loglevel','error','-y','-f','image2pipe','-framerate',String(FPS),'-i','-','-i',music,
      '-c:v','libx264','-preset','slow','-crf',process.env.CRF||'26','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
    const n=Math.round(DUR*FPS);
    for(let i=0;i<n;i++){await pg.evaluate(x=>window.seek(x),i/FPS);const buf=await pg.screenshot({type:'jpeg',quality:95});
      if(!ff.stdin.write(buf))await new Promise(r=>ff.stdin.once('drain',r));if(i%150===0)console.log(lang,'frame',i,'/',n)}
    ff.stdin.end();await new Promise(r=>ff.on('close',r));console.log('done',out)}
  await b.close();s.close();
})();
