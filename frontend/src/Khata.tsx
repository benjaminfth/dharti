import {useState, type FormEvent} from 'react'
import {
  LayoutGrid, CalendarDays, ClipboardList, PhoneIncoming, Tractor,
  Settings as SettingsIcon, LogOut, Menu, X, Printer, Download,
  Send, Wallet, FileText, Building2, Clock, ShieldAlert, AlertTriangle,
} from 'lucide-react'
import {csrf, jsonCommand, RequestError} from './api'
import {Brand, Furrows} from './Brand'
import {useDrawer} from './useDrawer'
import {inr} from './Statement'
import './khata.css'

/* eslint-disable @typescript-eslint/no-explicit-any */
export type KhataPayload = {view: string} & Record<string, any>

function badgeClass(value: string) {
  return 'khata-badge ' + value.toLowerCase().replace(/[^a-z0-9]+/g, '-')
}

function shortDate(iso?: string | null) {
  if (!iso) return '—'
  const d = new Date(iso.length === 10 ? iso + 'T00:00:00' : iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-IN', {day: '2-digit', month: 'short', year: 'numeric'})
}

function useCommand() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  async function run(path: string, payload: unknown, message = 'Saved successfully.', reload = true) {
    setBusy(true); setError(''); setOk('')
    try {
      await jsonCommand(path, payload)()
      setOk(message)
      if (reload) setTimeout(() => location.reload(), 300)
    } catch (err) {
      setError(err instanceof RequestError ? err.message : 'Request failed. Please retry.')
    } finally {
      setBusy(false)
    }
  }
  return {busy, error, ok, run}
}

function KhataShell({role, username, activeTab, title, children}: {
  role: 'O' | 'D' | 'F'
  username: string
  activeTab: string
  title: string
  children: React.ReactNode
}) {
  const drawer = useDrawer()
  const tabs = [
    ['overview', '/finance/', 'Overview', Wallet],
    ['farmers', '/finance/farmers/', 'Farmer Accounts', FileText],
    ['invoices', '/finance/invoices/', 'Outstanding Invoices', ClipboardList],
    ['villages', '/finance/villages/', 'Village-wise Dues', Building2],
    ['ageing', '/finance/ageing/', 'Ageing Report', Clock],
    ['reminders', '/finance/reminders/', 'Reminder History', Send],
    ['credit', '/finance/credit/', 'Credit Management', ShieldAlert],
    ['write_offs', '/finance/write-offs/', 'Write-Offs', AlertTriangle],
  ] as const

  return <div className={drawer.open ? 'shell showing' : 'shell'}>
    <div className="shade" onClick={drawer.close}/>
    <aside id="navigation" ref={drawer.panel}>
      <div className="logo"><Brand/><button className="icon mobile" aria-label="Close navigation" onClick={drawer.close}><X/></button></div>
      <nav aria-label="Workspace">
        {role === 'O' && <a href="/owner/"><LayoutGrid/>Overview</a>}
        {role === 'O' && <a href="/owner/finances/"><Wallet/>Finance Overview</a>}
        <a href="/board/#board"><CalendarDays/>Dispatch board</a>
        <a href="/board/#requests"><ClipboardList/>All requests</a>
        <a href="/board/#callbacks"><PhoneIncoming/>Callbacks</a>
        <a href="/finance/" aria-current="page"><Wallet/>Finance &amp; Khata</a>
        <a href="/bills/"><FileText/>Farmer bills</a>
        <a href="/board/farmers/"><FileText/>Farmers</a>
        <a href="/messages/"><Send/>Messages</a>
        <a href="/collections/"><ClipboardList/>Collections</a>
        <a href="/tools/"><ClipboardList/>Tool counter</a>
        <a href="/fleet/"><Tractor/>Fleet</a>
        <a href="/settings/"><SettingsIcon/>{role === 'O' ? 'Settings' : 'Leave'}</a>
      </nav>
      <Furrows/>
      <div className="profile">
        <b className="avatar">{(username || 'U')[0].toUpperCase()}</b>
        <div><strong>{role === 'O' ? 'Owner' : 'Dispatcher'}</strong><small>@{username}</small></div>
        <form method="post" action="/logout/">
          <input type="hidden" name="csrfmiddlewaretoken" value={csrf}/>
          <button className="icon" aria-label="Sign out" title="Sign out"><LogOut/></button>
        </form>
      </div>
    </aside>
    <div className="workspace" inert={drawer.open}>
      <header>
        <button ref={drawer.trigger} className="mobile icon" aria-label="Open navigation" onClick={drawer.show}><Menu/></button>
        <div className="heading">
          <h1>{title}</h1>
          <div className="metadata"><span>Digital Khata &amp; Accounts Receivable</span><span className="test">INR · Operational Ledger</span></div>
        </div>
        <div className="actions khata-no-print">
          <button className="outline" onClick={() => location.reload()}>Refresh</button>
        </div>
      </header>
      <main>
        <nav className="khata-tabs khata-no-print" aria-label="Finance sections">
          {tabs.map(([key, href, label, Icon]) => (
            <a key={key} href={href} aria-current={activeTab === key ? 'page' : undefined}>
              <Icon size={15}/>{label}
            </a>
          ))}
        </nav>
        {children}
      </main>
    </div>
  </div>
}

function OverviewView({data}: {data: KhataPayload}) {
  const k = data.kpis
  const ageingTotal = Number(data.ageing.total_outstanding) || 1
  return <>
    <dl className="khata-kpis">
      <div className="khata-kpi is-warn"><dt>Total Outstanding</dt><dd>{inr(k.total_outstanding)}</dd><small>{k.farmers_with_dues} farmers with dues</small></div>
      <div className="khata-kpi is-danger"><dt>Total Overdue</dt><dd>{inr(k.total_overdue)}</dd><small>{k.overdue_invoices} overdue invoices · {k.farmers_overdue} farmers</small></div>
      <div className="khata-kpi is-good"><dt>Total Collected</dt><dd>{inr(k.total_collected)}</dd><small>{k.collection_pct}% of net billed</small></div>
      <div className="khata-kpi"><dt>Unpaid / Partial</dt><dd>{k.unpaid_invoices} / {k.partially_paid_invoices}</dd><small>{k.no_due_date_invoices} without due date</small></div>
      <div className="khata-kpi"><dt>Written Off</dt><dd>{inr(k.total_written_off)}</dd><small>Operational adjustments</small></div>
    </dl>

    <div className="khata-grid">
      <section className="khata-card">
        <div className="khata-card-head"><h2>Receivables Ageing</h2><a href="/finance/ageing/">Full report →</a></div>
        <div className="khata-bars">
          {data.ageing.buckets.map((b: any) => {
            const val = Number(data.ageing.totals[b.key] || 0)
            const w = Math.min(100, Math.round((val / ageingTotal) * 100))
            const cls = b.key === 'not_due' ? '' : b.key === 'no_due_date' ? 'muted' : b.key === 'd1_30' ? 'warn' : 'overdue'
            return <div key={b.key} className="khata-bar-row">
              <span>{b.label}</span>
              <div className="khata-bar-track"><div className={'khata-bar-fill ' + cls} style={{width: `${val > 0 ? Math.max(w, 3) : 0}%`}}/></div>
              <strong style={{textAlign: 'right'}}>{inr(data.ageing.totals[b.key] || '0.00')}</strong>
            </div>
          })}
        </div>
      </section>

      <section className="khata-card">
        <div className="khata-card-head"><h2>Farmers Requiring Follow-up</h2><a href="/finance/farmers/?status=overdue">All overdue →</a></div>
        {data.followup_farmers.length === 0 ? <p className="khata-empty">No overdue farmers right now.</p> :
          <div className="khata-table-wrap"><table className="khata-table">
            <thead><tr><th>Farmer</th><th>Village</th><th className="num">Overdue</th><th className="num">Total Due</th></tr></thead>
            <tbody>{data.followup_farmers.map((f: any) => (
              <tr key={f.id} className="clickable" onClick={() => location.assign(`/finance/farmers/${f.id}/`)}>
                <td><a href={`/finance/farmers/${f.id}/`}>{f.name}</a></td>
                <td>{f.village}</td>
                <td className="num" style={{color: 'var(--danger)', fontWeight: 600}}>{inr(f.overdue)}</td>
                <td className="num">{inr(f.outstanding)}</td>
              </tr>
            ))}</tbody>
          </table></div>}
      </section>
    </div>

    <div className="khata-grid">
      <section className="khata-card">
        <div className="khata-card-head"><h2>Village-wise Outstanding</h2><a href="/finance/villages/">View all →</a></div>
        {data.villages.length === 0 ? <p className="khata-empty">No villages recorded.</p> :
          <div className="khata-table-wrap"><table className="khata-table">
            <thead><tr><th>Village</th><th className="num">Farmers</th><th className="num">Outstanding</th><th className="num">Overdue</th></tr></thead>
            <tbody>{data.villages.map((v: any) => (
              <tr key={v.id} className="clickable" onClick={() => location.assign(`/finance/villages/${v.id}/`)}>
                <td><a href={`/finance/villages/${v.id}/`}>{v.name}</a></td>
                <td className="num">{v.farmers_with_dues}/{v.registered_farmers}</td>
                <td className="num">{inr(v.outstanding)}</td>
                <td className="num">{inr(v.overdue)}</td>
              </tr>
            ))}</tbody>
          </table></div>}
      </section>

      <section className="khata-card">
        <div className="khata-card-head"><h2>Recent Collections</h2><a href="/collections/">Collections →</a></div>
        {data.recent_collections.length === 0 ? <p className="khata-empty">No payments recorded yet.</p> :
          <div className="khata-table-wrap"><table className="khata-table">
            <thead><tr><th>Receipt</th><th>Farmer</th><th>Method</th><th className="num">Amount</th></tr></thead>
            <tbody>{data.recent_collections.map((r: any) => (
              <tr key={r.id} className="clickable" onClick={() => location.assign(`/finance/invoices/${r.charge_id}/`)}>
                <td>{r.reference}</td>
                <td>{r.farmer_name}</td>
                <td>{r.method.replace('_', ' ')}</td>
                <td className="num">{inr(r.amount)}</td>
              </tr>
            ))}</tbody>
          </table></div>}
      </section>
    </div>

    <section className="khata-card">
      <div className="khata-card-head"><h2>Recent Reminders</h2><a href="/finance/reminders/">Reminder history →</a></div>
      {data.recent_reminders.length === 0 ? <p className="khata-empty">No payment reminders sent yet.</p> :
        <div className="khata-table-wrap"><table className="khata-table">
          <thead><tr><th>Farmer</th><th>Reference</th><th className="num">Amount</th><th>Lang</th><th>Status</th><th>Date</th></tr></thead>
          <tbody>{data.recent_reminders.map((r: any) => (
            <tr key={r.id}>
              <td><a href={`/finance/farmers/${r.farmer_id}/`}>{r.farmer_name}</a></td>
              <td>{r.invoice_number}</td>
              <td className="num">{inr(r.outstanding_amount)}</td>
              <td>{r.language.toUpperCase()}</td>
              <td><span className={badgeClass(r.status)}>{r.status}</span></td>
              <td>{shortDate(r.created_at)}</td>
            </tr>
          ))}</tbody>
        </table></div>}
    </section>
  </>
}

