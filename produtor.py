import json

from fila import conectar

sqs, url = conectar()

for i in range(1, 21):
    pedido = {"requisicaoId": f"R-{i:03d}", "hospital": "H-Recife"}
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(pedido))

# Pedido inválido de propósito: sem requisicaoId, o consumidor vai falhar nele.
sqs.send_message(QueueUrl=url, MessageBody=json.dumps({"hospital": "H-Recife"}))

print("21 mensagens enviadas")
