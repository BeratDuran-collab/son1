-- Run once in the Supabase SQL Editor for the dedicated Spotify credential store.
-- Do not create anon/authenticated policies. Only the server-side service role key
-- used by Streamlit may access this table. Firebase is not involved.
create table if not exists public.spotify_owner_credentials (
    slot text primary key,
    owner_user_id text not null,
    refresh_token_encrypted text not null,
    updated_at timestamptz not null default now()
);

alter table public.spotify_owner_credentials enable row level security;

create or replace function public.set_spotify_owner_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists spotify_owner_updated_at on public.spotify_owner_credentials;
create trigger spotify_owner_updated_at
before update on public.spotify_owner_credentials
for each row execute function public.set_spotify_owner_updated_at();

-- Intentionally no grants or RLS policies for anon/authenticated roles.
