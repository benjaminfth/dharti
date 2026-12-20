import {BookOpen, CalendarDays, ClipboardList, LayoutGrid, LogOut, PhoneIncoming, Tractor, Wallet, X} from 'lucide-react'
import {Settings as SettingsIcon} from 'lucide-react'
import {Brand,Furrows} from './Brand'
import {csrf} from './api'
import {context,day} from './data'
import {useDrawer} from './useDrawer'

const board = day ? '/board/?day='+day : '/board/'
export const staffLinks = [
  ['/bills/', 'Farmer bills', ClipboardList],
  ['/board/farmers/', 'Farmers', LayoutGrid],
  ['/board/farmer-registrations/', 'Farmer registrations', ClipboardList],
  ['/messages/', 'Messages', PhoneIncoming],
  ['/collections/', 'Collections', ClipboardList],
  ['/completions/', 'Confirmations', ClipboardList],
  ['/equipment/', 'Equipment tracking', Tractor],
] as const
const path=location.pathname
export const activeStaffLink=path.startsWith('/farmers/') ? '/bills/' :
  path.startsWith('/board/farmer-issues/') ? '/board/farmers/' :
  staffLinks.find(([href])=>path.startsWith(href))?.[0]
const pages = [
  ['board','Dispatch board',CalendarDays],
  ['requests','All requests',ClipboardList],
  ['callbacks','Callbacks',PhoneIncoming],
  ['resources','Resources',Tractor],
  ['statement','Sample statement',ClipboardList],
] as const

export function Sidebar({page,drawer}:{page:string,drawer:ReturnType<typeof useDrawer>}){
  const {panel,close}=drawer
  const settings=path==='/settings/'
  const role=context.role==='D'?'Dispatcher':context.role==='M'?'Mechanic':'Owner'
  return <aside id="navigation" ref={panel}>
    <div className="logo"><Brand/><button className="icon mobile" aria-label="Close navigation" onClick={close}><X/></button></div>
    <nav aria-label="Workspace" onDragStart={event=>event.preventDefault()}>
      {context.role==='O' && <a href="/owner/" aria-current={path==='/owner/'?'page':undefined} onClick={close}><LayoutGrid/>Overview</a>}
      {context.role==='O' && <a href="/owner/finances/" aria-current={path==='/owner/finances/'?'page':undefined} onClick={close}><Wallet/>Finance Overview</a>}
      {context.role!=='M' && <a href="/finance/" aria-current={path.startsWith('/finance/')?'page':undefined} onClick={close}><BookOpen/>Finance &amp; Khata</a>}
      {context.role!=='M' && pages.map(([key,title,Icon])=><a key={key} href={context.owner || context.counter || settings || context.billing || context.serverPage || context.owner_report || context.fleet ? board+'#'+key : '#'+key}
        aria-current={page===key?'page':undefined} onClick={close}><Icon/>{title}{key==='callbacks' && !context.counter && context.leads!==undefined && <span>{context.leads}</span>}</a>)}
      {context.role!=='M' && staffLinks.map(([href,label,Icon])=><a key={href} href={href} aria-current={activeStaffLink===href?'page':undefined} onClick={close}><Icon/>{label}</a>)}
      {context.role!=='M' && <a href="/tools/" aria-current={context.counter?'page':undefined} onClick={close}><ClipboardList/>Tool counter</a>}
      <a href="/fleet/" aria-current={path.startsWith('/fleet/')?'page':undefined} onClick={close}><Tractor/>Fleet</a>
      {context.role!=='M' && <a href="/settings/" aria-current={settings?'page':undefined} onClick={close}><SettingsIcon/>{context.role==='O'?'Settings':'Leave'}</a>}
    </nav>
    <Furrows/>
    <div className="profile"><b className="avatar">{(context.username?.[0]??role[0]).toUpperCase()}</b>
      <div><strong>{role}</strong>{context.username && <small>@{context.username}</small>}</div>
      <form method="post" action="/logout/"><input type="hidden" name="csrfmiddlewaretoken" value={csrf}/>
        <button className="icon" aria-label="Sign out" title="Sign out"><LogOut/></button></form>
    </div>
  </aside>
}
