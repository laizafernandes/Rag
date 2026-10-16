-- ==============================================================================
-- Migração: Funções de Busca Híbrida (FTS + Vetorial) e Reciprocal Rank Fusion (RRF)
-- Data: 16/10/2026
-- Objetivo: Prover busca textual (com unaccent IMMUTABLE) e vetorial eficientes no PostgreSQL com RRF seguro por projeto
-- ==============================================================================

-- 0. Habilitação de Extensões Obrigatórias
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public;

-- Wrapper IMMUTABLE para unaccent (indispensável no PostgreSQL para colunas geradas e índices funcionais)
CREATE OR REPLACE FUNCTION public.immutable_unaccent(text)
RETURNS text AS $$
    SELECT public.unaccent($1);
$$ LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT;

-- Atualiza a função de sincronização da coluna 'busca' para remover acentos antes de vetorizar
CREATE OR REPLACE FUNCTION public.trg_trechos_busca_sync()
RETURNS TRIGGER AS $$
BEGIN
    NEW.busca := to_tsvector('portuguese', public.immutable_unaccent(coalesce(NEW.conteudo, '')));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Garante que o trigger esteja ativo na tabela trechos
DROP TRIGGER IF EXISTS trg_trechos_busca_update ON public.trechos;
CREATE TRIGGER trg_trechos_busca_update
    BEFORE INSERT OR UPDATE OF conteudo ON public.trechos
    FOR EACH ROW
    EXECUTE FUNCTION public.trg_trechos_busca_sync();

-- Índice GIN para busca textual de alta performance
CREATE INDEX IF NOT EXISTS idx_trechos_busca_gin ON public.trechos USING gin(busca);

-- 1. Função de Busca Textual (PostgreSQL Full-Text Search com unaccent, ts_rank_cd e boosting exato)
CREATE OR REPLACE FUNCTION public.match_trechos_fts(
    p_projeto_id UUID,
    p_query TEXT,
    p_limit INT DEFAULT 20
)
RETURNS TABLE (
    id UUID,
    documento_id UUID,
    projeto_id UUID,
    local TEXT,
    conteudo TEXT,
    chunk_index INT,
    tipo_conteudo TEXT,
    documento_versao TEXT,
    metadados JSONB,
    fts_score REAL,
    rank INT
)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_clean_query TEXT := public.immutable_unaccent(coalesce(p_query, ''));
BEGIN
    RETURN QUERY
    WITH scored AS (
        SELECT
            t.id,
            t.documento_id,
            t.projeto_id,
            t.local,
            t.conteudo,
            t.chunk_index,
            t.tipo_conteudo,
            t.documento_versao,
            t.metadados,
            (
                ts_rank_cd(t.busca, websearch_to_tsquery('portuguese', v_clean_query)) +
                -- Boost para termos técnicos ou siglas exatas encontradas no texto (ex: WACC, REIDI, ANP)
                CASE WHEN public.immutable_unaccent(t.conteudo) ILIKE '%' || v_clean_query || '%' THEN 0.5 ELSE 0.0 END
            )::REAL AS fts_score
        FROM public.trechos t
        JOIN public.documentos d ON d.id = t.documento_id
        WHERE t.projeto_id = p_projeto_id
          AND d.status = 'pronto'
          AND (
              t.busca @@ websearch_to_tsquery('portuguese', v_clean_query)
              OR public.immutable_unaccent(t.conteudo) ILIKE '%' || v_clean_query || '%'
          )
        ORDER BY fts_score DESC
        LIMIT p_limit
    )
    SELECT
        s.id,
        s.documento_id,
        s.projeto_id,
        s.local,
        s.conteudo,
        s.chunk_index,
        s.tipo_conteudo,
        s.documento_versao,
        s.metadados,
        s.fts_score,
        ROW_NUMBER() OVER (ORDER BY s.fts_score DESC)::INT AS rank
    FROM scored s;
END;
$$;

