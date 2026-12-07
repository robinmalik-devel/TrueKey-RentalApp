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

export type SupportedCity = { name: string; lat: number; lng: number }

export type FilterOptions = {
  cities: string[]
  supported_cities: SupportedCity[]
  property_types: Tag[]
  furnishing: Tag[]
  preferences: Tag[]
  safety_features: Tag[]
  amenities: Tag[]
}

export type ListingStatus = 'draft' | 'in_review' | 'live' | 'rented' | 'archived'

/** Everything an owner fills in. Tag fields are lists of codes. */
export type ListingInput = {
  title: string
  description: string
  property_type: string
  bedrooms: number
  bathrooms: number
  area_sqft: number
  furnishing: string
  floor: number | null
  total_floors: number | null
  rent: number
  deposit: number
  maintenance: number
  available_from: string
  address_line: string
  locality: string
  city: string
  pincode: string
  location: { lat: number; lng: number }
  preferences: string[]
  safety_features: string[]
  amenities: string[]
}

export type OwnerListing = ListingInput & {
  id: string
  status: ListingStatus
  is_editable: boolean
  review_note: string
  verified_at: string | null
  created_at: string
  updated_at: string
}

export type CursorPage<T> = { next: string | null; previous: string | null; results: T[] }

export type Role = 'tenant' | 'owner' | 'verifier' | 'admin'

export type User = {
  id: string
  phone: string
  name: string
  role: Role
  status: string
  trust_level: number
  created_at: string
}

export type OtpRequested = { expires_in: number; resend_after: number; dev_code?: string }

export type LoginResult = { access: string; refresh: string; is_new_user: boolean; user: User }

/** DRF errors come as {detail: "..."} or {field: ["..."]}. */
export class ApiError extends Error {
  status: number
  fields: Record<string, string[]>
  constructor(status: number, body: unknown) {
    const fields: Record<string, string[]> = {}
    let detail = ''
    if (body && typeof body === 'object') {
      for (const [key, value] of Object.entries(body)) {
        // SimpleJWT adds {code: "token_not_valid", messages: [...]} beside detail;
        // a field that happens to be named "code" arrives as a list instead.
        if (key === 'messages' || (key === 'code' && typeof value === 'string')) continue
        const messages = (Array.isArray(value) ? value : [value]).map(String)
        if (key === 'detail' || key === 'non_field_errors') detail = messages.join(' ')
        else fields[key] = messages
      }
    }
    super(detail || Object.values(fields).flat().join(' ') || `Request failed (${status})`)
    this.status = status
    this.fields = fields
  }
}

// --- Tokens -----------------------------------------------------------------
// Stored in localStorage so a login survives reloads and is shared by tabs.
// Access tokens last 15 minutes; refresh tokens 30 days and rotate on use.
const ACCESS_KEY = 'truekey.access'
const REFRESH_KEY = 'truekey.refresh'

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
  REFRESH_KEY,
}

const sessionEndedListeners = new Set<() => void>()
export function onSessionEnded(listener: () => void) {
  sessionEndedListeners.add(listener)
  return () => sessionEndedListeners.delete(listener)
}

let refreshing: Promise<string | null> | null = null

/** Get a new access token. Concurrent callers share one refresh request. */
function refreshAccess(): Promise<string | null> {
  refreshing ??= (async () => {
    const refresh = tokens.refresh
    if (!refresh) return null
    const res = await fetch('/api/v1/auth/token/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
    })
    if (res.ok) {
      const data = (await res.json()) as { access: string; refresh?: string }
      tokens.set(data.access, data.refresh ?? refresh)
      return data.access
    }
    // Another tab may have rotated the token a moment ago; use its result.
    if (tokens.refresh && tokens.refresh !== refresh) return tokens.access
    tokens.clear()
    sessionEndedListeners.forEach((fn) => fn())
    return null
  })().finally(() => {
    refreshing = null
  })
  return refreshing
}

// --- Requests ---------------------------------------------------------------
type RequestOptions = {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  auth?: boolean
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, auth = false } = opts
  const send = (access: string | null) =>
    fetch(`/api/v1${path}`, {
      method,
      signal,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
        ...(access && { Authorization: `Bearer ${access}` }),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })

  let res = await send(auth ? tokens.access : null)
  if (res.status === 401 && auth) {
    const access = await refreshAccess()
    if (access) res = await send(access)
  }
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  searchListings: (params: URLSearchParams, signal?: AbortSignal) =>
    request<Page<ListingCard>>(`/listings/?${params}`, { signal }),
  getListing: (id: string, signal?: AbortSignal) =>
    request<ListingDetail>(`/listings/${encodeURIComponent(id)}/`, { signal }),
  filterOptions: (signal?: AbortSignal) =>
    request<FilterOptions>('/listings/filters/', { signal }),

  requestCode: (phone: string) =>
    request<OtpRequested>('/auth/otp/request/', { method: 'POST', body: { phone } }),
  verifyCode: (phone: string, code: string) =>
    request<LoginResult>('/auth/otp/verify/', { method: 'POST', body: { phone, code } }),
  logout: (refresh: string) =>
    request<void>('/auth/logout/', { method: 'POST', body: { refresh } }),
  me: (signal?: AbortSignal) => request<User>('/me/', { auth: true, signal }),
  updateMe: (changes: Partial<Pick<User, 'name' | 'role'>>) =>
    request<User>('/me/', { method: 'PATCH', body: changes, auth: true }),

  myListings: (signal?: AbortSignal) =>
    request<CursorPage<OwnerListing>>('/my/listings/', { auth: true, signal }),
  myListing: (id: string, signal?: AbortSignal) =>
    request<OwnerListing>(`/my/listings/${encodeURIComponent(id)}/`, { auth: true, signal }),
  createListing: (data: ListingInput) =>
    request<OwnerListing>('/my/listings/', { method: 'POST', body: data, auth: true }),
  updateListing: (id: string, data: Partial<ListingInput>) =>
    request<OwnerListing>(`/my/listings/${encodeURIComponent(id)}/`, {
      method: 'PATCH',
      body: data,
      auth: true,
    }),
  deleteListing: (id: string) =>
    request<void>(`/my/listings/${encodeURIComponent(id)}/`, { method: 'DELETE', auth: true }),
  listingAction: (id: string, action: 'submit' | 'withdraw' | 'archive') =>
    request<OwnerListing>(`/my/listings/${encodeURIComponent(id)}/${action}/`, {
      method: 'POST',
      auth: true,
    }),
}
