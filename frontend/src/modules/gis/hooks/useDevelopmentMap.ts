import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { gisService } from '@/modules/gis/services/gis'
import { GIS_MAP_POLL_MS, gisQueryKeys } from '@/modules/gis/query-keys'
import type { GisSearchFilters } from '@/modules/gis/types/gis'

export function useDevelopmentMapData(developmentId: string) {
  return useQuery({
    queryKey: gisQueryKeys.map(developmentId),
    queryFn: () => gisService.getMap(developmentId),
    enabled: !!developmentId,
    staleTime: 5_000,
    refetchInterval: GIS_MAP_POLL_MS,
    refetchIntervalInBackground: false,
  })
}

export function useLotDossier(lotId: string | null) {
  return useQuery({
    queryKey: gisQueryKeys.dossier(lotId ?? ''),
    queryFn: () => gisService.getDossier(lotId!),
    enabled: !!lotId,
    staleTime: 5_000,
    refetchInterval: lotId ? GIS_MAP_POLL_MS : false,
    refetchIntervalInBackground: false,
  })
}

export function useGisLotSearch(developmentId: string, filters: GisSearchFilters, enabled: boolean) {
  return useQuery({
    queryKey: gisQueryKeys.search(developmentId, filters),
    queryFn: () => gisService.search(developmentId, filters),
    enabled: enabled && !!developmentId,
    staleTime: 10_000,
  })
}

export function useGeoJsonImport(developmentId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (featureCollection: { type: string; features: unknown[] }) =>
      gisService.importGeoJson(developmentId, featureCollection),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: gisQueryKeys.all })
    },
  })
}

export function invalidateGisMapQueries(
  queryClient: ReturnType<typeof useQueryClient>,
  _developmentId?: string,
) {
  void queryClient.invalidateQueries({ queryKey: gisQueryKeys.all })
}
