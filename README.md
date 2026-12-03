# LogiFlow | Logistics Management System

Aplicação Full Stack para gerenciamento de pedidos, cargas e expedição. Desenvolvida a partir de um cenário operacional de logística, com foco em regras de negócio, integridade de dados, controle de acesso e automação.

[Aplicação publicada (login necessário)](https://logiflow-jrd2.onrender.com/interface) · [Código-fonte](https://github.com/MarcosPhilipe2/LogiFlow) · [Histórico de integração contínua](https://github.com/MarcosPhilipe2/LogiFlow/actions)

## Visão geral

O LogiFlow centraliza pedidos e cargas, acompanha a evolução de seus status e sincroniza automaticamente os pedidos vinculados conforme a operação de expedição avança. O dashboard oferece indicadores para acompanhamento operacional.

## Funcionalidades

- Cadastro, edição, consulta e gerenciamento de pedidos e cargas.
- Vínculo e desvinculação de pedidos conforme as regras de expedição.
- Transições de status validadas e histórico de alterações.
- Autenticação JWT e perfis Administrador, Operação e Consulta.
- Dashboard com indicadores, filtros, paginação e exportação CSV.
- Proteção contra sobrecarga e limites de requisições.
- Migrações de banco de dados e execução com Docker.

## Tecnologias

| Camada | Tecnologias |
| --- | --- |
| Interface | HTML, CSS, JavaScript |
| API | Python, FastAPI, Pydantic |
| Persistência | SQLAlchemy, SQLite, PostgreSQL, Alembic |
| Autenticação | JWT, Argon2 |
| Infraestrutura | Docker, Render, Supabase |
| Qualidade | Pytest, GitHub Actions |

## Arquitetura

```mermaid
flowchart TD
    U[Interface web] --> A[API FastAPI]
    A --> R[Rotas e autenticação]
    R --> S[Serviços e regras de negócio]
    S --> O[SQLAlchemy ORM]
    O --> D[(SQLite local / PostgreSQL)]
```

A interface é servida pelo FastAPI na mesma origem. A aplicação usa serviços para regras de negócio e SQLAlchemy para persistência; Alembic gerencia as migrações.

## Como executar localmente

Pré-requisito: Python 3.11 ou superior. No Windows, clone o repositório e execute `iniciar.bat`. Na primeira execução, o preparador solicita a criação de um administrador e oferece dados fictícios para demonstração.

```bash
git clone https://github.com/MarcosPhilipe2/LogiFlow.git
cd LogiFlow
```

Interface: `http://127.0.0.1:8000/interface`.
Documentação da API: `http://127.0.0.1:8000/docs`.

Para instalação manual, configuração de variáveis de ambiente e detalhes históricos, consulte a [documentação de referência](docs/README-historico.md). Para Docker, consulte [DEPLOY.md](DEPLOY.md). Para hospedagem, consulte [RENDER_SUPABASE.md](RENDER_SUPABASE.md).

## Testes e qualidade

Em um ambiente virtual preparado para desenvolvimento:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Um exemplo de manutenção é o [Pull Request #1](https://github.com/MarcosPhilipe2/LogiFlow/pull/1), que corrige o filtro de datas no PostgreSQL e inclui um teste de regressão. Os resultados atuais dos checks podem ser consultados em [GitHub Actions](https://github.com/MarcosPhilipe2/LogiFlow/actions).

## Segurança e demonstração

A aplicação conta com autenticação, autorização por perfil, tratamento de conflitos e proteção contra sobrecarga. Essas medidas não constituem certificação de segurança. Não publique credenciais, arquivos `.env` ou dados reais de clientes. Utilize dados fictícios em demonstrações públicas.

## Autor

Marcos Philipe Tavares — [GitHub](https://github.com/MarcosPhilipe2) · [LinkedIn](https://www.linkedin.com/in/marcos-philipe-tavares)
