import {useState, type FormEvent} from 'react'
import {jsonCommand, RequestError} from './api'
import {context, shift, shortDate} from './data'
import './counter.css'

type Tag = {id:number, code:string, name:string}
type Reservation = Tag & {until:string, blocked:boolean}
type Loan = Tag & {issued:string, return_by:string, outgoing:string, late:number,
  returned:string|null, incoming:string|null, damage:string|null, refund:string|null}
export type CounterData = {deposit:string, reservations:Reservation[], items:Loan[],
  page:number, has_more:boolean}

function Action({row,deposit}:{row:Reservation|Loan,deposit:string}){
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [retry,setRetry]=useState<()=>Promise<unknown>>()
  const issue='until' in row
  async function send(command:()=>Promise<unknown>){
    setBusy(true)
    setError('')
    try {
      await command()
      location.assign(issue ? '/tools/?sort=-id' : '/tools/?q='+encodeURIComponent(row.code)+'&sort=-id')
    } catch(e) {
      if(e instanceof RequestError && e.status<500){
        setRetry(undefined)
        setError(Object.values(e.fields).join(' ') || e.message)
      } else {
        setRetry(()=>command)
        setError('Outcome unknown. Retry the same request or refresh to check custody.')
      }
      setBusy(false)
    }
  }
  function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(busy) return
    const values=Object.fromEntries(new FormData(event.currentTarget))
    const path=issue ? '/requests/'+row.id+'/checkout/' : '/loans/'+row.id+'/return/'
    void send(jsonCommand(path,issue ? {...values,deposit} : values))
  }
  return <form onSubmit={submit}>
    <fieldset disabled={busy || !!retry}>
      <label>{issue?'Outgoing':'Incoming'} condition<input required name="condition" maxLength={255}/></label>
      {issue ? <label>Due date<input required name="due" type="date" min={shift(context.today,1)}
        max={row.until} defaultValue={row.until}/></label> :
        <label>Damage (₹)<input required name="damage" inputMode="decimal" pattern="[0-9]+[.][0-9]{2}"
          title="Enter rupees with two decimal places, e.g. 250.00" defaultValue="0.00"/></label>}
      <button className="primary">{busy?'Saving…':issue?'Check out':'Record return'}</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    {retry && <button type="button" className="outline" disabled={busy} onClick={()=>send(retry)}>Retry</button>}
  </form>
}

export function Counter({data}:{data:CounterData}){
  const query=new URLSearchParams(location.search)
  const overdue=query.get('overdue')==='true'
  function link(page:number){
    const params=new URLSearchParams(query)
    params.set('page',String(page))
    return '?'+params
  }
  return <div className="counter">
    <form className="toolFilters" action="/tools/" onSubmit={event=>{
      event.preventDefault()
      const values=new FormData(event.currentTarget)
      const params=new URLSearchParams()
      const term=String(values.get('q')).trim()
      if(term) params.set('q',term)
      if(values.has('overdue')) params.set('overdue','true')
      location.assign('/tools/?'+params)
    }}>
      <input aria-label="Find borrower or tag" name="q" placeholder="Borrower or tool tag" defaultValue={query.get('q')||''}/>
      <label><input type="checkbox" name="overdue" value="true" defaultChecked={overdue}/> Overdue only</label>
      <button className="outline">Filter</button><a href="/tools/">Clear</a>
    </form>
    {!overdue && <section><h2>Reserved now</h2>
      <p>₹{data.deposit} deposit per tool · Hire billing pending</p>
      {data.reservations.map(row=><article key={row.id}>
        <div><strong>{row.code} · {row.name}</strong><small>Request #{row.id} · Through {shortDate(row.until)}</small></div>
        {row.blocked ? <b>Tool unavailable · Check custody before issue</b> :
          row.until<=context.today ? <b>Reservation must cover the next midnight</b> :
          <Action row={row} deposit={data.deposit}/>}
      </article>)}
      {!data.reservations.length && <p>No matching reservations in the current time window.</p>}
    </section>}
    <section><h2>{overdue?'Overdue tools':'Custody history'}</h2>
      {data.items.map(row=><article key={row.id}>
        <div><strong>{row.code} · {row.name}</strong>
          <small>Loan #{row.id} · Out {shortDate(row.issued)} · Due {shortDate(row.return_by)}</small>
          <p>{row.outgoing}</p>
          {row.late>0 && <b>{row.late} {row.late===1?'day':'days'} {row.returned?'late':'overdue'}</b>}
        </div>
        {row.returned ? <div>Returned {shortDate(row.returned)} · {row.incoming}
          <p>Damage ₹{row.damage} · <strong>Refund ₹{row.refund}</strong></p></div> :
          <Action row={row} deposit={data.deposit}/>}
      </article>)}
      {!data.items.length && <p>No matching loans.</p>}
      <div className="toolFilters">{data.page>1 && <a href={link(data.page-1)}>Previous</a>}
        {data.has_more && <a href={link(data.page+1)}>Next</a>}</div>
    </section>
  </div>
}
