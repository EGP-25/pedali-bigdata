import Link from './link'
import { fmt, list, type PedaliData } from './data'
import { Arrow, Brand, Mark, blackButton, mono } from './brand'
import CampaignPhoto from './campaign-photo'

const atlas = [
  { name: 'Casablanca', code: 'CAS', coordinates: '33.57° N / 7.59° O', description: 'De Casa Voyageurs à la Corniche, suivez les déplacements et les stations centrales de Casablanca.' },
  { name: 'Rabat', code: 'RAB', coordinates: '34.02° N / 6.84° O', description: 'Entre les gares et les quartiers de Rabat, comparez les trajets et les revenus du réseau.' },
  { name: 'Marrakech', code: 'RAK', coordinates: '31.63° N / 7.98° O', description: 'Explorez les corridors de Marrakech et repérez les stations à réapprovisionner.' },
  { name: 'Tanger', code: 'TNG', coordinates: '35.76° N / 5.83° O', description: 'Consultez l’activité des stations de Tanger et les liaisons empruntées par les usagers.' },
]

const modules = [
  ['Vue réseau', 'L’activité dans le temps et les revenus par ville.', 'reseau'],
  ['Villes', 'Comparer l’usage des vélos et des trottinettes.', 'villes'],
  ['Graphe', 'Repérer les stations centrales et les corridors.', 'graphe'],
  ['Rééquilibrage', 'Voir où les véhicules manquent et les transferts proposés.', 'reequilibrage'],
  ['Qualité et flux', 'Contrôler la complétude, la latence et le débit du pipeline.', 'qualite'],
  ['Lakehouse', 'Consulter l’état des couches Bronze, Silver et Gold.', 'lakehouse'],
]

