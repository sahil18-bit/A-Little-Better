import { Component, lazy, Suspense, useEffect, useRef, useState } from 'react'
import { start } from './legacy'
import BlurText from './bits/BlurText'
import CountUp from './bits/CountUp'
import SpotlightCard from './bits/SpotlightCard'
import ClickSpark from './bits/ClickSpark'
const Aurora = lazy(() => import('./bits/Aurora'))

const path = n => n === 'Today' ? '/dashboard' : '/' + n.toLowerCase()
class Quiet extends Component { state = {}; static getDerivedStateFromError() { return { failed: true } } render() { return this.state.failed ? null : this.props.children } }

function useReduced() {
  const q = matchMedia('(prefers-reduced-motion: reduce)')
  const [v, set] = useState(q.matches)
  useEffect(() => { const f = () => set(q.matches); q.addEventListener('change', f); return () => q.removeEventListener('change', f) }, [])
  return v
}

export default function App() {
  const [me, setMe] = useState(null)
  const [view, setView] = useState(null), [fresh, setFresh] = useState(true), rev = useRef(0), still = useReduced()
  useEffect(() => { fetch('/api/me').then(r => r.ok ? r.json() : location.assign('/login')).then(setMe) }, [])
  useEffect(() => { start(v => { rev.current++; setView(v) }) }, [])
  useEffect(() => { setFresh(true); const t = setTimeout(() => setFresh(false), 1200); return () => clearTimeout(t) }, [view?.p])
  if (!view) return <p>Loading…</p>
  if (view.error) return <p role="alert">{view.error}</p>
  const { p, t, sub, body, stats, names } = view
  const cards = body.match(/<section[\s\S]*?<\/section>/g) || []
  const page = <main id="main">
    <div key={p} className={fresh ? 'page fresh' : 'page'}>
      <header className="hero">
        {p === 'Today' && !still && <div className="aurora" aria-hidden="true"><Quiet><Suspense fallback={null}>
          <Aurora colorStops={['#82947A', '#C49A64', '#82947A']} amplitude={0.6} speed={0.4} opacity={0.35} lightMode mouseInteraction={false} />
        </Suspense></Quiet></div>}
        <h1 aria-label={t}>{p === 'Today' && !still ? <span aria-hidden="true"><BlurText text={t} delay={90} /></span> : t}</h1>
        <div dangerouslySetInnerHTML={{ __html: sub }} />
      </header>
      {stats?.length > 0 && <div className="stats">{stats.map(([label, n, suffix]) => <div key={label}>
        <h2 aria-label={n + suffix}><span aria-hidden="true">{still ? n : <CountUp to={n} duration={1} />}{suffix}</span></h2><small>{label}</small>
        {suffix === '%' && <progress max="100" value={n} aria-label={label} />}
      </div>)}</div>}
      <div className="grid">{cards.map((html, i) => <SpotlightCard key={i} theme="light" spotlightColor="#82947A" intensity={0.08} borderGlow={0.25} flare={false}
        className={'shell' + (html.startsWith('<section class="wide"') ? ' wide' : '')}>
        <div key={rev.current} dangerouslySetInnerHTML={{ __html: html }} />
      </SpotlightCard>)}</div>
    </div>
  </main>
  return <>
    <nav id="nav" aria-label="Main"><b className="logo">A Little Better</b>{names.map(n => <a key={n} href={path(n)} onClick={e => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); history.pushState(null, '', path(n)); dispatchEvent(new PopStateEvent('popstate')) }} className={n === p ? 'on' : ''} aria-current={n === p ? 'page' : undefined}>{n}</a>)}
      {me && <details className="account"><summary>{me.picture && <img src={me.picture} alt="" referrerPolicy="no-referrer" />}<span>{me.name}</span></summary>
        <small>{me.email}</small><button onClick={() => fetch('/auth/logout', { method: 'POST' }).then(r => r.ok && location.assign('/'))}>Log out</button></details>}</nav>
    <div className="stage"><ClickSpark sparkColor="#82947A" sparkSize={8} sparkRadius={18} sparkCount={6} disabled={still}>{page}</ClickSpark></div>
  </>
}
