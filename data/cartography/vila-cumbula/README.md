# Vila Cumbula — Cartografia (Fase 1)

Fonte oficial: `source/vila-cumbula-planta-oficial.pdf`

## Saídas

| Ficheiro | Descrição |
|----------|-----------|
| `output/vila-cumbula.planta.svg` | Planta vectorial UTM (EPSG:32737), camadas ruas/limites/lotes/áreas irregulares |
| `output/vila-cumbula.georef.json` | Transformação afim px→UTM e GCPs |
| `output/vila-cumbula.scale-validation.json` | Validação escala 1:2000 |
| `output/vila-cumbula.qa-report.json` | Relatório QA completo |
| `output/vila-cumbula-raster.png` + `.pgw` + `.prj` | Raster georreferenciado para QGIS |

## Reprocessar

```bash
backend/.venv/bin/python data/cartography/vila-cumbula/scripts/prepare_planta.py
```

## Fase 1.5 — Auditoria cartográfica (concluída)

Página: `/cartography/vila-cumbula/validate`

Gerar catálogo de 759 lotes + assets:

```bash
backend/.venv/bin/python data/cartography/vila-cumbula/scripts/export_validation_assets.py
backend/.venv/bin/python data/cartography/vila-cumbula/scripts/build_audit_catalog.py
```

Funcionalidades: pesquisa por nº de lote, zoom, checklist, navegação anterior/seguinte, export JSON de auditoria (localStorage + download).

## Fase 2

- OCR/validação da numeração de lotes contra inventário
- Associação `lot.id` ↔ polígonos
- Import GeoJSON via API GIS
