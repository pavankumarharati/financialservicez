-- pgvector similarity search function for RAG product matching
-- Run in Supabase SQL editor after schema.sql

create or replace function match_products(
  query_embedding vector(1536),
  match_count int default 10
)
returns table (
  id uuid,
  carrier text,
  product_name text,
  product_type text,
  description text,
  commission_min_usd int,
  commission_max_usd int,
  eligibility_states text[],
  metadata jsonb,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    pe.id,
    pe.carrier,
    pe.product_name,
    pe.product_type,
    pe.description,
    pe.commission_min_usd,
    pe.commission_max_usd,
    pe.eligibility_states,
    pe.metadata,
    1 - (pe.embedding <=> query_embedding) as similarity
  from product_embeddings pe
  order by pe.embedding <=> query_embedding
  limit match_count;
end;
$$;
