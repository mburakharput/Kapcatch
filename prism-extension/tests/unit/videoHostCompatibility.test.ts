import {describe,it,expect,vi} from 'vitest';
import {nativeMessenger} from '../../src/background/nativeMessenger';
import bridgeContract from '../../../protocol/bridge-contract.json';

describe('GIF native host compatibility',()=>{
  it('blocks social GIF on an old host before any conversion',async()=>{
    const send=vi.spyOn(chrome.runtime,'sendNativeMessage').mockImplementation(
      ((name:string, request:any, callback:any)=>{
        if(request.type==='bridge_info') callback({ok:true,data:{
          bridge_protocol_version:6,supports_video_tools:true,
          supports_social_video_tools:false,
        }});
        else callback({ok:true,data:{}});
      }) as any);
    try {
      await expect(nativeMessenger.videoTool('gif',0,3,12,480,undefined,
        'social','https://youtube.com/watch?v=abc')).rejects.toThrow(bridgeContract.compatibilityError);
      expect(send).toHaveBeenCalledTimes(1);
      expect((send.mock.calls[0] as any)[1].type).toBe('bridge_info');
    } finally {send.mockRestore();}
  });
  it('allows compatible host to process a confirmed social GIF',async()=>{
    const calls:string[]=[];
    const send=vi.spyOn(chrome.runtime,'sendNativeMessage').mockImplementation(
      ((name:string, request:any, callback:any)=>{
        calls.push(request.type);
        const data=request.type==='bridge_info'?
          {bridge_protocol_version:7,supports_video_tools:true,
            supports_social_video_tools:true}:{ok:true,path:'C:/Downloads/clip.gif'};
        callback({ok:true,data});
      }) as any);
    try {
      const result=await nativeMessenger.videoTool('gif',0,3,12,480,undefined,
        'social','https://youtube.com/watch?v=abc');
      expect(calls).toEqual(['bridge_info','video_tool']);
      expect(result.path).toContain('.gif');
    } finally {send.mockRestore();}
  });
});
