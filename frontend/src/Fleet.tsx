import {useRef,useState,type FormEvent,type ReactNode} from 'react'
import {Boxes,ClipboardList,Menu,RotateCw,Tractor,TriangleAlert} from 'lucide-react'
import {Sidebar} from './Navigation'
import {useDrawer} from './useDrawer'
import {context,when} from './data'
import {jsonCommand,RequestError} from './api'
import {inr} from './Statement'
import './fleet.css'

type Machine = {
  machine:number,code:string,type_name:string,meter:string,status:'down'|'busy'|'available',
  due:string|null,interval:string|null,overdue?:string,approaching?:string,serviceable:boolean,
  running:{id:number,meter:string}|null
}
export type FleetData = {
  items:Machine[],page:number,has_more:boolean,types:Record<string,string>,
  faults:{id:number,machine__resource__code:string,detail:string,job_id:number|null,created_at:string}[],
  parts:{id:number,sku:string,label:string,minimum:number,balance:number}[],
  services:{id:number,machine__resource__code:string,reading:string,cost:string,created_at:string}[],
  movements:{id:number,part__sku:string,delta:number,reason:string,service_id:number|null,created_at:string}[]
}

const sections={machines:'Machines',faults:'Fault queue',parts:'Parts stock',history:'History'} as const
type Section=keyof typeof sections
const statuses={available:'Available',busy:'Working or occupied',down:'Down'}
const preferencesKey='dharti:fleet:'+context.username
function preferences(){
  try {
    const saved=JSON.parse(localStorage.getItem(preferencesKey)||'{}')
    return {dense:saved.dense===true,meter:saved.meter!==false,maintenance:saved.maintenance!==false}
  }catch{return {dense:false,meter:true,maintenance:true}}
}
const date=(iso:string)=>when(iso,{dateStyle:'medium',timeStyle:'short'})
const hours=(value:string)=>value.replace(/(\.\d*?[1-9])0+$|\.0+$/,'$1')

function Action({path,action,body=true,children}:{
  path:string,action:string,body?:boolean,children?:ReactNode
}){
  const retry=useRef<null|(()=>Promise<unknown>)>(null)
  const locked=useRef(false)
  const [busy,setBusy]=useState(false)
  const [unknown,setUnknown]=useState(false)
  const [error,setError]=useState('')
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(locked.current)return
    if(!retry.current){
      const payload:Record<string,string|number>={}
      for(const [name,raw] of new FormData(event.currentTarget)){
        if(raw==='')continue
        payload[name]=name==='delta'||name==='service'?Number(raw):String(raw)
      }
      retry.current=jsonCommand(path,body?payload:undefined)
    }
    locked.current=true
    setBusy(true)
    setError('')
    try{await retry.current();location.reload()}
    catch(failure){
      if(failure instanceof RequestError && failure.status<500){
        retry.current=null
        setUnknown(false)
        setError([failure.message,...Object.values(failure.fields)].join(' '))
      }else{
        setUnknown(true)
        setError('Outcome unknown. Retry this action with the same reference or refresh to check the record.')
      }
      locked.current=false
      setBusy(false)
    }
  }
  return <form className="entry" onSubmit={submit}>
    {children && <fieldset disabled={busy||unknown}>{children}</fieldset>}
    <button className="primary" disabled={busy}>{busy?'Saving?':unknown?'Retry':action}</button>
    {error && <p role="alert">{error}</p>}
  </form>
}

