# Gate de publicação — LogiFlow 3.0.0 (produção)

**Situação:** NÃO LIBERADO para merge. Este documento não executa procedimentos na produção e não dispensa validação dos resultados. Última inspeção somente leitura: 05/12/2026.

## Contexto confirmado

- PR [#3](https://github.com/MarcosPhilipe2/LogiFlow/pull/3) na branch `security/hardening-v3`, ainda em rascunho.
- Render `logiflow` usa `main` e **auto-deploy por commit**, plano Free, imagem Docker, healthcheck `/status`.
- Render declara `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_EXPIRE_MINUTES`, `LOGIFLOW_ADMIN_NOME` e `LOGIFLOW_ADMIN_USUARIO`. **Não declara** `LOGIFLOW_MIGRATIONS_EXTERNAS` neste inventário. Os valores das variáveis não são disponibilizados pelo conector.
- Supabase PostgreSQL 17: Alembic atual `f2b910a81c30`; próxima revisão `c3a0f9e218b4` (sessões), depois `e4b19a62d730` (revoga grants amplos).
- A sessão de auditoria Supabase está sob TLS 1.3, mas isso **não comprova** `verify-full` no endpoint do pooler a partir do Render.
- O login `logiflow_runtime` ainda não existe. O papel `postgres` tem `CREATEDB`, `CREATEROLE`, `BYPASSRLS`; é inadequado como usuário contínuo da API.
- As cinco tabelas LogiFlow têm RLS ligado, mas privilégios SQL diretos para `anon`, `authenticated`, `service_role`; não há políticas permissivas identificadas.
- Inventário somente de contagens em 05/12/2026: 3 usuários, 12 pedidos, 12 cargas, 79 itens de histórico, 12 pedidos vinculados.
- O app da release candidata exige TLS `verify-full`. A versão 3.0.0 passa a bloquear migrations automáticas no Render se `LOGIFLOW_MIGRATIONS_EXTERNAS` não for `1`; o banco deve estar migrado previamente.

## 1. Backup real — obrigatório antes de qualquer DDL

**Nenhum backup real foi produzido, armazenado ou restaurado por esta auditoria.** WAL arquivado não constitui backup utilizável validado. As ferramentas conectadas aqui permitem SQL, mas não disponibilizam acesso ao fluxo de `pg_dump` nem um destino separado restaurável.

Executar em uma estação **de confiança**, com Docker Desktop e Supabase CLI atualizados e autorizados; não enviar URL, senha ou arquivos ao GitHub/ChatGPT. Usar o **Session pooler** de `Connect` com o usuário administrador apenas para operações controladas.

Exemplo PowerShell (execute em uma pasta privada do seu computador):

```powershell
# Informe a URL APENAS na sessão local, via gerenciador de segredos:
# $env:LOGIFLOW_DB_ADMIN_URL = (recuperar da fonte segura)
$backup = Join-Path $HOME ("logiflow-backup-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
if (-not $env:LOGIFLOW_DB_ADMIN_URL) { throw "Falta LOGIFLOW_DB_ADMIN_URL no ambiente local" }
supabase db dump --db-url "$env:LOGIFLOW_DB_ADMIN_URL" -f "$backup/roles.sql" --role-only
if ($LASTEXITCODE -ne 0) { throw "Falha no dump de roles" }
supabase db dump --db-url "$env:LOGIFLOW_DB_ADMIN_URL" -f "$backup/schema.sql"
if ($LASTEXITCODE -ne 0) { throw "Falha no dump de schema" }
supabase db dump --db-url "$env:LOGIFLOW_DB_ADMIN_URL" -f "$backup/data.sql" --use-copy --data-only
if ($LASTEXITCODE -ne 0) { throw "Falha no dump de dados" }
Get-ChildItem $backup -Filter "*.sql" | Where-Object Length -le 0 | ForEach-Object { throw "Arquivo vazio: $($_.Name)" }
Get-FileHash "$backup/roles.sql","$backup/schema.sql","$backup/data.sql" -Algorithm SHA256 |
  Select-Object @{N='File';E={Split-Path $_.Path -Leaf}},Hash
Remove-Item Env:LOGIFLOW_DB_ADMIN_URL
```

ATENÇÃO: faça backup em janela de escrita congelada para ter um ponto consistente entre os três dumps. **A etapa só está concluída quando o backup for restaurado em um banco LOCAL separado** (nunca no Supabase de produção), o script de restauração terminar sem erro e as contagens, vínculos, constraints, sequências e revisão Alembic baterem. Os dumps Supabase excluem schemas gerenciados por padrão; conferir a necessidade de outros schemas ou Storage. Não guardar backups em repositório público e não compartilhar credenciais.

Referências do fornecedor: https://supabase.com/docs/guides/platform/backups e https://supabase.com/docs/guides/self-hosting/restore-from-platform

## 2. TLS e login de menor privilégio — após backup comprovado

- Confirmar o endpoint e a CA do pooler usado pelo Render por meio de `Connect` no Supabase. Preparar `DATABASE_URL` de runtime com `sslmode=verify-full` e CA/hostname realmente validados; guardar CA somente no ambiente apropriado como arquivo confiável. Não aceitar downgrade para `require`.
- Validar que o login atual foi substituído pelo login não proprietário, `NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`, membro **apenas** de `logiflow_runtime`.
- Aplicar migrações **externamente** com a conta proprietária, após a janela de manutenção e confirmação do backup.
- Só então executar `scripts/permissoes_runtime.sql` sob conta proprietária, criar senha forte para o login runtime fora do GitHub e confirmar tabelas, sequências, RLS, grants e testes de operação da API.
- Confirmar que `anon`, `authenticated` e `service_role` deixaram de ter acesso SQL direto às seis tabelas privadas. O script de migração não precisa reintroduzir grants no rollback.
- **Não executar DDL pela conexão do serviço web**. Não registrar senhas e URLs completas nos logs, comentários ou PR.

## 3. Migração e Render — plano de mudança controlada

1. Confirmar backup restaurado, checksum e inventário antes/depois; limitar escritas durante a janela.
2. Congelar o SHA do PR e comprovar GitHub Actions 100% aprovado nesse SHA.
3. Confirmar plano de retorno (aplicação anterior + banco restaurado/ajustado). A revisão anterior pode não iniciar sobre o schema 3.0.0; downgrade apaga sessões e não reverte grants.
4. Preparar a conexão TLS e o login runtime no Render. Ativar `LOGIFLOW_MIGRATIONS_EXTERNAS=1` **somente quando o banco estiver migrado**. O conector Render permite salvar as variáveis com `deploy=false`; elas se aplicarão no próximo deploy, não ao container atual. Evitar criar deploy acidental alterando variáveis sem esse parâmetro.
5. Conferir revisão Alembic esperada `e4b19a62d730` e existência do administrador antes de publicar. Executar smoke checks de login, `/database/status` autenticado, pedidos, cargas, vínculos e histórico.
6. Só então retirar o PR de Draft e fazer merge: o Render dispara deploy automático da `main`; **não disparar deploy manual duplicado**.
7. Observar logs e smoke tests. Em caso de problema, congelar novas escritas e aplicar a estratégia de recuperação aprovada; nunca restaurar backup antigo por cima do banco ativo com novas transações.

## Critérios objetivos de liberação

- [x] PostgreSQL/Docker/TLS e rollback com dados **fictícios** validados em CI.
- [x] PR criado e verificação de conflitos concluída.
- [ ] Backup **real** criado fora do GitHub, protegido, com hash.
- [ ] Restore real ensaiado com sucesso em destino independente, contagens e vínculos reconciliados.
- [ ] CA/hostname TLS do endpoint realmente usado pelo Render validados com `verify-full`.
- [ ] Papel e login runtime de produção criados e testados; novo `DATABASE_URL` pronto.
- [ ] Migrações de produção aplicadas fora do serviço, com janela de escrita definida.
- [ ] Render preparado para migration externa, variáveis verificadas e plano de reversão acionável.
- [ ] CI do SHA final verde, revisão e liberação do PR.

**Decisão:** NO-GO para merge enquanto qualquer item não marcado permanecer pendente. Auditoria somente leitura e CI descartável não são comprovação da restauração real.
