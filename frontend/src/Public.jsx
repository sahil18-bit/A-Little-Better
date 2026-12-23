import { useState } from 'react'
import BlurText from './bits/BlurText'
import SpotlightCard from './bits/SpotlightCard'
const still = matchMedia('(prefers-reduced-motion: reduce)').matches
const features = [['Habit tracking', 'Streaks and a year-long view of showing up.'], ['Personal timetable', 'A different rhythm for every day.'], ['Tasks', 'Due dates, subtasks and a simple board.'], ['Notes and journal', 'A quiet page that saves as you write.'], ['Long-term progress', 'Compare weeks, months and years.']]

export function Landing() {
  const title = 'A little better, every day.'
  return <div className="public">
    <header><b className="logo">A Little Better</b><a href="#features">Features</a><a href="/login">Sign in</a></header>
    <section className="lead">
      <h1 aria-label={title}>{still ? title : <span aria-hidden="true"><BlurText text={title} delay={90} /></span>}</h1>
      <p>One calm place for your habits, your week, your tasks and your thoughts.</p>
      <a className="cta" href="/login">Get started</a>
    </section>
    <figure aria-label="Sample dashboard"><h2>Good morning</h2><div>
      {[['Habits', '✓ Read', '✓ Walk', '○ Stretch'], ['Schedule', '09:00 College', '17:00 Gym', '21:00 Reading'], ['Tasks', '✓ Email', '○ Revise notes', '○ Plan week']].map(([t, ...rows]) => <article key={t}><h3>{t}</h3>{rows.map(r => <p key={r}>{r}</p>)}</article>)}
    </div><figcaption>A preview with sample entries</figcaption></figure>
    <section id="features" className="features">{features.map(([t, d]) => <SpotlightCard key={t} theme="light" spotlightColor="#82947A" intensity={0.08} flare={false}><h2>{t}</h2><p>{d}</p></SpotlightCard>)}</section>
    <footer>A Little Better, a personal planner and journal.</footer>
  </div>
}

export function Login() {
  const [busy, setBusy] = useState(false)
  const error = new URLSearchParams(location.search).get('error')
  return <div className="public lead">
    <a href="/">A Little Better</a><h1>Welcome back</h1>
    {error && <p role="alert">{error === 'config' ? 'Google sign-in is not set up yet. Add the credentials described in the README.' : 'Sign-in did not finish. Please try again.'}</p>}
    <a className="cta" href="/auth/google" onClick={() => setBusy(true)}>{busy ? 'Opening Google…' : 'Continue with Google'}</a>
  </div>
}