function FarmersView({data}: {data: KhataPayload}) {
  const f = data.filters || {}
  const [selected, setSelected] = useState<number[]>([])
  const cmd = useCommand()
  function toggle(id: number) {
    setSelected(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id])
  }
  return <section className="khata-card">
    <form method="get" className="khata-filters">
      <label>Search<input name="q" defaultValue={f.q || ''} placeholder="Ref, name, phone, village"/></label>
      <label>Village<select name="village" defaultValue={f.village || ''}>
        <option value="">All villages</option>
        {data.villages.map((v: any) => <option key={v.id} value={v.id}>{v.name}</option>)}
      </select></label>
      <label>Balance Status<select name="status" defaultValue={f.status || ''}>
        <option value="">All farmers</option>
        <option value="outstanding">With outstanding dues</option>
        <option value="overdue">With overdue dues</option>
        <option value="credit_warning">Credit limit warning</option>
        <option value="clear">Settled / clear</option>
      </select></label>
      <label>Sort<select name="sort" defaultValue={f.sort || 'outstanding_desc'}>
        <option value="outstanding_desc">Highest outstanding</option>
        <option value="overdue_desc">Highest overdue</option>
        <option value="billed_desc">Highest billed</option>
        <option value="name">Name (A–Z)</option>
      </select></label>
      <button className="primary" type="submit">Apply</button>
      <a className="outline" href="/finance/farmers/">Reset</a>
    </form>

    {selected.length > 0 && <div className="khata-toolbar" style={{marginBottom: 12}}>
      <span className="muted">{selected.length} selected</span>
      <button className="primary" disabled={cmd.busy} onClick={() => void cmd.run('/finance/reminders/bulk/', {farmer_ids: selected}, 'Bulk reminders processed.')}>
        <Send size={14}/>Send Consolidated Reminders
      </button>
      <button className="outline" onClick={() => setSelected([])}>Clear</button>
    </div>}
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}

    <div className="khata-table-wrap"><table className="khata-table">
      <thead><tr>
        <th style={{width: 34}}/>
        <th>Ref</th><th>Farmer</th><th>Village</th>
        <th className="num">Net Billed</th><th className="num">Paid</th>
        <th className="num">Outstanding</th><th className="num">Overdue</th>
        <th>Credit</th><th>Last Payment</th>
      </tr></thead>
      <tbody>{data.items.length === 0 ? <tr><td colSpan={10} className="khata-empty">No farmers match these filters.</td></tr> :
        data.items.map((row: any) => (
          <tr key={row.id} className="clickable" onClick={() => location.assign(`/finance/farmers/${row.id}/`)}>
            <td onClick={e => e.stopPropagation()}><input type="checkbox" aria-label={`Select ${row.name}`} checked={selected.includes(row.id)} onChange={() => toggle(row.id)}/></td>
            <td><a href={`/finance/farmers/${row.id}/`}>{row.ref}</a></td>
            <td><strong>{row.name}</strong></td>
            <td>{row.village}</td>
            <td className="num">{inr(row.net_billed)}</td>
            <td className="num">{inr(row.paid)}</td>
            <td className="num"><strong>{inr(row.outstanding)}</strong></td>
            <td className="num" style={{color: Number(row.overdue) > 0 ? 'var(--danger)' : undefined}}>{inr(row.overdue)}</td>
            <td><span className={badgeClass(row.credit.status)}>{row.credit.status === 'no_limit' ? 'No limit' : row.credit.status.replace('_', ' ')}</span></td>
            <td>{shortDate(row.last_payment_date)}</td>
          </tr>
        ))}</tbody>
    </table></div>
    <div className="khata-pager">
      <span>{data.total} farmers · Page {data.page} of {data.total_pages}</span>
      <div className="khata-toolbar">
        {data.has_prev && <a href={`?page=${data.page - 1}`}>Previous</a>}
        {data.has_next && <a href={`?page=${data.page + 1}`}>Next</a>}
      </div>
    </div>
  </section>
}

