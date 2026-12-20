import {useRef,useState,type ReactNode} from 'react'
import {context,day,useRead,type Intake} from './data'
import {jsonCommand,RequestError} from './api'

type Ack = {id:number,status:string,event:number}
type Values = Record<string,string|number|boolean>

const BOOL_FIELDS = new Set(['active', 'hold', 'bookable', 'requires_tractor', 'requires_operator'])

export function Command({path,action,children,values={},emptyFields=['phone','factor'],done=()=>location.reload()}:{
  path:string,action:string,children:ReactNode,values?:Values,emptyFields?:string[],done?:(id:number)=>void
}){
  const [error,setError]=useState('')
  const [saving,setSaving]=useState(false)
  const pending=useRef<ReturnType<typeof jsonCommand<Ack>>|null>(null)
  const busy=useRef(false)
  async function save(form:HTMLFormElement){
    if(busy.current)return
    const data={...values}
    for(const [key,value] of new FormData(form)){
      if(!value && !emptyFields.includes(key))continue
      if(['desired','latest','start','end'].includes(key))data[key]=value+':00+05:30'
      else if(['farmer','village','plot','duration','travel','id','deal','position'].includes(key))data[key]=Number(value)
      else if(BOOL_FIELDS.has(key))data[key]=value==='true'
      else data[key]=String(value)
    }
    const resources=new FormData(form).getAll('resource')
    const {resource,...payload}=data
    pending.current ??= jsonCommand<Ack>(path,resources.length?{...payload,resources:resources.map(Number)}:payload)
    busy.current=true
    setSaving(true)
    try{
      const result=await pending.current()
      pending.current=null
      done(result.id)
    }catch(e){
      if(e instanceof RequestError){
        pending.current=null
        setError([e.message,...Object.values(e.fields)].join(' '))
      }else setError('Connection interrupted. Retry unchanged to check this action.')
    }finally{
      busy.current=false
      setSaving(false)
    }
  }
  return <form className="entry" autoComplete="off" onChange={()=>{pending.current=null;setError('')}}
    onSubmit={e=>{e.preventDefault();void save(e.currentTarget)}}>
    <fieldset disabled={saving}>{children}
      <button className="primary">{saving?'Saving…':pending.current?'Retry':action}</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}

function Villages(){
  return <label>Village<select name="village" required defaultValue="">
    <option value="" disabled>Choose village</option>
    {context.villages.map(v=><option key={v.id} value={v.id}>{v.name}, {v.district} · {v.factor?Number(v.factor)+' ac/bigha':'Acres only'}</option>)}
  </select></label>
}

export function Capture(){
  return <details className="intake"><summary>Log a call</summary>
    <Command path="/leads/" action="Save callback">
      <label>Phone<input required name="phone" type="tel" pattern="[+]91[0-9]{10}" placeholder="+91 and 10 digits"/></label>
      <label>Channel<select name="channel"><option value="missed">Missed call</option><option value="call">Call</option>
        <option value="voice">Voice note</option><option value="group">Group</option></select></label>
      <label>Note (optional)<input name="note" maxLength={255}/></label>
    </Command>
  </details>
}

interface Directory {
  farmers:{id:number,name:string,phone:string,village:number}[]
  plots:{id:number,farmer:number,label:string,acres:string,village:number}[]
}
const village=(id:number)=>context.villages.find(v=>v.id===id)?.name

