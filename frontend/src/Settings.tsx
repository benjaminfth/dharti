import {useEffect,useRef,useState} from 'react'
import {ChevronDown,UserRoundPlus} from 'lucide-react'
import {jsonCommand,RequestError} from './api'
import {context,useRead,type EquipmentType} from './data'
import {Command} from './Intake'
import {Feedback,Pager,SearchField} from './Queue'
import './settings.css'

const roles={D:'Dispatcher',F:'Field operator',M:'Mechanic',O:'Owner'}
type Role=keyof typeof roles
type Employee={id:number,username:string,name:string,code:string,phone:string,role:Role,
  active:boolean,temporary:boolean,version:number}
type Snapshot={audit?:{id:number,time:string,actor:string,action:string,subject:string,status:string}[],more?:boolean;
  business?:{name:string,phone:string,version:number,tractor:string,rotavator:string,drill:string,combine:string,tool:string};
  villages?:{id:number,name:string,district:string,factor:string,version:number}[];
  resources?:{id:number,code:string,equipment_type:string,active:boolean,version:number}[];
  equipment_types?:EquipmentType[];
  operators:{id:number,name:string,code:string}[],leave:{id:number,code:string,start:string,end:string,version:number}[];
  employees?:Employee[]}
const sections:Record<string,string>={employees:'Employees',audit:'Audit log',business:'Business',villages:'Villages',resources:'Equipment','equipment-types':'Equipment types',leave:'Leave'}

function Details({person}:{person?:Employee}){
  return <>
    <label>Full name<input name="name" required maxLength={150} defaultValue={person?.name}/></label>
    <label>Phone (optional)<input name="phone" type="tel" placeholder="+91 and 10 digits"
      pattern="[+]91[0-9]{10}" defaultValue={person?.phone}/></label>
    <label>Role<select name="role" required defaultValue={person?.role??''}>
      <option disabled value="">Choose role</option>
      {Object.entries(roles).map(([code,title])=><option key={code} value={code}>{title}</option>)}
    </select></label>
  </>
}

function Password(){
  return <label>Temporary password<input type="password" name="password" minLength={12}
    maxLength={255} autoComplete="new-password" required placeholder="12 or more characters"/></label>
}

