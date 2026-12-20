import {useRef} from 'react'
import {clock,context,day,shortDate,type Intake,type Assignment,type Schedule,type Resource,type Plan,type Followup} from './data'
import {Command} from './Intake'

function ResourceChoices({kind,data,toolType,serviceCode,selected}:{
  kind:string,data:Schedule,toolType:string|null,serviceCode?:string,selected?:number
}){
  const customType=serviceCode?data.equipment_types.find(t=>t.code===serviceCode && t.code!==t.behavior && t.behavior===kind):undefined
  const items=data.items.filter(unit=>unit.kind===kind && (!toolType||unit.code.startsWith(toolType)) && (!customType||unit.equipment_type===customType.code))
  const operator=kind==='operator'
  const label=operator?'Operator':data.equipment_types.find(type=>type.code===kind)?.name ?? kind
  const options=(units:Resource[])=>units.map(unit=>
    <option key={unit.id} value={unit.id} disabled={unit.status==='inactive'}>
      {unit.code} · {unit.status==='available'?'Free':'Check times'}
    </option>)
  return <label>{label}
    <select name="resource" required defaultValue={selected??''}>
      <option value="">Choose {label}</option>
      {operator ? options(items) : data.equipment_types.filter(type=>type.active).map(type=>{
        const units=items.filter(unit=>unit.equipment_type===type.code)
        return units.length>0 && <optgroup key={type.code} label={type.name}>{options(units)}</optgroup>
      })}
    </select>
  </label>
}
function local(value:string){
  return new Date(Date.parse(value)+330*60000).toISOString().slice(0,16)
}

export function FreeTimes({data,unit}:{data:Schedule,unit:Resource}){
  if(unit.status==='inactive')return <small>Check active work or readiness</small>
  let cursor=Date.parse(day+'T00:00:00+05:30')
  const end=cursor+86400000
  const ranges:string[]=[]
  function add(until:number){
    if(until>cursor)ranges.push(clock(new Date(cursor).toISOString())+' – '+
      (until===end?'24:00':clock(new Date(until).toISOString())))
  }
  for(const slot of data.slots.filter(s=>s.resource===unit.id)){
    add(Date.parse(slot.start))
    cursor=Math.max(cursor,Date.parse(slot.end))
  }
  add(end)
  return <small>{ranges.length?'Free '+ranges.join(', '):'No free time'}</small>
}