function IntakeForm({row}:{row:Intake}){
  const selectedDay=useRef(day)
  const serviceOptions = context.services?.length ? context.services : [
    {code:'rotavator',name:'Rotavator',behavior:'rotavator'},
    {code:'drill',name:'Seed drill',behavior:'drill'},
    {code:'combine',name:'Combine',behavior:'combine'},
    {code:'reaper',name:'Reaper',behavior:'reaper'},
    {code:'tool',name:'Tool',behavior:'tool'},
  ]
  const [farmer,choose]=useState(row.farmer ?? 0)
  const [service,select]=useState(row.service ?? serviceOptions[0]?.code ?? 'rotavator')
  const [plot,setPlot]=useState(row.plot ?? 0)
  const {data,error,retry}=useRead<Directory>('/api/desk/?q='+encodeURIComponent(row.phone))
  if(!data)return <p>{error?<button onClick={retry}>Retry lookup</button>:'Checking contacts…'}</p>
  const farmers=data.farmers.filter(f=>f.phone===row.phone)
  const plots=data.plots.filter(p=>p.farmer===farmer)
  const behavior=serviceOptions.find(s=>s.code===service)?.behavior ?? service
  return <section className="intake">
    <h2>Complete request #{row.id}</h2>
    <label>Farmer at {row.phone}<select value={farmer} onChange={e=>{choose(+e.target.value);setPlot(0)}}>
      <option value={0}>Choose contact</option>
      {farmers.map(f=><option key={f.id} value={f.id}>{f.name} · {village(f.village)} · #{f.id}</option>)}
    </select></label>
    <details><summary>Add farmer</summary>
      <Command path="/farmers/" values={{phone:row.phone}} action="Save farmer" done={id=>{choose(id);setPlot(0);retry()}}>
        <label>Name<input required name="name" maxLength={255}/></label><Villages/>
      </Command>
    </details>
    {!!farmer && <>
      {service!=='tool' && <details key={farmer}><summary>Add field</summary>
        <Command path="/plots/" values={{farmer}} action="Save field" done={id=>{setPlot(id);retry()}}>
          <label>Field name<input name="label" required maxLength={255}/></label><Villages/>
          <label>Area<input name="original" required inputMode="decimal" pattern="[0-9]+([.][0-9]{1,6})?"/></label>
          <label>Unit<select name="unit"><option value="acre">Acres</option><option value="bigha">Bigha</option></select></label>
        </Command>
      </details>}
      <Command key={farmer} path={'/requests/'+row.id+'/queue/'} values={{farmer,version:row.version}}
        action="Add to queue" done={()=>location.assign('/board/?day='+selectedDay.current+'#board')}>
        <label>Service<select name="service" value={service} onChange={e=>select(e.target.value)}>
          {serviceOptions.map(opt=><option key={opt.code} value={opt.code}>{opt.name}</option>)}
        </select></label>
        {service==='tool'?<label>Tool<select name="tool_type"><option value="SPR">Sprayer</option><option value="PMP">Pump</option></select></label>:<>
          <label>Field<select name="plot" required value={plot||''} onChange={e=>setPlot(+e.target.value)}>
            <option value="">Choose field</option>{plots.map(p=><option key={p.id} value={p.id}>{p.label} · {village(p.village)} · {Number(p.acres)} ac</option>)}
          </select></label>
          <label>Crop<input name="crop" required maxLength={255} defaultValue={row.crop ?? ''}/></label>
        </>}
        <label key={service+':'+plot}>Group deal (optional)<select name="deal" defaultValue="">
          <option value="">No group deal</option>
          {context.deals.filter(d=>d.service===service && d.village_id===
            (service==='tool'?farmers.find(f=>f.id===farmer)?.village:plots.find(p=>p.id===plot)?.village))
            .map(d=><option key={d.id} value={d.id}>{d.name} · ₹{d.rate}</option>)}
        </select></label>
        {behavior==='reaper' && <label>Agreed ₹ per acre<input name="rate" placeholder="0.00" pattern="[0-9]+[.][0-9]{2}"/></label>}
        <label>Earliest start (IST)<input required type="datetime-local" name="desired" defaultValue={day+'T06:00'}
          onChange={e=>selectedDay.current=e.target.value.slice(0,10)}/></label>
        <label>Latest finish (IST)<input required type="datetime-local" name="latest" defaultValue={day+'T18:00'}/></label>
        <label>Duration (min)<input required name="duration" type="number" min="1" defaultValue="120"/></label>
        <label key={service}>Travel (min)<input required name="travel" type="number" min={behavior==='tool'?0:30}
          readOnly={behavior==='tool'} defaultValue={behavior==='tool'?0:30}/></label>
      </Command>
    </>}
  </section>
}

export function Complete({row}:{row:Intake}){
  const [open,set]=useState(false)
  return <>
    <button className="outline" aria-expanded={open} onClick={()=>set(!open)}>{open?'Close':'Complete'}</button>
    {open && <IntakeForm row={row}/>}
  </>
}
