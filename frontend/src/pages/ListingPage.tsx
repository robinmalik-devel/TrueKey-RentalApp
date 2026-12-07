import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, api, type ListingDetail, type Tag } from '../api.ts'
import PhotoPlaceholder from '../components/PhotoPlaceholder.tsx'
import { availableFrom, bhk, hueFor, rupees } from '../format.ts'

function TagSection({ title, tags, note }: { title: string; tags: Tag[]; note?: string }) {
  if (tags.length === 0) return null
  return (
    <section className="detail-section">
      <h2>{title}</h2>
      {note && <p className="muted small">{note}</p>}
      <div className="tags">
        {tags.map((t) => (
          <span key={t.code} className={`tag tag-${t.code}`}>
            {t.label}
          </span>
        ))}
      </div>
    </section>
  )
}

export default function ListingPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  // 'default' means the page was opened directly, so there are no results to go back to.
  const goBack = () => (location.key === 'default' ? navigate('/') : navigate(-1))
  const [result, setResult] = useState<{
    id: string
    listing: ListingDetail | null
    error: string | null
  } | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    api
      .getListing(id, ctrl.signal)
      .then((listing) => setResult({ id, listing, error: null }))
      .catch((e: Error) => {
        if (e.name === 'AbortError') return
        const error =
          e instanceof ApiError && e.status === 404
            ? 'This listing is no longer available.'
            : e.message
        setResult({ id, listing: null, error })
      })
    return () => ctrl.abort()
  }, [id])

  const current = result?.id === id ? result : null
  const listing = current?.listing ?? null
  const error = current?.error ?? null

  if (error) {
    return (
      <div className="empty">
        <p>{error}</p>
        <Link to="/">← Back to search</Link>
      </div>
    )
  }
  if (!listing) return <p className="empty">Loading…</p>

  const { lat, lng } = listing.approx_location
  const facts: [string, string][] = [
    ['Type', `${bhk(listing.bedrooms, listing.property_type)} ${listing.property_type.toLowerCase()}`],
    ['Bathrooms', String(listing.bathrooms)],
    ['Area', `${listing.area_sqft.toLocaleString('en-IN')} sq ft`],
    ['Furnishing', listing.furnishing],
    [
      'Floor',
      listing.floor === null
        ? '—'
        : `${listing.floor === 0 ? 'Ground' : listing.floor}${listing.total_floors ? ` of ${listing.total_floors}` : ''}`,
    ],
    ['Availability', availableFrom(listing.available_from)],
  ]

  return (
    <article className="detail">
      <button type="button" className="link-button back-link" onClick={goBack}>
        ← Back to results
      </button>

      <PhotoPlaceholder hue={hueFor(listing.id)} label="Live walkthrough video coming soon" large>
        {listing.is_verified && <span className="badge badge-verified">✓ Verified listing</span>}
      </PhotoPlaceholder>

      <div className="detail-layout">
        <div>
          <h1 className="detail-title">{listing.title}</h1>
          <p className="muted">
            {listing.locality}, {listing.city} {listing.pincode} ·{' '}
            <a
              href={`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=15/${lat}/${lng}`}
              target="_blank"
              rel="noreferrer"
            >
              Approximate location
            </a>
          </p>

          <dl className="facts">
            {facts.map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>

          {listing.description && (
            <section className="detail-section">
              <h2>About this home</h2>
              <p>{listing.description}</p>
            </section>
          )}

          <TagSection
            title="Who can rent"
            tags={listing.preferences}
            note="The owner has said up front who they're happy to rent to."
          />
          <TagSection title="Safety" tags={listing.safety_features} />
          <TagSection title="Amenities" tags={listing.amenities} />
        </div>

        <aside className="price-box">
          <div className="card-price">
            {rupees(listing.rent)}
            <span className="muted">/month</span>
          </div>
          <dl className="price-lines">
            <div>
              <dt>Security deposit</dt>
              <dd>{rupees(listing.deposit)}</dd>
            </div>
            <div>
              <dt>Maintenance</dt>
              <dd>{listing.maintenance ? `${rupees(listing.maintenance)}/month` : 'Included'}</dd>
            </div>
          </dl>
          <p className="owner">
            Listed by <strong>{listing.owner_name}</strong>
          </p>
          <button type="button" className="button-primary" disabled title="Coming soon">
            Book a visit
          </button>
          <p className="muted small">Visit booking opens with tenant login.</p>
        </aside>
      </div>
    </article>
  )
}
