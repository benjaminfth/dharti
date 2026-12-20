import {useMemo, useState} from 'react'
import {
  Activity,
  AlertCircle,
  BookOpen,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Download,
  IndianRupee,
  LayoutGrid,
  MessageSquare,
  Percent,
  Printer,
  Receipt,
  RotateCcw,
  Search,
  Settings as SettingsIcon,
  Tractor,
  TrendingUp,
  UserCheck,
  Users,
  Wallet,
  Wrench,
} from 'lucide-react'
import {csrf, jsonCommand, RequestError} from './api'
import {inr} from './Statement'
import './billing.css'
import './owner-report.css'

type MachineRow = {
  machine: number
  machine_pk: number | null
  code: string
  name: string
  kind: string
  category: string
  active: boolean
  down: boolean
  billed: string
  receipts: string
  fuel: string
  service: string
  cost: string
  wages: string
  contribution: string
  margin_pct: string | null
  busy: string
  available: string
  busy_share: string | null
  attachment_busy: string
}

type SeriesPoint = {
  label: string
  billed: string
  receipts: string
  cost: string
  wages: string
  contribution: string
}

type VillageReceivable = {
  id: number | null
  name: string
  farmers_with_dues: number
  outstanding: string
  overdue: string
  collection_pct: string
}

type ActivityRow = {
  ref: string
  date: string
  type: string
  party: string
  description: string
  amount: string
  status: string
  href: string
}

export type OwnerData = {
  period: 'today' | 'week' | 'month' | 'season' | 'custom'
  season: string | null
  from: string
  to: string
  currency: string
  business_name?: string
  test_mode?: boolean
  items: MachineRow[]
  totals: {
    billed: string
    receipts: string
    cost: string
    wages: string
    contribution: string
  }
  kpis?: {
    billed: string
    receipts: string
    fuel: string
    service: string
    cost: string
    wages: string
    contribution: string
    margin_pct: string | null
    utilization_pct: string | null
    outstanding: string
    overdue: string
    overdue_count: number
    farmers_with_dues: number
  }
  villages: {name: string; due: string}[]
  village_receivables?: VillageReceivable[]
  unpaid_wages: {id: number; amount: string; operator: string}[]
  obligations?: {
    unpaid_wages_count: number
    unpaid_wages_total: string
    pending_deposits_count: number
    pending_deposits_total: string
    emi_available: boolean
    subsidy_available: boolean
  }
  analytics?: {
    series: SeriesPoint[]
    cost_breakdown: {label: string; amount: string}[]
    collection_performance: {
      period_collected: string
      period_invoiced: string
      period_allocated_paid: string
      period_outstanding: string
      period_overdue: string
      period_collection_pct: string
      total_outstanding: string
      total_overdue: string
    }
    revenue_by_type: {label: string; amount: string}[]
  }
  recent_activity?: ActivityRow[]
}

function WagePay({id}: {id: number}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState<null | (() => Promise<unknown>)>(null)
  async function send(command: () => Promise<unknown>) {
    setBusy(true)
    try {
      await command()
      location.reload()
    } catch (e) {
      setError(e instanceof RequestError ? e.message : 'Outcome unknown. Retry the same settlement.')
      if (!(e instanceof RequestError) || e.status >= 500) setRetry(() => command)
      setBusy(false)
    }
  }
  return (
    <span className="wage-action">
      <button className="erp-btn-sm" disabled={busy || !!retry} onClick={() => void send(jsonCommand('/wages/' + id + '/pay/', {}))}>
        Mark paid
      </button>
      {retry && (
        <button className="erp-btn-sm" onClick={() => void send(retry)}>
          Retry
        </button>
      )}
      {error && <span className="erp-err" role="alert">{error}</span>}
    </span>
  )
}