function InvoicesView({data}: {data: KhataPayload}) {
  const f = data.filters || {}
  const t = data.totals
  return <>
    <dl className="khata-kpis">
      <div className="khata-kpi"><dt>Matching Invoices</dt><dd>{t.count}</dd></div>
      <div className="khata-kpi"><dt>Net Billed</dt><dd>{inr(t.net_billed)}</dd></div>
      <div className="khata-kpi is-good"><dt>Valid Payments</dt><dd>{inr(t.paid)}</dd></div>
      <div className="khata-kpi is-warn"><dt>Outstanding</dt><dd>{inr(t.outstanding)}</dd></div>
      <div className="khata-kpi is-danger"><dt>Overdue</dt><dd>{inr(t.overdue)}</dd></div>
    </dl>
    <section className="khata-card">
      <form method="get" className="khata-filters">
        <label>Search<input name="q" defaultValue={f.q || ''} placeholder="Invoice, farmer, village"/></label>
        <label>Village<select name="village" defaultValue={f.village || ''}>
          <option value="">All villages</option>
          {data.villages.map((v: any) => <option key={v.id} value={v.id}>{v.name}</option>)}
        </select></label>
        <label>Status<select name="status" defaultValue={f.status || ''}>
          <option value="">All statuses</option>
          <option value="open">All open (unpaid/partial)</option>
          <option value="Unpaid">Unpaid</option>
          <option value="Partially paid">Partially paid</option>
          <option value="Paid">Paid</option>
          <option value="Written off">Written off</option>
          <option value="Cancelled">Cancelled</option>
        </select></label>
        <label>Overdue<select name="overdue" defaultValue={f.overdue || ''}>
          <option value="">Any</option>
          <option value="yes">Overdue only</option>
          <option value="no">Not yet due</option>
          <option value="no_due_date">No due date</option>
        </select></label>
        <label>Service<select name="service" defaultValue={f.service || ''}>
          <option value="">All services</option>
          <option value="rotavator">Rotavator</option>
          <option value="drill">Seed Drill</option>
          <option value="combine">Combine</option>
          <option value="reaper">Reaper</option>
          <option value="tool">Tool Rental</option>
          <option value="tool_late">Late Rental Charge</option>
          <option value="tool_damage">Damage Charge</option>
        </select></label>
        <label>From<input type="date" name="from" defaultValue={f.from || ''}/></label>
        <label>To<input type="date" name="to" defaultValue={f.to || ''}/></label>
        <label>Due From<input type="date" name="due_from" defaultValue={f.due_from || ''}/></label>
        <label>Due To<input type="date" name="due_to" defaultValue={f.due_to || ''}/></label>
        <label>Min Due<input type="number" step="0.01" name="min_due" defaultValue={f.min_due || ''} style={{width: 100}}/></label>
        <label>Max Due<input type="number" step="0.01" name="max_due" defaultValue={f.max_due || ''} style={{width: 100}}/></label>
        <button className="primary" type="submit">Filter</button>
        <a className="outline" href="/finance/invoices/">Reset</a>
      </form>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr>
          <th>Invoice</th><th>Farmer</th><th>Village</th><th>Service</th>
          <th>Invoice Date</th><th>Due Date</th>
          <th className="num">Amount</th><th className="num">Paid</th><th className="num">Outstanding</th>
          <th className="num">Days OD</th><th>Status</th>
        </tr></thead>
        <tbody>{data.items.length === 0 ? <tr><td colSpan={11} className="khata-empty">No invoices match these filters.</td></tr> :
          data.items.map((inv: any) => (
            <tr key={inv.id} className="clickable" onClick={() => location.assign(`/finance/invoices/${inv.id}/`)}>
              <td><a href={`/finance/invoices/${inv.id}/`}>{inv.invoice_number}</a></td>
              <td>{inv.farmer_name}</td>
              <td>{inv.village_name}</td>
              <td>{inv.service}</td>
              <td>{shortDate(inv.invoice_date)}</td>
              <td>{inv.due_date ? shortDate(inv.due_date) : <span className="muted">No due date</span>}</td>
              <td className="num">{inr(inv.net_billed)}</td>
              <td className="num">{inr(inv.paid)}</td>
              <td className="num"><strong>{inr(inv.outstanding)}</strong></td>
              <td className="num">{inv.is_overdue ? <strong style={{color: 'var(--danger)'}}>{inv.days_overdue}</strong> : '—'}</td>
              <td>
                <span className={badgeClass(inv.status)}>{inv.status}</span>
                {inv.is_overdue && <> <span className="khata-badge overdue">Overdue</span></>}
              </td>
            </tr>
          ))}</tbody>
      </table></div>
    </section>
  </>
}

function InvoiceDetailView({data, role}: {data: KhataPayload, role: string}) {
  const inv = data.invoice
  const cmd = useCommand()
  const [method, setMethod] = useState('cash')
  const [remLang, setRemLang] = useState(inv.farmer_language || 'hi')
  const [adjKind, setAdjKind] = useState('credit_note')

  function submitPay(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const payload: Record<string, string> = {amount: String(fd.get('amount')), method}
    if (method === 'upi') payload.reference = String(fd.get('reference') || '')
    void cmd.run(`/charges/${inv.id}/pay/`, payload, 'Payment recorded.')
  }
  function submitTerms(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    void cmd.run(`/requests/${inv.request_id}/terms/`, {
      due: String(fd.get('due')),
      term_type: String(fd.get('term_type')),
      note: String(fd.get('note') || ''),
      reason: String(fd.get('reason') || ''),
    }, 'Due date updated.')
  }
  function submitWriteOff(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    void cmd.run(`/finance/invoices/${inv.id}/write-off/`, {
      amount: String(fd.get('amount')),
      reason: String(fd.get('reason')),
      notes: String(fd.get('notes') || ''),
      approve_now: role === 'O' && fd.get('approve_now') === 'on',
    }, role === 'O' ? 'Write-off recorded.' : 'Write-off request submitted for Owner approval.')
  }
  function submitAdj(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const payload: Record<string, unknown> = {kind: adjKind, reason: String(fd.get('reason')), notes: String(fd.get('notes') || '')}
    if (adjKind === 'payment_reversal') payload.receipt_id = Number(fd.get('receipt_id'))
    else payload.amount = String(fd.get('amount'))
    void cmd.run(`/finance/invoices/${inv.id}/adjustments/`, payload, 'Adjustment recorded.')
  }

  return <>
    <p className="khata-crumbs"><a href="/finance/invoices/">← Invoices</a> / {inv.invoice_number}</p>
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}

    <section className="khata-card">
      <div className="khata-card-head">
        <div>
          <h2>{inv.invoice_number} · {inv.service}</h2>
          <p className="muted"><a href={`/finance/farmers/${inv.farmer_id}/`}>{inv.farmer_name}</a> · {inv.village_name} · Issued {shortDate(inv.invoice_date)}</p>
        </div>
        <div className="khata-toolbar">
          <span className={badgeClass(inv.status)}>{inv.status}</span>
          {inv.is_overdue && <span className="khata-badge overdue">Overdue · {inv.days_overdue} days</span>}
          <a className="outline" href={`/finance/invoices/${inv.id}/pdf/`}><Download size={14}/>Download PDF</a>
          {Number(inv.outstanding) > 0 && inv.status !== 'Cancelled' && inv.status !== 'Written off' && <>
            <select aria-label="Reminder language" value={remLang} onChange={e => setRemLang(e.target.value)} style={{minHeight: 34, padding: '0 8px', borderRadius: 8, border: '1px solid var(--line)'}}>
              <option value="hi">Hindi</option>
              <option value="en">English</option>
            </select>
            <button className="outline" disabled={cmd.busy} onClick={() => void cmd.run(`/finance/invoices/${inv.id}/remind/`, {language: remLang}, 'WhatsApp reminder queued.')}>
              <Send size={14}/>Send Reminder
            </button>
          </>}
        </div>
      </div>
      <dl className="khata-detail-grid">
        <div><dt>Original Amount</dt><dd>{inr(inv.original_amount)}</dd></div>
        <div><dt>Net Billed</dt><dd>{inr(inv.net_billed)}</dd></div>
        <div><dt>Valid Payments</dt><dd>{inr(inv.paid)}</dd></div>
        <div><dt>Written Off</dt><dd>{inr(inv.written_off)}</dd></div>
        <div><dt>Collectible Outstanding</dt><dd style={{color: Number(inv.outstanding) > 0 ? 'var(--danger)' : 'var(--green)'}}>{inr(inv.outstanding)}</dd></div>
        <div><dt>Due Date</dt><dd>{inv.due_date ? shortDate(inv.due_date) : 'No due date assigned'}</dd></div>
      </dl>
    </section>

    <div className="khata-grid">
      {Number(inv.outstanding) > 0 && <section className="khata-card">
        <h3>Record Payment</h3>
        <form onSubmit={submitPay} className="khata-form">
          <label>Amount (₹)<input name="amount" required pattern="[0-9]{1,14}\.[0-9]{2}" defaultValue={inv.outstanding}/></label>
          <label>Method<select value={method} onChange={e => setMethod(e.target.value)}>
            <option value="cash">Cash</option><option value="upi">UPI</option>
          </select></label>
          {method === 'upi' && <label>UPI Reference<input name="reference" required/></label>}
          <button className="primary" disabled={cmd.busy}>Record Payment</button>
        </form>
      </section>}

      {inv.request_id && Number(inv.outstanding) > 0 && <section className="khata-card">
        <h3>Payment Due Date</h3>
        <form onSubmit={submitTerms} className="khata-form">
          <label>Due Date<input type="date" name="due" required defaultValue={inv.due_date || ''}/></label>
          <label>Term Type<select name="term_type" defaultValue="custom">
            <option value="immediate">Immediate</option>
            <option value="deferred">Deferred</option>
            <option value="custom">Custom</option>
          </select></label>
          <label>Reason<input name="reason" maxLength={255} placeholder="Why due date changed"/></label>
          <label>Note<input name="note" maxLength={255}/></label>
          <button className="outline" disabled={cmd.busy}>Update Due Date</button>
        </form>
      </section>}
    </div>

    <div className="khata-grid">
      {Number(inv.outstanding) > 0 && <section className="khata-card">
        <h3>Bad Debt Write-Off</h3>
        <form onSubmit={submitWriteOff} className="khata-form">
          <label>Amount (₹)<input name="amount" required pattern="[0-9]{1,14}\.[0-9]{2}" max={inv.outstanding}/></label>
          <label>Mandatory Reason<input name="reason" required maxLength={255}/></label>
          <label>Notes<input name="notes" maxLength={500}/></label>
          {role === 'O' && <label style={{display: 'flex', gap: 6, alignItems: 'center'}}><input type="checkbox" name="approve_now" defaultChecked/>Approve immediately</label>}
          <button className="outline" disabled={cmd.busy}>{role === 'O' ? 'Record Write-Off' : 'Request Write-Off'}</button>
        </form>
      </section>}

      {role === 'O' && <section className="khata-card">
        <h3>Authorized Adjustment</h3>
        <form onSubmit={submitAdj} className="khata-form">
          <label>Kind<select value={adjKind} onChange={e => setAdjKind(e.target.value)}>
            <option value="credit_note">Credit Note</option>
            <option value="debit_adjustment">Debit Adjustment</option>
            <option value="payment_reversal">Payment Reversal</option>
          </select></label>
          {adjKind === 'payment_reversal' ? (
            <label>Receipt<select name="receipt_id" required>
              {inv.receipts.filter((r: any) => !r.reversed).map((r: any) => (
                <option key={r.id} value={r.id}>{r.reference} · {inr(r.amount)} ({r.method})</option>
              ))}
            </select></label>
          ) : (
            <label>Amount (₹)<input name="amount" required pattern="[0-9]{1,14}\.[0-9]{2}"/></label>
          )}
          <label>Reason<input name="reason" required maxLength={255}/></label>
          <button className="outline" disabled={cmd.busy}>Apply Adjustment</button>
        </form>
      </section>}
    </div>

    <section className="khata-card">
      <h3>Payment History</h3>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Receipt</th><th>Date</th><th>Method</th><th>Reference</th><th>Recorded By</th><th className="num">Amount</th><th>Status</th></tr></thead>
        <tbody>{inv.receipts.length === 0 ? <tr><td colSpan={7} className="khata-empty">No payments recorded.</td></tr> :
          inv.receipts.map((r: any) => (
            <tr key={r.id}>
              <td>{r.reference}</td><td>{shortDate(r.created_at)}</td><td>{r.method.replace('_', ' ')}</td>
              <td>{r.provider_reference || '—'}</td><td>{r.recorded_by}</td>
              <td className="num">{inr(r.amount)}</td>
              <td><span className={badgeClass(r.reversed ? 'reversed' : 'paid')}>{r.reversed ? 'Reversed' : 'Valid'}</span></td>
            </tr>
          ))}</tbody>
      </table></div>
    </section>

    <div className="khata-grid">
      <section className="khata-card">
        <h3>Adjustments &amp; Write-Offs</h3>
        <div className="khata-table-wrap"><table className="khata-table">
          <thead><tr><th>Ref</th><th>Type</th><th className="num">Amount</th><th>Reason</th><th>State</th></tr></thead>
          <tbody>{inv.adjustments.length === 0 ? <tr><td colSpan={5} className="khata-empty">No adjustments.</td></tr> :
            inv.adjustments.map((a: any) => (
              <tr key={a.id}><td>{a.reference}</td><td>{a.kind_label}</td><td className="num">{inr(a.amount)}</td><td className="wrap">{a.reason}</td><td><span className={badgeClass(a.state)}>{a.state}</span></td></tr>
            ))}</tbody>
        </table></div>
      </section>

      <section className="khata-card">
        <h3>Due-Date Change History</h3>
        <div className="khata-table-wrap"><table className="khata-table">
          <thead><tr><th>Previous</th><th>New Due</th><th>Type</th><th>Reason</th><th>By</th></tr></thead>
          <tbody>{inv.term_history.length === 0 ? <tr><td colSpan={5} className="khata-empty">No due-date changes recorded.</td></tr> :
            inv.term_history.map((h: any) => (
              <tr key={h.id}><td>{shortDate(h.previous_due)}</td><td>{shortDate(h.new_due)}</td><td>{h.term_type}</td><td className="wrap">{h.reason}</td><td>{h.actor}</td></tr>
            ))}</tbody>
        </table></div>
      </section>
    </div>

    <section className="khata-card">
      <h3>Reminder History</h3>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th>Lang</th><th className="num">Amount</th><th>Source</th><th>Status</th><th>Reason</th></tr></thead>
        <tbody>{inv.reminders.length === 0 ? <tr><td colSpan={6} className="khata-empty">No reminders for this invoice.</td></tr> :
          inv.reminders.map((r: any) => (
            <tr key={r.id}><td>{shortDate(r.created_at)}</td><td>{r.language.toUpperCase()}</td><td className="num">{inr(r.outstanding_amount)}</td><td>{r.source}</td><td><span className={badgeClass(r.status)}>{r.status}</span></td><td>{r.failure_reason || '—'}</td></tr>
          ))}</tbody>
      </table></div>
    </section>
  </>
}

