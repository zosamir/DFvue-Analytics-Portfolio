USE dfvue;
SELECT COUNT(DISTINCT user_id)                                   AS active_users,
       COUNT(*)                                                  AS sessions,
       CAST(AVG(accuracy_pct) AS DECIMAL(5,1))                   AS avg_accuracy,
       CAST(AVG(CAST(avg_latency_ms AS FLOAT)) AS DECIMAL(7,0))  AS avg_latency_ms,
       CAST(100.0 * SUM(CASE WHEN accuracy_pct >= 70 AND avg_latency_ms < 1000 THEN 1 ELSE 0 END)
            / COUNT(*) AS DECIMAL(5,1))                          AS usable_sessions_pct,
       CAST(AVG(CAST(user_rating AS FLOAT)) AS DECIMAL(3,2))     AS avg_rating
FROM dbo.sessions;

------ the product avg accuracy is more than 74%
select environment,
count(*) as sessions ,
cast(avg(noise_db) as decimal(4,1)) as avg_noise_vb,
cast(avg(accuracy_pct) as decimal(5,1)) as avg_accuacy_vb

from dbo.sessions
group by environment
 order by avg_accuacy_vb


 ------ public transport has the lowest accuracy , home has the highest accuary 
 select  m.mode_used,
 count(*) as sessions,
 cast(avg(accuracy_pct) as decimal(5,1)) as avg_accuacy

 from dbo.sessions s
 CROSS APPLY (SELECT CASE WHEN s.device_id IS NULL THEN 'App only' ELSE 'Glasses' END AS mode_used) m
WHERE s.noise_db >= 70 
GROUP BY m.mode_used;

------- avg accuracy for glasses used is more than avg accuracy in apps only



select l.language_name,
count(*) as sessions,
cast(avg(s.accuracy_pct) as decimal (5,1)) as avg_accuacy,
rank() over (order by avg(s.accuracy_pct) desc) as accuarcy_rank
from dbo.sessions s
join dbo.languages l on l.language_code = s.language_code
group by l.language_name
order by accuarcy_rank;
 
 --- language english is the most accuracy language used in the app and the glasses 
 with monthly as (
 select DATEFROMPARTS(YEAR(session_start), MONTH(session_start),1) as [month],
 count (*) as sessions ,
 count(distinct user_id) as active_users
 from dbo.sessions
 group by DATEFROMPARTS(YEAR(session_start), MONTH(session_start),1) 
 )
 select sessions,active_users,month ,
 CAST(100.0 * (sessions - LAG(sessions) OVER (ORDER BY [month]))
            / NULLIF(LAG(sessions) OVER (ORDER BY [month]), 0) AS DECIMAL(6,1)) AS sessions_growth_pct
 from  monthly
 order by month

 -----monthly gross sessions 



 