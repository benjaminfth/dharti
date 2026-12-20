import {Booking, GroupAndWeather} from './Booking'
import {Capture,Command,Complete} from './Intake'
import {Fragment,useCallback,useEffect,useMemo,useRef,useState} from 'react'
import {ChevronDown, ChevronRight, ChevronLeft, MoreVertical, Search, Phone, Plus, Minus, ArrowLeft, ArrowRight, X,
  Wheat, Tractor, Sprout, Wrench, Users, Scissors, Combine, type LucideIcon} from 'lucide-react'
import {clock, context, day, shortDate, when, useRead, type Assignment, type DispatchItem, type Intake, type Schedule} from './data'

export const icons:Record<string,LucideIcon> = {
  tractor:Tractor, rotavator:Sprout, tool:Wrench, operator:Users, combine:Combine,
  reaper:Scissors, drill:Wheat
}
export const label:Record<string,string> = {
  tractor:'Tractor', rotavator:'Rotavator', drill:'Seed drill', tool:'Tool',
  operator:'Operator', combine:'Combine', reaper:'Reaper'
}
const stateLabel:Record<string,string> = {
  queued:'Queued', reserved:'Reserved', running:'Running', out:'Tool out', done:'Done', held:'Held'
}
const isDispatched = (state:string) => ['reserved','running','out'].includes(state)

