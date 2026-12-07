import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ApiError,
  api,
  type FilterOptions,
  type ListingInput,
  type OwnerListing,
  type Tag,
} from '../api.ts'
import MapPicker from '../components/MapPicker.tsx'
import { rupees } from '../format.ts'

// Numbers are kept as strings while editing so fields can be empty.
type Form = {
  title: string
  description: string
  property_type: string
  bedrooms: string
  bathrooms: string
  area_sqft: string
  furnishing: string
  floor: string
  total_floors: string
  rent: string
  deposit: string
  maintenance: string
  available_from: string
  address_line: string
  locality: string
  city: string
  pincode: string
  location: { lat: number; lng: number } | null
  preferences: string[]
  safety_features: string[]
  amenities: string[]
}
type Field = keyof Form

const EMPTY: Form = {
  title: '',
  description: '',
  property_type: 'apartment',
  bedrooms: '2',
  bathrooms: '1',
  area_sqft: '',
  furnishing: 'semi',
  floor: '',
  total_floors: '',
  rent: '',
  deposit: '',
  maintenance: '0',
  available_from: new Date().toLocaleDateString('en-CA'), // YYYY-MM-DD, local time
  address_line: '',
  locality: '',
  city: '',
  pincode: '',
  location: null,
  preferences: [],
  safety_features: [],
  amenities: [],
}

const STEPS: { title: string; fields: Field[] }[] = [
  {
    title: 'Basics',
    fields: ['title', 'description', 'property_type', 'bedrooms', 'bathrooms', 'area_sqft', 'furnishing', 'floor', 'total_floors'],
  },
  { title: 'Rent', fields: ['rent', 'deposit', 'maintenance', 'available_from'] },
  { title: 'Location', fields: ['city', 'locality', 'address_line', 'pincode', 'location'] },
  { title: 'Who can rent', fields: ['preferences', 'safety_features', 'amenities'] },
  { title: 'Review', fields: [] },
]

const REQUIRED: Partial<Record<Field, string>> = {
  title: 'Add a title.',
  area_sqft: 'Add the carpet area.',
  rent: 'Add the monthly rent.',
  deposit: 'Add the deposit (0 if none).',
  available_from: 'Pick a date.',
  city: 'Choose a city.',
  locality: 'Add the locality.',
  address_line: 'Add the address.',
  pincode: 'Add the PIN code.',
  location: 'Drop a pin on the map.',
  preferences: 'Pick at least one type of tenant.',
}

function fromListing(l: OwnerListing): Form {
  const str = (n: number | null) => (n === null ? '' : String(n))
  return {
    ...l,
    bedrooms: str(l.bedrooms),
    bathrooms: str(l.bathrooms),
    area_sqft: str(l.area_sqft),
    floor: str(l.floor),
    total_floors: str(l.total_floors),
    rent: str(l.rent),
    deposit: str(l.deposit),
    maintenance: str(l.maintenance),
  }
}

function toInput(f: Form): ListingInput {
  const num = (s: string) => Number(s)
  const optional = (s: string) => (s.trim() === '' ? null : Number(s))
  return {
    ...f,
    title: f.title.trim(),
    description: f.description.trim(),
    bedrooms: num(f.bedrooms),
    bathrooms: num(f.bathrooms),
    area_sqft: num(f.area_sqft),
    floor: optional(f.floor),
    total_floors: optional(f.total_floors),
    rent: num(f.rent),
    deposit: num(f.deposit),
    maintenance: num(f.maintenance || '0'),
    location: f.location!,
  }
}

function missing(form: Form, fields: Field[]) {
  const errors: Partial<Record<Field, string>> = {}
  for (const field of fields) {
    const message = REQUIRED[field]
    if (!message) continue
    const value = form[field]
    const empty = value === null || (Array.isArray(value) ? value.length === 0 : String(value).trim() === '')
    if (empty) errors[field] = message
  }
  return errors
}

function FieldBox({
  label,
  error,
  hint,
  children,
}: {
  label: string
  error?: string
  hint?: string
  children: ReactNode
}) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && !error && <small className="muted">{hint}</small>}
      {error && <small className="form-error">{error}</small>}
    </label>
  )
}

