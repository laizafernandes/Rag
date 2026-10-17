-- ==============================================================================
-- Migração: Governança, ACL e RAG Corporativo do Acervo
-- Data: 17/10/2026
-- Objetivo: Vincular documento_id no acervo_documentos, criar índices e funções RPC
--           para busca híbrida restrita ao acervo corporativo (zona = 'acervo').
-- ==============================================================================

-- 1. Adicionar documento_id à tabela acervo_documentos (idempotente)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' 
          AND table_name = 'acervo_documentos' 
          AND column_name = 'documento_id'
    ) THEN
        ALTER TABLE public.acervo_documentos ADD COLUMN documento_id uuid REFERENCES public.documentos(id) ON DELETE SET NULL;
    END IF;
END $$;

-- 2. Índices para performance e isolamento estrito de acervo e auditoria
CREATE INDEX IF NOT EXISTS idx_trechos_zona_acervo ON public.trechos(zona, acervo_id);
CREATE INDEX IF NOT EXISTS idx_acervo_doc_doc_id ON public.acervo_documentos(documento_id);
CREATE INDEX IF NOT EXISTS idx_auditoria_usuario_acao ON public.auditoria(usuario_id, acao);
CREATE INDEX IF NOT EXISTS idx_auditoria_alvo ON public.auditoria(alvo);

