import React, { useEffect, useState } from 'react';
import styles from '../styles/VideoToolsTab.module.css';
import type {DownloadTask} from '../../shared/types';

type Operation = 'gif' | 'clip' | 'frame';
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

export function VideoToolsTab({tabId, completedVideos}:{tabId:number|null;completedVideos:DownloadTask[]}):React.ReactElement {
  const [status,setStatus] = useState<VideoStatus|null>(null);
  const [busy,setBusy] = useState(false);
  const [sourceTask,setSourceTask] = useState('');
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

  const a=Number(start), b=Number(end);
  const validTime=Number.isFinite(a)&&a>=0&&Number.isFinite(b)&&b>a&&b-a<=30;
  async function create(operation:Operation) {
    if (busy)return;
    if (!Number.isFinite(a)||a<0|| (operation!=='frame'&&!validTime)){
      setMessage('Geçerli başlangıç/bitiş saniyelerini girin (kesit en fazla 30 saniye).');
      return;
    }
    setBusy(true);
    setMessage('Windows dosya seçicisi açılıyor. İşlem için bir yerel video seçin…');
    try {
      const response = await send<{result:{cancelled?:boolean;path?:string}}>('VIDEO_TOOL',{
        operation,start:a,end:b,fps,width,userConfirmed:true,
        taskId:sourceTask || undefined,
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

  return <section className={styles.tools} aria-label="Video araçları">
    <div className={styles.card}>
      <h3>Oynatma kontrolü</h3>
      <p className={styles.hint}>Açık sekmedeki görünür HTML5 video üzerinde uygulanır.</p>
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
      <button className={styles.secondary} onClick={()=>void capturePageFrame()}
        disabled={!tabId||busy}>Sayfadaki video karesini PNG kaydet</button>
      <h4>A–B tekrar</h4>
      <div className={styles.inline}>
        <label>Başla <input type="number" min="0" step="0.1" value={start} onChange={e=>setStart(e.target.value)}/></label>
        <label>Bitir <input type="number" min="0" step="0.1" value={end} onChange={e=>setEnd(e.target.value)}/></label>
      </div>
      <div className={styles.inline}>
        <button className={styles.secondary} onClick={()=>void markTime('start')} disabled={!tabId}>A = Şimdi</button>
        <button className={styles.secondary} onClick={()=>void markTime('end')} disabled={!tabId}>B = Şimdi</button>
      </div>
      <div className={styles.inline}>
        <button className={styles.primary} onClick={()=>void control({action:'loop',start:a,end:b})}
          disabled={!tabId||!validTime}>Tekrarla</button>
        <button className={styles.secondary} onClick={()=>void control({action:'clearLoop'})} disabled={!tabId}>Tekrarı kaldır</button>
      </div>
    </div>
    <div className={styles.card}>
      <h3>GIF ve video düzenleme</h3>
      <p className={styles.hint}>İndirdiğin veya bilgisayarında bulunan bir videoyu seç. FFmpeg, sadece seçtiğin bölümü işler. Kaynak dosya değiştirilmez.</p>
      <label className={styles.sourceLabel}>Kaynak video
        <select value={sourceTask} onChange={e=>setSourceTask(e.target.value)}>
          <option value="">Bilgisayarımdan dosya seç…</option>
          {completedVideos.filter(task=>task.motorTaskId && task.status==='completed').map(task=>
            <option key={task.id} value={task.motorTaskId}>{task.filename || task.url}</option>)}
        </select>
      </label>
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
        <button className={styles.secondary} disabled={busy||!Number.isFinite(a)||a<0} onClick={()=>void create('frame')}>PNG kare al</button>
      </div>
      <p className={styles.hint}>İndirdiğin videoyu listeden seçebilir veya bilgisayarından dosya açabilirsin. Dosya çıktısı kaynak videonun klasörüne yeni adla kaydedilir. İşlem yerel Native Host ve FFmpeg gerektirir.</p>
    </div>
    {message && <div role="status" className={styles.message}>{message}</div>}
  </section>;
}
