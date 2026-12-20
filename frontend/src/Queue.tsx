import {Booking} from './Booking'
import {Capture,Complete} from './Intake'
import {useEffect,useState} from 'react'
import {ChevronDown, ChevronRight, ChevronLeft, Search, Phone, ArrowRight, X,
  Wheat, Tractor, Sprout, Wrench, Users, Scissors, Combine, type LucideIcon} from 'lucide-react'
import {clock, context, day, shortDate, when, useRead, type Intake,type Schedule} from './data'

export const icons:Record<string,LucideIcon> = {
  tractor:Tractor, rotavator:Sprout, tool:Wrench, operator:Users, combine:Combine,
  reaper:Scissors, drill:Wheat
}
export const label:Record<string,string> = {
  tractor:'Tractor', rotavator:'Rotavator', drill:'Seed drill', tool:'Tool',
  operator:'Operator', combine:'Combine', reaper:'Reaper'
}

export function SearchField({value,set,placeholder}:{value:string,set:(s:string)=>void,placeholder:string}){
  return <div className="search"><Search size={17}/>
    <input type="search" placeholder={placeholder} aria-label={placeholder} maxLength={255}
      value={value} onChange={e=>set(e.target.value)}/>
    {value && <button className="icon clear" aria-label="Clear search" onClick={()=>set('')}><X/></button>}
  </div>
}

export function Pager({page,more,go}:{page:number,more:boolean,go:(p:number)=>void}){
  return <div className="pager">
    <button className="icon" disabled={page===1} aria-label="Previous page" onClick={()=>go(page-1)}><ChevronLeft/></button>
    Page {page}
    <button className="icon" disabled={!more} aria-label="Next page" onClick={()=>go(page+1)}><ChevronRight/></button>
  </div>
}

export function Feedback({error,retry}:{error?:string,retry:()=>void}){
  if(error) return <div className="empty" role="alert">{error}<button className="outline" onClick={retry}>Retry</button></div>
  return <div className="skeleton" role="status" aria-label="Loading records"><i/><i/><i/></div>
}

function Row({row,open,toggle,data}:{row:Intake,data:Schedule,open:boolean,toggle:()=>void}){
  const farmer = context.labels[row.id]
  const service = row.service!
  const Icon = icons[service] ?? Tractor
  const nextDay = when(row.latest!,{dateStyle:'short'}) !== when(day,{dateStyle:'short'})
  return <>
    <tr className={open?'expanded':''} onClick={toggle}>
      <td className="ref">#{row.id}{farmer?.order_ref && <small>{farmer.order_ref}</small>}</td>
      <td><button id={'booking-'+row.id} className="name" aria-expanded={open}>{farmer?.name ?? 'Request #'+row.id}</button>
        <small>{farmer?.village}{farmer?.requested_quantity && ` · Qty ${farmer.requested_quantity}`}</small>
        {farmer?.followup && <small className="followup">{farmer.followup.status}</small>}</td>
      <td><span className={'service '+service}><Icon size={17}/>{label[service] ?? service}</span></td>
      <td>{clock(row.desired!)} – {clock(row.latest!)}{nextDay && <small>Ends {shortDate(row.latest!)}</small>}</td>
      <td aria-hidden="true">{open?<ChevronDown/>:<ChevronRight/>}</td>
    </tr>
    {open && <tr className="details"><td colSpan={5}>
      <div><a href={'tel:'+row.phone}><Phone size={15}/>{row.phone}</a>
        {farmer?.order_ref && <span>Order · {farmer.order_ref}</span>}
        {farmer?.plot && <span>Plot · {farmer.plot}</span>}
        {row.crop && <span>Crop · {row.crop}</span>}
        {farmer?.requested_quantity && <span>Qty · {farmer.requested_quantity}</span>}
        {farmer?.estimated_amount && <span>Est. · ₹{farmer.estimated_amount}</span>}
        <span>Source · {row.channel}</span>
      </div>
      {farmer?.siblings && farmer.siblings.length > 1 && <small>Parent order lines: {farmer.siblings.map(s=>`#${s.id} ${s.service} (${s.state})`).join(' · ')}</small>}
      {farmer && <small>Service rank {farmer.rank} · Received {shortDate(farmer.arrival)} {clock(farmer.arrival)} IST</small>}
      <Booking row={row} data={data}/>
    </td></tr>}
  </>
}

