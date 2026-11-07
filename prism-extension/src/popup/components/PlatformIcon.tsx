import styles from '../styles/PlatformIcon.module.css';

const platforms = [
  {name:'YouTube',domains:['youtube.com','youtu.be'],mark:'youtube',color:'#ff0033',text:''},
  {name:'X',domains:['x.com','twitter.com'],mark:'x',color:'#111827',text:''},
  {name:'Facebook',domains:['facebook.com','fb.watch'],mark:'facebook',color:'#1877f2',text:''},
  {name:'Instagram',domains:['instagram.com','instagr.am'],mark:'instagram',color:'#d62976',text:''},
  {name:'TikTok',domains:['tiktok.com'],mark:'tiktok',color:'#111827',text:''},
  {name:'Pinterest',domains:['pinterest.com','pin.it'],mark:'text',color:'#bd081c',text:'P'},
  {name:'Reddit',domains:['reddit.com','redd.it'],mark:'text',color:'#ff4500',text:'r'},
  {name:'Twitch',domains:['twitch.tv'],mark:'text',color:'#6441a5',text:'T'},
  {name:'Kick',domains:['kick.com'],mark:'text',color:'#256309',text:'K'},
  {name:'Bluesky',domains:['bsky.app'],mark:'text',color:'#1185fe',text:'B'},
  {name:'Snapchat',domains:['snapchat.com'],mark:'text',color:'#655d00',text:'S'},
  {name:'LinkedIn',domains:['linkedin.com'],mark:'text',color:'#0a66c2',text:'in'},
  {name:'Telegram',domains:['t.me','telegram.me'],mark:'text',color:'#1682b2',text:'➤'},
  {name:'Tumblr',domains:['tumblr.com'],mark:'text',color:'#35465c',text:'t'},
  {name:'SoundCloud',domains:['soundcloud.com'],mark:'text',color:'#d54b00',text:'SC'},
  {name:'Vimeo',domains:['vimeo.com'],mark:'text',color:'#1283a9',text:'v'},
  {name:'Dailymotion',domains:['dailymotion.com','dai.ly'],mark:'text',color:'#0755f7',text:'d'},
  {name:'Bilibili',domains:['bilibili.com','bilibili.tv','b23.tv'],mark:'text',color:'#087a9e',text:'b'},
  {name:'Rumble',domains:['rumble.com'],mark:'text',color:'#507d11',text:'R'},
  {name:'VK',domains:['vk.com','vkvideo.ru'],mark:'text',color:'#0077ff',text:'VK'},
];

export function socialPlatform(address?: string) {
  if(!address)return;
  try {
    const host=new URL(address).hostname.toLowerCase();
    return platforms.find(platform=>platform.domains.some(domain=>host===domain || host.endsWith('.'+domain)));
  } catch {return;}
}

export function PlatformIcon({url}:{url?:string}) {
  const platform=socialPlatform(url);
  if(!platform)return <span aria-hidden="true">▤</span>;
  return <span className={styles.icon} role="img" aria-label={platform.name}
    title={'Açık platform: '+platform.name} style={{background:platform.color}}>
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      {platform.mark==='youtube' && <><rect x="2" y="5" width="20" height="14" rx="4" fill="#fff"/>
        <path d="M10 8.5 16 12 10 15.5Z" fill={platform.color}/></>}
      {platform.mark==='x' && <path d="M5 4h4l10 16h-4L5 4m0 16L19 4" fill="none" stroke="#fff" strokeWidth="1.8"/>}
      {platform.mark==='facebook' && <path d="M14 22v-9h3l.6-4H14V7c0-1.2.5-2 2-2h2V1.4C17 1.1 16 1 15 1c-3.6 0-5.5 2.2-5.5 6v2H7v4h2.5v9Z" fill="#fff"/>}
      {platform.mark==='instagram' && <><rect x="4" y="4" width="16" height="16" rx="5" fill="none" stroke="#fff" strokeWidth="2"/>
        <circle cx="12" cy="12" r="4" fill="none" stroke="#fff" strokeWidth="2"/><circle cx="17" cy="7" r="1" fill="#fff"/></>}
      {platform.mark==='tiktok' && <path d="M13 3v12a3 3 0 1 1-3-3M13 3c.5 4 3 5 6 5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round"/>}
      {platform.mark==='text' && <text x="12" y="17" textAnchor="middle" fill="#fff" fontFamily="Segoe UI,sans-serif" fontSize={platform.text.length>1 ? '11':'18'} fontWeight="700">{platform.text}</text>}
    </svg>
  </span>;
}
