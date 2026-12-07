import { Link, Route, Routes } from 'react-router-dom'
import { RequireAuth } from './auth.tsx'
import UserMenu from './components/UserMenu.tsx'
import ListingPage from './pages/ListingPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import SearchPage from './pages/SearchPage.tsx'
import WelcomePage from './pages/WelcomePage.tsx'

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
          <div className="header-actions">
            <UserMenu />
          </div>
        </div>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<SearchPage />} />
          <Route path="/listings/:id" element={<ListingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/welcome"
            element={
              <RequireAuth>
                <WelcomePage />
              </RequireAuth>
            }
          />
          <Route path="*" element={<p className="empty">Page not found.</p>} />
        </Routes>
      </main>
    </>
  )
}
