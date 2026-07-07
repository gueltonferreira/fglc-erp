import { api } from '@/services/api'
import type {
  GisLotDossier,
  GisMapData,
  GisSearchFilters,
} from '@/modules/gis/types/gis'

export const gisService = {
  getMap: (developmentId: string) =>
    api.get<GisMapData>(`/gis/developments/${developmentId}/map`).then((r) => r.data),

  getTheme: () => api.get('/gis/theme').then((r) => r.data),

  search: (developmentId: string, filters: GisSearchFilters) =>
    api
      .post<{ items: GisMapData['lots']; total: number }>('/gis/lots/search', {
        development_id: developmentId,
        ...filters,
      })
      .then((r) => r.data),

  getDossier: (lotId: string) =>
    api.get<GisLotDossier>(`/gis/lots/${lotId}/dossier`).then((r) => r.data),

  importGeoJson: (
    developmentId: string,
    featureCollection: {
      type: string
      features: unknown[]
    }
  ) =>
    api
      .post(`/gis/developments/${developmentId}/geometries/geojson`, {
        feature_collection: featureCollection,
      })
      .then((r) => r.data),
}