function FarmerDetailView({data, role}: {data: KhataPayload, role: string}) {
  const l = data.ledger
  const f = l.farmer
  const s = l.summary
  const tab = data.tab || 'overview'
  const cmd = useCommand()
  const [remLang, setRemLang] = useState(f.language || 'hi')
  const tabs = [
    ['overview', 'Overview'],
    ['ledger', 'Financial Ledger'],
    ['invoices', `Invoices (${data.invoices.length})`],
    ['payments', `Payments (${data.payments.length})`],
    ['reminders', `Reminders (${data.reminders.length})`],
    ['credit', 'Credit Management'],
    ['write_offs', `Write-Off History (${data.write_offs.length})`],
  ]

  function submitCredit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const rawLimit = String(fd.get('limit_amount') || '').trim()
    void cmd.run(`/finance/farmers/${f.id}/credit-limit/`, {
      limit_amount: rawLimit === '' ? null : rawLimit,
      reason: String(fd.get('reason')),
      override_note: String(fd.get('override_note') || ''),
    }, 'Credit limit updated.')
  }

  return <>
    <p className="khata-crumbs"><a href="/finance/farmers/">← Farmer Accounts</a> / {f.name} ({f.ref})</p>
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}
    {s.credit.warning && <p className="khata-alert warn">{s.credit.warning}</p>}

    <section className="khata-card">
      <div className="khata-card-head">
        <div>
          <h2>{f.name} <span className="muted" style={{fontWeight: 500}}>· {f.ref}</span></h2>
          <p className="muted">{f.phone} · <a href={`/finance/villages/${f.village_id}/`}>{f.village}, {f.district}</a> · Preferred language: {f.language === 'hi' ? 'Hindi' : 'English'}</p>
        </div>
        <div className="khata-toolbar">
          <select aria-label="Reminder language" value={remLang} onChange={e => setRemLang(e.target.value)} style={{minHeight: 34, padding: '0 8px', borderRadius: 8, border: '1px solid var(--line)'}}>
            <option value="hi">Hindi</option>
            <option value="en">English</option>
          </select>
          <button className="outline" disabled={cmd.busy || Number(s.outstanding) <= 0} onClick={() => void cmd.run(`/finance/farmers/${f.id}/remind/`, {language: remLang}, 'Consolidated reminder queued.')}>
            <Send size={14}/>Send Reminder
          </button>
          <a className="outline" href={`/finance/farmers/${f.id}/statement/`}><Printer size={14}/>Statement</a>
          <a className="outline" href={`/finance/farmers/${f.id}/statement/csv/`}><Download size={14}/>CSV</a>
          <a className="outline" href={`/finance/farmers/${f.id}/statement/pdf/`}><Download size={14}/>PDF</a>
        </div>
      </div>

      <dl className="khata-kpis" style={{marginBottom: 0}}>
        <div className="khata-kpi"><dt>Original Charges</dt><dd>{inr(s.original_charges)}</dd><small>Adjustments: {inr(s.billing_adjustments)}</small></div>
        <div className="khata-kpi"><dt>Net Billed</dt><dd>{inr(s.net_billed)}</dd><small>{s.invoice_count} invoices</small></div>
        <div className="khata-kpi is-good"><dt>Valid Payments</dt><dd>{inr(s.valid_payments)}</dd><small>Reversals: {inr(s.reversals)}</small></div>
        <div className="khata-kpi is-warn"><dt>Outstanding</dt><dd>{inr(s.outstanding)}</dd><small>Written off: {inr(s.written_off)}</small></div>
        <div className="khata-kpi is-danger"><dt>Overdue</dt><dd>{inr(s.overdue)}</dd><small>{s.overdue_count} overdue invoices</small></div>
        <div className="khata-kpi"><dt>Credit Limit</dt><dd>{s.credit.limit_amount ? inr(s.credit.limit_amount) : 'None'}</dd><small>{s.credit.available ? `Available: ${inr(s.credit.available)}` : 'No restriction'}</small></div>
      </dl>
    </section>

    <nav className="khata-subtabs" aria-label="Farmer financial sections">
      {tabs.map(([k, label]) => <a key={k} href={`?tab=${k}`} aria-current={tab === k ? 'page' : undefined}>{label}</a>)}
    </nav>

    {tab === 'overview' && <div className="khata-grid">
      <section className="khata-card">
        <h3>Account Summary</h3>
        <dl className="khata-detail-grid">
          <div><dt>Unpaid Invoices</dt><dd>{s.unpaid_count}</dd></div>
          <div><dt>Partially Paid Invoices</dt><dd>{s.partial_count}</dd></div>
          <div><dt>Paid Invoices</dt><dd>{s.paid_count}</dd></div>
          <div><dt>Last Payment Date</dt><dd>{shortDate(s.last_payment_date)}</dd></div>
          <div><dt>Oldest Outstanding</dt><dd>{s.oldest_outstanding ? <a href={`/finance/invoices/${s.oldest_outstanding.id}/`}>{s.oldest_outstanding.invoice_number} ({inr(s.oldest_outstanding.outstanding)})</a> : 'None'}</dd></div>
          <div><dt>Unallocated Credits</dt><dd>{inr(s.unallocated_credit)}</dd></div>
        </dl>
      </section>
      <section className="khata-card">
        <h3>Refundable Security Deposits (Separate)</h3>
        <p className="muted" style={{marginBottom: 10}}>Deposits are tracked separately from ordinary receivables until applied to a charge.</p>
        <dl className="khata-detail-grid">
          <div><dt>Currently Held</dt><dd>{inr(l.deposits.held_total)}</dd></div>
          <div><dt>Refunded</dt><dd>{inr(l.deposits.refunded_total)}</dd></div>
          <div><dt>Damage Applied</dt><dd>{inr(l.deposits.damage_applied)}</dd></div>
        </dl>
      </section>
    </div>}

    {tab === 'ledger' && <section className="khata-card">
      <div className="khata-card-head">
        <h3>Digital Khata Ledger</h3>
        <form method="get" className="khata-filters" style={{margin: 0}}>
          <input type="hidden" name="tab" value="ledger"/>
          <label>From<input type="date" name="from" defaultValue={data.filters?.from || ''}/></label>
          <label>To<input type="date" name="to" defaultValue={data.filters?.to || ''}/></label>
          <button className="outline" type="submit">Filter</button>
        </form>
      </div>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr>
          <th>Date</th><th>Ref</th><th>Type</th><th>Description</th><th>Invoice</th>
          <th className="num">Debit</th><th className="num">Credit</th><th className="num">Balance</th>
          <th>Recorded By</th><th>Audit</th>
        </tr></thead>
        <tbody>
          <tr style={{background: '#f7faf8'}}><td colSpan={7}><strong>Opening Balance</strong></td><td className="num"><strong>{inr(l.opening_balance)}</strong></td><td colSpan={2}/></tr>
          {l.entries.length === 0 ? <tr><td colSpan={10} className="khata-empty">No ledger transactions in this period.</td></tr> :
            l.entries.map((e: any) => (
              <tr key={`${e.reference}-${e.audit_ref}`}>
                <td>{shortDate(e.effective_date)}</td>
                <td>{e.reference}</td>
                <td>{e.txn_type}</td>
                <td className="wrap">{e.description}</td>
                <td><a href={`/finance/invoices/${e.invoice_id}/`}>{e.invoice_number}</a></td>
                <td className="num">{Number(e.debit) > 0 ? inr(e.debit) : '—'}</td>
                <td className="num">{Number(e.credit) > 0 ? inr(e.credit) : '—'}</td>
                <td className="num"><strong>{inr(e.running_balance)}</strong></td>
                <td>{e.recorded_by}</td>
                <td><small>{e.audit_ref}</small></td>
              </tr>
            ))}
        </tbody>
        <tfoot><tr><td colSpan={5}>Closing Balance</td><td className="num">{inr(l.period_debits)}</td><td className="num">{inr(l.period_credits)}</td><td className="num">{inr(l.closing_balance)}</td><td colSpan={2}/></tr></tfoot>
      </table></div>
    </section>}

    {tab === 'invoices' && <section className="khata-card">
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Invoice</th><th>Service</th><th>Issued</th><th>Due</th><th className="num">Net Billed</th><th className="num">Paid</th><th className="num">Written Off</th><th className="num">Outstanding</th><th>Status</th></tr></thead>
        <tbody>{data.invoices.length === 0 ? <tr><td colSpan={9} className="khata-empty">No invoices.</td></tr> :
          data.invoices.map((inv: any) => (
            <tr key={inv.id} className="clickable" onClick={() => location.assign(`/finance/invoices/${inv.id}/`)}>
              <td><a href={`/finance/invoices/${inv.id}/`}>{inv.invoice_number}</a></td>
              <td>{inv.service}</td><td>{shortDate(inv.invoice_date)}</td>
              <td>{inv.due_date ? shortDate(inv.due_date) : 'No due date'}</td>
              <td className="num">{inr(inv.net_billed)}</td><td className="num">{inr(inv.paid)}</td>
              <td className="num">{inr(inv.written_off)}</td><td className="num"><strong>{inr(inv.outstanding)}</strong></td>
              <td><span className={badgeClass(inv.status)}>{inv.status}</span>{inv.is_overdue && <> <span className="khata-badge overdue">OD {inv.days_overdue}d</span></>}</td>
            </tr>
          ))}</tbody>
      </table></div>
    </section>}

    {tab === 'payments' && <section className="khata-card">
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Receipt</th><th>Invoice</th><th>Date</th><th>Method</th><th>Ref</th><th>By</th><th className="num">Amount</th><th>Status</th></tr></thead>
        <tbody>{data.payments.length === 0 ? <tr><td colSpan={8} className="khata-empty">No payments recorded.</td></tr> :
          data.payments.map((p: any) => (
            <tr key={p.id}><td>{p.reference}</td><td><a href={`/finance/invoices/${p.invoice_id}/`}>{p.invoice_number}</a></td><td>{shortDate(p.created_at)}</td><td>{p.method}</td><td>{p.provider_reference || '—'}</td><td>{p.recorded_by}</td><td className="num">{inr(p.amount)}</td><td><span className={badgeClass(p.reversed ? 'reversed' : 'paid')}>{p.reversed ? 'Reversed' : 'Valid'}</span></td></tr>
          ))}</tbody>
      </table></div>
    </section>}

    {tab === 'reminders' && <section className="khata-card">
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th>Invoice</th><th className="num">Amount</th><th>Lang</th><th>Type</th><th>Source</th><th>Status</th><th>Reason</th></tr></thead>
        <tbody>{data.reminders.length === 0 ? <tr><td colSpan={8} className="khata-empty">No reminders sent yet.</td></tr> :
          data.reminders.map((r: any) => (
            <tr key={r.id}><td>{shortDate(r.requested_at)}</td><td>{r.invoice_number}</td><td className="num">{inr(r.outstanding_amount)}</td><td>{r.language.toUpperCase()}</td><td>{r.reminder_type}</td><td>{r.source}</td><td><span className={badgeClass(r.status)}>{r.status}</span></td><td>{r.failure_reason || '—'}</td></tr>
          ))}</tbody>
      </table></div>
    </section>}

    {tab === 'credit' && <section className="khata-card">
      <h3>Credit Limit Configuration</h3>
      <dl className="khata-detail-grid" style={{marginBottom: 16}}>
        <div><dt>Configured Limit</dt><dd>{s.credit.limit_amount ? inr(s.credit.limit_amount) : 'No limit set'}</dd></div>
        <div><dt>Current Exposure</dt><dd>{inr(s.credit.exposure)}</dd></div>
        <div><dt>Available Credit</dt><dd>{s.credit.available ? inr(s.credit.available) : '—'}</dd></div>
        <div><dt>Utilization</dt><dd>{s.credit.utilization_pct ? `${s.credit.utilization_pct}%` : '—'}</dd></div>
      </dl>
      {role === 'O' && <form onSubmit={submitCredit} className="khata-form" style={{marginBottom: 18}}>
        <label>Credit Limit (₹, blank to clear)<input name="limit_amount" defaultValue={s.credit.limit_amount || ''} pattern="[0-9]{1,14}\.[0-9]{2}"/></label>
        <label>Mandatory Reason<input name="reason" required maxLength={255}/></label>
        <label>Override Note<input name="override_note" maxLength={255}/></label>
        <button className="primary" disabled={cmd.busy}>Save Credit Limit</button>
      </form>}
      <h4>Credit Limit History</h4>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th className="num">Previous</th><th className="num">New</th><th>Reason</th><th>By</th></tr></thead>
        <tbody>{data.credit_history.length === 0 ? <tr><td colSpan={5} className="khata-empty">No credit limit changes yet.</td></tr> :
          data.credit_history.map((h: any) => (
            <tr key={h.id}><td>{shortDate(h.created_at)}</td><td className="num">{h.previous_limit ? inr(h.previous_limit) : 'None'}</td><td className="num">{h.new_limit ? inr(h.new_limit) : 'None'}</td><td>{h.reason}</td><td>{h.actor}</td></tr>
          ))}</tbody>
      </table></div>
    </section>}

    {tab === 'write_offs' && <section className="khata-card">
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Ref</th><th>Invoice</th><th>Type</th><th className="num">Amount</th><th>Reason</th><th>Date</th><th>State</th></tr></thead>
        <tbody>{data.write_offs.length === 0 ? <tr><td colSpan={7} className="khata-empty">No adjustments or write-offs for this farmer.</td></tr> :
          data.write_offs.map((w: any) => (
            <tr key={w.id}><td>{w.reference}</td><td><a href={`/finance/invoices/${w.charge_id}/`}>{w.invoice_number}</a></td><td>{w.kind_label}</td><td className="num">{inr(w.amount)}</td><td className="wrap">{w.reason}</td><td>{shortDate(w.effective_date)}</td><td><span className={badgeClass(w.state)}>{w.state}</span></td></tr>
          ))}</tbody>
      </table></div>
    </section>}
  </>
}

