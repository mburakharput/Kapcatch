/**
 * İndirme Yöneticisi
 * 
 * Sorumluluklar:
 * 1. Chrome indirmelerini (blob URL, doğrudan medya) ve Python motor görevlerini koordine et
 * 2. chrome.storage.local'da kalıcı durum tut
 * 3. Service worker restart'ta görevleri kurtarıp senkronize et
 * 4. Python motor durumunu düzenli olarak sorgula
 */

import type {
  DownloadTask,
  MediaItem,
  StartDownloadPayload,
} from '../shared/types';
import type { StorageService, MotorHealthStatus } from './storageService';
import { nativeMessenger } from './nativeMessenger';
import { directMediaExtension, sanitizeFilename, filenameFromUrl } from '../shared/utils';

export class DownloadManager {
  private tasks: Map<string, DownloadTask> = new Map();
  /** chromeDownloadId → taskId eşlemesi */
  private chromeIdToTask: Map<number, string> = new Map();
  /** Motor sağlık durumunu track et */
  private motorHealth: MotorHealthStatus = { isConnected: true, lastCheck: Date.now() };

  constructor(private storage: StorageService) {
    chrome.downloads.onChanged.addListener((delta) => {
      this.onChromeDownloadChanged(delta);
    });
  }

  async archiveImages(images: MediaItem[]): Promise<DownloadTask> {
    if (!Array.isArray(images) || images.length===0 || images.some(image=>image.type!=='image' || !image.downloadable)) {
      throw new Error('İndirilebilir görselleri seçin');
    }
    const settings=await this.storage.getSettings();
    const destination=settings.defaultFolder || (await nativeMessenger.defaultFolder()).path;
    const checked=await nativeMessenger.validateFolder(destination);
    const title=images[0].pageTitle || images[0].label || 'Kapcatch görseller';
    const task: DownloadTask = {
      id:crypto.randomUUID(),mediaId:images[0].id,url:images[0].pageUrl,
      filename:sanitizeFilename(title).slice(0,100)+'.zip',status:'in_progress',
      startedAt:Date.now(),bytesReceived:0,totalBytes:-1,phase:'processing',qualityLabel:images.length+' görsel · ZIP',
    };
    await this.storage.saveDownload(task);
    try {
      const result=await nativeMessenger.archiveImages(images.map(image=>({url:image.url})),checked.path,title);
      task.status='completed';
      task.filename=result.path.split(/[\\/]/).pop();
      task.bytesReceived=task.totalBytes=result.size;
      task.completedAt=Date.now();
      task.progressPercent=100;
    } catch(error) {
      task.status='failed';
      task.error=error instanceof Error ? error.message : String(error);
    }
    await this.storage.saveDownload(task);
    return task;
  }

  async startDownload(payload: StartDownloadPayload): Promise<DownloadTask> {
    if (payload.userConfirmed !== true) throw new Error('İndir onayı gerekli');
    const originalExtension = payload.original ? directMediaExtension(payload.mediaItem) : undefined;
    if (payload.original && !originalExtension) throw new Error('Doğrudan kaydedilebilir medya dosyası bulunamadı');
    const useMotor = payload.mediaItem.type !== 'image' && !originalExtension;
    const settings = await this.storage.getSettings();
    const mode = settings.folderMode || (settings.defaultFolder ? 'default' : 'ask');
    const saveAs = mode === 'ask';
    if (useMotor) {
      const folder = payload.outputDir || (mode === 'default' ? settings.defaultFolder :
        mode === 'last' ? settings.lastFolder : undefined);
      if (!folder) throw new Error('Kayıt klasörü seçin');
      const validated = await nativeMessenger.validateFolder(folder);
      payload = { ...payload, outputDir: validated?.path || folder };
    }
    const { mediaItem, customFilename } = payload;
    const taskId = `task_${Date.now()}_${mediaItem.id}`;

    let filename = sanitizeFilename(
      customFilename || mediaItem.filename || filenameFromUrl(mediaItem.url, 'media')
    );
    if (originalExtension && !filename.toLowerCase().endsWith('.' + originalExtension)) {
      filename = filename.replace(/\.[^.]+$/, '') + '.' + originalExtension;
    }

    // Uzantı kontrolü - .txt veya uzantısız olmasını engelle
    if (filename.endsWith('.txt')) {
      const ext = mediaItem.type === 'audio' ? '.m4a' : (mediaItem.type === 'image' ? '.jpg' : '.mp4');
      filename = filename.replace(/\.txt$/, ext);
    }

    const task: DownloadTask = {
      id: taskId,
      mediaId: mediaItem.id,
      url: mediaItem.url,
      filename,
      status: 'pending',
      startedAt: Date.now(),
      bytesReceived: 0,
      totalBytes: -1,
      outputFormat: payload.outputFormat,
      qualityLabel: originalExtension ? 'Orijinal dosya' : payload.outputFormat === 'mp3' ? `MP3 ${payload.audioBitrate || 192} kbps` : payload.maxHeight ? `${payload.maxHeight}p` : 'En iyi kalite',
    };

    this.tasks.set(taskId, task);
    await this.storage.saveDownload(task);

    try {
      // YouTube, Instagram, TikTok, Vimeo gibi korumalı platformlar için motor kullan
      if (useMotor) {
        const result = await nativeMessenger.startDownload(payload);
        task.motorTaskId = result.id;
        task.status = 'in_progress';
        await this.storage.saveDownload(task);
        console.log(`[DM] Motor indirmesi başlatıldı: ${taskId} → motor ${result.id}`);
        return task;
      }

      // YouTube / GoogleVideo URL'leri için sayfa yetkileriyle fetch-blob indirmesi dene
      if (!originalExtension && (mediaItem.url.includes('googlevideo.com') || mediaItem.url.includes('youtube.com'))) {
        await this.downloadViaFetchBlob(task, mediaItem, filename, saveAs);
      } else {
        // Normal Chrome indirmesi
        const chromeDownloadId = await this.beginChromeDownload(mediaItem.url, filename, saveAs);
        task.chromeDownloadId = chromeDownloadId;
        task.status = 'in_progress';
        this.chromeIdToTask.set(chromeDownloadId, taskId);
        await this.storage.saveDownload(task);
        console.log(`[DM] Chrome indirmesi başlatıldı: ${taskId} → chrome ${chromeDownloadId}`);
      }
    } catch (err) {
      task.status = 'failed';
      task.error = err instanceof Error ? err.message : String(err);
      await this.storage.saveDownload(task);
      console.error(`[DM] Hata: ${task.error}`);
    }

    return task;
  }

