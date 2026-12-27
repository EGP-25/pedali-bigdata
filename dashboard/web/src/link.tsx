import type { AnchorHTMLAttributes, MouseEvent } from 'react'

export function navigateTo(href: string) {
  const url = new URL(href, window.location.href)
  if (url.href !== window.location.href) window.history.pushState(null, '', url.pathname + url.search + url.hash)
  window.dispatchEvent(new PopStateEvent('popstate'))
  if (!url.hash) window.scrollTo({ top: 0 })
}

export default function Link({ href = '/', onClick, ...props }: AnchorHTMLAttributes<HTMLAnchorElement> & { href?: string }) {
  function click(event: MouseEvent<HTMLAnchorElement>) {
    onClick?.(event)
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || props.target === '_blank') return
    if (!href.startsWith('/')) return
    event.preventDefault()
    navigateTo(href)
  }
  return <a href={href} onClick={click} {...props}/>
}
