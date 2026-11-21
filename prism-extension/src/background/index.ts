/**
 * Service Worker — arka plan görevi.
 * 
 * Sorumluluklar:
 * 1. İndirme yönetimi
 * 2. Durum kalıcılığı (chrome.storage.local)
 * 3. Motor durum senkronizasyonu (periyodik polling)
 * 4. Mesaj yönlendirme (popup ↔ background)
 * 
 * Service Worker restart dayanıklılığı:
 * - Service worker 5 dakika sonra suspend olabilir
 * - Rehydration: storage'dan görevleri yükle, motor'dan durumları sor
 * - Popup kapalı olsa bile görevler devam et
 */

import { toolbarSummary } from './toolbarPreview';
import { DownloadManager } from './downloadManager';
import { StorageService } from './storageService';
import { nativeMessenger } from './nativeMessenger';
import type {
  Message,
  StartDownloadPayload,
  ScanPagePayload,
} from '../shared/types';

const storage = new StorageService();
const downloadManager = new DownloadManager(storage);
let previewTimer: ReturnType<typeof setInterval> | undefined;
function sameOrigin(a: string, b: string): boolean {
  try {
    const first = new URL(a);
    const second = new URL(b);
    return first.protocol === 'https:' && first.origin === second.origin;
  } catch {
    return false;
  }
}

let previewUpdating=false;
const snapshotTimes = new Map<number, number>();

async function updateToolbar(reconcile=false) {
  if (previewUpdating) return;
  previewUpdating=true;
  try {
    if(reconcile)await downloadManager.reconcileMotorTasks();
    const [tasks,history]=await Promise.all([storage.getDownloads(),storage.getHistory()]);
    const summary=toolbarSummary(tasks,history);
    await Promise.all([
      chrome.action.setTitle({title:summary.title}),
      chrome.action.setBadgeText({text:summary.badge}),
      chrome.action.setBadgeBackgroundColor({color:'#4169e1'}),
    ]);
    if(summary.active && !previewTimer) {
      previewTimer=setInterval(()=>void updateToolbar(true),2000);
    } else if(!summary.active && previewTimer) {
      clearInterval(previewTimer);
      previewTimer=undefined;
    }
  } catch(error) {
    console.warn('Kapcatch simge durumu güncellenemedi',error);
  } finally {
    previewUpdating=false;
  }
}

chrome.storage.onChanged.addListener((changes,area)=>{
  if(area==='local' && (changes.prism_downloads || changes.prism_history)) {
    void updateToolbar();
  }
});


// ===== Service Worker Startup =====
// Rehydration: storage'dan görevleri yükle
(async () => {
  console.log('[SW] Service Worker başlatılıyor...');
  await downloadManager.reconcileWithChromeDownloads();
  await downloadManager.reconcileMotorTasks();
  await downloadManager.checkMotorHealth();
  await updateToolbar();
  console.log('[SW] Rehydration tamamlandı');
})();

// ===== Periyodik Motor Sinkronizasyonu =====
// Her 0.5 dakika motor durumunu kontrol et ve görevleri güncelle
chrome.alarms.create('prism-motor-sync', { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === 'prism-motor-sync') {
    (async () => {
      console.log('[SW] Motor sinkronizasyonu başlıyor...');
      await downloadManager.reconcileMotorTasks();
      await downloadManager.checkMotorHealth();
      await updateToolbar();
    })();
  }
});

// ===== Mesaj Dinleyicisi =====
chrome.runtime.onMessage.addListener(
  (message: Message, sender, sendResponse) => {
    handleMessage(message, sender, sendResponse);
    return true; // async yanıt
  }
);

