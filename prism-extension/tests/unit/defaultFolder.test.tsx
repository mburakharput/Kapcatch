import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { describe, it, expect, vi } from 'vitest';
import { QualityPicker } from '../../src/popup/components/QualityPicker';
import { ImageGallery } from '../../src/popup/components/ImageGallery';
import { pageVideo } from '../../src/content/connectors/pageVideo';

describe('İndirilenler varsayılanı', () => {
  it('işaretlenen görselleri tek ZIP isteğiyle gönderir', async () => {
    const images=[1,2].map(index=>({
      ...pageVideo('https://x.com/user/status/123','Gönderi')!,
      id:String(index),type:'image' as const,downloadable:true,url:`https://pbs.twimg.com/media/${index}.jpg`,
    }));
    const send=vi.spyOn(chrome.runtime,'sendMessage').mockResolvedValue({task:{status:'completed'}} as any);
    const single=vi.fn();
    const container=document.createElement('div');
    document.body.append(container);
    const root=createRoot(container);
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
    try {
      await act(async()=>root.render(<ImageGallery images={images} onDownload={single}/>));
      const all=Array.from(container.querySelectorAll('button')).find(node=>node.textContent?.startsWith('Tümünü seç'))!;
      await act(async()=>all.click());
      await act(async()=>root.render(<ImageGallery images={[]} onDownload={single}/>));
      const zip=Array.from(container.querySelectorAll('button')).find(node=>node.textContent?.includes('ZIP indir'))!;
      await act(async()=>zip.click());
      expect(send).toHaveBeenCalledWith({type:'ARCHIVE_IMAGES',payload:{images,userConfirmed:true}});
      expect(single).not.toHaveBeenCalled();
    } finally {
      await act(async()=>root.unmount());
      container.remove();
      send.mockRestore();
    }
  });
  it('klasör seçicisini açmadan video indirme düğmesini etkinleştirir', async () => {
    const path='C:\\Users\\Test\\Downloads';
    const messages: string[]=[];
    const send=vi.spyOn(chrome.runtime,'sendMessage').mockImplementation(((message: any, callback?: any)=>{
      messages.push(message.type);
      const response=message.type==='DEFAULT_FOLDER' ? {path} :
        message.type==='GET_SETTINGS' ? {settings:{}} :
        message.type==='GET_MEDIA_FORMATS' ? {title:'Video adı',formats:[{height:720}]} : {ok:true};
      if(callback)callback(response);
      return Promise.resolve(response);
    }) as any);
    const confirm=vi.fn().mockResolvedValue(undefined);
    const container=document.createElement('div');
    document.body.append(container);
    const root=createRoot(container);
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
    try {
      await act(async()=>{
        root.render(<QualityPicker item={pageVideo('https://x.com/user/status/123','Başlık')!} onClose={()=>{}} onConfirm={confirm}/>);
      });
      const button=Array.from(container.querySelectorAll('button')).find(node=>node.textContent==='MP4 olarak indir')!;
      expect(button.disabled).toBe(false);
      expect(container.textContent).toContain(path);
      expect(messages).not.toContain('PICK_FOLDER');
      await act(async()=>button.click());
      expect(confirm).toHaveBeenCalledWith(expect.objectContaining({outputDir:path,outputFormat:'mp4'}));
    } finally {
      await act(async()=>root.unmount());
      container.remove();
      send.mockRestore();
    }
  });
});
