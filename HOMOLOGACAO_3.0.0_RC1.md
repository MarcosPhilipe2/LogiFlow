# LogiFlow 3.0.0rc1 — Evidências de homologação e preparação do PR

**Data:** 04/12/2026. **Escopo:** ambiente isolado e descartável do GitHub Actions; inspeções somente leitura do Supabase/Render de produção.

**Branch candidata:** `security/hardening-v3`. **SHA funcional validado:** `18b8c39e1a9c2155914b5368e22afb0a25e182d2`.

## Evidências automatizadas

- [Testes Python #80](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47422511197): 5 jobs aprovados: Pytest, PostgreSQL Security, Migration-Rollback, TLS verify-full e API integrada PostgreSQL.
- [DevSecOps #40](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47422511306): 4 jobs aprovados: Bandit/pip-audit, Gitleaks, Trivy e Playwright/ZAP.
- O teste TLS conecta ao PostgreSQL descartável com CA válida e hostname correto, rejeitando CA inválida e hostname divergente.
- O teste de permissões utiliza um login PostgreSQL próprio, não proprietário, sem SUPERUSER/BYPASSRLS/CREATE, com operações autorizadas e DDL negado.
- O teste da API em PostgreSQL descartável cobre login correto/incorreto, token, pedido, duplicidade 409, carga, vínculo, dashboard, histórico e logout com revogação.
- O ensaio de backup/restore e upgrade/downgrade/reupgrade do Alembic preserva dados fictícios e não reintroduz grants inseguros.
- ZAP: 65 PASS, 0 FAIL, 3 categorias WARN: 10049 (no-store), 10111 (autenticação identificada), 10202 (formulário sem token anti-CSRF). Analisar se a aplicação passar a usar cookies; atualmente usa Authorization Bearer e o formulário sem JavaScript recebe 405.
- Gitleaks: análise integral do histórico permanece ativa. Um único falso positivo do commit `df03fe97` (senha inventada em teste) foi documentado por fingerprint exato em `.gitleaksignore`; o código atual não contém essa senha literal. Nenhum achado real foi confirmado.
- Trivy: gate de vulnerabilidades HIGH/CRITICAL com exit-code 1, sem exceções de CVE.

## Matriz de homologação (H01–H14)

| ID | Resultado e limitação |
|---|---|
| H01 | **CI aprovado** — build, testes de imagem e healthcheck da aplicação descartável |
| H02 | **CI aprovado** — CA válida e inválida, hostname correto e divergente; **TLS remoto do Supabase ainda não testado com a nova imagem** |
| H03 | **CI aprovado** — upgrade PostgreSQL 17 com dados sintéticos e integridade preservada |
| H04 | **CI aprovado** — login real de runtime isolado e privilégios mínimos; **runtime real de cloud ainda não provisionado** |
| H05 | **CI aprovado** — RLS/grants no banco isolado; **grants atuais de produção não alterados** |
| H06 | **CI aprovado** — autenticação, sessões, logout; navegador reinicia login |
| H07 | **Cobertura Pytest** — perfis e autorização; revisar novamente no staging remoto |
| H08 | **CI aprovado** — operação integrada de pedidos e cargas com PostgreSQL descartável |
| H09 | **Cobertura parcial** — conflitos 409 e integridade; recuperação pós-reinício em cloud ainda não ensaiada |
| H10 | **CI aprovado** — Playwright e cabeçalhos; HSTS e TLS finais do domínio remoto permanecem para staging |
| H11 | **Cobertura Pytest** — limites; validar logs e proxy em hospedagem real |
| H12 | **CI aprovado** — backup/restore e rollback com dados fictícios; RPO/RTO de cloud não mensurados |
| H13 | **CI aprovado** — todos os 9 jobs do candidato analisado; reexecutar no SHA final se houver novos commits |
| H14 | **Revisão parcial** — três avisos ZAP conhecidos; não equivale a pentest autenticado completo |

## Situação do banco de produção na inspeção somente leitura

- Revision Alembic: `f2b910a81c30`. Revision candidata: `e4b19a62d730`.
- Não há papel `logiflow_runtime` no projeto de produção; cinco tabelas privadas têm RLS habilitado e ainda possuem grants a papéis da Data API, cuja remoção é parte da migração candidata.
- A conta utilizada pela API no Render **não foi comprovada** como um login dedicado sem privilégios elevados. Não divulgar URLs ou senhas completas em logs.
- O Render acompanha `main` com auto-deploy por commit. O merge pode acionar deploy e migração automaticamente; revisar esse comportamento antes de aceitar o PR.

## Bloqueadores de publicação — não presumir aprovação

1. Homologar TLS `verify-full`, CA/hostname exatos e autenticação do login de menor privilégio no **ambiente cloud de staging separado**, nunca no banco de produção.
2. Homologar no staging a migração `f2b910a81c30 -> e4b19a62d730` com dados sintéticos, a aplicação Alpine e `LOGIFLOW_MIGRATIONS_EXTERNAS=1`.
3. Fazer backup restaurável, medir restauração/rollback e reconciliar os registros; preparar janela, congelamento de escrita e reação a falha após reabertura.
4. Revisar comportamento de auto-deploy do Render antes do merge, o papel PostgreSQL real, a política de segredos e o plano de comunicação sobre novo login.
5. Confirmar proteção da `main`, revisões do PR, SHA final e autorização explícita para merge/deploy. Revisar avisos residuais e não ignorar CVEs.

**Decisão:** GO para **abrir PR em modo de revisão** com as evidências deste relatório. **NO-GO para merge/deploy de produção** até os bloqueadores acima estarem comprovadamente resolvidos. Este relatório não autoriza alterações em produção.

## Texto proposto para o PR

**Título:** `feat(security): LogiFlow 3.0.0rc1 — hardening, CI e homologação descartável`

**Base:** `main`  
**Head:** `security/hardening-v3`

**Resumo:** fortalece JWT e sessões, autenticação e autorização, cabeçalhos HTTP, proteção de dados PostgreSQL, TLS estrito, imagem Alpine e pipeline DevSecOps; adiciona testes de segurança, rollback, TLS real de CI e fluxos integrados da API. O PR requer revisão de compatibilidade da `main` e **não autoriza deploy**.

**Links de evidência:** os dois workflows acima. **Riscos e critérios de publicação:** seção "Bloqueadores" deste arquivo.
