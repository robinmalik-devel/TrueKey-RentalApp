const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export const rupees = (n: number) => inr.format(n)

/** '+919876543210' -> '+91 98765 43210' */
export function formatPhone(phone: string) {
  return phone.replace(/^\+91(\d{5})(\d{5})$/, '+91 $1 $2')
}

export function availableFrom(iso: string) {
  const date = new Date(`${iso}T00:00:00`)
  if (date <= new Date()) return 'Available now'
  return `From ${date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}`
}

export function bhk(bedrooms: number, propertyType: string) {
  return propertyType === 'Studio' ? 'Studio' : `${bedrooms} BHK`
}

/** Stable hue per listing, for the photo placeholder until live capture lands. */
export function hueFor(id: string) {
  let h = 0
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) % 360
  return h
}
