import React, { useEffect, useState } from 'react';
import styles from '../styles/VideoToolsTab.module.css';
import type {DownloadTask, MediaItem} from '../../shared/types';

type Operation = 'gif' | 'clip' | 'frame';
type ToolView = 'playback' | 'edit' | 'frame';
type VideoStatus = {
  ok:boolean; error?:string; speed?:number; volume?:number;
  muted?:boolean; currentTime?:number; duration?:number|null;
  loop?:{start:number;end:number}|null;
  rect?:{x:number;y:number;width:number;height:number;viewportWidth:number;viewportHeight:number};
};
const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 3];

function send<T>(type:string,payload:unknown):Promise<T> {
  return new Promise((resolve,reject)=>{
    chrome.runtime.sendMessage({type,payload},(response:T & {error?:string})=>{
      const error = chrome.runtime.lastError?.message || response?.error;
      if (error) reject(new Error(error));
      else resolve(response);
    });
  });
}

export function VideoToolsTab({tabId, completedVideos, detectedVideos = [], currentPageUrl}:{
  tabId:number|null;completedVideos:DownloadTask[];detectedVideos?:MediaItem[];currentPageUrl?:string;
}):React.ReactElement {
  const [status,setStatus] = useState<VideoStatus|null>(null);
  const [activeView,setActiveView] = useState<ToolView>('playback');
  const [busy,setBusy] = useState(false);
  const [sourceTask,setSourceTask] = useState('__active__');
  const [message,setMessage] = useState('');
  const [start,setStart] = useState('0');
  const [end,setEnd] = useState('5');
  const [fps,setFps] = useState(12);
  const [width,setWidth] = useState(480);

  async function control(command: Record<string,unknown>) {
    if(!tabId)return;
    try {
      const result = await send<VideoStatus>('VIDEO_CONTROL',{tabId,command});
      if (!result?.ok) throw new Error(result?.error || 'Video kontrol edilemedi');
      setStatus(result);
      setMessage('');
      if (command.action === 'status' && !status) {
        setStart(String(Math.floor(result.currentTime || 0)));
        setEnd(String(Math.floor(result.currentTime || 0)+5));
      }
    } catch(error) {
      setMessage(error instanceof Error?error.message:'Video kontrolü başarısız');
    }
  }

  useEffect(()=>{
    setStatus(null);
    setMessage('');
    if(tabId) void control({action:'status'});
    // tabId change only, not every status update
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[tabId]);

  async function markTime(which:'start'|'end') {
    if(!tabId)return;
    try {
      const result=await send<VideoStatus>('VIDEO_CONTROL',{tabId,command:{action:'status'}});
      if(!result?.ok || typeof result.currentTime!=='number')
        throw new Error(result?.error || 'Video zamanı okunamadı');
      const time=result.currentTime.toFixed(1);
      if(which==='start')setStart(time);
      else setEnd(time);
      setStatus(result);
      setMessage('');
    } catch(error) {
      setMessage(error instanceof Error?error.message:'Video zamanı okunamadı');
    }
  }

  async function capturePageFrame() {
    if (!tabId || busy)return;
    setBusy(true);
    try {
      const data = await send<VideoStatus>('VIDEO_CONTROL',{tabId,command:{action:'status'}});
      if(!data?.ok || !data.rect) throw new Error(data?.error || 'Video ekranı bulunamadı');
      const rect = data.rect;
      if(rect.width<=0 || rect.height<=0 || rect.viewportWidth<=0 || rect.viewportHeight<=0)
        throw new Error('Video alanı görünür değil');
      const currentTab = await chrome.tabs.get(tabId);
      if (!currentTab.active)throw new Error('İşlem için video sekmesini etkinleştirin');
      const screenshot = await chrome.tabs.captureVisibleTab(currentTab.windowId, {format:'png'});
      const picture = new Image();
      await new Promise<void>((resolve,reject)=>{
        picture.onload=()=>resolve();picture.onerror=()=>reject(new Error('Kare görüntüsü okunamadı'));
        picture.src=screenshot;
      });
      const scaleX=picture.naturalWidth/rect.viewportWidth;
      const scaleY=picture.naturalHeight/rect.viewportHeight;
      const left=Math.max(0,Math.floor(rect.x*scaleX));
      const top=Math.max(0,Math.floor(rect.y*scaleY));
      const width=Math.min(picture.naturalWidth-left,Math.floor(rect.width*scaleX));
      const height=Math.min(picture.naturalHeight-top,Math.floor(rect.height*scaleY));
      if(width<2 || height<2)throw new Error('Video görüntüsü kadraj dışında');
      const canvas=document.createElement('canvas');
      canvas.width=width;canvas.height=height;
      const ctx=canvas.getContext('2d');
      if(!ctx)throw new Error('Ekran görüntüsü oluşturulamadı');
      ctx.drawImage(picture,left,top,width,height,0,0,width,height);
      await chrome.downloads.download({
        url:canvas.toDataURL('image/png'),
        filename:'Kapcatch/kare-'+new Date().toISOString().replace(/[:.]/g,'-')+'.png',
        saveAs:true,
      });
      setMessage('Video karesi PNG olarak kaydedildi.');
    } catch(error) {
      setMessage(error instanceof Error?error.message:'Kare yakalanamadı');
    } finally {setBusy(false);}
  }

  const socialHosts = /^(?:https:\/\/)(?:(?:www|m|mobile)\.)?(?:youtube\.com|youtu\.be|x\.com|twitter\.com|instagram\.com|tiktok\.com|facebook\.com|fb\.watch|vimeo\.com|reddit\.com|redd\.it|pinterest\.com|pin\.it)(?:\/|$)/i;
  const socialUrl = sourceTask==='__active__' ? (currentPageUrl || '') :
    sourceTask.startsWith('__detected_') ? (()=>{
      const index=Number(sourceTask.slice('__detected_'.length));
      const item=detectedVideos.filter(v=>v.type==='video')[index];
      return item && socialHosts.test(item.url) ? item.url : item?.pageUrl || '';
    })() : '';
  const socialSource = sourceTask==='__active__'||sourceTask.startsWith('__detected_');
  const a=Number(start), b=Number(end);
  const validStart=start.trim()!==''&&Number.isFinite(a)&&a>=0;
  const validEnd=end.trim()!==''&&Number.isFinite(b)&&b>a;
  const validTime=validStart&&validEnd&&b-a<=30;
  const validLoopTime=validStart&&validEnd&&b-a<=300
    &&(status?.duration==null||b<=status.duration+0.1);
  async function create(operation:Operation) {
    if (busy)return;
    if (!validStart|| (operation!=='frame'&&!validTime)){
      setMessage('Geçerli başlangıç/bitiş saniyelerini girin (kesit en fazla 30 saniye).');
      return;
    }
    if(socialSource && !socialHosts.test(socialUrl)){
      setMessage('Desteklenen bir sosyal medya video sayfası seçin.');
      return;
    }
    setBusy(true);
    setMessage(socialSource?'Video bölümü alınıyor ve işleniyor…':'Yerel video seçimi veya işlem başlatılıyor…');
    try {
      const response = await send<{result:{cancelled?:boolean;path?:string}}>('VIDEO_TOOL',{
        operation,start:a,end:b,fps,width,userConfirmed:true,
        taskId:!socialSource && sourceTask ? sourceTask : undefined,
        sourceMode:socialSource?'social':'local',
        pageUrl:socialSource?socialUrl:undefined,
        tabId:socialSource?tabId:undefined,
      });
      if (response?.result?.cancelled) {
        setMessage('Dosya seçimi iptal edildi.');
      } else if(response?.result?.path) {
        setMessage('Dosya oluşturuldu: '+response.result.path);
      } else {
        throw new Error('Yerel video motoru geçersiz yanıt döndürdü.');
      }
    } catch(error) {
      setMessage(error instanceof Error?error.message:'Video işlenemedi');
    } finally {
      setBusy(false);
    }
  }

  const sourcePicker = <label className={styles.sourceLabel}>Kaynak video
    <select value={sourceTask} onChange={e=>setSourceTask(e.target.value)}>
      <option value="__active__">▶ Açık sekmedeki video</option>
      {detectedVideos.filter(item=>item.type==='video').map((item,index)=>
        <option key={item.id} value={'__detected_'+index}>▤ {String(item.label||item.filename||item.pageTitle||'Algılanan video').slice(0,72)}</option>)}
      <option value="">Bilgisayarımdan dosya seç…</option>
      {completedVideos.filter(task=>task.motorTaskId && task.status==='completed').map(task=>
        <option key={task.id} value={task.motorTaskId}>{task.filename || task.url}</option>)}
    </select>
  </label>;

  return <section className={styles.tools} aria-label="Video araçları">
    <div className={styles.toolTabs} role="tablist" aria-label="Video aracı seçimi">
      {([
        ['playback','Oynatma'],
        ['edit','GIF / Kesme'],
        ['frame','Kare Yakala'],
      ] as const).map(([id,title])=><button key={id} type="button" role="tab"
        aria-selected={activeView===id}
        className={activeView===id?styles.toolTabActive:styles.toolTab}
        onClick={()=>{setActiveView(id);setMessage('');}}>{title}</button>)}
    </div>

    {activeView==='playback' && <div className={styles.card} role="tabpanel">
      <h3>Oynatma kontrolü</h3>
      <p className={styles.hint}>Açık sekmedeki videoyu kontrol et. Bu işlem video indirmez.</p>
      <button className={styles.secondary} onClick={()=>void control({action:'status'})} disabled={!tabId}>Videoyu algıla / yenile</button>
      {status?.ok && <p className={styles.detail}>Konum: {(status.currentTime||0).toFixed(1)} sn ·
        Hız: {status.speed}x {status.duration!=null?' · Süre: '+status.duration.toFixed(1)+' sn':''}</p>}
      <h4>Oynatma hızı</h4>
      <div className={styles.speeds}>
        {SPEEDS.map(value=><button key={value}
          className={status?.speed===value?styles.selected:styles.secondary}
          onClick={()=>void control({action:'speed',value})} disabled={!tabId}>{value}x</button>)}
      </div>
      <h4>Ses seviyesi</h4>
      <div className={styles.inline}>
        <input aria-label="Ses seviyesi" type="range" min="0" max="100" step="5"
          value={Math.round((status?.volume??1)*100)}
          onChange={e=>void control({action:'volume',value:Number(e.target.value)/100})} disabled={!tabId}/>
        <span>{Math.round((status?.volume??1)*100)}%</span>
        <button className={styles.secondary} onClick={()=>void control({action:'mute',value:!status?.muted})}
          disabled={!tabId}>{status?.muted?'Sesi aç':'Sessiz'}</button>
      </div>
      <h4>A–B tekrar</h4>
      <div className={styles.inline}>
        <label>Başlangıç (sn) <input type="number" min="0" step="0.1" value={start} onChange={e=>setStart(e.target.value)}/></label>
        <label>Bitiş (sn) <input type="number" min="0" step="0.1" value={end} onChange={e=>setEnd(e.target.value)}/></label>
      </div>
      <div className={styles.inline}>
        <button className={styles.secondary} onClick={()=>void markTime('start')} disabled={!tabId}>A = Şimdi</button>
        <button className={styles.secondary} onClick={()=>void markTime('end')} disabled={!tabId}>B = Şimdi</button>
      </div>
      <div className={styles.inline}>
        <button className={styles.primary} onClick={()=>void control({action:'loop',start:a,end:b})}
          disabled={!tabId||!validLoopTime}>Tekrarla</button>
        <button className={styles.secondary} onClick={()=>void control({action:'clearLoop'})} disabled={!tabId}>Tekrarı kaldır</button>
      </div>
    </div>}

    {activeView==='edit' && <div className={styles.card} role="tabpanel">
      <h3>GIF / Video kesme</h3>
      <p className={styles.hint}>İndirdiğin veya bilgisayarından seçtiğin bir videonun belirli bölümünü kaydet. Kaynak dosya korunur.</p>
      {sourcePicker}
      <div className={styles.inline}>
        <label>Başlangıç (sn) <input type="number" min="0" step="0.1" value={start} onChange={e=>setStart(e.target.value)}/></label>
        <label>Bitiş (sn) <input type="number" min="0" step="0.1" value={end} onChange={e=>setEnd(e.target.value)}/></label>
      </div>
      <div className={styles.inline}>
        <label>GIF genişliği <select value={width} onChange={e=>setWidth(Number(e.target.value))}>
          {[320,480,640,960].map(x=><option key={x} value={x}>{x} px</option>)}
        </select></label>
        <label>Kare hızı <select value={fps} onChange={e=>setFps(Number(e.target.value))}>
          {[8,12,15,20].map(x=><option key={x} value={x}>{x} FPS</option>)}
        </select></label>
      </div>
      <div className={styles.actions}>
        <button className={styles.primary} disabled={busy||!validTime} onClick={()=>void create('gif')}>GIF oluştur</button>
        <button className={styles.secondary} disabled={busy||!validTime} onClick={()=>void create('clip')}>MP4 kes</button>
      </div>
      <p className={styles.hint}>Sosyal medya seçilirse yalnızca onayladığın bölüm geçici olarak alınır ve GIF/MP4 oluşturulur; indirilmiş dosyalar kaynak klasöründe, sosyal medya çıktıları İndirilenler klasöründe saklanır. En fazla 30 saniye. Native Host v7 ve FFmpeg gerektirir.</p>
    </div>}

    {activeView==='frame' && <div className={styles.card} role="tabpanel">
      <h3>Kare yakala</h3>
      <p className={styles.hint}>Açık sayfadaki videodan veya bilgisayarındaki bir videodan PNG oluştur.</p>
      <button className={styles.primary} onClick={()=>void capturePageFrame()}
        disabled={!tabId||busy}>Sayfadaki video karesini PNG kaydet</button>
      <div className={styles.divider} />
      {sourcePicker}
      <label>Görüntü alınacak saniye
        <input type="number" min="0" step="0.1" value={start} onChange={e=>setStart(e.target.value)}/>
      </label>
      <button className={styles.secondary} disabled={busy||!validStart}
        onClick={()=>void create('frame')}>Yerel videodan PNG kare al</button>
      <p className={styles.hint}>Sayfa karesi tarayıcıdan alınır; sosyal medya veya yerel video dosyası kaynak seçilirse Native Host ve FFmpeg kullanılır.</p>
    </div>}

    {message && <div role="status" aria-live="polite" className={styles.message}>{message}</div>}
  </section>;
}
