import json
import logging
import os

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.client(
    "dynamodb",
    region_name=os.environ.get("AWS_REGION", "us-east-1"),
    endpoint_url=os.environ.get("AWS_ENDPOINT_URL", "http://localhost:4566"),
)


def handler(event, context):
    for record in event.get("Records", []):
        try:
            # Intentional failure switch for our troubleshooting exercise
            if os.environ.get("FORCE_FAIL") == "true":
                raise RuntimeError("Simulated consumer failure")

            order = json.loads(record["body"])

            dynamodb.put_item(
                TableName=os.environ["TABLE_NAME"],
                Item={
                    "orderId": {"S": order["orderId"]},
                    "customerId": {"S": order["customerId"]},
                    "amount": {"N": str(order["amount"])},
                    "status": {"S": "PROCESSED"},
                    "createdAt": {"S": order["createdAt"]},
                },
            )

            logger.info("Successfully processed: %s", order["orderId"])

        except Exception:
            logger.exception("Order processing failed")
            raise  # Re-raise so the message is not deleted and SQS retries it

    return {"statusCode": 200}