import {useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {CalendarDays, RotateCw, ChevronLeft, ChevronRight, ChevronDown,
  LayoutGrid, PhoneIncoming, Tractor, ClipboardList, LogOut, Menu, X, ArrowRight, MessageCircle,
  FlaskConical, CalendarCheck, ChevronUp, type LucideIcon} from 'lucide-react'
import {context,day,shift,when,clock,useRead,type Schedule} from './data'
import {icons,label,Feedback,Queue,Requests} from './Queue'
import {Brand,Furrows} from './Brand'
import {csrf,expire} from './api'
import './styles.css'

const board = '/board/?day='+day
const role = context.role==='D' ? 'Dispatcher':'Owner'
const pages: Record<string,[string,LucideIcon]> = {
  board:['Dispatch board',CalendarDays], requests:['All requests',ClipboardList],
  callbacks:['Callbacks',PhoneIncoming], resources:['Resources',Tractor],
}
const status = {leave:'On leave',reserved:'Booked',available:'Free',inactive:'Inactive'}

function Sidebar({page,close}:{page:string, close:()=>void}){
  return <aside>
    <div className="logo"><Brand/><button className="icon mobile" aria-label="Close navigation" onClick={close}><X/></button></div>
    <nav aria-label="Workspace">
      {context.role==='O' && <a href={'/owner/?day='+day} aria-current={context.owner?'page':undefined}><LayoutGrid/>Overview</a>}
      {Object.entries(pages).map(([key,[title,Icon]])=><a key={key} href={context.owner ? board+'#'+key : '#'+key}
        aria-current={page===key?'page':undefined} onClick={close}>
        <Icon/>{title}{key==='callbacks' && <span>{context.leads}</span>}</a>)}
      <a href="/messages/"><MessageCircle/>Messages</a>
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
        <span>{when(iso,{weekday:'short'})} <b>{when(iso,{day:'numeric'})}</b></span>
        <small>{count} <span>queued</span></small>
      </a>
    })}</div>
    <a className="icon" href={url(shift(day,7))} aria-label="Next week"><ChevronRight/></a>
  </section>
}

function Availability({data,all}:{data:Schedule,all:boolean}){
  const [open,set]=useState('')
  return <section className="panel capacity">
    <div className="panelHeading"><h2>Availability</h2><span className="muted">Free / total</span></div>
    {Object.entries(icons).map(([key,Icon])=>{
      const units=data.items.filter(r=>r.kind===key)
      if(!units.length) return null
      const free=units.filter(r=>r.status==='available').length
      const expanded=open===key
      return <div className="group" key={key}>
        <button className="capacityRow" onClick={()=>set(expanded?'':key)} aria-expanded={expanded}>
          <span><Icon size={19}/>{label[key]}s</span><strong>{free} <span>/ {units.length}</span></strong>
          {expanded?<ChevronUp size={16}/>:<ChevronDown size={16}/>}
          <span className="segments" aria-hidden="true">{units.map(u=><i key={u.id} className={u.status}/>)}</span>
        </button>
        {expanded && <div className="units">{units.map(u=><div key={u.id}>
          <strong>{u.code}</strong><span>{status[u.status]}</span>
          {data.slots.filter(s=>s.resource===u.id).map(s=><small key={s.start}>
            {s.request && '#'+s.request+' · '}{when(s.start,{month:'short',day:'numeric'})} {clock(s.start)} – {when(s.end,{month:'short',day:'numeric'})} {clock(s.end)}
          </small>)}
        </div>)}</div>}
      </div>
    })}
    {!data.items.length && <p className="empty">No resources registered.</p>}
    <div className="legend">{Object.entries(status).map(([key,value])=>
      <span key={key}><i className={key}/>{value}</span>)}</div>
    <p className="note">Free means no booking or leave recorded for the whole day. Check machine readiness before dispatch.</p>
    {!all && <a className="bottomLink" href={board+'#resources'}>View resources <ArrowRight size={16}/></a>}
  </section>
}

function Overview({data}:{data:Schedule}){
  return <section className="panel">
    <div className="panelHeading"><h2>Requests by service</h2><span>{data.queue.length} queued</span></div>
    {Object.entries(label).filter(([k])=>!['tractor','operator'].includes(k)).map(([key,title])=>{
      const count=data.queue.filter(r=>r.service===key).length
      const Icon=icons[key]
      return <div key={key} className="demand"><Icon size={18}/>{title}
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
      {context.owner ? <Overview data={data}/> : page==='board' && <Queue rows={data.queue}/>}
      <Availability data={data} all={page==='resources'}/>
    </div>:<Feedback error={error} retry={retry}/>}
  </>
}

function current(){
  const hash=location.hash.slice(1)
  return context.owner?'owner':Object.hasOwn(pages,hash)?hash:'board'
}

function App(){
  const [page,set]=useState(current)
  const [menu,toggle]=useState(false)
  useEffect(()=>{
    const navigate=()=>{set(current());window.scrollTo(0,0)}
    const close=(event:KeyboardEvent)=>{
      if(event.key==='Escape' && menu){
        toggle(false)
        requestAnimationFrame(()=>document.querySelector<HTMLButtonElement>('header button')?.focus())
      }
    }
    window.addEventListener('hashchange',navigate)
    window.addEventListener('keydown',close)
    return ()=>{window.removeEventListener('hashchange',navigate);window.removeEventListener('keydown',close)}
  },[menu])
  useEffect(()=>{
    const desktop=matchMedia('(min-width:1091px)')
    const reset=()=>toggle(false)
    desktop.addEventListener('change',reset)
    if(menu) document.querySelector<HTMLButtonElement>('.logo button')?.focus()
    return ()=>desktop.removeEventListener('change',reset)
  },[menu])
  const dated=page!=='requests' && page!=='callbacks'
  const title=context.owner?'Owner overview':pages[page][0]
  useEffect(()=>{document.title=title+' · Dharti'},[title])
  return <div className={menu?'shell showing':'shell'}>
    {menu && <div className="shade" onClick={()=>toggle(false)}/>}
    <Sidebar page={page} close={()=>toggle(false)}/>
    <div className="workspace" inert={menu}>
      <header>
        <button className="mobile icon" aria-label="Open navigation" onClick={()=>toggle(true)}><Menu/></button>
        <span className="business"><CalendarCheck size={17}/>{when(context.today,{weekday:'long',day:'numeric',month:'long',year:'numeric'})}</span>
        <span className="zone">IST</span>
        <span className="test"><FlaskConical size={15}/>Test money</span>
      </header>
      <main>
        <div className="heading">
          <h1>{title}</h1>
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
        </div>
        {dated ? <Board page={page}/> : <Requests key={page} leads={page==='callbacks'}/>}
      </main>
    </div>
  </div>
}

const remaining=()=>new Date(context.expires).getTime()-Date.now()
setTimeout(expire, Math.max(0,remaining()))
window.addEventListener('pagehide',()=>{document.body.hidden=true})
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()})
document.addEventListener('visibilitychange',()=>{if(!document.hidden && remaining()<=0)expire()})
createRoot(document.getElementById('root')!).render(<App/>)