function DeleteEmployee({person}:{person:Employee}){
  const dialogRef=useRef<HTMLDialogElement>(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function confirmDelete(){
    setBusy(true)
    setError('')
    try{
      await jsonCommand('/settings/employees/'+person.id+'/delete/',{version:person.version})()
      location.reload()
    }catch(err){
      setError(err instanceof RequestError ? err.message : 'Unable to delete employee.')
      setBusy(false)
    }
  }
  return <div className="emp-danger-row">
    <button type="button" className="emp-delete-btn" onClick={()=>{setError('');dialogRef.current?.showModal()}}>
      Delete employee
    </button>
    <dialog ref={dialogRef} className="emp-dialog" aria-labelledby={'del-title-'+person.id}>
      <h3 id={'del-title-'+person.id}>Delete employee account?</h3>
      <p>You are about to permanently delete <strong>{person.name}</strong> (@{person.username} · {person.code}).</p>
      <p className="muted">Employees with historical jobs, bills, or audit activity cannot be deleted and should be disabled instead.</p>
      {error && <p role="alert" className="emp-dialog-error">{error}</p>}
      <div className="emp-dialog-actions">
        <button type="button" className="outline" disabled={busy} onClick={()=>dialogRef.current?.close()}>Cancel</button>
        <button type="button" className="emp-delete-confirm" disabled={busy} onClick={()=>void confirmDelete()}>
          {busy?'Deleting…':'Confirm delete'}
        </button>
      </div>
    </dialog>
  </div>
}

function Directory({people}:{people:Employee[]}){
  const [query,set]=useState('')
  const rows=people.filter(p=>[p.name,p.username,p.code,roles[p.role]].join(' ').toLowerCase().includes(query.toLowerCase().trim()))
  return <>
    <details className="panel add create">
      <summary><UserRoundPlus size={19}/>Add employee<ChevronDown size={16}/></summary>
      <Command path="/settings/employees/" action="Create account">
        <Details/>
        <label>Username<input name="username" required autoComplete="off" maxLength={150}/></label>
        <label>Employee code<input name="code" required maxLength={32} placeholder="e.g. OP15"/></label>
        <Password/>
      </Command>
      <p className="muted">Field operators join the dispatch roster under their employee code. Share credentials privately. For first sign-in, use the password setup link on the login page.</p>
    </details>
    <section className="panel">
      <details className="simple"><summary>Role permissions<ChevronDown size={16}/></summary>
        <p className="muted">Owners manage accounts, equipment, rates and operations. Dispatchers manage requests, reservations and leave.</p>
        <p className="muted">Field operators can start assigned work and record fuel. Mechanics have access to the fleet workspace.</p>
      </details>
      <div className="panelHeading"><h2>Employees <span className="count">{people.length}</span></h2>
        <SearchField value={query} set={set} placeholder="Search employees"/></div>
      {rows.map(p=><details className="record" key={p.id}>
        <summary><b className="avatar">{p.name[0].toUpperCase()}</b>
          <span><strong>{p.name}</strong><small>@{p.username} · {p.code}</small></span>
          <span>{roles[p.role]}</span><span className={p.active?'good':'off'}>{!p.active?'Disabled':p.temporary?'Setup due':'Active'}</span>
          <ChevronDown size={16}/></summary>
        {p.username===context.username?<p>Your account · Another owner must change your role or status.</p>:<>
          <Command path={'/settings/employees/'+p.id+'/'} action="Save changes" values={{version:p.version}}>
            <Details person={p}/>
            <label>Access<select name="active" defaultValue={String(p.active)}>
              <option value="true">Active</option><option value="false">Disabled</option>
            </select></label>
          </Command>
          <div className="emp-subactions">
            {p.active && <details className="simple emp-reset">
              <summary>Reset password<ChevronDown size={16}/></summary>
              <Command path={'/settings/employees/'+p.id+'/reset/'} values={{version:p.version}} action="Reset and sign out">
                <Password/><small>Revokes this employee’s sessions. Share their setup password privately.</small>
              </Command>
            </details>}
            <DeleteEmployee person={p}/>
          </div>
        </>}
      </details>)}
      {!rows.length && <p className="empty">No matching employees</p>}
    </section>
  </>
}

function Leave({data}:{data:Snapshot}){
  const date=(value:string)=>new Date(value).toLocaleString('en-GB',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})
  return <>
    <section className="panel"><div className="panelHeading"><h2>Schedule leave</h2><small>India time</small></div>
      <Command path="/settings/leave/" action="Book leave">
        <label>Operator<select name="id" required defaultValue=""><option value="">Select operator</option>
          {data.operators.map(o=><option key={o.id} value={o.id}>{o.code} · {o.name}</option>)}
        </select></label>
        <label>Starts<input name="start" required type="datetime-local"/></label>
        <label>Ends<input name="end" required type="datetime-local"/></label>
      </Command>
    </section>
    <section className="panel"><div className="panelHeading"><h2>Current and upcoming leave</h2></div>
      {!data.leave.length && <p>No scheduled absences.</p>}
      {data.leave.map(l=><details className="simple" key={l.id}>
        <summary>{l.code} · {date(l.start)} – {date(l.end)} IST<ChevronDown size={16}/></summary>
        <Command path={'/settings/leave/'+l.id+'/release/'} action="Release leave" values={{version:l.version}}>
          <small>Release this absence and allow reservations again.</small>
        </Command>
      </details>)}
    </section>
  </>
}

const behaviors:Record<string,string>={
  tractor:'Powered unit for drill or rotavator work',
  rotavator:'Attachment for rotavator work',
  drill:'Attachment for sowing work',
  combine:'Powered unit for combine work',
  reaper:'Powered unit for reaping work',
  tool:'Tool counter hire',
}

function TypeFields({row}:{row?:EquipmentType}){
  return <>
    <label>Display name<input name="name" required maxLength={80} defaultValue={row?.name}/></label>
    <label>Display order<input name="position" type="number" required min="1" max="2147483647" defaultValue={row?.position}/></label>
  </>
}

function bundleSummary(row:Pick<EquipmentType,'behavior'|'bookable'|'requires_tractor'|'requires_operator'>){
  if(!row.bookable)return 'Component only'
  const parts:string[]=[]
  if(row.requires_tractor && (row.behavior==='rotavator'||row.behavior==='drill')) parts.push('Tractor')
  parts.push(row.behavior==='drill'?'Seed drill':row.behavior[0].toUpperCase()+row.behavior.slice(1))
  if(row.requires_operator) parts.push('Operator')
  return parts.length===1 ? `${parts[0]} only` : parts.join(' + ')
}

