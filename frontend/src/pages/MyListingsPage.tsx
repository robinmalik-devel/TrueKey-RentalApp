import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, type ListingStatus, type OwnerListing } from '../api.ts'
import { rupees } from '../format.ts'

const STATUS: Record<ListingStatus, { label: string; help: string }> = {
  draft: { label: 'Draft', help: 'Only you can see this. Submit it when ready.' },
  in_review: { label: 'In review', help: "We're checking the details. Usually within a day." },
  live: { label: 'Live', help: 'Visible to tenants in search.' },
  rented: { label: 'Rented', help: 'Marked as rented.' },
  archived: { label: 'Archived', help: 'Hidden from search.' },
}

export default function MyListingsPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const [listings, setListings] = useState<OwnerListing[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [flash, setFlash] = useState<string | null>((location.state as { flash?: string } | null)?.flash ?? null)

  const load = useCallback((signal?: AbortSignal) => {
    return api
      .myListings(signal)
      .then((page) => setListings(page.results))
      .catch((e: Error) => {
        if (e.name !== 'AbortError') setError(e.message)
      })
  }, [])

  useEffect(() => {
    const ctrl = new AbortController()
    void load(ctrl.signal)
    // Clear the flash from history so a reload doesn't show it again.
    navigate('.', { replace: true, state: null })
    return () => ctrl.abort()
  }, [load, navigate])

  const act = async (listing: OwnerListing, action: 'submit' | 'withdraw' | 'archive' | 'delete') => {
    if (action === 'delete' && !confirm(`Delete the draft "${listing.title}"? This can't be undone.`)) return
    if (action === 'archive' && !confirm(`Take "${listing.title}" off the site?`)) return
    setBusyId(listing.id)
    setError(null)
    try {
      if (action === 'delete') await api.deleteListing(listing.id)
      else await api.listingAction(listing.id, action)
      setFlash(
        { submit: 'Submitted for review.', withdraw: 'Moved back to draft.', archive: 'Archived.', delete: 'Draft deleted.' }[action],
      )
      await load()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="my-listings">
      <div className="page-head">
        <h1>My listings</h1>
        <Link to="/my/listings/new" className="button-primary button-inline">
          + List a property
        </Link>
      </div>

      {flash && (
        <p className="notice notice-success" role="status">
          {flash}
        </p>
      )}
      {error && <p className="notice notice-error">{error}</p>}

      {listings === null && !error && <p className="empty">Loading…</p>}
      {listings?.length === 0 && (
        <div className="empty">
          <p>You haven't listed anything yet.</p>
          <Link to="/my/listings/new">List your first property →</Link>
        </div>
      )}

      <ul className="owner-list">
        {listings?.map((l) => (
          <li key={l.id} className="owner-row">
            <div className="owner-row-main">
              <span className={`status status-${l.status}`}>{STATUS[l.status].label}</span>
              <h2>{l.title}</h2>
              <p className="muted">
                {l.locality}, {l.city} · {rupees(l.rent)}/month · {l.bedrooms} BHK
              </p>
              <p className="muted small">{STATUS[l.status].help}</p>
              {l.review_note && l.status === 'draft' && (
                <p className="notice notice-warning small">
                  <strong>Reviewer's note:</strong> {l.review_note}
                </p>
              )}
            </div>
            <div className="owner-row-actions">
              {l.status === 'draft' && (
                <>
                  <Link to={`/my/listings/${l.id}/edit`} className="button-secondary">
                    Edit
                  </Link>
                  <button type="button" className="button-secondary" disabled={busyId === l.id} onClick={() => void act(l, 'submit')}>
                    Submit for review
                  </button>
                  <button type="button" className="button-danger" disabled={busyId === l.id} onClick={() => void act(l, 'delete')}>
                    Delete
                  </button>
                </>
              )}
              {l.status === 'in_review' && (
                <button type="button" className="button-secondary" disabled={busyId === l.id} onClick={() => void act(l, 'withdraw')}>
                  Withdraw
                </button>
              )}
              {l.status === 'live' && (
                <>
                  <Link to={`/listings/${l.id}`} className="button-secondary">
                    View public page
                  </Link>
                  <button type="button" className="button-secondary" disabled={busyId === l.id} onClick={() => void act(l, 'archive')}>
                    Archive
                  </button>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
