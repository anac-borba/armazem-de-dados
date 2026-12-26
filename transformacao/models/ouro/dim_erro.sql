select e.erro_id, e.projeto_id, e.tipo, e.mensagem, e.lugar, e.primeira_versao, e.ultima_versao,
  case e.situacao when 'resolved' then 'resolvido' when 'ignored' then 'ignorado' else 'aberto' end as situacao,
  coalesce(m.modulo, 'sem_modulo') as modulo_id
from {{ ref('prt_erros') }} e
left join (select erro_id, arg_max(modulo, ocorrido_em) as modulo from {{ ref('prt_eventos') }} group by 1) m using (erro_id)
