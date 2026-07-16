# Company Configuration

Módulo de configuração da empresa (singleton) do FGLC ERP.

## Arquitectura

- Tabela `company_settings` (migration **027**) — uma linha `singleton_key=default`
- Serviço `CompanySettingsService` — get_or_create, update, mask/merge de segredos
- API `/api/v1/company-settings`
- UI `/settings/company`
- RBAC: `settings.view`, `settings.manage`
- Auditoria: `company_settings.update`

## Secções

| Secção | Campo | Conteúdo |
|--------|-------|----------|
| Empresa | scalars | legal_name, trade_name, NUIT, … |
| Branding | scalars | logo, cores |
| Morada / Contactos | scalars | endereço, telefone, email |
| Banca | `banking` | contas (JSON lista) |
| Financeiro | `financial_defaults` | multa, prazos, moeda |
| Numeração | `document_numbering` | prefixes CLI/CT/RC/… |
| Contratos | `contract_templates` | header/footer/body |
| Email | `email_config` | SMTP (password mascarada) |
| WhatsApp | `whatsapp_config` | provider + token |
| Google Maps | `google_maps_config` | api_key (fallback `.env`) |
| Aprovações | `approval_defaults` | SLA/modo defaults |
| Backup | `backup_settings` | frequência/retenção |
| Segurança | `security_settings` | lockout, upload max |

GIS `/gis/theme` usa `google_maps_config` com fallback para variáveis de ambiente.

## Endpoints

| Método | Path | Permissão |
|--------|------|-----------|
| GET | `/company-settings/public` | público |
| GET | `/company-settings` | `settings.view` |
| PUT | `/company-settings` | `settings.manage` |
| PATCH | `/company-settings/sections/{section}` | `settings.manage` |

## Testes

```bash
cd backend
./venv/bin/python -m pytest tests/test_company_configuration.py -q
```
