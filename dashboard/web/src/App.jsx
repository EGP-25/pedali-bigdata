import { useEffect, useState } from 'react'
import Dashboard from './dashboard'
import HomePage from './home'
import { usePedaliData } from './data'

const legacy = ['overview', 'cities', 'graph', 'rebalance', 'quality', 'lake', 'reseau', 'villes', 'graphe', 'reequilibrage', 'qualite', 'lakehouse']

function readRoute() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  const hash = window.location.hash.slice(1)
  if (path === '/' && legacy.includes(hash)) return 'cockpit'
  if (['/cockpit', '/demo', '/connexion'].includes(path)) return 'cockpit'
  if (path === '/') return 'home'
  return 'missing'
}

export default function App() {
  const [route, setRoute] = useState(readRoute)
  const data = usePedaliData()

  useEffect(() => {
    const sync = () => setRoute(readRoute())
    window.addEventListener('popstate', sync)
    window.addEventListener('hashchange', sync)
    return () => {
      window.removeEventListener('popstate', sync)
      window.removeEventListener('hashchange', sync)
    }
  }, [])

  useEffect(() => {
    document.title = route === 'cockpit' ? 'Cockpit — Pedali.ma' : 'Pedali.ma — Le Maroc en mouvement'
  }, [route])

  if (route === 'cockpit') return <Dashboard data={data}/>
  if (route === 'home') return <HomePage data={data}/>
  return <main className="grid min-h-screen place-content-center bg-paper p-6 text-center text-ink">
    <h1 className="font-poster text-6xl font-black uppercase">Page introuvable</h1>
    <a href="/" className="mt-5 font-bold underline">Retour à l’accueil</a>
  </main>
}