function serviceMeta(code:string, types:Schedule['equipment_types']){
  const found = types.find(t=>t.code===code)
  const behavior = found?.behavior ?? code
  return {name: found?.name ?? label[code] ?? code, behavior, Icon: icons[behavior] ?? Tractor}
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

interface FarmerGroup {
  key: string
  farmerId: number | null
  name: string
  village: string
  phone: string
  dayRequests: DispatchItem[]
  allRequests: DispatchItem[]
}

function toDispatchItem(row: Intake): DispatchItem {
  const meta = context.labels[row.id]
  return {
    ...row,
    name: meta?.name ?? 'Request #' + row.id,
    village: meta?.village ?? '',
    plot_label: meta?.plot ?? null,
    duration: meta?.duration ?? 120,
    travel: meta?.travel ?? 30,
    tool_type: meta?.tool_type ?? null,
    arrival: meta?.arrival ?? row.desired ?? '',
    rank: meta?.rank ?? null,
    followup: meta?.followup ?? null,
    deal: context.deal_by_request[row.id] ?? null,
    day: row.desired ? when(row.desired, {year:'numeric', month:'2-digit', day:'2-digit'}).split('/').reverse().join('-') : day,
  }
}

function toAssignment(item: DispatchItem): Assignment {
  return {
    ...item,
    earlier: item.earlier ?? [],
    codes: item.codes ?? {},
    start: item.start ?? item.desired!,
  }
}

function groupByFarmer(items: DispatchItem[]): FarmerGroup[] {
  const groups: FarmerGroup[] = []
  const byKey = new Map<string, FarmerGroup>()
  for (const item of items) {
    const key = item.farmer != null ? 'f:' + item.farmer : 'r:' + item.id
    let group = byKey.get(key)
    if (!group) {
      const farmerHistory = item.farmer != null ? context.farmer_requests[String(item.farmer)] : undefined
      group = {
        key,
        farmerId: item.farmer,
        name: item.name,
        village: item.village,
        phone: item.phone,
        dayRequests: [],
        allRequests: farmerHistory?.length ? farmerHistory : [],
      }
      byKey.set(key, group)
      groups.push(group)
    }
    group.dayRequests.push(item)
  }
  for (const group of groups) {
    if (!group.allRequests.length) group.allRequests = group.dayRequests
  }
  return groups
}

function RemoteDaySchedule({targetDay,children}:{
  targetDay:string,children:(schedule:Schedule)=>React.ReactNode
}){
  const {data,error,retry} = useRead<Schedule>('/api/board/?day='+targetDay)
  if(!data) return <Feedback error={error} retry={retry}/>
  return <>{children(data)}</>
}

function RequestDaySchedule({targetDay,fallback,children}:{
  targetDay:string|null|undefined,fallback:Schedule,children:(schedule:Schedule)=>React.ReactNode
}){
  if(!targetDay || targetDay === day) return <>{children(fallback)}</>
  return <RemoteDaySchedule targetDay={targetDay}>{children}</RemoteDaySchedule>
}

interface FarmerDirectory {
  farmers:{id:number,name:string,phone:string,village:number}[]
  plots:{id:number,farmer:number,label:string,acres:string,village:number}[]
}

function AddEquipmentPanel({group,data,close}:{group:FarmerGroup,data:Schedule,close:()=>void}){
  const serviceOptions = data.equipment_types.filter(t=>t.active && t.bookable)
  const [service,setService] = useState(serviceOptions[0]?.code ?? 'rotavator')
  const [plot,setPlot] = useState(0)
  const {data:dir,error,retry} = useRead<FarmerDirectory>('/api/desk/?q='+encodeURIComponent(group.phone))
  if(!dir) return <div className="addEquipmentBox"><Feedback error={error} retry={retry}/></div>
  const plots = dir.plots.filter(p=>p.farmer===group.farmerId)
  const farmerRec = dir.farmers.find(f=>f.id===group.farmerId)
  const activePlot = plot || plots[0]?.id || 0
  const behavior = serviceOptions.find(s=>s.code===service)?.behavior ?? service
  const villageId = service==='tool' ? farmerRec?.village : plots.find(p=>p.id===activePlot)?.village
  const villageName = (id:number) => context.villages.find(v=>v.id===id)?.name ?? ''
  return <div className="addEquipmentBox">
    <div className="addEquipmentHead">
      <strong>Add equipment for {group.name}</strong>
      <button type="button" className="outline" onClick={close}>Close</button>
    </div>
    <Command path="/farmer-requests/" values={{farmer:group.farmerId!}} action="Add to dispatch">
      <label>Service<select name="service" value={service} onChange={e=>setService(e.target.value)}>
        {serviceOptions.map(opt=><option key={opt.code} value={opt.code}>{opt.name}</option>)}
      </select></label>
      {service==='tool' ? <label>Tool<select name="tool_type"><option value="SPR">Sprayer</option><option value="PMP">Pump</option></select></label> : <>
        <label>Field<select name="plot" required value={activePlot||''} onChange={e=>setPlot(+e.target.value)}>
          <option value="">Choose field</option>
          {plots.map(p=><option key={p.id} value={p.id}>{p.label} · {villageName(p.village)} · {Number(p.acres)} ac</option>)}
        </select></label>
        <label>Crop<input name="crop" required maxLength={255} defaultValue={group.allRequests.find(r=>r.crop)?.crop ?? ''}/></label>
      </>}
      <label key={service+':'+activePlot}>Group deal (optional)<select name="deal" defaultValue="">
        <option value="">No group deal</option>
        {context.deals.filter(d=>d.service===service && d.village_id===villageId)
          .map(d=><option key={d.id} value={d.id}>{d.name} · ₹{d.rate}</option>)}
      </select></label>
      {behavior==='reaper' && <label>Agreed ₹ per acre<input name="rate" required placeholder="0.00" pattern="[0-9]+[.][0-9]{2}"/></label>}
      <label>Earliest start (IST)<input required type="datetime-local" name="desired" defaultValue={day+'T06:00'}/></label>
      <label>Latest finish (IST)<input required type="datetime-local" name="latest" defaultValue={day+'T18:00'}/></label>
      <label>Duration (min)<input required name="duration" type="number" min="1" defaultValue="120"/></label>
      <label key={service}>Travel (min)<input required name="travel" type="number" min={behavior==='tool'?0:30}
        readOnly={behavior==='tool'} defaultValue={behavior==='tool'?0:30}/></label>
    </Command>
  </div>
}

function RequestFormPanel({item,data}:{item:DispatchItem,data:Schedule}){
  const isSlotBased = isDispatched(item.state)
  const startIso = isSlotBased && item.start ? item.start : item.desired!
  const targetDay = isSlotBased ? (item.slot_day ?? item.day) : item.day
  const otherDay = targetDay && targetDay !== day

  return <>
    <div className="farmerFormMeta">
      {item.plot_label && <span>Plot · {item.plot_label}</span>}
      {item.crop && <span>Crop · {item.crop}</span>}
      <span>Source · {item.channel}</span>
      {item.resources?.length ? <span>Assigned · <strong>{item.resources.join(', ')}</strong></span> : null}
      {item.rank && <small>Service rank {item.rank} · Received {shortDate(item.arrival)} {clock(item.arrival)} IST</small>}
      {otherDay && <a className="openDayLink" href={'/board/?day='+targetDay}>Open {shortDate(startIso)} board →</a>}
    </div>

    <div className="farmerFormBody">
      {item.state==='queued' && <RequestDaySchedule targetDay={targetDay} fallback={data}>
        {schedule=><Booking key={item.id} row={item} data={schedule}
          plan={{duration:item.duration,travel:item.travel,tool_type:item.tool_type,followup:item.followup}}/>}
      </RequestDaySchedule>}

      {item.state==='reserved' && <>
        {!!item.earlier?.length && <details className="earlierCheck">
          <summary>Earlier requests at this time · current check ({item.earlier.length})</summary>
          {item.earlier.map(reason=><small key={reason}>{reason}</small>)}
        </details>}
        <RequestDaySchedule targetDay={targetDay} fallback={data}>
          {schedule=><Booking key={item.id} row={item} move={toAssignment(item)} data={schedule}/>}
        </RequestDaySchedule>
      </>}

      {item.state==='held' && <section className="booking">
        <p>This request is currently on weather hold.</p>
        <Command path={'/requests/'+item.id+'/hold/'} action="Return to queue" values={{version:item.version,hold:false}}>
          <label>Reason<input required name="reason" maxLength={255}/></label>
        </Command>
        <details><summary>Cancel request</summary>
          <Command path={'/requests/'+item.id+'/cancel/'} action="Confirm cancellation" values={{version:item.version}}>
            <label>Reason<input required name="reason" maxLength={255}/></label>
          </Command>
        </details>
      </section>}

      {(item.state==='running' || item.state==='out' || item.state==='done') && <section className="booking">
        <p>{item.state==='done' ? 'Completed work.' : item.state==='out' ? 'Tool currently checked out.' : 'Work is currently running in the field.'}</p>
        <small>{item.duration} min work · {item.travel} min inbound{item.resources?.length ? ` · Resources: ${item.resources.join(', ')}` : ''}</small>
      </section>}
    </div>
  </>
}

function FarmerRow({group,types,open,openRequest}:{
  group:FarmerGroup,types:Schedule['equipment_types'],open:()=>void,openRequest:(id:number)=>void
}){
  const [expanded,setExpanded] = useState(false)
  const items = context.is_past ? group.dayRequests : group.allRequests
  const primary = group.dayRequests[0]
  const followups = items.map(r=>r.followup).filter(Boolean)
  const services = Array.from(new Set(items.map(r=>r.service!).filter(Boolean)))
  const queuedCount = items.filter(r=>r.state==='queued').length
  const dispatchedCount = items.filter(r=>isDispatched(r.state)).length
  const heldCount = items.filter(r=>r.state==='held').length
  const assignedCodes = Array.from(new Set(items.flatMap(r=>r.resources ?? [])))
  const timeItem = group.dayRequests[0]
  const startIso = isDispatched(timeItem.state) && timeItem.start ? timeItem.start : timeItem.desired!
  const endIso = isDispatched(timeItem.state) && timeItem.end ? timeItem.end : timeItem.latest!
  const nextDay = when(endIso,{dateStyle:'short'}) !== when(day,{dateStyle:'short'})
  const isMulti = items.length > 1
  return <Fragment>
    <tr className="dispatchRow" onClick={open}>
      <td className="ref dispatchIdCell">
        {isMulti && <button type="button" className="expandBtn" aria-expanded={expanded}
          aria-label={expanded ? `Collapse booking #${primary.id}` : `Expand booking #${primary.id}`}
          onClick={e=>{e.stopPropagation(); setExpanded(v=>!v)}}>
          {expanded ? <ChevronDown size={15}/> : <ChevronRight size={15}/>}
        </button>}
        <span className="mono">#{primary.id}</span>
      </td>
      <td>
        <button type="button" id={'booking-'+primary.id} className="name"
          onClick={e=>{e.stopPropagation(); open()}}>{group.name}</button>
        {followups.length>0 && <small className="followup">{followups[0]!.status}{followups.length>1 ? ` (+${followups.length-1})` : ''}</small>}
      </td>
      <td>{group.village || '—'}</td>
      <td>
        <div className="serviceList">{services.map(service=>{
          const {name:serviceName, behavior, Icon} = serviceMeta(service, types)
          return <span key={service} className={'service '+behavior}><Icon size={15}/>{serviceName}</span>
        })}</div>
      </td>
      <td className="mono">
        {shortDate(startIso)} · {clock(startIso)} – {clock(endIso)}
        {nextDay && <small>Ends {shortDate(endIso)}</small>}
      </td>
      <td className="mono">
        {assignedCodes.length ? assignedCodes.join(', ') : <span className="muted">Unassigned</span>}
      </td>
      <td>
        <div className="rowBadges">
          {queuedCount>0 && <span className="statePill queued">{queuedCount>1?`${queuedCount} queued`:'Queued'}</span>}
          {dispatchedCount>0 && <span className="statePill reserved">{dispatchedCount>1?`${dispatchedCount} assigned`:(stateLabel[items.find(r=>isDispatched(r.state))!.state] ?? 'Assigned')}</span>}
          {heldCount>0 && <span className="statePill held">{heldCount>1?`${heldCount} held`:'Held'}</span>}
          {queuedCount===0 && dispatchedCount===0 && heldCount===0 && <span className={'statePill '+primary.state}>{stateLabel[primary.state] ?? primary.state}</span>}
        </div>
      </td>
      <td className="dispatchActionCell" onClick={e=>e.stopPropagation()}>
        <details className="rowMenu">
          <summary aria-label={`Actions for ${group.name}`}><MoreVertical size={16}/></summary>
          <div className="rowMenuList">
            <button type="button" onClick={e=>{e.currentTarget.closest('details')?.removeAttribute('open'); open()}}>Open &amp; schedule</button>
            {isMulti && <button type="button" onClick={e=>{e.currentTarget.closest('details')?.removeAttribute('open'); setExpanded(v=>!v)}}>{expanded?'Collapse items':'Show all items'}</button>}
            <a href={'tel:'+group.phone}>Call {group.phone}</a>
          </div>
        </details>
      </td>
    </tr>
    {isMulti && expanded && <tr className="dispatchSubRow">
      <td colSpan={8}>
        <div className="subItemsWrap">
          <table className="subItemsTable">
            <thead><tr><th>Request</th><th>Equipment</th><th>Scheduled window</th><th>Assigned resources</th><th>Status</th><th className="col-actions">Action</th></tr></thead>
            <tbody>{items.map(r=>{
              const {name:serviceName, behavior, Icon} = serviceMeta(r.service!, types)
              const rStart = isDispatched(r.state) && r.start ? r.start : r.desired!
              const rEnd = isDispatched(r.state) && r.end ? r.end : r.latest!
              return <tr key={r.id}>
                <td className="mono">#{r.id}</td>
                <td><span className={'service '+behavior}><Icon size={14}/>{serviceName}</span></td>
                <td className="mono">{shortDate(rStart)} · {clock(rStart)} – {clock(rEnd)}</td>
                <td className="mono">{r.resources?.length ? r.resources.join(', ') : <span className="muted">Unassigned</span>}</td>
                <td><span className={'statePill '+r.state}>{stateLabel[r.state] ?? r.state}</span></td>
                <td className="col-actions"><button type="button" className="erp-action-link" onClick={()=>openRequest(r.id)}>Manage</button></td>
              </tr>
            })}</tbody>
          </table>
        </div>
      </td>
    </tr>}
  </Fragment>
}

function FarmerFormView({group,data,activeId,selectRequest,back}:{
  group:FarmerGroup,data:Schedule,activeId:number,selectRequest:(id:number)=>void,back:()=>void
}){
  const requests = group.allRequests
  const active = requests.find(r=>r.id===activeId) ?? group.dayRequests[0] ?? requests[0]
  const [adding,setAdding] = useState(false)
  const [removing,setRemoving] = useState<DispatchItem|null>(null)
  const backRef = useRef<HTMLButtonElement>(null)

  useEffect(()=>{
    backRef.current?.focus()
  },[group.key])

  useEffect(()=>{
    function onKey(e:KeyboardEvent){
      if(e.key==='Escape') back()
    }
    window.addEventListener('keydown',onKey)
    return ()=>window.removeEventListener('keydown',onKey)
  },[back])

  const canModify = !context.is_past && group.farmerId != null

  return <section className="panel queue farmerForm" aria-label={`Booking form for ${group.name}`}>
    <div className="farmerFormHeader">
      <button ref={backRef} type="button" className="outline backBtn" onClick={back}>
        <ArrowLeft size={16}/>Back to queue
      </button>
      <div className="farmerIdentity">
        <h2>{group.name} <span className="count">{requests.length} {requests.length===1?'request':'requests'}</span></h2>
        <div className="farmerContacts">
          {group.village && <span>{group.village}</span>}
          <a href={'tel:'+group.phone}><Phone size={15}/>{group.phone}</a>
        </div>
      </div>
      {canModify && <button type="button" className="outline addEquipmentBtn" aria-expanded={adding}
        onClick={()=>{setAdding(a=>!a); setRemoving(null)}}>
        <Plus size={16}/>{adding?'Close add':'Add equipment'}
      </button>}
    </div>

    {adding && canModify && <AddEquipmentPanel group={group} data={data} close={()=>setAdding(false)}/>}

    <div className="requestTabs" role="tablist" aria-label="Farmer requests">
      {requests.map(r=>{
        const {name:serviceName, behavior, Icon:SvcIcon} = serviceMeta(r.service!, data.equipment_types)
        const selected = r.id===active.id
        const startIso = isDispatched(r.state) && r.start ? r.start : r.desired!
        const endIso = isDispatched(r.state) && r.end ? r.end : r.latest!
        const canRemove = !context.is_past && requests.length > 1 && ['queued','reserved','held'].includes(r.state)
        return <div className={selected?'requestTabWrap active':'requestTabWrap'} key={r.id}>
          <button type="button" role="tab" aria-selected={selected}
            className={selected?'requestTab active':'requestTab'} onClick={()=>{selectRequest(r.id); setRemoving(null)}}>
            <span className="ref">#{r.id}</span>
            <span className={'statePill '+r.state}>{stateLabel[r.state] ?? r.state}</span>
            <span className={'service '+behavior}><SvcIcon size={15}/>{serviceName}</span>
            <span className="tabTime">{shortDate(startIso)} · {clock(startIso)} – {clock(endIso)}</span>
            {r.followup && <small className="followup">{r.followup.status}</small>}
          </button>
          {canRemove && <button type="button" className="removeTabBtn" aria-label={`Remove request #${r.id}`}
            title={`Remove #${r.id}`} onClick={()=>setRemoving(r)}>
            <Minus size={14}/>
          </button>}
        </div>
      })}
    </div>

    {removing && <div className="removeConfirm" role="region" aria-label={`Confirm removing #${removing.id}`}>
      <div className="addEquipmentHead">
        <strong>Remove #{removing.id} ({serviceMeta(removing.service!, data.equipment_types).name})?</strong>
        <button type="button" className="outline" onClick={()=>setRemoving(null)}>Keep</button>
      </div>
      <Command path={'/requests/'+removing.id+'/cancel/'} values={{version:removing.version}} action="Confirm remove">
        <label>Reason<input required name="reason" maxLength={255} defaultValue="Removed by dispatcher"/></label>
      </Command>
    </div>}

    <RequestFormPanel key={active.id} item={active} data={data}/>
  </section>
}

export function Queue({data}:{data:Schedule}){
  const [term,search] = useState('')
  const [deal,chooseDeal] = useState(0)
  const [kind,filter] = useState('')
  const [statusFilter,setStatusFilter] = useState<'all'|'queued'|'dispatched'|'done'>('all')
  const [sortBy,setSortBy] = useState<'fifo'|'newest'|'name'>('fifo')
  const [showGroupPanel,setShowGroupPanel] = useState(false)
  const [page,go] = useState(1)
  const [selected,selectFarmer] = useState<{key:string,requestId:number}|null>(null)
  const returnFocusId = useRef<number|null>(null)

  const dayItems = useMemo(()=>{
    if(context.is_past) return context.dispatched
    const byId = new Map<number,DispatchItem>()
    for(const q of data.queue) byId.set(q.id, toDispatchItem(q))
    for(const d of context.dispatched) byId.set(d.id, d)
    return Array.from(byId.values()).sort((a,b)=>a.arrival.localeCompare(b.arrival) || a.id-b.id)
  },[data.queue])

  useEffect(()=>{
    function openFollowup(){
      const id=Number(location.hash.match(/^#followup-(\d+)$/)?.[1])
      if(!context.attention.some(r=>r.id===id && r.day===day))return
      const allGroups = groupByFarmer(dayItems)
      const index=allGroups.findIndex(g=>g.allRequests.some(r=>r.id===id) || g.dayRequests.some(r=>r.id===id))
      if(index<0)return
      search('');filter('');chooseDeal(0);setStatusFilter('all');go(Math.floor(index/8)+1)
      returnFocusId.current = allGroups[index].dayRequests[0].id
      selectFarmer({key:allGroups[index].key, requestId:id})
    }
    openFollowup()
    window.addEventListener('hashchange',openFollowup)
    return ()=>window.removeEventListener('hashchange',openFollowup)
  },[dayItems])

  const matching = dayItems.filter(item=>{
    if(!context.is_past){
      if(statusFilter==='all' && item.state==='done') return false
      if(statusFilter==='queued' && item.state!=='queued') return false
      if(statusFilter==='dispatched' && !isDispatched(item.state)) return false
      if(statusFilter==='done' && item.state!=='done') return false
    }
    if(deal && item.deal!==deal && context.deal_by_request[item.id]!==deal) return false
    if(kind && item.service!==kind) return false
    const q = term.toLowerCase().trim()
    if(!q) return true
    const extraIds = item.farmer!=null ? (context.farmer_requests[String(item.farmer)] ?? []).map(r=>'#'+r.id) : []
    return [item.name,item.village,'#'+item.id,item.phone,...extraIds].some(s=>s?.toLowerCase().includes(q))
  })
  const groups = useMemo(()=>{
    const list = groupByFarmer(matching)
    if(sortBy==='newest') return [...list].sort((a,b)=>b.dayRequests[0].id - a.dayRequests[0].id)
    if(sortBy==='name') return [...list].sort((a,b)=>a.name.localeCompare(b.name))
    return list
  },[matching,sortBy])
  const totalPages = Math.max(1, Math.ceil(groups.length/8))
  const currentPage = Math.min(page, totalPages)
  const start=(currentPage-1)*8
  function reset(){go(1); selectFarmer(null)}

  const closeForm = useCallback(()=>{
    const focusId = returnFocusId.current
    selectFarmer(null)
    requestAnimationFrame(()=>{
      if(focusId) document.getElementById('booking-'+focusId)?.focus()
    })
  },[])

  const activeGroup = selected ? groups.find(g=>g.key===selected.key) : undefined
  if(activeGroup && selected){
    return <FarmerFormView group={activeGroup} data={data} activeId={selected.requestId}
      selectRequest={id=>selectFarmer({key:activeGroup.key, requestId:id})} back={closeForm}/>
  }

  const serviceChoices = data.equipment_types.filter(t=>t.active && t.bookable)
  return <section className="panel queue dispatchQueueCard">
    {context.overruns.map(id=><p role="alert" className="overrunBanner" key={id}>Request #{id} is past its slot. Check the active work before handoff.</p>)}
    <div className="dispatchHeading">
      <div className="dispatchTitleGroup">
        <h2>{context.is_past ? 'Assigned dispatches' : 'Dispatch queue'}</h2>
        <span className="count">{groups.length}</span>
        <span className="muted">{context.is_past ? 'Previous date · Assigned only' : 'Queued & dispatched'}</span>
      </div>
      {!context.is_past && <button type="button" className={showGroupPanel?'outline activeToggle erp-btn-sm':'outline erp-btn-sm'}
        aria-expanded={showGroupPanel} onClick={()=>setShowGroupPanel(v=>!v)}>
        Group rates &amp; holds{context.held.length>0 ? ` (${context.held.length})` : ''}
      </button>}
    </div>
    {!context.is_past && showGroupPanel && <GroupAndWeather data={data} close={()=>setShowGroupPanel(false)}/>}
    <div className="dispatchToolbar">
      <SearchField value={term} set={v=>{search(v);reset()}} placeholder="Search farmer, village or ID"/>
      {!context.is_past && <label className="select"><select aria-label="Filter by status" value={statusFilter}
        onChange={e=>{setStatusFilter(e.target.value as 'all'|'queued'|'dispatched'|'done');reset()}}>
        <option value="all">Active</option>
        <option value="queued">Queued only</option>
        <option value="dispatched">Dispatched only</option>
        <option value="done">Completed</option>
      </select><ChevronDown size={15}/></label>}
      <label className="select"><select aria-label="Filter by equipment" value={kind} onChange={e=>{filter(e.target.value);reset()}}>
        <option value="">All equipment</option>
        {(serviceChoices.length ? serviceChoices.map(t=><option key={t.code} value={t.code}>{t.name}</option>)
          : Object.entries(label).filter(([k])=>!['tractor','operator'].includes(k)).map(([k,v])=><option key={k} value={k}>{v}</option>))}
      </select><ChevronDown size={15}/></label>
      {!context.is_past && <label className="select"><select aria-label="Filter by group deal" value={deal} onChange={e=>{chooseDeal(+e.target.value);reset()}}>
        <option value={0}>All group deals</option>
        {context.deals.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}
      </select><ChevronDown size={15}/></label>}
      <label className="select"><select aria-label="Sort dispatch queue" value={sortBy} onChange={e=>{setSortBy(e.target.value as 'fifo'|'newest'|'name');reset()}}>
        <option value="fifo">Oldest first (FIFO)</option>
        <option value="newest">Newest first</option>
        <option value="name">Farmer A–Z</option>
      </select><ChevronDown size={15}/></label>
    </div>
    {groups.length ? <>
      <div className="dispatchTableWrap">
        <table className="dispatchTable">
          <thead>
            <tr>
              <th>ID</th>
              <th>Farmer</th>
              <th>Village</th>
              <th>Requested equipment</th>
              <th>Scheduled</th>
              <th>Assigned resources</th>
              <th>Status</th>
              <th className="col-actions">Actions</th>
            </tr>
          </thead>
          <tbody>{groups.slice(start,start+8).map(group=><FarmerRow key={group.key} group={group} types={data.equipment_types}
            open={()=>{
              returnFocusId.current = group.dayRequests[0].id
              selectFarmer({key:group.key, requestId:group.dayRequests[0].id})
            }}
            openRequest={id=>{
              returnFocusId.current = group.dayRequests[0].id
              selectFarmer({key:group.key, requestId:id})
            }}/>)}</tbody>
        </table>
      </div>
      <footer><span>{start+1}–{Math.min(start+8,groups.length)} of {groups.length}{matching.length>groups.length ? ` (${matching.length} requests on day)` : ''}</span>
        <Pager page={currentPage} go={p=>{go(p);selectFarmer(null)}} more={start+8<groups.length}/></footer>
    </>:<div className="empty">{dayItems.length ?
      <>No entries match your search.<button className="outline" onClick={()=>{search('');filter('');chooseDeal(0);setStatusFilter('all');reset()}}>Clear filters</button></> :
      (context.is_past ? 'No assigned dispatches on this date.' : 'No queued or dispatched requests on this day.')}</div>}
  </section>
}

interface Inbox {items:Intake[], farmers:{id:number,name:string}[], page:number, has_more:boolean}

export function Requests({leads}:{leads:boolean}){
  const [page,go]=useState(1)
  const [term,search]=useState('')
  const [tab,setTab]=useState<'active'|'done'|'cancelled'|'all'>('active')
  const query = new URLSearchParams({page:String(page),sort:'-id'})
  if(leads) query.set('state','lead')
  else if(tab!=='all') query.set('state',tab)
  if(term.trim()) query.set('q',term.trim())
  const {data,error,retry}=useRead<Inbox>('/api/desk/?'+query)
  const tabs:{key:'active'|'done'|'cancelled'|'all',label:string}[] = [
    {key:'active',label:'Active / Pending'},
    {key:'done',label:'Completed'},
    {key:'cancelled',label:'Cancelled'},
    {key:'all',label:'All'},
  ]
  return <section className="panel">
    <div className="panelHeading"><h2>{leads?'Open leads':'Requests'}</h2>
      <SearchField value={term} set={v=>{search(v);go(1)}} placeholder="Search name or phone"/></div>
    {!leads && <div className="statusTabs" role="tablist" aria-label="Filter requests by status">
      {tabs.map(t=><button key={t.key} type="button" role="tab" aria-selected={tab===t.key}
        className={tab===t.key?'statusTab active':'statusTab'} onClick={()=>{setTab(t.key);go(1)}}>{t.label}</button>)}
    </div>}
    {leads && <Capture/>}
    {!data ? <Feedback error={error} retry={retry}/> : <>
      {data.items.length===0 && <p className="empty">{term?'No matches. Try a different name or phone.':tab==='done'?'No completed requests yet.':tab==='cancelled'?'No cancelled requests.':'There are no active requests here.'}</p>}
      {data.items.map(r=><div key={r.id} className="contact">
        <span className="ref">#{r.id}</span>
        <div><strong>{data.farmers.find(f=>f.id===r.farmer)?.name ?? 'New contact'}</strong>
          <small>{r.channel} · <span className={'statePill '+r.state}>{stateLabel[r.state] ?? r.state}</span></small></div>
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