function RevenueCostChart({series}: {series: SeriesPoint[]}) {
  const maxVal = Math.max(
    1,
    ...series.flatMap(s => [Number(s.billed), Number(s.receipts), Number(s.cost) + Number(s.wages), Math.max(0, Number(s.contribution))]),
  )
  const visible = series.slice(-14)
  if (visible.length === 0) {
    return <p className="erp-empty">No period activity recorded for this range.</p>
  }
  const w = 640
  const h = 210
  const padL = 44
  const padB = 28
  const plotW = w - padL - 12
  const plotH = h - padB - 14
  const slotW = plotW / visible.length
  const barW = Math.min(12, Math.max(4, (slotW - 10) / 4))

  return (
    <div className="erp-chart-wrap">
      <svg viewBox={`0 0 ${w} ${h}`} className="erp-svg-chart" role="img" aria-label="Revenue and operating costs comparison">
        {[0, 0.25, 0.5, 0.75, 1].map(frac => {
          const y = 14 + plotH * (1 - frac)
          const val = Math.round(maxVal * frac)
          return (
            <g key={frac}>
              <line x1={padL} y1={y} x2={w - 8} y2={y} stroke="#e3ebe5" strokeWidth={1} />
              <text x={padL - 6} y={y + 3} textAnchor="end" fontSize="9.5" fill="#64746a">
                {val >= 1000 ? `${(val / 1000).toFixed(val >= 10000 ? 0 : 1)}k` : val}
              </text>
            </g>
          )
        })}
        {visible.map((pt, idx) => {
          const x0 = padL + idx * slotW + (slotW - barW * 4 - 6) / 2
          const bars = [
            {val: Number(pt.billed), color: '#164b38', label: 'Billed'},
            {val: Number(pt.receipts), color: '#2e7d5b', label: 'Collected'},
            {val: Number(pt.cost) + Number(pt.wages), color: '#d97706', label: 'Cost + Wages'},
            {val: Math.max(0, Number(pt.contribution)), color: '#0f766e', label: 'Contribution'},
          ]
          return (
            <g key={pt.label}>
              {bars.map((b, bi) => {
                const bh = Math.max(0, (b.val / maxVal) * plotH)
                const x = x0 + bi * (barW + 2)
                const y = 14 + plotH - bh
                return (
                  <rect key={bi} x={x} y={y} width={barW} height={bh} rx={2} fill={b.color}>
                    <title>{`${pt.label} · ${b.label}: ${inr(b.val.toFixed(2))}`}</title>
                  </rect>
                )
              })}
              <text x={padL + idx * slotW + slotW / 2} y={h - 8} textAnchor="middle" fontSize="9.5" fill="#4b5c53">
                {pt.label}
              </text>
            </g>
          )
        })}
      </svg>
      <div className="erp-legend">
        <span><i style={{background: '#164b38'}} />Billed</span>
        <span><i style={{background: '#2e7d5b'}} />Collected</span>
        <span><i style={{background: '#d97706'}} />Costs &amp; Wages</span>
        <span><i style={{background: '#0f766e'}} />Contribution</span>
      </div>
    </div>
  )
}

