import {clock,context,day,shortDate,type Intake,type Assignment,type Schedule,type Resource} from './data'
import {Command} from './Intake'

const bundles:Record<string,string[]>={
  drill:['tractor','drill','operator'],rotavator:['tractor','rotavator','operator'],
  combine:['combine','operator'],reaper:['reaper','operator'],tool:['tool']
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

export function Booking({row,items,move}:{row:Intake,items:Resource[],move?:Assignment}){
  const plan=move??context.labels[row.id]
  if(!plan)return <p>Refresh to load the latest booking details.</p>
  const url='/requests/'+row.id
  return <section className="booking">
    <small>{plan.duration} min work · {plan.travel} min inbound · Finish by {shortDate(row.latest!)} {clock(row.latest!)} IST</small>
    <Command path={url+'/reserve/'} action={move?'Save move':'Reserve'} values={{version:row.version}}>
      <label>Work starts (IST)<input type="datetime-local" name="start" required min={local(row.desired!)}
        max={local(row.latest!)} defaultValue={local(move?.start??row.desired!)}/></label>
      {bundles[row.service!].map(kind=><label key={kind}>{kind[0].toUpperCase()+kind.slice(1)}
        <select name="resource" required defaultValue={move?.codes[kind]??''}>
          <option value="">Choose {kind}</option>
          {items.filter(u=>u.kind===kind && (!plan.tool_type||u.code.startsWith(plan.tool_type))).map(u=>
            <option key={u.id} value={u.id} disabled={u.status==='inactive'}>{u.code} · {u.status==='available'?'Free':'Check times'}</option>)}
        </select></label>)}
    </Command>
    <details><summary>Cancel request</summary>
      <Command path={url+'/cancel/'} action="Confirm cancellation" values={{version:row.version}}>
        <label>Reason<input required name="reason" maxLength={255}/></label>
      </Command>
    </details>
  </section>
}

export function Reservations({items}:{items:Resource[]}){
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
      <Booking row={r} move={r} items={items}/>
    </details>)}
  </section>
}
