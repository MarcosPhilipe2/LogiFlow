# LogiFlow 3.0.0rc1 — Homologação gratuita e isolada

**Data:** 05/12/2026. **Ambiente:** GitHub Actions em Ubuntu padrão, repositório público, containers descartáveis. **Produção:** intocada.

## Evidências

- [Testes Python — run 47517530212](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47517530212): 5/5 jobs aprovados, incluindo o ensaio integrado de TLS, Docker, acesso restrito e rollback.
- [DevSecOps — run 47517530214](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47517530214): conferir conclusão diretamente no GitHub.
- Ensaio integrado: arquivo tests/staging_free_e2e_ci.py, job tls-staging no workflow .github/workflows/tests.yml.
- [PR #3 — rascunho](https://github.com/MarcosPhilipe2/LogiFlow/pull/3); não aprovado automaticamente para merge.

## Matriz do ensaio integrado

1. Criar CA e certificado TLS temporários para logiflow-ci.local.
2. Inicializar PostgreSQL 17 em Docker, exposto apenas em 127.0.0.1:15432.
3. Validar sslmode=verify-full com CA e hostname corretos; confirmar rejeição de CA e hostname incorretos.
4. Atualizar Alembic f2b910a81c30 -> e4b19a62d730 em banco sintético contendo administrador fictício.
5. Aplicar permissões do papel logiflow_runtime e provisionar login não proprietário, sem CREATE, SUPERUSER ou BYPASSRLS.
6. Comprovar que o login de aplicação usa TLS e só obtém permissões esperadas; não pode apagar usuários ou executar DDL.
7. Construir a imagem Alpine da Dockerfile e iniciar a API descartável em modo de produção com RENDER=1, LOGIFLOW_MIGRATIONS_EXTERNAS=1, TLS verificado e CA somente leitura.
8. Exercitar HTTP: health, cabeçalhos CSP/HSTS, docs 404, login válido/inválido, autorização, pedidos, cargas, vínculo, dashboard, histórico e logout.
9. Reiniciar o container da API e confirmar persistência dos vínculos no PostgreSQL.
10. Executar pg_dump e pg_restore em outro banco temporário; comparar registros e repetir downgrade para f2b910a81c30 e upgrade para e4b19a62d730 sem perder dados fictícios.
11. Remover containers e certificados temporários ao finalizar, inclusive em caso de falha.

**Restrições de segurança do teste:** GITHUB_ACTIONS=true, banco com nome fixo e privado do CI, container Docker verificado e certificados criados no RUNNER_TEMP. Nunca apontar esses comandos para URLs, credenciais ou bases reais.

## Cobertura adicional

Os jobs existentes continuam verificando Pytest, PostgreSQL com RLS/grants, migração/rollback, browser Playwright, Bandit, pip-audit, Gitleaks, Trivy e OWASP ZAP. Os scanners mantêm bloqueio de CVEs e de novos segredos; não criar exceções de CVE.

## Limites desta alternativa gratuita

Este staging é reproduzível, mas não substitui um ambiente cloud idêntico ao real. Permanecem sem comprovação a conectividade TLS e o certificado do endpoint real do Supabase a partir do Render, papéis e grants reais de produção, backup restaurável da base real, RPO/RTO da nuvem, proteção da janela de migração e comportamento do proxy real. O scan ZAP não é um pentest autenticado completo; os três avisos (no-store, identificação do login e ausência de token anti-CSRF) precisam de avaliação contextual.

A conta runtime do Render e a configuração real do DATABASE_URL não foram inspecionadas ou alteradas neste ensaio.

## Decisão de publicação

**GO** para revisão do PR e homologação comportamental em containers descartáveis. **NO-GO** para fazer merge da main e disparar deploy do Render sem backup restaurável e procedimento de migração e recuperação da produção previamente aprovados. O Render possui auto-deploy na main: merge sem preparação pode alterar o banco de dados real. Nenhum ambiente pago precisa ser criado para executar os ensaios aqui descritos.

## Como repetir sem custos adicionais

O repositório LogiFlow é público; o GitHub oferece os runners padrão gratuitos para esses workflows. Um push ou PR da branch security/hardening-v3 reexecuta o workflow Testes Python e o job Staging gratuito integrado (TLS, Docker, runtime e rollback). Não requer credenciais da produção.
