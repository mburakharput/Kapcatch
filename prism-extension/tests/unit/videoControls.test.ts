import {beforeEach,afterEach,describe,expect,it,vi} from 'vitest';
import {activeVideo,applyVideoControl,resetVideoControls,tickVideoLoop} from '../../src/content/videoControls';

function addVideo() {
  const video=document.createElement('video');
  document.body.append(video);
  vi.spyOn(video,'getBoundingClientRect').mockReturnValue({
    x:0,y:0,top:0,left:0,bottom:300,right:500,width:500,height:300,
    toJSON:()=>({}),
  } as DOMRect);
  Object.defineProperty(video,'duration',{configurable:true,value:120});
  return video;
}
describe('Video tools playback',()=>{
  beforeEach(()=>{document.body.replaceChildren();resetVideoControls();});
  afterEach(()=>{resetVideoControls();vi.restoreAllMocks();});
  it('only changes a visible HTML5 video after user command',()=>{
    const video=addVideo();
    expect(activeVideo()).toBe(video);
    expect(video.playbackRate).toBe(1);
    expect(applyVideoControl({action:'speed',value:1.5}).ok).toBe(true);
    expect(video.playbackRate).toBe(1.5);
    expect(applyVideoControl({action:'volume',value:.25}).ok).toBe(true);
    expect(video.volume).toBe(.25);
    expect(applyVideoControl({action:'mute',value:true}).ok).toBe(true);
    expect(video.muted).toBe(true);
  });
  it('rejects invalid speeds and ranges without changing state',()=>{
    const video=addVideo();
    expect(applyVideoControl({action:'speed',value:10}).ok).toBe(false);
    expect(video.playbackRate).toBe(1);
    expect(applyVideoControl({action:'loop',start:10,end:2}).ok).toBe(false);
    expect(applyVideoControl({action:'loop',start:0,end:500}).ok).toBe(false);
  });
  it('loops only within the confirmed A–B range',()=>{
    const video=addVideo();
    expect(applyVideoControl({action:'loop',start:4,end:7}).ok).toBe(true);
    video.currentTime=7.2;
    tickVideoLoop();
    expect(video.currentTime).toBe(4);
    applyVideoControl({action:'clearLoop'});
    video.currentTime=8;
    tickVideoLoop();
    expect(video.currentTime).toBe(8);
  });
  it('does not attempt to control pages without video',()=>{
    expect(applyVideoControl({action:'speed',value:2}).ok).toBe(false);
  });
});
