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
import bridgeContract from '../../../protocol/bridge-contract.json';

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

  private async requireCompatible():Promise<void> {
    try {
      const info=await this.send({type:'bridge_info'});
      if (info?.bridge_protocol_version !== bridgeContract.protocolVersion) {
        throw new Error(bridgeContract.compatibilityError);
      }
    } catch {
      throw new Error(bridgeContract.compatibilityError);
    }
  }

  publishMedia(snapshot: {items: unknown[]; pageUrl: string; pageTitle: string}) {
    // Passive metadata only: this method does not issue a download command.
    return this.send({type: 'media_snapshot', snapshot});
  }

  async health() {
    await this.requireCompatible();
    return this.send({type:'health'});
  }

  async startDownload(payload: StartDownloadPayload) {
    await this.requireCompatible();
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
    await this.requireCompatible();
    try {
      return await this.send({type:'formats', pageUrl});
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      if (/Bilinmeyen işlem|unknown (operation|action)/i.test(msg)) {
        throw new Error('Yüklü yerel bağlantı programı eski: video biçimi analizini desteklemiyor. güncel Kapcatch yerel bağlantı bileşeniyle motoru yeniden kurun; yalnızca Chrome eklentisini güncellemek yeterli değildir.');
      }
      throw error;
    }
  }

  async videoTool(operation:'gif'|'clip'|'frame', start:number, end:number,
                  fps:number, width:number, taskId?:string,
                  sourceMode?:'social'|'local', pageUrl?:string) {
    let capabilities: {bridge_protocol_version?:number;
      supports_video_tools?:boolean; supports_social_video_tools?:boolean};
    try {
      capabilities=await this.send({type:'bridge_info'});
    } catch(error) {
      const message=error instanceof Error?error.message:String(error);
      throw new Error(bridgeContract.compatibilityError + ' Ayrıntı: '+message);
    }
    if ((capabilities?.bridge_protocol_version||0) !== bridgeContract.protocolVersion) {
      throw new Error(bridgeContract.compatibilityError);
    }
    if (!capabilities?.supports_video_tools) {
      throw new Error('Tarayıcının bağlı olduğu Native Host eski. GIF/MP4 için güncel Windows Native Host v7 gerekli.');
    }
    if (sourceMode==='social' &&
        (!capabilities.supports_social_video_tools || (capabilities.bridge_protocol_version||0)<7)) {
      throw new Error('Sosyal medya videosundan GIF için Native Host v7 gerekli. ' +
        'Eski kurulumda yalnızca kare yakalama çalışır.');
    }
    try {
      return await this.send({type:'video_tool',operation,start,end,fps,width,
        taskId,sourceMode,pageUrl,userConfirmed:true});
    } catch(error) {
      const message=error instanceof Error?error.message:String(error);
      if (/Bilinmeyen işlem|unknown (operation|action)/i.test(message)) {
        throw new Error('Native Host video araçlarını desteklemiyor. Güncel Windows kurulumunu yükleyin.');
      }
      throw error;
    }
  }

  async defaultFolder() {
    await this.requireCompatible();
    return this.send({type:'default_folder'});
  }
  async archiveImages(images: {url:string}[], outputDir: string, title: string) {
    await this.requireCompatible();
    return this.send({type:'archive_images', images, outputDir, title, userConfirmed:true});
  }
  async pickFolder() {
    await this.requireCompatible();
    return this.send({type:'pick_folder'});
  }
  async validateFolder(path: string) {
    await this.requireCompatible();
    return this.send({type:'validate_folder', path});
  }
  async resume(taskId: string) {
    await this.requireCompatible();
    return this.send({type:'resume',taskId,userConfirmed:true});
  }

  async status(taskId: string) {
    await this.requireCompatible();
    return this.send({type:'status',taskId});
  }

  async cancel(taskId: string) {
    await this.requireCompatible();
    return this.send({type:'cancel',taskId});
  }
}

export const nativeMessenger = new NativeMessenger();