function EquipmentTypes({types}:{types:EquipmentType[]}){
  const [behavior,setBehavior]=useState('')
  const canPair=behavior==='rotavator'||behavior==='drill'
  return <>
    <section className="panel"><div className="panelHeading"><h2>Add equipment type</h2></div>
      <p>Choose a scheduling behavior and configure which resources dispatch must assign together (for example: Tractor only, Rotavator only, or Tractor + Rotavator + Operator). The internal code and behavior are fixed once saved.</p>
      <Command path="/settings/equipment-types/" action="Add equipment type" emptyFields={['phone','factor','rate']}>
        <label>Internal code<input name="code" required maxLength={32} pattern="[a-z][a-z0-9_\-]{0,31}"
          placeholder="e.g. heavy_rotavator" aria-describedby="equipment-type-code-help"/>
          <small id="equipment-type-code-help">1–32 characters. Start with a lowercase letter; then use lowercase letters, digits, underscores (_) or hyphens (-). For example: heavy_rotavator. The code must be unique; operator is reserved. It cannot be changed after saving.</small></label>
        <TypeFields/>
        <label>Scheduling behavior<select name="behavior" required value={behavior} onChange={e=>setBehavior(e.target.value)}>
          <option value="" disabled>Choose a behavior</option>
          {Object.entries(behaviors).map(([code,description])=><option key={code} value={code}>{description}</option>)}
        </select></label>
        <label>Available in dispatch<select name="bookable" defaultValue="true">
          <option value="true">Yes · Dispatcher can choose</option>
          <option value="false">No · Component only</option>
        </select></label>
        {canPair ? <label>Requires tractor<select name="requires_tractor" defaultValue="true">
          <option value="true">Yes · Pair with tractor</option>
          <option value="false">No · Standalone</option>
        </select></label> : <input type="hidden" name="requires_tractor" value="false"/>}
        <label key={behavior}>Requires operator<select name="requires_operator" defaultValue={behavior==='tool'?'false':'true'}>
          <option value="true">Yes · Assign operator</option>
          <option value="false">No · Without operator</option>
        </select></label>
        <label>Default rate (₹, optional)<input name="rate" inputMode="decimal" pattern="[0-9]+[.][0-9]{2}" placeholder="Use business rate"/></label>
      </Command>
    </section>
    <section className="panel"><div className="panelHeading"><h2>Equipment types</h2></div>
      <p>Lower display orders appear first. Configure standalone or bundled dispatch rules for each type. Finish current work and move or cancel future bookings before deactivating a type.</p>
      {types.map(row=>{
        const pairable=row.behavior==='rotavator'||row.behavior==='drill'
        return <details className="simple" key={row.id}>
          <summary>{row.name} · {row.code}<small>{bundleSummary(row)}{row.rate ? ` · ₹${row.rate}` : ''}</small><span className={row.active?'good':'off'}>{row.active?'Active':'Inactive'}</span><ChevronDown size={16}/></summary>
          <Command path={'/settings/equipment-types/'+row.id+'/'} values={{version:row.version}} action="Save equipment type" emptyFields={['phone','factor','rate']}>
            <small>{behaviors[row.behavior]} · Bundle: {bundleSummary(row)}</small>
            <TypeFields row={row}/>
            <label>Status<select name="active" defaultValue={String(row.active)}>
              <option value="true">Active</option><option value="false">Inactive</option>
            </select></label>
            <label>Available in dispatch<select name="bookable" defaultValue={String(row.bookable)}>
              <option value="true">Yes · Dispatcher can choose</option>
              <option value="false">No · Component only</option>
            </select></label>
            {pairable ? <label>Requires tractor<select name="requires_tractor" defaultValue={String(row.requires_tractor)}>
              <option value="true">Yes · Pair with tractor</option>
              <option value="false">No · Standalone</option>
            </select></label> : <input type="hidden" name="requires_tractor" value="false"/>}
            <label>Requires operator<select name="requires_operator" defaultValue={String(row.requires_operator)}>
              <option value="true">Yes · Assign operator</option>
              <option value="false">No · Without operator</option>
            </select></label>
            <label>Default rate (₹, optional)<input name="rate" inputMode="decimal" pattern="[0-9]+[.][0-9]{2}" defaultValue={row.rate} placeholder="Use business rate"/></label>
          </Command>
        </details>
      })}
    </section>
  </>
}

