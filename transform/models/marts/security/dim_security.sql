-- Power BI dynamic RLS: USERPRINCIPALNAME() -> team and region. Region 'ALL' sees every region.
select user_email, team, region from {{ ref('security_users') }}
