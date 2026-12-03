-- Executar somente pelo proprietário, após migrations, em banco autorizado.
-- Não contém senha. O login deve ser provisionado separadamente.
BEGIN;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'logiflow_runtime') THEN
        CREATE ROLE logiflow_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO logiflow_runtime;
GRANT SELECT ON public.alembic_version TO logiflow_runtime;
GRANT SELECT, INSERT, UPDATE ON public.usuarios TO logiflow_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.pedidos, public.cargas, public.sessoes TO logiflow_runtime;
GRANT SELECT, INSERT ON public.historico_status TO logiflow_runtime;
DO $$
DECLARE tabela text; sequencia text;
BEGIN
    FOREACH tabela IN ARRAY ARRAY['usuarios','pedidos','cargas','historico_status','sessoes','alembic_version'] LOOP
        EXECUTE format('DROP POLICY IF EXISTS logiflow_runtime_access ON public.%I', tabela);
        EXECUTE format('CREATE POLICY logiflow_runtime_access ON public.%I TO logiflow_runtime USING (true) WITH CHECK (true)', tabela);
        IF tabela IN ('usuarios','pedidos','cargas','historico_status') THEN
            sequencia := pg_get_serial_sequence('public.' || tabela, 'id');
            IF sequencia IS NOT NULL THEN
                EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO logiflow_runtime', sequencia);
            END IF;
        END IF;
    END LOOP;
END $$;
COMMIT;
