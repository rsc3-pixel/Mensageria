"""Cria a fila `guias` (VisibilityTimeout=15). Equivale ao `aws sqs create-queue` do enunciado.

Uso:
    python criar_fila.py          # só a fila guias
    python criar_fila.py --dlq    # guias + guias-dlq (após 3 recebimentos, vai para a DLQ)
"""
import json
import sys

from fila import NOME_FILA, cliente

sqs = cliente()

atributos = {"VisibilityTimeout": "15"}

if "--dlq" in sys.argv:
    dlq_url = sqs.create_queue(QueueName=NOME_FILA + "-dlq")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(
        QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    atributos["RedrivePolicy"] = json.dumps(
        {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"})
    print("DLQ:", dlq_url)

url = sqs.create_queue(QueueName=NOME_FILA, Attributes=atributos)["QueueUrl"]
print("Fila:", url)
print(sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["All"])["Attributes"])
