-- 每日市场总结推送：在 Supabase → SQL Editor 执行一次（可重复执行）。
alter table public.push_subs
  add column if not exists brief boolean not null default false,   -- 是否要「市场总结出炉」通知
  add column if not exists last_brief date;                          -- 最后一次送出的日期（每天最多一次）
select 'ok' as "完成";
