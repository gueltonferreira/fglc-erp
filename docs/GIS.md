# Módulo GIS — FGLC ERP

Mapa operacional com **Google Maps JavaScript API**. Cada polígono representa um lote real (`lots.id`) lido de PostgreSQL (`lots.coordinates` JSONB).

## Onde colocar a chave Google Maps

A chave é **só do frontend** (prefixo `VITE_`). O backend **não** precisa dela.

### Opção A — Ficheiro na raiz do projeto (recomendado)

1. Execute na raiz do repositório:

   ```bash
   ./scripts/setup-env.sh
   ```

2. Edite o ficheiro **`.env`** na raiz:

   ```env
   VITE_GOOGLE_MAPS_API_KEY=AIzaSy...sua-chave-aqui
   ```

3. Execute de novo `./scripts/setup-env.sh` para copiar a chave para `frontend/.env`.

4. Reinicie o servidor Vite:

   ```bash
   cd frontend && npm run dev
   ```

### Opção B — Apenas `frontend/.env`

Se corre `npm run dev` **sem** Docker, pode definir directamente em:

**`frontend/.env`**

```env
VITE_API_URL=/api/v1
VITE_PROXY_TARGET=http://localhost:8000
VITE_GOOGLE_MAPS_API_KEY=AIzaSy...sua-chave-aqui
```

### Opção C — Docker Compose

1. Coloque a chave em **`.env`** na raiz (como na Opção A).

2. O `docker-compose.yml` passa automaticamente:

   ```yaml
   VITE_GOOGLE_MAPS_API_KEY: ${VITE_GOOGLE_MAPS_API_KEY:-}
   ```

3. Reinicie o contentor frontend:

   ```bash
   docker compose up -d frontend
   ```

### Opção D — Produção (build estático)

Em **`.env`** na raiz antes do build:

```env
VITE_GOOGLE_MAPS_API_KEY=AIzaSy...
```

O `docker-compose.prod.yml` e `frontend/Dockerfile.prod` injectam a chave em **build time**.

---

## Google Cloud Console

1. Crie um projeto em [Google Cloud Console](https://console.cloud.google.com/).
2. Active **Maps JavaScript API**.
3. Crie uma **API Key**.
4. Restrinja a chave:
   - **Application restrictions:** HTTP referrers  
     - `http://localhost:5173/*`  
     - `http://127.0.0.1:5173/*`  
     - O seu domínio de produção (`https://erp.seudominio.co.mz/*`)
   - **API restrictions:** Maps JavaScript API

### Map ID (opcional)

Para estilos avançados do mapa:

```env
VITE_GOOGLE_MAPS_MAP_ID=seu-map-id
```

---

## Dados dos lotes (PostgreSQL)

| Tabela / coluna | Conteúdo |
|-----------------|----------|
| `lots.coordinates` | Polígono GeoJSON normalizado + cache WGS84 |
| `developments.gis_config` | CRS (ex. `EPSG:32737`), `origin_utm`, `anchor` |
| `development_maps` | Metadados do mapa oficial (PDF, campo de match) |

**Não há dados demo** no arranque por defeito (`SEED_DEMO=false`). Os polígonos vêm dos lotes cadastrados no módulo **Lotes** ou de importação GeoJSON.

---

## Importar polígonos (assistente GeoJSON)

Se um empreendimento tem lotes mas **0 polígonos**, o mapa abre automaticamente o **Assistente de importação GeoJSON**.

### Pelo mapa (`/map`)

1. Seleccione o empreendimento.
2. Se não houver geometrias, o assistente abre.
3. Carregue um ficheiro `.geojson` / `.json` (`FeatureCollection`).
4. Cada feature deve identificar o lote por:
   - `properties.lot_id` (UUID do ERP), ou
   - `properties.code` / `registry_number`, ou
   - `properties.lot_number` + `properties.block`

### Pelo módulo Lotes (`/lots`)

- Coluna **Mapa** indica se o lote tem polígono.
- Com empreendimento filtrado, use **Importar parcelamento** ou **Abrir mapa GIS**.

### API (automação)

```http
POST /api/v1/gis/developments/{development_id}/geometries/geojson
Authorization: Bearer <token>
Content-Type: application/json

{
  "feature_collection": { "type": "FeatureCollection", "features": [...] }
}
```

Permissão: `lots.update`

### Script Vila Cumbula (cartografia validada)

Com lotes já cadastrados no ERP:

```bash
cd backend
python ../data/cartography/vila-cumbula/scripts/import_geometries_to_erp.py --apply
```

---

## Ligação ao módulo Lotes

| Acção | Onde |
|-------|------|
| Ver lote no mapa | Detalhe do lote → **Ver no mapa** |
| Listar cobertura GIS | `/lots` → coluna **Mapa** |
| Importar parcelamento | `/map?development=<id>&import=1` |
| Dados comerciais no mapa | Clique no polígono → painel lateral (cliente, reserva, contrato, pagamentos) |

---

## Actualização em tempo real

O mapa faz polling a cada **5 segundos** (`GET /api/v1/gis/developments/{id}/map`). Reservas e vendas reflectem-se automaticamente nas cores:

| Cor | Estado |
|-----|--------|
| Verde | Disponível |
| Amarelo | Reservado |
| Azul | Negociação (`in_payment`) |
| Vermelho | Quitado |

---

## Resolução de problemas

| Sintoma | Solução |
|---------|---------|
| «Google Maps não configurado» | Defina `VITE_GOOGLE_MAPS_API_KEY` e reinicie o frontend |
| Mapa vazio sem polígonos | Importe GeoJSON via assistente |
| Polígonos fora do sítio | Configure `developments.gis_config.crs` e `origin_utm` |
| Erro `RefererNotAllowedMapError` | Adicione o URL em HTTP referrers na chave GCP |
| Import 0 lotes | Verifique `block` + `lot_number` ou `code` nas properties |

---

## Funcionalidades do mapa operacional

| Funcionalidade | Como usar |
|----------------|-----------|
| Pesquisa por nº de lote | Barra superior do mapa ou painel lateral |
| Zoom ao lote | Pesquisa + botão **Ir**, ou clique no polígono |
| Cores em tempo real | Polling 3s + invalidação após reservas/vendas |
| Hover | Número, área, cliente, estado |
| Clique no polígono | Abre ficha do lote (`/lots/:id`) |
| Satélite / Rua | Selector na barra de ferramentas |
| Ecrã inteiro | Botão fullscreen na barra |
| Medição | Distância e área (barra abaixo do zoom) |
| Camadas | Lotes, etiquetas, grelha + filtro por estado |
| Voltar ao mapa | Na ficha do lote, botão **Mapa operacional** |

---

## Arranque rápido

```bash
./scripts/setup-env.sh
# Edite .env e cole VITE_GOOGLE_MAPS_API_KEY=...
./scripts/setup-env.sh

docker compose up -d
# ou: backend + cd frontend && npm run dev

# Verificação automática (API + PostgreSQL + importação)
./scripts/verify-gis.sh

# Abra http://localhost:5173/map
```
