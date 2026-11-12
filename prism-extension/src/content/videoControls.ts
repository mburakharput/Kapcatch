/** Video playback controls for the active HTML5 player (no downloads). */
export type VideoControlCommand =
  | {action:'status'}
  | {action:'speed'; value:number}
  | {action:'volume'; value:number}
  | {action:'mute'; value:boolean}
  | {action:'loop'; start:number; end:number}
  | {action:'clearLoop'};

let loop: {element: HTMLVideoElement; start:number; end:number} | null = null;
let lastVideo: HTMLVideoElement | null = null;

export function activeVideo(): HTMLVideoElement | null {
  const videos = [...document.querySelectorAll('video')];
  const inViewport = videos.filter(video => {
    const rect = video.getBoundingClientRect();
    return rect.width > 80 && rect.height > 60 && rect.bottom > 0 && rect.right > 0
      && rect.top < window.innerHeight && rect.left < window.innerWidth;
  });
  return inViewport.find(video => !video.paused && !video.ended)
    || inViewport.find(video => video === lastVideo)
    || inViewport[0] || null;
}

export function applyVideoControl(command: VideoControlCommand) {
  if (!command || !['status','speed','volume','mute','loop','clearLoop']
        .includes(command.action)) {
    return {ok:false,error:'Bilinmeyen video kontrol komutu'};
  }
  const video = activeVideo();
  if (!video) return {ok:false, error:'Bu sekmede kontrol edilebilir HTML5 video bulunamadı.'};
  if (loop && loop.element !== video && command.action !== 'status') loop = null;
  lastVideo = video;
  try {
  if (command.action === 'speed') {
    if (!Number.isFinite(command.value) || command.value < 0.25 || command.value > 4)
      return {ok:false, error:'Hız 0.25x ile 4x arasında olmalıdır.'};
    video.playbackRate = command.value;
  } else if (command.action === 'volume') {
    if (!Number.isFinite(command.value) || command.value < 0 || command.value > 1)
      return {ok:false, error:'Ses 0–100 arasında olmalıdır.'};
    video.volume = command.value;
    if (command.value > 0) video.muted = false;
  } else if (command.action === 'mute') {
    video.muted = command.value;
  } else if (command.action === 'loop') {
    if (!Number.isFinite(command.start) || !Number.isFinite(command.end)
        || command.start < 0 || command.end <= command.start
        || command.end-command.start > 300
        || (Number.isFinite(video.duration) && command.end > video.duration + .1))
      return {ok:false, error:'Geçerli bir A–B aralığı seçin (en fazla 5 dakika).'};
    loop = {element:video,start:command.start,end:command.end};
    video.currentTime = command.start;
  } else if (command.action === 'clearLoop') {
    loop = null;
  }
  return {
    ok:true,
    speed:video.playbackRate, volume:video.volume, muted:video.muted,
    currentTime:video.currentTime,
    duration:Number.isFinite(video.duration)?video.duration:null,
    rect: (() => {
      const r=video.getBoundingClientRect();
      return {x:r.left,y:r.top,width:r.width,height:r.height,
              viewportWidth:window.innerWidth,viewportHeight:window.innerHeight};
    })(),
    loop:loop?.element===video ? {start:loop.start,end:loop.end}:null,
  };
  } catch {
    return {ok:false,error:'Bu sitenin video oynatıcısı istenen kontrolü desteklemiyor.'};
  }
}

export function tickVideoLoop() {
  if (!loop) return;
  if (!document.contains(loop.element)) {loop = null;return;}
  try {
    if (loop.element.currentTime >= loop.end || loop.element.currentTime < loop.start-.5) {
      loop.element.currentTime = loop.start;
    }
  } catch {
    // A protected player or detached media element may reject seeking.
    loop = null;
  }
}

export function resetVideoControls() {
  loop = null;
  lastVideo = null;
}
