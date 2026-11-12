import React,{act} from 'react';
import {createRoot} from 'react-dom/client';
import {describe,expect,it,vi} from 'vitest';
import {QualityPicker} from '../../src/popup/components/QualityPicker';
import {pageVideo} from '../../src/content/connectors/pageVideo';

describe('Quality picker exact codec/FPS variants',()=>{
  it('does not download during analysis and forwards a chosen video ID on confirmation',async()=>{
    const requests:string[]=[];
    const send=vi.spyOn(chrome.runtime,'sendMessage').mockImplementation(((message:any,callback?:any)=>{
      requests.push(message.type);
      const result=message.type==='DEFAULT_FOLDER'?{path:'C:\\Downloads'}:
        message.type==='GET_SETTINGS'?{settings:{}}:
        message.type==='GET_MEDIA_FORMATS'?{title:'Örnek video',formats:[{
          height:1080,directMp4:true,variants:[
            {formatId:'137',codec:'avc1',fps:30,dynamicRange:'SDR',extension:'mp4',hasAudio:false,sizeBytes:15000,sizeIsEstimate:false},
            {formatId:'399',codec:'av01',fps:60,dynamicRange:'HDR10',extension:'mp4',hasAudio:false,sizeBytes:14000,sizeIsEstimate:true},
          ],
        }]}:{ok:true};
      if(callback)callback(result);
      return Promise.resolve(result);
    }) as any);
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
    const container=document.createElement('div');
    document.body.append(container);
    const root=createRoot(container);
    const onConfirm=vi.fn().mockResolvedValue(undefined);
    try{
      await act(async()=>root.render(
        <QualityPicker item={pageVideo('https://www.youtube.com/watch?v=abc','Video')!}
          onClose={()=>{}} onConfirm={onConfirm}/>
      ));
      expect(requests).not.toContain('START_DOWNLOAD');
      const quality=Array.from(container.querySelectorAll('select')).find(node=>
        Array.from(node.options).some(option=>option.value==='1080'))!;
      await act(async()=>{quality.value='1080';quality.dispatchEvent(new Event('change',{bubbles:true}));});
      const variants=container.querySelector('select[aria-label="Gerçek video biçimi"]') as HTMLSelectElement;
      expect(variants).toBeTruthy();
      expect(variants.textContent).toContain('HDR10');
      await act(async()=>{variants.value='399';variants.dispatchEvent(new Event('change',{bubbles:true}));});
      const download=Array.from(container.querySelectorAll('button')).find(button=>
        button.textContent==='MP4 olarak indir')!;
      await act(async()=>download.click());
      expect(onConfirm).toHaveBeenCalledWith(expect.objectContaining({
        selectedFormat:'399+ba',maxHeight:1080,outputFormat:'mp4',
      }));
    }finally{
      await act(async()=>root.unmount());
      container.remove();
      send.mockRestore();
    }
  });
});
