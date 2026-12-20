import {useEffect, useState} from 'react'
import {Boxes, ClipboardList, Tractor, TriangleAlert} from 'lucide-react'
import {context} from './data'
import './fleet.css'

export function FleetNav(){
  const [hash, setHash] = useState(location.hash)
  useEffect(()=>{
    const onHash = () => setHash(location.hash)
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const path = location.pathname
  const isOverview = path.startsWith('/fleet/overview/') || path.startsWith('/fleet/machines/')
  const isFuel = path.startsWith('/fleet/fuel/')
  const isInventory = path.startsWith('/fleet/inventory/')
  const isEquipmentSettings = path === '/settings/' && hash === '#equipment'

  return <nav className="fleet-tabs" aria-label="Fleet navigation">
    <a href="/fleet/overview/" aria-current={isOverview ? 'page' : undefined}>
      <Tractor size={17}/>Overview
    </a>
    <a href="/fleet/fuel/" aria-current={isFuel ? 'page' : undefined}>
      <ClipboardList size={17}/>Fuel logs
    </a>
    <a href="/fleet/inventory/" aria-current={isInventory ? 'page' : undefined}>
      <Boxes size={17}/>Inventory
    </a>
    {context.role === 'O' && (
      <a href="/settings/#equipment" aria-current={isEquipmentSettings ? 'page' : undefined}>
        <TriangleAlert size={17}/>Equipment settings
      </a>
    )}
  </nav>
}