-- 3. Função RPC para busca textual (FTS) no Acervo Corporativo
CREATE OR REPLACE FUNCTION public.match_acervo_trechos_fts(
    p_query text,
    p_setor text DEFAULT NULL,
    p_limit integer DEFAULT 20
)
RETURNS TABLE (
    id uuid,
    documento_id uuid,
    projeto_id uuid,
    acervo_id uuid,
    local text,
    conteudo text,
    chunk_index integer,
    tipo_conteudo text,
    documento_versao text,
    metadados jsonb,
    fts_score real,
    rank integer
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
    v_clean_query text := public.immutable_unaccent(coalesce(p_query, ''));
BEGIN
    RETURN QUERY
    WITH scored AS (
        SELECT
            t.id,
            t.documento_id,
            t.projeto_id,
            t.acervo_id,
            t.local,
            t.conteudo,
            t.chunk_index,
            t.tipo_conteudo,
            t.documento_versao,
            t.metadados,
            (
                pg_catalog.ts_rank_cd(t.busca, pg_catalog.websearch_to_tsquery('portuguese', v_clean_query)) +
                CASE WHEN public.immutable_unaccent(t.conteudo) ILIKE '%' || v_clean_query || '%' THEN 0.5 ELSE 0.0 END
            )::real AS fts_score
        FROM public.trechos t
        JOIN public.acervo_projetos ap ON ap.id = t.acervo_id
        WHERE t.zona = 'acervo'
          AND (p_setor IS NULL OR ap.setor ILIKE '%' || p_setor || '%')
          AND (
              t.busca @@ pg_catalog.websearch_to_tsquery('portuguese', v_clean_query)
              OR public.immutable_unaccent(t.conteudo) ILIKE '%' || v_clean_query || '%'
          )
        ORDER BY fts_score DESC
        LIMIT p_limit
    )
    SELECT
        s.id,
        s.documento_id,
        s.projeto_id,
        s.acervo_id,
        s.local,
        s.conteudo,
        s.chunk_index,
        s.tipo_conteudo,
        s.documento_versao,
        s.metadados,
        s.fts_score,
        (pg_catalog.row_number() OVER (ORDER BY s.fts_score DESC))::integer AS rank
    FROM scored s;
END;
$$;

-- 4. Função RPC para busca vetorial no Acervo Corporativo
CREATE OR REPLACE FUNCTION public.match_acervo_trechos_vector(
    p_query_embedding extensions.vector,
    p_setor text DEFAULT NULL,
    p_limit integer DEFAULT 20
)
RETURNS TABLE (
    id uuid,
    documento_id uuid,
    projeto_id uuid,
    acervo_id uuid,
    local text,
    conteudo text,
    chunk_index integer,
    tipo_conteudo text,
    documento_versao text,
    metadados jsonb,
    similarity real,
    rank integer
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
BEGIN
    RETURN QUERY
    WITH scored AS (
        SELECT
            t.id,
            t.documento_id,
            t.projeto_id,
            t.acervo_id,
            t.local,
            t.conteudo,
            t.chunk_index,
            t.tipo_conteudo,
            t.documento_versao,
            t.metadados,
            (1.0 - (t.embedding OPERATOR(extensions.<=>) p_query_embedding))::real AS similarity
        FROM public.trechos t
        JOIN public.acervo_projetos ap ON ap.id = t.acervo_id
        WHERE t.zona = 'acervo'
          AND (p_setor IS NULL OR ap.setor ILIKE '%' || p_setor || '%')
          AND t.embedding IS NOT NULL
        ORDER BY t.embedding OPERATOR(extensions.<=>) p_query_embedding ASC
        LIMIT p_limit
    )
    SELECT
        s.id,
        s.documento_id,
        s.projeto_id,
        s.acervo_id,
        s.local,
        s.conteudo,
        s.chunk_index,
        s.tipo_conteudo,
        s.documento_versao,
        s.metadados,
        s.similarity,
        (pg_catalog.row_number() OVER (ORDER BY s.similarity DESC))::integer AS rank
    FROM scored s;
END;
$$;

-- 5. Função RPC para busca híbrida (FTS + Vetor + RRF) no Acervo Corporativo
CREATE OR REPLACE FUNCTION public.match_acervo_trechos_hybrid(
    p_query text,
    p_query_embedding extensions.vector DEFAULT NULL,
    p_setor text DEFAULT NULL,
    p_k integer DEFAULT 60,
    p_limit integer DEFAULT 8
)
RETURNS TABLE (
    id uuid,
    documento_id uuid,
    projeto_id uuid,
    acervo_id uuid,
    local text,
    conteudo text,
    chunk_index integer,
    tipo_conteudo text,
    documento_versao text,
    metadados jsonb,
    rrf_score float8,
    fts_rank integer,
    vector_rank integer
)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
BEGIN
    RETURN QUERY
    WITH
    fts_res AS (
        SELECT
            f.id,
            f.documento_id,
            f.projeto_id,
            f.acervo_id,
            f.local,
            f.conteudo,
            f.chunk_index,
            f.tipo_conteudo,
            f.documento_versao,
            f.metadados,
            f.rank AS f_rank
        FROM public.match_acervo_trechos_fts(p_query, p_setor, 30) f
    ),
    vec_res AS (
        SELECT
            v.id,
            v.documento_id,
            v.projeto_id,
            v.acervo_id,
            v.local,
            v.conteudo,
            v.chunk_index,
            v.tipo_conteudo,
            v.documento_versao,
            v.metadados,
            v.rank AS v_rank
        FROM public.match_acervo_trechos_vector(p_query_embedding, p_setor, 30) v
        WHERE p_query_embedding IS NOT NULL
    ),
    combined AS (
        SELECT
            coalesce(f.id, v.id) AS id,
            coalesce(f.documento_id, v.documento_id) AS documento_id,
            coalesce(f.projeto_id, v.projeto_id) AS projeto_id,
            coalesce(f.acervo_id, v.acervo_id) AS acervo_id,
            coalesce(f.local, v.local) AS local,
            coalesce(f.conteudo, v.conteudo) AS conteudo,
            coalesce(f.chunk_index, v.chunk_index) AS chunk_index,
            coalesce(f.tipo_conteudo, v.tipo_conteudo) AS tipo_conteudo,
            coalesce(f.documento_versao, v.documento_versao) AS documento_versao,
            coalesce(f.metadados, v.metadados) AS metadados,
            f.f_rank,
            v.v_rank,
            (
                coalesce(1.0 / (p_k + f.f_rank), 0.0) +
                coalesce(1.0 / (p_k + v.v_rank), 0.0)
            )::float8 AS rrf_score
        FROM fts_res f
        FULL OUTER JOIN vec_res v ON f.id = v.id
    )
    SELECT
        c.id,
        c.documento_id,
        c.projeto_id,
        c.acervo_id,
        c.local,
        c.conteudo,
        c.chunk_index,
        c.tipo_conteudo,
        c.documento_versao,
        c.metadados,
        c.rrf_score,
        c.f_rank AS fts_rank,
        c.v_rank AS vector_rank
    FROM combined c
    ORDER BY c.rrf_score DESC, c.id ASC
    LIMIT p_limit;
END;
$$;

-- 6. Concessão de permissões de execução
GRANT EXECUTE ON FUNCTION public.match_acervo_trechos_fts(text, text, integer) TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.match_acervo_trechos_vector(extensions.vector, text, integer) TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.match_acervo_trechos_hybrid(text, extensions.vector, text, integer, integer) TO authenticated, service_role;
