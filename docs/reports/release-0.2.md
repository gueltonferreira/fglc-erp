# Release 0.2 — GIS Imobiliário

**Estado:** Concluída  
**Data:** 2026-07-02  
**Objectivo:** Transformar o parcelamento da Vila Cumbula no centro da plataforma.

## Módulo GIS

Menu: **Empreendimentos → Mapa** (`/map?development={id}`)

## Arquitectura

### Backend (`backend/app/modules/gis/`)

| Componente | Ficheiro |
|------------|----------|
| Constantes e tema | `constants.py` |
| Geometria (GeoJSON/SVG/DXF) | `services/geometry.py` |
| Lotes no mapa | `services/gis_lot_service.py` |
| Dossiê digital | `services/gis_dossier_service.py` |
| API REST | `api/router.py` |

### Frontend (`frontend/src/modules/gis/`)

| Componente | Ficheiro |
|------------|----------|
| MapCanvas | `components/MapCanvas.tsx` |
| LotPolygon | `components/LotPolygon.tsx` |
| MapToolbar | `components/MapToolbar.tsx` |
| MapLegend | `components/MapLegend.tsx` |
| LotDetailsDrawer | `components/LotDetailsDrawer.tsx` |
| LayerManager | `components/LayerManager.tsx` |
| SearchPanel | `components/SearchPanel.tsx` |

## Objecto Lote (GIS)

```typescript
{
  id, code, polygon, centroid, area, status,
  deal_id, client_id, workflow_id
}
```

## Estados e cores

| Estado | Código | Cor |
|--------|--------|-----|
| Disponível | `available` | Verde |
| Reservado | `reserved` | Âmbar |
| Em Pagamento | `in_payment` | Azul |
| Quitado | `sold` | Roxo |
| Cancelado | `cancelled` | Cinza |
| Bloqueado | `blocked` | Vermelho |

Sistema de temas: API `GET /gis/theme` + `DEFAULT_GIS_THEME` no frontend.

## Dossiê Digital (clique no lote)

Cliente · Negócio · Workflow · Pagamentos · Contratos · Documentos · Timeline · Observações

## Pesquisa e filtros

- Código, Cliente, Quadra, Estado
- Destaque visual no mapa dos resultados

## Interacção

- Zoom (roda do rato + toolbar)
- Pan (arrastar)
- Selecção múltipla (Shift+clique)

## Importação de geometrias (preparado)

| Formato | Estado |
|---------|--------|
| GeoJSON | API `POST /gis/developments/{id}/geometries/geojson` |
| SVG | Parser stub (`parsers/svg.ts`) |
| DXF | Parser stub (`parsers/dxf.ts`) |

**Sem imagens estáticas** — renderização vectorial SVG com polígonos reais de `lots.coordinates`.

## API

| Método | Endpoint |
|--------|----------|
| GET | `/api/v1/gis/theme` |
| GET | `/api/v1/gis/developments/{id}/map` |
| POST | `/api/v1/gis/lots/search` |
| GET | `/api/v1/gis/lots/{id}/dossier` |
| POST | `/api/v1/gis/developments/{id}/geometries/geojson` |

## Migração

```bash
alembic upgrade head  # 011 — developments.gis_config
```

## Testes

- `backend/tests/test_gis_geometry.py`
- `frontend/src/modules/gis/gis.test.ts`

## Próximo passo (Vila Cumbula)

1. Importar 759 lotes via Release 0.1.1 (dados tabulares)
2. Importar parcelamento GeoJSON com polígonos reais
3. Abrir `/map?development={vila-cumbula-id}`
