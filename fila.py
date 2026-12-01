import os

import boto3

# Caminho A (ElasticMQ local): usa o endpoint e credenciais falsas.
# Caminho B (Amazon SQS): rode com SQS_ENDPOINT="" e as credenciais do `aws configure`.
ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:9324")
REGIAO = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
NOME_FILA = os.getenv("SQS_FILA", "guias")


def cliente():
    if ENDPOINT:
        return boto3.client(
            "sqs", endpoint_url=ENDPOINT, region_name=REGIAO,
            aws_access_key_id="x", aws_secret_access_key="x")
    return boto3.client("sqs", region_name=REGIAO)


def conectar():
    sqs = cliente()
    url = sqs.get_queue_url(QueueName=NOME_FILA)["QueueUrl"]
    return sqs, url