  /**
   * YouTube ve korumalı CDN'ler için fetch tabanlı blob indirme
   * 403 Forbidden ve Referer sorununu aşar.
   */
  private async downloadViaFetchBlob(
    task: DownloadTask,
    mediaItem: MediaItem,
    filename: string,
    saveAs: boolean,
  ): Promise<void> {
    task.status = 'in_progress';
    await this.storage.saveDownload(task);

    try {
      const response = await fetch(mediaItem.url, {
        headers: {
          'Accept': '*/*',
        },
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: YouTube sunucusu doğrudan indirme izni vermedi.`);
      }

      const contentLength = response.headers.get('content-length');
      if (contentLength) {
        task.totalBytes = parseInt(contentLength, 10);
      }

      const blob = await response.blob();
      task.bytesReceived = blob.size;

      // Blob URL'si oluştur ve yerel olarak kaydet
      const blobUrl = URL.createObjectURL(blob);
      const chromeDownloadId = await this.beginChromeDownload(blobUrl, filename, saveAs);
      task.chromeDownloadId = chromeDownloadId;
      task.status = 'completed';
      task.completedAt = Date.now();
      await this.storage.saveDownload(task);

      // Belleği temizle (1 dakika sonra)
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    } catch (e) {
      // Eğer fetch CORS nedeniyle başarısız olursa standart indirmeye dön
      try {
        const chromeDownloadId = await this.beginChromeDownload(mediaItem.url, filename, saveAs);
        task.chromeDownloadId = chromeDownloadId;
        task.status = 'in_progress';
        this.chromeIdToTask.set(chromeDownloadId, task.id);
        await this.storage.saveDownload(task);
      } catch (fallbackErr) {
        throw e;
      }
    }
  }

  async pauseDownload(taskId: string): Promise<void> {
    const task = this.tasks.get(taskId);
    if (!task) return;

    if (task.motorTaskId) {
      throw new Error('Motor indirmeleri için duraklatma desteklenmiyor; görev devam ediyor.');
    }

    if (!task.chromeDownloadId) return;
    try {
      await chrome.downloads.pause(task.chromeDownloadId);
      task.status = 'paused';
      await this.storage.saveDownload(task);
    } catch {}
  }

  async resumeDownload(taskId: string): Promise<void> {
    const task = this.tasks.get(taskId);
    if (!task) return;

    if (task.motorTaskId) {
      await nativeMessenger.resume(task.motorTaskId);
      task.status = 'pending';
      this.tasks.set(taskId, task);
      await this.storage.saveDownload(task);
      return;
    }

    if (!task.chromeDownloadId) return;
    try {
      await chrome.downloads.resume(task.chromeDownloadId);
      task.status = 'in_progress';
      await this.storage.saveDownload(task);
    } catch {}
  }

  async cancelDownload(taskId: string): Promise<void> {
    const task = this.tasks.get(taskId);
    if (!task) return;

    if (task.motorTaskId) {
      try {
        await nativeMessenger.cancel(task.motorTaskId);
      } catch (e) {
        console.warn(`[DM] Motor iptal hatası: ${e}`);
        throw e;
      }
      task.status = 'cancelled';
      await this.storage.saveDownload(task);
      return;
    }

    if (!task.chromeDownloadId) return;
    try {
      await chrome.downloads.cancel(task.chromeDownloadId);
      task.status = 'cancelled';
      await this.storage.saveDownload(task);
    } catch {
      task.status = 'cancelled';
      await this.storage.saveDownload(task);
    }
  }

  /**
   * Service worker startup'ta: storage'dan görevleri yükle ve motor'dan durumlarını al
   */
  async reconcileWithChromeDownloads(): Promise<void> {
    const storedDownloads = await this.storage.getDownloads();
    for (const task of storedDownloads) {
      this.tasks.set(task.id, task);
      if (task.chromeDownloadId != null) {
        this.chromeIdToTask.set(task.chromeDownloadId, task.id);
      }
    }
    console.log(`[DM] ${storedDownloads.length} görev storage'dan yüklendi`);
  }

  /**
   * Motor durumunu senkronize et ve durum güncelle
   */
  async reconcileMotorTasks(): Promise<void> {
    const tasks = await this.storage.getDownloads();
    let updated = 0;

    for (const task of tasks) {
      if (!task.motorTaskId || !['in_progress', 'pending', 'paused'].includes(task.status)) {
        continue;
      }

      try {
        const state = await nativeMessenger.status(task.motorTaskId);
        
        // Motor motor'dan yeni bilgi al
        task.progressPercent = typeof state.progress === 'number' ? state.progress : undefined;
        task.phase = state.phase || state.message || task.phase;
        task.speed = state.speed || undefined;
        task.eta = state.eta || undefined;
        const received = state.bytes_received ?? state.bytesReceived;
        const total = state.total_bytes ?? state.totalBytes;
        if (typeof received === 'number') {
          task.bytesReceived = received;
          task.totalBytes = typeof total === 'number' ? total : -1;
        }

        // Durum geçişleri
        if (state.status === 'completed') {
          if (typeof state.output_file === 'string') {
            task.filename = state.output_file.split(/[\\/]/).pop() || task.filename;
          }
          task.status = 'completed';
          task.completedAt = Date.now();
          task.progressPercent = 100;
        } else if (state.status === 'failed') {
          task.status = 'failed';
          task.error = state.error || state.message || 'Bilinmeyen motor hatası';
        } else if (state.status === 'cancelled') {
          task.status = 'cancelled';
        } else if (state.status === 'awaiting_confirmation') {
          task.status = 'paused';
          task.phase = 'awaiting_confirmation';
        } else if (state.status === 'pending') {
          task.status = 'pending';
        } else if (state.status === 'downloading' || state.status === 'processing') {
          task.status = 'in_progress';
        }
        task.error = state.status === 'failed' ? task.error : undefined;

        this.tasks.set(task.id, task);
        await this.storage.saveDownload(task);
        updated++;
      } catch (e) {
        // Connectivity loss does not mean the download was paused.
        // Preserve last known running state and retry on next poll.
        console.warn(`[DM] Motor durum hatası (${task.motorTaskId}): ${e}`);
      }
    }

    if (updated > 0) {
      console.log(`[DM] ${updated} motor görev durumu güncellendi`);
    }
  }

  /**
   * Motor sağlık durumunu kontrol et
   */
  async checkMotorHealth(): Promise<MotorHealthStatus> {
    try {
      await nativeMessenger.health();
      this.motorHealth = {
        isConnected: true,
        lastCheck: Date.now(),
      };
    } catch (e) {
      this.motorHealth = {
        isConnected: false,
        lastCheck: Date.now(),
        errorMessage: e instanceof Error ? e.message : String(e),
      };
      console.warn(`[DM] Motor bağlantı hatası: ${this.motorHealth.errorMessage}`);
    }
    await this.storage.saveMotorHealth(this.motorHealth);
    return this.motorHealth;
  }

  private async beginChromeDownload(
    url: string,
    filename: string,
    saveAs: boolean,
  ): Promise<number> {
    return new Promise((resolve, reject) => {
      chrome.downloads.download(
        {
          url,
          filename,
          saveAs,
        },
        (downloadId) => {
          if (chrome.runtime.lastError) {
            reject(new Error(chrome.runtime.lastError.message));
          } else {
            resolve(downloadId);
          }
        }
      );
    });
  }

  private async onChromeDownloadChanged(
    delta: chrome.downloads.DownloadDelta
  ): Promise<void> {
    const d = delta as chrome.downloads.DownloadDelta & {
      bytesReceived?: { current?: number };
      totalBytes?: { current?: number };
    };
    const taskId = this.chromeIdToTask.get(d.id);
    if (!taskId) return;
    const task = this.tasks.get(taskId);
    if (!task) return;

    if (d.state) {
      const newState = d.state.current;
      if (newState === 'complete') {
        task.status = 'completed';
        task.completedAt = Date.now();
      } else if (newState === 'interrupted' && task.status !== 'cancelled') {
        task.status = 'failed';
        task.error = d.error?.current ?? 'İndirme kesildi';
      }
    }

    if (d.bytesReceived != null) {
      task.bytesReceived = d.bytesReceived.current ?? task.bytesReceived;
    }
    if (d.totalBytes != null) {
      task.totalBytes = d.totalBytes.current ?? task.totalBytes;
    }

    await this.storage.saveDownload(task);

    // Popup'a bildirimi gönder
    chrome.runtime.sendMessage({
      type: 'DOWNLOAD_PROGRESS',
      payload: {
        taskId,
        bytesReceived: task.bytesReceived,
        totalBytes: task.totalBytes,
        status: task.status,
      },
    }).catch(() => {});
  }
}
