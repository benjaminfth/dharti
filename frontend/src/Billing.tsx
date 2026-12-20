import {useState, type FormEvent} from 'react'
import {csrf, jsonCommand, RequestError} from './api'
import {context} from './data'
import {inr, Statement, type StatementData} from './Statement'
import {Obligations, type ObligationData} from './Obligations'
import './billing.css'

type Page<T> = {items: T[], page: number, has_more: boolean}
type Receivable = {farmer: number, name: string, village: string, due: string, credit: string}
type Checkout = {id:number, state:string, order_id:string, amount:number}
type Collection = {checkout?:Checkout, blocked?:boolean, id: number, job: number|null, farmer: number, due: string}
export type BillingData = ({kind: 'bills', villages?:{village:number,name:string,due:string}[]} & Page<Receivable>)
  | ({kind: 'collections', test_key?:string} & Page<Collection> & ObligationData)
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
  return <form onSubmit={submit} className="pay-form">
    <fieldset disabled={busy || retry !== null} className="billing-fields">
      <label>Amount (₹)
        <input name="amount" inputMode="decimal" pattern="[0-9]{1,14}[.][0-9]{2}" placeholder={item.due} required />
      </label>
      {context.role !== 'F' && <label>Method
        <select value={method} onChange={event=>setMethod(event.target.value)}>
          <option value="cash">Cash</option><option value="upi">UPI</option>
        </select>
      </label>}
      {method === 'upi' && <label>UPI reference
        <input name="reference" required maxLength={255}/>
      </label>}
      <button className="erp-primary">Record payment</button>
    </fieldset>
    {error && <p role="alert" className="erp-error">{error}</p>}
    {retry && <button type="button" className="erp-btn" disabled={busy} onClick={()=>void send(retry)}>Retry collection</button>}
  </form>
}

function Pagination({page, more}: {page: number, more: boolean}) {
  function url(target: number) {
    const params = new URLSearchParams(location.search)
    params.set('page', String(target))
    return '?' + params.toString()
  }
  if (page <= 1 && !more) return null
  return <div className="erp-pagination" aria-label="Pages">
    <span>Page {page}</span>
    <div className="erp-page-links">
      {page > 1 && <a href={url(page - 1)}>Previous</a>}
      {more && <a href={url(page + 1)}>Next</a>}
    </div>
  </div>
}

export function Billing({data, embedded=false}: {data: BillingData, embedded?: boolean}) {
  const operator = context.role === 'F'
  const totalDue = data.kind === 'collections'
    ? data.items.reduce((sum, row) => sum + Math.round(Number(row.due) * 100), 0) / 100
    : 0
  return <div className={embedded ? 'erp-shell billing erp-embedded' : 'erp-shell billing'}>
    {!embedded && <header className="erp-topbar">
      <div className="erp-topbar-inner">
        <div className="erp-brand-wrap">
          <a href={operator ? '/work/' : context.role === 'O' ? '/owner/' : '/board/'} className="erp-brand">Dharti</a>
          <span className="erp-brand-sub">{operator ? 'Operator' : 'Operations'}</span>
        </div>
        <nav className="erp-desk-nav" aria-label="Navigation">
          <a href={operator ? '/work/' : context.role === 'O' ? '/owner/' : '/board/'}>{operator ? 'Work' : 'Workspace'}</a>
          <a href="/bills/" aria-current={data.kind === 'bills' ? 'page' : undefined}>{operator ? 'History & bills' : 'Farmer bills'}</a>
          <a href="/collections/" aria-current={data.kind === 'collections' ? 'page' : undefined}>Collections</a>
        </nav>
        <div className="erp-top-actions">
          {context.username && <span className="erp-user"><span className="erp-role-prefix">{operator ? 'Operator · ' : ''}</span><strong>{context.username}</strong></span>}
          <form method="post" action="/logout/">
            <input type="hidden" name="csrfmiddlewaretoken" value={csrf}/>
            <button className="erp-btn">Sign out</button>
          </form>
        </div>
      </div>
    </header>}

    <main className="erp-main billing-content">
      {data.kind === 'statement' ? <Statement data={data.statement}/> : <>
        <div className="erp-page-head">
          <h1>{data.kind === 'bills' ? 'Farmer bills' : 'Collections'}</h1>
          <span className="erp-tag">Test money</span>
        </div>

        {data.kind === 'collections' && <div className="erp-summary">
          <div className="erp-metric">
            <div className="erp-metric-label">Open charges</div>
            <div className="erp-metric-val">{data.items.length}</div>
          </div>
          <div className="erp-metric">
            <div className="erp-metric-label">Due on page</div>
            <div className="erp-metric-val">{inr(totalDue.toFixed(2))}</div>
          </div>
          <div className="erp-metric">
            <div className="erp-metric-label">Payment mode</div>
            <div className="erp-metric-val">{operator ? 'Cash' : 'Cash / UPI'}</div>
          </div>
        </div>}

        {data.kind === 'collections' && !operator && <Obligations data={data}/>}

        {data.kind === 'bills' && <form action="/bills/" className="erp-toolbar" onSubmit={event=>{
          event.preventDefault()
          const value = String(new FormData(event.currentTarget).get('q')).trim()
          location.assign(value ? '/bills/?q=' + encodeURIComponent(value) : '/bills/')
        }}>
          <label>Farmer name <input name="q" maxLength={255} defaultValue={new URLSearchParams(location.search).get('q') ?? ''}/></label>
          <button className="erp-btn">Search</button>
        </form>}

        {data.kind === 'bills' && data.villages && <section className="erp-panel">
          <h2>Village outstanding</h2>
          <div className="erp-village-list">
            {data.villages.map(row => <div className="erp-kv" key={row.village}>
              <span>{row.name}</span><strong>{inr(row.due)}</strong>
            </div>)}
          </div>
        </section>}

        <div className="erp-list-card">
          {!data.items.length && <p className="erp-empty">{data.kind === 'bills' ? 'No matching bills.' : 'No open charges to collect.'}</p>}
          {data.kind === 'bills' ? data.items.map(row => <article className="erp-row" key={row.farmer}>
            <div>
              <h2><a href={`/farmers/${row.farmer}/bill/`}>{row.name}</a></h2>
              <p>{row.village}</p>
            </div>
            <div className="erp-amount">
              <strong>{inr(row.due)} due</strong>
              {row.credit !== '0.00' && <small>{inr(row.credit)} credit</small>}
            </div>
          </article>) : data.items.map(item => <article className="erp-row erp-col-row" key={item.id}>
            <div className="erp-col-top">
              <div>
                <h2>Bill #{item.id}</h2>
                <p>{item.job ? `Job #${item.job}` : 'Tool hire'}{!operator && <> · <a href={`/farmers/${item.farmer}/bill/`}>Farmer statement</a></>}</p>
              </div>
              <div className="erp-amount">
                <strong>{inr(item.due)}</strong>
                <small>Outstanding</small>
              </div>
            </div>
            {item.blocked || item.checkout
              ? <p className="erp-hold">Collection held pending checkout verification.</p>
              : <PaymentForm item={item}/>}
            {!operator && data.test_key && <CheckoutButton item={item} publicKey={data.test_key}/>}
          </article>)}
          <Pagination page={data.page} more={data.has_more}/>
        </div>
      </>}
    </main>

    {!embedded && <nav className="erp-bottom-nav" aria-label="Mobile navigation">
      <div className="erp-nav-row">
        <a href={operator ? '/work/' : context.role === 'O' ? '/owner/' : '/board/'}>{operator ? 'Work' : 'Board'}</a>
        <a href="/bills/">{operator ? 'History' : 'Bills'}</a>
        <a href="/collections/" aria-current="page">Collections</a>
      </div>
    </nav>}
  </div>
}