function MachineActions({unit,canService}:{unit:Machine,canService:boolean}){
  return <>
    {unit.status!=='down' && <details>
      <summary>Report fault</summary>
      <p>Reporting puts this machine out of service and releases affected bookings for dispatch recovery.</p>
      {unit.running && <p>Running visit #{unit.running.id}. Enter the final reading and idle hours to close the interrupted visit.</p>}
      <Action path={`/machines/${unit.machine}/fault/`} action="Report and mark down">
        <label>Fault details<input name="detail" required maxLength={255}/></label>
        {unit.running && <>
          <label>Final meter (hours)<input name="reading" required inputMode="decimal" defaultValue={unit.running.meter}/></label>
          <label>Idle hours<input name="idle" required inputMode="decimal" defaultValue="0"/></label>
        </>}
      </Action>
    </details>}
    {canService && <details>
      <summary>Preventive service</summary>
      {unit.serviceable ? <Action path={`/machines/${unit.machine}/service/`} action="Record service">
        <input type="hidden" name="reading" value={unit.meter}/>
        <label>Service cost (?)<input name="cost" required inputMode="decimal" pattern="[0-9]{1,14}[.][0-9]{2}"/></label>
      </Action> : <p>{unit.interval===null?'Service interval is unset.':'Service requires an available machine.'}</p>}
    </details>}
  </>
}

export function Fleet({data}:{data:FleetData}){
  const drawer=useDrawer()
  const initial=location.hash.slice(1)
  const [section,setSection]=useState<Section>(Object.hasOwn(sections,initial)?initial as Section:'machines')
  const [prefs,setPrefs]=useState(preferences)
  const [partQuery,searchParts]=useState('')
  const [stock,setStock]=useState(false)
  const params=new URLSearchParams(location.search)
  const canService=context.role==='M'||context.role==='O'
  const parts=data.parts.filter(p=>(!stock||p.balance<p.minimum)&&
    (p.sku+' '+p.label).toLowerCase().includes(partQuery.trim().toLowerCase()))
  const icons={machines:Tractor,faults:TriangleAlert,parts:Boxes,history:ClipboardList}
  function choose(next:Section){
    setSection(next)
    history.replaceState(null,'','#'+next)
  }
  function change(key:keyof typeof prefs,value:boolean){
    const next={...prefs,[key]:value}
    setPrefs(next)
    try{localStorage.setItem(preferencesKey,JSON.stringify(next))}catch{/* Preferences remain in this tab. */}
  }
  function page(target:number){
    const query=new URLSearchParams(location.search)
    query.set('page',String(target))
    return '?'+query.toString()+'#machines'
  }
  return <div className={drawer.open?'shell showing':'shell'}>
    <div className="shade" onClick={drawer.close}/>
    <Sidebar page="" drawer={drawer}/>
    <div className={'workspace fleet'+(prefs.dense?' fleet-compact':'')} inert={drawer.open}>
    <header className="fleet-header">
      <button ref={drawer.trigger} className="mobile icon" aria-label="Open navigation" aria-controls="navigation" aria-expanded={drawer.open} onClick={drawer.show}><Menu/></button>
      <div className="heading"><h1>Fleet</h1><div className="metadata">{context.username} ? {context.role==='M'?'Mechanic':context.role==='O'?'Owner':'Dispatcher'}</div></div>
      <div className="actions">
        <a className="outline" href="/fleet/overview/">Overview</a>
        <a className="outline" href="/fleet/fuel/">Fuel logs</a>
        <a className="outline" href="/fleet/inventory/">Inventory</a>
        {context.role==='O' && <a className="outline" href="/settings/#equipment">Equipment settings</a>}
        <button className="icon" aria-label="Refresh fleet" onClick={()=>location.reload()}><RotateCw size={17}/></button>
      </div>
    </header>
    <main>
      <div className="fleet-tabs" aria-label="Fleet sections">
        {Object.entries(sections).map(([key,title])=>{
          const Icon=icons[key as Section]
          return <button type="button" key={key} aria-pressed={section===key} onClick={()=>choose(key as Section)}>
            <Icon size={17}/>{title}{key==='faults'&&<span className="count">{data.faults.length}</span>}
          </button>
        })}
      </div>
      {section==='machines' && <section className="panel fleet-panel">
        <div className="panelHeading"><h2>Machine register</h2><small>Page {data.page}</small></div>
        <form className="fleet-toolbar" method="get" action="/fleet/#machines" onSubmit={e=>{
          e.preventDefault()
          const search=new URLSearchParams()
          for(const [key,value] of new FormData(e.currentTarget)){
            if(typeof value==='string'&&value.trim())search.set(key,value.trim())
          }
          location.assign('/fleet/?'+search.toString()+'#machines')
        }}>
          <label>Machine tag<input type="search" name="q" maxLength={255} defaultValue={params.get('q')??''}/></label>
          <label>Equipment type<select name="type" defaultValue={params.get('type')??''}>
            <option value="">All types</option>
            {Object.entries(data.types).sort((a,b)=>a[1].localeCompare(b[1])).map(([key,label])=>
              <option key={key} value={key}>{label}</option>)}
          </select></label>
          <label>Order<select name="sort" defaultValue={params.get('sort')??'id'}>
            <option value="id">Oldest registered</option><option value="-id">Newest registered</option>
          </select></label>
          <button className="outline">Apply filters</button>
        </form>
        <details className="fleet-prefs"><summary>Customize view</summary>
          <div className="fleet-checks">
            <label><input type="checkbox" checked={prefs.dense} onChange={e=>change('dense',e.target.checked)}/> Compact rows</label>
            <label><input type="checkbox" checked={prefs.meter} onChange={e=>change('meter',e.target.checked)}/> Show meter</label>
            <label><input type="checkbox" checked={prefs.maintenance} onChange={e=>change('maintenance',e.target.checked)}/> Show service details</label>
          </div>
        </details>
        {data.items.map(unit=><details className="fleet-row" key={unit.machine}>
          <summary><strong>{unit.code}</strong><span>{unit.type_name}</span>
            {prefs.meter&&<span>{hours(unit.meter)} h</span>}
            <span className={'fleet-status '+unit.status}>{statuses[unit.status]}</span>
            {prefs.maintenance&&<small>{unit.overdue!==undefined?`${unit.overdue} hours overdue`:
              unit.approaching!==undefined?`Service due in ${unit.approaching} hours`:
              unit.due===null?'No service target':`Next due at ${hours(unit.due)} h`}</small>}
          </summary>
          <div className="fleet-details">
            <p>Meter {hours(unit.meter)} h ? Service interval {unit.interval===null?'unset':hours(unit.interval)+' h'}</p>
            <MachineActions unit={unit} canService={canService}/>
          </div>
        </details>)}
        {data.items.length===0 && <p className="empty">No machines match these filters.</p>}
        <footer>{data.page>1&&<a className="outline" href={page(data.page-1)}>Previous</a>}
          {data.has_more&&<a className="outline" href={page(data.page+1)}>Next page</a>}</footer>
      </section>}
      {section==='faults' && <section className="panel fleet-panel">
        <div className="panelHeading"><h2>Open faults</h2><span className="count">{data.faults.length}</span></div>
        {data.faults.map(fault=><article className="fleet-record" key={fault.id}>
          <h3>{fault.machine__resource__code} ? Fault #{fault.id}</h3>
          <p>{fault.detail}</p><small>{date(fault.created_at)} IST</small>
          {fault.job_id && <p>Interrupted visit #{fault.job_id}. Review the recovery queue with dispatch.</p>}
          {canService && <details><summary>Repair actions</summary>
            <p>Marking this fault repaired restores eligibility. Dispatch can then reassign released work.</p>
            <Action path={`/faults/${fault.id}/repair/`} action="Mark repaired" body={false}/>
          </details>}
        </article>)}
        {!data.faults.length && <p className="empty">No open faults.</p>}
      </section>}
      {section==='parts' && <section className="panel fleet-panel">
        <div className="panelHeading"><h2>Parts stock</h2><small>{parts.length} parts</small></div>
        <div className="fleet-toolbar">
          <label>Find part<input type="search" value={partQuery} onChange={e=>searchParts(e.target.value)}/></label>
          <label className="fleet-toggle"><input type="checkbox" checked={stock} onChange={e=>setStock(e.target.checked)}/> Reorder only</label>
        </div>
        <datalist id="fleet-services">{data.services.map(s=><option key={s.id} value={s.id}>{s.machine__resource__code}</option>)}</datalist>
        {parts.map(part=><details className="fleet-row" key={part.id}>
          <summary><strong>{part.sku} ? {part.label}</strong><span>{part.balance} on hand</span>
            <span>Minimum {part.minimum}</span>{part.balance<part.minimum&&<span className="fleet-status down">Reorder</span>}</summary>
          <div className="fleet-details">
            {canService ? <Action path={`/parts/${part.id}/move/`} action="Record movement">
              <label>Quantity (+ receive, ? issue)<input name="delta" type="number" required step="1"/></label>
              <label>Reason<input name="reason" maxLength={255} required/></label>
              <label>Service reference (optional)<input name="service" type="number" min="1" step="1" list="fleet-services"/></label>
            </Action> : <p>Stock is managed by mechanics and owners.</p>}
          </div>
        </details>)}
        {!parts.length&&<p className="empty">No parts match these filters.</p>}
      </section>}
      {section==='history' && <div className="fleet-history">
        <section className="panel"><div className="panelHeading"><h2>Recent service</h2></div>
          {data.services.map(s=><article key={s.id} className="fleet-record"><strong>#{s.id} ? {s.machine__resource__code}</strong>
            <p>{hours(s.reading)} h ? {inr(s.cost)}</p><small>{date(s.created_at)} IST</small></article>)}
          {!data.services.length&&<p className="empty">No recorded service.</p>}
        </section>
        <section className="panel"><div className="panelHeading"><h2>Recent stock movements</h2></div>
          {data.movements.map(m=><article key={m.id} className="fleet-record"><strong>{m.part__sku} ? {m.delta>0?'+':''}{m.delta}</strong>
            <p>{m.reason}{m.service_id&&` ? Service #${m.service_id}`}</p><small>{date(m.created_at)} IST</small></article>)}
          {!data.movements.length&&<p className="empty">No stock movements.</p>}
        </section>
      </div>}
    </main>
    </div>
  </div>
}
