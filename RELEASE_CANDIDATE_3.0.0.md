# LogiFlow 3.0.0 — Plano de Release Candidate (RC1)

Data: 03/12/2026. Estado: preparação documental; homologação ainda não executada. Nenhum merge, deploy, tag, recurso cloud ou mudança de produção autorizado por este documento.

## 1. Baseline e evidências

- Branch candidata: security/hardening-v3.
- Commit validado: bc641ee5bbda65efea5d7e434ea488fd55865f88.
- Main preservada: 458c88eecb9445fd47f291484b0eadda0e2055bd.
- [DevSecOps #21](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47202461070): quatro jobs aprovados; Bandit sem bloqueios (B104 pontual documentado), pip-audit sem vulnerabilidades conhecidas, Gitleaks sem segredos, Trivy zero HIGH/CRITICAL, Playwright aprovado, ZAP 65 regras aprovadas, 3 categorias de aviso, zero falhas.
- [Testes Python #58](https://github.com/MarcosPhilipe2/LogiFlow/actions/runs/47202461055): 144 aprovados, 2 ignorados na suíte principal, 2 aprovados no PostgreSQL isolado, um aviso por job.
- [Relatório de segurança](SECURITY_REPORT_3.0.0.md).
- A API ainda informa 2.9.0 em app/config.py. Proposta: 3.0.0rc1 na próxima revisão executável, 3.0.0 somente após aprovação; revisar referências e retestar. Não existe tag ou release publicada neste momento.

## 2. Preparação (sem cloud)

1. Confirmar o SHA candidato e o SHA de produção realmente implantado, que pode diferir de main. Registrar digest da imagem anterior, revisão Alembic, configurações não secretas e localização segura dos segredos.
2. Fixar Playwright, ZAP, Gitleaks, Actions por SHA e imagem base por digest validado, com política de atualização. Retestar a revisão resultante; não confundir o digest da base com o da imagem final.
3. Verificar proteção de main e checks obrigatórios (não verificados nesta preparação). Não alterar regras sem autorização. Render tem histórico de auto-deploy de main: merge pode publicar automaticamente. Antes de futuro merge, confirmar configuração e desabilitar auto-deploy mediante autorização separada.
4. Preparar matriz de testes, responsáveis e evidências. Não reutilizar credenciais ou dados pessoais de produção. Nenhum custo ou recurso novo sem aprovação.

## 3. Homologação (somente após autorização separada)

Ambiente separado, preferencialmente PostgreSQL 17 descartável e container Alpine local primeiro; depois, se aprovado, projeto Supabase e serviço Render exclusivos de staging, sem conexão com produção, sem auto-deploy. Usar dados sintéticos e segredos próprios. Validar disponibilidade/custo antes de criar recursos.

### Configuração prevista

| Variável | Critério |
| --- | --- |
| DATABASE_URL | Login runtime de staging, endpoint e porta confirmados, sslmode=verify-full, sslrootcert com CA do endpoint exato |
| JWT_SECRET_KEY | Aleatória, exclusiva de staging, mínimo 32 caracteres; nunca no Git |
| LOGIFLOW_MIGRATIONS_EXTERNAS | 1, somente depois de migrations e bootstrap por operador autorizado |
| LOGIFLOW_DOCS | 0 |
| PORT | Fornecida pelo ambiente |
| LOGIFLOW_ADMIN_SENHA | Somente bootstrap, retirar depois; nunca reaproveitar produção |

O render.yaml atual não declara LOGIFLOW_MIGRATIONS_EXTERNAS e ainda prevê bootstrap. Não aplicar Blueprint atual automaticamente; preparar configuração de staging e revisar antes de uso. O /status mede liveness, não prontidão do banco. Verificar /database/status autenticado e operações reais.

### Matriz de aceitação

| ID | Teste | Resultado exigido |
| --- | --- | --- |
| H01 | Build Alpine, usuário do container | Build aprovado, UID 10001, healthcheck 200 |
| H02 | TLS positivo e negativo | CA/hostname corretos conectam; CA errada e hostname divergente falham |
| H03 | Upgrade de banco 2.9.0 com dados sintéticos | Revisão final e4b19a62d730; contagens, IDs, FKs e históricos preservados |
| H04 | Papel runtime real pelo endpoint | Login não proprietário, sem superuser/bypassrls/DDL, CRUD autorizado |
| H05 | Data API e ACLs | RLS nas seis tabelas; nenhum grant efetivo indevido a PUBLIC/anon/authenticated/service_role; revisar políticas e privilégios herdados |
| H06 | Login e sessões | Login válido; senha inválida 401; token antigo rejeitado; logout invalida token; F5 exige login |
| H07 | Perfis | Admin gerencia usuários; Operador escreve conforme regras; Consulta não escreve |
| H08 | Fluxo operacional | Criar pedido/carga, vincular, avançar status, histórico, dashboard, exportação |
| H09 | Persistência e falhas | Reinício preserva dados; conflito 409; falha de banco não vaza detalhes |
| H10 | Segurança HTTP e navegador | CSP, COEP, COOP, CORP, HSTS em HTTPS, docs 404, no-store, formulário sem JS não envia senha na URL |
| H11 | Limites e logs | 429 controlado, sem credenciais em logs; verificar efeito do proxy compartilhado |
| H12 | Backup e rollback | Restaurar em banco descartável, reconciliar dados, testar versão anterior |
| H13 | Pipeline final | Todos os jobs aprovados; Trivy zero HIGH/CRITICAL, sem exceções de CVE |
| H14 | Segurança residual | Revisar 3 avisos ZAP, revogação ao desativar/reativar usuário, concorrência logout/expiração e testes autenticados adicionais |

Todos os testes H01–H14 estão pendentes de homologação, mesmo quando já há evidência parcial no CI. Registrar data, SHA, ambiente, esperado, observado, resultado e evidência sem segredos.

## 4. Migração planejada

A revisão esperada de origem é f2b910a81c30; confirmar com alembic current, não presumir que produção está nessa revisão. A cadeia nova é f2b910a81c30 -> c3a0f9e218b4 (sessoes) -> e4b19a62d730 (RLS/revogação de grants). Se revisão divergir, parar e investigar.

Em staging, com credencial de migração separada e destino explicitamente verificado:
1. Registrar revisão, contagens de usuarios/pedidos/cargas/historico_status, IDs, vínculos, sequências, ACLs, políticas, owners e memberships. Fazer backup consistente, criptografado, com checksum e acesso restrito; restaurar em destino descartável e medir tempo.
2. Simular janela de manutenção e congelar escritas. Executar python -m alembic current e python -m alembic heads; depois python -m alembic upgrade e4b19a62d730. Conferir revisão e integridade.
3. Inspecionar papel logiflow_runtime existente (se houver): NOLOGIN, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION, NOBYPASSRLS; sem memberships perigosas. O script não corrige atributos de papel preexistente. Se houver divergência, parar.
4. Executar scripts/permissoes_runtime.sql como proprietário. Provisionar login dedicado de menor privilégio, membro apenas do papel necessário, sem CREATE em schema public ou ownership. Validar privilégios efetivos, inclusive sequências e grants herdados. Não usar conta postgres no serviço web.
5. Confirmar administrador existente, configurar runtime com TLS verify-full e LOGIFLOW_MIGRATIONS_EXTERNAS=1. Iniciar somente em staging e executar matriz H01–H14. Não desativar TLS para contornar erros.
6. Reconciliar contagens e vínculos. Tokens 2.9.0 sem jti serão rejeitados; informar necessidade de novo login e comportamento F5.

Produção: repetir somente após autorização explícita, backup restaurável, janela acordada, confirmação do auto-deploy, versão candidata congelada e aprovação de staging. Não executar este plano automaticamente.

## 5. Rollback

Gatilhos propostos: falha de migração, divergência de dados, TLS inválido, privilégio excessivo, login/CRUD indisponível, regressão crítica ou CVE bloqueante. Qualquer um implica NO-GO. Metas iniciais a aprovar: RPO zero para escritas confirmadas durante janela congelada; RTO de 60 minutos como objetivo, não garantia. Medir restauração real em staging.

### A. Antes da migração
Cancelar operação, preservar logs e backup; nenhuma alteração de schema.

### B. Após migração, antes de reabrir escritas
Manter manutenção. Preferir rollback de aplicação para imagem/SHA anterior verificado, preservando schema e RLS se compatível e testado. Atenção: o container anterior pode executar Alembic automaticamente e não reconhecer a revisão nova; testar startup antes de escolher esse caminho. Não reintroduzir acesso público ou conta proprietária como solução improvisada. Se incompatível, restaurar backup em banco separado, validar e somente então planejar troca controlada do destino. Não restaurar sobre produção sem aprovação.

### C. Após reabrir escritas
Congelar novas escritas; preservar snapshot atual, logs e alterações posteriores ao backup. Não restaurar backup antigo diretamente, pois perderia transações. Reconciliar dados ou corrigir para frente, com decisão explícita do responsável.

### D. Downgrade Alembic (último recurso)
A migration e4b19a62d730 tem downgrade intencionalmente vazio: não restaura grants anteriores. O downgrade de c3a0f9e218b4 remove sessoes e invalida sessões. Portanto, alembic downgrade f2b910a81c30 não é rollback completo de segurança. Ensaiar apenas em cópia descartável; não restaurar ACLs inseguras automaticamente. Reavaliar JWTs antigos: versão 2.9.0 pode aceitar tokens anteriores à revogação por jti; planejar rotação de chave e novo login caso rollback seja autorizado.

## 6. Gate de publicação

- [x] Checks #21 e #58 aprovados.
- [x] Relatório de segurança registrado.
- [ ] Versão RC1 e dependências de CI fixadas; novo SHA aprovado.
- [ ] Proteção de main e comportamento de auto-deploy confirmados.
- [ ] Homologação H01–H14 aprovada.
- [ ] Backup/restore e rollback ensaiados, RPO/RTO medidos.
- [ ] Riscos residuais e janela de manutenção aprovados.
- [ ] Autorização explícita para merge e deploy.

Parecer: GO para preparação e planejamento; NO-GO para publicação até cumprir os gates. Este documento não é evidência de homologação executada.