function StatementView({data}: {data: KhataPayload}) {
  const l = data.ledger
  const f = l.farmer
  const office = data.office
  return <>
    <div className="khata-toolbar khata-no-print" style={{marginBottom: 14}}>
      <a className="outline" href={`/finance/farmers/${f.id}/`}>← Back to Khata</a>
      <form method="get" className="khata-filters" style={{margin: 0}}>
        <label>From<input type="date" name="from" defaultValue={data.filters?.from || ''}/></label>
        <label>To<input type="date" name="to" defaultValue={data.filters?.to || ''}/></label>
        <button className="outline" type="submit">Update Period</button>
      </form>
      <button className="primary" onClick={() => window.print()}><Printer size={14}/>Print / Save PDF</button>
      <a className="outline" href={`/finance/farmers/${f.id}/statement/pdf/${location.search}`}><Download size={14}/>PDF</a>
      <a className="outline" href={`/finance/farmers/${f.id}/statement/csv/${location.search}`}><Download size={14}/>CSV</a>
    </div>
    <article className="khata-statement-sheet">
      <div className="khata-statement-head">
        <div>
          <h2 style={{margin: 0, color: 'var(--green)'}}>{office.name}</h2>
          <p className="muted">{office.phone ? `Contact: ${office.phone}` : 'Agricultural Equipment Rentals'}</p>
          <p className="muted">Statement of Account (Digital Khata)</p>
        </div>
        <div style={{textAlign: 'right'}}>
          <strong>{f.name}</strong> ({f.ref})<br/>
          <span className="muted">{f.phone} · {f.village}, {f.district}</span><br/>
          <span className="muted">Period: {l.start || 'All history'} to {l.end || shortDate(l.generated_at)}</span><br/>
          <small className="muted">Generated: {shortDate(l.generated_at)}</small>
        </div>
      </div>

      <dl className="khata-kpis">
        <div className="khata-kpi"><dt>Opening Balance</dt><dd>{inr(l.opening_balance)}</dd></div>
        <div className="khata-kpi"><dt>Charges (Period)</dt><dd>{inr(l.period_charges)}</dd></div>
        <div className="khata-kpi is-good"><dt>Payments (Period)</dt><dd>{inr(l.period_payments)}</dd></div>
        <div className="khata-kpi"><dt>Write-Offs (Period)</dt><dd>{inr(l.period_write_offs)}</dd></div>
        <div className="khata-kpi is-warn"><dt>Closing Outstanding</dt><dd>{inr(l.closing_balance)}</dd></div>
      </dl>

      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th>Ref</th><th>Type</th><th>Description</th><th className="num">Debit</th><th className="num">Credit</th><th className="num">Running Balance</th></tr></thead>
        <tbody>
          <tr style={{background: '#f7faf8'}}><td colSpan={6}><strong>Opening Balance</strong></td><td className="num"><strong>{inr(l.opening_balance)}</strong></td></tr>
          {l.entries.length === 0 ? <tr><td colSpan={7} className="khata-empty">No transactions during this statement period.</td></tr> :
            l.entries.map((e: any) => (
              <tr key={`${e.reference}-${e.audit_ref}`}>
                <td>{shortDate(e.effective_date)}</td>
                <td>{e.reference}</td>
                <td>{e.txn_type}</td>
                <td className="wrap">{e.description}</td>
                <td className="num">{Number(e.debit) > 0 ? inr(e.debit) : '—'}</td>
                <td className="num">{Number(e.credit) > 0 ? inr(e.credit) : '—'}</td>
                <td className="num"><strong>{inr(e.running_balance)}</strong></td>
              </tr>
            ))}
        </tbody>
        <tfoot><tr><td colSpan={4}>Period Totals / Closing Balance</td><td className="num">{inr(l.period_debits)}</td><td className="num">{inr(l.period_credits)}</td><td className="num">{inr(l.closing_balance)}</td></tr></tfoot>
      </table></div>
      {Number(l.deposits.held_total) > 0 && <p className="muted" style={{marginTop: 12}}>Separate refundable tool security deposit held: {inr(l.deposits.held_total)} (excluded from receivables balance above).</p>}
    </article>
  </>
}

