/** Google Maps JavaScript API — chave pública do frontend (restrita por domínio no GCP). */
export const GOOGLE_MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined

export const GOOGLE_MAPS_MAP_ID = import.meta.env.VITE_GOOGLE_MAPS_MAP_ID as string | undefined

export const DEFAULT_MAP_CENTER = { lat: -25.969, lng: 32.589 }

export const DEFAULT_MAP_ZOOM = 16

export type GoogleMapTypeId = 'roadmap' | 'satellite' | 'terrain' | 'hybrid'

export const MAP_TYPE_OPTIONS: Array<{ id: GoogleMapTypeId; label: string }> = [
  { id: 'roadmap', label: 'Rua' },
  { id: 'satellite', label: 'Satélite' },
  { id: 'terrain', label: 'Terreno' },
  { id: 'hybrid', label: 'Híbrido' },
]
