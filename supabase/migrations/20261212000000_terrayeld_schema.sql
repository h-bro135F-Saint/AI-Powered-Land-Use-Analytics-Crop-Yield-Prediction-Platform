-- TerraYeld 2 schema for Supabase (PostgreSQL + PostGIS).
-- Tables live in their own "terrayeld" schema, which Supabase's REST API does
-- not expose, so only the API's database role can reach them.
-- Create the login role first (see docs/deployment.md), then run this file.

create extension if not exists postgis with schema extensions;

create schema if not exists terrayeld authorization terrayeld_app;
set search_path = terrayeld, extensions;

create table if not exists terrayeld.users (
	id serial primary key,
	full_name varchar(150),
	email varchar(150) not null,
	password_hash text not null,
	role varchar(50) not null,
	created_at timestamptz not null
);
create unique index if not exists ix_users_email on terrayeld.users (email);

create table if not exists terrayeld.farms (
	id serial primary key,
	user_id integer not null references terrayeld.users (id),
	farm_name varchar(150) not null,
	location_name varchar(150),
	area_hectares double precision,
	latitude double precision not null,
	longitude double precision not null,
	created_at timestamptz not null,
	geom extensions.geometry(Point, 4326)
);
create index if not exists ix_farms_user_id on terrayeld.farms (user_id);
create index if not exists farms_geom_idx on terrayeld.farms using gist (geom);

create table if not exists terrayeld.analyses (
	id serial primary key,
	user_id integer not null references terrayeld.users (id),
	farm_id integer references terrayeld.farms (id) on delete set null,
	kind varchar(30) not null,
	title varchar(200) not null,
	latitude double precision,
	longitude double precision,
	inputs json not null,
	outputs json not null,
	model_version varchar(100),
	created_at timestamptz not null,
	geom extensions.geometry(Point, 4326)
);
create index if not exists ix_analyses_created_at on terrayeld.analyses (created_at);
create index if not exists ix_analyses_user_id on terrayeld.analyses (user_id);
create index if not exists ix_analyses_kind on terrayeld.analyses (kind);
create index if not exists analyses_geom_idx on terrayeld.analyses using gist (geom);

-- Keep geom in step with latitude/longitude.
create or replace function terrayeld.ty_set_geom() returns trigger
language plpgsql set search_path = terrayeld, extensions as $$
begin
  if new.latitude is not null and new.longitude is not null then
    new.geom := extensions.st_setsrid(extensions.st_makepoint(new.longitude, new.latitude), 4326);
  end if;
  return new;
end; $$;

drop trigger if exists farms_geom on terrayeld.farms;
create trigger farms_geom before insert or update on terrayeld.farms
  for each row execute function terrayeld.ty_set_geom();
drop trigger if exists analyses_geom on terrayeld.analyses;
create trigger analyses_geom before insert or update on terrayeld.analyses
  for each row execute function terrayeld.ty_set_geom();

-- Defence in depth: row level security on, no policies, so any role other
-- than the owner sees nothing even if the schema is exposed later.
alter table terrayeld.users enable row level security;
alter table terrayeld.farms enable row level security;
alter table terrayeld.analyses enable row level security;

alter table terrayeld.users owner to terrayeld_app;
alter table terrayeld.farms owner to terrayeld_app;
alter table terrayeld.analyses owner to terrayeld_app;
alter function terrayeld.ty_set_geom() owner to terrayeld_app;
alter role terrayeld_app set search_path = terrayeld, extensions;