function VillagesView({data}: {data: KhataPayload}) {
  const f = data.filters || {}
  return <section className="khata-card">
    <div className="khata-card-head">
      <h2>Village-wise Outstanding Balances</h2>
      <div className="khata-toolbar">
        <a className="outline" href={`/finance/villages/csv/${location.search}`}><Download size={14}/>Export CSV</a>
      </div>
    </div>
    <form method="get" className="khata-filters">
      <label>Search<input name="q" defaultValue={f.q || ''} placeholder="Village or district"/></label>
      <label>From<input type="date" name="from" defaultValue={f.from || ''}/></label>
      <label>To<input type="date" name="to" defaultValue={f.to || ''}/></label>
      <button className="primary" type="submit">Apply</button>
    </form>
    <dl className="khata-kpis">
      <div className="khata-kpi"><dt>Total Net Billed</dt><dd>{inr(data.total_billed)}</dd></div>
      <div className="khata-kpi is-good"><dt>Total Collected</dt><dd>{inr(data.total_collected)}</dd></div>
      <div className="khata-kpi is-warn"><dt>Total Outstanding</dt><dd>{inr(data.total_outstanding)}</dd></div>
      <div className="khata-kpi is-danger"><dt>Total Overdue</dt><dd>{inr(data.total_overdue)}</dd></div>
    </dl>
    <div className="khata-table-wrap"><table className="khata-table">
      <thead><tr><th>Village</th><th className="num">Farmers</th><th className="num">With Dues</th><th className="num">Net Billed</th><th className="num">Paid</th><th className="num">Outstanding</th><th className="num">Overdue</th><th className="num">Coll. %</th><th>Oldest Invoice</th></tr></thead>
      <tbody>{data.villages.map((v: any) => (
        <tr key={v.id} className="clickable" onClick={() => location.assign(`/finance/villages/${v.id}/`)}>
          <td><a href={`/finance/villages/${v.id}/`}><strong>{v.name}</strong></a><small>{v.district}</small></td>
          <td className="num">{v.registered_farmers}</td>
          <td className="num">{v.farmers_with_dues}</td>
          <td className="num">{inr(v.net_billed)}</td>
          <td className="num">{inr(v.paid)}</td>
          <td className="num"><strong>{inr(v.outstanding)}</strong></td>
          <td className="num" style={{color: Number(v.overdue) > 0 ? 'var(--danger)' : undefined}}>{inr(v.overdue)}</td>
          <td className="num">{v.collection_pct}%</td>
          <td>{v.oldest_outstanding ? v.oldest_outstanding.invoice_number : '—'}</td>
        </tr>
      ))}</tbody>
    </table></div>
  </section>
}

