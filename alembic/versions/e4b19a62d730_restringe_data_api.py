"""Remove grants desnecessários das tabelas privadas do LogiFlow."""
from alembic import op

revision = "e4b19a62d730"
down_revision = "c3a0f9e218b4"
branch_labels = None
depends_on = None

TABELAS = ("usuarios", "pedidos", "cargas", "historico_status", "sessoes", "alembic_version")


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    for tabela in TABELAS:
        op.execute(f'ALTER TABLE public."{tabela}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL PRIVILEGES ON TABLE public."{tabela}" FROM PUBLIC')
    op.execute("""
        DO $$
        DECLARE papel text; tabela text; sequencia text;
        BEGIN
            FOREACH papel IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = papel) THEN
                    FOREACH tabela IN ARRAY ARRAY['usuarios','pedidos','cargas','historico_status','sessoes','alembic_version'] LOOP
                        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I', tabela, papel);
                    END LOOP;
                END IF;
            END LOOP;
            FOREACH tabela IN ARRAY ARRAY['usuarios','pedidos','cargas','historico_status'] LOOP
                sequencia := pg_get_serial_sequence('public.' || tabela, 'id');
                IF sequencia IS NOT NULL THEN
                    EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM PUBLIC', sequencia);
                    FOREACH papel IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
                        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = papel) THEN
                            EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM %I', sequencia, papel);
                        END IF;
                    END LOOP;
                END IF;
            END LOOP;
        END $$;
    """)


def downgrade():
    # Não restaura permissões públicas automaticamente: os grants anteriores variam por projeto.
    pass
