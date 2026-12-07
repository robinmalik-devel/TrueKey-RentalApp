import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, type FilterOptions, type ListingCard as Listing, type Page } from '../api.ts'
import Filters from '../components/Filters.tsx'
import ListingCard from '../components/ListingCard.tsx'

const PAGE_SIZE = 12

const SORTS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'rent_asc', label: 'Rent: low to high' },
  { value: 'rent_desc', label: 'Rent: high to low' },
]

export default function SearchPage() {
  const [params, setParams] = useSearchParams()
  const [options, setOptions] = useState<FilterOptions | null>(null)
  // Results remember which query they answer, so `loading` is derived, not stored.
  const [result, setResult] = useState<{
    query: string
    page: Page<Listing> | null
    error: string | null
  } | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    api.filterOptions(ctrl.signal).then(setOptions).catch(() => {})
    return () => ctrl.abort()
  }, [])

  const query = params.toString()
  useEffect(() => {
    const ctrl = new AbortController()
    api
      .searchListings(new URLSearchParams(query), ctrl.signal)
      .then((page) => setResult({ query, page, error: null }))
      .catch((e: Error) => {
        if (e.name !== 'AbortError') setResult({ query, page: null, error: e.message })
      })
    return () => ctrl.abort()
  }, [query])

  const loading = result?.query !== query
  // Keep showing the previous results (dimmed) while the next ones load.
  const page = result?.page ?? null
  const error = loading ? null : (result?.error ?? null)

  /** Apply filter changes; any change other than paging goes back to page 1. */
  const update = (updates: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(updates)) {
      if (value === null || value === '') next.delete(key)
      else next.set(key, value)
    }
    if (!('page' in updates)) next.delete('page')
    setParams(next)
  }

  const pageNumber = Number(params.get('page') ?? '1')
  const totalPages = page ? Math.max(1, Math.ceil(page.count / PAGE_SIZE)) : 1
  const hasFilters = [...params.keys()].some((k) => k !== 'page' && k !== 'ordering')

  return (
    <>
      <section className="hero">
        <h1>Find a home you can trust</h1>
        <p className="muted">
          Live-filmed flats, KYC-verified owners, and clear rules on who can rent.
        </p>
      </section>

      <Filters options={options} params={params} onChange={update} />

      <div className="results-bar">
        <p className="muted" aria-live="polite">
          {loading ? 'Searching…' : page && `${page.count} ${page.count === 1 ? 'home' : 'homes'}`}
          {hasFilters && (
            <button type="button" className="link-button" onClick={() => setParams({})}>
              Clear filters
            </button>
          )}
        </p>
        <select
          className="input input-small"
          aria-label="Sort by"
          value={params.get('ordering') ?? 'newest'}
          onChange={(e) => update({ ordering: e.target.value === 'newest' ? null : e.target.value })}
        >
          {SORTS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      {error && <p className="error">Couldn't load listings: {error}</p>}

      {page && page.results.length === 0 && !loading && (
        <p className="empty">No homes match these filters yet. Try widening your budget or city.</p>
      )}

      <div className={`grid${loading ? ' grid-loading' : ''}`}>
        {page?.results.map((listing) => (
          <ListingCard key={listing.id} listing={listing} />
        ))}
      </div>

      {page && totalPages > 1 && (
        <nav className="pager" aria-label="Pages">
          <button
            type="button"
            className="button-secondary"
            disabled={!page.previous}
            onClick={() => update({ page: pageNumber > 2 ? String(pageNumber - 1) : null })}
          >
            ← Previous
          </button>
          <span className="muted">
            Page {pageNumber} of {totalPages}
          </span>
          <button
            type="button"
            className="button-secondary"
            disabled={!page.next}
            onClick={() => update({ page: String(pageNumber + 1) })}
          >
            Next →
          </button>
        </nav>
      )}
    </>
  )
}