type RazorpayInstance = {open:()=>void}
declare global {
  interface Window {
    Razorpay?: new (options:Record<string,unknown>) => RazorpayInstance
  }
}
let checkoutScript:Promise<void>|undefined
function loadCheckout() {
  if (!checkoutScript) checkoutScript = new Promise<void>((resolve,reject)=>{
    const script = document.createElement('script')
    script.src = 'https://checkout.razorpay.com/v1/checkout.js'
    script.onload = ()=>resolve()
    script.onerror = ()=>{checkoutScript=undefined;reject(new Error('Checkout could not load.'))}
    document.head.append(script)
  })
  return checkoutScript
}
function CheckoutButton({item,publicKey}:{item:Collection,publicKey:string}) {
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [retry,setRetry]=useState<null|(()=>Promise<unknown>)>(null)
  async function verify(command:()=>Promise<unknown>) {
    setBusy(true)
    try {await command();location.reload()}
    catch {setRetry(()=>command);setError('Verification pending. Retry verification or ask the desk to reconcile.');setBusy(false)}
  }
  async function open() {
    setBusy(true)
    setError('')
    try {
      await loadCheckout()
      if (!window.Razorpay || !item.checkout) throw new Error('Reload checkout state.')
      new window.Razorpay({
        key:publicKey,order_id:item.checkout.order_id,amount:item.checkout.amount,currency:'INR',
        name:'Dharti Test',description:'Simulated hire collection',
        handler:(response:unknown)=>void verify(jsonCommand('/attempts/'+item.checkout!.id+'/verify/',response)),
        modal:{ondismiss:()=>{setError('Checkout dismissed. Reconcile before another collection.');setBusy(false)}}
      }).open()
    } catch {setError('Checkout unavailable. Refresh or ask the desk to reconcile.');setBusy(false)}
  }
  async function reserve(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    const amount=new FormData(event.currentTarget).get('checkout_amount')
    const command=jsonCommand('/charges/'+item.id+'/order/',{amount})
    try {await command();location.reload()}
    catch {setRetry(()=>command);setError('Order outcome unknown. Retry the same request or refresh.');setBusy(false)}
  }
  return <div className="erp-checkout">
    {item.checkout ? item.checkout.state==='ready' && <button className="erp-btn" disabled={busy} onClick={()=>void open()}>Open Razorpay Test</button>
      : <form onSubmit={reserve} className="billing-fields"><label>Test checkout amount (₹) <input name="checkout_amount" required pattern="[0-9]+[.][0-9]{2}" disabled={busy || !!retry}/></label>
        <button className="erp-btn" disabled={busy || !!retry}>Prepare test checkout</button></form>}
    {error && <p role="alert" className="erp-error">{error}</p>}
    {retry && <button className="erp-btn" disabled={busy} onClick={()=>void verify(retry)}>Retry</button>}
  </div>
}