function Equipment({rows,types}:{rows:NonNullable<Snapshot['resources']>,types:EquipmentType[]}){
  const active=types.filter(type=>type.active)
  return <>
    <section className="panel"><div className="panelHeading"><h2>Register equipment</h2></div>
      {active.length ? <Command path="/settings/resources/" action="Add equipment">
        <label>Equipment code<input name="code" required maxLength={32}/></label>
        <label>Type<select name="kind" required defaultValue="">
          <option value="" disabled>Choose equipment type</option>
          {active.map(type=><option key={type.code} value={type.code}>{type.name}</option>)}
        </select></label>
      </Command> : <p>Activate an equipment type to register equipment.</p>}
      <p>Use SPR for sprayers and PMP for pumps. Registering equipment adds it to dispatch. Machine meter setup is separate.</p>
    </section>
    <section className="panel">{rows.map(r=>{
      const type=types.find(type=>type.code===r.equipment_type)
      return <details className="simple" key={r.id}>
      <summary>{r.code} · {type?.name ?? r.equipment_type}
        {type && !type.active && <small>Inactive type</small>}
        <span className={r.active?'good':'off'}>{r.active?'Active':'Disabled'}</span><ChevronDown size={16}/></summary>
      <Command path={'/settings/resources/'+r.id+'/'} action={r.active?'Disable equipment':'Activate equipment'}
        values={{version:r.version,active:!r.active}}><small>Applies to future scheduling.</small></Command>
    </details>})}</section>
  </>
}

function Villages({rows}:{rows:NonNullable<Snapshot['villages']>}){
  const [query,set]=useState('')
  const factor=(value='')=><label>Acres per bigha<input name="factor" inputMode="decimal" defaultValue={value} placeholder="Unverified"/></label>
  return <>
    <section className="panel"><div className="panelHeading"><h2>Add village</h2></div>
      <Command path="/settings/villages/" action="Add village">
        <label>District<input name="district" required/></label><label>Village name<input name="name" required/></label>{factor()}
      </Command>
      <p>Leave the factor blank until verified. Existing plots keep their original acreage.</p>
    </section>
    <section className="panel"><div className="panelHeading"><h2>Village directory</h2>
      <SearchField value={query} set={set} placeholder="Search village or district"/></div>
      {rows.filter(r=>(r.name+' '+r.district).toLowerCase().includes(query.toLowerCase())).map(r=><details className="simple" key={r.id}>
        <summary>{r.name}, {r.district}<small>{r.factor?Number(r.factor)+' ac/bigha':'Acres only'}</small><ChevronDown size={16}/></summary>
        <Command path={'/settings/villages/'+r.id+'/'} values={{version:r.version}} action="Update factor">{factor(r.factor)}</Command>
      </details>)}
    </section>
  </>
}

const rateUnits:Record<string,string>={
  tractor:'₹/hour',
  rotavator:'₹/hour',
  drill:'₹/acre',
  combine:'₹/acre',
  tool:'₹/day',
}