-- 2. Função de Busca Vetorial (Similaridade por Cosseno via pgvector)
CREATE OR REPLACE FUNCTION public.match_trechos_vector(
    p_projeto_id UUID,
    p_query_embedding vector(1536),
    p_limit INT DEFAULT 20
)
RETURNS TABLE (
    id UUID,
    documento_id UUID,
    projeto_id UUID,
    local TEXT,
    conteudo TEXT,
    chunk_index INT,
    tipo_conteudo TEXT,
    documento_versao TEXT,
    metadados JSONB,
    similarity REAL,
    rank INT
)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY
    WITH scored AS (
        SELECT
            t.id,
            t.documento_id,
            t.projeto_id,
            t.local,
            t.conteudo,
            t.chunk_index,
            t.tipo_conteudo,
            t.documento_versao,
            t.metadados,
            (1.0 - (t.embedding <=> p_query_embedding))::REAL AS similarity
        FROM public.trechos t
        JOIN public.documentos d ON d.id = t.documento_id
        WHERE t.projeto_id = p_projeto_id
          AND d.status = 'pronto'
          AND t.embedding IS NOT NULL
        ORDER BY t.embedding <=> p_query_embedding ASC
        LIMIT p_limit
    )
    SELECT
        s.id,
        s.documento_id,
        s.projeto_id,
        s.local,
        s.conteudo,
        s.chunk_index,
        s.tipo_conteudo,
        s.documento_versao,
        s.metadados,
        s.similarity,
        ROW_NUMBER() OVER (ORDER BY s.similarity DESC)::INT AS rank
    FROM scored s;
END;
$$;

-- 3. Função de Busca Híbrida com Reciprocal Rank Fusion (RRF) no PostgreSQL
CREATE OR REPLACE FUNCTION public.match_trechos_hybrid(
    p_projeto_id UUID,
    p_query TEXT,
    p_query_embedding vector(1536) DEFAULT NULL,
    p_k INT DEFAULT 60,
    p_limit INT DEFAULT 8
)
RETURNS TABLE (
    id UUID,
    documento_id UUID,
    projeto_id UUID,
    local TEXT,
    conteudo TEXT,
    chunk_index INT,
    tipo_conteudo TEXT,
    documento_versao TEXT,
    metadados JSONB,
    rrf_score DOUBLE PRECISION,
    fts_rank INT,
    vector_rank INT
)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY
    WITH
    fts_res AS (
        SELECT
            f.id,
            f.documento_id,
            f.projeto_id,
            f.local,
            f.conteudo,
            f.chunk_index,
            f.tipo_conteudo,
            f.documento_versao,
            f.metadados,
            f.rank AS f_rank
        FROM public.match_trechos_fts(p_projeto_id, p_query, 30) f
    ),
    vec_res AS (
        SELECT
            v.id,
            v.documento_id,
            v.projeto_id,
            v.local,
            v.conteudo,
            v.chunk_index,
            v.tipo_conteudo,
            v.documento_versao,
            v.metadados,
            v.rank AS v_rank
        FROM public.match_trechos_vector(p_projeto_id, p_query_embedding, 30) v
        WHERE p_query_embedding IS NOT NULL
    ),
    combined AS (
        SELECT
            COALESCE(f.id, v.id) AS id,
            COALESCE(f.documento_id, v.documento_id) AS documento_id,
            COALESCE(f.projeto_id, v.projeto_id) AS projeto_id,
            COALESCE(f.local, v.local) AS local,
            COALESCE(f.conteudo, v.conteudo) AS conteudo,
            COALESCE(f.chunk_index, v.chunk_index) AS chunk_index,
            COALESCE(f.tipo_conteudo, v.tipo_conteudo) AS tipo_conteudo,
            COALESCE(f.documento_versao, v.documento_versao) AS documento_versao,
            COALESCE(f.metadados, v.metadados) AS metadados,
            f.f_rank,
            v.v_rank,
            (
                COALESCE(1.0 / (p_k + f.f_rank), 0.0) +
                COALESCE(1.0 / (p_k + v.v_rank), 0.0)
            ) AS rrf_score
        FROM fts_res f
        FULL OUTER JOIN vec_res v ON f.id = v.id
    )
    SELECT
        c.id,
        c.documento_id,
        c.projeto_id,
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
