import {useState} from 'react'
import {AlertTriangle, ArrowRight, CheckCircle2, IndianRupee, Layers, Tractor, TrendingUp} from 'lucide-react'
import {context, day, resourceStateAt, shortDate, when, type AvailabilityWindow, type Schedule} from './data'
import {icons, label} from './Queue'
import {inr} from './Statement'

const isDispatched = (state:string) => ['reserved','running','out','done'].includes(state)

export function OwnerOverview({data,evalWindow,evalLabel}:{
  data:Schedule, evalWindow?:AvailabilityWindow|null, evalLabel?:string
}){
  const [villageTab,setVillageTab] = useState<'dues'|'demand'>('dues')
  const summary = context.owner_summary
  if(!summary) return null

  const {day_stats, week_series, top_villages, finances, operations} = summary
  const dayTotal = day_stats.queued + day_stats.dispatched + day_stats.done
  const freeEquipment = data.items.filter(u=>u.kind!=='operator' && resourceStateAt(u,data.slots,evalWindow ?? null).status==='available').length
  const totalEquipment = data.items.filter(u=>u.kind!=='operator').length

  const attentionRows = [
    {title:'Open callbacks', count:context.leads, href:'/board/?day='+day+'#callbacks', tone:'warn'},
    {title:'Overdue active jobs', count:context.overruns.length, href:'/board/?day='+day, tone:'danger'},
    {title:'Recovery & reaper follow-ups', count:context.attention.length, href:'/board/?day='+day, tone:'warn'},
    {title:'Work completions awaiting approval', count:operations.pending_completions, href:'/completions/', tone:'warn'},
    {title:'Farmer registrations to review', count:operations.pending_registrations, href:'/board/farmer-registrations/', tone:'warn'},
    {title:'Open farmer issues', count:operations.open_issues, href:'/board/farmer-issues/', tone:'danger'},
    {title:'Machines marked down', count:operations.machines_down, href:'/fleet/#faults', tone:'danger'},
    {title:'Machines due for service', count:operations.service_due, href:'/fleet/', tone:'warn'},
    {title:'Pending / failed Hindi notices', count:operations.attention_notices, href:'/messages/', tone:'warn'},
    {title:`Unpaid operator wages (${inr(finances.unpaid_wages_total)})`, count:finances.unpaid_wages_count, href:'/owner/finances/', tone:'warn'},
  ]
  const activeAlerts = attentionRows.filter(item=>item.count>0)
  const totalAlerts = activeAlerts.reduce((sum,item)=>sum+item.count,0)

  const maxWeekTotal = Math.max(1, ...week_series.map(d=>d.queued + d.dispatched + d.done))

  const services = data.equipment_types.filter(t=>t.active && t.bookable)
  const serviceList = services.length
    ? services.map(t=>({key:t.code, title:t.name, behavior:t.behavior}))
    : Object.entries(label).filter(([k])=>!['tractor','operator'].includes(k)).map(([key,title])=>({key,title,behavior:key}))

  const dayDispatchedItems = context.dispatched.filter(item=>isDispatched(item.state))
  const serviceStats = serviceList.map(({key,title,behavior})=>{
    const queued = data.queue.filter(r=>r.service===key).length
    const assigned = dayDispatchedItems.filter(r=>r.service===key).length
    return {key, title, behavior, queued, assigned, total: queued + assigned}
  })
  const maxServiceTotal = Math.max(1, ...serviceStats.map(s=>s.total))

  const maxDue = Math.max(1, ...finances.village_dues.map(v=>Number(v.due)))
  const maxDemand = Math.max(1, ...top_villages.map(v=>v.count))
  const boardHref = '/board/?day='+day

  return <div className="owner-overview">
    <section className="owner-kpis" aria-label="Key metrics">
      <article className="kpi-card">
        <div className="kpi-top"><span>{shortDate(day)} workload</span><Layers size={16}/></div>
        <strong>{dayTotal}</strong>
        <div className="kpi-sub">
          <span className="kpi-pill warn">{day_stats.queued} queued</span>
          <span className="kpi-pill good">{day_stats.dispatched} dispatched</span>
          {day_stats.done > 0 && <span className="kpi-pill info">{day_stats.done} done</span>}
        </div>
      </article>

      <article className="kpi-card">
        <div className="kpi-top"><span>7-day revenue</span><IndianRupee size={16}/></div>
        <strong>{inr(finances.billed_7d)}</strong>
        <div className="kpi-sub">
          <span>Collected {inr(finances.collected_7d)}</span>
          <span>Due {inr(finances.total_outstanding)}</span>
        </div>
        <a className="kpi-link" href="/owner/finances/">Finances <ArrowRight size={14}/></a>
      </article>

      <article className="kpi-card">
        <div className="kpi-top"><span>Fleet readiness</span><Tractor size={16}/></div>
        <strong>{freeEquipment} <small>/ {totalEquipment} free</small></strong>
        <div className="kpi-sub">
          {evalLabel && <span>{evalLabel}</span>}
          <span>{operations.running_jobs} running now</span>
          <span>{operations.machines_down} down · {operations.service_due} service due</span>
        </div>
        <a className="kpi-link" href="/fleet/">Fleet <ArrowRight size={14}/></a>
      </article>

      <article className={totalAlerts > 0 ? 'kpi-card alert' : 'kpi-card clear'}>
        <div className="kpi-top"><span>Needs action</span>{totalAlerts > 0 ? <AlertTriangle size={16}/> : <CheckCircle2 size={16}/>}</div>
        <strong>{totalAlerts}</strong>
        <div className="kpi-sub">
          <span>{context.leads} callbacks · {operations.pending_completions} confirmations</span>
          <span>{operations.pending_registrations} registrations · {operations.open_issues} issues</span>
        </div>
      </article>
    </section>

    <section className="panel owner-panel">
      <div className="panelHeading">
        <div>
          <h2>Weekly workload outlook</h2>
          <span className="muted">Click any day to inspect dispatch and availability</span>
        </div>
        <div className="chart-legend">
          <span><i className="dot queued"/>Queued</span>
          <span><i className="dot dispatched"/>Dispatched</span>
          <span><i className="dot done"/>Done</span>
        </div>
      </div>
      <div className="week-chart" role="list" aria-label="7-day demand vs dispatch">
        {week_series.map(d=>{
          const total = d.queued + d.dispatched + d.done
          const qPct = Math.round((d.queued / maxWeekTotal) * 100)
          const dispPct = Math.round((d.dispatched / maxWeekTotal) * 100)
          const donePct = Math.round((d.done / maxWeekTotal) * 100)
          const active = d.day === day
          return <a key={d.day} href={'/owner/?day='+d.day} className={active?'chart-col active':'chart-col'}
            aria-current={active?'date':undefined}
            title={`${when(d.day,{dateStyle:'medium'})}: ${d.queued} queued, ${d.dispatched} dispatched, ${d.done} done`}>
            <span className="chart-total">{total}</span>
            <div className="chart-track">
              <div className="chart-stack">
                {d.queued > 0 && <i className="bar queued" style={{height: Math.max(6, qPct) + '%'}}/>}
                {d.dispatched > 0 && <i className="bar dispatched" style={{height: Math.max(6, dispPct) + '%'}}/>}
                {d.done > 0 && <i className="bar done" style={{height: Math.max(6, donePct) + '%'}}/>}
              </div>
            </div>
            <small>{when(d.day,{weekday:'short'})}</small>
            <b>{when(d.day,{day:'numeric'})}</b>
          </a>
        })}
      </div>
    </section>

    <section className="panel owner-panel">
      <div className="panelHeading">
        <h2>Service demand · {shortDate(day)}</h2>
        <span className="muted">{day_stats.queued} queued · {day_stats.dispatched + day_stats.done} assigned</span>
      </div>
      <div className="service-bars">
        {serviceStats.map(({key,title,behavior,queued,assigned})=>{
          const Icon = icons[behavior] ?? Tractor
          const qWidth = (queued / maxServiceTotal) * 100
          const aWidth = (assigned / maxServiceTotal) * 100
          return <div key={key} className="service-bar-row">
            <span className={'service '+behavior}><Icon size={17}/>{title}</span>
            <div className="dual-bar" aria-label={`${title}: ${queued} queued, ${assigned} assigned`}>
              {assigned > 0 && <i className="bar dispatched" style={{width: aWidth + '%'}}/>}
              {queued > 0 && <i className="bar queued" style={{width: qWidth + '%'}}/>}
            </div>
            <span className="service-counts">
              <strong>{queued + assigned}</strong>
              <small>{queued}q · {assigned}a</small>
            </span>
          </div>
        })}
      </div>
      <div className="panel-links">
        <a className="bottomLink" href={boardHref}>Open dispatch board <ArrowRight size={16}/></a>
        <a className="bottomLink" href="/settings/#equipment-types">Equipment types <ArrowRight size={16}/></a>
      </div>
    </section>

    <div className="owner-insights-grid">
      <section className="panel owner-panel">
        <div className="panelHeading">
          <h2>Action queue</h2>
          <span className="count">{totalAlerts}</span>
        </div>
        {activeAlerts.length ? <div className="alert-list">
          {activeAlerts.map(item=><a key={item.title} href={item.href} className="alert-row">
            <span>{item.title}</span>
            <span className={'alert-badge '+item.tone}>{item.count}</span>
          </a>)}
        </div> : <p className="empty">All operational queues are clear.</p>}
      </section>

      <section className="panel owner-panel">
        <div className="panelHeading">
          <h2><TrendingUp size={17}/> Village insights</h2>
          <div className="mini-tabs" role="tablist">
            <button type="button" role="tab" aria-selected={villageTab==='dues'}
              className={villageTab==='dues'?'mini-tab active':'mini-tab'} onClick={()=>setVillageTab('dues')}>
              Dues
            </button>
            <button type="button" role="tab" aria-selected={villageTab==='demand'}
              className={villageTab==='demand'?'mini-tab active':'mini-tab'} onClick={()=>setVillageTab('demand')}>
              Week demand
            </button>
          </div>
        </div>
        {villageTab==='dues' ? <>
          {finances.village_dues.length ? <div className="village-list">
            {finances.village_dues.map(v=><div key={v.name} className="village-row">
              <div className="village-label"><span>{v.name}</span><strong>{inr(v.due)}</strong></div>
              <div className="village-track"><i className="bar warn" style={{width: Math.max(6, (Number(v.due)/maxDue)*100)+'%'}}/></div>
            </div>)}
          </div> : <p className="empty">No outstanding village dues.</p>}
          <a className="bottomLink" href="/bills/">View farmer bills <ArrowRight size={16}/></a>
        </> : <>
          {top_villages.length ? <div className="village-list">
            {top_villages.map(v=><div key={v.name} className="village-row">
              <div className="village-label"><span>{v.name}</span><strong>{v.count} requests</strong></div>
              <div className="village-track"><i className="bar dispatched" style={{width: Math.max(8, (v.count/maxDemand)*100)+'%'}}/></div>
            </div>)}
          </div> : <p className="empty">No requests recorded for this week.</p>}
          <a className="bottomLink" href={boardHref}>Open dispatch board <ArrowRight size={16}/></a>
        </>}
      </section>
    </div>
  </div>
}
