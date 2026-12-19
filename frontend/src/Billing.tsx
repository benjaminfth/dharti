import {useState, type FormEvent} from 'react'
import {csrf, jsonCommand, RequestError} from './api'
import {context} from './data'
import {inr, Statement, type StatementData} from './Statement'
import './billing.css'

type Page<T> = {items: T[], page: number, has_more: boolean}
type Receivable = {farmer: number, name: string, village: string, due: string, credit: string}
type Collection = {id: number, job: number, farmer: number, due: string}
export type BillingData = ({kind: 'bills'} & Page<Receivable>)
  | ({kind: 'collections'} & Page<Collection>)
  | {kind: 'statement', statement: StatementData}

function PaymentForm({item}: {item: Collection}) {
  const [method, setMethod] = useState('cash')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState<null | (() => Promise<{id: number}>)>(null)
  async function send(command: () => Promise<{id: number}>) {
    setBusy(true)
    setError('')
    try {
      await command()
      location.reload()
    } catch (failure) {
      if (failure instanceof RequestError && failure.status < 500) {
        setRetry(null)
        setError(failure.message)
      } else {
        setRetry(()=>command)
        setError('Could not confirm the collection. Retry the same request or reload to check the balance.')
      }
      setBusy(false)
    }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || retry) return
    const values = new FormData(event.currentTarget)
    const payload = {amount: values.get('amount'), method,
      ...(method === 'upi' ? {reference: values.get('reference')} : {})}
    void send(jsonCommand(`/charges/${item.id}/pay/`, payload))
  }
  return <form onSubmit={submit}>
    <fieldset disabled={busy || retry !== null} className="billing-fields">
      <label>Amount (₹) <input name="amount" inputMode="decimal" pattern="[0-9]{1,14}[.][0-9]{2}" required /></label>
      {context.role !== 'F' && <label>Method <select value={method} onChange={event=>setMethod(event.target.value)}>
        <option value="cash">Cash</option><option value="upi">UPI</option>
      </select></label>}
      {method === 'upi' && <label>UPI reference <input name="reference" required maxLength={255}/></label>}
      <button className="primary">Record payment</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    {retry && <button type="button" className="outline" disabled={busy} onClick={()=>void send(retry)}>Retry collection</button>}
  </form>
}

function Pagination({page, more}: {page: number, more: boolean}) {
  function url(target: number) {
    const params = new URLSearchParams(location.search)
    params.set('page', String(target))
    return '?' + params.toString()
  }
  return <nav aria-label="Pages" className="billing-nav">
    {page > 1 && <a href={url(page - 1)}>Previous</a>}
    {more && <a href={url(page + 1)}>Next</a>}
  </nav>
}

export function Billing({data}: {data: BillingData}) {
  const operator = context.role === 'F'
  return <div className="workspace billing">
    <header className="billing-nav">
      <a href={operator ? '/work/' : context.role === 'O' ? '/owner/' : '/board/'}>{operator ? 'Work' : 'Workspace'}</a>
      {!operator && <a href="/bills/">Farmer bills</a>}
      <a href="/collections/">Collections</a>
      <form method="post" action="/logout/">
        <input type="hidden" name="csrfmiddlewaretoken" value={csrf}/><button className="outline">Sign out</button>
      </form>
    </header>
    <main>
      {data.kind === 'statement' ? <Statement data={data.statement}/> : <>
        <h1>{data.kind === 'bills' ? 'Farmer bills' : 'Collections'}</h1>
        <p>Test money</p>
        {data.kind === 'bills' && <form action="/bills/" className="billing-nav" onSubmit={event=>{
          event.preventDefault()
          const value = String(new FormData(event.currentTarget).get('q')).trim()
          location.assign(value ? '/bills/?q=' + encodeURIComponent(value) : '/bills/')
        }}>
          <label>Farmer name <input name="q" maxLength={255} defaultValue={new URLSearchParams(location.search).get('q') ?? ''}/></label>
          <button className="outline">Search</button>
        </form>}
        {!data.items.length && <p>{data.kind === 'bills' ? 'No matching bills.' : 'No open charges.'}</p>}
        {data.kind === 'bills' ? data.items.map(row=><article className="billing-row" key={row.farmer}>
          <h2><a href={`/farmers/${row.farmer}/bill/`}>{row.name}</a></h2>
          <p>{row.village} · {inr(row.due)} due{row.credit !== '0.00' && ` · ${inr(row.credit)} credit`}</p>
        </article>) : data.items.map(item=><article className="billing-row" key={item.id}>
          <h2>Bill #{item.id} · {inr(item.due)} due</h2>
          <p>Job #{item.job}{!operator && <> · <a href={`/farmers/${item.farmer}/bill/`}>Farmer statement</a></>}</p>
          <PaymentForm item={item}/>
        </article>)}
        <Pagination page={data.page} more={data.has_more}/>
      </>}
    </main>
  </div>
}