export default function HomePage({ data }: { data: PedaliData }) {
  return <div className="min-h-screen bg-paper text-[#18241c]">
    <header className="relative z-10 border-b border-[#18241c]">
      <div className="mx-auto flex min-h-[76px] max-w-[1660px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-2 md:px-10">
        <Brand/>
        <nav aria-label="Navigation principale" className="order-3 flex min-w-0 flex-[1_0_100%] flex-wrap items-center gap-x-5 font-bold sm:order-none sm:flex-initial lg:gap-x-8">
          <a href="#atlas" className="inline-flex min-h-11 items-center text-sm hover:underline">Atlas des villes</a>
          <a href="#exploitation" className="inline-flex min-h-11 items-center text-sm hover:underline">Le cockpit</a>
        </nav>
        <Link href="/cockpit" className={`${blackButton} !min-h-11`}>Ouvrir le cockpit <Arrow diagonal/></Link>
      </div>
    </header>
    <main>
      <section className="mx-auto grid max-w-[1660px] border-b border-[#18241c] lg:grid-cols-[.88fr_1.12fr]">
        <div className="relative z-[1] flex flex-col justify-center bg-acid px-5 pt-7 pb-8 sm:px-10 lg:min-h-[570px] lg:border-r lg:border-[#18241c] lg:pt-10 lg:pb-13 xl:px-13">
          <p className={`${mono} mb-5 flex items-center gap-2`}><span className="size-2 rounded-full bg-[#274531]"/> De la rue à la donnée / Maroc</p>
          <h1 className="font-poster text-[clamp(3.8rem,8.15vw,9rem)] leading-[.9] font-black tracking-[-.035em] uppercase motion-safe:animate-reveal">Le Maroc<br/><span className="block text-[.73em] italic">en mouvement.</span></h1>
          <p className="mt-6 max-w-[28rem] text-base font-medium leading-relaxed lg:text-lg">Des vélos et des trottinettes dans la rue, des données dans le cockpit. Pedali relie les trajets du quotidien aux décisions des équipes qui font tourner le réseau.</p>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Link className={`${blackButton} !min-h-13`} href="/cockpit">Explorer le cockpit <Arrow diagonal/></Link>
            <a className="inline-flex min-h-12 items-center gap-2 px-3 text-sm font-bold underline decoration-1 underline-offset-4" href="#atlas">Voir les villes <span aria-hidden="true">↓</span></a>
          </div>
        </div>
        <figure className="relative isolate m-0 min-h-[300px] overflow-hidden bg-[#725333] sm:min-h-[420px]">
          <CampaignPhoto sizes="(min-width: 1024px) 56vw, 100vw" className="object-[58%_50%] motion-safe:animate-photopan"/>
          <span className={`${mono} absolute top-4 right-4 border border-paper bg-[#18241c] px-2.5 py-2 text-paper md:top-6 md:right-6`}>33.57° N / 7.59° O</span>
          <figcaption className={`${mono} absolute right-0 bottom-0 left-0 flex flex-wrap justify-between gap-2 border-t border-paper/40 bg-[#16221b] px-5 py-3 text-paper md:px-6`}>
            <span>Fig. 01 — Casablanca</span><span>Le réseau, côté rue</span>
          </figcaption>
        </figure>
      </section>
      <div className="border-b border-[#18241c] bg-[#19281f] text-paper">
        <div className="mx-auto grid max-w-[1660px] grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_1.2fr]">
          {['Casablanca','Rabat','Marrakech','Tanger'].map((name, i) => <a key={name} href={`#ville-${i}`} className="group flex min-h-[66px] items-center justify-between gap-2 border-r border-b border-paper/25 px-5 py-2 font-poster text-2xl font-bold uppercase transition hover:bg-acid hover:text-ink lg:border-b-0 lg:px-8"><span><span className="mr-2 font-coordinate text-xs font-medium">0{i+1}</span>{name}</span><Arrow diagonal className="transition group-hover:-translate-y-0.5"/></a>)}
        </div>
      </div>
      <section id="atlas" className="mx-auto grid max-w-[1660px] gap-8 px-5 py-14 md:px-10 lg:grid-cols-[1.08fr_1fr] lg:gap-14 lg:py-20">
        <div><p className={mono}>01 / Atlas du réseau</p><h2 className="mt-3 font-poster text-[clamp(3.25rem,5.8vw,6.4rem)] leading-[.92] font-black uppercase">Quatre villes.<br/><span className="text-[#41654d] italic">Quatre rythmes.</span></h2>
          <svg viewBox="0 0 480 105" aria-hidden="true" className="mt-7 w-full max-w-[480px]" fill="none"><path d="M0 62h480M60 0v105M220 0v105M380 0v105" stroke="#bbbdb1"/><path d="M4 88h51c60 0 52-65 112-65h60c55 0 50 52 104 52h143" stroke="#345240" strokeWidth="2"/><path d="M4 88h51c60 0 52-65 112-65h60c55 0 50 52 104 52h143" stroke="#6c9748" strokeWidth="4" strokeDasharray="8 72" className="motion-safe:animate-routeflow"/>{[55,167,227,331].map((x,i) => <circle key={x} cx={x} cy={[88,23,23,75][i]} r="7" fill="#e6fc55" stroke="#18241c" strokeWidth="2"/>)}</svg>
        </div>
        <div className="border-t border-ink">
          {atlas.map((city, i) => <details key={city.code} id={`ville-${i}`} className="group scroll-mt-6 border-b border-ink [&:target]:bg-[#e6eddb]" open={i === 0}><summary className="flex min-h-[62px] cursor-pointer list-none items-center gap-3 px-2 marker:content-none [&::-webkit-details-marker]:hidden"><span className="font-coordinate text-xs font-semibold">{city.code}</span><span className="font-poster text-3xl font-bold uppercase">{city.name}</span><span className="ml-auto font-coordinate text-xl group-open:hidden" aria-hidden="true">+</span><span className="ml-auto hidden font-coordinate text-xl group-open:block" aria-hidden="true">−</span></summary>
            <div className="px-2 pb-4"><p className="max-w-md text-sm leading-relaxed">{city.description}</p><p className="mt-3 font-coordinate text-sm font-semibold">{(() => { const row = list(data.snapshot?.cities).find(c => c.city === city.name); return row ? <>{fmt(row.trips)} trajets <span className="font-normal">· {fmt(list(data.snapshot?.stations).filter(st => st.city === city.name).length)} stations</span></> : <span className="font-normal">{data.busy ? "Chargement…" : "Données indisponibles"}</span> })()}</p><p className="mt-1 font-coordinate text-xs">{city.coordinates}</p></div></details>)}
        </div>
      </section>
      <section id="exploitation" className="bg-[#19281f] text-paper">
        <div className="mx-auto grid max-w-[1660px] gap-8 px-5 py-14 md:px-10 lg:grid-cols-[1.02fr_1fr] lg:gap-14 lg:py-20">
          <div><p className={`${mono} text-acid`}>02 / Exploitation</p><h2 className="mt-3 font-poster text-[clamp(3.5rem,7.5vw,7rem)] leading-[.92] font-black uppercase">Ce que la rue<br/><span className="text-acid italic">nous raconte.</span></h2><p className="mt-5 max-w-md text-base leading-relaxed">Six vues pour passer du trajet individuel à la lecture du réseau. Le cockpit présente les indicateurs calculés par Spark et enregistrés dans le lac de données.</p><Link href="/cockpit" className="mt-6 inline-flex min-h-12 items-center gap-3 bg-acid px-4 font-bold text-ink hover:bg-white">Ouvrir mon espace <Arrow diagonal/></Link></div>
          <ol className="border-t border-paper/35">
            {modules.map(([name, copy, id], i) => <li key={id} className="border-b border-paper/35"><Link href={`/cockpit#${id}`} className="group grid min-h-[72px] grid-cols-[auto_1fr_auto] items-center gap-3 px-2 py-2 transition hover:bg-paper/10"><span className="font-coordinate text-xs text-acid">0{i + 1}</span><span><span className="block font-poster text-2xl leading-tight font-bold uppercase">{name}</span><span className="text-sm text-paper">{copy}</span></span><Arrow diagonal className="text-acid transition group-hover:-translate-y-0.5"/></Link></li>)}
          </ol>
        </div>
      </section>
    </main>
    <footer className="mx-auto flex max-w-[1660px] flex-wrap items-center justify-between gap-3 px-5 py-5 md:px-10"><Brand/><span className={`${mono} flex items-center gap-2`}><Mark className="size-6"/>Mobilité partagée · Maroc</span></footer>
  </div>
}