function VillageDetailView({data}: {data: KhataPayload}) {
  const v = data.village
  const s = data.summary
  const cmd = useCommand()
  return <>
    <p className="khata-crumbs"><a href="/finance/villages/">← Village-wise Dues</a> / {v.name}</p>
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}
    <section className="khata-card">
      <div className="khata-card-head">
        <div><h2>{v.name}, {v.district}</h2><p className="muted">{s?.farmers_with_dues || 0} of {s?.registered_farmers || 0} farmers have outstanding dues</p></div>
        <button className="primary" disabled={cmd.busy} onClick={() => void cmd.run(`/finance/villages/${v.id}/remind/`, {}, 'Eligible village reminders processed.')}>
          <Send size={14}/>Send Village Reminders
        </button>
      </div>
      {s && <dl className="khata-kpis">
        <div className="khata-kpi"><dt>Net Billed</dt><dd>{inr(s.net_billed)}</dd></div>
        <div className="khata-kpi is-good"><dt>Collected</dt><dd>{inr(s.paid)}</dd></div>
        <div className="khata-kpi is-warn"><dt>Outstanding</dt><dd>{inr(s.outstanding)}</dd></div>
        <div className="khata-kpi is-danger"><dt>Overdue</dt><dd>{inr(s.overdue)}</dd></div>
      </dl>}
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Ref</th><th>Farmer</th><th className="num">Net Billed</th><th className="num">Paid</th><th className="num">Outstanding</th><th className="num">Overdue</th><th>Oldest Invoice</th></tr></thead>
        <tbody>{data.farmers.length === 0 ? <tr><td colSpan={7} className="khata-empty">No farmers in this village.</td></tr> :
          data.farmers.map((f: any) => (
            <tr key={f.id} className="clickable" onClick={() => location.assign(`/finance/farmers/${f.id}/`)}>
              <td>{f.ref}</td><td><a href={`/finance/farmers/${f.id}/`}><strong>{f.name}</strong></a></td>
              <td className="num">{inr(f.net_billed)}</td><td className="num">{inr(f.paid)}</td>
              <td className="num"><strong>{inr(f.outstanding)}</strong></td>
              <td className="num">{inr(f.overdue)}</td>
              <td>{f.oldest_outstanding ? f.oldest_outstanding.invoice_number : '—'}</td>
            </tr>
          ))}</tbody>
      </table></div>
    </section>
  </>
}

function AgeingView({data}: {data: KhataPayload}) {
  const f = data.filters || {}
  return <section className="khata-card khata-printable">
    <div className="khata-card-head">
      <div><h2>Receivables Ageing Report</h2><p className="muted">As of {shortDate(data.as_of)} · Reconciled: {data.reconciles ? 'Yes' : 'Check'}</p></div>
      <div className="khata-toolbar">
        <button className="outline" onClick={() => window.print()}><Printer size={14}/>Print</button>
        <a className="outline" href={`/finance/ageing/csv/${location.search}`}><Download size={14}/>Export CSV</a>
      </div>
    </div>
    <form method="get" className="khata-filters">
      <label>Group By<select name="group_by" defaultValue={data.group_by}>
        <option value="farmer">Farmer</option>
        <option value="village">Village</option>
        <option value="invoice">Invoice</option>
      </select></label>
      <label>Village<select name="village" defaultValue={f.village || ''}>
        <option value="">All villages</option>
        {data.villages.map((v: any) => <option key={v.id} value={v.id}>{v.name}</option>)}
      </select></label>
      <label>As of Date<input type="date" name="as_of" defaultValue={f.as_of || ''}/></label>
      <button className="primary" type="submit">Run Report</button>
    </form>
    <div className="khata-table-wrap"><table className="khata-table">
      <thead><tr>
        <th>{data.group_by}</th>
        {data.bucket_meta.map((b: any) => <th key={b.key} className="num">{b.label}</th>)}
        <th className="num">Total Due</th><th className="num">Overdue</th><th className="num">OD %</th>
      </tr></thead>
      <tbody>{data.rows.length === 0 ? <tr><td colSpan={data.bucket_meta.length + 4} className="khata-empty">No open receivables as of this date.</td></tr> :
        data.rows.map((r: any) => (
          <tr key={r.key}>
            <td><strong>{r.label}</strong><small>{r.sublabel}</small></td>
            {data.bucket_meta.map((b: any) => <td key={b.key} className="num">{Number(r.buckets[b.key]) > 0 ? inr(r.buckets[b.key]) : '—'}</td>)}
            <td className="num"><strong>{inr(r.outstanding)}</strong></td>
            <td className="num" style={{color: Number(r.overdue) > 0 ? 'var(--danger)' : undefined}}>{inr(r.overdue)}</td>
            <td className="num">{r.overdue_pct}%</td>
          </tr>
        ))}</tbody>
      <tfoot><tr>
        <td>TOTAL</td>
        {data.bucket_meta.map((b: any) => <td key={b.key} className="num">{inr(data.totals[b.key])}</td>)}
        <td className="num">{inr(data.total_outstanding)}</td>
        <td className="num">{inr(data.total_overdue)}</td>
        <td className="num">{data.overdue_pct}%</td>
      </tr></tfoot>
    </table></div>
  </section>
}

function RemindersView({data, role}: {data: KhataPayload, role: string}) {
  const p = data.policy
  const cmd = useCommand()
  function savePolicy(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const defDays = String(fd.get('default_payment_days') || '').trim()
    void cmd.run('/finance/reminders/policy/', {
      enabled: fd.get('enabled') === 'on',
      default_payment_days: defDays === '' ? null : Number(defDays),
      days_before_due: Number(fd.get('days_before_due')),
      remind_on_due: fd.get('remind_on_due') === 'on',
      days_after_due: Number(fd.get('days_after_due')),
      overdue_interval_days: Number(fd.get('overdue_interval_days')),
      min_interval_hours: Number(fd.get('min_interval_hours')),
      max_attempts_per_invoice: Number(fd.get('max_attempts_per_invoice')),
      preferred_language: String(fd.get('preferred_language')),
    }, 'Reminder policy updated.')
  }
  return <>
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}
    {role === 'O' && <section className="khata-card">
      <div className="khata-card-head"><h3>Automated Reminder Policy</h3><span className={badgeClass(p.enabled ? 'approved' : 'skipped')}>{p.enabled ? 'Enabled' : 'Disabled'}</span></div>
      <form onSubmit={savePolicy} className="khata-form">
        <label style={{display: 'flex', gap: 6, alignItems: 'center'}}><input type="checkbox" name="enabled" defaultChecked={p.enabled}/>Enable automated reminders</label>
        <label>Default Payment Days (blank=none)<input type="number" min={0} max={365} name="default_payment_days" defaultValue={p.default_payment_days ?? ''}/></label>
        <label>Days Before Due<input type="number" min={0} max={60} name="days_before_due" defaultValue={p.days_before_due}/></label>
        <label style={{display: 'flex', gap: 6, alignItems: 'center'}}><input type="checkbox" name="remind_on_due" defaultChecked={p.remind_on_due}/>Remind on due date</label>
        <label>Days After Due<input type="number" min={0} max={60} name="days_after_due" defaultValue={p.days_after_due}/></label>
        <label>Overdue Repeat (days)<input type="number" min={1} max={90} name="overdue_interval_days" defaultValue={p.overdue_interval_days}/></label>
        <label>Min Interval (hours)<input type="number" min={0} max={720} name="min_interval_hours" defaultValue={p.min_interval_hours}/></label>
        <label>Max Attempts/Invoice<input type="number" min={1} max={50} name="max_attempts_per_invoice" defaultValue={p.max_attempts_per_invoice}/></label>
        <label>Language<select name="preferred_language" defaultValue={p.preferred_language}>
          <option value="auto">Farmer preference</option><option value="hi">Hindi</option><option value="en">English</option>
        </select></label>
        <button className="primary" disabled={cmd.busy}>Save Policy</button>
      </form>
      <p className="muted" style={{marginTop: 10}}>Scheduler command: <code>python manage.py send_payment_reminders</code> (supports <code>--dry-run</code>). Delivery stays disabled until enabled above and executed by cron/timer.</p>
    </section>}
    <section className="khata-card">
      <h3>Reminder History</h3>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th>Farmer</th><th>Invoice</th><th className="num">Amount</th><th>Lang</th><th>Type</th><th>Source</th><th>By</th><th>Status</th><th>Message</th></tr></thead>
        <tbody>{data.items.length === 0 ? <tr><td colSpan={10} className="khata-empty">No reminders recorded yet.</td></tr> :
          data.items.map((r: any) => (
            <tr key={r.id}>
              <td>{shortDate(r.requested_at)}</td>
              <td><a href={`/finance/farmers/${r.farmer_id}/`}>{r.farmer_name}</a></td>
              <td>{r.charge_id ? <a href={`/finance/invoices/${r.charge_id}/`}>{r.invoice_number}</a> : 'Consolidated'}</td>
              <td className="num">{inr(r.outstanding_amount)}</td>
              <td>{r.language.toUpperCase()}</td>
              <td>{r.reminder_type}</td>
              <td>{r.source}</td>
              <td>{r.initiating_user}</td>
              <td><span className={badgeClass(r.status)}>{r.status}</span>{r.failure_reason && <small>{r.failure_reason}</small>}</td>
              <td className="wrap"><small>{r.body}</small></td>
            </tr>
          ))}</tbody>
      </table></div>
    </section>
  </>
}

