import { useEffect, useState } from 'react';import type {MediaItem, MediaFormatsResponse, MediaFormatVariant} from '../../shared/types';
import styles from '../styles/QualityPicker.module.css';
import { directMediaExtension, formatBytes } from '../../shared/utils';
type OutFormat='mp4'|'mkv'|'webm'|'mp3'|'m4a';
export function QualityPicker({item,onClose,onConfirm}:{item:MediaItem;onClose:()=>void;onConfirm:(v:{outputFormat?:OutFormat;maxHeight?:number;audioBitrate?:128|192|256|320;outputDir?:string;original?:boolean;customFilename?:string;selectedFormat?:string})=>Promise<void>}) {
 const [format,setFormat]=useState<OutFormat>(item.type==='audio'?'mp3':'mp4');
 const [folder,setFolder]=useState('');
 const [downloadsFolder,setDownloadsFolder]=useState('');
 const [folderLoading,setFolderLoading]=useState(true);
 useEffect(()=>{
   let live=true;
   void (async()=>{
     try {
       const [reply, preferences] = await Promise.all([
         chrome.runtime.sendMessage({type:'DEFAULT_FOLDER'}),
         chrome.runtime.sendMessage({type:'GET_SETTINGS'}),
       ]);
       if (reply?.error || !reply?.path) throw new Error(reply?.error || 'İndirilenler klasörü bulunamadı');
       const settings = preferences?.settings || {};
       const path = settings.folderMode==='default' && settings.defaultFolder
         ? settings.defaultFolder : reply.path;
       const saved = await chrome.runtime.sendMessage({type:'SAVE_SETTINGS',payload:{folderMode:'default',defaultFolder:path}});
       if (!saved?.ok) throw new Error(saved?.error || 'Kayıt konumu kaydedilemedi');
       if (live) {setDownloadsFolder(reply.path);setFolder(path);}
     } catch (e) {if(live)setError(String(e));}
     finally {if(live)setFolderLoading(false);}
   })();
   return ()=>{live=false;};
 },[]);
 const setDestination = async (path: string) => {
   const saved = await chrome.runtime.sendMessage({type:'SAVE_SETTINGS',payload:{folderMode:'default',defaultFolder:path}});
   if (!saved?.ok) throw new Error(saved?.error || 'Klasör ayarı kaydedilemedi');
   setFolder(path);
 };
 const chooseFolder = async () => {
   setError('');
   try {
     const reply=await chrome.runtime.sendMessage({type:'PICK_FOLDER'});
     if(reply?.error)throw new Error(reply.error);
     if(reply?.path)await setDestination(reply.path);
   } catch(e){setError(String(e));}
 };
 const [quality,setQuality]=useState<number>(0);
 const [bitrate,setBitrate]=useState<128|192|256|320>(192);
 const [sourceTitle,setSourceTitle]=useState('');
 const [options,setOptions]=useState<number[]>([]);
 const [variants,setVariants]=useState<Record<number,MediaFormatVariant[]>>({});
 const [selectedVariant,setSelectedVariant]=useState('');
 const [formatSizes,setFormatSizes]=useState<Record<number, number>>({});
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState('');
 const [formatError,setFormatError]=useState('');
 const [busy,setBusy]=useState(false);
 const pageUrl=item.pageUrl || item.url;
 useEffect(()=>{
  if (item.type !== 'video') { setLoading(false); return; }
  let live=true; setLoading(true); setFormatError(''); setOptions([]); setVariants({}); setSelectedVariant(''); setFormatSizes({}); setSourceTitle('');
  chrome.runtime.sendMessage({type:'GET_MEDIA_FORMATS',payload:{pageUrl}}, (reply:MediaFormatsResponse)=>{
   if(!live)return; setLoading(false);
   if(chrome.runtime.lastError || !reply || reply?.error){setFormatError(reply?.error || chrome.runtime.lastError?.message || 'Formatlar alınamadı');return;}
   const heights=[...new Set((reply?.formats||[]).map(x=>x.height).filter(x=>x>0))].sort((a,b)=>b-a);
   setOptions(heights);
   setVariants(Object.fromEntries((reply?.formats||[]).map(option=>[option.height,option.variants||[]])));
   setFormatSizes(Object.fromEntries((reply.formats || []).filter(option => (option.approximateSize || 0) > 0).map(option => [option.height, option.approximateSize!])));
   setSourceTitle(reply.title?.trim() || '');
  });
  return ()=>{live=false};
 },[pageUrl,item.type]);
 const audio=format==='mp3'||format==='m4a';
 const chosenVariant=(variants[quality]||[]).find(v=>v.formatId===selectedVariant);
 const selectedSize = !audio && quality ? (chosenVariant?.sizeBytes || formatSizes[quality]) : undefined;
 const direct = directMediaExtension(item);
 const outputFormats: OutFormat[] = item.type === 'audio' ? ['mp3','m4a'] : ['mp4','mkv','webm','mp3','m4a'];
 if(item.type==='image') return <div className={styles.overlay}><div className={styles.panel}><strong>Görseli kaydet</strong><p>Görsel tarayıcının indirme klasörüne kaydedilir.</p><button onClick={onClose}>Vazgeç</button><button onClick={()=>onConfirm({outputFormat:'mp4'})}>İndir</button></div></div>;
 return <div className={styles.overlay} role="dialog" aria-modal="true" aria-label="İndirme seçenekleri">
  <div className={styles.panel}>
   <div className={styles.heading}><div><strong>İndirme seçenekleri</strong><p>{sourceTitle || item.pageTitle || item.filename}</p></div><button aria-label="Kapat" onClick={onClose}>✕</button></div>
   {(error || formatError) && <p className={styles.error} role="alert">{error || formatError}</p>}
   {direct && <button disabled={busy} onClick={async () => {
     setBusy(true);
     try { await onConfirm({original:true}); }
     finally { setBusy(false); }
   }}>Orijinal {direct.toUpperCase()} dosyasını kaydet…</button>}
   <label>Dosya biçimi</label>
   <div className={styles.formats}>{outputFormats.map(f=><button key={f} className={format===f?styles.selected:''} onClick={()=>setFormat(f)}>{f.toUpperCase()}</button>)}</div>
   {audio ? <><label>Ses kalitesi</label>{audio?<select value={bitrate} onChange={e=>setBitrate(Number(e.target.value) as 128|192|256|320)}><option value={128}>128 kbps</option><option value={192}>192 kbps</option><option value={256}>256 kbps</option><option value={320}>320 kbps</option></select>:<p className={styles.note}>M4A: kaynağın sunduğu en iyi ses</p>}<p className={styles.note}>MP3 seçildiğinde video değil, ses indirilip FFmpeg ile dönüştürülür. Bit hızı kaliteyi yapay olarak artırmaz.</p></>:
    <><label>Çözünürlük</label>{loading?<p className={styles.note}>Gerçek kalite seçenekleri analiz ediliyor…</p>:formatError?null:<select value={quality} onChange={e=>{setQuality(Number(e.target.value));setSelectedVariant('');}}><option value={0}>En iyi kalite (otomatik)</option>{options.map(h=><option key={h} value={h}>{h}p{h>=2160?' · 4K':h>=1440?' · 2K':h>=1080?' · Full HD':h>=720?' · HD':''}</option>)}</select>}{!loading && !formatError && options.length===0 && <p className={styles.error}>Kaynak video için çözünürlük bulunamadı. Oturum veya kaynak erişimi gerekebilir.</p>}{quality>0 && (variants[quality]||[]).length>0 &&
      <><label>Codec / FPS / HDR</label>
      <select aria-label="Gerçek video biçimi" value={selectedVariant}
        onChange={e=>setSelectedVariant(e.target.value)}>
        <option value="">Bu çözünürlükte otomatik codec</option>
        {(variants[quality]||[]).map(v=><option key={v.formatId} value={v.formatId}>
          {v.codec} · {v.fps||'?'} FPS · {v.dynamicRange||'SDR'} · {v.extension||'?'}
          {v.sizeBytes?' · '+formatBytes(v.sizeBytes)+(v.sizeIsEstimate?' (tahmini)':' (kesin)'):''}
        </option>)}
      </select></>}
   <p className={styles.note}>Yalnızca gerçek formatlar listelenir; seçilen codec yoksa daha düşük kaliteye sessizce geçilmez.</p></>}
   {selectedSize && <p className={styles.note}>Kaynak boyutu {chosenVariant?.sizeIsEstimate===false?'kesin':'tahmini'}: {formatBytes(selectedSize)}</p>}
   {<><label>Kayıt konumu</label>
   <p className={styles.note}>{folderLoading ? 'İndirilenler klasörü hazırlanıyor…' : folder || 'Kayıt klasörü seçin'}</p>
   <button disabled={folderLoading || busy} onClick={chooseFolder}>Klasör değiştir…</button>
   {folder && downloadsFolder && folder !== downloadsFolder && <button disabled={busy}
     onClick={()=>void setDestination(downloadsFolder).catch(e=>setError(String(e)))}>İndirilenler’i kullan</button>}
   <p className={styles.note}>Algılama ve analiz medya indirmez. İndirme yalnızca aşağıdaki düğmeyle başlar.</p></>}
   <div className={styles.actions}><button onClick={onClose}>Vazgeç</button><button disabled={busy||!folder||(!audio&&(loading||!!formatError||options.length===0))} className={styles.primary} onClick={async()=>{setBusy(true);setError('');try{
 if(item.type!=='image'){
 await chrome.runtime.sendMessage({type:'SAVE_SETTINGS',payload:{folderMode:'default',defaultFolder:folder}});
 }
 await onConfirm({outputDir:folder||undefined,outputFormat:format,customFilename:sourceTitle ? `${sourceTitle}.${format}` : undefined,maxHeight:audio?undefined:quality||undefined,
 selectedFormat:!audio&&selectedVariant ? selectedVariant+(chosenVariant?.hasAudio?'':'+ba') : undefined,
 audioBitrate:audio?bitrate:undefined})}catch(e){setError(String(e))}finally{setBusy(false)}}}>{busy?'Başlatılıyor…':`${format.toUpperCase()} olarak indir`}</button></div>
  </div></div>
}
