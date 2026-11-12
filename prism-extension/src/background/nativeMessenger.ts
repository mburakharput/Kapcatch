/** 
 * Native Messaging transport; messages never go to a page-visible localhost API.
 * 
 * Genişletilmiş protokol:
 * - "download": İndirme başlat (motorTaskId döner)
 * - "status": Görev durumunu sor
 * - "cancel": Görev iptal et
 * - "health": Motor sağlık durumu
 */
import type { StartDownloadPayload } from '../shared/types';

export type HostReply = {ok:boolean; data?: any; error?:string};

export class NativeMessenger {
  private send(message: Record<string, unknown>): Promise<any> {
    return new Promise((resolve, reject) => {
      chrome.runtime.sendNativeMessage('com.prism.manager', message, (reply: HostReply) => {
        const err = chrome.runtime.lastError?.message;
        if (err) { reject(new Error(err)); return; }
        if (!reply?.ok) { reject(new Error(reply?.error || 'Yerel motor yanıt vermedi')); return; }
        resolve(reply.data);
      });
    });
  }

  publishMedia(snapshot: {items: unknown[]; pageUrl: string; pageTitle: string}) {
    // Passive metadata only: this method does not issue a download command.
    return this.send({type: 'media_snapshot', snapshot});
  }

  health() { 
    return this.send({type:'health'}); 
  }

  startDownload(payload: StartDownloadPayload) {
    // pageUrl'i gerçek sayfa adresi olarak gönder (blob: yerine)
    return this.send({
      type:'download',
      userConfirmed: payload.userConfirmed, 
      pageUrl: payload.mediaItem.pageUrl,
      media:{
        output_dir: payload.outputDir,
        url: payload.mediaItem.url,
        title: payload.mediaItem.label || payload.mediaItem.filename || '',
        type: payload.mediaItem.type,
        format_spec: payload.selectedFormat ? String(payload.selectedFormat) : undefined,
        output_format: payload.outputFormat || 'mp4',
        max_height: payload.maxHeight,
        audio_bitrate: payload.audioBitrate
      }
    });
  }

  async formats(pageUrl: string) {
    try {
      return await this.send({type:'formats', pageUrl});
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      if (/Bilinmeyen işlem|unknown (operation|action)/i.test(msg)) {
        throw new Error('Yüklü yerel bağlantı programı eski: video biçimi analizini desteklemiyor. Güncel prism-native-host.exe ile motoru yeniden kurun; yalnızca Chrome eklentisini güncellemek yeterli değildir.');
      }
      throw error;
    }
  }

  async videoTool(operation:'gif'|'clip'|'frame', start:number, end:number,
                  fps:number, width:number, taskId?:string,
                  sourceMode?:'social'|'local', pageUrl?:string) {
    try {
      return await this.send({type:'video_tool',operation,start,end,fps,width,
        taskId,sourceMode,pageUrl,userConfirmed:true});
    } catch(error) {
      const message=error instanceof Error?error.message:String(error);
      if (/Bilinmeyen işlem|unknown (operation|action)/i.test(message)) {
        throw new Error('Yerel Kapcatch bağlantı programı bu video işlemini desteklemiyor. Native Host v7 içeren güncel Windows kurulumunu yükleyin.');
      }
      throw error;
    }
  }

  defaultFolder() { return this.send({type:'default_folder'}); }
  archiveImages(images: {url:string}[], outputDir: string, title: string) {
    return this.send({type:'archive_images', images, outputDir, title, userConfirmed:true});
  }
  pickFolder() { return this.send({type:'pick_folder'}); }
  validateFolder(path: string) { return this.send({type:'validate_folder', path}); }
  resume(taskId: string) { return this.send({type:'resume',taskId,userConfirmed:true}); }

  status(taskId: string) {
    return this.send({type:'status',taskId});
  }

  cancel(taskId: string) {
    return this.send({type:'cancel',taskId});
  }
}

export const nativeMessenger = new NativeMessenger();
