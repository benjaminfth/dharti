import {useState} from 'react'
import {Command} from './Intake'
import {inr} from './Statement'

export type ObligationData = {
  reminders?: {id:number,farmer:string,amount:string,queued:boolean}[]
  commitments?: {
    machines:{id:number,code:string}[]
    items:{id:number,kind:string,basis:string,amount:string,due:string,state:string,ref:string,code:string}[]
  }
}

const next:Record<string,string>={due:'paid',draft:'submitted',submitted:'received'}

export function Obligations({data}:{data:ObligationData}){
  const [machine,selectMachine]=useState(0)
  return <>
    {data.reminders && <details className="billing-row">
      <summary>Daily reminders ({data.reminders.length})</summary>
      {!data.reminders.length && <p>No due unpaid requests.</p>}
      {data.reminders.map(row=><article className="billing-row" key={row.id}>
        <h2>#{row.id} ? {row.farmer}</h2><p>{inr(row.amount)} due</p>
        {row.queued ? <p>Queued today</p> :
          <Command path={`/requests/${row.id}/remind/`} action="Queue Hindi reminder"><span/></Command>}
      </article>)}
    </details>}
    {data.commitments && <details className="billing-row">
      <summary>EMI and subsidy</summary>
      {data.commitments.machines.length===0 ? <p>Register a machine first.</p> :
        <Command key={machine} path="/commitments/" action="Record commitment" values={{machine}}>
          <label>Machine<select required value={machine || ''} onChange={e=>selectMachine(+e.target.value)}>
            <option value="">Choose machine</option>
            {data.commitments.machines.map(m=><option key={m.id} value={m.id}>{m.code}</option>)}
          </select></label>
          <label>Kind<select name="kind"><option value="emi">EMI</option><option value="subsidy">Subsidy</option></select></label>
          <label>Basis (?)<input name="basis" required inputMode="decimal" pattern="[0-9]{1,14}[.][0-9]{2}"/></label>
          <label>Due date<input name="due" type="date" required/></label>
          <label>Reference<input name="ref" required maxLength={255}/></label>
        </Command>}
      {data.commitments.items.map(row=><article className="billing-row" key={row.id}>
        <h2>{row.kind==='emi'?'EMI':'Subsidy'} ? {row.code}</h2>
        <p>{inr(row.amount)} ? {row.state} ? {row.due} ? {row.ref}</p>
        {next[row.state] && <Command path={`/commitments/${row.id}/advance/`} action={`Mark ${next[row.state]}`}
          values={{state:next[row.state]}}><span/></Command>}
      </article>)}
    </details>}
  </>
}
