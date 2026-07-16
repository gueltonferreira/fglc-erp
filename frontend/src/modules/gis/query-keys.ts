import type { GisSearchFilters } from '@/modules/gis/types/gis'

export const gisQueryKeys = {
  all: ['gis'] as const,
  map: (developmentId: string) => ['gis', 'map', developmentId] as const,
  dossier: (lotId: string) => ['gis', 'dossier', lotId] as const,
  developmentMap: (developmentId: string) => ['gis', 'development-map', developmentId] as const,
  search: (developmentId: string, filters: GisSearchFilters) =>
    ['gis', 'search', developmentId, filters] as const,
}

export const GIS_MAP_POLL_MS = 15_000
