import { lazy, Suspense } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Globe2, Layers3, Orbit, Radio, ShieldCheck, TrendingUp } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'

const AtlasMap = lazy(() => import('./AtlasMap'))
const features = [
  [Radio, 'Live event ingestion', 'Follow geopolitical reports on a timeline. Select a location to see the event on the globe.'],
  [Layers3, 'Trace the evidence', 'Inspect the sources behind each event and follow recorded links to sectors and assets.'],
  [TrendingUp, 'Monitor your exposure', 'Track holdings and watchlists alongside price history, alerts and relevant events.'],
  [Orbit, 'ATLAS, evidence-grounded', 'Ask ATLAS to explain the selected evidence, change your view or brief you on your watchlist.'],
] as const

export default function LandingPage() {
  const { user, status } = useAuth()
  const publicWeb = import.meta.env.MODE === 'publicweb'
  const signedIn = status === 'authenticated' && user !== null
  const action = <Link to={signedIn || publicWeb ? '/dashboard' : '/register'}
    className="inline-flex items-center justify-center gap-3 rounded-lg bg-[#80e6ce] px-4 py-3 text-sm font-semibold text-[#06231f] transition-colors hover:bg-[#a3f5df]">
    {publicWeb ? 'Explore public workspace' : signedIn ? 'Open workspace' : 'Create account'} <ArrowRight size={16} />
  </Link>

  return (
    <div className="h-dvh overflow-y-auto overflow-x-hidden scroll-smooth bg-[#071014] text-[#f1f8f7]">
      <header className="border-b border-white/10">
        <div className="mx-auto flex h-20 max-w-[1320px] items-center justify-between px-5 sm:px-10 lg:px-16">
          <Link to="/" className="flex items-center gap-2 text-lg font-semibold tracking-tight sm:text-xl">
            <Globe2 size={26} className="text-[#80e6ce]" /> MarketAtlas
          </Link>
          <nav className="flex items-center gap-5 text-sm text-[#c4d3d5] sm:gap-8">
            <a href="#workspace" className="hidden hover:text-white md:block">Workspace</a>
            <a href="#sources" className="hidden hover:text-white md:block">Data sources</a>
            {!publicWeb && !signedIn && <Link className="hover:text-white" to="/login">Sign in</Link>}
            <span className={publicWeb ? 'text-xs sm:text-sm' : 'hidden sm:block'}>{action}</span>
          </nav>
        </div>
      </header>
      <main>
        <section className="relative isolate border-b border-white/10">
          <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_75%_44%,#113539,transparent_52%)]" />
          <div className="mx-auto grid max-w-[1320px] items-center px-5 pt-14 sm:px-10 md:grid-cols-[1fr_1fr] md:py-14 lg:px-16 xl:py-16">
            <div className="relative z-10">
              <div className="mb-6 flex items-center gap-3 font-mono text-[11px] tracking-[.18em] text-[#80e6ce] uppercase">
                <span className="h-px w-8 bg-current" /> Geopolitical intelligence
              </div>
              <h1 className="max-w-[610px] text-[clamp(2.65rem,5vw,4.6rem)] leading-[1.055] font-semibold tracking-[-.055em]">
                Connect world events to the markets they move
              </h1>
              <p className="mt-6 max-w-[490px] text-base leading-relaxed text-[#acbfc4] lg:text-lg">
                Explore events on a world map, trace their sources and see which companies and assets are linked to each story.
              </p>
              <div className="mt-8 flex items-center gap-6">
                {action}
                {!publicWeb && !signedIn && <Link to="/login" className="text-sm font-medium hover:text-[#80e6ce]">Sign in</Link>}
              </div>
              {signedIn && <p className="mt-4 text-sm text-[#acbfc4]">Welcome back, {user.display_name}</p>}
            </div>
            <figure className="relative -mx-4 aspect-[640/580] md:-mr-10">
              <Suspense fallback={null}><AtlasMap /></Suspense>
              <figcaption className="absolute right-6 bottom-3 font-mono text-[9px] tracking-[.14em] text-[#8da8aa] uppercase">Illustrative routes</figcaption>
            </figure>
          </div>
        </section>
        <section id="workspace" className="mx-auto grid max-w-[1320px] gap-8 px-5 py-14 sm:grid-cols-2 sm:px-10 lg:grid-cols-4 lg:px-16">
          {(publicWeb ? [
            [Radio, 'Publisher reports', 'Browse recent headlines from UN News and the Federal Reserve.'],
            [Layers3, 'Trace the evidence', 'Open original sources and inspect the time of publication.'],
            [Globe2, 'Explore the globe', 'Locate countries mentioned in a headline or explore illustrative routes.'],
            [Orbit, 'Ask ATLAS', 'Use typed commands to explore a country or explain a selected report.'],
          ] as const : features).map(([Icon, title, body]) => <article key={title}>
            <Icon className="mb-5 text-[#80e6ce]" size={22} />
            <h2 className="mb-2 font-semibold tracking-tight">{title}</h2>
            <p className="text-sm leading-6 text-[#a0b4b8]">{body}</p>
          </article>)}
        </section>
        <section id="sources" className="border-t border-white/10 bg-[#0b191e]">
          <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-6 px-5 py-12 sm:px-10 lg:px-16">
            <div className="max-w-2xl">
              <h2 className="flex items-center gap-2 text-xl font-semibold"><ShieldCheck className="text-[#80e6ce]" /> The no-fabrication guarantee</h2>
              <p className="mt-3 text-sm leading-6 text-[#a0b4b8]">{publicWeb ? 'This read-only edition uses UN News and Federal Reserve feeds. Accounts, portfolio simulations and market quotes require the full server.' : 'Check reports from GDELT, UN News and the Federal Reserve alongside available market data.'} The evidence panel identifies gaps, and the timeline labels simulated events. A price move alone cannot establish a cause.</p>
            </div>
            {action}
          </div>
        </section>
      </main>
    </div>
  )
}
