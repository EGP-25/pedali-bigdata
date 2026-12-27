export default function CampaignPhoto({ className = '' }: { className?: string; sizes?: string }) {
  return <svg aria-label="Illustration d’une cycliste à Casablanca au soleil du matin" role="img" viewBox="0 0 1000 700" preserveAspectRatio="xMidYMax slice" className={`absolute inset-0 h-full w-full ${className}`}>
    <defs>
      <linearGradient id="sky" x2="0" y2="1"><stop stopColor="#d9b77e"/><stop offset=".55" stopColor="#efd7a6"/><stop offset="1" stopColor="#f4e5bd"/></linearGradient>
      <linearGradient id="road" x2="0" y2="1"><stop stopColor="#725b43"/><stop offset="1" stopColor="#302f25"/></linearGradient>
    </defs>
    <rect width="1000" height="700" fill="url(#sky)"/>
    <circle cx="710" cy="190" r="112" fill="#f8ebc5" opacity=".85"/>
    <g fill="#c5a77c">
      <path d="M0 300h90v-65h100v85h80v-110h120v400H0z"/>
      <path d="M420 340V245h110v95h70V210h95v140h80v-90h225v450H420z"/>
    </g>
    <g fill="#a98b62">
      <path d="M555 390V145h12v-25h12v-35h12v35h12v25h12v245z"/>
      <path d="M550 145h70v12h-70z"/>
      <path d="M615 390v-65c0-55 45-80 45-105 0 25 45 50 45 105v65z"/>
    </g>
    <g>
      <path d="M0 230h180v55h65v415H0z" fill="#8d6d4c"/>
      <path d="M760 250h240v450H760z" fill="#806343"/>
      <path d="M180 350h150v350H180z" fill="#b08c60"/>
      <path d="M690 330h110v370H690z" fill="#a17d53"/>
    </g>
    <g fill="#594a36" opacity=".7">
      {Array.from({ length: 4 }, (_, row) => Array.from({ length: 4 }, (_, col) => <path key={`l${row}-${col}`} d={`M${20 + col * 42} ${270 + row * 65}v-25q12-22 24 0v25z`}/>))}
      {Array.from({ length: 4 }, (_, row) => Array.from({ length: 4 }, (_, col) => <path key={`r${row}-${col}`} d={`M${785 + col * 52} ${300 + row * 65}v-28q13-23 26 0v28z`}/>))}
    </g>
    <path d="M0 510h1000v190H0z" fill="url(#road)"/>
    <path d="M0 505h1000v18H0z" fill="#d8bd91"/>
    <g stroke="#e8d3aa" strokeWidth="7" strokeDasharray="65 45" opacity=".65"><path d="M0 650h1000"/></g>
    <g fill="none" stroke="#3e4930" strokeLinecap="round">
      <path d="M120 535c8-110 0-210 25-300" strokeWidth="17"/>
      <path d="M875 530c-8-120 4-230-15-330" strokeWidth="18"/>
    </g>
    <g fill="#3e4930">
      <path d="M145 238c-60-65-110-45-140-10 55-12 90 0 140 10zm0 0c-10-75 35-100 80-95-40 25-60 55-80 95zm0 0c65-50 120-25 145 10-55-15-95-15-145-10zm0 0c-70-5-110 30-115 65 40-35 75-50 115-65zm0 0c55-10 100 15 115 50-40-25-75-35-115-50z"/>
      <path d="M860 202c-60-60-110-40-140-5 55-10 90-5 140 5zm0 0c0-75 45-95 90-85-45 20-65 50-90 85zm0 0c65-45 110-20 140 15-55-15-95-20-140-15zm0 0c-70 0-105 35-110 70 40-35 70-55 110-70zm0 0c55-5 95 20 110 55-40-25-70-40-110-55z"/>
    </g>
    <ellipse cx="535" cy="605" rx="190" ry="18" fill="#25271e" opacity=".4"/>
    <g fill="none" stroke="#19281f" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="405" cy="535" r="65"/><circle cx="650" cy="535" r="65"/>
      <path d="M405 535l75-115 85 115H405zm75-115h105l95 115M565 395h35l-20 25M455 410h45l-20 10"/>
    </g>
    <g stroke="#e6fc55" strokeWidth="3" opacity=".8"><path d="M405 535l75-115 85 115M480 420h105"/></g>
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d="M480 405l65 35-20 90" stroke="#19281f" strokeWidth="23"/>
      <path d="M480 405l-5 65 80 45" stroke="#263a2b" strokeWidth="23"/>
      <path d="M480 400l55-100" stroke="#e6fc55" strokeWidth="38"/>
      <path d="M530 310l35 65 35 20" stroke="#19281f" strokeWidth="17"/>
    </g>
    <circle cx="555" cy="265" r="23" fill="#19281f"/>
    <path d="M530 260q25-35 52 0h15" fill="#f5f2e9" stroke="#19281f" strokeWidth="5"/>
    <path d="M500 305l-35 15-15 55 35 10z" fill="#725333" stroke="#19281f" strokeWidth="5"/>
  </svg>
}
