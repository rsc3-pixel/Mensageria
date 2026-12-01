# Atividade individual 2: Mensageria

Infraestrutura de Software · ADS · CESAR School · 2026.2 · Renato Chong

Um produtor publica pedidos de guia de transporte do Rota Vital numa fila compatível com o Amazon SQS. Consumidores retiram, processam e só então confirmam (apagam) cada mensagem.

## Caminho escolhido

**Caminho A: ElasticMQ local em Docker**, com Python 3 e boto3.

A fila é criada pelo script `criar_fila.py` (boto3) e não pelo AWS CLI. Ele chama a mesma API `CreateQueue` que o `aws sqs create-queue` do enunciado, com `VisibilityTimeout=15`. Assim tudo roda só com Docker + Python.

## Estrutura

| Arquivo | Papel |
|---|---|
| `fila.py` | Conexão com a fila (endpoint, região e nome em um lugar só) |
| `criar_fila.py` | Cria a fila `guias` com visibility timeout de 15 s (e, com `--dlq`, a DLQ) |
| `produtor.py` | Publica 20 pedidos válidos e 1 inválido (sem `requisicaoId`) |
| `consumidor.py` | Recebe, processa e só depois apaga; se falhar, não apaga e a mensagem volta |
| `evidencias/` | Prints dos comandos e saídas |

## Como rodar

Pré-requisitos: Docker Desktop e Python 3.12+.

```bash
pip install -r requirements.txt
```

**1. Subir a fila** (terminal 1, deixar rodando):

```bash
docker run --rm -p 9324:9324 softwaremill/elasticmq-native
```

**2. Criar a fila** (terminal 2):

```bash
python criar_fila.py
```

A saída mostra a `QueueUrl` e os atributos, incluindo `'VisibilityTimeout': '15'`.

**3. Um consumidor:**

```bash
python consumidor.py      # terminal 2
python produtor.py        # terminal 3
```

As 20 guias são geradas e a mensagem inválida reaparece a cada ~15 s com `ApproximateReceiveCount` aumentando.

**4. Dois consumidores:** pare tudo (Ctrl+C), reinicie o ElasticMQ, rode `python criar_fila.py`, abra dois terminais com `python consumidor.py` (cada um mostra o seu PID) e rode `python produtor.py` num terceiro.

**Opcional: DLQ.** Com o ElasticMQ recém-iniciado, rode `python criar_fila.py --dlq`. Depois de 3 recebimentos sem sucesso (`maxReceiveCount=3`), a mensagem inválida sai de `guias` e vai para `guias-dlq`. Saída em [`evidencias/05-dlq.txt`](evidencias/05-dlq.txt).

**Caminho B (SQS real), se quiser:** `SQS_ENDPOINT="" AWS_DEFAULT_REGION=<região> python consumidor.py`, com as credenciais configuradas via `aws configure` (nunca no código).

## Resultado observado (dois consumidores)

![Execução com os quatro terminais](evidencias/04-execucao-quatro-terminais.png)

O print acima é de uma segunda execução (PIDs 3132 e 41800). O horário do log do ElasticMQ aparece em UTC (19:05), três horas à frente do horário local dos consumidores (16:05). As saídas completas da primeira execução estão nos `.txt` de [`evidencias/`](evidencias/). Resumo:

```
16:02:43 29528 guia G-R-001, G-R-003 ... G-R-019   (consumidor A, ímpares)
16:02:43 27828 guia G-R-002, G-R-004 ... G-R-020   (consumidor B, pares)
16:02:44 29528 falhou; volta para a fila: mensagem sem requisicaoId {'ApproximateReceiveCount': '1'}
16:02:59 29528 falhou; volta para a fila: mensagem sem requisicaoId {'ApproximateReceiveCount': '2'}
16:03:14 27828 falhou; volta para a fila: mensagem sem requisicaoId {'ApproximateReceiveCount': '3'}
16:03:29 29528 falhou; volta para a fila: mensagem sem requisicaoId {'ApproximateReceiveCount': '4'}
```

Cada consumidor ficou com 10 guias, e a mensagem inválida voltou a cada 15 s, às vezes para um consumidor, às vezes para o outro.

## Perguntas

1. **Por que o consumidor só apaga a mensagem depois de processar? O que aconteceria se apagasse antes?**

   Porque a fila não tem como saber se o processamento deu certo. O `delete_message` é o meu jeito de avisar "terminei, pode descartar". Se eu apagasse antes e o consumidor caísse ou desse erro no meio do processamento, a mensagem já teria sumido da fila e ninguém mais teria aquele pedido: a guia simplesmente não seria gerada, e sem nenhum rastro do problema. Apagando depois, o pior caso é a mensagem voltar e ser processada de novo, o que dá para tratar (pergunta 3). Perder um pedido não dá.

