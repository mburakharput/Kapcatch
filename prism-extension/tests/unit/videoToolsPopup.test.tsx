import React, {act} from 'react';
import {createRoot} from 'react-dom/client';
import {describe,expect,it,vi} from 'vitest';
import {VideoToolsTab} from '../../src/popup/components/VideoToolsTab';
import type {DownloadTask} from '../../src/shared/types';

describe('Video tools popup interactions',()=>{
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
    }finally{
      await act(async()=>root.unmount());
      container.remove();
      mock.mockRestore();
    }
  });
});
