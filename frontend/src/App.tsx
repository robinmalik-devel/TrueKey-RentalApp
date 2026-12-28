import type { ReactNode } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import { RequireAuth, RequireOwner } from './auth.tsx'
import UserMenu from './components/UserMenu.tsx'
import ListingEditorPage from './pages/ListingEditorPage.tsx'
import ListingPage from './pages/ListingPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import MyListingsPage from './pages/MyListingsPage.tsx'
import SearchPage from './pages/SearchPage.tsx'
import WelcomePage from './pages/WelcomePage.tsx'

function OwnerPage({ page }: { page: ReactNode }) {
  return (
    <RequireAuth>
      <RequireOwner>{page}</RequireOwner>
    </RequireAuth>
  )
}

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
            <Link to="/my/listings/new" className="header-cta">
              List your property
            </Link>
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
          <Route path="/my/listings" element={<OwnerPage page={<MyListingsPage />} />} />
          <Route path="/my/listings/new" element={<OwnerPage page={<ListingEditorPage />} />} />
          <Route path="/my/listings/:id/edit" element={<OwnerPage page={<ListingEditorPage key="edit" />} />} />
          <Route path="*" element={<p className="empty">Page not found.</p>} />
        </Routes>
      </main>
    </>
  )
}
