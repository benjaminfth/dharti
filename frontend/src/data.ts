import {useEffect, useState} from 'react'
import {read, RequestError} from './api'

export interface Intake {
  id: number
  version:number
  plot: number | null
  farmer: number | null
  phone: string
  service: string | null
  channel: string
  desired: string | null
  latest: string | null
  state: string
  crop: string | null
  cancellation_source?: string
  cancelled_at?: string | null
  cancelled_by?: string
  cancellation_reason?: string
}

export interface EquipmentType {
  id: number
  code: string
  name: string
  behavior: string
  position: number
  active: boolean
  bookable: boolean
  requires_tractor: boolean
  requires_operator: boolean
  rate: string
  version: number
}

export interface Resource {
  id: number
  code: string
  kind: string
  equipment_type: string | null
  status: 'available' | 'reserved' | 'leave' | 'inactive'
  operator?: string | null
}

export interface Schedule {
  items: Resource[]
  equipment_types: EquipmentType[]
  bundles: Record<string,string[]>
  slots: {resource:number, request:number|null, reason:string, start:string, end:string}[]
  queue: Intake[]
}

export type Plan = {duration:number,travel:number,tool_type:string|null}
export type Assignment = Intake & Plan & {earlier:string[],codes:Record<string,number>,start:string,name:string}

export type Followup = {id:number,day:string,parent:number|null,status:'Needs reassignment'|'Awaiting rate'|'Awaiting slot'}
export interface DispatchItem extends Intake, Plan {
  name: string
  village: string
  plot_label: string | null
  arrival: string
  rank: number | null
  followup: Followup | null
  deal: number | null
  day: string | null
  start?: string
  end?: string
  slot_day?: string
  codes?: Record<string, number>
  resources?: string[]
  earlier?: string[]
}

export interface OwnerSummary {
  day_stats: { day: string, queued: number, dispatched: number, done: number }
  week_series: { day: string, queued: number, dispatched: number, done: number }[]
  top_villages: { name: string, count: number }[]
  finances: {
    billed_today: string
    collected_today: string
    billed_7d: string
    collected_7d: string
    total_outstanding: string
    unpaid_wages_count: number
    unpaid_wages_total: string
    village_dues: { name: string, due: string }[]
  }
  operations: {
    running_jobs: number
    machines_down: number
    service_due: number
    open_custody: number
    open_tool_loans: number
    pending_completions: number
    pending_registrations: number
    open_issues: number
    attention_notices: number
  }
}

interface Context {
  fleet?: import("./Fleet").FleetData
  serverPage?: boolean
  billing?: import("./Billing").BillingData
  owner_report?: import("./OwnerReport").OwnerData
  owner_summary?: OwnerSummary

  attention:Followup[]
  deals:{id:number,name:string,village_id:number,service:string,rate:string}[]
  deal_by_request:Record<number,number>
  held:{id:number,version:number,desired:string,service:string}[]
  overruns:number[]
  assignments:Assignment[]
  dispatched:DispatchItem[]
  farmer_requests:Record<string,DispatchItem[]>
  is_past:boolean
  services:EquipmentType[]
  villages:{id:number,name:string,district:string,factor:string|null}[]
  counter?: import('./Counter').CounterData
  username:string
  role: 'O' | 'D' | 'F' | 'M'
  owner:boolean
  day:string
  today:string
  leads:number
  labels:Record<number,Plan & {followup:Followup|null,rank:number,arrival:string,name:string,village:string,plot:string|null}>
  week:Record<string,number>
  expires:string
}

export const context:Context = JSON.parse(document.getElementById('dashboard')!.textContent!)
export const day = context.day
export const when = (iso:string, options:Intl.DateTimeFormatOptions) =>
  new Date(iso).toLocaleString('en-GB', {timeZone:'Asia/Kolkata', ...options})
export const clock = (iso:string) => when(iso,{hour:'2-digit', minute:'2-digit'})
export const shortDate = (iso:string) => when(iso,{day:'numeric', month:'short'})
export function shift(iso:string, delta:number) {
  const date = new Date(iso)
  date.setUTCDate(date.getUTCDate()+delta)
  return date.toISOString().slice(0,10)
}

export function useRead<T>(path:string) {
  const [attempt,retry] = useState(0)
  const key = path + ':' + attempt
  const [result,set] = useState<{key:string,data?:T,error?:string}>()
  useEffect(()=>{
    const controller = new AbortController()
    read<T>(path, controller.signal).then(data=>{
      if (!controller.signal.aborted) set({key,data})
    }).catch(error=>{
      if (!controller.signal.aborted) set({key,error:error instanceof RequestError ?
        error.message : 'Could not load this view. Check your connection and retry.'})
    })
    return ()=>controller.abort()
  }, [path,key])
  return {...(result?.key === key ? result : {}), retry:()=>retry(a=>a+1)}
}