export function Queue({data}:{data:Schedule}){
  const rows=data.queue
  const [term,search] = useState('')
  const [deal,chooseDeal] = useState(0)
  const [kind,filter] = useState('')
  const [page,go] = useState(1)
  const [expanded,expand] = useState<number>()
  useEffect(()=>{
    function openFollowup(){
      const id=Number(location.hash.match(/^#followup-(\d+)$/)?.[1])
      if(!context.attention.some(r=>r.id===id && r.day===day))return
      const index=rows.findIndex(r=>r.id===id)
      if(index<0)return
      search('');filter('');chooseDeal(0);go(Math.floor(index/8)+1);expand(id)
      requestAnimationFrame(()=>document.getElementById('booking-'+id)?.focus())
    }
    openFollowup()
    window.addEventListener('hashchange',openFollowup)
    return ()=>window.removeEventListener('hashchange',openFollowup)
  },[rows])
  const matching = rows.filter(row=>{
    const who = context.labels[row.id]
    return (!deal || context.deal_by_request[row.id]===deal) && (!kind || row.service===kind) &&
      [who?.name,who?.village,'#'+row.id,row.phone].some(s=>s?.toLowerCase().includes(term.toLowerCase().trim()))
  })
  const start=(page-1)*8
  function reset(){go(1); expand(undefined)}
  return <section className="panel queue">
    <div className="panelHeading"><h2>Booking queue <span className="count">{matching.length}</span></h2>
      <span className="muted">Oldest first</span></div>
    <div className="filters">
      <SearchField value={term} set={v=>{search(v);reset()}} placeholder="Search farmer, village or ID"/>
      <label className="select"><select aria-label="Filter by service" value={kind} onChange={e=>{filter(e.target.value);reset()}}>
        <option value="">All services</option>
        {Object.entries(label).filter(([k])=>!['tractor','operator'].includes(k)).map(([k,v])=><option key={k} value={k}>{v}</option>)}
      </select><ChevronDown size={16}/></label>
    </div>
    <div className="filters">
      <label>Group deal <select value={deal} onChange={e=>{chooseDeal(+e.target.value);reset()}}>
        <option value={0}>All groups</option>
        {context.deals.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}
      </select></label>
    </div>
    {matching.length ? <>
      <table className="bookings">
        <thead><tr><th>ID</th><th>Farmer</th><th>Service</th><th>Requested time</th><th aria-label="Details"/></tr></thead>
        <tbody>{matching.slice(start,start+8).map(row=><Row data={data} key={row.id} row={row} open={expanded===row.id}
          toggle={()=>expand(row.id===expanded?undefined:row.id)}/>)}</tbody>
      </table>
      <footer><span>{start+1}–{Math.min(start+8,matching.length)} of {matching.length}</span>
        <Pager page={page} go={p=>{go(p);expand(undefined)}} more={start+8<matching.length}/></footer>
    </>:<div className="empty">{rows.length ?
      <>No requests match your search.<button className="outline" onClick={()=>{search('');filter('');chooseDeal(0);reset()}}>Clear filters</button></> :
      'No requests start on this day. Choose another date to check the queue.'}</div>}
  </section>
}

interface Inbox {items:Intake[], farmers:{id:number,name:string}[], page:number, has_more:boolean}

export function Requests({leads}:{leads:boolean}){
  const [page,go]=useState(1)
  const [term,search]=useState('')
  const [stateFilter,setStateFilter]=useState('')
  const query = new URLSearchParams({page:String(page),sort:'-id'})
  if(leads) query.set('state','lead')
  else if(stateFilter) query.set('state',stateFilter)
  if(term.trim()) query.set('q',term.trim())
  const {data,error,retry}=useRead<Inbox>('/api/desk/?'+query)
  return <section className="panel">
    <div className="panelHeading"><h2>{leads?'Open leads':'Request history'}</h2>
      {!leads && <label className="select"><span className="sr-only">Filter by status</span><select aria-label="Filter requests by status" value={stateFilter} onChange={e=>{setStateFilter(e.target.value);go(1)}}>
        <option value="">All statuses</option>{['lead','queued','reserved','held','running','out','done','cancelled'].map(state=><option key={state} value={state}>{state==='cancelled'?'Cancelled':state[0].toUpperCase()+state.slice(1)}</option>)}
      </select></label>}
      <SearchField value={term} set={v=>{search(v);go(1)}} placeholder="Search name or phone"/></div>
    {leads && <Capture/>}
    {!data ? <Feedback error={error} retry={retry}/> : <>
      {data.items.length===0 && <p className="empty">{term?'No matches. Try a different name or phone.':'There are no requests here.'}</p>}
      {data.items.map(r=><div key={r.id} className="contact">
        <span className="ref">#{r.id}</span>
        <div><strong>{data.farmers.find(f=>f.id===r.farmer)?.name ?? 'New contact'}</strong>
          <small>{r.channel} · {r.state}</small></div>
        {r.cancellation_source==='farmer' && <div className="cancellation-meta">
          <strong>Cancelled by Farmer</strong>
          <small>{r.cancelled_by} · {r.cancelled_at ? when(r.cancelled_at,{dateStyle:'medium',timeStyle:'short'}) : 'Time unavailable'}</small>
          {r.cancellation_reason && <small>Reason: {r.cancellation_reason}</small>}
        </div>}
        <a href={'tel:'+r.phone}><Phone size={16}/>{r.phone}</a>
        {r.state==='lead' && <Complete row={r}/>}
        {r.desired && <a href={'/board/?day='+when(r.desired,{year:'numeric',month:'2-digit',day:'2-digit'}).split('/').reverse().join('-')}>
          {shortDate(r.desired)} <ArrowRight size={16}/></a>}
      </div>)}
      <footer><Pager page={page} go={go} more={data.has_more}/></footer>
    </>}
  </section>
}
