import { useState, useEffect, type ReactNode } from 'react'
import { cityStyle, dateTime, fmt, list, volume, vehicleLabels, type PedaliData, type Row } from './data'
import { NetworkMap, Quality } from './details'

const icons = {
  bike: <><circle cx="5" cy="17" r="4"/><circle cx="19" cy="17" r="4"/><path d="m5 17 4-8 4 8H5m14 0-4-11h-3M7 9h4"/></>,
  grid: <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
  city: <><path d="M3 21h18M5 21V9h5v12m0-15h6v15m0-10h4v10M12 9h2m-2 4h2m-2 4h2M7 13h1m-1 4h1M12 6V3"/></>,
  graph: <><circle cx="5" cy="12" r="3"/><circle cx="18" cy="5" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8 10 7-4m-7 8 7 4"/></>,
  truck: <><path d="M3 5h12v12H3zM15 9h4l3 4v4h-7"/><circle cx="7" cy="18" r="2" fill="currentColor"/><circle cx="18" cy="18" r="2" fill="currentColor"/></>,
  layers: <><path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/></>,
  chevron: <path d="m9 6 6 6-6 6"/>,
  down: <path d="m6 9 6 6 6-6"/>,
  arrow: <path d="M5 12h14m-6-6 6 6-6 6"/>,
  rise: <path d="m3 16 7-7 4 4 7-7m-6 0h6v6"/>,
  clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  pin: <><path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z"/><circle cx="12" cy="10" r="2"/></>,
  wallet: <><rect x="3" y="5" width="18" height="15" rx="3"/><path d="M3 9h18m0 4h-5v3h5"/></>,
  download: <path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/>,
  activity: <path d="M2 12h5l3-7 4 14 3-7h5"/>,
  check: <path d="m5 12 4 4L19 6"/>,
  exit: <><path d="M10 17l5-5-5-5M15 12H3"/><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5"/></>,
} satisfies Record<string, ReactNode>
type IconName = keyof typeof icons
function Icon({ name, size = 19 }: { name: IconName; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" className="shrink-0">{icons[name]}</svg>
}

const pages = [
  { title: 'Vue réseau', icon: 'grid', id: 'reseau', copy: 'Les indicateurs clés et les flux de mobilité du réseau.' },
  { title: 'Villes', icon: 'city', id: 'villes', copy: 'Comparer les trajets, les revenus et les durées par ville et véhicule.' },
  { title: 'Graphe', icon: 'graph', id: 'graphe', copy: 'Identifier les stations centrales et les corridors les plus empruntés.' },
  { title: 'Rééquilibrage', icon: 'truck', id: 'reequilibrage', copy: 'Repérer les déséquilibres et consulter les missions de transfert proposées.' },
  { title: 'Qualité et flux', icon: 'activity', id: 'qualite', copy: 'Contrôler la complétude, la latence et le débit du pipeline.' },
  { title: 'Lakehouse', icon: 'layers', id: 'lakehouse', copy: 'Suivre les couches de données Bronze, Silver et Gold dans MinIO.' },
] as const
type Page = typeof pages[number]['id']
const formats = new Intl.NumberFormat('fr-FR')
const num = (n: number) => n == null || !Number.isFinite(Number(n)) ? '—' : formats.format(n)
const panel = 'rounded-[20px] border border-line bg-white shadow-[0_2px_4px_#192b1610]'
const overline = 'text-xs font-bold tracking-[0.16em] uppercase'
const control = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-line bg-white px-3.5 text-sm font-bold transition hover:bg-[#eef4e8]'

function NetworkArt({ active }: { active: string }) {
  const map = 'M493 33 516 37 525 50 553 55 566 75 554 96 570 119 549 137 536 157 503 166 480 188 452 190 433 208 401 212 375 227 338 231 305 244 264 244 226 257 186 257 150 271 122 263 128 239 148 222 153 203 182 194 189 174 218 164 231 146 265 136 284 119 321 111 334 97 371 90 394 78 418 74 438 55 469 53Z'
  const points = [
    { x: 483, y: 62, name: 'Tanger', labelX: 503, labelY: 60 },
    { x: 426, y: 103, name: 'Rabat', labelX: 447, labelY: 105 },
    { x: 363, y: 137, name: 'Casablanca', labelX: 257, labelY: 128 },
    { x: 313, y: 189, name: 'Marrakech', labelX: 331, labelY: 204 },
  ]
  return (
    <svg aria-hidden="true" className="h-full w-full overflow-visible" viewBox="100 20 490 275" fill="none">
      <defs>
        <linearGradient id="terrain" x1="145" y1="280" x2="490" y2="35" gradientUnits="userSpaceOnUse"><stop stopColor="#163b2c"/><stop offset=".48" stopColor="#265940"/><stop offset="1" stopColor="#376749"/></linearGradient>
        <linearGradient id="edge" x1="150" y1="225" x2="540" y2="140" gradientUnits="userSpaceOnUse"><stop stopColor="#224331"/><stop offset="1" stopColor="#77a36a"/></linearGradient>
        <radialGradient id="glow"><stop stopColor="#b9fc66" stopOpacity=".65"/><stop offset="1" stopColor="#bcf967" stopOpacity="0"/></radialGradient>
        <pattern id="terrain-grid" width="15" height="15" patternUnits="userSpaceOnUse" patternTransform="matrix(1 .31 -.89 .51 0 0)"><path d="M0 0H15V15" stroke="#a5db94" strokeOpacity=".24" strokeWidth=".8"/></pattern>
        <clipPath id="terrain-clip"><path d={map}/></clipPath>
      </defs>
      <ellipse cx="353" cy="170" rx="211" ry="100" fill="#061410" opacity=".65"/>
      {[22, 17, 12, 7].map((y) => <path key={y} transform={`translate(0 ${y})`} d={map} fill="#132e22" stroke="url(#edge)" strokeWidth=".9"/>)}
      <path d={map} fill="url(#terrain)" stroke="#84a979" strokeWidth="1"/>
      <path d={map} fill="url(#terrain-grid)"/>
      <g clipPath="url(#terrain-clip)" opacity=".54">
        {Array.from({ length: 20 }, (_, i) => <path key={i} d={`M${107 + i * 6} ${250 + i * 2} Q${277 + i * 5} ${178 + i * 3} ${331 + i * 7} ${201 - i * 3} T${568 + i * 3} ${96 + i * 6}`} stroke="#78a77a" strokeWidth=".65"/>)}
      </g>
      <path d="M313 189Q312 128 363 137Q369 82 426 103Q441 51 483 62M363 137Q420 170 483 62M313 189Q397 198 426 103" stroke="#c9fa8b" strokeOpacity=".7" strokeWidth="1.2" strokeDasharray="3 4"/>
      {points.map(({ x, y, name, labelX, labelY }) => {
        const selected = active === 'Toutes les villes' || active === name
        return <g key={name} opacity={selected ? 1 : .48}>
          <circle cx={x} cy={y} r="32" fill="url(#glow)"/>
          <circle cx={x} cy={y} r="12" stroke="#d8fa78" className="origin-center [transform-box:fill-box] motion-safe:animate-signal"/>
          <ellipse cx={x} cy={y} rx="12" ry="7" fill="#17392a" stroke="#d8fa78" strokeWidth="1.3"/>
          <circle cx={x} cy={y - 2} r="4" fill="#e4ff9c"/>
          <text x={labelX} y={labelY} fill="#f4ffe7" fontSize="13" fontWeight="700" stroke="#153426" strokeWidth="3" paintOrder="stroke">{name}</text>
        </g>
      })}
    </svg>
  )
}

function Heading({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
  return <div className="flex flex-wrap items-start justify-between gap-2"><div><h2 className="font-display text-lg font-extrabold tracking-tight">{title}</h2><p className="mt-1 text-sm text-quiet">{subtitle}</p></div>{action}</div>
}

function Metric({ label, value, unit, note, icon }: { label: string; value: string; unit?: string; note: string; icon: IconName }) {
  return <article className={`${panel} min-w-0 p-4 lg:p-[18px]`}>
    <div className="flex items-center gap-2.5"><span className="grid size-9 shrink-0 place-items-center rounded-[10px] bg-[#edf4e8] text-[#326747]"><Icon name={icon} size={18}/></span><h2 className="text-sm font-bold text-quiet">{label}</h2></div>
    <div className="mt-3 font-display text-[clamp(1.55rem,2.36vw,2.15rem)] leading-tight font-extrabold tracking-[-.06em] tabular-nums">{value}{unit && <span className="ml-1.5 text-sm font-bold tracking-normal text-quiet">{unit}</span>}</div>
    <p className="mt-2 text-sm text-quiet">{note}</p>
  </article>
}

function Table({ headers, rows }: { headers: string[]; rows: ReactNode[][] }) {
  return rows.length ? <div className="mt-5 max-h-[560px] overflow-auto rounded-xl border border-line"><table className="w-full border-collapse text-left text-sm">
    <thead className="sticky top-0 z-[1] bg-[#f0f5ec] text-quiet"><tr>{headers.map(h => <th scope="col" className="px-3 py-3 font-bold" key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((cell, j) => <td key={j} className={`px-3 py-3 ${j === 0 ? 'font-bold' : ''}`}>{cell}</td>)}</tr>)}</tbody>
  </table></div> : <p className="mt-5 rounded-xl bg-[#f0f5ec] p-4 text-sm text-quiet">Aucune donnée pour cette sélection.</p>
}


const ALL_CITIES = 'Toutes les villes'
const ALL_VEHICLES = 'Tous les véhicules'
const aliases: Record<string, Page> = {
  overview: 'reseau', cities: 'villes', graph: 'graphe', rebalance: 'reequilibrage', quality: 'qualite', lake: 'lakehouse',
}
function viewFromHash(): Page {
  const id = window.location.hash.slice(1)
  return pages.find(p => p.id === id)?.id ?? aliases[id] ?? 'reseau'
}
const timeFormat = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Casablanca' })
function parseWindow(value: string) {
  const text = String(value).replace(' ', 'T')
  return Date.parse(/(Z|[+-]\d\d:?\d\d)$/.test(text) ? text : `${text}Z`)
}
function windowLabel(value: string) {
  const time = parseWindow(value)
  return Number.isFinite(time) ? timeFormat.format(time) : String(value)
}
const sum = (rows: Row[], key: string) => rows.reduce((total, row) => total + Number(row[key] || 0), 0)
const periods: Record<string, string> = { journee: 'Journée', matin: 'Matin', soir: 'Soir' }

function Activity({ windows, period, setPeriod, selected, setSelected, vehicleFiltered }: {
  windows: { count: number; time: string; index: number; start: string }[]
  period: number; setPeriod: (n: number) => void
  selected: number | null; setSelected: (n: number | null) => void
  vehicleFiltered: boolean
}) {
  const currentIndex = Math.max(0, selected == null ? windows.length - 1 : windows.findIndex(w => w.index === selected))
  const activeIndex = selected != null && !windows.some(w => w.index === selected) ? windows.length - 1 : currentIndex
  const current = windows[activeIndex]
  const peak = Math.max(0, ...windows.map(w => w.count))
  const step = Math.max(1, Math.ceil(peak / 4))
  const magnitude = 10 ** Math.floor(Math.log10(step))
  const niceStep = Math.ceil(step / magnitude) * magnitude
  const max = niceStep * 4
  const values = windows.map((w, i) => [windows.length === 1 ? 345 : 48 + i * (595 / (windows.length - 1)), 145 - w.count / max * 124])
  const curve = values.map(([x, y], i) => i === 0 ? `M${x},${y}` : `C${(x + values[i - 1][0]) / 2},${values[i - 1][1]} ${(x + values[i - 1][0]) / 2},${y} ${x},${y}`).join(' ')
  const cursor = values[activeIndex]

  return <section className={`${panel} min-w-0 p-4 lg:p-5`}>
    <Heading title="Activité du réseau" subtitle={vehicleFiltered ? 'Fenêtres Gold de 10 minutes · tous les véhicules' : 'Trajets par fenêtre Gold de 10 minutes'} action={<select aria-label="Nombre de fenêtres Gold" value={period} onChange={e => { setPeriod(+e.target.value); setSelected(null) }} className={control}><option value={24}>4 dernières heures</option><option value={12}>2 dernières heures</option><option value={6}>Dernière heure</option></select>}/>
    {current ? <>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-sm"><span className="flex items-center gap-2 font-bold text-quiet"><span className="size-2 rounded-full bg-[#4d955e]"/>Trajets</span><span aria-live="polite" className="rounded-lg bg-[#edf4e8] px-2 py-1 font-bold text-[#315942]">{current.time} · {num(current.count)} trajets</span></div>
      <svg role="img" aria-label="Courbe du nombre de trajets dans les fenêtres sélectionnées" viewBox="0 0 655 175" className="mt-1 block w-full">
        <defs><linearGradient id="chart-fill" x2="0" y2="1" gradientUnits="objectBoundingBox"><stop stopColor="#b5df9d" stopOpacity=".72"/><stop offset="1" stopColor="#e6f3db" stopOpacity=".4"/></linearGradient></defs>
        {[0, 1, 2, 3, 4].map(i => <g key={i}><text x="3" y={149 - i * 31} fill="#506158" fontSize="14">{num(max * i / 4)}</text><path d={`M48 ${145 - i * 31}H643`} stroke="#e0e8dd" strokeDasharray={i ? '4 4' : undefined}/></g>)}
        {windows.length > 1 && <path d={`${curve} L643,145 H48 Z`} fill="url(#chart-fill)"/>}
        <path d={curve} fill="none" stroke="#3b8354" strokeWidth="2.6" vectorEffect="non-scaling-stroke"/>
        <path d={`M${cursor[0]} ${cursor[1]}V145`} stroke="#689774" strokeDasharray="3 4"/><circle cx={cursor[0]} cy={cursor[1]} r="5" fill="#3b8354" stroke="white" strokeWidth="2"/>
        {windows.filter((_, i) => i === 0 || i === Math.floor(windows.length / 3) || i === Math.floor(windows.length * 2 / 3) || i === windows.length - 1).map(w => <text key={w.index} x={values[windows.indexOf(w)][0]} y="168" textAnchor={w === windows.at(-1) && windows.length > 1 ? 'end' : w === windows[0] ? 'start' : 'middle'} fill="#506158" fontSize="14">{w.time}</text>)}
        {windows.map((w, i) => {
          const width = 595 / Math.max(1, windows.length - 1)
          return <rect key={w.index} x={Math.max(40, values[i][0] - width / 2)} y="9" width={width} height="137" fill="transparent" onPointerEnter={() => setSelected(w.index)} onClick={() => setSelected(w.index)}/>
        })}
      </svg>
      <label className="mt-1 flex flex-wrap items-center gap-2 text-sm font-bold text-quiet">Fenêtre <select className={control} value={current.index} onChange={e => setSelected(+e.target.value)}>{windows.map(w => <option key={w.index} value={w.index}>{w.time} · {num(w.count)} trajets</option>)}</select></label>
    </> : <p className="mt-5 rounded-xl bg-[#f0f5ec] p-4 text-sm text-quiet">Aucune fenêtre Gold pour cette sélection.</p>}
  </section>
}

export default function Dashboard({ data }: { data: PedaliData }) {
  const { snapshot, lake, snapshotError, lakeError, busy, refresh } = data
  const [view, setView] = useState<Page>(viewFromHash)
  const [city, setCity] = useState(ALL_CITIES)
  const [vehicle, setVehicle] = useState(ALL_VEHICLES)
  const [period, setPeriod] = useState(24)
  const [selected, setSelected] = useState<number | null>(null)
  const [mapCity, setMapCity] = useState('Marrakech')
  const [missionLimit, setMissionLimit] = useState(12)
  const [status, setStatus] = useState('')
  const snap: Row = snapshot || {}
  const region = (name: string) => city === ALL_CITIES || city === name
  const here = pages.find(p => p.id === view)!

  useEffect(() => {
    const sync = () => { setView(viewFromHash()); setStatus('') }
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])

  function navigate(id: Page) {
    setView(id); setStatus(''); window.location.hash = id
    window.scrollTo({ top: 0 })
  }

  const allStations = list(snap.stations)
  const stationById = Object.fromEntries(allStations.map(s => [s.station_id, s]))
  const stationName = (id: string) => stationById[id]?.name || id
  const cityNames = [...new Set<string>([
    ...Object.keys(cityStyle).filter(name => list(snap.cities).some(c => c.city === name) || allStations.some(s => s.city === name)),
    ...list(snap.cities).map(c => c.city),
    ...allStations.map(s => s.city),
  ])]
  const cities = cityNames.map(name => ({
    name,
    code: cityStyle[name]?.code || name,
    color: cityStyle[name]?.color || '#387953',
    stations: allStations.filter(s => s.city === name).length,
  }))
  const vehicleTypes = [...new Set<string>(list(snap.by_vehicle).map(r => r.vehicle_type))]
  const rows = list(snap.by_vehicle)
    .filter(r => region(r.city) && (vehicle === ALL_VEHICLES || r.vehicle_type === vehicle))
    .map(r => ({
      name: r.city as string,
      type: vehicleLabels[r.vehicle_type] || r.vehicle_type,
      trips: Number(r.trips || 0),
      revenue: Number(r.revenue_mad || 0),
      duration: Number(r.avg_duration_s || 0) / 60,
    }))
  const visibleCities = cities.filter(c => region(c.name)).map(c => {
    const cityRows = rows.filter(r => r.name === c.name)
    const original = list(snap.cities).find(r => r.city === c.name)
    return {
      ...c,
      trips: vehicle === ALL_VEHICLES && original ? Number(original.trips || 0) : sum(cityRows, 'trips'),
      revenue: vehicle === ALL_VEHICLES && original ? Number(original.revenue_mad || 0) : sum(cityRows, 'revenue'),
    }
  })
  const trips = visibleCities.reduce((a, c) => a + c.trips, 0)
  const revenue = visibleCities.reduce((a, c) => a + c.revenue, 0)
  const rowTrips = rows.reduce((a, r) => a + r.trips, 0)
  const weighted = rowTrips ? fmt(rows.reduce((a, r) => a + r.duration * r.trips, 0) / rowTrips, 1) : '—'

  const gold = list(snap.gold_windows)
  const timestamps = gold.map(w => parseWindow(w.window_start)).filter(Number.isFinite)
  const latest = timestamps.length ? Math.max(...timestamps) : 0
  const windows = timestamps.length ? Array.from({ length: period }, (_, i) => {
    const time = latest - (period - 1 - i) * 600000
    const matching = gold.filter(w => parseWindow(w.window_start) === time && region(w.city))
    return { count: sum(matching, 'trips_ended'), time: timeFormat.format(time), index: time, start: new Date(time).toISOString() }
  }) : []

  const ranks = list(snap.pagerank).filter(s => region(s.city))
  const corridors = list(snap.corridors).filter(c => region(c.city))
  const missions = list(snap.rebalancing).filter(m => region(m.city))
    .sort((a, b) => Number(b.urgency || 0) - Number(a.urgency || 0) || Number(a.rank || 0) - Number(b.rank || 0))
  const activeMapCity = city !== ALL_CITIES ? city : (cityNames.includes(mapCity) ? mapCity : cityNames[0] || '')

  function groupedStations(direction: 'from' | 'to') {
    const groups = new Map<string, Row>()
    for (const m of missions) {
      const id = m[`${direction}_id`]
      const group = groups.get(id) || { id, name: m[`${direction}_name`] || stationName(id), city: m.city, count: 0, urgency: 0 }
      group.count += 1
      group.urgency = Math.max(group.urgency, Number(m.urgency || 0))
      groups.set(id, group)
    }
    return [...groups.values()].sort((a, b) => b.count - a.count || b.urgency - a.urgency)
  }
  const saturated = groupedStations('from')
  const depleted = groupedStations('to')
  const layers = [
    { key: 'bronze', name: 'Bronze', desc: 'Événements bruts ingérés depuis Kafka.', color: 'bg-[#f4e8dc]' },
    { key: 'silver', name: 'Silver', desc: 'Événements nettoyés et enrichis par Spark.', color: 'bg-[#e8edf0]' },
    { key: 'gold', name: 'Gold', desc: 'Agrégats métier et snapshot du tableau de bord.', color: 'bg-[#edf2ce]' },
    { key: 'checkpoints', name: 'Checkpoints', desc: 'Positions de reprise des traitements Spark.', color: 'bg-[#eef0e8]' },
  ]
  const connected = Boolean(lake && !lakeError)
  const connection = connected ? 'MinIO connecté' : lakeError ? 'MinIO indisponible' : 'Connexion à MinIO…'
  const error = snapshotError || lakeError
  const filteredView = view !== 'lakehouse' && view !== 'qualite'

  function exportView() {
    let csv: (string | number | null | undefined)[][]
    if (view === 'graphe') csv = [
      ['Station', 'Ville', 'PageRank'], ...ranks.map(s => [s.name, s.city, s.pagerank]), [],
      ['Source', 'Destination', 'Ville', 'Trajets'], ...corridors.map(c => [stationName(c.src), stationName(c.dst), c.city, c.trip_count]),
    ]
    else if (view === 'reequilibrage') csv = [
      ['Mission', 'Ville', 'Période', 'Départ', 'Arrivée', 'Véhicules', 'Distance (km)', 'Motif'],
      ...missions.map((m, i) => [`M-${String(i + 1).padStart(3, '0')}`, m.city, m.period, m.from_name || m.from_id, m.to_name || m.to_id, m.vehicles, m.distance_km, m.motif]),
    ]
    else if (view === 'lakehouse') csv = [
      ['Préfixe', 'Objets', 'Octets'], ...list(lake?.tables).map(t => [t.path, t.objects, t.bytes]),
    ]
    else if (view === 'qualite') csv = [
      ['Contrôle', 'Résultat'], ...Object.entries(snap.pipeline?.audit?.checks || {}).map(([k, v]) => [k, v ? 'Conforme' : 'Échec']),
    ]
    else csv = [
      ['Ville', 'Véhicule', 'Trajets', 'Revenus (MAD)', 'Durée (min)'],
      ...rows.map(r => [r.name, r.type, r.trips, r.revenue, Number(r.duration.toFixed(2))]),
      ...(view === 'reseau' ? [[], ['Fenêtre (heure du Maroc)', 'Trajets tous véhicules'], ...windows.map(w => [w.time, w.count])] : []),
    ]
    const content = csv.map(r => r.map(v => {
      let text = String(v ?? '')
      if (typeof v === 'string' && /^[=+@\-\t\r]/.test(text)) text = `'${text}`
      return `"${text.replaceAll('"', '""')}"`
    }).join(';')).join('\r\n')
    const url = URL.createObjectURL(new Blob(['\ufeff', content], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url; a.download = `pedali-${view}.csv`; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    setStatus('Export CSV téléchargé.')
  }

  const canExport = view === 'lakehouse' ? Boolean(lake) : Boolean(snapshot)

  return <div className="min-h-screen bg-[#f5f7f2] font-sans text-ink lg:grid lg:grid-cols-[104px_minmax(0,1fr)]">
    <aside className="z-20 m-3 flex items-center justify-center rounded-[36px] bg-white p-2 shadow-[0_2px_12px_#192b1608] lg:sticky lg:top-4 lg:mx-4 lg:my-4 lg:h-[calc(100vh-32px)] lg:flex-col lg:justify-start lg:rounded-full lg:py-3">
      <nav aria-label="Vues métier" className="flex flex-wrap items-center justify-center gap-1 sm:gap-2 lg:flex-col lg:flex-nowrap lg:gap-3">
        {pages.map(p => <a href={`#${p.id}`} key={p.id} aria-label={p.title} onClick={() => { setView(p.id); setStatus('') }} aria-current={view === p.id ? 'page' : undefined} className={`group relative grid size-11 shrink-0 place-items-center rounded-full transition sm:size-12 ${view === p.id ? 'bg-[#111] text-white' : 'text-[#555] hover:bg-[#f1f1ef] hover:text-[#111]'}`}>
          <Icon name={p.icon} size={21}/>
          <span aria-hidden="true" className="pointer-events-none absolute left-[calc(100%+16px)] top-1/2 z-50 hidden -translate-y-1/2 whitespace-nowrap rounded-lg bg-[#111] px-3 py-1.5 text-xs font-medium text-white shadow-lg lg:group-hover:block lg:group-focus-visible:block">{p.title}</span>
        </a>)}
      </nav>
      <div className="mt-auto hidden flex-col items-center gap-3 lg:flex">
        <a href="#lakehouse" onClick={() => { setView('lakehouse'); setStatus('') }} aria-label={`${connection}${lake ? ` · ${fmt(lake.objects)} objets` : ''}`} className="group relative grid size-12 place-items-center rounded-full text-[#555] transition hover:bg-[#f1f1ef] hover:text-[#111]">
          <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>
          <span className={`absolute right-2.5 bottom-2.5 size-2 rounded-full ring-2 ring-white ${connected ? 'bg-[#397652]' : 'bg-[#94722b]'}`}/>
          <span aria-hidden="true" className="pointer-events-none absolute left-[calc(100%+16px)] top-1/2 z-50 hidden -translate-y-1/2 whitespace-nowrap rounded-lg bg-[#111] px-3 py-1.5 text-xs font-medium text-white shadow-lg lg:group-hover:block lg:group-focus-visible:block">{connection}{lake ? ` · ${fmt(lake.objects)} objets` : ''}</span>
        </a>
        <a href="/" aria-label="Retour à l’accueil Pedali.ma" className="group relative grid size-12 place-items-center rounded-full text-[#555] transition hover:bg-[#f1f1ef] hover:text-[#111]">
          <Icon name="exit" size={21}/>
          <span aria-hidden="true" className="pointer-events-none absolute left-[calc(100%+16px)] top-1/2 z-50 hidden -translate-y-1/2 whitespace-nowrap rounded-lg bg-[#111] px-3 py-1.5 text-xs font-medium text-white shadow-lg lg:group-hover:block lg:group-focus-visible:block">Retour à l’accueil</span>
        </a>
        <span tabIndex={0} aria-label="Exploitation · lecture seule" className="group relative grid size-12 place-items-center rounded-full bg-[#e7efe2] text-xs font-bold text-[#33513e]">
          OP
          <span aria-hidden="true" className="pointer-events-none absolute left-[calc(100%+16px)] top-1/2 z-50 hidden -translate-y-1/2 whitespace-nowrap rounded-lg bg-[#111] px-3 py-1.5 text-xs font-medium text-white shadow-lg lg:group-hover:block lg:group-focus-visible:block">Exploitation · lecture seule</span>
        </span>
      </div>
    </aside>
    <div className="min-w-0">
      <header className="border-b border-line bg-[#fcfdf9]">
        <div className="mx-auto flex min-h-[69px] max-w-[1650px] flex-wrap items-center justify-between gap-2 px-4 py-2 sm:px-7 lg:px-8">
          <div className="flex items-center gap-2 text-sm"><a href="/" className="text-quiet hover:underline">Accueil</a><Icon name="chevron" size={13}/><span className="font-bold">{here.title}</span></div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-bold ${error ? 'border-[#e5c8b8] bg-[#f6eee1] text-[#704c1f]' : 'border-[#dce6d3] bg-[#edf4e5] text-[#385941]'}`}><span className={`size-1.5 rounded-full ${error ? 'bg-[#94722b]' : 'bg-[#608451]'}`}/>{error ? 'Connexion perturbée' : connected ? 'Données MinIO' : 'Chargement…'}</span>
            <button type="button" className={`${control} disabled:opacity-50`} onClick={refresh} disabled={busy}>{busy ? 'Actualisation…' : 'Actualiser'}</button>
            <button type="button" className={`${control} disabled:opacity-50`} onClick={exportView} disabled={!canExport}><Icon name="download" size={16}/>Exporter</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1650px] px-4 pt-5 pb-8 sm:px-7 lg:px-8 lg:pt-6">
        <div role="status" className={status ? 'mb-3 rounded-xl border border-line bg-white p-3 text-sm' : 'sr-only'}>{status}</div>
        {error && <div role="alert" className="mb-3 rounded-xl border border-[#e5c8b8] bg-[#f6eee1] p-3 text-sm text-[#704c1f]">Impossible de charger les données : {error}.{snapshot ? ' Les dernières données reçues restent affichées.' : ''}</div>}
        {view === 'reseau' ? <section className="relative isolate min-h-[248px] overflow-hidden rounded-[23px] bg-[#102d21] shadow-[0_8px_18px_#13312420]">
          <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_77%_44%,#295f3e_0%,transparent_52%),linear-gradient(110deg,#102c21,#153a2a)]"/>
          <div className="absolute inset-0 -z-10 bg-[radial-gradient(#aadeaa28_1px,transparent_1px)] bg-[size:22px_22px] [mask-image:linear-gradient(to_right,transparent,black)]"/>
          <div className="relative flex flex-col justify-between sm:flex-row">
            <div className="z-10 shrink-0 px-6 pt-7 pb-2 sm:max-w-[54%] sm:pb-7 lg:px-8"><div className={`${overline} inline-flex items-center gap-2 rounded-full border border-[#517658] bg-[#204431] px-3 py-1.5 text-[#def5b7]`}><span className="size-1.5 rounded-full bg-lime"/>Cockpit d’exploitation</div>
              <h1 className="mt-3 font-display text-[clamp(2.55rem,4.35vw,4.45rem)] leading-[.99] font-extrabold tracking-[-.075em] text-[#f9fff5]">Vue d’ensemble<span className="block text-lime">du réseau.</span></h1>
              <p className="mt-3 max-w-92 text-sm leading-relaxed text-[#dbe9df] sm:text-[15px]">Suivez l’activité et les performances de la mobilité partagée au Maroc.</p>
            </div>
            <div className="relative h-53 min-w-0 flex-none sm:h-auto sm:flex-1"><div className="absolute inset-0 sm:inset-[-8px_3%_-9px_-12%] xl:inset-[-12px_5%_-14px_-10%]"><NetworkArt active={city}/></div></div>
          </div>
          <span className={`${overline} absolute right-4 bottom-3 rounded-md bg-[#102d21] px-2 py-1 text-[#d3e7d8]`}>Maroc · {String(cityNames.length || 4).padStart(2, '0')} villes</span>
        </section> : <section className="rounded-[23px] bg-[#153a2a] px-6 py-7 text-white lg:px-8"><p className={`${overline} text-lime`}>Cockpit d’exploitation</p><h1 className="mt-2 font-display text-4xl font-extrabold tracking-tight">{here.title}</h1><p className="mt-2 text-[#deece1]">{here.copy}</p></section>}

        <div className="my-4 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-2 text-sm font-bold text-quiet"><Icon name="layers" size={16}/>{view === 'lakehouse' ? connection : snapshot ? `Snapshot Gold · ${dateTime(snap.generated_at)}` : 'Snapshot Gold'}</div>
          {filteredView && <div className="flex flex-wrap gap-2">
            <label className={`${control} !px-2.5`}><Icon name="pin" size={16}/><select aria-label="Filtrer par ville" value={city} onChange={e => { setCity(e.target.value); setSelected(null); setMissionLimit(12) }} className="min-h-10 max-w-full bg-white"><option>{ALL_CITIES}</option>{cities.map(c => <option key={c.code}>{c.name}</option>)}</select></label>
            {(view === 'reseau' || view === 'villes') && <label className={`${control} !px-2.5`}><Icon name="bike" size={18}/><select aria-label="Filtrer par véhicule" value={vehicle} onChange={e => { setVehicle(e.target.value); setSelected(null) }} className="min-h-10 max-w-full bg-white"><option>{ALL_VEHICLES}</option>{vehicleTypes.map(type => <option key={type} value={type}>{vehicleLabels[type] || type}</option>)}</select></label>}
          </div>}
        </div>

        <div key={view} className="motion-safe:animate-reveal">
          {!snapshot && view !== 'lakehouse' && <section className={`${panel} p-6 text-sm text-quiet`}>{busy ? 'Chargement des données du réseau…' : 'Les données du réseau sont indisponibles.'}</section>}
          {snapshot && <>
            {(view === 'reseau' || view === 'villes') && <div className="grid grid-cols-1 gap-3 min-[400px]:grid-cols-2 xl:grid-cols-4">
              <Metric icon="bike" label="Trajets terminés" value={num(trips)} note={city === ALL_CITIES && vehicle === ALL_VEHICLES ? `${fmt(snap.kpis?.events)} événements enregistrés` : 'Selon les filtres sélectionnés'}/>
              <Metric icon="wallet" label="Chiffre d’affaires" value={num(Math.round(revenue))} unit="MAD" note="Revenus des trajets"/>
              <Metric icon="pin" label="Stations du réseau" value={num(visibleCities.reduce((total, c) => total + c.stations, 0))} note={`Dans ${visibleCities.length} ${visibleCities.length === 1 ? 'ville' : 'villes'}`}/>
              <Metric icon="clock" label="Durée moyenne" value={weighted} unit="min" note="Pondérée par les trajets"/>
            </div>}

            {view === 'reseau' && <>
              <div className="mt-4 grid gap-4 xl:grid-cols-[1.65fr_1fr]">
                <Activity windows={windows} period={period} setPeriod={setPeriod} selected={selected} setSelected={setSelected} vehicleFiltered={vehicle !== ALL_VEHICLES}/>
                <section className={`${panel} p-4 lg:p-5`}><Heading title="Revenus par ville" subtitle="Chiffre d’affaires en dirhams (MAD)"/>
                  <div className="mt-4 grid gap-3.5">{visibleCities.map(c => <div key={c.code}><div className="mb-1.5 flex justify-between gap-2 text-sm font-bold"><span>{c.name}</span><span className="tabular-nums">{num(Math.round(c.revenue))} <span className="font-medium text-quiet">MAD</span></span></div><div className="h-2 overflow-hidden rounded-full bg-[#eef3eb]"><div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${c.revenue / Math.max(...visibleCities.map(c => c.revenue), 1) * 100}%`, backgroundColor: c.color }}/></div></div>)}</div>
                  <button className={`${control} mt-4 text-[#326747]`} onClick={() => navigate('villes')}>Explorer les villes <Icon name="arrow" size={16}/></button>
                </section>
              </div>
              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <section className={`${panel} min-w-0 p-5`}><Heading title="Pannes et annulations" subtitle={`Fenêtre glissante de 10 min · ${fmt(snap.kpis?.faults)} pannes et ${fmt(snap.kpis?.cancels)} annulations sur l’ensemble du réseau`}/><Table headers={['Début', 'Ville', 'Événements', 'Pannes', 'Annulations']} rows={list(snap.rates).filter(r => region(r.city)).slice(0, 12).map(r => [windowLabel(r.window_start), r.city, fmt(r.events), `${fmt(Number(r.fault_rate || 0) * 100, 1)} %`, `${fmt(Number(r.cancel_rate || 0) * 100, 1)} %`])}/></section>
                <section className={`${panel} min-w-0 p-5`}><Heading title="Véhicules à retirer" subtitle="3 pannes signalées ou plus · ensemble du réseau"/><Table headers={['Véhicule', 'Pannes', 'Trajets']} rows={list(snap.faulty_vehicles).map(v => [v.vehicle_id, fmt(v.faults), fmt(v.trips)])}/></section>
              </div>
              <section className={`${panel} mt-4 min-w-0 p-5`}><Heading title="Fenêtres Gold" subtitle="12 lignes les plus récentes, une par ville et par fenêtre · heure du Maroc"/><Table headers={['Début', 'Ville', 'Trajets', 'Revenus (MAD)', 'Durée moyenne']} rows={[...gold].filter(w => region(w.city)).sort((a, b) => parseWindow(b.window_start) - parseWindow(a.window_start)).slice(0, 12).map(w => [windowLabel(w.window_start), w.city, fmt(w.trips_ended), fmt(w.revenue_mad, 2), `${fmt(Number(w.avg_duration_s || 0) / 60, 1)} min`])}/></section>
            </>}

            {view === 'villes' && <>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{visibleCities.map(c => <article key={c.code} className={`${panel} p-5`}><h2 className="text-sm font-bold text-quiet">{c.name}</h2><p className="mt-2 font-display text-2xl font-extrabold tracking-tight">{fmt(c.revenue)} <span className="text-sm text-quiet">MAD</span></p><p className="mt-2 text-sm text-quiet">{fmt(c.trips)} trajets · {fmt(c.stations)} stations</p></article>)}</div>
              <section className={`${panel} mt-4 p-5`}><Heading title="Performance par ville et véhicule" subtitle="Agrégats calculés par Spark à partir des trajets terminés"/><Table headers={['Ville', 'Véhicule', 'Trajets', 'Revenus (MAD)', 'Durée moyenne']} rows={rows.map(r => [r.name, r.type, num(r.trips), num(Math.round(r.revenue)), `${fmt(r.duration, 1)} min`])}/></section>
            </>}

            {view === 'graphe' && <>
              <NetworkMap key={activeMapCity} snapshot={snap} city={activeMapCity} cities={city === ALL_CITIES ? cityNames : []} onCity={setMapCity}/>
              <div className="grid gap-4 xl:grid-cols-2">
                <section className={`${panel} min-w-0 p-5`}><Heading title="Stations centrales" subtitle="10 premières stations selon le score PageRank"/><Table headers={['Station', 'Ville', 'Score']} rows={ranks.slice(0, 10).map(s => [s.name, s.city, fmt(s.pagerank, 3)])}/></section>
                <section className={`${panel} min-w-0 p-5`}><Heading title="Corridors les plus fréquentés" subtitle="Trajets par liaison orientée"/><Table headers={['Source', 'Destination', 'Trajets']} rows={corridors.map(c => [stationName(c.src), stationName(c.dst), num(c.trip_count)])}/></section>
              </div>
            </>}

            {view === 'reequilibrage' && <div className="grid gap-4 xl:grid-cols-2">
              {[
                { title: 'Stations à vider', hint: 'Stations saturées où les camions récupèrent des véhicules', data: saturated },
                { title: 'Stations à remplir', hint: 'Stations qui se vident et reçoivent des véhicules', data: depleted },
              ].map(group => <section key={group.title} className={`${panel} min-w-0 p-5`}><Heading title={group.title} subtitle={group.hint}/><Table headers={['Station', 'Ville', 'Missions proposées']} rows={group.data.slice(0, 10).map(s => [s.name, s.city, fmt(s.count)])}/></section>)}
              <section className={`${panel} min-w-0 p-5 xl:col-span-2`}>
                <Heading title="Missions camions" subtitle="Seuil : |solde net| / capacité ≥ 0,35. Les transferts les plus urgents apparaissent en premier."/>
                <Table headers={['Mission', 'Ville', 'Transfert', 'Véhicules', 'Distance']} rows={missions.slice(0, missionLimit).map((m, i) => [
                  `M-${String(i + 1).padStart(3, '0')}`,
                  <><span className="block">{m.city}</span><span className="text-xs text-quiet">{periods[m.period] || m.period}</span></>,
                  <><span className="block font-bold">{m.from_name || m.from_id} → {m.to_name || m.to_id}</span><span className="mt-1 block text-xs text-quiet">{m.motif}</span></>,
                  fmt(m.vehicles),
                  `${fmt(m.distance_km, 1)} km`,
                ])}/>
                {missions.length > 0 && <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-quiet"><span>{Math.min(missionLimit, missions.length)} missions affichées sur {missions.length}</span>{missionLimit < missions.length && <button type="button" className={control} onClick={() => setMissionLimit(n => n + 12)}>Afficher plus de missions</button>}</div>}
              </section>
            </div>}

            {view === 'qualite' && <Quality pipeline={snap.pipeline || {}} sessions={snap.sessions || {}}/>}
          </>}

          {view === 'lakehouse' && <>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{layers.map(l => <section key={l.key} className={`${panel} p-5`}><div className={`mb-4 grid size-11 place-items-center rounded-xl ${l.color}`}><Icon name="layers"/></div><Heading title={l.name} subtitle={l.desc}/>{lake ? <><p className="mt-4 font-display text-3xl font-extrabold tracking-tight">{fmt(lake.layers?.[l.key]?.objects)} <span className="text-sm font-bold tracking-normal text-quiet">objets</span></p><p className="mt-1 text-sm text-quiet">{volume(lake.layers?.[l.key]?.bytes)}</p></> : <p className="mt-4 inline-flex rounded-full bg-[#f6eee1] px-3 py-1.5 text-xs font-bold text-[#704c1f]">{lakeError ? 'Indisponible' : 'Chargement…'}</p>}</section>)}</div>
            <section className={`${panel} mt-4 p-5`}><Heading title="Snapshot Gold" subtitle="Source des indicateurs dans MinIO"/><code className="mt-4 block rounded-xl bg-[#eef3eb] p-3 text-sm break-all">gold/dashboard/snapshot.json</code><p className="mt-4 text-sm text-quiet">{snapshot ? `Dernier snapshot publié le ${dateTime(snap.generated_at)} (heure du Maroc).` : 'Aucun snapshot chargé.'} Actualisation automatique toutes les 20 secondes.</p></section>
            <section className={`${panel} mt-4 min-w-0 p-5`}><Heading title="Tables du lake" subtitle={lake ? `${fmt(lake.objects)} objets au total · volume par préfixe` : 'Objets et volume par préfixe'}/><Table headers={['Préfixe', 'Objets', 'Volume']} rows={list(lake?.tables).map(t => [t.path, fmt(t.objects), volume(t.bytes)])}/></section>
          </>}
        </div>
        <footer className="mt-5 flex flex-wrap justify-between gap-2 border-t border-line pt-4 text-sm text-quiet"><span>Pedali.ma · Cockpit d’exploitation</span><button onClick={() => navigate('lakehouse')} className="-my-2 inline-flex min-h-11 items-center gap-2 font-bold hover:underline"><Icon name="layers" size={16}/>Source Gold · MinIO</button></footer>
      </main>
    </div>
  </div>
}
