import { Link } from 'react-router-dom'
import type { ListingCard as Listing } from '../api.ts'
import { availableFrom, bhk, hueFor, rupees } from '../format.ts'
import PhotoPlaceholder from './PhotoPlaceholder.tsx'

export default function ListingCard({ listing }: { listing: Listing }) {
  return (
    <Link to={`/listings/${listing.id}`} className="card">
      <PhotoPlaceholder hue={hueFor(listing.id)} label={listing.property_type}>
        {listing.is_verified && <span className="badge badge-verified">✓ Verified</span>}
      </PhotoPlaceholder>
      <div className="card-body">
        <div className="card-price">
          {rupees(listing.rent)}
          <span className="muted">/month</span>
        </div>
        <h3 className="card-title">{listing.title}</h3>
        <p className="muted">
          {listing.locality}, {listing.city}
          {listing.distance_km !== null && ` · ${listing.distance_km} km away`}
        </p>
        <p className="specs">
          {bhk(listing.bedrooms, listing.property_type)} · {listing.bathrooms} bath ·{' '}
          {listing.area_sqft.toLocaleString('en-IN')} sq ft · {listing.furnishing}
        </p>
        <div className="tags">
          {listing.preferences.map((p) => (
            <span key={p.code} className={`tag tag-${p.code}`}>
              {p.label}
            </span>
          ))}
        </div>
        <p className="available">{availableFrom(listing.available_from)}</p>
      </div>
    </Link>
  )
}
