import { Link, Route, Routes } from 'react-router-dom'
import SearchPage from './pages/SearchPage.tsx'
import ListingPage from './pages/ListingPage.tsx'

export default function App() {
  return (
    <>
      <header className="site-header">
        <div className="container header-inner">
          <Link to="/" className="logo">
            <span className="logo-mark" aria-hidden>
              ⌂
            </span>
            TrueKey
          </Link>
          <span className="tagline">Every flat filmed live. Every owner verified.</span>
        </div>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<SearchPage />} />
          <Route path="/listings/:id" element={<ListingPage />} />
          <Route path="*" element={<p className="empty">Page not found.</p>} />
        </Routes>
      </main>
    </>
  )
}
