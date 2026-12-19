import {useEffect, useState, useLayoutEffect, useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {CalendarDays, RotateCw, ChevronLeft, ChevronRight, ChevronDown,
  LayoutGrid, PhoneIncoming, Tractor, ClipboardList, LogOut, Menu, X, ArrowRight,
  FlaskConical, ChevronUp, type LucideIcon} from 'lucide-react'
import {context,day,shift,when,clock,useRead,type Schedule} from './data'
import {icons,label,Feedback,Queue,Requests} from './Queue'
import {FreeTimes,Reservations,Followups,GroupAndWeather} from './Booking'
import {Settings as SettingsIcon} from 'lucide-react'
import {Settings} from './Settings'
import {Brand,Furrows} from './Brand'
import {csrf,expire} from './api'
import {useDrawer} from './useDrawer'
import './styles.css'
import {Fleet} from './Fleet'
import {Billing} from './Billing'
import {Statement} from './Statement'
import {OwnerReport} from './OwnerReport'
import {Counter} from './Counter'

const settings=location.pathname==='/settings/'
const board = day ? '/board/?day='+day : '/board/'
const staffLinks = [
  ['/bills/', 'Farmer bills', ClipboardList],
  ['/board/farmers/', 'Farmers', LayoutGrid],
  ['/board/farmer-registrations/', 'Farmer registrations', ClipboardList],
  ['/messages/', 'Messages', PhoneIncoming],
  ['/collections/', 'Collections', ClipboardList],
] as const
const path=location.pathname
const activeStaffLink=path.startsWith('/farmers/') ? '/bills/' :
  path.startsWith('/board/farmer-issues/') ? '/board/farmers/' :
  staffLinks.find(([href])=>path.startsWith(href))?.[0]
const role = context.role==='D' ? 'Dispatcher':'Owner'
const pages: Record<string,[string,LucideIcon]> = {
  board:['Dispatch board',CalendarDays], requests:['All requests',ClipboardList],
  callbacks:['Callbacks',PhoneIncoming], resources:['Resources',Tractor],
  statement:['Sample statement',ClipboardList],
}
const status = {available:'Free',reserved:'Booked',leave:'On leave',inactive:'Inactive'}

function Sidebar({page,drawer}:{page:string, drawer:ReturnType<typeof useDrawer>}){
  const {panel,close}=drawer
  return <aside id="navigation" ref={panel}>
    <div className="logo"><Brand/><button className="icon mobile" aria-label="Close navigation" onClick={close}><X/></button></div>
    <nav aria-label="Workspace" onDragStart={event=>event.preventDefault()}>
      {context.role==='O' && <a href="/owner/" aria-current={context.owner?'page':undefined}><LayoutGrid/>Overview</a>}
      {context.role==='O' && <a href="/owner/finances/">Owner finances</a>}
      {Object.entries(pages).map(([key,[title,Icon]])=><a key={key} href={context.owner || context.counter || settings || context.billing || context.serverPage ? board+'#'+key : '#'+key}
        aria-current={page===key?'page':undefined} onClick={close}>
        <Icon/>{title}{key==='callbacks' && !context.counter && <span>{context.leads}</span>}</a>)}
      {staffLinks.map(([href,label,Icon])=><a key={href} href={href}
        aria-current={activeStaffLink===href?'page':undefined}><Icon/>{label}</a>)}
      <a href="/tools/" aria-current={context.counter?'page':undefined}><ClipboardList/>Tool counter</a>
      <a href="/fleet/"><Tractor/>Fleet</a>
      <a href="/settings/" aria-current={settings?'page':undefined}><SettingsIcon/>{context.role==='O'?'Settings':'Leave'}</a>
    </nav>
    <Furrows/>
    <div className="profile">
      <b className="avatar">{context.username[0].toUpperCase()}</b>
      <div><strong>{role}</strong><small>@{context.username}</small></div>
      <form method="post" action="/logout/">
        <input type="hidden" name="csrfmiddlewaretoken" value={csrf}/>
        <button className="icon" aria-label="Sign out" title="Sign out"><LogOut/></button>
      </form>
    </div>
  </aside>
}

function Calendar({page}:{page:string}){
  const monday=shift(day,-((new Date(day).getUTCDay()+6)%7))
  const url=(iso:string)=>location.pathname+'?day='+iso+'#'+page
  return <section className="week" aria-label="Work week">
    <a className="icon" href={url(shift(day,-7))} aria-label="Previous week"><ChevronLeft/></a>
    <div className="days">{Array.from({length:7},(_,i)=>{
      const iso=shift(monday,i)
      const count=context.week[iso]||0
      return <a key={iso} href={url(iso)} aria-current={iso===day?'date':undefined}
        aria-label={when(iso,{dateStyle:'full'})+', '+count+' queued'}>
        <span>{when(iso,{weekday:'short'})}</span>
        <b>{when(iso,{day:'numeric'})}</b>
        <small>{count} <span>queued</span></small>
      </a>
    })}</div>
    <a className="icon" href={url(shift(day,7))} aria-label="Next week"><ChevronRight/></a>
  </section>
}

function Availability({data,all}:{data:Schedule,all:boolean}){
  const [open,set]=useState('')
  const [typeFilter,filter]=useState('')
  const groups=data.equipment_types.map(type=>({code:type.code,name:type.name,behavior:type.behavior,active:type.active}))
  const items=data.items.filter(unit=>!typeFilter||unit.equipment_type===typeFilter)
  const freeCount=items.filter(unit=>unit.status==='available').length
  return <section className="panel capacity">
    <div className="panelHeading"><h2>Availability</h2><span className="total">{freeCount} of {items.length} free</span></div>
    <div className="filters"><label className="select">
      <select aria-label="Filter availability by equipment type" value={typeFilter} onChange={e=>{filter(e.target.value);set('')}}>
        <option value="">All resource types</option>
        {groups.map(type=><option key={type.code} value={type.code}>{type.name}{!type.active?' (inactive)':''}</option>)}
      </select><ChevronDown size={16}/>
    </label></div>
    {[...groups,{code:'operator',name:'Operators',behavior:'operator',active:true}].map(type=>{
      const key=type.code
      const Icon=icons[type.behavior]??Tractor
      const units=items.filter(unit=>(unit.equipment_type??'operator')===key)
      if(!units.length) return null
      const free=units.filter(r=>r.status==='available').length
      const expanded=open===key
      return <div className="group" key={key}>
        <button className="capacityRow" onClick={()=>set(expanded?'':key)} aria-expanded={expanded}>
          <span><Icon size={18}/>{type.name}{!type.active?' (inactive)':''}</span><strong>{free} <span>/ {units.length}</span></strong>
          {expanded?<ChevronUp size={16}/>:<ChevronDown size={16}/>}
          <span className="segments" aria-hidden="true">{units.map(u=><i key={u.id} className={u.status}/>)}</span>
        </button>
        {expanded && <div className="units">{units.map(u=><div key={u.id}>
          <strong>{u.code}</strong><span>{status[u.status]}</span>
          <FreeTimes data={data} unit={u}/>
          {data.slots.filter(s=>s.resource===u.id).map(s=><small key={s.start}>
            {s.request && '#'+s.request+' · '}{when(s.start,{month:'short',day:'numeric'})} {clock(s.start)} – {when(s.end,{month:'short',day:'numeric'})} {clock(s.end)}
          </small>)}
        </div>)}</div>}
      </div>
    })}
    {!items.length && <p className="empty">No resources registered for this selection.</p>}
    <div className="legend">{Object.entries(status).map(([key,value])=>
      <span key={key}><i className={key}/>{value}</span>)}</div>
    <p className="note">Expand a group for free times. Booked periods include travel. Verify readiness before dispatch.</p>
    {!all && <a className="bottomLink" href={board+'#resources'}>View resources <ArrowRight size={16}/></a>}
  </section>
}

function Overview({data}:{data:Schedule}){
  return <section className="panel">
    <div className="panelHeading"><h2>Requests by service</h2><span>{data.queue.length} queued</span></div>
    {Object.entries(label).filter(([k])=>!['tractor','operator'].includes(k)).map(([key,title])=>{
      const count=data.queue.filter(r=>r.service===key).length
      const Icon=icons[key]
      return <div key={key} className="demand"><span className={'service '+key}><Icon size={17}/>{title}</span>
        <progress max={data.queue.length || 1} value={count} aria-label={title}/><strong>{count}</strong></div>
    })}
    <a className="bottomLink" href={board}>Open dispatch board <ArrowRight size={16}/></a>
    <a className="bottomLink" href={board+'#callbacks'}>{context.leads} open callbacks across all days <ArrowRight size={16}/></a>
  </section>
}

function Board({page}:{page:string}){
  const {data,error,retry}=useRead<Schedule>('/api/board/?day='+day)
  return <>
    <Calendar page={page}/>
    {data ? <div className={'work '+page}>
      {context.owner ? <Overview data={data}/> : page==='board' && <div className="dispatch"><GroupAndWeather data={data}/><Followups/><Reservations data={data}/><Queue data={data}/></div>}
      <Availability data={data} all={page==='resources'}/>
    </div>:<Feedback error={error} retry={retry}/>}
  </>
}

function current(){
  if(settings)return 'settings'
  const hash=location.hash.slice(1) || (location.pathname==='/desk/'?'callbacks':'board')
  return context.counter?'tools':context.owner?'owner':Object.hasOwn(pages,hash)?hash:'board'
}

function App(){
  const [page,set]=useState(current)
  const drawer=useDrawer()
  useEffect(()=>{
    const navigate=()=>{set(current());window.scrollTo(0,0)}
    window.addEventListener('hashchange',navigate)
    return ()=>window.removeEventListener('hashchange',navigate)
  },[])
  const dated=!settings && !context.counter && !['requests','callbacks','statement'].includes(page)
  const title=settings?(context.role==='O'?'Settings':'Operator leave'):
    context.counter?'Tool counter':context.owner?'Owner overview':pages[page][0]
  useEffect(()=>{document.title=title+' · Dharti'},[title])
  return <div className={drawer.open?'shell showing':'shell'}>
    <div className="shade" onClick={drawer.close}/>
    <Sidebar page={page} drawer={drawer}/>
    <div className="workspace" inert={drawer.open}>
      <header>
        <button ref={drawer.trigger} className="mobile icon" aria-label="Open navigation"
          aria-controls="navigation" aria-expanded={drawer.open} onClick={drawer.show}><Menu/></button>
        <div className="heading">
          <h1>{title}</h1>
          <div className="metadata">
            <span>{when(context.today,{weekday:'short',day:'numeric',month:'short',year:'numeric'})} IST</span>
            <span className="test"><FlaskConical size={13}/>Test money</span>
          </div>
        </div>
        <div className="actions">
            {dated && <>
              <a className="outline" href={location.pathname+'?day='+context.today+'#'+page}>Today</a>
              <label className="date"><CalendarDays size={17}/>{when(day,{day:'numeric',month:'short',year:'numeric'})}<ChevronDown size={16}/>
                <input type="date" min="0002-01-01" max="9998-12-31" aria-label="Choose workday" value={day}
                  onClick={event=>event.currentTarget.showPicker?.()}
                  onChange={event=>{if(event.target.value)location.assign(location.pathname+'?day='+event.target.value+'#'+page)}}/>
              </label>
            </>}
            <button className="primary" aria-label="Refresh" onClick={()=>location.reload()}><RotateCw size={16}/><span>Refresh</span></button>
          </div>
      </header>
      <main>
        {settings ? <Settings/> : context.counter ? <Counter data={context.counter}/> :
          page==='statement' ? <Statement/> : dated ? <Board page={page}/> :
          <Requests key={page} leads={page==='callbacks'}/>}
      </main>
    </div>
  </div>
}

function StaffWorkspace(){
  const drawer=useDrawer()
  const content=useRef<HTMLDivElement>(null)
  useLayoutEffect(()=>{
    const section=document.getElementById('staff-page-content')
    if(section && content.current){
      content.current.append(section)
      section.hidden=false
    }
  },[])
  const title=staffLinks.find(([href])=>href===activeStaffLink)?.[1]??'Staff workspace'
  return <div className={drawer.open?'shell showing':'shell'}>
    <div className="shade" onClick={drawer.close}/>
    <Sidebar page="" drawer={drawer}/>
    <div className="workspace" inert={drawer.open}>
      <header className="staff-workspace-header">
        <button ref={drawer.trigger} className="mobile icon" aria-label="Open navigation"
          aria-controls="navigation" aria-expanded={drawer.open} onClick={drawer.show}><Menu/></button>
        <strong>{title}</strong>
      </header>
      <main>{context.billing ? <Billing data={context.billing} embedded/> : <div ref={content}/>}</main>
    </div>
  </div>
}

const remaining=()=>new Date(context.expires).getTime()-Date.now()
setTimeout(expire, Math.max(0,remaining()))
window.addEventListener('pagehide',()=>{document.body.hidden=true})
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()})
document.addEventListener('visibilitychange',()=>{if(!document.hidden && remaining()<=0)expire()})
createRoot(document.getElementById('root')!).render(context.fleet ? <Fleet data={context.fleet}/> : context.owner_report ? <OwnerReport data={context.owner_report}/> : context.serverPage || (context.billing && context.role!=='F') ? <StaffWorkspace/> : context.billing ? <Billing data={context.billing}/> : <App/>)
