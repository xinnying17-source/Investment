-- 让一位朋友也能「看」新闻、股价、市场总结（只能读，不能改任何后台资料或设定）。
-- 先请朋友在 App 里用自己的 Email「注册新账号」并点开确认邮件，然后在 Supabase → SQL Editor 执行这段。
-- 把 朋友的邮箱 换成他注册用的 Email。可以重复执行；每位朋友执行一次。

insert into private.app_owner (id)
select id from auth.users where lower(email) = lower('朋友的邮箱')
on conflict do nothing;

-- 检查：应该列出你和朋友的 Email
select u.email from private.app_owner o join auth.users u on u.id = o.id order by u.created_at;

-- 之后想取消他的权限：
-- delete from private.app_owner where id = (select id from auth.users where lower(email) = lower('朋友的邮箱'));
