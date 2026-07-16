import { useQuery } from '@tanstack/react-query'
import { GOOGLE_MAPS_API_KEY, GOOGLE_MAPS_MAP_ID } from '@/modules/gis/config/maps'
import { gisService } from '@/modules/gis/services/gis'

export function useGoogleMapsCredentials() {
  const envKey = GOOGLE_MAPS_API_KEY?.trim() ?? ''
  const envMapId = GOOGLE_MAPS_MAP_ID?.trim() ?? ''

  const { data, isLoading } = useQuery({
    queryKey: ['gis', 'theme'],
    queryFn: () => gisService.getTheme(),
    enabled: !envKey,
    staleTime: 60_000,
  })

  const apiKey = envKey || data?.google_maps_api_key?.trim() || ''
  const mapId = envMapId || data?.google_maps_map_id?.trim() || undefined

  return {
    apiKey,
    mapId,
    loading: !envKey && isLoading,
    configured: Boolean(apiKey),
  }
}
