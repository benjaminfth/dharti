import {useState, type FormEvent} from 'react'
import {jsonCommand, RequestError} from './api'
import {Printer} from 'lucide-react'
import './statement.css'

export type StatementData = {
  farmer: string
  date: string
  lines: {
    request?:number
    due_date?:string
    note?:string
    job: string
    bill: string
    service: string
    date: string
    village: string
    hours: string
    acres: string
    quantity?: string
    rate: string
    unit: 'hour' | 'acre' | 'day'
    amount: string
    due: string
    receipts: {reference: string, method: string, amount: string}[]
  }[]
  total: string
  received: string
  due: string
}

const fixture: StatementData = {
  farmer: 'Ram · Sample farmer',
  date: '12 June 2027',
  lines: [{
    job: 'JOB-000007', bill: 'BILL-000009', service: 'Rotavator', date: '12 June 2027',
    village: 'Simrol', hours: '3.00', acres: '3.00', rate: '1000.00', unit: 'hour',
    amount: '3000.00', due: '1500.00',
    receipts: [
      {reference: 'REC-000001', method: 'Cash', amount: '1000.00'},
      {reference: 'REC-000002', method: 'Razorpay Test', amount: '500.00'},
    ],
  }],
  total: '3000.00', received: '1500.00', due: '1500.00',
}

export function inr(value: string) {
  const [whole, paise] = value.split('.')
  const last = whole.slice(-3)
  const prefix = whole.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',')
  return '₹' + (prefix ? prefix + ',' : '') + last + '.' + paise
}

export function Statement({data = fixture}: {data?: StatementData}) {
  return <article className="statement" aria-label={data === fixture ? "Sample farmer statement" : "Farmer statement"}>
    <div className="statement-heading">
      <div>
        <p className="statement-note">Dharti Agri Rentals · {data === fixture ? "Sample statement" : "Test money"}</p>
        <h2>{data.farmer}</h2>
        <p>As of {data.date} · INR</p>
      </div>
      <button className="outline statement-print" onClick={()=>window.print()}><Printer size={16}/>Print statement</button>
    </div>
    <dl className="statement-totals">
      <div><dt>Total billed</dt><dd>{inr(data.total)}</dd></div>
      <div><dt>Payments received</dt><dd>{inr(data.received)}</dd></div>
      <div><dt>Balance due</dt><dd>{inr(data.due)}</dd></div>
    </dl>
    {data.lines.map(line=><section key={line.bill} className="statement-line" aria-label={line.bill}>
      <div className="statement-line-heading">
        <div><h3>{line.service}</h3><p>{line.village} · {line.date}</p></div>
        <p>{line.job} · {line.bill}</p>
      </div>
      {line.due_date && <p>Payment due {line.due_date}{line.note && ' · '+line.note}</p>}
      {line.request && <Terms request={line.request} due={line.due_date!}/>}
      <dl className="statement-measures">
        {line.unit==='day' ? <div><dt>Hire days</dt><dd>{line.quantity} days</dd></div> : <>
          <div><dt>Billable hours</dt><dd>{line.hours} hours</dd></div>
          <div><dt>Area worked</dt><dd>{line.acres} acres</dd></div></>}
        <div><dt>Agreed rate</dt><dd>{inr(line.rate)} / {line.unit}</dd></div>
        <div><dt>Hire charge</dt><dd>{inr(line.amount)}</dd></div>
      </dl>
      <table className="statement-payments">
        <caption>Payments for {line.bill}</caption>
        <thead><tr><th scope="col">Receipt</th><th scope="col">Method</th><th scope="col">INR</th></tr></thead>
        <tbody>{line.receipts.map(receipt=><tr key={receipt.reference}>
          <td>{receipt.reference}</td><td>{receipt.method}</td><td>{inr(receipt.amount)}</td>
        </tr>)}</tbody>
        <tfoot><tr><th scope="row" colSpan={2}>Unpaid on this line</th><td>{inr(line.due)}</td></tr></tfoot>
      </table>
    </section>)}
  </article>
}


function Terms({request,due}:{request:number,due:string}) {
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [retry,setRetry]=useState<null|(()=>Promise<unknown>)>(null)
  async function send(command:()=>Promise<unknown>) {
    setBusy(true)
    try {await command();location.reload()}
    catch(e) {
      setError(e instanceof RequestError ? e.message : 'Outcome unknown. Retry the same terms.')
      if(!(e instanceof RequestError) || e.status>=500) setRetry(()=>command)
      setBusy(false)
    }
  }
  function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(busy || retry) return
    const values=Object.fromEntries(new FormData(event.currentTarget))
    void send(jsonCommand('/requests/'+request+'/terms/',values))
  }
  return <form className="statement-print" onSubmit={submit}>
    <fieldset disabled={busy || !!retry}>
      <label>Mandi payment date <input name="due" type="date" required defaultValue={due}/></label>
      <label>Note <input name="note" maxLength={255}/></label>
      <button className="outline">Save payment terms</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    {retry && <button type="button" onClick={()=>void send(retry)}>Retry</button>}
  </form>
}
