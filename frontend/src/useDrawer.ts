import {useEffect, useRef, useState} from 'react'

const compact = matchMedia('(max-width: 1090px)')
const reduced = matchMedia('(prefers-reduced-motion: reduce)')

// Position and velocity stay in CSS pixels between gestures and spring frames.
export function useDrawer() {
  const panel = useRef<HTMLElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const [open, setOpen] = useState(false)
  const move = useRef((_show: boolean) => {})

  useEffect(() => {
    const node = panel.current!
    const shade = node.parentElement!.querySelector<HTMLElement>('.shade')!
    let width = node.offsetWidth
    let x = -width, velocity = 0, frame = 0, last = 0, visible = false
    let pointer: number | null = null, origin = 0, offset = 0, dragging = false
    let history: {time: number, x: number}[] = []

    function paint() {
      node.style.transform = `translate3d(${x}px,0,0)`
      shade.style.opacity = String(Math.max(0, Math.min(1, 1 + x / width)))
    }

    function finish() {
      cancelAnimationFrame(frame)
      frame = velocity = 0
      x = visible ? 0 : -width
      paint()
      if (!visible) {
        setOpen(false)
        if (compact.matches) requestAnimationFrame(() => trigger.current?.focus())
      }
    }

    function step(now: number) {
      // Substep after a slow frame to keep the critically damped spring stable.
      let dt = Math.min((now - last) / 1000, .05)
      last = now
      const target = visible ? 0 : -width
      const omega = 2 * Math.PI / .3
      while (dt > 0) {
        const h = Math.min(dt, 1 / 120)
        velocity += (omega * omega * (target - x) - 2 * omega * velocity) * h
        x += velocity * h
        dt -= h
      }
      if (Math.abs(x - target) < .35 && Math.abs(velocity) < 6) return finish()
      paint()
      frame = requestAnimationFrame(step)
    }

    function settle(show: boolean) {
      if (!compact.matches) return
      pointer = null
      visible = show
      if (show) setOpen(true)
      if (reduced.matches) return finish()
      if (!frame) {
        last = performance.now()
        frame = requestAnimationFrame(step)
      }
    }
    move.current = settle

    function reset() {
      cancelAnimationFrame(frame)
      frame = velocity = 0
      pointer = null
      visible = false
      setOpen(false)
      width = node.offsetWidth
      x = -width
      if (compact.matches) paint()
      else node.style.removeProperty('transform')
    }

    function start(e: PointerEvent) {
      if (!compact.matches || !e.isPrimary || e.button !== 0) return
      pointer = e.pointerId
      dragging = false
      origin = e.clientX
      offset = origin - x
      history = [{time:e.timeStamp, x:origin}]
      cancelAnimationFrame(frame)
      frame = 0
    }
    function track(e: PointerEvent) {
      if (e.pointerId !== pointer) return
      if (!dragging && Math.abs(e.clientX - origin) < 9) return
      if (!dragging) node.setPointerCapture(e.pointerId)
      dragging = true
      history = history.filter(sample => e.timeStamp - sample.time < 80)
      history.push({time:e.timeStamp, x:e.clientX})
      const raw = e.clientX - offset
      // Resist pulling beyond the open edge.
      x = raw > 0 ? raw * width / (width + 3 * raw) * .35 : Math.max(-width, raw)
      paint()
    }
    function release(e: PointerEvent) {
      if (e.pointerId !== pointer) return
      pointer = null
      if (!dragging || e.type === 'pointercancel') return settle(visible)
      const sample = history.find(point => e.timeStamp - point.time <= 90)
      velocity = sample ? (e.clientX - sample.x) * 1000 / Math.max(12, e.timeStamp - sample.time) : 0
      const projected = x + velocity * .2
      settle(projected > -width / 2)
    }
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape' && visible) settle(false)
    }
    reset()
    compact.addEventListener('change', reset)
    window.addEventListener('keydown', escape)
    node.addEventListener('pointerdown', start)
    window.addEventListener('pointermove', track)
    window.addEventListener('pointerup', release)
    window.addEventListener('pointercancel', release)
    return () => {
      cancelAnimationFrame(frame)
      compact.removeEventListener('change', reset)
      window.removeEventListener('keydown', escape)
      node.removeEventListener('pointerdown', start)
      window.removeEventListener('pointermove', track)
      window.removeEventListener('pointerup', release)
      window.removeEventListener('pointercancel', release)
    }
  }, [])

  useEffect(() => {
    if (open) panel.current?.querySelector('button')?.focus()
  }, [open])

  return {panel, trigger, open, show:()=>move.current(true), close:()=>move.current(false)}
}