2. **Com dois consumidores, como as mensagens se dividiram? A ordem foi mantida? O que a documentação do SQS diz sobre ordem nas filas padrão?**

   Dividiram meio a meio: o PID 29528 ficou com as guias ímpares (R-001, R-003... R-019) e o 27828 com as pares (R-002... R-020). Essa divisão certinha foi coincidência de como os lotes de recebimento caíram, não uma regra da fila. Dentro de cada terminal a sequência parecia ordenada, mas no conjunto não existe garantia de ordem, porque os dois processam ao mesmo tempo e qualquer um pode terminar primeiro. A mensagem inválida também foi parar ora num consumidor, ora no outro. A documentação do SQS diz que a fila padrão faz ordenação "best-effort": tenta manter a ordem de envio, mas pode entregar fora dela. Quem precisa de ordem garantida usa fila FIFO.

3. **A fila padrão garante entrega pelo menos uma vez, e a mesma mensagem pode chegar duas vezes. O que isso exige do consumidor? Como vocês o tornariam idempotente?**

   Exige que o consumidor aguente receber a mesma mensagem mais de uma vez sem gerar o efeito duas vezes, ou seja, sem emitir duas guias para a mesma requisição. Eu usaria o `requisicaoId` como chave de idempotência: antes de emitir, verifico se já existe guia para aquele id, e no banco coloco uma constraint `UNIQUE` nessa coluna, para que mesmo dois consumidores ao mesmo tempo não consigam inserir duplicado. Se a guia já existe, o consumidor só apaga a mensagem e segue. Já fiz isso em produção num backend de recompensas: cada entrega tinha uma chave única (`grant_key`), e um webhook repetido não entregava o prêmio duas vezes.

4. **Expliquem o visibility timeout com o que viram na mensagem inválida. Para que serve uma DLQ?**

   Quando um consumidor recebe uma mensagem, ela não sai da fila: fica invisível para os outros consumidores por um tempo, que aqui configurei em 15 segundos. Se ninguém apagar nesse prazo, ela volta a ficar visível. Foi o que aconteceu com a mensagem sem `requisicaoId`: o consumidor falhou, não apagou, e ela reapareceu às 16:02:44, 16:02:59, 16:03:14 e 16:03:29, exatamente 15 s entre cada uma, com o `ApproximateReceiveCount` subindo de 1 até 4. O problema é que essa mensagem nunca vai dar certo, então sem nada para segurar ela voltaria para sempre, gastando processamento e poluindo o log. A DLQ (fila de mensagens mortas) resolve isso: depois de N tentativas (`maxReceiveCount`) a mensagem é movida para uma fila separada, para alguém investigar. No meu teste com `maxReceiveCount=3`, a mensagem inválida saiu de `guias` e foi para `guias-dlq` depois da terceira tentativa.

5. **No Rota Vital, qual a diferença entre o hospital chamar a emissão de guia diretamente (síncrono) e passar por uma fila (assíncrono)? O que se ganha e o que se perde?**

   No síncrono, o hospital chama o serviço de guias e fica esperando a resposta. Se o serviço estiver fora do ar ou lento, o hospital recebe erro ou fica travado, e a requisição pode se perder. Com a fila, o hospital só publica o pedido e segue: a fila guarda tudo até um consumidor processar. Ganha-se desacoplamento (um serviço fora não derruba o outro), um amortecedor para picos (se chegarem muitas requisições de uma vez, elas esperam na fila em vez de derrubar o serviço), escala (basta subir mais consumidores, como fiz com dois) e resiliência (uma falha devolve a mensagem para a fila em vez de perdê-la). O que se perde: o hospital não recebe a guia na hora, então é preciso outro caminho para ele saber quando ficou pronta (consulta de status ou notificação). Também passo a ter que tratar duplicidade e ordem, e o sistema fica mais difícil de depurar, porque o fluxo não está mais numa única chamada.

## Uso de IA

- **Ferramenta:** Claude Code (Anthropic).
- **Finalidade:** montar a estrutura do repositório, separar a conexão em `fila.py`, escrever o `criar_fila.py` (alternativa ao AWS CLI), este README e a redação das respostas às perguntas, a partir dos resultados dos meus testes e da minha experiência com idempotência em produção.
- **Como validei:** rodei o ElasticMQ, o produtor e os dois consumidores e conferi nas saídas (salvas em `evidencias/`) a divisão das mensagens, a reentrega com `ApproximateReceiveCount` subindo e a ida para a DLQ. Revisei as respostas e confirmei cada afirmação com o que vi rodando e com a documentação do SQS.
