export type Tag = { code: string; label: string }

export type ListingCard = {
  id: string
  title: string
  property_type: string
  bedrooms: number
  bathrooms: number
  area_sqft: number
  furnishing: string
  rent: number
  deposit: number
  locality: string
  city: string
  available_from: string
  preferences: Tag[]
  is_verified: boolean
  distance_km: number | null
  created_at: string
}

export type ListingDetail = ListingCard & {
  description: string
  floor: number | null
  total_floors: number | null
  maintenance: number
  pincode: string
  safety_features: Tag[]
  amenities: Tag[]
  approx_location: { lat: number; lng: number }
  owner_name: string
  verified_at: string | null
}

export type Page<T> = {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type FilterOptions = {
  cities: string[]
  property_types: Tag[]
  furnishing: Tag[]
  preferences: Tag[]
  safety_features: Tag[]
  amenities: Tag[]
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`/api/v1${path}`, { signal, headers: { Accept: 'application/json' } })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const message = Object.values(body).flat().join(' ') || res.statusText
    throw new ApiError(res.status, message)
  }
  return res.json() as Promise<T>
}

export const api = {
  searchListings: (params: URLSearchParams, signal?: AbortSignal) =>
    get<Page<ListingCard>>(`/listings/?${params}`, signal),
  getListing: (id: string, signal?: AbortSignal) =>
    get<ListingDetail>(`/listings/${encodeURIComponent(id)}/`, signal),
  filterOptions: (signal?: AbortSignal) => get<FilterOptions>('/listings/filters/', signal),
}
