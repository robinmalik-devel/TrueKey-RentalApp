import type { FilterOptions } from '../api.ts'

type Props = {
  options: FilterOptions | null
  params: URLSearchParams
  onChange: (updates: Record<string, string | null>) => void
}

const BUDGETS = [
  { label: 'Any budget', min: '', max: '' },
  { label: 'Under ₹15k', min: '', max: '15000' },
  { label: '₹15k – ₹30k', min: '15000', max: '30000' },
  { label: '₹30k – ₹60k', min: '30000', max: '60000' },
  { label: '₹60k+', min: '60000', max: '' },
]

const BEDROOMS = ['1', '2', '3', '4']

export default function Filters({ options, params, onChange }: Props) {
  const budgetIndex = Math.max(
    0,
    BUDGETS.findIndex(
      (b) => b.min === (params.get('min_rent') ?? '') && b.max === (params.get('max_rent') ?? ''),
    ),
  )
  const selectedPrefs = new Set((params.get('preferences') ?? '').split(',').filter(Boolean))

  const togglePref = (code: string) => {
    const next = new Set(selectedPrefs)
    if (next.has(code)) next.delete(code)
    else next.add(code)
    onChange({ preferences: [...next].join(',') || null })
  }

  return (
    <section className="filters" aria-label="Search filters">
      <div className="filter-row">
        <input
          type="search"
          className="input search-input"
          placeholder="Search by locality or title"
          key={params.get('q') ?? ''}
          defaultValue={params.get('q') ?? ''}
          onKeyDown={(e) => {
            if (e.key === 'Enter') onChange({ q: e.currentTarget.value.trim() || null })
          }}
          onBlur={(e) => onChange({ q: e.currentTarget.value.trim() || null })}
        />
        <select
          className="input"
          aria-label="City"
          value={params.get('city') ?? ''}
          onChange={(e) => onChange({ city: e.target.value || null })}
        >
          <option value="">All cities</option>
          {options?.cities.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          className="input"
          aria-label="Budget"
          value={budgetIndex}
          onChange={(e) => {
            const b = BUDGETS[Number(e.target.value)]
            onChange({ min_rent: b.min || null, max_rent: b.max || null })
          }}
        >
          {BUDGETS.map((b, i) => (
            <option key={b.label} value={i}>
              {b.label}
            </option>
          ))}
        </select>
        <select
          className="input"
          aria-label="Furnishing"
          value={params.get('furnishing') ?? ''}
          onChange={(e) => onChange({ furnishing: e.target.value || null })}
        >
          <option value="">Any furnishing</option>
          {options?.furnishing.map((f) => (
            <option key={f.code} value={f.code}>
              {f.label}
            </option>
          ))}
        </select>
      </div>

      <div className="filter-row">
        <div className="chip-group" role="group" aria-label="Bedrooms">
          <span className="chip-label">BHK</span>
          {BEDROOMS.map((n) => {
            const active = params.get('bedrooms') === n
            return (
              <button
                key={n}
                type="button"
                className={`chip${active ? ' chip-active' : ''}`}
                aria-pressed={active}
                onClick={() => onChange({ bedrooms: active ? null : n })}
              >
                {n}+
              </button>
            )
          })}
        </div>
        <div className="chip-group" role="group" aria-label="Open to">
          <span className="chip-label">Open to</span>
          {options?.preferences.map((p) => {
            const active = selectedPrefs.has(p.code)
            return (
              <button
                key={p.code}
                type="button"
                className={`chip${active ? ' chip-active' : ''}`}
                aria-pressed={active}
                onClick={() => togglePref(p.code)}
              >
                {p.label}
              </button>
            )
          })}
        </div>
      </div>
    </section>
  )
}
