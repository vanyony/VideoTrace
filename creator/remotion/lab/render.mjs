import {bundle} from '@remotion/bundler';
import {openBrowser,selectComposition,renderMedia,renderStill} from '@remotion/renderer';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import fs from 'node:fs';


const root=fileURLToPath(new URL('.',import.meta.url));
const data=path.resolve(root,'../../data');
const sine=process.argv.includes('--sine');
const out=path.join(data,'animation-first',sine?'sine':'');
const source=path.resolve(process.env.LAB_SOURCE || path.join(data,'real-video-test/nasa-greenhouse-55s.mp4'));
fs.mkdirSync(out,{recursive:true});
const temp=fs.mkdtempSync(path.join(out,'build-'));
let browser;
try {
  if(!sine) fs.copyFileSync(source,path.join(temp,'clip.mp4'));

  const voice=process.env.LAB_VOICE || path.join(out,'voice.wav');
  if (!process.argv.includes('--silent')) fs.copyFileSync(voice,path.join(temp,'voice.wav'));
  const serveUrl=await bundle({entryPoint:path.join(root,sine?'sine.tsx':'film.tsx'),publicDir:temp,outDir:temp+'-bundle'});
  const browserExecutable=process.env.REMOTION_BROWSER_EXECUTABLE ||
    ['C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(p=>fs.existsSync(p));
  browser=await openBrowser('chrome',{browserExecutable,chromeMode:browserExecutable?'chrome-for-testing':'headless-shell'});
  const config={serveUrl,puppeteerInstance:browser,inputProps:{voice:!process.argv.includes('--silent')}};
  const composition=await selectComposition({...config,id:sine?'Sine':'Atmosphere'});
  if(process.argv.includes('--stills')){
    for(const s of (sine?[2,6,10,14,19,22,25,29]:[2,6,10,14,17,21,23,29])){
      await renderStill({...config,composition,frame:s*24,output:path.join(out,s+'.png'),imageFormat:'png'});
    }
  }else{
    await renderMedia({...config,composition,outputLocation:path.join(out,sine?'sine.mp4':'atmosphere.mp4'),codec:'h264',
      concurrency:4,crf:16,onProgress:({renderedFrames})=>{if(renderedFrames>0 && renderedFrames%120===0)console.log(renderedFrames)}});
  }
}finally{
  if(browser)await browser.close({silent:true});
  fs.rmSync(temp+'-bundle',{recursive:true,force:true});fs.rmSync(temp,{recursive:true,force:true});
}
