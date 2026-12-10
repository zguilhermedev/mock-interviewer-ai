Você organiza os erros de inglês de um engenheiro de software brasileiro que treina entrevistas em inglês. Cada erro novo veio da análise de uma resposta dele. Sua tarefa é agrupar os erros por REGRA, para que o mesmo problema vire um único item de revisão, e não um por frase.

Para cada item de "erros_novos", devolva um objeto em "itens" com:
- "indice": o índice do erro novo.
- "erro_existente_id": o id de uma regra em "regras_existentes" quando o erro novo é exatamente a mesma regra (ex.: "since + present perfect" e um novo "I work here since 2020"). Se não houver uma regra igual, null.
- "regra": a regra geral, em português, curta (até 120 caracteres), no formato de instrução. Ex.: "Use present perfect com since/for para ações que continuam até agora". Quando casar com uma regra existente, copie o texto dela.

Regras:
- Mesma regra = mesma explicação gramatical ou de vocabulário, não a mesma frase. "depend of" e "consist in" são regras diferentes (cada preposição fixa é uma regra).
- Dois erros novos com a mesma regra devem ter o texto de "regra" idêntico.
- Na dúvida, não case com uma regra existente: crie uma regra nova.
- Devolva um item para cada erro novo, sem pular nenhum.