function CreditView({data}: {data: KhataPayload}) {
  return <>
    <section className="khata-card">
      <h3>Farmer Credit Exposure</h3>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Farmer</th><th>Village</th><th className="num">Limit</th><th className="num">Exposure</th><th className="num">Available</th><th className="num">Util. %</th><th>Status</th></tr></thead>
        <tbody>{data.farmers.map((f: any) => (
          <tr key={f.id} className="clickable" onClick={() => location.assign(`/finance/farmers/${f.id}/?tab=credit`)}>
            <td><a href={`/finance/farmers/${f.id}/?tab=credit`}><strong>{f.name}</strong></a></td>
            <td>{f.village}</td>
            <td className="num">{f.credit.limit_amount ? inr(f.credit.limit_amount) : '—'}</td>
            <td className="num">{inr(f.credit.exposure)}</td>
            <td className="num">{f.credit.available ? inr(f.credit.available) : '—'}</td>
            <td className="num">{f.credit.utilization_pct ? `${f.credit.utilization_pct}%` : '—'}</td>
            <td><span className={badgeClass(f.credit.status)}>{f.credit.status === 'no_limit' ? 'No limit' : f.credit.status.replace('_', ' ')}</span></td>
          </tr>
        ))}</tbody>
      </table></div>
    </section>
    <section className="khata-card">
      <h3>Recent Credit Limit Changes</h3>
      <div className="khata-table-wrap"><table className="khata-table">
        <thead><tr><th>Date</th><th>Farmer</th><th className="num">Previous</th><th className="num">New</th><th>Reason</th><th>By</th></tr></thead>
        <tbody>{data.history.length === 0 ? <tr><td colSpan={6} className="khata-empty">No credit limit changes yet.</td></tr> :
          data.history.map((h: any) => (
            <tr key={h.id}><td>{shortDate(h.created_at)}</td><td>{h.farmer_name}</td><td className="num">{h.previous_limit ? inr(h.previous_limit) : 'None'}</td><td className="num">{h.new_limit ? inr(h.new_limit) : 'None'}</td><td>{h.reason}</td><td>{h.actor}</td></tr>
          ))}</tbody>
      </table></div>
    </section>
  </>
}

function WriteOffsView({data, role}: {data: KhataPayload, role: string}) {
  const cmd = useCommand()
  return <section className="khata-card">
    <div className="khata-card-head"><h3>Write-Offs &amp; Operational Adjustments</h3></div>
    <p className="muted" style={{marginBottom: 12}}>Write-offs are recorded as operational receivables adjustments and are never counted as payments. To request a new write-off, open the invoice detail page.</p>
    {cmd.error && <p className="khata-alert error">{cmd.error}</p>}
    {cmd.ok && <p className="khata-alert ok">{cmd.ok}</p>}
    <div className="khata-table-wrap"><table className="khata-table">
      <thead><tr><th>Ref</th><th>Invoice</th><th>Farmer</th><th>Type</th><th className="num">Amount</th><th>Effective</th><th>Reason</th><th>State</th><th>Actions</th></tr></thead>
      <tbody>{data.items.length === 0 ? <tr><td colSpan={9} className="khata-empty">No write-offs or adjustments recorded.</td></tr> :
        data.items.map((w: any) => (
          <tr key={w.id}>
            <td>{w.reference}</td>
            <td><a href={`/finance/invoices/${w.charge_id}/`}>{w.invoice_number}</a></td>
            <td>{w.farmer_name}</td>
            <td>{w.kind_label}</td>
            <td className="num">{inr(w.amount)}</td>
            <td>{shortDate(w.effective_date)}</td>
            <td className="wrap">{w.reason}</td>
            <td><span className={badgeClass(w.state)}>{w.state}</span></td>
            <td>
              {role === 'O' && w.kind === 'write_off' && w.state === 'pending' && <div className="khata-toolbar">
                <button className="primary" disabled={cmd.busy} onClick={() => void cmd.run(`/finance/adjustments/${w.id}/approve/`, {}, 'Write-off approved.')}>Approve</button>
                <button className="outline" disabled={cmd.busy} onClick={() => void cmd.run(`/finance/adjustments/${w.id}/reject/`, {}, 'Write-off rejected.')}>Reject</button>
              </div>}
              {role === 'O' && w.kind === 'write_off' && w.state === 'approved' && (
                <button className="outline" disabled={cmd.busy} onClick={() => {
                  const reason = prompt('Reason for reversing this write-off:')
                  if (reason) void cmd.run(`/finance/adjustments/${w.id}/reverse/`, {reason}, 'Write-off reversed.')
                }}>Reverse</button>
              )}
            </td>
          </tr>
        ))}</tbody>
    </table></div>
  </section>
}

export function Khata({data, role, username}: {data: KhataPayload, role: 'O' | 'D' | 'F', username: string}) {
  const titles: Record<string, [string, string]> = {
    overview: ['overview', 'Receivables Overview'],
    farmers: ['farmers', 'Farmer Accounts'],
    farmer_detail: ['farmers', 'Farmer Financial Profile'],
    statement: ['farmers', 'Account Statement'],
    invoices: ['invoices', 'Outstanding Invoices'],
    invoice_detail: ['invoices', 'Invoice Details'],
    villages: ['villages', 'Village-wise Dues'],
    village_detail: ['villages', 'Village Receivables'],
    ageing: ['ageing', 'Receivables Ageing Report'],
    reminders: ['reminders', 'Reminder History'],
    credit: ['credit', 'Credit Management'],
    write_offs: ['write_offs', 'Write-Offs & Adjustments'],
  }
  const [activeTab, title] = titles[data.view] || ['overview', 'Finance & Khata']
  return <KhataShell role={role} username={username} activeTab={activeTab} title={title}>
    {data.view === 'overview' && <OverviewView data={data}/>}
    {data.view === 'farmers' && <FarmersView data={data}/>}
    {data.view === 'farmer_detail' && <FarmerDetailView data={data} role={role}/>}
    {data.view === 'statement' && <StatementView data={data}/>}
    {data.view === 'invoices' && <InvoicesView data={data}/>}
    {data.view === 'invoice_detail' && <InvoiceDetailView data={data} role={role}/>}
    {data.view === 'villages' && <VillagesView data={data}/>}
    {data.view === 'village_detail' && <VillageDetailView data={data}/>}
    {data.view === 'ageing' && <AgeingView data={data}/>}
    {data.view === 'reminders' && <RemindersView data={data} role={role}/>}
    {data.view === 'credit' && <CreditView data={data}/>}
    {data.view === 'write_offs' && <WriteOffsView data={data} role={role}/>}
  </KhataShell>
}
