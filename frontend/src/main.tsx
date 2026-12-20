import {useCallback, useEffect, useState, useLayoutEffect, useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {CalendarDays, RotateCw, ChevronLeft, ChevronRight, ChevronDown,
  PhoneIncoming, Tractor, ClipboardList, Menu, ArrowRight,
  FlaskConical, ChevronUp, type LucideIcon} from 'lucide-react'
import {context,day,shift,when,clock,compactTime,conflictLabel,resourceStateAt,useRead,windowFromLocal,
  type AvailabilityWindow,type BookingWindow,type Schedule} from './data'
import {icons,label,Feedback,Queue,Requests} from './Queue'
import {FreeTimes,Followups,GroupAndWeather} from './Booking'
import {Settings} from './Settings'
import {expire} from './api'
import {useDrawer} from './useDrawer'
import {Sidebar,staffLinks,activeStaffLink} from './Navigation'
import './styles.css'
import {Fleet} from './Fleet'
import {FleetNav} from './FleetNav'
import {Billing} from './Billing'
import {Statement} from './Statement'
import {OwnerReport} from './OwnerReport'
import {OwnerOverview} from './OwnerOverview'
import {Counter} from './Counter'
import {Khata} from './Khata'

const settings=location.pathname==='/settings/'
const board = day ? '/board/?day='+day : '/board/'
const pages: Record<string,[string,LucideIcon]> = {
  board:['Dispatch board',CalendarDays], requests:['All requests',ClipboardList],
  callbacks:['Callbacks',PhoneIncoming], resources:['Resources',Tractor],
  statement:['Sample statement',ClipboardList],
}
const status = {available:'Free',reserved:'Booked',leave:'On leave',inactive:'Inactive'}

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

function Availability({data,all,evalDay,evalWindow,syncedLabel}:{
  data:Schedule, all:boolean, evalDay:string, evalWindow:AvailabilityWindow|null, syncedLabel?:string
}){
  const [open,set]=useState('')
  const [typeFilter,filter]=useState('')
  const groups=data.equipment_types.map(type=>({code:type.code,name:type.name,behavior:type.behavior,active:type.active}))
  const items=data.items.filter(unit=>!typeFilter||unit.equipment_type===typeFilter)
  const states=new Map(items.map(unit=>[unit.id, resourceStateAt(unit, data.slots, evalWindow)]))
  const freeCount=items.filter(unit=>states.get(unit.id)?.status==='available').length
  return <section className="panel capacity">
    <div className="panelHeading"><h2>Availability</h2><span className="total">{freeCount} of {items.length} free</span></div>
    <div className="filters capacityFilters">
      <label className="select">
        <select aria-label="Filter availability by equipment type" value={typeFilter} onChange={e=>{filter(e.target.value);set('')}}>
          <option value="">All resource types</option>
          {groups.map(type=><option key={type.code} value={type.code}>{type.name}{!type.active?' (inactive)':''}</option>)}
        </select><ChevronDown size={16}/>
      </label>
      {syncedLabel && <small className="syncBadge">{syncedLabel}</small>}
    </div>
    {[...groups,{code:'operator',name:'Operators',behavior:'operator',active:true}].map(type=>{
      const key=type.code
      const Icon=icons[type.behavior]??Tractor
      const units=items.filter(unit=>(unit.equipment_type??'operator')===key)
      if(!units.length) return null
      const free=units.filter(r=>states.get(r.id)?.status==='available').length
      const expanded=open===key
      return <div className="group" key={key}>
        <button className="capacityRow" onClick={()=>set(expanded?'':key)} aria-expanded={expanded}>
          <span><Icon size={18}/>{type.name}{!type.active?' (inactive)':''}</span><strong>{free} <span>/ {units.length}</span></strong>
          {expanded?<ChevronUp size={16}/>:<ChevronDown size={16}/>}
          <span className="segments" aria-hidden="true">{units.map(u=><i key={u.id} className={states.get(u.id)?.status ?? u.status}/>)}</span>
        </button>
        {expanded && <div className="units">{units.map(u=>{
          const unitState=states.get(u.id) ?? {status:u.status, conflicts:[]}
          const conflictText=unitState.conflicts.length ? conflictLabel(unitState.conflicts) : ''
          const stateText=unitState.status==='available' ? 'Free'
            : unitState.status==='inactive' ? 'Inactive'
            : conflictText==='On leave' ? 'On leave' : `Not available ${conflictText}`
          return <div key={u.id}>
            <strong>{u.code}</strong><span>{stateText}</span>
            <FreeTimes data={data} unit={u} dayIso={evalDay}/>
            {data.slots.filter(s=>s.resource===u.id).map(s=><small key={s.start}>
              {s.request && '#'+s.request+' · '}{when(s.start,{month:'short',day:'numeric'})} {clock(s.start)} – {when(s.end,{month:'short',day:'numeric'})} {clock(s.end)}
            </small>)}
          </div>
        })}</div>}
      </div>
    })}
    {!items.length && <p className="empty">No resources registered for this selection.</p>}
    <div className="legend">{Object.entries(status).map(([key,value])=>
      <span key={key}><i className={key}/>{value}</span>)}</div>
    <p className="note">{syncedLabel
      ? 'Showing availability for the selected booking window. Expand a group for full-day free times.'
      : day===context.today
        ? 'Showing what is available now. Expand a group for full-day free times.'
        : 'Showing availability at the current IST time of day. Expand a group for full-day free times.'}</p>
    {!all && <a className="bottomLink" href={board+'#resources'}>View resources <ArrowRight size={16}/></a>}
  </section>
}

function RemoteAvailability({evalDay,fallback,all,evalWindow,syncedLabel}:{
  evalDay:string, fallback:Schedule, all:boolean, evalWindow:AvailabilityWindow|null, syncedLabel?:string
}){
  const remote=useRead<Schedule>('/api/board/?day='+evalDay)
  return <Availability data={remote.data ?? fallback} all={all} evalDay={remote.data ? evalDay : day}
    evalWindow={evalWindow} syncedLabel={syncedLabel}/>
}

function Board({page}:{page:string}){
  const {data,error,retry}=useRead<Schedule>('/api/board/?day='+day)
  const [nowMs,setNowMs]=useState(()=>Date.now())
  const [bookingWindow,setBookingWindow]=useState<BookingWindow|null>(null)
  useEffect(()=>{
    const timer=window.setInterval(()=>setNowMs(Date.now()),60000)
    return ()=>window.clearInterval(timer)
  },[])
  const handleWindowChange=useCallback((win:BookingWindow|null)=>{
    setBookingWindow(win)
  },[])
  const evalDay=bookingWindow ? bookingWindow.startLocal.slice(0,10) : day
  const nowClock=new Date(nowMs+330*60000).toISOString().slice(11,16)
  const evalWindow=bookingWindow
    ? windowFromLocal(bookingWindow.startLocal, bookingWindow.duration, bookingWindow.travel, bookingWindow.requestId)
    : (day===context.today ? {startMs:nowMs, endMs:nowMs} : windowFromLocal(`${day}T${nowClock}`))
  const syncedLabel=bookingWindow && evalWindow
    ? `Synced ${bookingWindow.requestId ? '#'+bookingWindow.requestId+' · ' : ''}${compactTime(new Date(evalWindow.startMs).toISOString())}–${compactTime(new Date(evalWindow.endMs).toISOString())}`
    : undefined
  const overviewLabel=day===context.today
    ? 'Available now'
    : (evalWindow ? `At ${compactTime(new Date(evalWindow.startMs).toISOString())} IST` : undefined)
  const remoteDay=evalDay!==day && /^\d{4}-\d{2}-\d{2}$/.test(evalDay)
  return <>
    <Calendar page={page}/>
    {data ? <div className={'work '+page}>
      {context.owner
        ? <OwnerOverview data={data} evalWindow={evalWindow} evalLabel={overviewLabel}/>
        : page==='board' && <div className="dispatch"><GroupAndWeather data={data}/><Followups/><Queue data={data} onWindowChange={handleWindowChange}/></div>}
      {remoteDay
        ? <RemoteAvailability evalDay={evalDay} fallback={data} all={page==='resources'}
            evalWindow={evalWindow} syncedLabel={syncedLabel}/>
        : <Availability data={data} all={page==='resources'} evalDay={day}
            evalWindow={evalWindow} syncedLabel={syncedLabel}/>}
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
  const [hash,setHash]=useState(location.hash)
  const drawer=useDrawer()
  useEffect(()=>{
    const navigate=()=>{set(current());setHash(location.hash);window.scrollTo(0,0)}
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
        {settings && hash === '#equipment' && <FleetNav/>}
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
  const isFleetPage = location.pathname.startsWith('/fleet/')
  const title = isFleetPage ? 'Fleet' : (staffLinks.find(([href])=>href===activeStaffLink)?.[1]??'Staff workspace')
  return <div className={drawer.open?'shell showing':'shell'}>
    <div className="shade" onClick={drawer.close}/>
    <Sidebar page="" drawer={drawer}/>
    <div className="workspace" inert={drawer.open}>
      <header className="staff-workspace-header">
        <button ref={drawer.trigger} className="mobile icon" aria-label="Open navigation"
          aria-controls="navigation" aria-expanded={drawer.open} onClick={drawer.show}><Menu/></button>
        <strong>{title}</strong>
      </header>
      <main>
        {isFleetPage && <FleetNav/>}
        {context.billing ? <Billing data={context.billing} embedded/> : <div ref={content}/>}
      </main>
    </div>
  </div>
}

const remaining=()=>new Date(context.expires).getTime()-Date.now()
setTimeout(expire, Math.max(0,remaining()))
window.addEventListener('pagehide',()=>{document.body.hidden=true})
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()})
document.addEventListener('visibilitychange',()=>{if(!document.hidden && remaining()<=0)expire()})
createRoot(document.getElementById('root')!).render(context.khata ? <Khata data={context.khata} role={context.role==='M'?'F':context.role} username={context.username}/> : context.fleet ? <Fleet data={context.fleet}/> : context.owner_report ? <OwnerReport data={context.owner_report}/> : context.serverPage || (context.billing && context.role!=='F') ? <StaffWorkspace/> : context.billing ? <Billing data={context.billing}/> : <App/>)
