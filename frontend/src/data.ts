import {useEffect, useState} from 'react'
import {read, RequestError} from './api'

export interface Intake {
  id: number
  version:number
  plot: number | null
  farmer: number | null
  phone: string
  service: string | null
  tool_type?: string | null
  duration?: number | null
  channel: string
  desired: string | null
  latest: string | null
  state: string
  crop: string | null
  order?: number | null
  order_ref?: string | null
  requested_quantity?: string | null
  estimated_amount?: string | null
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

type Followup = {id:number,day:string,parent:number|null,status:'Needs reassignment'|'Awaiting rate'|'Awaiting slot'}
interface Context {
  billing?: import("./Billing").BillingData
  owner_report?: import("./OwnerReport").OwnerData
  khata?: import("./Khata").KhataPayload

  attention:Followup[]
  deals:{id:number,name:string,village_id:number,service:string,rate:string}[]
  deal_by_request:Record<number,number>
  held:{id:number,version:number,desired:string,service:string}[]
  overruns:number[]
  assignments:Assignment[]
  villages:{id:number,name:string,district:string,factor:string|null}[]
  counter?: import('./Counter').CounterData
  username:string
  role: 'O' | 'D' | 'F'
  owner:boolean
  day:string
  today:string
  leads:number
  owner_orders?: {
    total_orders:number, total_requests:number, pending_requests:number,
    scheduled_requests:number, completed_requests:number, cancelled_requests:number,
    estimated_pipeline:string,
    pending_orders:{id:number,ref:string,farmer:string,line_count:number,status:string,known_subtotal:string}[]
  }
  labels:Record<number,Plan & {followup:Followup|null,rank:number,arrival:string,name:string,village:string,plot:string|null,order_id?:number|null,order_ref?:string|null,requested_quantity?:string|null,estimated_amount?:string|null,siblings?:{id:number,service:string|null,state:string,desired:string|null}[]}>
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
