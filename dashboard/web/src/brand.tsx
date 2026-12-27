import Link from './link'

export function Arrow({ diagonal = false, className = '' }: { diagonal?: boolean; className?: string }) {
  return <svg aria-hidden="true" className={`size-5 shrink-0 ${className}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d={diagonal ? 'M5 19 19 5M7 5h12v12' : 'M3 12h17m-7-7 7 7-7 7'}/></svg>
}

export function Mark({ className = '' }: { className?: string }) {
  return <svg aria-hidden="true" className={className} viewBox="0 0 40 36" fill="none"><path d="M7 24a8 8 0 0 0 13 5l8-8a5 5 0 0 0-7-7l-9 9m21-11a8 8 0 0 0-13-5l-8 8a5 5 0 0 0 7 7l9-9" stroke="currentColor" strokeWidth="3.2" strokeLinecap="square"/><path d="M4 31h6M30 5h6" stroke="currentColor" strokeWidth="2"/></svg>
}

export function Brand() {
  return <Link href="/" aria-label="Pedali.ma — accueil" className="inline-flex min-h-11 items-center gap-1.5"><Mark className="size-9"/><span className="font-display text-[27px] leading-none font-extrabold tracking-[-.09em]">pedali<span className="text-[#42614c]">.ma</span></span></Link>
}

export const blackButton = 'inline-flex min-h-12 items-center justify-center gap-3 bg-[#18241c] px-4 py-2 text-sm font-bold text-white transition hover:bg-[#354b3b]'
export const mono = 'font-coordinate text-sm font-medium uppercase tracking-[.06em]'
