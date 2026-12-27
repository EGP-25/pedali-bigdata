import { fmt, list, type Row } from './data'

const panel = 'rounded-[20px] border border-line bg-white shadow-[0_2px_4px_#192b1610]'

export { default as NetworkMap } from "./NetworkMap"

const checks: Record<string, string> = {
  tous_les_messages_classes: 'Tous les messages sont classés',
  aucune_perte_inexpliquee: 'Aucune perte inexpliquée',
  silver_retrouve_dans_kafka: 'Silver se retrouve dans Kafka',
  aucun_doublon_silver: 'Aucun doublon dans Silver',
  quarantaine_complete: 'Quarantaine complète',
  gold_egal_silver: 'Gold égal à Silver',
}
const fates = [
  ['silver', 'Écrits dans Silver', '#387953'],
  ['doublon', 'Doublons écartés', '#a2ba66'],
  ['retard', 'Retards hors watermark', '#a3673e'],
  ['quarantaine', 'Mis en quarantaine', '#6d6256'],
  ['inexplique', 'Pertes inexpliquées', '#c0271a'],
]

export function Quality({ pipeline, sessions }: { pipeline: Row; sessions: Row }) {
  const audit = pipeline.audit
  if (!audit) return <section className={`${panel} p-5`}><h2 className="font-display text-lg font-extrabold">Audit de complétude</h2><p className="mt-2 text-sm text-quiet">Aucun audit disponible. Lancer 05c_reconcile.py.</p></section>
  const history = list(pipeline.history)
  const longest = Math.max(1, ...history.map(r => Number(r.seconds || 0)))
  const metrics = [
    ['Messages Kafka', fmt(audit.consumed)],
    ['Pertes inexpliquées', fmt(audit.fate?.inexplique || 0)],
    ['Latence médiane', `${fmt(audit.latency_s?.p50, 1)} s`],
    ['Latence p95', `${fmt(audit.latency_s?.p95, 1)} s`],
    ['Débit maximal', `${fmt(pipeline.max_throughput)} /s`],
    ['Micro-batch médian', `${fmt(pipeline.median_batch_s, 1)} s`],
  ]
  return <div className="grid gap-4">
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
      {metrics.map(([label, value]) => <article key={label} className={`${panel} p-4`}><h2 className="text-sm font-bold text-quiet">{label}</h2><p className="mt-3 font-display text-2xl font-extrabold tracking-tight tabular-nums">{value}</p></article>)}
    </div>
    <div className="grid gap-4 lg:grid-cols-2">
      <section className={`${panel} p-5`}>
        <h2 className="font-display text-lg font-extrabold">Devenir des messages</h2>
        <p className="mt-1 text-sm text-quiet">Jusqu’au batch {audit.last_batch}</p>
        <div className="mt-5 space-y-4">{fates.map(([key, label, color]) => {
          const count = Number(audit.fate?.[key] || 0)
          const share = audit.consumed ? count / audit.consumed * 100 : 0
          return <div key={key} className="text-sm"><div className="mb-1.5 flex justify-between gap-3"><span>{label}</span><strong className="tabular-nums">{fmt(count)} · {fmt(share, 2)} %</strong></div><div className="h-2 overflow-hidden rounded-full bg-[#eef3eb]"><div className="h-full rounded-full" style={{ width: `${share}%`, background: color }}/></div></div>
        })}</div>
      </section>
      <section className={`${panel} p-5`}>
        <h2 className="font-display text-lg font-extrabold">Contrôles</h2>
        <p className="mt-1 text-sm text-quiet">Audit de réconciliation du pipeline</p>
        <ul className="mt-4">{Object.entries(audit.checks || {}).map(([name, ok]) => <li key={name} className="flex justify-between gap-3 border-b border-line py-3 text-sm last:border-0"><span>{checks[name] || name.replaceAll('_', ' ')}</span><strong className={ok ? 'text-[#326747]' : 'text-[#c0271a]'}>{ok ? 'Conforme' : 'Échec'}</strong></li>)}</ul>
      </section>
      <section className={`${panel} p-5`}>
        <h2 className="font-display text-lg font-extrabold">Durée des micro-batches</h2>
        <p className="mt-1 text-sm text-quiet">Silver · secondes</p>
        <div className="mt-5 flex h-40 items-end gap-1" role="img" aria-label="Durée des derniers micro-batches Silver">
          {history.map(r => <div key={r.batch} title={`Batch ${r.batch} · ${fmt(r.rows)} messages · ${fmt(r.seconds, 1)} s`} className="min-w-[3px] flex-1 rounded-t bg-[#6a9e66]" style={{ height: `${Number(r.seconds || 0) / longest * 100}%` }}/>)}
        </div>
        <p className="mt-2 text-sm text-quiet">Maximum : {fmt(longest, 1)} s</p>
      </section>
      <section className={`${panel} p-5`}>
        <h2 className="font-display text-lg font-extrabold">Sessions usagers</h2>
        <p className="mt-1 text-sm text-quiet">Sessions séparées par 5 minutes d’inactivité</p>
        <dl className="mt-5 grid grid-cols-2 gap-3">{[
          ['Sessions', fmt(sessions.sessions)],
          ['Avec trajets enchaînés', fmt(sessions.chained)],
          ['Maximum de trajets', fmt(sessions.max_trips)],
          ['Durée moyenne', `${fmt(sessions.avg_duration_s)} s`],
        ].map(([label, value]) => <div key={label} className="rounded-xl bg-[#f3f7ee] p-4"><dt className="text-sm text-quiet">{label}</dt><dd className="mt-1 font-display text-2xl font-extrabold">{value}</dd></div>)}</dl>
      </section>
    </div>
  </div>
}
