-- Immuno – futtasd egyszer a teljes fájlt a Supabase SQL Editorban.
-- Újrafuttatható, a meglévő tanulási adatokat nem törli. PostgreSQL 15+.
begin;

create table if not exists public.attempts (
    user_id uuid not null references auth.users(id) on delete cascade,
    id uuid not null default gen_random_uuid(),
    sequence bigint generated always as identity unique,
    qid integer not null check (qid between 1 and 100),
    mode text not null check (length(mode) between 1 and 100),
    success boolean not null,
    answer text not null default '' check (length(answer) <= 10000),
    created_at timestamptz not null default now(),
    primary key (user_id, id)
);
create index if not exists attempts_user_question_time_idx
    on public.attempts (user_id, qid, created_at desc, sequence desc);
create index if not exists attempts_user_sequence_idx on public.attempts (user_id, sequence);

create table if not exists public.essays (
    user_id uuid not null references auth.users(id) on delete cascade,
    eid integer not null check (eid between 1 and 20),
    learned boolean not null,
    updated_at timestamptz not null default now(),
    primary key (user_id, eid)
);
create table if not exists public.chapters (
    user_id uuid not null references auth.users(id) on delete cascade,
    cid integer not null check (cid between 1 and 12),
    learned boolean not null,
    updated_at timestamptz not null default now(),
    primary key (user_id, cid)
);
create table if not exists public.migration_imports (
    user_id uuid not null references auth.users(id) on delete cascade,
    source_hash text not null check (source_hash ~ '^[0-9a-f]{64}$'),
    imported_at timestamptz not null default now(),
    primary key (user_id, source_hash)
);

create or replace function public.touch_learning_timestamp()
returns trigger language plpgsql set search_path = '' as $$
begin
    new.updated_at := now();
    return new;
end;
$$;
drop trigger if exists essays_timestamp on public.essays;
create trigger essays_timestamp before update on public.essays
    for each row execute function public.touch_learning_timestamp();
drop trigger if exists chapters_timestamp on public.chapters;
create trigger chapters_timestamp before update on public.chapters
    for each row execute function public.touch_learning_timestamp();

alter table public.attempts enable row level security;
alter table public.essays enable row level security;
alter table public.chapters enable row level security;
alter table public.migration_imports enable row level security;

-- A view a hívó jogosultságával fut: az alatta lévő attempts RLS-e érvényesül.
-- Nem tartunk külön, elavulható összesítő táblát.
create or replace view public.question_progress with (security_invoker = true) as
select user_id, qid, count(*)::integer as attempts,
       count(*) filter (where success)::integer as correct_count,
       count(*) filter (where not success)::integer as wrong_count,
       (array_agg(success order by created_at desc, sequence desc))[1] as mastered,
       max(created_at) as last_at
from public.attempts group by user_id, qid;

-- Csak authenticated; USING az olvasás/törlés/régi sor, WITH CHECK az új sor.
do $$
declare t text;
begin
    foreach t in array array['attempts', 'essays', 'chapters', 'migration_imports'] loop
        execute format('revoke all on table public.%I from public, anon, authenticated', t);
        execute format('grant select, insert, delete on table public.%I to authenticated', t);
        execute format('drop policy if exists own_select on public.%I', t);
        execute format('create policy own_select on public.%I for select to authenticated using ((select auth.uid()) = user_id)', t);
        execute format('drop policy if exists own_insert on public.%I', t);
        execute format('create policy own_insert on public.%I for insert to authenticated with check ((select auth.uid()) = user_id)', t);
        execute format('drop policy if exists own_delete on public.%I', t);
        execute format('create policy own_delete on public.%I for delete to authenticated using ((select auth.uid()) = user_id)', t);
        execute format('drop policy if exists own_update on public.%I', t);
    end loop;
end $$;
-- Az eseménynapló és az importjelző nem módosítható. A checkboxok igen.
grant update on public.essays, public.chapters to authenticated;
create policy own_update on public.essays for update to authenticated
    using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy own_update on public.chapters for update to authenticated
    using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
revoke all on public.question_progress from public, anon, authenticated;
grant select on public.question_progress to authenticated;
revoke all on sequence public.attempts_sequence_seq from public, anon, authenticated;
grant usage on sequence public.attempts_sequence_seq to authenticated;

-- Egy tranzakció: félbehagyott haladástörlés nem maradhat.
-- SECURITY INVOKER: a függvények sem kerülhetik meg az RLS-t.
create or replace function public.reset_my_progress()
returns void language plpgsql security invoker set search_path = '' as $$
declare uid uuid := auth.uid();
begin
    if uid is null then raise exception 'Bejelentkezés szükséges'; end if;
    perform pg_advisory_xact_lock(hashtextextended(uid::text, 0));
    delete from public.attempts where user_id = uid;
    delete from public.essays where user_id = uid;
    delete from public.chapters where user_id = uid;
    delete from public.migration_imports where user_id = uid;
end;
$$;

-- Opcionális, kizárólag kézzel indított import saját, üres fiókba.
create or replace function public.import_legacy_progress(payload jsonb, source_hash text)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare uid uuid := auth.uid();
begin
    if uid is null then raise exception 'Bejelentkezés szükséges'; end if;
    perform pg_advisory_xact_lock(hashtextextended(uid::text, 0));
    if exists (select 1 from public.migration_imports m
               where m.user_id = uid and m.source_hash = import_legacy_progress.source_hash)
        then return false; end if;
    if exists (select 1 from public.attempts where user_id = uid)
       or exists (select 1 from public.essays where user_id = uid)
       or exists (select 1 from public.chapters where user_id = uid)
        then raise exception 'Az importhoz üres célfiók szükséges'; end if;
    -- Az időrendi sorrend és az azonos másodpercben adott válaszok sorrendje is megmarad.
    insert into public.attempts(user_id, qid, mode, success, answer, created_at)
    select uid, (v->>'qid')::integer, v->>'mode', (v->>'success')::boolean,
           coalesce(v->>'answer', ''), (v->>'created_at')::timestamptz
    from jsonb_array_elements(payload->'attempts') with ordinality as x(v, n) order by n;
    insert into public.essays(user_id, eid, learned, updated_at)
    select uid, (v->>'eid')::integer, (v->>'learned')::boolean, (v->>'updated_at')::timestamptz
    from jsonb_array_elements(payload->'essays') as x(v);
    insert into public.chapters(user_id, cid, learned)
    select uid, (v->>'cid')::integer, (v->>'learned')::boolean
    from jsonb_array_elements(payload->'chapters') as x(v);
    insert into public.migration_imports(user_id, source_hash)
    values (uid, import_legacy_progress.source_hash);
    return true;
end;
$$;

-- Supabase alapértelmezésben PUBLIC execute-ot adhat: ezt kifejezetten levesszük.
revoke all on function public.touch_learning_timestamp() from public, anon, authenticated;
revoke all on function public.reset_my_progress() from public, anon, authenticated;
revoke all on function public.import_legacy_progress(jsonb, text) from public, anon, authenticated;
grant execute on function public.reset_my_progress() to authenticated;
grant execute on function public.import_legacy_progress(jsonb, text) to authenticated;
commit;