function TagPicker({
  tags,
  selected,
  onChange,
}: {
  tags: Tag[]
  selected: string[]
  onChange: (codes: string[]) => void
}) {
  return (
    <div className="chip-group">
      {tags.map((t) => {
        const on = selected.includes(t.code)
        return (
          <button
            key={t.code}
            type="button"
            className={`chip${on ? ' chip-active' : ''}`}
            aria-pressed={on}
            onClick={() => onChange(on ? selected.filter((c) => c !== t.code) : [...selected, t.code])}
          >
            {t.label}
          </button>
        )
      })}
    </div>
  )
}

export default function ListingEditorPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [options, setOptions] = useState<FilterOptions | null>(null)
  const [form, setForm] = useState<Form>(EMPTY)
  const [existing, setExisting] = useState<OwnerListing | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [step, setStep] = useState(0)
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState<'draft' | 'submit' | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    api.filterOptions(ctrl.signal).then(setOptions).catch(() => {})
    if (id) {
      api
        .myListing(id, ctrl.signal)
        .then((l) => {
          setExisting(l)
          setForm(fromListing(l))
        })
        .catch((e: Error) => {
          if (e.name !== 'AbortError') setLoadError(e instanceof ApiError && e.status === 404 ? 'Listing not found.' : e.message)
        })
    }
    return () => ctrl.abort()
  }, [id])

  if (loadError) return <p className="empty">{loadError}</p>
  if (id && !existing) return <p className="empty">Loading…</p>
  if (existing && !existing.is_editable) {
    return (
      <div className="auth-card stack">
        <h1>This listing can't be edited right now</h1>
        <p className="muted">
          Only drafts can be edited. {existing.status === 'in_review' && 'Withdraw it from review first.'}
        </p>
        <Link to="/my/listings">← Back to my listings</Link>
      </div>
    )
  }

  const set = <K extends Field>(field: K, value: Form[K]) => {
    setForm((f) => ({ ...f, [field]: value }))
    setErrors((e) => ({ ...e, [field]: undefined }))
  }
  const text = (field: Field) => ({
    value: form[field] as string,
    onChange: (e: { target: { value: string } }) => set(field, e.target.value as never),
    'aria-invalid': !!errors[field],
  })
  const digits = (field: Field, max = 9) => ({
    ...text(field),
    inputMode: 'numeric' as const,
    onChange: (e: { target: { value: string } }) => set(field, e.target.value.replace(/\D/g, '').slice(0, max) as never),
  })

  const city = options?.supported_cities.find((c) => c.name === form.city)
  const mapCentre = city ?? options?.supported_cities[0] ?? { lat: 20.59, lng: 78.96 }

  const goTo = (target: number) => {
    // Only check required fields when moving forward.
    if (target > step) {
      const stepErrors = missing(form, STEPS[step].fields)
      if (Object.keys(stepErrors).length) {
        setErrors(stepErrors)
        return
      }
    }
    setErrors({})
    setFormError(null)
    setStep(target)
    window.scrollTo({ top: 0 })
  }

  const save = async (submit: boolean) => {
    const allErrors = missing(form, STEPS.flatMap((s) => s.fields))
    if (Object.keys(allErrors).length) {
      setErrors(allErrors)
      setStep(STEPS.findIndex((s) => s.fields.some((f) => f in allErrors)))
      return
    }
    setSaving(submit ? 'submit' : 'draft')
    setFormError(null)
    try {
      const saved = existing
        ? await api.updateListing(existing.id, toInput(form))
        : await api.createListing(toInput(form))
      setExisting(saved) // a retry after a failed submit must update, not create again
      if (submit) await api.listingAction(saved.id, 'submit')
      navigate('/my/listings', { state: { flash: submit ? 'Submitted for review.' : 'Draft saved.' } })
    } catch (e) {
      if (e instanceof ApiError && Object.keys(e.fields).length) {
        const fieldErrors = Object.fromEntries(
          Object.entries(e.fields).map(([k, v]) => [k, v.join(' ')]),
        ) as Partial<Record<Field, string>>
        setErrors(fieldErrors)
        const target = STEPS.findIndex((s) => s.fields.some((f) => f in fieldErrors))
        if (target >= 0) setStep(target)
        setFormError('Some details need fixing.')
      } else {
        setFormError((e as Error).message)
      }
    } finally {
      setSaving(null)
    }
  }

  const label = (tags: Tag[] | undefined, code: string) => tags?.find((t) => t.code === code)?.label ?? code

  return (
    <div className="editor">
      <Link to="/my/listings" className="back-link">
        ← My listings
      </Link>
      <h1>{existing ? 'Edit listing' : 'List your property'}</h1>
      {existing?.review_note && (
        <p className="notice notice-warning">
          <strong>Reviewer's note:</strong> {existing.review_note}
        </p>
      )}

      <ol className="stepper">
        {STEPS.map((s, i) => (
          <li key={s.title}>
            <button
              type="button"
              className={i === step ? 'current' : i < step ? 'done' : ''}
              onClick={() => goTo(i)}
              aria-current={i === step ? 'step' : undefined}
            >
              <span className="step-number">{i + 1}</span>
              {s.title}
            </button>
          </li>
        ))}
      </ol>

      <form
        className="editor-card"
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          if (step < STEPS.length - 1) goTo(step + 1)
        }}
      >
        {step === 0 && (
          <div className="form-grid">
            <div className="span-2">
              <FieldBox label="Title" error={errors.title} hint="For example: Sunny 2 BHK near Indiranagar metro">
                <input className="input" maxLength={120} {...text('title')} />
              </FieldBox>
            </div>
            <FieldBox label="Property type" error={errors.property_type}>
              <select className="input" {...text('property_type')}>
                {options?.property_types.map((t) => (
                  <option key={t.code} value={t.code}>
                    {t.label}
                  </option>
                ))}
              </select>
            </FieldBox>
            <FieldBox label="Furnishing" error={errors.furnishing}>
              <select className="input" {...text('furnishing')}>
                {options?.furnishing.map((t) => (
                  <option key={t.code} value={t.code}>
                    {t.label}
                  </option>
                ))}
              </select>
            </FieldBox>
            <FieldBox label="Bedrooms" error={errors.bedrooms}>
              <input className="input" {...digits('bedrooms', 2)} />
            </FieldBox>
            <FieldBox label="Bathrooms" error={errors.bathrooms}>
              <input className="input" {...digits('bathrooms', 2)} />
            </FieldBox>
            <FieldBox label="Carpet area (sq ft)" error={errors.area_sqft}>
              <input className="input" {...digits('area_sqft', 5)} />
            </FieldBox>
            <div className="form-pair">
              <FieldBox label="Floor" error={errors.floor} hint="0 for ground">
                <input className="input" {...digits('floor', 3)} />
              </FieldBox>
              <FieldBox label="of total" error={errors.total_floors}>
                <input className="input" {...digits('total_floors', 3)} />
              </FieldBox>
            </div>
            <div className="span-2">
              <FieldBox label="Description" error={errors.description} hint="What makes it a good home? Light, neighbours, commute, rules.">
                <textarea className="input" rows={4} {...text('description')} />
              </FieldBox>
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="form-grid">
            <FieldBox label="Monthly rent (₹)" error={errors.rent}>
              <input className="input" {...digits('rent', 7)} />
            </FieldBox>
            <FieldBox
              label="Security deposit (₹)"
              error={errors.deposit}
              hint={form.rent ? `${form.deposit ? (Number(form.deposit) / Number(form.rent)).toFixed(1) : 0} months' rent` : undefined}
            >
              <input className="input" {...digits('deposit', 8)} />
            </FieldBox>
            <FieldBox label="Maintenance per month (₹)" error={errors.maintenance} hint="0 if included in rent">
              <input className="input" {...digits('maintenance', 6)} />
            </FieldBox>
            <FieldBox label="Available from" error={errors.available_from}>
              <input className="input" type="date" {...text('available_from')} />
            </FieldBox>
          </div>
        )}

        {step === 2 && (
          <div className="form-grid">
            <FieldBox label="City" error={errors.city}>
              <select className="input" {...text('city')}>
                <option value="">Choose a city</option>
                {options?.supported_cities.map((c) => (
                  <option key={c.name}>{c.name}</option>
                ))}
              </select>
            </FieldBox>
            <FieldBox label="Locality" error={errors.locality} hint="Shown publicly, e.g. Koramangala">
              <input className="input" maxLength={80} {...text('locality')} />
            </FieldBox>
            <div className="span-2">
              <FieldBox label="Full address" error={errors.address_line} hint="Private. Only shared with tenants you approve for a visit.">
                <input className="input" maxLength={200} {...text('address_line')} />
              </FieldBox>
            </div>
            <FieldBox label="PIN code" error={errors.pincode}>
              <input className="input" {...digits('pincode', 6)} />
            </FieldBox>
            <div className="span-2">
              <span className="field-label">Location on map</span>
              <MapPicker value={form.location} centre={mapCentre} onChange={(p) => set('location', p)} />
              {errors.location && <small className="form-error">{errors.location}</small>}
            </div>
          </div>
        )}

        {step === 3 && options && (
          <div className="stack-lg">
            <div>
              <h2 className="field-label">Who are you happy to rent to?</h2>
              <p className="muted small">Shown as clear tags so tenants know up front. Pick all that apply.</p>
              <TagPicker tags={options.preferences} selected={form.preferences} onChange={(v) => set('preferences', v)} />
              {errors.preferences && <small className="form-error">{errors.preferences}</small>}
            </div>
            <div>
              <h2 className="field-label">Safety</h2>
              <TagPicker tags={options.safety_features} selected={form.safety_features} onChange={(v) => set('safety_features', v)} />
            </div>
            <div>
              <h2 className="field-label">Amenities</h2>
              <TagPicker tags={options.amenities} selected={form.amenities} onChange={(v) => set('amenities', v)} />
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="review">
            <h2>{form.title}</h2>
            <p className="muted">
              {form.locality}, {form.city} {form.pincode}
            </p>
            <dl className="facts">
              <div>
                <dt>Rent</dt>
                <dd>{form.rent && rupees(Number(form.rent))}/month</dd>
              </div>
              <div>
                <dt>Deposit</dt>
                <dd>{form.deposit && rupees(Number(form.deposit))}</dd>
              </div>
              <div>
                <dt>Size</dt>
                <dd>
                  {form.bedrooms} bed · {form.bathrooms} bath · {form.area_sqft} sq ft
                </dd>
              </div>
              <div>
                <dt>Type</dt>
                <dd>
                  {label(options?.property_types, form.property_type)}, {label(options?.furnishing, form.furnishing).toLowerCase()}
                </dd>
              </div>
              <div>
                <dt>Available</dt>
                <dd>
                  {new Date(`${form.available_from}T00:00:00`).toLocaleDateString('en-IN', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                  })}
                </dd>
              </div>
              <div>
                <dt>Open to</dt>
                <dd>{form.preferences.map((c) => label(options?.preferences, c)).join(', ') || '—'}</dd>
              </div>
            </dl>
            <p className="muted small">
              After you submit, our team checks the details before the listing goes live. You can't edit it while it's in
              review, but you can withdraw it.
            </p>
          </div>
        )}

        {formError && (
          <p className="form-error" role="alert">
            {formError}
          </p>
        )}

        <div className="editor-actions">
          {step > 0 && (
            <button type="button" className="button-secondary" onClick={() => goTo(step - 1)}>
              Back
            </button>
          )}
          <span className="spacer" />
          {step < STEPS.length - 1 ? (
            <button type="submit" className="button-primary button-inline">
              Next: {STEPS[step + 1].title}
            </button>
          ) : (
            <>
              <button type="button" className="button-secondary" disabled={!!saving} onClick={() => void save(false)}>
                {saving === 'draft' ? 'Saving…' : 'Save as draft'}
              </button>
              <button type="button" className="button-primary button-inline" disabled={!!saving} onClick={() => void save(true)}>
                {saving === 'submit' ? 'Submitting…' : 'Submit for review'}
              </button>
            </>
          )}
        </div>
      </form>
    </div>
  )
}
