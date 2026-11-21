/**
 * Content Script giriş noktası.
 * DOM analizi, ağ gözlemlemesi ve bağlayıcıları koordine eder.
 */

import { viewportMedia } from './viewportMedia';
import {applyVideoControl,tickVideoLoop,resetVideoControls} from './videoControls';
import type {VideoControlCommand} from './videoControls';
import { pageVideo } from './connectors/pageVideo';
import { DomDetector } from './detectors/domDetector';
import { NetworkObserver } from './detectors/networkObserver';
import { ConnectorRegistry } from './connectors/registry';
import type { MediaItem, Message } from '../shared/types';
import { presentMedia } from '../shared/mediaPresentation';
import { isSameMedia } from '../shared/utils';

let collectedItems: MediaItem[] = [];
let scanInProgress = false;
let collectionPage = '';
let pendingScan=false;
let scanTimer: ReturnType<typeof setTimeout> | undefined;
const mediaPorts=new Set<chrome.runtime.Port>();
let lastSnapshot='';
let lastPublishedAt=0;

function scheduleScan() {
  if(scanTimer)return;
  scanTimer=setTimeout(()=>{scanTimer=undefined;void scanPage();},250);
}

function publishMedia() {
  const snapshot={items:collectedItems,pageUrl:location.href,pageTitle:document.title};
  const signature=JSON.stringify({
    ...snapshot,items:snapshot.items.map(({detectedAt,...item})=>item),
  });
  // Refresh unchanged pages periodically so the desktop list does not expire.
  if(signature===lastSnapshot && Date.now()-lastPublishedAt<45000)return;
  lastSnapshot=signature;
  lastPublishedAt=Date.now();
  // Publish passive page metadata even if popup is closed. Do not download.
  void chrome.runtime.sendMessage({type:'PAGE_MEDIA_FOUND',payload:{
    pageUrl:snapshot.pageUrl,pageTitle:snapshot.pageTitle,
    items:snapshot.items.slice(0,80).map(item=>({
      id:String(item.id).slice(0,240), type:item.type,
      url:String(item.url).slice(0,2048), pageUrl:String(item.pageUrl).slice(0,2048),
      label:String(item.label || '').slice(0,240),
      filename:String(item.filename || '').slice(0,240),
      thumbnailUrl: String(item.thumbnailUrl || '').slice(0,2048),
      downloadable:item.downloadable,
    })),
  }}).catch(()=>{ /* Browser background may be restarting. */ });
  for(const port of mediaPorts) {
    try {port.postMessage(snapshot);}
    catch {mediaPorts.delete(port);}
  }
}

chrome.runtime.onConnect.addListener(port=>{
  if(port.name!=='kapcatch-media' || port.sender?.id!==chrome.runtime.id)return;
  mediaPorts.add(port);
  port.onDisconnect.addListener(()=>mediaPorts.delete(port));
  void scanPage().then(items=>{
    if(mediaPorts.has(port)) {
      try {port.postMessage({items,pageUrl:location.href,pageTitle:document.title});}
      catch {mediaPorts.delete(port);}
    }
  });
});


const domDetector = new DomDetector();
const networkObserver = new NetworkObserver();
const connectorRegistry = new ConnectorRegistry();

/** Tam sayfa taraması yapar */
async function scanPage(): Promise<MediaItem[]> {
  if (scanInProgress) {pendingScan=true;return collectedItems;}
  scanInProgress = true;

  try {
    const pageUrl = window.location.href;
    const pageTitle = document.title;
    const collectionKey = location.origin + location.pathname.replace(new RegExp('/photo/[0-9]+/?$'), '');
    if (collectionKey !== collectionPage) {
      collectedItems = [];
      collectionPage = collectionKey;
    }

    // 1. DOM analizi
    const domItems = await domDetector.detect(pageUrl, pageTitle);

    // 2. Ağ gözlemleme (şimdiye kadar toplananlar)
    const netItems = networkObserver.getCollected();

    // 3. Siteye özel bağlayıcı
    const connector = connectorRegistry.getConnector(pageUrl);
    const connectorItems = connector
      ? await connector.detect(pageUrl, pageTitle)
      : [];

    const candidate = pageVideo(pageUrl, pageTitle);
    const xPage = /^https:\/\/(?:www\.)?(?:x|twitter)\.com\//i.test(pageUrl);
    // X video akışlarını geçici blob/CDN adresi olarak göstermeyelim.
    // Gönderinin kalıcı URL'sini döndüren bağlayıcı öncelikli olsun.
    const youtubeVideo = candidate && /^https:\/\/(?:www\.|m\.)?(?:youtube\.com|youtu\.be)\//i.test(pageUrl);
    const cleanDom = xPage || youtubeVideo ? [] : domItems;
    const cleanNetwork = xPage || youtubeVideo ? [] : netItems;
    const homeFeed = ((location.hostname==='x.com' || location.hostname==='www.x.com' ||
      location.hostname==='twitter.com' || location.hostname==='www.twitter.com') && /^\/(home)?\/?$/.test(location.pathname)) ||
      ((location.hostname==='youtube.com' || location.hostname==='www.youtube.com' || location.hostname==='m.youtube.com') && location.pathname==='/');
    const previous = !homeFeed && /(^|\.)(x\.com|twitter\.com|instagram\.com|youtube\.com|youtu\.be)$/.test(location.hostname) ? collectedItems : [];
    const current = presentMedia([...connectorItems, ...(candidate ? [candidate] : []), ...cleanDom, ...cleanNetwork], pageUrl);
    const combined = [...previous];
    for (const item of current) {
      const index = combined.findIndex(old => isSameMedia(old, item));
      if (index >= 0) combined[index] = item;
      else combined.push(item);
    }
    collectedItems = viewportMedia(combined,pageUrl);
    publishMedia();
    return collectedItems;
  } finally {
    scanInProgress = false;
    if(pendingScan){pendingScan=false;scheduleScan();}
  }
}

// Ağ gözlemi hemen başlar
networkObserver.start();

// Background'dan gelen mesajları dinle
chrome.runtime.onMessage.addListener(
  (message: Message, _sender, sendResponse) => {
    if (message.type === 'VIDEO_CONTROL') {
      sendResponse(applyVideoControl(message.payload as VideoControlCommand));
      return false;
    }
    if (message.type === 'SCAN_PAGE') {
      scanPage().then((items) => {
        sendResponse({ items });
      });
      return true; // async yanıt için true döndür
    }
  }
);

// Sayfa yüklendiğinde otomatik tarama (pasif — arka planda)
if (document.readyState === 'complete') {
  scanPage();
} else {
  window.addEventListener('load', () => scanPage(), { once: true });
}

// Scroll updates also cover cards that move without a DOM mutation.
window.addEventListener('scroll',scheduleScan,{passive:true,capture:true});
window.addEventListener('resize',scheduleScan);
window.addEventListener('popstate',scheduleScan);
const mutationObserver = new MutationObserver(scheduleScan);

mutationObserver.observe(document.body, {
  childList: true,
  subtree: true,
  attributes: true,
  attributeFilter: ['src', 'data-src', 'srcset', 'href', 'poster', 'title'],
  characterData: true,
});

// Keep an open but idle tab visible in the desktop media list.
setInterval(scheduleScan, 45000);

// Isolated passive loop: only an explicitly configured A–B range is altered.
setInterval(tickVideoLoop, 120);
window.addEventListener('pagehide', resetVideoControls);