function CostDonutChart({items}: {items: {label: string; amount: string}[]}) {
  const palette = ['#164b38', '#2f6f4e', '#d97706', '#64748b']
  const total = items.reduce((acc, i) => acc + Number(i.amount), 0)
  if (total <= 0) {
    return <p className="erp-empty">No operating expenses recorded in this period.</p>
  }
  const r = 46
  const c = 2 * Math.PI * r
  let offset = 0
  return (
    <div className="erp-donut-row">
      <svg viewBox="0 0 120 120" className="erp-donut" role="img" aria-label="Operating cost breakdown">
        <circle cx="60" cy="60" r={r} fill="none" stroke="#eef2ef" strokeWidth="16" />
        {items.map((item, idx) => {
          const val = Number(item.amount)
          if (val <= 0) return null
          const dash = (val / total) * c
          const el = (
            <circle
              key={item.label}
              cx="60"
              cy="60"
              r={r}
              fill="none"
              stroke={palette[idx % palette.length]}
              strokeWidth="16"
              strokeDasharray={`${dash} ${c - dash}`}
              strokeDashoffset={-offset}
              transform="rotate(-90 60 60)"
            />
          )
          offset += dash
          return el
        })}
        <text x="60" y="57" textAnchor="middle" fontSize="9.5" fill="#64746a">Total</text>
        <text x="60" y="70" textAnchor="middle" fontSize="11" fontWeight="700" fill="#18241e">
          {inr(total.toFixed(2))}
        </text>
      </svg>
      <ul className="erp-breakdown-list">
        {items.map((item, idx) => {
          const val = Number(item.amount)
          const pct = ((val / total) * 100).toFixed(1)
          return (
            <li key={item.label}>
              <span><i style={{background: palette[idx % palette.length]}} />{item.label}</span>
              <strong>{inr(item.amount)} <small>({pct}%)</small></strong>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function OwnerReport({data}: {data: OwnerData}) {
  const todayIso = new Date().toISOString().slice(0, 10)
  const fromDate = data.from.slice(0, 10)
  const toDate = data.to.slice(0, 10)
  const season = data.season || String(new Date().getFullYear())
  const exportQuery =
    '?period=' +
    data.period +
    (data.period === 'season' ? '&season=' + season : '') +
    (data.period === 'custom' ? `&from=${fromDate}&to=${toDate}` : '')

  const localTime = (value: string) =>
    new Date(value).toLocaleString('en-GB', {timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short'})

  // Machine table filters, sorting & pagination
  const [search, setSearch] = useState('')
  const [catFilter, setCatFilter] = useState('all')
  const [activeOnly, setActiveOnly] = useState(false)
  const [hideZero, setHideZero] = useState(false)
  const [sortBy, setSortBy] = useState<'code' | 'billed' | 'cost' | 'contribution' | 'utilization'>('billed')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(1)
  const pageSize = 15

  const categories = useMemo(
    () => Array.from(new Set(data.items.map(i => i.category))).sort(),
    [data.items],
  )

  const filteredMachines = useMemo(() => {
    const q = search.trim().toLowerCase()
    const list = data.items.filter(row => {
      if (q && !row.code.toLowerCase().includes(q) && !row.name.toLowerCase().includes(q)) return false
      if (catFilter !== 'all' && row.category !== catFilter) return false
      if (activeOnly && !row.active) return false
      if (
        hideZero &&
        Number(row.billed) === 0 &&
        Number(row.receipts) === 0 &&
        Number(row.cost) === 0 &&
        Number(row.wages) === 0 &&
        Number(row.busy) === 0
      ) {
        return false
      }
      return true
    })
    list.sort((a, b) => {
      let cmp = 0
      if (sortBy === 'code') cmp = a.code.localeCompare(b.code)
      else if (sortBy === 'billed') cmp = Number(a.billed) - Number(b.billed)
      else if (sortBy === 'cost') cmp = Number(a.cost) + Number(a.wages) - (Number(b.cost) + Number(b.wages))
      else if (sortBy === 'contribution') cmp = Number(a.contribution) - Number(b.contribution)
      else cmp = Number(a.busy_share || -1) - Number(b.busy_share || -1)
      return sortDir === 'asc' ? cmp : -cmp
    })
    return list
  }, [data.items, search, catFilter, activeOnly, hideZero, sortBy, sortDir])

  const totalPages = Math.max(1, Math.ceil(filteredMachines.length / pageSize))
  const safePage = Math.min(page, totalPages)
  const pagedMachines = filteredMachines.slice((safePage - 1) * pageSize, safePage * pageSize)

  const kpis = data.kpis
  const contribNum = Number(data.totals.contribution)
  const coll = data.analytics?.collection_performance
  const revTypes = data.analytics?.revenue_by_type || []
  const maxRevType = Math.max(1, ...revTypes.map(r => Number(r.amount)))
  const villageRows = data.village_receivables || []
  const obligations = data.obligations
  const recent = data.recent_activity || []

  function toggleSort(col: typeof sortBy) {
    if (sortBy === col) setSortDir(d => (d === 'asc' ? 'desc' : 'asc'))
    else {
      setSortBy(col)
      setSortDir(col === 'code' ? 'asc' : 'desc')
    }
    setPage(1)
  }

  return (
    <div className="shell owner-shell">
      <aside className="owner-sidebar">
        <div className="logo">
          <a className="brand" href="/owner/">Dharti</a>
        </div>
        <nav aria-label="Workspace">
          <a href="/owner/"><LayoutGrid />Overview</a>
          <a href="/owner/finances/" aria-current="page"><Wallet />Finance Overview</a>
          <a href="/owner/dispatch/"><CalendarDays />Dispatch overview</a>
          <a href="/finance/"><BookOpen />Finance &amp; Khata</a>
          <a href="/bills/"><Receipt />Farmer bills</a>
          <a href="/board/farmers/"><Users />Farmers</a>
          <a href="/board/farmer-registrations/"><UserCheck />Farmer registrations</a>
          <a href="/messages/"><MessageSquare />Messages</a>
          <a href="/collections/"><IndianRupee />Collections</a>
          <a href="/tools/"><Wrench />Tool counter</a>
          <a href="/fleet/"><Tractor />Fleet</a>
          <a href="/settings/"><SettingsIcon />Settings</a>
        </nav>
        <div className="owner-sidebar-footer">
          <span>Owner workspace</span>
          <form method="post" action="/logout/">
            <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
            <button className="outline">Sign out</button>
          </form>
        </div>
      </aside>

      <div className="workspace billing owner-report">
        <header className="owner-header">
          <span className="muted">
            <a href="/owner/">Overview</a> / Finance Overview
          </span>
          <div className="erp-header-actions">
            {data.test_mode && <span className="erp-badge warn">Test Mode</span>}
            <a className="outline" href="/finance/">Open Digital Khata</a>
          </div>
        </header>

        <main className="erp-main">
          <div className="erp-page-head">
            <div>
              <h1>Finance Overview</h1>
              <p className="muted">
                {data.business_name || 'Dharti Agri Rentals'} · Period flows &amp; point-in-time balances ·{' '}
                <strong>{localTime(data.from)}</strong> to <strong>{localTime(data.to)} IST</strong>
              </p>
            </div>
            <div className="erp-head-btns">
              <a className="outline" href={'/export/' + exportQuery}>
                <Download size={15} />Download CSV
              </a>
              <button className="outline" type="button" onClick={() => window.print()}>
                <Printer size={15} />Print Report
              </button>
            </div>
          </div>

          <section className="erp-filter-bar" aria-label="Report period">
            <div className="erp-period-pills">
              <a href="?period=today" aria-current={data.period === 'today' ? 'page' : undefined}>Today</a>
              <a href="?period=week" aria-current={data.period === 'week' ? 'page' : undefined}>This Week</a>
              <a href="?period=month" aria-current={data.period === 'month' ? 'page' : undefined}>This Month</a>
              <a href={`?period=season&season=${season}`} aria-current={data.period === 'season' ? 'page' : undefined}>
                This Season
              </a>
            </div>
            <form method="get" className="erp-inline-form">
              <input type="hidden" name="period" value="season" />
              <label>
                Season (Jun)
                <input name="season" inputMode="numeric" pattern="[0-9]{4}" required defaultValue={season} />
              </label>
              <button className="outline" type="submit">Apply Season</button>
            </form>
            <form method="get" className="erp-inline-form">
              <input type="hidden" name="period" value="custom" />
              <label>
                From
                <input type="date" name="from" max={todayIso} defaultValue={fromDate} required />
              </label>
              <label>
                To
                <input type="date" name="to" max={todayIso} defaultValue={toDate} required />
              </label>
              <button className="outline" type="submit">Apply Range</button>
            </form>
            <a className="erp-reset-link" href="?period=today">
              <RotateCcw size={14} />Reset
            </a>
          </section>

          <section className="erp-kpi-grid" aria-label="Financial KPIs">
            <a className="erp-kpi" href="/finance/invoices/">
              <div className="erp-kpi-top">
                <span>Total Billed Revenue</span>
                <Receipt size={16} />
              </div>
              <strong>{inr(data.totals.billed)}</strong>
              <small>Period earned hire &amp; tool charges</small>
            </a>
            <a className="erp-kpi is-positive" href="/collections/">
              <div className="erp-kpi-top">
                <span>Payments Collected</span>
                <IndianRupee size={16} />
              </div>
              <strong>{inr(data.totals.receipts)}</strong>
              <small>Cash, UPI &amp; Razorpay in period</small>
            </a>
            <a className={`erp-kpi ${Number(kpis?.overdue || 0) > 0 ? 'is-danger' : ''}`} href="/finance/">
              <div className="erp-kpi-top">
                <span>Outstanding Receivables</span>
                <Wallet size={16} />
              </div>
              <strong>{inr(kpis?.outstanding || '0.00')}</strong>
              <small>
                {Number(kpis?.overdue || 0) > 0
                  ? `${inr(kpis?.overdue || '0.00')} overdue (${kpis?.overdue_count || 0} inv)`
                  : `${kpis?.farmers_with_dues || 0} farmers with open dues`}
              </small>
            </a>
            <a className="erp-kpi" href="/fleet/">
              <div className="erp-kpi-top">
                <span>Operating Costs</span>
                <Wrench size={16} />
              </div>
              <strong>{inr(data.totals.cost)}</strong>
              <small>
                Diesel {inr(kpis?.fuel || '0.00')} · Maint. {inr(kpis?.service || '0.00')}
              </small>
            </a>
            <a className="erp-kpi" href="#obligations">
              <div className="erp-kpi-top">
                <span>Accrued Operator Wages</span>
                <Users size={16} />
              </div>
              <strong>{inr(data.totals.wages)}</strong>
              <small>{obligations?.unpaid_wages_count || 0} unpaid wage entries</small>
            </a>
            <a className={`erp-kpi ${contribNum >= 0 ? 'is-positive' : 'is-danger'}`} href="#performance">
              <div className="erp-kpi-top">
                <span>Operating Contribution</span>
                <TrendingUp size={16} />
              </div>
              <strong>{inr(data.totals.contribution)}</strong>
              <small>Billed minus costs &amp; accrued wages</small>
            </a>
            <a className={`erp-kpi ${contribNum >= 0 ? 'is-positive' : 'is-danger'}`} href="#performance">
              <div className="erp-kpi-top">
                <span>Contribution Margin</span>
                <Percent size={16} />
              </div>
              <strong>{kpis?.margin_pct ? `${kpis.margin_pct}%` : '—'}</strong>
              <small>Operating contribution / billed</small>
            </a>
            <a className="erp-kpi" href="/fleet/">
              <div className="erp-kpi-top">
                <span>Fleet Utilization</span>
                <Tractor size={16} />
              </div>
              <strong>{kpis?.utilization_pct ? `${kpis.utilization_pct}%` : '—'}</strong>
              <small>Active machine busy / available hrs</small>
            </a>
          </section>

          <section className="erp-analytics-grid">
            <div className="erp-card">
              <div className="erp-card-head">
                <h2>Revenue &amp; Operating Costs</h2>
                <span className="muted">Period trend ({data.period})</span>
              </div>
              <RevenueCostChart series={data.analytics?.series || []} />
            </div>

            <div className="erp-card">
              <div className="erp-card-head">
                <h2>Operating Cost Breakdown</h2>
                <span className="muted">Non-overlapping expense categories</span>
              </div>
              <CostDonutChart items={data.analytics?.cost_breakdown || []} />
            </div>

            <div className="erp-card">
              <div className="erp-card-head">
                <h2>Collection Performance</h2>
                <a href="/finance/invoices/">View invoices →</a>
              </div>
              {coll ? (
                <div className="erp-coll-box">
                  <div className="erp-progress-head">
                    <span>Period-Issued Invoice Collection</span>
                    <strong>{coll.period_collection_pct}%</strong>
                  </div>
                  <div className="erp-progress">
                    <div style={{width: `${Math.min(100, Number(coll.period_collection_pct))}%`}} />
                  </div>
                  <dl className="erp-mini-dl">
                    <div><dt>Period Invoiced (Net)</dt><dd>{inr(coll.period_invoiced)}</dd></div>
                    <div><dt>Allocated to Period Invoices</dt><dd>{inr(coll.period_allocated_paid)}</dd></div>
                    <div><dt>Period Cash Collected (All Inv.)</dt><dd>{inr(coll.period_collected)}</dd></div>
                    <div><dt>Total Open Receivables (Current)</dt><dd>{inr(coll.total_outstanding)}</dd></div>
                    <div><dt>Total Overdue (Current)</dt><dd className="is-red">{inr(coll.total_overdue)}</dd></div>
                  </dl>
                </div>
              ) : (
                <p className="erp-empty">Unavailable.</p>
              )}
            </div>

            <div className="erp-card">
              <div className="erp-card-head">
                <h2>Revenue by Equipment Type</h2>
                <span className="muted">Period billed hire</span>
              </div>
              <ul className="erp-hbar-list">
                {revTypes.map(item => (
                  <li key={item.label}>
                    <div className="erp-hbar-top">
                      <span>{item.label}</span>
                      <strong>{inr(item.amount)}</strong>
                    </div>
                    <div className="erp-hbar">
                      <div style={{width: `${Math.round((Number(item.amount) / maxRevType) * 100)}%`}} />
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section id="performance" className="erp-card">
            <div className="erp-card-head erp-wrap-head">
              <div>
                <h2>Machine-Wise Financial Performance</h2>
                <p className="muted">
                  Click any asset row to open Fleet details. Revenue is attributed once per billed machine.
                </p>
              </div>
              <div className="erp-table-controls">
                <label className="erp-search">
                  <Search size={14} />
                  <input
                    type="search"
                    placeholder="Search machine or ID..."
                    value={search}
                    onChange={e => {
                      setSearch(e.target.value)
                      setPage(1)
                    }}
                  />
                </label>
                <select
                  aria-label="Filter by equipment category"
                  value={catFilter}
                  onChange={e => {
                    setCatFilter(e.target.value)
                    setPage(1)
                  }}
                >
                  <option value="all">All categories</option>
                  {categories.map(c => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <label className="erp-check">
                  <input
                    type="checkbox"
                    checked={activeOnly}
                    onChange={e => {
                      setActiveOnly(e.target.checked)
                      setPage(1)
                    }}
                  />
                  Active only
                </label>
                <label className="erp-check">
                  <input
                    type="checkbox"
                    checked={hideZero}
                    onChange={e => {
                      setHideZero(e.target.checked)
                      setPage(1)
                    }}
                  />
                  Hide zero activity
                </label>
              </div>
            </div>

            <div className="erp-table-wrap">
              <table className="erp-table">
                <thead>
                  <tr>
                    <th>
                      <button type="button" className="erp-sort" onClick={() => toggleSort('code')}>
                        Machine / Asset ID {sortBy === 'code' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                      </button>
                    </th>
                    <th>Category</th>
                    <th className="num">
                      <button type="button" className="erp-sort" onClick={() => toggleSort('billed')}>
                        Billed {sortBy === 'billed' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                      </button>
                    </th>
                    <th className="num">Collected</th>
                    <th className="num">Fuel</th>
                    <th className="num">Maint.</th>
                    <th className="num">Wages</th>
                    <th className="num">
                      <button type="button" className="erp-sort" onClick={() => toggleSort('cost')}>
                        Op. Cost {sortBy === 'cost' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="erp-sort" onClick={() => toggleSort('contribution')}>
                        Contribution {sortBy === 'contribution' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                      </button>
                    </th>
                    <th className="num">Margin</th>
                    <th className="num">
                      <button type="button" className="erp-sort" onClick={() => toggleSort('utilization')}>
                        Utilization {sortBy === 'utilization' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {pagedMachines.length === 0 ? (
                    <tr>
                      <td colSpan={11} className="erp-empty-cell">No assets match the current filters.</td>
                    </tr>
                  ) : (
                    pagedMachines.map(row => {
                      const rowContrib = Number(row.contribution)
                      const totalOpCost = (Number(row.cost) + Number(row.wages)).toFixed(2)
                      return (
                        <tr
                          key={row.machine}
                          className="clickable"
                          onClick={() => location.assign('/fleet/')}
                        >
                          <td>
                            <div className="erp-asset-cell">
                              <strong>{row.name}</strong>
                              <small>
                                {row.code}
                                {!row.active && ' · Inactive'}
                                {row.down && ' · Breakdown'}
                              </small>
                            </div>
                          </td>
                          <td>{row.category}</td>
                          <td className="num">{inr(row.billed)}</td>
                          <td className="num">{inr(row.receipts)}</td>
                          <td className="num">{inr(row.fuel)}</td>
                          <td className="num">{inr(row.service)}</td>
                          <td className="num">{inr(row.wages)}</td>
                          <td className="num">{inr(totalOpCost)}</td>
                          <td className={`num ${rowContrib >= 0 ? 'is-green' : 'is-red'}`}>
                            {inr(row.contribution)}
                          </td>
                          <td className="num">{row.margin_pct !== null ? `${row.margin_pct}%` : '—'}</td>
                          <td className="num">
                            {row.busy_share === null ? '—' : `${row.busy_share}%`}
                            {row.attachment_busy !== '0.00' && (
                              <small className="erp-sub"> ({row.attachment_busy}h att.)</small>
                            )}
                          </td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
                <tfoot>
                  <tr>
                    <th colSpan={2}>Period Totals ({data.items.length} assets)</th>
                    <th className="num">{inr(data.totals.billed)}</th>
                    <th className="num">{inr(data.totals.receipts)}</th>
                    <th className="num">{inr(kpis?.fuel || '0.00')}</th>
                    <th className="num">{inr(kpis?.service || '0.00')}</th>
                    <th className="num">{inr(data.totals.wages)}</th>
                    <th className="num">
                      {inr((Number(data.totals.cost) + Number(data.totals.wages)).toFixed(2))}
                    </th>
                    <th className={`num ${contribNum >= 0 ? 'is-green' : 'is-red'}`}>
                      {inr(data.totals.contribution)}
                    </th>
                    <th className="num">{kpis?.margin_pct ? `${kpis.margin_pct}%` : '—'}</th>
                    <th className="num">
                      {kpis?.utilization_pct ? `${kpis.utilization_pct}%` : '—'}
                    </th>
                  </tr>
                </tfoot>
              </table>
            </div>

            {totalPages > 1 && (
              <div className="erp-pagination">
                <span>
                  Page {safePage} of {totalPages} ({filteredMachines.length} assets)
                </span>
                <div>
                  <button type="button" className="erp-btn-sm" disabled={safePage <= 1} onClick={() => setPage(p => p - 1)}>
                    <ChevronLeft size={14} />Prev
                  </button>
                  <button
                    type="button"
                    className="erp-btn-sm"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage(p => p + 1)}
                  >
                    Next<ChevronRight size={14} />
                  </button>
                </div>
              </div>
            )}
          </section>

          <div className="erp-two-col">
            <section className="erp-card">
              <div className="erp-card-head">
                <div>
                  <h2>Village-Wise Receivables</h2>
                  <p className="muted">Authoritative balances from Digital Khata</p>
                </div>
                <a href="/finance/villages/">All villages →</a>
              </div>
              <div className="erp-table-wrap">
                <table className="erp-table compact">
                  <thead>
                    <tr>
                      <th>Village</th>
                      <th className="num">Farmers w/ Dues</th>
                      <th className="num">Outstanding</th>
                      <th className="num">Overdue</th>
                      <th className="num">Collection %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {villageRows.length === 0 ? (
                      <tr><td colSpan={5} className="erp-empty-cell">No village receivables recorded.</td></tr>
                    ) : (
                      villageRows.map(v => (
                        <tr
                          key={v.name}
                          className={v.id ? 'clickable' : undefined}
                          onClick={() => v.id && location.assign(`/finance/villages/${v.id}/`)}
                        >
                          <td><strong>{v.name}</strong></td>
                          <td className="num">{v.farmers_with_dues}</td>
                          <td className="num">{inr(v.outstanding)}</td>
                          <td className={`num ${Number(v.overdue) > 0 ? 'is-red' : ''}`}>{inr(v.overdue)}</td>
                          <td className="num">{v.collection_pct}%</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <section id="obligations" className="erp-card">
              <div className="erp-card-head">
                <div>
                  <h2>Financial Obligations</h2>
                  <p className="muted">Separate from operating revenue &amp; contribution</p>
                </div>
              </div>
              <div className="erp-obligations-grid">
                <div className="erp-ob-item">
                  <span>Pending Operator Wages</span>
                  <strong>{inr(obligations?.unpaid_wages_total || '0.00')}</strong>
                  <small>{data.unpaid_wages.length} unpaid job wage entries</small>
                </div>
                <a className="erp-ob-item" href="/tools/">
                  <span>Pending Refundable Deposits</span>
                  <strong>{inr(obligations?.pending_deposits_total || '0.00')}</strong>
                  <small>{obligations?.pending_deposits_count || 0} open tool rental deposits</small>
                </a>
              </div>
              <div className="erp-wages-list">
                <h3>Unpaid Gross Wages</h3>
                {data.unpaid_wages.length === 0 ? (
                  <p className="erp-empty">All operator wages are settled.</p>
                ) : (
                  <ul>
                    {data.unpaid_wages.map(row => (
                      <li key={row.id}>
                        <span>@{row.operator} · <strong>{inr(row.amount)}</strong></span>
                        <WagePay id={row.id} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="erp-missing-note">
                <AlertCircle size={15} />
                <span>
                  Equipment EMI Loans &amp; Government Subsidies modules are not yet present in the backend schema;
                  no placeholder balances are shown.
                </span>
              </div>
            </section>
          </div>

          <section className="erp-card">
            <div className="erp-card-head">
              <div>
                <h2>Recent Financial Activity</h2>
                <p className="muted">Latest invoices, collections, fuel, maintenance &amp; wages</p>
              </div>
              <Activity size={16} />
            </div>
            <div className="erp-table-wrap">
              <table className="erp-table compact">
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>Date</th>
                    <th>Type</th>
                    <th>Farmer / Machine</th>
                    <th>Description</th>
                    <th className="num">Amount</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.length === 0 ? (
                    <tr><td colSpan={7} className="erp-empty-cell">No recent financial activity.</td></tr>
                  ) : (
                    recent.map(ev => (
                      <tr key={`${ev.type}-${ev.ref}`}>
                        <td><a href={ev.href}>{ev.ref}</a></td>
                        <td>{localTime(ev.date)}</td>
                        <td><span className="erp-pill">{ev.type}</span></td>
                        <td>{ev.party}</td>
                        <td>{ev.description}</td>
                        <td className="num">{inr(ev.amount)}</td>
                        <td>{ev.status}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </main>
      </div>
    </div>
  )
}
