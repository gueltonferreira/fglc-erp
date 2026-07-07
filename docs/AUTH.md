# Autenticação e Perfis - FGLC ERP

## Perfis do Sistema

| Perfil | Código | Descrição |
|--------|--------|-----------|
| Administrador | `administrador` | Acesso total ao sistema |
| Gerente | `gerente` | Supervisão operacional e gestão ampla |
| Comercial | `comercial` | Clientes, lotes, contratos e consultas |
| Caixa | `caixa` | Pagamentos, recibos e consultas financeiras |

## Utilizadores Padrão

| Perfil | E-mail | Senha |
|--------|--------|-------|
| Administrador | admin@fglc.com | Admin@123 |
| Gerente | gerente@fglc.com | Gerente@123 |
| Comercial | comercial@fglc.com | Comercial@123 |
| Caixa | caixa@fglc.com | Caixa@123 |

## JWT

O access token inclui:

- `sub`: ID do utilizador
- `role`: código do perfil
- `permissions`: lista de permissões ativas
- `type`: `access`
- `exp`: expiração

O refresh token mantém apenas `sub`, `type` e `exp`.

## Endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/auth/login` | Login com JWT |
| POST | `/api/v1/auth/refresh` | Renovar token |
| GET | `/api/v1/auth/me` | Perfil + permissões |
| GET | `/api/v1/auth/permissions` | Permissões do utilizador |
| GET | `/api/v1/roles` | Listar perfis (admin) |

## Proteção de Rotas

No backend, use:

```python
Depends(require_permission(PermissionCode.CLIENTS_VIEW))
```

No frontend, use:

```tsx
<Can permission={PERMISSIONS.CLIENTS_VIEW}>...</Can>
```

## Seed RBAC

```bash
cd backend
alembic upgrade head
python -m app.scripts.seed_rbac
```
