# Phase 2.5 — Test Report

## Summary

- **File:** `backend/tests/test_tenant_domain_integration.py`
- **Count:** 25 tests
- **Guarantees:** no commercial schema change; join-based isolation; FGLC services still importable

## Coverage

1–5 Registry / catalog  
6–9 Query SQL shapes (direct + joins)  
10–15 Domain services / repository isolation  
16–19 Guard resolve/assert  
20–21 RBAC bridge  
22–25 Compatibility / non-mutation