async function handleMessage(
  message: Message,
  sender: chrome.runtime.MessageSender,
  sendResponse: (response?: unknown) => void
): Promise<void> {
  try {
    // Only our extension pages may perform privileged actions.
    const ui = sender.id === chrome.runtime.id && !sender.tab &&
      !!sender.url?.startsWith(chrome.runtime.getURL(''));
    const passiveSnapshot = message.type === 'PAGE_MEDIA_FOUND'
      && sender.id === chrome.runtime.id && !!sender.tab?.id && !!sender.tab.url;
    if (!ui && message.type !== 'SCAN_PAGE' && !passiveSnapshot)
      throw new Error('Yetkisiz istek');
    console.log(`[SW] Message: ${message.type}`);

    switch (message.type) {
      case 'PAGE_MEDIA_FOUND': {
        if (!passiveSnapshot || !sender.tab?.id || !sender.tab.url)
          throw new Error('Yalnızca sayfa algılayıcısı medya bildirebilir');
        const snapshot = message.payload as {pageUrl?:string;pageTitle?:string;items?:unknown[]};
        if (!snapshot || !Array.isArray(snapshot.items) || snapshot.items.length > 80
            || typeof snapshot.pageUrl !== 'string'
            || !sameOrigin(snapshot.pageUrl, sender.tab.url))
          throw new Error('Geçersiz sayfa medya paketi');
        const now = Date.now();
        if (now - (snapshotTimes.get(sender.tab.id) || 0) >= 1800) {
          snapshotTimes.set(sender.tab.id, now);
          try {
            await nativeMessenger.publishMedia({
              pageUrl:snapshot.pageUrl,
              pageTitle:String(snapshot.pageTitle || '').slice(0,240),
              items:snapshot.items,
            });
          } catch { /* No motor? Keep the extension usable offline. */ }
        }
        sendResponse({ok:true});
        break;
      }

      case 'VIDEO_CONTROL': {
        const tabId = (message.payload as {tabId?:number})?.tabId;
        if (!tabId || !Number.isInteger(tabId))
          throw new Error('Aktif sekme bulunamadı');
        const tab = await chrome.tabs.get(tabId);
        if (!tab.active || !tab.url || !/^https?:\/\//i.test(tab.url))
          throw new Error('Yalnızca açık ve etkin web sekmesindeki video yönetilebilir');
        const command = (message.payload as {command?:unknown}).command;
        sendResponse(await chrome.tabs.sendMessage(tabId,{type:'VIDEO_CONTROL',payload:command}));
        break;
      }
      case 'VIDEO_TOOL': {
        const p = message.payload as {operation?:'gif'|'clip'|'frame';start?:number;
          end?:number;fps?:number;width?:number;taskId?:string;
          sourceMode?:'social'|'local';pageUrl?:string;tabId?:number;
          userConfirmed?:boolean};
        if (!p || p.userConfirmed !== true)
          throw new Error('Video düzenleme için kullanıcı onayı gerekli');
        if (p.sourceMode === 'social') {
          if (!p.tabId || !Number.isInteger(p.tabId))
            throw new Error('Aktif video sekmesi bulunamadı');
          const active = await chrome.tabs.get(p.tabId);
          if (!active.active || !active.url || !p.pageUrl ||
              !sameOrigin(p.pageUrl, active.url))
            throw new Error('Video kaynağı etkin tarayıcı sekmesiyle eşleşmiyor');
          if (p.taskId) throw new Error('Sosyal medya ve kayıtlı indirme birlikte seçilemez');
        }
        sendResponse({result:await nativeMessenger.videoTool(
          p.operation as 'gif'|'clip'|'frame', Number(p.start), Number(p.end),
          Number(p.fps), Number(p.width), p.taskId,p.sourceMode,p.pageUrl)});
        break;
      }

      case 'SCAN_PAGE': {
        const tabId = (message.payload as ScanPagePayload)?.tabId ?? sender.tab?.id;
        if (!tabId) {
          sendResponse({ error: 'Tab ID bulunamadı' });
          return;
        }
        const result = await chrome.tabs.sendMessage(tabId, {
          type: 'SCAN_PAGE',
        });
        sendResponse(result);
        break;
      }

      case 'START_DOWNLOAD': {
        const payload = message.payload as StartDownloadPayload;
        const task = await downloadManager.startDownload(payload);
        sendResponse({ task });
        break;
      }

      case 'PAUSE_DOWNLOAD': {
        const taskId = message.payload as string;
        await downloadManager.pauseDownload(taskId);
        sendResponse({ ok: true });
        break;
      }

      case 'RESUME_DOWNLOAD': {
        const taskId = message.payload as string;
        await downloadManager.resumeDownload(taskId);
        sendResponse({ ok: true });
        break;
      }

      case 'CANCEL_DOWNLOAD': {
        const taskId = message.payload as string;
        await downloadManager.cancelDownload(taskId);
        sendResponse({ ok: true });
        break;
      }

      case 'GET_DOWNLOADS': {
        // Motor görevlerinin en son durumunu sor
        await downloadManager.reconcileMotorTasks();
        const downloads = await storage.getDownloads();
        const history = await storage.getHistory();
        const motorHealth = await storage.getMotorHealth();
        sendResponse({ downloads, history, motorHealth });
        break;
      }

      case 'DEFAULT_FOLDER': {
        sendResponse(await nativeMessenger.defaultFolder());
        break;
      }
      case 'ARCHIVE_IMAGES': {
        const payload = message.payload as {images: import('../shared/types').MediaItem[]; userConfirmed:boolean};
        if (payload?.userConfirmed !== true) throw new Error('ZIP indirme onayı gerekli');
        sendResponse({task:await downloadManager.archiveImages(payload.images)});
        break;
      }
      case 'PICK_FOLDER': {
        sendResponse(await nativeMessenger.pickFolder());
        break;
      }
      case 'VALIDATE_FOLDER': {
        sendResponse(await nativeMessenger.validateFolder(String(message.payload || '')));
        break;
      }
      case 'GET_MEDIA_FORMATS': {
        const pageUrl = (message.payload as {pageUrl?: string})?.pageUrl;
        if (!pageUrl) { sendResponse({error:'Bağlantı eksik'}); break; }
        sendResponse(await nativeMessenger.formats(pageUrl));
        break;
      }

      case 'GET_HISTORY': {
        const history = await storage.getHistory();
        sendResponse({ history });
        break;
      }

      case 'GET_MOTOR_HEALTH': {
        const motorHealth = await storage.getMotorHealth();
        sendResponse({ motorHealth });
        break;
      }

      case 'GET_SETTINGS': {
        const settings = await storage.getSettings();
        sendResponse({ settings });
        break;
      }

      case 'SAVE_SETTINGS': {
        await storage.saveSettings(message.payload as Parameters<typeof storage.saveSettings>[0]);
        sendResponse({ ok: true });
        break;
      }

      case 'CLEAR_HISTORY': {
        await storage.clearHistory();
        sendResponse({ ok: true });
        break;
      }

      default:
        sendResponse({ error: 'Bilinmeyen mesaj tipi' });
    }
  } catch (err) {
    const error = err instanceof Error ? err.message : String(err);
    console.error(`[SW] Error: ${error}`);
    sendResponse({ error });
  }
}