export function Booking({row,data,move,plan:customPlan}:{
  row:Intake,data:Schedule,move?:Assignment,plan?:Plan & {followup?:Followup|null}
}){
  const selectedDay=useRef(day)
  const plan=move??customPlan??context.labels[row.id]
  if(!plan)return <p>Refresh to load the latest booking details.</p>
  const url='/requests/'+row.id
  const followup=move?null:(customPlan?.followup??context.labels[row.id]?.followup)
  return <section className="booking">
    <small>{plan.duration} min work · {plan.travel} min inbound · Finish by {shortDate(row.latest!)} {clock(row.latest!)} IST</small>
    {followup?.parent && <p>Reaper for combine #{followup.parent} · {followup.status}</p>}
    {followup?.status==='Needs reassignment' &&
      <p>Confirm the restart with the farmer. Review any partial work before assigning the full job again.</p>}
    {followup?.status==='Awaiting rate' ?
      <Command path={url+'/queue/'} action="Confirm reaper rate"
        values={{version:row.version,service:'reaper',farmer:row.farmer!,plot:row.plot!,crop:row.crop!}}
        done={()=>{
          // Same-day edits can keep the current fragment. Reload the server snapshot too.
          history.replaceState(null,'','/board/?day='+selectedDay.current+'#followup-'+row.id)
          location.reload()
        }}>
        <label>Agreed ₹ per acre<input name="rate" required inputMode="decimal" pattern="[0-9]+[.][0-9]{2}" placeholder="0.00"/></label>
        <label>Earliest start (IST)<input type="datetime-local" name="desired" required defaultValue={local(row.desired!)}
          onChange={e=>selectedDay.current=e.target.value.slice(0,10)}/></label>
        <label>Latest finish (IST)<input type="datetime-local" name="latest" required defaultValue={local(row.latest!)}/></label>
        <label>Duration (min)<input name="duration" type="number" min="1" required defaultValue={plan.duration}/></label>
        <label>Travel (min)<input name="travel" type="number" min="30" required defaultValue={plan.travel}/></label>
      </Command> :
    <Command path={url+'/reserve/'} action={move?'Save move':'Reserve'} values={{version:row.version}}>
      <label>Work starts (IST)<input type="datetime-local" name="start" required min={local(row.desired!)}
        max={local(row.latest!)} defaultValue={local(move?.start??row.desired!)}/></label>
      {(data.bundles[row.service!]??[]).map(kind=><ResourceChoices key={kind} kind={kind} data={data}
        toolType={plan.tool_type} serviceCode={row.service!} selected={move?.codes[kind]}/>)}
    </Command>}
    {followup?.status!=='Awaiting rate' && <details><summary>Put on weather hold</summary>
      <Command path={url+'/hold/'} action="Hold and release resources" values={{version:row.version,hold:true}}>
        <label>Reason<input required name="reason" maxLength={255}/></label>
      </Command>
    </details>}
    <details><summary>Cancel request</summary>
      <Command path={url+'/cancel/'} action="Confirm cancellation" values={{version:row.version}}>
        <label>Reason<input required name="reason" maxLength={255}/></label>
      </Command>
    </details>
  </section>
}

export function Followups(){
  if(!context.attention.length)return null
  return <section className="panel assignments">
    <details>
      <summary>Recovery and reaping · all days <span className="count">{context.attention.length}</span></summary>
      {context.attention.map(r=><a className="bottomLink" key={r.id} href={'/board/?day='+r.day+'#followup-'+r.id}>
        #{r.id} · {r.status} · {shortDate(r.day)}{r.parent && ' · Combine #'+r.parent}
      </a>)}
    </details>
  </section>
}

export function GroupAndWeather({data,close}:{data:Schedule,close?:()=>void}){
  return <div className="groupWeatherDrawer">
    <div className="groupWeatherHead">
      <strong>Group rates &amp; weather holds</strong>
      {close && <button type="button" className="outline erp-btn-sm" onClick={close}>Close</button>}
    </div>
    <Command path="/deals/" action="Create group deal">
      <label>Group name<input name="name" required maxLength={255}/></label>
      <label>Village<select name="village" required>{context.villages.map(v=>
        <option key={v.id} value={v.id}>{v.name}, {v.district}</option>)}</select></label>
      <label>Service<select name="service">{(data.equipment_types.filter(t=>t.active && t.bookable).length
        ? data.equipment_types.filter(t=>t.active && t.bookable).map(t=><option key={t.code} value={t.code}>{t.name}</option>)
        : Object.keys(data.bundles).map(s=><option key={s} value={s}>{s}</option>))}</select></label>
      <label>Agreed rate<input name="rate" required inputMode="decimal" pattern="[0-9]+[.][0-9]{2}"/></label>
    </Command>
    <div className="groupWeatherHolds">
      {context.held.length===0 && <small>No requests currently on weather hold.</small>}
      {context.held.map(r=><details key={r.id}>
        <summary>#{r.id} · {r.service} · {shortDate(r.desired)} · Held</summary>
        <Command path={'/requests/'+r.id+'/hold/'} action="Return to queue"
          values={{version:r.version,hold:false}}
          done={()=>{history.replaceState(null,'','/board/?day='+local(r.desired).slice(0,10)+'#board');location.reload()}}>
          <label>Reason<input required name="reason" maxLength={255}/></label>
        </Command>
      </details>)}
    </div>
  </div>
}

export function Reservations({data}:{data:Schedule}){
  if(!context.assignments.length&&!context.overruns.length)return null
  return <section className="panel assignments">
    {context.overruns.map(id=><p role="alert" key={id}>Request #{id} is past its slot. Check the active work before handoff.</p>)}
    <h2>Reservations <span className="count">{context.assignments.length}</span></h2>
    {context.assignments.map(r=><details key={r.id}>
      <summary>#{r.id} · {r.name} · {r.service} · {shortDate(r.start)} {clock(r.start)} · Move or cancel</summary>
      {!!r.earlier.length && <details>
        <summary>Earlier requests at this time · current check ({r.earlier.length})</summary>
        {r.earlier.map(reason=><small key={reason}>{reason}</small>)}
      </details>}
      <Booking row={r} move={r} data={data}/>
    </details>)}
  </section>
}
