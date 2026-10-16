-- ==============================================================================
-- Migração: Suporte a Chunking Estruturado e Persistência de Trechos
-- Data: 16/10/2026
-- Objetivo: Garantir idempotência, sincronização de tsvector e metadados de chunking
-- ==============================================================================

-- 1. Adicionar colunas de rastreabilidade e metadados à tabela trechos (compatível e idempotente)
ALTER TABLE public.trechos
    ADD COLUMN IF NOT EXISTS chunk_index INT DEFAULT 0,
    ADD COLUMN IF NOT EXISTS tipo_conteudo TEXT DEFAULT 'slide',
    ADD COLUMN IF NOT EXISTS documento_versao TEXT DEFAULT '1.0',
    ADD COLUMN IF NOT EXISTS metadados JSONB DEFAULT '{}'::jsonb;

-- 2. Garantir chave estrangeira com deleção em cascata para documentos
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_trechos_documento'
    ) THEN
        ALTER TABLE public.trechos
            ADD CONSTRAINT fk_trechos_documento
            FOREIGN KEY (documento_id) REFERENCES public.documentos(id)
            ON DELETE CASCADE;
    END IF;
END $$;

-- 3. Índices de alta performance para busca, deleção e isolamento
CREATE INDEX IF NOT EXISTS idx_trechos_documento_id ON public.trechos(documento_id);
CREATE INDEX IF NOT EXISTS idx_trechos_proj_doc ON public.trechos(projeto_id, documento_id);
CREATE INDEX IF NOT EXISTS idx_trechos_chunk_index ON public.trechos(documento_id, chunk_index);

-- 4. Função e trigger para manter a coluna 'busca' (tsvector português) sempre sincronizada
CREATE OR REPLACE FUNCTION public.trg_trechos_busca_sync()
RETURNS TRIGGER AS $$
BEGIN
    NEW.busca := to_tsvector('portuguese', coalesce(NEW.conteudo, ''));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_trechos_busca_update ON public.trechos;
CREATE TRIGGER trg_trechos_busca_update
    BEFORE INSERT OR UPDATE OF conteudo ON public.trechos
    FOR EACH ROW
    EXECUTE FUNCTION public.trg_trechos_busca_sync();
