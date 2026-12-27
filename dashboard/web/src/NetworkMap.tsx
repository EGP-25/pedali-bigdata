import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { fmt, list, type Row } from './data'


type Edge = {
  key: string
  from: string
  to: string
  count: number
  transfer: boolean
}

export default function NetworkMap({ snapshot, city, cities = [], onCity }: {
  snapshot: Row
  city: string
  cities?: string[]
  onCity?: (city: string) => void
}) {
  const [hovered, setHovered] = useState<string | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [showLabels, setShowLabels] = useState(true)
  const [view, setView] = useState({ k: 1, x: 0, y: 0 })
  const drag = useRef<{ x: number; y: number; vx: number; vy: number; moved: boolean } | null>(null)
  const svgRef = useRef<SVGSVGElement>(null)
  const [size, setSize] = useState({ w: 1000, h: 560 })
  const W = size.w, H = size.h
  useEffect(() => {
    const svg = svgRef.current
    if (!svg) return
    const observer = new ResizeObserver(entries => {
      const rect = entries[0].contentRect
      if (rect.width > 0 && rect.height > 0) setSize({ w: Math.round(rect.width), h: Math.round(rect.height) })
    })
    observer.observe(svg)
    return () => observer.disconnect()
  }, [])

  const stations = useMemo(() => list(snapshot.stations).filter(s => s.city === city), [snapshot.stations, city])
  const ranks = useMemo(() => Object.fromEntries(list(snapshot.pagerank).map(r => [r.id, Number(r.pagerank || 0)])), [snapshot.pagerank])
  const corridors = list(snapshot.corridors).filter(c => c.city === city)
  const missions = list(snapshot.rebalancing).filter(m => m.city === city)
    .sort((a, b) => (b.urgency || 0) - (a.urgency || 0)).slice(0, 6)

  const points = useMemo(() => {
    if (!stations.length) return [] as Row[]
    const lats = stations.map(s => Number(s.lat)), lons = stations.map(s => Number(s.lon))
    const minLat = Math.min(...lats), maxLat = Math.max(...lats)
    const minLon = Math.min(...lons), maxLon = Math.max(...lons)
    return stations.map(s => ({
      ...s,
      x: (W < 500 ? 24 : 55) + (Number(s.lon) - minLon) / (maxLon - minLon || 1) * (W - (W < 500 ? 72 : 125)),
      y: 35 + (maxLat - Number(s.lat)) / (maxLat - minLat || 1) * (H - 75),
    })) as Row[]
  }, [stations, W, H])

  const byId: Record<string, Row> = Object.fromEntries(points.map(p => [p.station_id, p]))
  const ranked = [...points].sort((a, b) => (ranks[b.station_id] || 0) - (ranks[a.station_id] || 0))
  const central = new Set(ranked.slice(0, 5).map(p => p.station_id))
  const maxPr = Math.max(0.001, ...points.map(p => ranks[p.station_id] || 0))
  const radius = (id: string) => {
    const pr = ranks[id] || 0
    return pr ? 3.5 + 9 * (pr / maxPr) ** 1.6 : 3.5
  }

  const edges: Edge[] = (corridors.length
    ? corridors.map((c, i) => ({ key: `c${i}`, from: c.src, to: c.dst, count: Number(c.trip_count || 0), transfer: false }))
    : missions.map((m, i) => ({ key: `m${i}`, from: m.from_id, to: m.to_id, count: Number(m.vehicles || 0), transfer: true }))
  ).filter(e => byId[e.from] && byId[e.to])
  const maxCount = Math.max(1, ...edges.map(e => e.count))
  const connected = new Set(edges.flatMap(e => [e.from, e.to]))

  const active = hovered || selected
  const neighbors = new Set<string>()
  if (active) {
    neighbors.add(active)
    edges.forEach(e => {
      if (e.from === active) neighbors.add(e.to)
      if (e.to === active) neighbors.add(e.from)
    })
  }

  const labels = useMemo(() => {
    const priority = [
      ...ranked.filter(p => connected.has(p.station_id)),
      ...ranked.filter(p => central.has(p.station_id) && !connected.has(p.station_id)),
    ]
    const placed: { id: string; x: number; y: number; w: number; text: string; left: number; top: number }[] = []
    for (const p of priority) {
      const text = String(p.name || p.station_id)
      const w = text.length * 6.5 + 16
      const r = radius(p.station_id)
      const candidates = [
        { x: p.x, y: p.y - r - 15 },
        { x: p.x, y: p.y + r + 16 },
        { x: p.x + r + w / 2 + 7, y: p.y },
        { x: p.x - r - w / 2 - 7, y: p.y },
      ]
      let best: typeof placed[number] | null = null
      let bestScore = Infinity
      for (const c of candidates) {
        const left = c.x - w / 2, top = c.y - 11
        if (left < 8 || left + w > W - 8 || top < 8 || top + 22 > H - 8) continue
        const overlap = placed.some(o => left < o.left + o.w + 5 && left + w + 5 > o.left && top < o.top + 27 && top + 27 > o.top)
        if (overlap) continue
        let score = 0
        for (const q of points) {
          if (q.station_id === p.station_id) continue
          const qr = radius(q.station_id)
          if (q.x + qr > left && q.x - qr < left + w && q.y + qr > top && q.y - qr < top + 22) score += 3
        }
        if (left + w > W - 55 && top < 140) score += 20
        if (score < bestScore) {
          bestScore = score
          best = { id: p.station_id, x: c.x, y: c.y, w, text, left, top }
        }
      }
      if (best) placed.push(best)
    }
    return placed
    // The selected city remounts this component; polling can still update its data.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points, ranks, W, H, corridors.map(c => `${c.src}-${c.dst}`).join('|'), missions.map(m => `${m.from_id}-${m.to_id}`).join('|')])

  function clamp(k: number, x: number, y: number) {
    return { k, x: Math.min(0, Math.max(W - W * k, x)), y: Math.min(0, Math.max(H - H * k, y)) }
  }
  function zoom(factor: number) {
    setView(v => {
      const k = Math.min(4, Math.max(1, v.k * factor))
      const ratio = k / v.k
      return clamp(k, W / 2 - (W / 2 - v.x) * ratio, H / 2 - (H / 2 - v.y) * ratio)
    })
  }
  function svgPoint(e: PointerEvent<SVGSVGElement>) {
    const svg = svgRef.current!
    const matrix = svg.getScreenCTM()
    if (!matrix) return { x: 0, y: 0 }
    const p = svg.createSVGPoint()
    p.x = e.clientX; p.y = e.clientY
    return p.matrixTransform(matrix.inverse())
  }

  const detail = selected ? byId[selected] : null
  const detailEdges = detail ? edges.filter(e => e.from === detail.station_id || e.to === detail.station_id) : []
  const hoverPoint = hovered ? byId[hovered] : null

  const controlButton = 'grid size-9 place-items-center bg-white text-[#35443b] transition hover:bg-[#f1f3ef] disabled:cursor-default disabled:opacity-35'

  return <section className="mb-4 min-w-0 overflow-hidden rounded-[20px] border border-line bg-white shadow-[0_2px_4px_#192b1610]">
    <div className="flex flex-wrap items-center justify-between gap-4 px-4 py-4 lg:px-5">
      <div>
        <div className="flex flex-wrap items-center gap-2.5"><h2 className="font-display text-lg font-extrabold tracking-tight">Réseau de {city}</h2><span className="rounded-full bg-[#f0f2ed] px-2.5 py-1 text-xs font-semibold text-quiet">{fmt(points.length)} stations · {corridors.length ? `${fmt(corridors.length)} corridors` : `${fmt(edges.length)} transferts`}</span></div>
        <p className="mt-1 text-sm text-quiet">Taille des stations selon le PageRank. Épaisseur des trajets selon le nombre de courses.</p>
      </div>
      {onCity && cities.length > 0 && <div role="group" aria-label="Ville affichée sur la carte" className="flex flex-wrap gap-1 rounded-xl bg-[#f2f3f0] p-1">
        {cities.map(name => <button type="button" key={name} aria-pressed={city === name} onClick={() => onCity(name)}
          className={`rounded-lg px-3 py-2 text-xs font-bold transition ${city === name ? 'bg-[#111] text-white shadow-sm' : 'text-quiet hover:bg-white hover:text-ink'}`}>{name}</button>)}
      </div>}
    </div>

    <div className="grid border-y border-line lg:grid-cols-[minmax(0,1fr)_250px] xl:grid-cols-[minmax(0,1fr)_270px]">
      <div className="relative min-w-0 overflow-hidden bg-[#f7f8f5]">
        <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} className={`block h-[360px] w-full sm:h-[460px] lg:h-[540px] ${view.k > 1 ? 'cursor-grab touch-none active:cursor-grabbing' : ''}`}
          role="group" aria-label={`Carte du réseau de ${city}`}
          onPointerDown={e => {
            if (view.k <= 1) return
            const p = svgPoint(e)
            drag.current = { x: p.x, y: p.y, vx: view.x, vy: view.y, moved: false }
          }}
          onPointerMove={e => {
            const d = drag.current
            if (!d) return
            const p = svgPoint(e)
            const dx = p.x - d.x, dy = p.y - d.y
            if (Math.abs(dx) + Math.abs(dy) > 3) {
              d.moved = true
              e.currentTarget.setPointerCapture(e.pointerId)
              setHovered(null)
              setView(v => clamp(v.k, d.vx + dx, d.vy + dy))
            }
          }}
          onPointerUp={() => { window.setTimeout(() => { drag.current = null }, 0) }}
          onPointerCancel={() => { drag.current = null }}>
          <defs>
            <pattern id="network-grid" width="32" height="32" patternUnits="userSpaceOnUse">
              <path d="M32 0H0V32" fill="none" stroke="#e9ece6" strokeWidth="1"/>
            </pattern>
            <radialGradient id="network-fade"><stop stopColor="#fff" stopOpacity=".65"/><stop offset="1" stopColor="#fff" stopOpacity="0"/></radialGradient>
            <filter id="node-shadow" x="-50%" y="-50%" width="200%" height="200%"><feDropShadow dx="0" dy="1.5" stdDeviation="1.8" floodColor="#14251d" floodOpacity=".18"/></filter>
          </defs>
          <rect width={W} height={H} fill="url(#network-grid)" onClick={() => { if (!drag.current?.moved) setSelected(null) }}/>
          <rect width={W} height={H} fill="url(#network-fade)" pointerEvents="none"/>

          <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
            {edges.map(e => {
              const a = byId[e.from], b = byId[e.to]
              const dx = b.x - a.x, dy = b.y - a.y
              const length = Math.hypot(dx, dy) || 1
              const bend = Math.min(28, length * .08)
              const cx = (a.x + b.x) / 2 - dy / length * bend
              const cy = (a.y + b.y) / 2 + dx / length * bend
              const t = .5
              const mx = (1 - t) ** 2 * a.x + 2 * (1 - t) * t * cx + t ** 2 * b.x
              const my = (1 - t) ** 2 * a.y + 2 * (1 - t) * t * cy + t ** 2 * b.y
              const angle = Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI
              const highlighted = !active || e.from === active || e.to === active
              const color = e.transfer ? '#b97845' : '#245f45'
              const width = e.transfer ? 1.6 : 1.5 + e.count / maxCount * 4
              const path = `M${a.x},${a.y} Q${cx},${cy} ${b.x},${b.y}`
              return <g key={e.key} opacity={highlighted ? 1 : .16} style={{ transition: 'opacity .15s' }}>
                <path d={path} fill="none" stroke="#f7f8f5" strokeWidth={width + 5} strokeLinecap="round"/>
                <path d={path} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeDasharray={e.transfer ? '5 5' : undefined}/>
                <g transform={`translate(${mx} ${my}) rotate(${angle})`}>
                  <circle r="8" fill="#fff" stroke={color} strokeWidth="1.2"/>
                  <path d="M-2.5 -3.5L2 0L-2.5 3.5" fill="none" stroke={color} strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"/>
                </g>
                <title>{a.name} → {b.name} : {fmt(e.count)} {e.transfer ? 'véhicules' : 'trajets'}</title>
              </g>
            })}

            {[...ranked].reverse().map(p => {
              const id = p.station_id as string
              const pr = ranks[id] || 0
              const r = radius(id)
              const isCentral = central.has(id)
              const isConnected = connected.has(id)
              const isActive = active === id
              const dim = active && !neighbors.has(id)
              return <g key={id} transform={`translate(${p.x} ${p.y})`} opacity={dim ? .25 : 1}
                tabIndex={0} role="button" aria-label={`${p.name}, PageRank ${fmt(pr, 3)}`} aria-pressed={selected === id}
                className="cursor-pointer outline-none"
                onMouseEnter={() => setHovered(id)} onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(id)} onBlur={() => setHovered(null)}
                onClick={() => { if (!drag.current?.moved) setSelected(current => current === id ? null : id) }}
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSelected(current => current === id ? null : id) }
                  if (e.key === 'Escape') { setSelected(null); setHovered(null) }
                }}>
                <circle r={Math.max(r + 5, 10)} fill="transparent"/>
                {(isActive || selected === id) && <circle r={r + 7} fill="#d8fa78" fillOpacity=".55" stroke="#173f30" strokeWidth="1.2"/>}
                {!isActive && isCentral && <circle r={r + 5} fill="#173f30" fillOpacity=".07"/>}
                <circle r={r}
                  fill={isCentral ? '#153a2a' : isConnected ? '#3d7958' : '#fff'}
                  stroke={isCentral || isConnected ? '#fff' : '#8fa398'}
                  strokeWidth={isCentral || isConnected ? 2 : 1.5}
                  filter={isCentral || isConnected ? 'url(#node-shadow)' : undefined}/>
                {isCentral && <circle r={Math.max(2, r * .3)} fill="#d8fa78"/>}
              </g>
            })}

            {showLabels && <g pointerEvents="none">{labels.map(l => <g key={l.id} opacity={active && !neighbors.has(l.id) ? .2 : 1}>
              <rect x={l.left} y={l.top} width={l.w} height="22" rx="6" fill="#fff" fillOpacity=".94" stroke="#e1e6df"/>
              <text x={l.x} y={l.y + 3.8} textAnchor="middle" fontSize="11" fontWeight="600" fill="#26382e">{l.text}</text>
            </g>)}</g>}
          </g>
        </svg>

        <div className="absolute top-3 right-3 flex flex-col overflow-hidden rounded-lg border border-line bg-white shadow-sm [&>button+button]:border-t [&>button+button]:border-line">
          <button type="button" className={controlButton} aria-label="Zoomer" title="Zoomer" disabled={view.k >= 4} onClick={() => zoom(1.4)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 5v14M5 12h14"/></svg></button>
          <button type="button" className={controlButton} aria-label="Dézoomer" title="Dézoomer" disabled={view.k <= 1} onClick={() => zoom(1 / 1.4)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14"/></svg></button>
          <button type="button" className={controlButton} aria-label="Réinitialiser la carte" title="Réinitialiser la carte" disabled={view.k === 1} onClick={() => setView({ k: 1, x: 0, y: 0 })}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/></svg></button>
        </div>

        <div className="pointer-events-none absolute bottom-3 left-3 hidden items-center gap-1 rounded-lg bg-white/90 px-2 py-1.5 text-[10px] font-bold text-quiet sm:flex" aria-hidden="true">
          <svg width="12" height="16" viewBox="0 0 12 16"><path d="M6 1l4 13-4-3-4 3z" fill="currentColor"/></svg>N
        </div>

        {hoverPoint && <div className="pointer-events-none absolute right-3 bottom-3 z-10 max-w-[calc(100%-24px)] rounded-xl border border-[#26382e] bg-[#14251d] px-3.5 py-2.5 text-xs text-white shadow-lg">
          <strong className="block text-sm">{hoverPoint.name}</strong>
          <span className="mt-0.5 block text-[#c5d3ca]">{hoverPoint.station_id} · PageRank {fmt(ranks[hoverPoint.station_id], 3)}</span>
        </div>}
        {!points.length && <p className="absolute inset-0 grid place-items-center text-sm text-quiet">Aucune station pour cette ville.</p>}
      </div>

      <div className="min-w-0 border-t border-line bg-white p-4 lg:border-t-0 lg:border-l">
        {detail ? <>
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className="text-[11px] font-bold tracking-[.12em] text-quiet uppercase">Station sélectionnée</p>
              <h3 className="mt-1 font-display text-lg leading-snug font-extrabold">{detail.name}</h3>
              <p className="mt-1 font-coordinate text-xs text-quiet">{detail.station_id}</p>
            </div>
            <button type="button" aria-label="Fermer les détails de la station" onClick={() => setSelected(null)} className="grid size-7 shrink-0 place-items-center rounded-full text-quiet hover:bg-[#f1f3ef]">×</button>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-2">
            <div className="rounded-xl bg-[#f3f5f0] p-3"><dt className="text-xs text-quiet">PageRank</dt><dd className="mt-1 font-display text-lg font-extrabold">{fmt(ranks[detail.station_id], 3)}</dd></div>
            <div className="rounded-xl bg-[#f3f5f0] p-3"><dt className="text-xs text-quiet">Capacité</dt><dd className="mt-1 font-display text-lg font-extrabold">{fmt(detail.capacity)}</dd></div>
          </dl>
          <p className="mt-3 text-sm text-quiet">{detail.quartier || detail.city} · rang {ranked.findIndex(p => p.station_id === detail.station_id) + 1} sur {ranked.length}</p>
          <h4 className="mt-5 mb-2 text-xs font-bold tracking-[.08em] text-quiet uppercase">{corridors.length ? 'Corridors de la station' : 'Transferts de la station'}</h4>
          {detailEdges.length ? <ul className="space-y-2">{detailEdges.map(e => <li key={e.key} className="rounded-lg border border-line p-2.5 text-xs">
            <span className="block font-semibold">{byId[e.from].name} → {byId[e.to].name}</span>
            <span className="mt-1 block text-quiet">{fmt(e.count)} {e.transfer ? 'véhicules' : 'trajets'}</span>
          </li>)}</ul> : <p className="text-sm text-quiet">Aucune liaison principale affichée pour cette station.</p>}
        </> : <>
          <p className="text-[11px] font-bold tracking-[.12em] text-quiet uppercase">Stations principales</p>
          <h3 className="mt-1 font-display text-base font-extrabold">Classement à {city}</h3>
          <ol className="mt-3 space-y-1">{ranked.slice(0, 5).map((p, i) => <li key={p.station_id}>
            <button type="button" onClick={() => setSelected(p.station_id)} onMouseEnter={() => setHovered(p.station_id)} onMouseLeave={() => setHovered(null)}
              className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2.5 text-left transition hover:bg-[#f3f5f0]">
              <span className={`grid size-6 shrink-0 place-items-center rounded-full text-[11px] font-bold ${i === 0 ? 'bg-[#153a2a] text-[#d8fa78]' : 'bg-[#f0f2ed] text-quiet'}`}>{i + 1}</span>
              <span className="min-w-0 flex-1"><span className="block truncate text-xs font-bold">{p.name}</span><span className="mt-1.5 block h-1 overflow-hidden rounded-full bg-[#eef0eb]"><span className="block h-full rounded-full bg-[#3d7958]" style={{ width: `${(ranks[p.station_id] || 0) / maxPr * 100}%` }}/></span></span>
              <span className="font-coordinate text-[11px] text-quiet">{Number(ranks[p.station_id] || 0).toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
            </button>
          </li>)}</ol>
          <div className="mt-4 border-t border-line pt-4">
            <p className="text-xs leading-relaxed text-quiet">Sélectionnez une station sur la carte ou dans cette liste pour consulter ses détails et ses liaisons.</p>
          </div>
        </>}
      </div>
    </div>

    <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs text-quiet lg:px-5">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <span className="flex items-center gap-2"><i className="size-3 rounded-full bg-[#153a2a]"/>5 stations les plus centrales</span>
        <span className="flex items-center gap-2"><i className="size-2.5 rounded-full border-[1.5px] border-[#8fa398] bg-white"/>Autres stations</span>
        {corridors.length > 0 && <span className="flex items-center gap-2"><i className="h-[3px] w-5 rounded bg-[#245f45]"/>Corridors de trajets</span>}
        {!corridors.length && edges.length > 0 && <span className="flex items-center gap-2"><i className="w-5 border-t-2 border-dashed border-[#b97845]"/>Missions de rééquilibrage</span>}
      </div>
      <label className="flex cursor-pointer items-center gap-2 font-semibold"><input type="checkbox" checked={showLabels} onChange={e => setShowLabels(e.target.checked)} className="size-3.5 accent-[#153a2a]"/>Afficher les noms</label>
    </div>
  </section>
}
