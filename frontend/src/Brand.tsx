export function Brand(){
  return <div className="brand">
    <svg viewBox="0 0 40 40" width="39" height="39" fill="none" aria-hidden="true">
      <circle cx="20" cy="20" r="18" stroke="currentColor" strokeWidth="2.2"/>
      <circle cx="20" cy="13" r="5.5" fill="#f6c568"/>
      <g stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
        <path d="M3 17Q20 19 30 34M3 23Q14 24 23 37M6 30L13 35M37 17Q27 18 20 23M37 23Q30 24 25 28M34 30L29 32"/>
      </g>
    </svg>Dharti</div>
}

// Contours echo the field rows in the mark.
export function Furrows(){
  return <svg className="furrows" viewBox="0 0 220 144" fill="none" aria-hidden="true">
    <defs><clipPath id="field"><path d="M0 42Q140 42 240 155H0Z"/></clipPath></defs>
    <circle cx="156" cy="36" r="21" fill="#eab459"/>
    <path d="M0 67Q100 13 220 56V144H0" fill="#215644"/>
    <path d="M0 106Q130 47 220 39V144H0Z" fill="#2c6451"/>
    <g stroke="#79a580" strokeWidth="1.1" opacity=".7">
    {Array.from({length:10},(_,i)=><path key={i} d={`M${i*22} 149 Q${92+i*15} ${53+i*6} 230 ${39+i*5}`}/>)}
    </g>
    <g clipPath="url(#field)">
      <path fill="#184937" d="M0 30H220V150H0Z"/>
      {Array.from({length:12},(_,i)=><path key={i} stroke="#59916e" d={`M-4 ${42+i*5} Q${142-i*13} ${42+i*8} ${226-i*21} 150`}/>)}
    </g>
  </svg>
}
