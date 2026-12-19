export function Brand(){
  return <div className="brand">
    <svg viewBox="0 0 40 40" width="43" height="43" fill="none" aria-hidden="true">
      <circle cx="20" cy="20" r="18" stroke="currentColor" strokeWidth="2.2"/>
      <circle cx="20" cy="13" r="5.5" fill="#f6c568"/>
      <g stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
        <path d="M3 17Q20 19 30 34M3 23Q14 24 23 37M6 30L13 35M37 17Q27 18 20 23M37 23Q30 24 25 28M34 30L29 32"/>
      </g>
    </svg>Dharti</div>
}

// The field illustration sits behind the account controls, outside the data area.
export function Furrows(){
  return <svg className="furrows" viewBox="0 0 240 320" aria-hidden="true">
    <defs>
      <radialGradient id="glow">
        <stop stopColor="#ffedb6"/>
        <stop offset="1" stopColor="#fff8dd" stopOpacity="0"/>
      </radialGradient>
      <linearGradient id="meadow" x2="0" y2="1">
        <stop stopColor="#91c593"/><stop offset="1" stopColor="#337f61"/>
      </linearGradient>
      <g id="tree" fill="#518f71">
        <path d="M-1 0V-25H1V0Z"/>
        <ellipse cy="-24" rx="5" ry="18"/>
      </g>
    </defs>
    <circle cx="163" cy="110" r="109" fill="url(#glow)"/>
    <circle cx="163" cy="110" r="31" fill="#ffd480"/>
    <path stroke="#68927e" strokeLinecap="round" fill="none" d="M68 78q4-1 7 3q2-5 7-5m11-10q3-1 5 2q2-4 5-4"/>
    <path fill="#c6dfcb" d="M0 106Q45 99 110 131T240 108V320H0Z"/>
    <path fill="#a3cdb0" d="M0 163Q69 129 100 137T240 112V320H0Z"/>
    <use href="#tree" x="199" y="154"/><use href="#tree" x="213" y="149"/>
    <use href="#tree" transform="translate(187 155) scale(.7)"/>
    <path fill="#78b28e" d="M0 135Q59 133 164 175L240 172V320H0Z"/>
    <path fill="#b8d895" d="M240 142Q139 148 0 212V320H240Z"/>
    <path fill="url(#meadow)" d="M0 156Q166 180 240 245V320H0Z"/>
    <g stroke="#e3efb9" strokeWidth="2" fill="none" opacity=".68">
      {[0,1,2,3,4,5,6].map(i=><path key={i} d={`M0 ${162+i*5}Q${168-i*23} ${197+i*10} ${250-i*48} 323`}/>)}
    </g>
  </svg>
}
