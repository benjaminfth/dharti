import {useState} from 'react'
import {csrf, jsonCommand, RequestError} from './api'
import {inr} from './Statement'
import './billing.css'
import './owner-report.css'

type MachineRow = {machine:number,code:string,kind:string,billed:string,receipts:string,cost:string,
  wages:string,contribution:string,busy:string,available:string,busy_share:string|null,attachment_busy:string}
export type OwnerData = {period:'today'|'week'|'season',season:string|null,from:string,to:string,currency:string,
  items:MachineRow[],totals:{billed:string,receipts:string,cost:string,wages:string,contribution:string},
  villages:{name:string,due:string}[],unpaid_wages:{id:number,amount:string,operator:string}[]}

function WagePay({id}:{id:number}) {
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [retry,setRetry]=useState<null|(()=>Promise<unknown>)>(null)
  async function send(command:()=>Promise<unknown>) {
    setBusy(true)
    try {await command();location.reload()}
    catch(e) {
      setError(e instanceof RequestError ? e.message : 'Outcome unknown. Retry the same settlement.')
      if(!(e instanceof RequestError) || e.status>=500) setRetry(()=>command)
      setBusy(false)
    }
  }
  return <span className="wage-action">
    <button className="outline" disabled={busy||!!retry} onClick={()=>void send(jsonCommand('/wages/'+id+'/pay/',{}))}>Mark paid</button>
    {retry && <button className="outline" onClick={()=>void send(retry)}>Retry</button>}
    {error && <span role="alert">{error}</span>}
  </span>
}

export function OwnerReport({data}:{data:OwnerData}) {
  const season = data.season || String(new Date().getFullYear())
  const query = '?period='+data.period+(data.period==='season'?'&season='+season:'')
  const localTime = (value:string)=>new Date(value).toLocaleString('en-GB',
    {timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})
  return <div className="shell owner-shell"><aside className="owner-sidebar">
      <div className="logo"><a className="brand" href="/owner/">Dharti</a></div>
      <nav aria-label="Workspace">
        <a href="/owner/">Overview</a>
        <a href="/owner/finances/" aria-current="page">Owner finances</a>
        <a href="/owner/dispatch/">Dispatch overview</a>
        <a href="/bills/">Farmer bills</a>
        <a href="/board/farmers/">Farmers</a>
        <a href="/board/farmer-registrations/">Farmer registrations</a>
        <a href="/messages/">Messages</a>
        <a href="/collections/">Collections</a>
        <a href="/tools/">Tool counter</a>
        <a href="/fleet/">Fleet</a>
        <a href="/settings/">Settings</a>
      </nav>
      <div className="owner-sidebar-footer"><span>Owner workspace</span><form method="post" action="/logout/"><input type="hidden" name="csrfmiddlewaretoken" value={csrf}/><button className="outline">Sign out</button></form></div>
    </aside><div className="workspace billing owner-report">
    <header className="owner-header"><span className="muted">Overview / Finances</span><a className="outline" href="/owner/dispatch/">Open dispatch</a></header>
    <main>
      <div className="owner-heading"><div><h1>Owner finances</h1>
      <p className="muted">Test money · INR · {localTime(data.from)} to {localTime(data.to)} IST</p></div></div>
      <nav className="owner-period" aria-label="Report period">
        <a href="?period=today" aria-current={data.period==='today'?'page':undefined}>Today</a>
        <a href="?period=week" aria-current={data.period==='week'?'page':undefined}>Week to date</a>
        <form method="get"><input type="hidden" name="period" value="season"/>
          <label>Season starting June <input name="season" inputMode="numeric" pattern="[0-9]{4}" required defaultValue={season}/></label>
          <button className="outline">Show season</button></form>
        <a href={'/export/'+query}>Download CSV</a>
        <button className="outline" onClick={()=>window.print()}>Print</button>
      </nav>
      <dl className="statement-totals owner-summary">
        <div><dt>Billed</dt><dd>{inr(data.totals.billed)}</dd></div>
        <div><dt>Collected</dt><dd>{inr(data.totals.receipts)}</dd></div>
        <div><dt>Running cost</dt><dd>{inr(data.totals.cost)}</dd></div>
        <div><dt>Accrued wages</dt><dd>{inr(data.totals.wages)}</dd></div>
        <div><dt>Contribution</dt><dd>{inr(data.totals.contribution)}</dd></div>
      </dl>
      <p className="owner-note">Contribution is billed hire minus fuel, service and accrued wages. It excludes deposits, damage, EMI and subsidy.</p>
      <section className="panel owner-section"><h2>Asset performance</h2><div className="owner-table"><table>
        <thead><tr><th>Asset</th><th>Billed</th><th>Collected</th><th>Cost</th><th>Wages</th><th>Contribution</th><th>Busy</th></tr></thead>
        <tbody>{data.items.map(row=><tr key={row.machine}><th scope="row">{row.code}</th>
          <td>{inr(row.billed)}</td><td>{inr(row.receipts)}</td><td>{inr(row.cost)}</td>
          <td>{inr(row.wages)}</td><td>{inr(row.contribution)}</td>
          <td>{row.busy_share===null?'Unavailable':row.busy_share+'%'}{row.attachment_busy!=='0.00' && ' · attachment '+row.attachment_busy+' h'}</td>
        </tr>)}</tbody></table></div></section>
      <section className="panel owner-section"><h2>Closing village exposure</h2><p>Balances include charges before this period through its cutoff.</p>
        {data.villages.map(row=><p key={row.name}>{row.name} · {inr(row.due)} due</p>)}</section>
      <section className="panel owner-section owner-actions"><h2>Unpaid gross wages</h2>
        {data.unpaid_wages.length===0 && <p>None unpaid.</p>}
        {data.unpaid_wages.map(row=><p key={row.id}>{row.operator} · {inr(row.amount)} <WagePay id={row.id}/></p>)}</section>
    </main>
  </div></div>
}
