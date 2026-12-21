-- In-app feedback (PR "Gather feedback from real users").
-- Run as the terrayeld_app owner or a superuser; additive only.
set search_path = terrayeld, extensions;

create table if not exists terrayeld.feedback (
	id serial primary key,
	user_id integer references terrayeld.users (id) on delete set null,
	rating integer check (rating between 1 and 5),
	category varchar(20) not null,
	message text not null,
	contact varchar(150),
	page varchar(200),
	lang varchar(5),
	status varchar(10) not null default 'new',
	created_at timestamptz not null default now()
);
create index if not exists ix_feedback_user_id on terrayeld.feedback (user_id);
create index if not exists ix_feedback_created_at on terrayeld.feedback (created_at);

alter table terrayeld.feedback enable row level security;
alter table terrayeld.feedback owner to terrayeld_app;
