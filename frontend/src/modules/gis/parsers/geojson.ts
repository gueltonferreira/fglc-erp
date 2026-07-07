/** Parser GeoJSON — preparado para importação de parcelamento real. */
export function parseGeoJsonFeatureCollection(payload: {
  type?: string
  features?: Array<{
    geometry?: unknown
    properties?: Record<string, unknown>
  }>
}): Array<{ code?: string; geometry: unknown }> {
  return (payload.features ?? []).map((feature) => ({
    code:
      (feature.properties?.code as string) ||
      (feature.properties?.Código as string) ||
      (feature.properties?.codigo as string),
    geometry: feature.geometry,
  }))
}
