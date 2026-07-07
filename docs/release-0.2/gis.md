# Release 0.2 — GIS Imobiliário

Documentação da feature GIS. Ver relatório: [release-0.2.md](../reports/release-0.2.md).

## Integração com workflow

O mapa lê `lots.status` sincronizado pelo `SaleLotLotSyncEffect`. Cores do mapa reflectem o estado comercial do lote.

## Formato de coordenadas (`lots.coordinates`)

```json
{
  "format": "geojson",
  "geometry": { "type": "Polygon", "coordinates": [[[x,y], ...]] },
  "centroid": [cx, cy],
  "bounds": { "minX": 0, "minY": 0, "maxX": 100, "maxY": 50 }
}
```

## Importação

1. Dados tabulares: Release 0.1.1 (`/admin/import`)
2. Geometrias: `POST /gis/developments/{id}/geometries/geojson` (match por `code` = `registry_number`)