function Business({info,types}:{info:NonNullable<Snapshot['business']>,types:EquipmentType[]}){
  const sortedTypes=[...types].sort((a,b)=>a.position-b.position || a.code.localeCompare(b.code))
  return <>
    <section className="panel">
      <div className="panelHeading"><h2>{info.name}</h2></div>
      <p>Business identity and contact details. Existing requests keep their agreed prices.</p>
      <Command path="/settings/business/" action="Save business settings"
        values={{
          version:info.version, tractor:info.tractor, rotavator:info.rotavator,
          drill:info.drill, combine:info.combine, tool:info.tool,
        }}>
        <label>Business name<input name="name" maxLength={150} required defaultValue={info.name}/></label>
        <label>Contact phone<input name="phone" type="tel" placeholder="+91 and 10 digits" defaultValue={info.phone}/></label>
      </Command>
    </section>
    <section className="panel">
      <div className="panelHeading"><h2>Added equipment type rates</h2><span className="count">{sortedTypes.length}</span></div>
      <p>New requests use these rates when they enter the queue. Existing requests keep their agreed prices. Leave a custom type rate blank to use its base behavior rate.</p>
      {!sortedTypes.length && <p>No equipment types configured yet. Add one in Equipment types.</p>}
      {sortedTypes.map(row=>{
        const unitLabel=rateUnits[row.behavior]
        const baseRate=row.behavior in rateUnits ? info[row.behavior as keyof typeof rateUnits & keyof typeof info] : ''
        const isBaseCode=row.code in rateUnits
        const effectiveRate=row.rate || (isBaseCode ? baseRate : '')
        const statusHint=!row.active ? 'Inactive' : !row.bookable ? 'Component only' : ''
        const summaryRate=row.behavior==='reaper'
          ? 'Set per request'
          : effectiveRate
            ? `₹${effectiveRate} ${unitLabel}`
            : `Uses ${row.behavior} rate (₹${baseRate} ${unitLabel})`
        return <details className="simple" key={row.id}>
          <summary>{row.name} · {row.code}
            <small>{summaryRate}</small>
            {statusHint && <span className="off">{statusHint}</span>}
            <ChevronDown size={16}/>
          </summary>
          {row.behavior==='reaper'
            ? <p>Reaper rates (₹/acre) are agreed individually per request.</p>
            : <Command path={'/settings/equipment-types/'+row.id+'/'} action="Save rate" emptyFields={['rate']}
                values={{
                  version:row.version, name:row.name, position:row.position, active:row.active,
                  bookable:row.bookable, requires_tractor:row.requires_tractor, requires_operator:row.requires_operator,
                }}>
                <label>{row.name} rate ({unitLabel})
                  <input name="rate" required={isBaseCode} inputMode="decimal" pattern="[0-9]+[.][0-9]{2}"
                    defaultValue={row.rate || (isBaseCode ? baseRate : '')}
                    placeholder={baseRate ? `Default ₹${baseRate}` : '0.00'}/>
                </label>
              </Command>}
        </details>
      })}
    </section>
  </>
}

function Audit({rows,page,go,more}:{rows:NonNullable<Snapshot['audit']>,page:number,go:(p:number)=>void,more:boolean}){
  return <section className="panel">
    <div className="panelHeading"><h2>Audit log</h2><small>Newest first · IST</small></div>
    {!rows.length && <p>No activity yet.</p>}
    {rows.map(e=><div className="event" key={e.id}>
      <div><strong>{e.action.replaceAll('_',' ')}</strong><small>#{e.id} · @{e.actor}</small></div>
      <div>{e.subject}<small>{new Date(e.time).toLocaleString('en-GB',{timeZone:'Asia/Kolkata'})}</small></div>
      <span className="good">{e.status}</span>
    </div>)}
    <footer><Pager page={page} go={go} more={more}/></footer>
  </section>
}

export function Settings(){
  const [section,show]=useState(location.hash.slice(1))
  const [page,go]=useState(1)
  useEffect(()=>{
    const navigate=()=>{show(location.hash.slice(1));go(1)}
    window.addEventListener('hashchange',navigate)
    return ()=>window.removeEventListener('hashchange',navigate)
  },[])
  const {data,error,retry}=useRead<Snapshot>('/api/settings/?page='+page)
  const owner=context.role==='O'
  const current=!owner?'leave':Object.hasOwn(sections,section)?section:'employees'
  if(!data)return <Feedback error={error} retry={retry}/>
  return <div className="admin">
    <div className="sections">{owner && Object.entries(sections).map(([key,title])=>
      <a key={key} href={'#'+key} aria-current={current===key?'page':undefined}>{title}</a>)}
      <a className="changePassword" href="/password/">Change my password</a>
    </div>
    {current==='leave' && <Leave data={data}/>}
    {current==='resources' && data.resources && data.equipment_types && <Equipment rows={data.resources} types={data.equipment_types}/>}
    {current==='equipment-types' && data.equipment_types && <EquipmentTypes types={data.equipment_types}/>}
    {current==='villages' && data.villages && <Villages rows={data.villages}/>}
    {current==='business' && data.business && <Business info={data.business} types={data.equipment_types ?? []}/>}
    {current==='audit' && data.audit && <Audit rows={data.audit} page={page} go={go} more={!!data.more}/>}
    {current==='employees' && data.employees && <Directory people={data.employees}/>}
  </div>
}
