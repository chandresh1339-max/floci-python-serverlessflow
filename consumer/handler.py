import json
import os

import boto3
from botocore.exceptions import ClientError  # noqa: F401 (kept for clarity on DynamoDB errors)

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
                raise Exception("Simulated consumer failure")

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

            print("Successfully processed:", order["orderId"])

        except Exception as error:
            print("Order processing failed:", error)
            # Re-raise so the batch fails and SQS retries the message
            raise

    return {"statusCode": 200}