import React, {act} from 'react';
import {createRoot} from 'react-dom/client';
import {describe,expect,it,vi} from 'vitest';
import {VideoToolsTab} from '../../src/popup/components/VideoToolsTab';
import type {DownloadTask} from '../../src/shared/types';

describe('Video tools popup interactions',()=>{
  it('uses active social page on explicit GIF click and lists detected social videos',async()=>{
    const calls:any[]=[];
    const mock=vi.spyOn(chrome.runtime,'sendMessage').mockImplementation(((msg:any,cb?:any)=>{
      calls.push(msg);
      const result=msg.type==='VIDEO_CONTROL'
        ? {ok:true,speed:1,volume:1,muted:false,currentTime:0,duration:90}
        : {result:{cancelled:true}};
      if(cb)cb(result);
      return Promise.resolve(result);
    }) as any);
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
    const container=document.createElement('div');
    document.body.append(container);
    const root=createRoot(container);
    try {
      await act(async()=>root.render(<VideoToolsTab tabId={17} currentPageUrl="https://x.com/u/status/123"
        detectedVideos={[{id:'post',type:'video',url:'https://x.com/u/status/456',
          pageUrl:'https://x.com/u/status/123',label:'Algılanan gönderi'} as any]}
        completedVideos={[]}/>));
      const tabs=Array.from(container.querySelectorAll('[role="tab"]')) as HTMLButtonElement[];
      await act(async()=>tabs[1].click());
      const picker=container.querySelector('select')!;
      expect(picker.textContent).toContain('Açık sekmedeki video');
      expect(picker.textContent).toContain('Algılanan gönderi');
      const gif=Array.from(container.querySelectorAll('button')).find(b=>b.textContent==='GIF oluştur')!;
      await act(async()=>gif.click());
      expect(calls.find(x=>x.type==='VIDEO_TOOL')?.payload).toMatchObject({
        operation:'gif',sourceMode:'social',pageUrl:'https://x.com/u/status/123',
        tabId:17,userConfirmed:true,start:0,end:5,
      });
      await act(async()=>{
        picker.value='__detected_0';
        picker.dispatchEvent(new Event('change',{bubbles:true}));
      });
      await act(async()=>gif.click());
      expect(calls.filter(x=>x.type==='VIDEO_TOOL').at(-1)?.payload).toMatchObject({
        sourceMode:'social',pageUrl:'https://x.com/u/status/456',tabId:17,
      });
    } finally {
      await act(async()=>root.unmount());
      container.remove();
      mock.mockRestore();
    }
  });

  it('controls page playback and runs GIF only after explicit click',async()=>{
    const calls:any[]=[];
    const mock=vi.spyOn(chrome.runtime,'sendMessage').mockImplementation(((msg:any,cb?:any)=>{
      calls.push(msg);
      const result=msg.type==='VIDEO_CONTROL'
        ? {ok:true,speed:msg.payload.command.value||1,volume:1,muted:false,currentTime:0,duration:90}
        : {result:{cancelled:true}};
      if(cb)cb(result);
      return Promise.resolve(result);
    }) as any);
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
    const container=document.createElement('div');
    document.body.append(container);
    const root=createRoot(container);
    const completed:DownloadTask={
      id:'saved1',mediaId:'media1',url:'https://example.com/video',
      filename:'my-video.mp4',status:'completed',motorTaskId:'task_abc',
      startedAt:0,bytesReceived:1024,totalBytes:1024,
    };
    try {
      await act(async()=>root.render(<VideoToolsTab tabId={17} completedVideos={[completed]}/>));
      const buttons=()=>Array.from(container.querySelectorAll('button'));
      expect(calls.some(v=>v.type==='VIDEO_TOOL')).toBe(false);
      const speed=buttons().find(b=>b.textContent==='1.5x')!;
      await act(async()=>speed.click());
      expect(calls.some(v=>v.type==='VIDEO_CONTROL' && v.payload.command.action==='speed'
        && v.payload.command.value===1.5)).toBe(true);
      const tabs=Array.from(container.querySelectorAll('[role="tab"]')) as HTMLButtonElement[];
      expect(tabs.map(tab=>tab.textContent)).toEqual(['Oynatma','GIF / Kesme','Kare Yakala']);
      expect(container.textContent).not.toContain('GIF oluştur');
      await act(async()=>tabs[1].click());
      expect(tabs[1].getAttribute('aria-selected')).toBe('true');
      expect(container.textContent).not.toContain('Oynatma hızı');
      const source=container.querySelector('select') as HTMLSelectElement;
      await act(async()=>{
        source.value='task_abc';
        source.dispatchEvent(new Event('change',{bubbles:true}));
      });
      const gif=buttons().find(b=>b.textContent==='GIF oluştur')!;
      await act(async()=>gif.click());
      const request=calls.find(v=>v.type==='VIDEO_TOOL');
      expect(request.payload).toMatchObject({
        operation:'gif',taskId:'task_abc',userConfirmed:true,start:0,end:5,
      });
      await act(async()=>tabs[2].click());
      expect(container.textContent).toContain('Sayfadaki video karesini PNG kaydet');
      expect(container.textContent).toContain('Yerel videodan PNG kare al');
      expect(container.textContent).not.toContain('GIF oluştur');
      await act(async()=>tabs[0].click());
      expect(container.textContent).toContain('Oynatma hızı');
      expect(container.textContent).not.toContain('Yerel videodan PNG kare al');
    }finally{
      await act(async()=>root.unmount());
      container.remove();
      mock.mockRestore();
    }
  });
});
